"""Cap. 528 Copyright Ordinance ss. 17-21 and Schedule 2 para. 13: duration of copyright (`hk_cap528_copyright_eval`).

Every period runs from the end of the calendar year of an event and ends on a 31 December. Works made before
27 June 1997 ("existing works") are routed by Schedule 2 para. 13, on the facts immediately before that date.
Cases the text does not settle, or that fall under other sections, are answered `not_determined`.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, replace
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap528_copyright_duration.json"
RULE_ID = "hk.cap528.copyright_duration"
TIER_PROVED = "tier3_lean4_proved"
TIER_STEPPED_DOWN = "tier1_official_vectors"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IP.CopyrightDuration.expiry_is_31_december_of_term_year",
    "HKRules.Rules.IP.CopyrightDuration.term_is_25_only_for_typographical",
    "HKRules.Rules.IP.CopyrightDuration.expired_iff_as_of_after_expiry",
    "HKRules.Rules.IP.CopyrightDuration.later_as_of_never_revives",
    "HKRules.Rules.IP.CopyrightDuration.life_term_ignores_release",
    "HKRules.Rules.IP.CopyrightDuration.later_death_never_shortens",
    "HKRules.Rules.IP.CopyrightDuration.living_author_has_no_expiry_date",
    "HKRules.Rules.IP.CopyrightDuration.no_such_person_term_never_extended",
    "HKRules.Rules.IP.CopyrightDuration.sound_release_in_period_restarts_term",
    "HKRules.Rules.IP.CopyrightDuration.sound_release_after_period_has_no_effect",
    "HKRules.Rules.IP.CopyrightDuration.existing_photo_before_1972_ignores_author",
    "HKRules.Rules.IP.CopyrightDuration.existing_published_film_ignores_deaths",
    "HKRules.Rules.IP.CopyrightDuration.never_exploited_existing_work_ends_2047",
    "HKRules.Rules.IP.CopyrightDuration.excluded_transmissions_have_no_copyright",
    "HKRules.Rules.IP.CopyrightDuration.repeat_expires_with_the_original",
    "HKRules.Rules.IP.CopyrightDuration.identity_known_in_time_switches_to_life",
    "HKRules.Rules.IP.CopyrightDuration.identity_known_too_late_changes_nothing",
    "HKRules.Rules.IP.CopyrightDuration.existing_anonymous_published_runs_from_publication",
    "HKRules.Rules.IP.CopyrightDuration.special_classes_never_dated",
    "HKRules.Rules.IP.CopyrightDuration.undetermined_has_no_date_and_steps_down",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap528_commencement_existing_works": "1997-06-27",
    "cap528_communication_to_the_public_wording": "2023-05-01",
}

ALIVE = "alive"
NEVER = "never"

WORK_TYPES: tuple[str, ...] = (
    "literary_dramatic_musical",
    "artistic_other",
    "photograph",
    "engraving",
    "sound_recording",
    "film",
    "broadcast",
    "cable_programme",
    "typographical_arrangement",
)
COPYRIGHT_CLASSES: tuple[str, ...] = (
    "ordinary",
    "government",
    "ordinance_or_bill",
    "legislative_council",
    "international_organization",
)
AUTHORSHIPS: tuple[str, ...] = ("all_known", "some_known", "unknown", "none")
TRANSMISSION_TYPES: tuple[str, ...] = ("broadcast", "cable_programme")

# Rule code -> provisions that produced the answer.
RULE_BASIS: dict[str, str] = {
    "s17_2_life": "s. 17(2), (7)",
    "s17_3_a_made": "s. 17(3)(a)",
    "s17_3_b_available": "s. 17(3)(b)",
    "s17_6_computer_generated": "s. 17(6)",
    "s18_2_a_made": "s. 18(2)(a)",
    "s18_2_b_released": "s. 18(2)(b)",
    "s19_2_life": "s. 19(2), (3)",
    "s19_4_a_made": "s. 19(4)(a)",
    "s19_4_b_available": "s. 19(4)(b)",
    "s19_7_no_such_person": "s. 19(7)",
    "s20_2_transmitted": "s. 20(2)",
    "s20_3_repeat": "s. 20(3)",
    "s20_3_repeat_after_expiry": "s. 20(3)",
    "s21_published": "s. 21",
    "sch2_8_excluded": "Sch. 2 para. 8",
    "sch2_13_2_a_posthumous": "Sch. 2 para. 13(2)(a); 1956 Act s. 2(3) proviso",
    "sch2_13_2_b_engraving": "Sch. 2 para. 13(2)(b); 1956 Act s. 3(4) proviso (a)",
    "sch2_13_2_c_photo_taken": "Sch. 2 para. 13(2)(c); 1956 Act Sch. 7 para. 2",
    "sch2_13_2_c_photo_published": "Sch. 2 para. 13(2)(c); 1956 Act s. 3(4) proviso (b)",
    "sch2_13_2_d_sound_made": "Sch. 2 para. 13(2)(d); 1956 Act Sch. 7 para. 11",
    "sch2_13_2_d_sound_published": "Sch. 2 para. 13(2)(d); 1956 Act s. 12(3)",
    "sch2_13_2_e_film_published": "Sch. 2 para. 13(2)(e); 1956 Act s. 13(3) as modified for Hong Kong",
    "sch2_13_3_a_anonymous_published": "Sch. 2 para. 13(3)(a); 1956 Act Sch. 2",
    "sch2_13_3_b_anonymous_unpublished": "Sch. 2 para. 13(3)(b)",
    "sch2_13_3_b_anonymous_available": "Sch. 2 para. 13(3)(b); s. 17(3)(b)",
    "sch2_13_4_a_never_exploited": "Sch. 2 para. 13(4)(a)",
    "sch2_13_4_b_engraving_unpublished": "Sch. 2 para. 13(4)(b)",
    "sch2_13_4_c_photo_unpublished": "Sch. 2 para. 13(4)(c)",
    "sch2_13_4_d_film_unpublished": "Sch. 2 para. 13(4)(d)",
    "sch2_13_5_sound_unpublished": "Sch. 2 para. 13(5)",
    "sch2_13_5_sound_published": "Sch. 2 para. 13(5)",
}

# Rules for a person known at commencement that give something other than life + 50 years.
KNOWN_BEFORE_COMMENCEMENT: tuple[str, ...] = (
    "sch2_13_2_a_posthumous",
    "sch2_13_2_b_engraving",
    "sch2_13_2_e_film_published",
    "sch2_13_4_a_never_exploited",
    "sch2_13_4_b_engraving_unpublished",
    "sch2_13_4_d_film_unpublished",
)

REASONS: dict[str, str] = {
    "special_copyright_class": (
        "Not calculated here. See s. 182(3) (Government; Sch. 2 para. 35 if made before 27 June 1997), s. 183 "
        "(Ordinances), s. 185 (bills), s. 184(3) and Sch. 2 para. 37 (Legislative Council; ss. 18 to 20 for its "
        "recordings, films and broadcasts) and s. 188(2) (international organizations)."
    ),
    "made_before_1912_07_01": (
        "Works made before 1 July 1912 depend on rights substituted by the Copyright Act 1911, which are not modelled."
    ),
    "film_made_before_1972_12_12": (
        "No copyright subsists in the film as such (Sch. 2 para. 7(1)), but it may be protected as a dramatic work "
        "or through its photographs (para. 7(2) to (4)). Evaluate those works separately."
    ),
    "made_1972_12_12_to_1972_12_31": (
        "Sch. 2 divides at 12 December 1972, but the 1972 Hong Kong Order brought the main provisions of the 1956 "
        "Act into operation on 1 January 1973. No decision was found that settles the period for works made in between."
    ),
    "computer_generated_before_commencement": (
        "Authorship of a work made before 27 June 1997 follows the law at the time it was made (Sch. 2 para. 9), "
        "which had no category of computer-generated works."
    ),
    "film_anonymity_before_commencement": (
        "Sch. 2 para. 13(3) covers anonymous films but does not say when a film is anonymous. If it applies, "
        "life + 50 years replaces the period once a film-maker becomes known."
    ),
    "joint_authors_partly_known_before_commencement": (
        "A pre-1997 joint work with some authors unidentified depends on Schedule 3 to the 1956 Act, "
        "which is not modelled."
    ),
    "act_unlisted_before_commencement": (
        "The first act was not publication, public performance, the sale of records or broadcasting, the acts that "
        "s. 2(3) of the 1956 Act lists. Whether an act of another kind counts is not settled, and the date depends "
        "on it."
    ),
}

NOTES: dict[str, str] = {
    "living_author": (
        "At least one of the known persons is living, so the period has not begun and has no end date yet."
    ),
    "release_may_change_date": (
        "The date can still change: a first release or publication before the period ends starts a new 50 years."
    ),
    "identification_may_change_date": (
        "The date can still change: an author or film-maker who is not identified may become known before the period "
        "ends, and life + 50 years then applies."
    ),
    "identity_known_in_time": (
        "The identity became known before the period for unknown authorship ended, so the period runs from death "
        "instead. This can give an earlier date, even one that had already passed."
    ),
    "identity_known_too_late": "The identity became known only after copyright had expired, so the date does not change.",
    "identity_known_before_commencement": (
        "The author or film-maker was identified before 27 June 1997, so the work is treated as one by a known "
        "person on that day (Sch. 2 para. 13(1)). The closing words of para. 13(3) could be read to give life + 50 "
        "years instead."
    ),
    "event_after_period": "The first release or publication came after the period had ended and does not revive copyright.",
    "fixed_at_commencement": (
        "The end of 2047 is fixed by the facts immediately before 27 June 1997. A later release or publication "
        "does not change it."
    ),
    "expired_before_commencement": (
        "The period under the previous law had ended before 27 June 1997, and Sch. 2 para. 5 does not revive it."
    ),
    "anonymous_or_pseudonymous_assumed": (
        "For a work made before 27 June 1997 this rule assumes it is anonymous or pseudonymous, not merely that the "
        "named author cannot be traced."
    ),
    "death_before_making": (
        "The last identified author died before the work was made. Check both dates; the period is still counted "
        "from the death."
    ),
    "exact_day_matters": (
        "An event falls in a year that the Ordinance divides on a particular day. If only the year is known, "
        "test a date on each side of that day."
    ),
    "earlier_transmission_disregarded": (
        "The earlier transmission predates protection and is disregarded (Sch. 2 para. 8), so this one is not "
        "treated as its repeat."
    ),
    "act_unlisted": (
        "The first act is not one that ss. 17 to 19 name. Before 1 May 2023 they did not name every communication to "
        "the public, and s. 17(5)(a) does not name the exhibition of a literary, dramatic or musical work. The date "
        "assumes the act counts."
    ),
    "release_long_after_making": (
        "The work was first released more than 50 years after it was made. Sch. 2 para. 13(3)(b) refers to s. 17(5), "
        "which has no period of its own; the date assumes 50 years from the release."
    ),
    "underlying_works_separate": (
        "This covers only the named subject-matter. Music, lyrics, scripts, images or recordings in it have their "
        "own periods and need separate evaluation."
    ),
}

_DATE = "YYYY-MM-DD (1900..2100)"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap528_copyright_eval",
        "description": (
            "Calculates when copyright in a work expires in Hong Kong under the Copyright Ordinance (Cap. 528) "
            "ss. 17-21, and under Schedule 2 para. 13 for works made before 1997-06-27. Hong Kong uses life + 50 "
            "years, not 70; every period ends on 31 December. Sound recordings, broadcasts and works of unknown "
            "authorship run 50 years from making, release or first being made available; typographical arrangements "
            "run 25 years. Pre-1997 photographs, sound recordings and published films do not follow the author's "
            "life. Covers one work at a time: a recorded song has separate copyrights in the music, the lyrics and "
            "the recording. Government, Legislative Council and international organization copyright, and cases the "
            "text leaves open, return status not_determined. Not legal advice."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "work_type": {
                    "type": "string",
                    "enum": list(WORK_TYPES),
                    "description": (
                        "Kind of work. engraving includes etchings, lithographs, woodcuts and prints; artistic_other "
                        "is any artistic work other than a photograph or engraving; literary includes computer programs."
                    ),
                },
                "as_of_date": {
                    "type": "string",
                    "description": (
                        "Date to test, YYYY-MM-DD, 1997-06-27 to 2100-12-31. No other date may be later than this one."
                    ),
                },
                "made_date": {
                    "type": "string",
                    "description": (
                        f"Date the work was completed, {_DATE}; for a photograph the date taken, for a broadcast or "
                        "cable programme the date transmitted. Required except for typographical_arrangement. If only "
                        "the year is known use 1 January, but 1912, 1972, 1994 and 1997 need the exact day. Works "
                        "made before 1900 are not covered."
                    ),
                },
                "copyright_class": {
                    "type": "string",
                    "enum": list(COPYRIGHT_CLASSES),
                    "default": "ordinary",
                    "description": (
                        "Leave as ordinary unless another value applies. government: made by a Government officer in "
                        "the course of duty; for a work made before 1997-06-27 also if it was made, or first published "
                        "in Hong Kong, by or under the direction or control of the Hong Kong Government or a "
                        "department (Sch. 2 para. 34), which can include commissioned works and Government publications. "
                        "legislative_council: made by or under the direction or control of the Legislative Council. "
                        "international_organization: copyright subsists only through s. 188."
                    ),
                },
                "authorship": {
                    "type": "string",
                    "enum": list(AUTHORSHIPS),
                    "description": (
                        "Whether the author can be identified by reasonable inquiry, as known on as_of_date. For a film "
                        "it is about four roles: principal director, author of the screenplay, author of the dialogue, "
                        "composer of music created for the film. all_known: every one is identified. some_known: at "
                        "least one is identified and at least one is not. unknown: none is identified; for a work "
                        "made before 1997-06-27 also only if it is anonymous or pseudonymous. none: no such person "
                        "exists (computer-generated work without a human author, or a film with none of the four "
                        "roles). Not needed for sound recordings, broadcasts, cable programmes, typographical "
                        "arrangements or pre-1997 photographs. For a pre-1997 published film it affects only whether "
                        "the date is final."
                    ),
                },
                "last_known_death_date": {
                    "type": "string",
                    "description": (
                        f"Date of death of the last to die of the identified authors (film: of the four roles), {_DATE}, "
                        "or 'alive' if any of them is living on as_of_date. Needed for all_known and some_known."
                    ),
                },
                "identity_first_known_date": {
                    "type": "string",
                    "description": (
                        f"Only if the author, or every one of the authors, was at first unknown: the date the first "
                        f"identity became known, {_DATE}. Use with all_known or some_known. Omit if an author was "
                        "always identifiable."
                    ),
                },
                "first_made_available_date": {
                    "type": "string",
                    "description": (
                        f"First authorised occasion, {_DATE}, on which the work was published, performed, played, shown "
                        "or exhibited in public, broadcast, included in a cable programme service, offered to the "
                        "public on records, or otherwise communicated to the public; or 'never'. Unauthorised acts do "
                        "not count. For a pre-1997 literary, dramatic or musical work by a known author the listed acts "
                        "are only publication, public performance, offering records for sale, broadcasting and cable "
                        "programmes, including when done to a translation, dramatisation or musical arrangement; if "
                        "an exhibition or another act came first, see first_act_unlisted. Needed for sound recordings made on or after 1997-06-27, for works whose "
                        "author is or was at first unknown (unless published before 1997-06-27), and for pre-1997 "
                        "literary, dramatic and musical works whose author died before 1997-06-27."
                    ),
                },
                "first_act_unlisted": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True only if the act in first_made_available_date is of a kind the law did not then list. For "
                        "a literary, dramatic or musical work: an exhibition. Before 2023-05-01: a communication that "
                        "was not a publication, public performance, playing, showing or exhibition, broadcast, cable "
                        "programme or making of copies available online (for example a live web stream). For a "
                        "pre-1997 literary, dramatic or musical work by a known author: any act outside the shorter "
                        "list, but if a listed act followed in the author's lifetime, give that date and leave this "
                        "false."
                    ),
                },
                "first_published_date": {
                    "type": "string",
                    "description": (
                        f"First authorised date copies were issued to the public, {_DATE}, or 'never'. For an edition "
                        "published on or after 1997-06-27, making copies available online also counts. Performance, "
                        "exhibition, broadcasting and cinema screening are not publication; selling or hiring out "
                        "copies of a film to the public is. Needed for typographical arrangements (a date), and for "
                        "pre-1997 photographs and sound recordings made on or after 1972-12-12, films, works whose "
                        "author is or was at first unknown, and engravings whose author died before 1997-06-27."
                    ),
                },
                "film_arranger_dead_at_commencement": {
                    "type": "boolean",
                    "description": (
                        "Only for a film made before, and unpublished on, 1997-06-27: whether the person who made the "
                        "arrangements for making it had died before that date. Use false for a company."
                    ),
                },
                "original_transmission_date": {
                    "type": "string",
                    "description": (
                        f"Only if the broadcast or cable programme repeats an earlier one: the date of the earliest "
                        f"earlier transmission, {_DATE}, leaving out broadcasts before 1972-12-12 and cable programmes "
                        "before 1994-03-11."
                    ),
                },
                "original_transmission_type": {
                    "type": "string",
                    "enum": list(TRANSMISSION_TYPES),
                    "description": "Kind of the earlier transmission. Give it together with original_transmission_date.",
                },
            },
            "required": ["work_type", "as_of_date"],
        },
    }
]


@dataclass(frozen=True)
class _Params:
    general_years: int
    typographical_years: int
    commencement: dt.date
    act_1911: dt.date
    sch2_1972: dt.date
    act_1956: dt.date
    cable: dt.date
    communication: dt.date


@dataclass(frozen=True)
class _Facts:
    work_type: str
    as_of: dt.date
    made: dt.date | None
    copyright_class: str
    authorship: str | None
    last_death: dt.date | str | None
    identity_known: dt.date | None
    available: dt.date | str | None
    act_unlisted: bool
    published: dt.date | str | None
    film_arranger_dead: bool | None
    original_date: dt.date | None
    original_type: str | None


@dataclass(frozen=True)
class _Outcome:
    """`kind` is one of dated / living / no_copyright / not_determined; `year` starts the period."""

    kind: str
    rule: str | None = None
    event: str | None = None
    year: int = 0
    years: int = 0
    release_open: bool = False
    identity_open: bool = False
    uses_available: bool = False
    reason: str | None = None
    notes: tuple[str, ...] = ()

    @property
    def expiry_year(self) -> int:
        return self.year + self.years


def _load_params() -> _Params:
    doc = load_fact_json(FACT_FILE)
    terms, cutoffs = doc["term_years"], doc["cutoff_dates"]

    def day(key: str) -> dt.date:
        return req_iso_date(cutoffs[key], f"cutoff_dates.{key}")

    return _Params(
        general_years=int(terms["general"]),
        typographical_years=int(terms["typographical_arrangement"]),
        commencement=day("commencement"),
        act_1911=day("copyright_act_1911_in_hong_kong"),
        sch2_1972=day("sch2_film_photo_recording_broadcast"),
        act_1956=day("copyright_act_1956_main_provisions_in_hong_kong"),
        cable=day("sch2_cable_programme"),
        communication=day("communication_to_the_public_wording"),
    )


def _need(value: Any, field: str, why: str) -> Any:
    if value is None:
        raise ValueError(f"Field {field!r} is needed {why}.")
    return value


def _undetermined(reason: str) -> _Outcome:
    return _Outcome(kind="not_determined", reason=reason)


def _need_available(f: _Facts, why: str) -> dt.date | str:
    return _need(f.available, "first_made_available_date", f"{why} (a date, or 'never')")


def _need_published(f: _Facts, why: str) -> dt.date | str:
    return _need(f.published, "first_published_date", f"{why} (a date, or 'never')")


def _made_or_first_event(f: _Facts, p: _Params, made_rule: str, event_rule: str, why: str) -> _Outcome:
    """50 years from making, restarted by a first release that comes within that period."""
    assert f.made is not None
    first = _need_available(f, why)
    from_making = _Outcome("dated", made_rule, "making", f.made.year, p.general_years, uses_available=True)
    if first == NEVER:
        return replace(from_making, release_open=True)
    assert isinstance(first, dt.date)
    if first.year > from_making.expiry_year:
        return replace(from_making, notes=("event_after_period",))
    return replace(from_making, rule=event_rule, event="first_made_available", year=first.year)


def _life(f: _Facts, p: _Params, rule: str) -> _Outcome:
    death = _need(f.last_death, "last_known_death_date", "when an author is known (a date, or 'alive')")
    if death == ALIVE:
        return _Outcome("living", rule, "last_known_death", years=p.general_years, notes=("living_author",))
    return _Outcome(
        "dated", rule, "last_known_death", death.year, p.general_years, identity_open=f.authorship == "some_known"
    )


def _after_identification(f: _Facts, p: _Params, unknown_term: _Outcome, life_rule: str) -> _Outcome:
    """Ss. 17(4), 19(5) and Sch. 2 para. 13(3): life + 50 applies if the identity became known in time."""
    if f.identity_known is None:
        return replace(unknown_term, identity_open=True)
    if f.identity_known.year > unknown_term.expiry_year:
        notes = (*unknown_term.notes, "identity_known_too_late")
        return replace(unknown_term, notes=notes)
    life = _life(f, p, life_rule)
    return replace(
        life, uses_available=unknown_term.uses_available, notes=("identity_known_in_time", *life.notes)
    )


def _new_authored(f: _Facts, p: _Params) -> _Outcome:
    assert f.made is not None
    authorship = _need(f.authorship, "authorship", "for this work")
    film = f.work_type == "film"
    if authorship == "none":
        rule = "s19_7_no_such_person" if film else "s17_6_computer_generated"
        return _Outcome("dated", rule, "making", f.made.year, p.general_years)
    life_rule = "s19_2_life" if film else "s17_2_life"
    if authorship != "unknown" and f.identity_known is None:
        return _life(f, p, life_rule)
    unknown_term = _made_or_first_event(
        f,
        p,
        "s19_4_a_made" if film else "s17_3_a_made",
        "s19_4_b_available" if film else "s17_3_b_available",
        "while no author is known",
    )
    return _after_identification(f, p, unknown_term, life_rule)


def _transmission(f: _Facts, p: _Params) -> _Outcome:
    assert f.made is not None
    starts = {"broadcast": p.sch2_1972, "cable_programme": p.cable}
    if f.made < starts[f.work_type]:
        return _Outcome("no_copyright", "sch2_8_excluded")
    own = _Outcome("dated", "s20_2_transmitted", "transmission", f.made.year, p.general_years)
    if f.original_date is None or f.original_type is None:
        return own
    if f.original_date < starts[f.original_type]:
        return replace(own, notes=("earlier_transmission_disregarded",))
    repeat = replace(own, rule="s20_3_repeat", event="original_transmission", year=f.original_date.year)
    if f.made.year > repeat.expiry_year:
        return _Outcome("no_copyright", "s20_3_repeat_after_expiry")
    return repeat


def _existing_anonymous(f: _Facts, p: _Params) -> _Outcome:
    published = _need_published(f, "for an anonymous or pseudonymous work made before 1997-06-27")
    note = ("anonymous_or_pseudonymous_assumed",)
    if published != NEVER and published < p.commencement:
        term = _Outcome(
            "dated", "sch2_13_3_a_anonymous_published", "first_published", published.year, p.general_years, notes=note
        )
        return _after_identification(f, p, term, "s17_2_life")
    first = _need_available(f, "for an anonymous or pseudonymous work unpublished on 1997-06-27")
    term = _Outcome(
        "dated",
        "sch2_13_3_b_anonymous_unpublished",
        "commencement",
        p.commencement.year,
        p.general_years,
        release_open=first == NEVER,
        uses_available=True,
        notes=note,
    )
    if first != NEVER and first >= p.commencement:
        if first.year > term.expiry_year:
            term = replace(term, notes=(*note, "event_after_period"))
        else:
            term = replace(
                term, rule="sch2_13_3_b_anonymous_available", event="first_made_available", year=first.year
            )
    return _after_identification(f, p, term, "s17_2_life")


def _existing_known(f: _Facts, p: _Params) -> _Outcome:
    life = _life(f, p, "s17_2_life")
    if f.work_type == "artistic_other" or f.last_death == ALIVE:
        return life
    assert isinstance(f.last_death, dt.date)
    if f.last_death >= p.commencement:
        return life
    why = "when the author died before 1997-06-27"
    engraving = f.work_type == "engraving"
    first = _need_published(f, why) if engraving else _need_available(f, why)
    if not engraving and f.act_unlisted and first != NEVER and first < p.commencement:
        return _undetermined("act_unlisted_before_commencement")
    if first == NEVER or first >= p.commencement:
        return _Outcome(
            "dated",
            "sch2_13_4_b_engraving_unpublished" if engraving else "sch2_13_4_a_never_exploited",
            "commencement",
            p.commencement.year,
            p.general_years,
            notes=("fixed_at_commencement",),
        )
    if first <= f.last_death:
        return life
    return _Outcome(
        "dated",
        "sch2_13_2_b_engraving" if engraving else "sch2_13_2_a_posthumous",
        "first_published" if engraving else "first_made_available",
        first.year,
        p.general_years,
    )


def _existing_authored(f: _Facts, p: _Params) -> _Outcome:
    authorship = _need(f.authorship, "authorship", "for this work")
    if authorship == "none":
        return _undetermined("computer_generated_before_commencement")
    if authorship == "some_known":
        if f.last_death == ALIVE and f.identity_known is None:
            return _life(f, p, "s17_2_life")
        return _undetermined("joint_authors_partly_known_before_commencement")
    if authorship == "unknown":
        return _existing_anonymous(f, p)
    if f.identity_known is None:
        return _existing_known(f, p)
    if f.identity_known >= p.commencement:
        return _existing_anonymous(f, p)
    # Known before commencement: an ordinary known author, unless the anonymous term had already run out.
    published = _need_published(f, "when the author of a pre-1997 work was at first unknown")
    if published != NEVER and published.year + p.general_years < f.identity_known.year:
        return _existing_anonymous(f, p)
    return _existing_known(f, p)


def _existing_photograph(f: _Facts, p: _Params) -> _Outcome:
    assert f.made is not None
    if f.made < p.sch2_1972:
        return _Outcome("dated", "sch2_13_2_c_photo_taken", "making", f.made.year, p.general_years)
    published = _need_published(f, "for a photograph taken from 1972-12-12 to 1997-06-26")
    if published != NEVER and published < p.commencement:
        return _Outcome(
            "dated", "sch2_13_2_c_photo_published", "first_published", published.year, p.general_years
        )
    return _Outcome(
        "dated",
        "sch2_13_4_c_photo_unpublished",
        "commencement",
        p.commencement.year,
        p.general_years,
        notes=("fixed_at_commencement",),
    )


def _existing_sound(f: _Facts, p: _Params) -> _Outcome:
    assert f.made is not None
    if f.made < p.sch2_1972:
        return _Outcome("dated", "sch2_13_2_d_sound_made", "making", f.made.year, p.general_years)
    published = _need_published(f, "for a sound recording made from 1972-12-12 to 1997-06-26")
    unpublished = _Outcome(
        "dated", "sch2_13_5_sound_unpublished", "commencement", p.commencement.year, p.general_years
    )
    if published == NEVER:
        return replace(unpublished, release_open=True)
    if published.year > unpublished.expiry_year:
        return replace(unpublished, notes=("event_after_period",))
    before = published < p.commencement
    return replace(
        unpublished,
        rule="sch2_13_2_d_sound_published" if before else "sch2_13_5_sound_published",
        event="first_published",
        year=published.year,
    )


def _existing_film(f: _Facts, p: _Params) -> _Outcome:
    published = _need_published(f, "for a film made before 1997-06-27")
    # A film-maker known before commencement was simply a known one on the facts that para. 13(1) looks at.
    known_later = f.identity_known is not None and f.identity_known >= p.commencement
    if published != NEVER and published < p.commencement:
        term = _Outcome(
            "dated",
            "sch2_13_2_e_film_published",
            "first_published",
            published.year,
            p.general_years,
            identity_open=f.authorship in (None, "unknown"),
        )
        if not known_later:
            return term
        assert f.identity_known is not None
        if f.identity_known.year > term.expiry_year:
            return replace(term, notes=("identity_known_too_late",))
        return _undetermined("film_anonymity_before_commencement")
    _need(f.authorship, "authorship", "for a film unpublished on 1997-06-27")
    if f.authorship == "unknown" or known_later:
        return _undetermined("film_anonymity_before_commencement")
    if _need(f.film_arranger_dead, "film_arranger_dead_at_commencement", "for a film unpublished on 1997-06-27"):
        return _Outcome(
            "dated",
            "sch2_13_4_d_film_unpublished",
            "commencement",
            p.commencement.year,
            p.general_years,
            notes=("fixed_at_commencement",),
        )
    return _new_authored(replace(f, identity_known=None), p)


def _decide(f: _Facts, p: _Params) -> _Outcome:
    if f.copyright_class != "ordinary":
        return _undetermined("special_copyright_class")
    if f.work_type == "typographical_arrangement":
        published = _need(f.published, "first_published_date", "for a typographical arrangement")
        if published == NEVER:
            raise ValueError("Field 'first_published_date' must be a date: s. 21 covers published editions only.")
        return _Outcome("dated", "s21_published", "first_published", published.year, p.typographical_years)
    made = _need(f.made, "made_date", "for this work")
    if f.work_type in TRANSMISSION_TYPES:
        return _transmission(f, p)
    if made >= p.commencement:
        if f.work_type == "sound_recording":
            return _made_or_first_event(f, p, "s18_2_a_made", "s18_2_b_released", "for a sound recording")
        return _new_authored(f, p)
    # A photograph or sound recording that old had 50 years from making at most (1956 Act Sch. 7 paras. 2 and 11).
    if made < p.act_1911 and f.work_type not in ("photograph", "sound_recording"):
        return _undetermined("made_before_1912_07_01")
    if f.work_type in ("photograph", "sound_recording", "film"):
        if f.work_type == "film" and made < p.sch2_1972:
            return _undetermined("film_made_before_1972_12_12")
        if p.sch2_1972 <= made < p.act_1956:
            return _undetermined("made_1972_12_12_to_1972_12_31")
        if f.work_type == "photograph":
            return _existing_photograph(f, p)
        return _existing_sound(f, p) if f.work_type == "sound_recording" else _existing_film(f, p)
    return _existing_authored(f, p)


def _check_facts(f: _Facts, p: _Params) -> None:
    if f.as_of < p.commencement:
        raise ValueError("Field 'as_of_date' must be on or after 1997-06-27, when Cap. 528 commenced.")
    named = {
        "made_date": f.made,
        "last_known_death_date": f.last_death,
        "identity_first_known_date": f.identity_known,
        "first_made_available_date": f.available,
        "first_published_date": f.published,
        "original_transmission_date": f.original_date,
    }
    for field, value in named.items():
        if isinstance(value, dt.date) and value > f.as_of:
            raise ValueError(f"Field {field!r} must not be later than 'as_of_date'.")
    if f.made is not None and f.work_type != "typographical_arrangement":
        for field in ("identity_first_known_date", "first_made_available_date", "first_published_date"):
            value = named[field]
            if isinstance(value, dt.date) and value < f.made:
                raise ValueError(
                    f"Field {field!r} must not be earlier than 'made_date'. If only the year of making is known, use "
                    "1 January; for a work made in stages, use the dates for the completed work."
                )
        if f.original_date is not None and f.original_date > f.made:
            raise ValueError("Field 'original_transmission_date' must not be later than 'made_date'.")
    if isinstance(f.published, dt.date):
        if f.available == NEVER or (isinstance(f.available, dt.date) and f.available > f.published):
            raise ValueError(
                "Publication makes a work available: 'first_made_available_date' must not be later than "
                "'first_published_date'."
            )
    if f.identity_known is not None and f.authorship not in ("all_known", "some_known"):
        raise ValueError("Field 'identity_first_known_date' needs 'authorship' all_known or some_known.")
    if (f.original_date is None) != (f.original_type is None):
        raise ValueError("Give 'original_transmission_date' and 'original_transmission_type' together.")
    if f.original_date is not None and f.work_type not in TRANSMISSION_TYPES:
        raise ValueError("Field 'original_transmission_date' applies only to a broadcast or cable programme.")


def _exact_day_matters(f: _Facts, p: _Params, *, act_date_matters: bool) -> bool:
    """True if moving an event within its calendar year, across a dividing day, can change the answer.

    Other events in 1997 cannot: 50 years from the end of 1997 is also the period fixed at commencement.
    """
    if f.made is None or f.copyright_class != "ordinary" or f.work_type == "typographical_arrangement":
        return False
    starts = {"broadcast": p.sch2_1972.year, "cable_programme": p.cable.year}
    if f.work_type in starts:
        return f.made.year == starts[f.work_type] or (
            f.original_date is not None
            and f.original_type is not None
            and f.original_date.year == starts[f.original_type]
        )
    divided_types = ("photograph", "sound_recording", "film")
    if f.made.year == p.commencement.year:
        return True
    if act_date_matters and f.work_type != "literary_dramatic_musical" and isinstance(f.available, dt.date):
        if f.available.year == p.communication.year:  # whether the law then named the act
            return True
    if f.made.year == p.act_1911.year:
        return f.work_type not in divided_types[:2]
    if f.made.year == p.sch2_1972.year and f.work_type in divided_types:
        return True
    if f.made >= p.commencement or f.work_type in divided_types[:2]:
        return False
    # An unlisted act matters only if the author had died and the act was done before commencement.
    deciding = [
        f.identity_known,
        f.published if f.work_type == "film" else None,
        *((f.last_death, f.available) if f.act_unlisted and f.work_type == "literary_dramatic_musical" else ()),
    ]
    return any(isinstance(d, dt.date) and d.year == p.commencement.year for d in deciding)


def _is_existing(f: _Facts, p: _Params) -> bool:
    """Sch. 2 para. 1(3): made before commencement (a typographical arrangement is made by publication)."""
    made = f.published if f.work_type == "typographical_arrangement" else f.made
    return isinstance(made, dt.date) and made < p.commencement


def _basis(rule: str | None, *, existing: bool, identified: bool) -> str | None:
    if rule is None:
        return None
    if not existing or rule.startswith("sch2"):
        return RULE_BASIS[rule]
    return f"Sch. 2 para. {'13(3)' if identified else '13(6)'}; {RULE_BASIS[rule]}"


def _evaluate(f: _Facts) -> dict[str, Any]:
    p = _load_params()
    _check_facts(f, p)
    out = _decide(f, p)
    dated = out.kind == "dated"
    identified = "identity_known_in_time" in out.notes
    existing = _is_existing(f, p)
    expired = dated and f.as_of.year > out.expiry_year
    # A late identification can also give a pre-1997 date, but then copyright had not lapsed at commencement.
    lapsed = dated and existing and out.expiry_year < p.commencement.year and not identified
    open_release = dated and out.release_open and not expired
    open_identity = dated and out.identity_open and not expired
    # An act that the sections do not name, where its date plays a part.
    unlisted = out.uses_available and f.act_unlisted and isinstance(f.available, dt.date)
    assumed_act = unlisted and (f.work_type == "literary_dramatic_musical" or f.available < p.communication)
    late_release = out.rule == "sch2_13_3_b_anonymous_available" and out.year > f.made.year + p.general_years
    # These rules are reached with an identification in time only if it was before commencement.
    literal_reading = (
        f.identity_known is not None
        and out.rule in KNOWN_BEFORE_COMMENCEMENT
        and "identity_known_too_late" not in out.notes
    )
    early_death = (
        out.event == "last_known_death"
        and f.work_type != "film"
        and f.authorship == "all_known"
        and isinstance(f.last_death, dt.date)
        and f.made is not None
        and f.last_death < f.made
    )
    unsettled = assumed_act or literal_reading or late_release
    note_codes = list(out.notes)
    for code, applies in (
        ("release_may_change_date", open_release),
        ("identification_may_change_date", open_identity),
        ("identity_known_before_commencement", literal_reading),
        ("death_before_making", early_death),
        ("expired_before_commencement", lapsed),
        ("release_long_after_making", late_release),
        ("act_unlisted", assumed_act),
        ("exact_day_matters", _exact_day_matters(f, p, act_date_matters=unlisted)),
        ("underlying_works_separate", f.work_type in WORK_TYPES[4:]),
    ):
        if applies:
            note_codes.append(code)
    if out.kind == "living":
        status = "in_copyright"
    elif dated:
        status = "expired" if expired else "in_copyright"
    else:
        status = out.kind
    stepped_down = out.kind == "not_determined" or unsettled
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": TIER_STEPPED_DOWN if stepped_down else TIER_PROVED,
        "work_type": f.work_type,
        "as_of_date": f.as_of.isoformat(),
        "made_before_commencement": existing,
        "status": status,
        "copyright_expiry_date": f"{out.expiry_year:04d}-12-31" if dated else None,
        "first_day_after_expiry": f"{out.expiry_year + 1:04d}-01-01" if dated else None,
        "expiry_is_final": dated and not (open_release or open_identity or unsettled),
        "term_years": out.years if out.years else None,
        "term_runs_from_event": out.event,
        "term_runs_from_end_of_year": out.year if dated else None,
        "rule_applied": out.rule,
        "statutory_basis": _basis(out.rule, existing=existing, identified=identified),
        "not_determined_reason": out.reason,
        "not_determined_explanation": REASONS[out.reason] if out.reason else None,
        "note_codes": note_codes,
        "notes": [NOTES[code] for code in note_codes],
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _opt_date(arguments: dict[str, Any], key: str, word: str | None = None) -> Any:
    raw = arguments.get(key)
    if raw is None or (word is not None and raw == word):
        return raw
    try:
        return req_iso_date(raw, key)
    except ValueError as exc:
        expected = "a YYYY-MM-DD date (1900..2100)" + (f" or {word!r}" if word else "")
        raise ValueError(f"Field {key!r} must be {expected}.") from exc


def _handle_cap528_copyright(arguments: dict[str, Any]) -> dict[str, Any]:
    def opt_enum(key: str, allowed: tuple[str, ...]) -> str | None:
        return None if arguments.get(key) is None else req_enum(arguments, key, allowed)

    arranger = arguments.get("film_arranger_dead_at_commencement")
    return _evaluate(
        _Facts(
            work_type=req_enum(arguments, "work_type", WORK_TYPES),
            as_of=req_iso_date(arguments.get("as_of_date"), "as_of_date"),
            made=_opt_date(arguments, "made_date"),
            copyright_class=req_enum(arguments, "copyright_class", COPYRIGHT_CLASSES, default="ordinary"),
            authorship=opt_enum("authorship", AUTHORSHIPS),
            last_death=_opt_date(arguments, "last_known_death_date", ALIVE),
            identity_known=_opt_date(arguments, "identity_first_known_date"),
            available=_opt_date(arguments, "first_made_available_date", NEVER),
            act_unlisted=req_bool(arguments, "first_act_unlisted", default=False),
            published=_opt_date(arguments, "first_published_date", NEVER),
            film_arranger_dead=None
            if arranger is None
            else req_bool(arguments, "film_arranger_dead_at_commencement", default=False),
            original_date=_opt_date(arguments, "original_transmission_date"),
            original_type=opt_enum("original_transmission_type", TRANSMISSION_TYPES),
        )
    )


HANDLERS = {
    "hk_cap528_copyright_eval": _handle_cap528_copyright,
}
