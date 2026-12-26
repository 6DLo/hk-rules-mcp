"""Limitation periods (Cap. 347), and which court hears a civil claim (Cap. 336 and Cap. 338)."""

from __future__ import annotations

from calendar import isleap, monthrange
from datetime import date, timedelta
from typing import Any, NamedTuple

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_limitation_civil_forum_eval"
FACT_FILE = "facts/cap347_cap336_limitation_forum.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {
    "cap347_1991_amendments": "1991-07-01",
    "cap336_cap338_civil_limits": "2018-12-03",
}

FIRST_DATE, LAST_DATE = "1900-01-01", "2099-12-31"
MAX_CENTS = 10**15
SATURDAY = 5
UNSURE_DAYS = 7  # Longer than any run of closed days at Lunar New Year or Easter. The epidemic closures are in the fact file.
MAX_ACKNOWLEDGMENTS = 200
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
MODES = ("limitation", "forum")

_DISABILITY = ("disability_from", "disability_until")
_INJURED = ("knowledge_date", "death_date", "claimant_knowledge_date", "injured_disability_from", "injured_disability_until")
_COMMON = ("mode", "claim_type", "accrual_date", "assessment_date")
_START = "right_arose_at_start_of_day"
_DEBT = (_START, "discovery_date", "acknowledgment_dates", *_DISABILITY)
# Each kind of claim, and the fields that apply to it besides the common ones.
CLAIM_FIELDS: dict[str, tuple[str, ...]] = {
    "contract": _DEBT,
    "tort": (_START, "discovery_date", *_DISABILITY),
    "negligence_no_injury": (_START, "negligent_act_date", "knowledge_date", "discovery_date", *_DISABILITY),
    "sum_under_ordinance": _DEBT,
    "penalty_under_ordinance": (_START, "discovery_date", *_DISABILITY),
    "deed": _DEBT,
    "judgment": _DEBT,
    "contribution": (_START, "discovery_date", *_DISABILITY),
    "recover_land": _DEBT,
    "rent_arrears": _DEBT,
    "mortgage_principal": _DEBT,
    "mortgage_interest": _DEBT,
    "personal_injury": (_START, "knowledge_date", "discovery_date", *_DISABILITY),
    "estate_of_injured_person": _INJURED,
    "fatal_accident_dependant": (*_INJURED, *_DISABILITY),
}
AFTER_DEATH = ("estate_of_injured_person", "fatal_accident_dependant")
INJURY = ("personal_injury", *AFTER_DEATH)
SECURED_ON_LAND = ("recover_land", "mortgage_principal", "mortgage_interest")
CLAIM_REQUIRED = {
    "negligence_no_injury": ("negligent_act_date",),
    "estate_of_injured_person": ("death_date",),
    "fatal_accident_dependant": ("death_date",),
}

_LAND_VALUES = ("rateable_value_cents", "annual_value_cents")
FORUM_FIELDS: dict[str, tuple[str, ...]] = {
    "money": ("claim_cents", "admitted_deductions_cents", "other_relief", "small_claims_excluded", "land_title_in_question", *_LAND_VALUES),
    "sum_under_ordinance": ("claim_cents", "other_relief", "land_title_in_question", *_LAND_VALUES),
    "recovery_of_land": ("annual_rent_cents", "land_title_in_question", *_LAND_VALUES),
    "land_title": _LAND_VALUES,
    "equity": ("claim_cents", "land_involved", "non_land_cents", "annual_rent_cents", "land_title_in_question", *_LAND_VALUES),
}
FORUM_REQUIRED = {
    "money": ("claim_cents",),
    "sum_under_ordinance": ("claim_cents",),
    "recovery_of_land": ("rateable_value_cents",),
    "land_title": ("rateable_value_cents",),
    "equity": ("claim_cents", "land_involved"),
}
LAND_INVOLVED = ("none", "partly", "wholly")
SMALL_CLAIMS, DISTRICT, FIRST_INSTANCE = "small_claims_tribunal", "district_court", "court_of_first_instance"

# The Lean theorems that a Tier 3 receipt cites: only those about its own kind of claim. HKRules/Rules/Cap347/LimitationForum.lean has the same lists.
_PERIOD_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.day_number_round_trip",
    "HKRules.Rules.Cap347.LimitationForum.anniversary_keeps_the_date",
    "HKRules.Rules.Cap347.LimitationForum.first_day_counts_only_from_the_start_of_the_day",
    "HKRules.Rules.Cap347.LimitationForum.time_runs_from_the_latest_date",
    "HKRules.Rules.Cap347.LimitationForum.limitation_in_time_is_safe",
    "HKRules.Rules.Cap347.LimitationForum.limitation_expired_is_late_on_every_view",
    "HKRules.Rules.Cap347.LimitationForum.limitation_waiting_never_helps",
    "HKRules.Rules.Cap347.LimitationForum.limitation_tier3_gives_one_certain_date",
    "HKRules.Rules.Cap347.LimitationForum.limitation_closure_comes_before_holidays",
    "HKRules.Rules.Cap347.LimitationForum.limitation_tier_honesty",
)
_ORDINARY_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens",
)
_PENALTY_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_penalty_keeps_the_ordinary_end",
)
_NEGLIGENCE_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
    "HKRules.Rules.Cap347.LimitationForum.negligence_base_is_the_later",
    "HKRules.Rules.Cap347.LimitationForum.limitation_negligence_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_negligence_never_beyond_15_years",
    "HKRules.Rules.Cap347.LimitationForum.limitation_concealed_negligence_has_no_15_year_limit",
    "HKRules.Rules.Cap347.LimitationForum.limitation_early_discovery_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens",
)
_SECURED_ON_LAND_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_land_disability_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_never_shortens",
)
_ACKNOWLEDGMENT_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_acknowledgments_never_shorten",
    "HKRules.Rules.Cap347.LimitationForum.limitation_next_acknowledgment_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_acknowledgment_counts_as_a_new_claim",
)
# The injured person's own claim decides whether they were in time when they died, so the theorems on its end are cited too.
_DEATH_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.limitation_own_clock_is_the_injured_persons_claim",
    "HKRules.Rules.Cap347.LimitationForum.limitation_ordinary_period_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_disability_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_only_section_22_left_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_out_of_time_at_death_exact",
    "HKRules.Rules.Cap347.LimitationForum.limitation_after_death_exact",
)
_DEBT_THEOREMS = (
    *_ACKNOWLEDGMENT_THEOREMS,
    "HKRules.Rules.Cap347.LimitationForum.limitation_debt_runs_from_the_last_acknowledgment",
)
_FORUM_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.forum_limits_follow_the_filing_date",
    "HKRules.Rules.Cap347.LimitationForum.forum_tier_honesty",
)
_MONEY_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.forum_money_exact",
    "HKRules.Rules.Cap347.LimitationForum.forum_money_option_is_always_offered",
    "HKRules.Rules.Cap347.LimitationForum.forum_giving_up_the_excess_is_exact",
    "HKRules.Rules.Cap347.LimitationForum.forum_larger_claim_never_goes_lower",
    "HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact",
)
_LAND_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.forum_land_test_exact",
    "HKRules.Rules.Cap347.LimitationForum.forum_land_exact",
)
_EQUITY_THEOREMS = (
    "HKRules.Rules.Cap347.LimitationForum.forum_equity_exact",
    "HKRules.Rules.Cap347.LimitationForum.forum_larger_claim_never_goes_lower",
    "HKRules.Rules.Cap347.LimitationForum.forum_land_test_exact",
    "HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact",
)
LIMITATION_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    kind: (*_PERIOD_THEOREMS, *theorems) for kind, theorems in {
        **dict.fromkeys(("contract", "sum_under_ordinance", "deed", "judgment", "rent_arrears"), (*_ORDINARY_THEOREMS, *_DEBT_THEOREMS)),
        **dict.fromkeys(("tort", "contribution", "personal_injury"), _ORDINARY_THEOREMS),
        **dict.fromkeys(("mortgage_principal", "mortgage_interest"), (*_SECURED_ON_LAND_THEOREMS, *_DEBT_THEOREMS)),
        "negligence_no_injury": _NEGLIGENCE_THEOREMS,
        "penalty_under_ordinance": _PENALTY_THEOREMS,
        "recover_land": (
            *_SECURED_ON_LAND_THEOREMS, *_ACKNOWLEDGMENT_THEOREMS,
            "HKRules.Rules.Cap347.LimitationForum.limitation_land_is_never_revived",
        ),
        "estate_of_injured_person": (
            *_DEATH_THEOREMS,
            "HKRules.Rules.Cap347.LimitationForum.limitation_estate_with_only_section_22",
        ),
        "fatal_accident_dependant": (
            *_DEATH_THEOREMS,
            "HKRules.Rules.Cap347.LimitationForum.limitation_disabled_dependant_exact",
            "HKRules.Rules.Cap347.LimitationForum.limitation_dependant_disability_continues",
        ),
    }.items()
}
FORUM_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    kind: (*_FORUM_THEOREMS, *theorems) for kind, theorems in {
        **dict.fromkeys(("money", "sum_under_ordinance"), _MONEY_THEOREMS),
        "recovery_of_land": (
            *_LAND_THEOREMS,
            "HKRules.Rules.Cap347.LimitationForum.forum_disputed_title_exact",
        ),
        "land_title": _LAND_THEOREMS,
        "equity": _EQUITY_THEOREMS,
    }.items()
}

_DAY = {"type": "string", "format": "date"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_FIELDS: dict[str, dict[str, Any]] = {
    "limitation": {
        "claim_type": {
            "type": "string", "enum": list(CLAIM_FIELDS),
            "description": "contract: a debt or other claim under a contract that is not a deed. deed: a claim on a deed, but use rent_arrears or "
                           "mortgage_interest for those sums even if a deed provides for them. tort: no injury and not negligence, such as "
                           "trespass or defamation. negligence_no_injury: negligence that caused only financial loss or property damage. If it was "
                           "also a breach of contract, check contract too, because the periods differ. personal_injury: negligence, nuisance or "
                           "breach of duty that injured someone, even if there was a contract. Use it also for a deliberate injury, or for "
                           "defamation that caused an illness: the courts have not agreed whether 3 or 6 years apply, so work to 3. "
                           "estate_of_injured_person: the claim an injured person left to their estate. fatal_accident_dependant: a dependant's claim "
                           "under Cap. 22, one dependant at a time. contribution: from another person liable for the same damage (Cap. 377). "
                           "recover_land: not for the Government, which has 60 years. mortgage_principal and mortgage_interest: money secured on "
                           "land. judgment: a new action on a judgment, or a proceeding to enforce it, such as a bankruptcy petition or a charging "
                           "order. sum_under_ordinance and penalty_under_ordinance: only if that Ordinance sets no time limit of its own.",
        },
        "accrual_date": {
            **_DAY,
            "description": "The date the right to sue arose. contract or deed: the date of the breach or, for a payment that was not made, the last "
                           "day for payment. For a loan with no repayment date, or repayable on demand, the date of the loan, unless the contract "
                           "makes a demand a condition of repayment. tort or negligence: the date the damage happened, which can be later than the "
                           "negligent act. Any claim about an injury: the date of the injury. contribution: the date of the judgment or award, or of "
                           "the agreement on the sum to be paid. judgment: the date it became enforceable. recover_land: the date the other "
                           "person took possession without permission. rent_arrears, mortgage_principal or mortgage_interest: the due date of that "
                           "sum. sum_under_ordinance or penalty_under_ordinance: the date it first became recoverable. Do not change an early date "
                           "to one this tool accepts.",
        },
        _START: {
            "type": "boolean",
            "description": "True if the right arose at the very start of accrual_date, for example because the time for doing something ended at "
                           "midnight. The period then ends a day earlier. Not needed for a payment if accrual_date is the last day for payment.",
        },
        "knowledge_date": {
            **_DAY,
            "description": "The date the injured person, or for negligence_no_injury the claimant, first knew or should have known that the harm was "
                           "significant, what caused it and who was responsible. Omit if that was the accrual_date. If an injured "
                           "person died without knowing, give the date of death.",
        },
        "negligent_act_date": {
            **_DAY,
            "description": "For negligence_no_injury: the date of the negligent act or omission, or of the last one if there were several. It can be "
                           "after accrual_date only if an earlier one had already caused damage.",
        },
        "death_date": {**_DAY, "description": "The date the injured person died."},
        "claimant_knowledge_date": {
            **_DAY,
            "description": "After a death: the date the personal representative (the earliest one, if several) or the dependant first knew or "
                           "should have known the same facts. Omit if that was on or before the date of death.",
        },
        "discovery_date": {
            **_DAY,
            "description": "Only if the claim is based on the defendant's fraud, the defendant deliberately hid a relevant fact, or the claim is for "
                           "relief from a mistake. The date the claimant found out, or could have found out with reasonable care. For "
                           "negligence_no_injury, use it only if the defendant hid a relevant fact.",
        },
        "acknowledgment_dates": {
            "type": "array", "items": _DAY, "minItems": 1, "maxItems": MAX_ACKNOWLEDGMENTS,
            "description": "Only for a debt or other fixed sum, not for damages the court must assess, and for recover_land. Every date from "
                           "accrual_date on, earliest first, on which the person liable or their agent acknowledged the claim in signed writing, or paid part of the debt or "
                           "interest on it, to the claimant or the claimant's agent. Give them all: one made in time counts for more than one made "
                           "too late. It must admit that the claim is still owed, and an apology does not count. For recover_land, only signed "
                           "acknowledgments of the owner's title by the person in possession. For rent_arrears and mortgage_interest, only written "
                           "acknowledgments, not part payments.",
        },
        "disability_from": {
            **_DAY,
            "description": "If the claimant was a child or of unsound mind: the date that began. For a child, the date of birth. For "
                           "fatal_accident_dependant, this is about the dependant.",
        },
        "disability_until": {
            **_DAY,
            "description": "The first day the claimant was no longer under that disability, or the date of death if earlier. For a child, the 18th "
                           "birthday, even if it is in the future. Omit if a mental disability continues.",
        },
        "injured_disability_from": {
            **_DAY,
            "description": "After a death: if the injured person was a child or of unsound mind when they were injured, the date that began. For a "
                           "child, the date of birth.",
        },
        "injured_disability_until": {
            **_DAY,
            "description": "The first day the injured person was no longer under that disability. For a child, the 18th birthday. Omit if they died "
                           "before that.",
        },
        "assessment_date": {
            **_DAY, "description": "The date the claim was or will be issued by the court. For a claim not yet issued, usually today.",
        },
    },
    "forum": {
        "proceeding_type": {
            "type": "string", "enum": list(FORUM_FIELDS),
            "description": "money: a claim for money in contract, quasi-contract or tort. For wages and other employment claims, use "
                           "hk_employment_tribunal_eval. sum_under_ordinance: a sum an Ordinance makes recoverable, unless "
                           "it names another court. recovery_of_land: possession of land. land_title: a claim only about who owns an interest "
                           "in land, including an easement or licence. equity: one of the proceedings in Cap. 336 "
                           "s. 37(1), such as an estate, a trust, a mortgage or charge, specific performance or "
                           "rescission of an agreement for property, ending a partnership, or relief against fraud or mistake.",
        },
        "filing_date": {**_DAY, "description": "The date the claim is issued, from 2003-12-01. Usually today."},
        "claim_cents": {
            **_CENTS,
            "description": "In HK cents. money or sum_under_ordinance: the amount claimed, before admitted_deductions_cents and without interest or "
                           "costs. equity: the value of the estate, fund, partnership or infant's property, the sum owing under the "
                           "mortgage, the purchase price, the value of the property to be leased, or the loss, as the case may be.",
        },
        "admitted_deductions_cents": {
            **_CENTS,
            "description": "For money: the total, in HK cents, of any set-off or debt, employees' compensation already paid, and reduction for "
                           "contributory negligence that the claimant admits in the claim.",
        },
        "other_relief": {
            "type": "boolean", "description": "True if the claim also asks for something other than money and costs, such as an injunction.",
        },
        "small_claims_excluded": {
            "type": "boolean",
            "description": "For money: true for defamation, a maintenance agreement, a licensed money lender's claim on a loan, a dispute the "
                           "Estate Agents Authority is dealing with, or the costs of a dispute that never reached the tribunal.",
        },
        "land_involved": {
            "type": "string", "enum": list(LAND_INVOLVED),
            "description": "For equity: whether the proceedings relate to land.",
        },
        "non_land_cents": {**_CENTS, "description": "For equity with land_involved partly: the part of claim_cents that does not relate to land."},
        "land_title_in_question": {
            "type": "boolean",
            "description": "True if the case will also decide who owns an interest in land, including an easement or licence. Then give "
                           "rateable_value_cents.",
        },
        "annual_rent_cents": {**_CENTS, "description": "The rent of the land for a year, in HK cents. Omit it only if the land is not let."},
        "rateable_value_cents": {**_CENTS, "description": "The rateable value of the land under Cap. 116, in HK cents. For an easement or "
                                                         "licence, of the land over which it is claimed."},
        "annual_value_cents": {**_CENTS, "description": "The annual value of the same land, in HK cents, if known."},
    },
}
_REQUIRED = {"limitation": ("claim_type", "accrual_date"), "forum": ("proceeding_type", "filing_date")}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong civil claims. limitation: the last day to sue under the Limitation Ordinance (Cap. 347), with later knowledge, "
                   "disability, fraud or concealment, and acknowledgments or part payments. forum: whether the Small Claims Tribunal, the District "
                   "Court or the Court of First Instance hears the claim, with the limits in force since 1 December 2003 and 3 December 2018. "
                   "Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], field: str, first: str = FIRST_DATE) -> date | None:
    if field not in args:
        return None
    day = req_iso_date(args[field], field)
    if not first <= args[field] <= LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be from {first} to {LAST_DATE}.")
    return day


def _dates_in_order(raw: Any, field: str) -> list[date]:
    if raw is None:
        return []
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ACKNOWLEDGMENTS:
        raise ValueError(f"{field} must be a list of 1 to {MAX_ACKNOWLEDGMENTS} dates.")
    days = [_date({field: item}, field) for item in raw]
    if any(after <= before for before, after in zip(days, days[1:])):
        raise ValueError(f"{field} must be in order, earliest first, without repeats.")
    return days


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def _check_fields(kind: str, given: set[str], allowed: tuple[str, ...], required: tuple[str, ...]) -> None:
    if wrong := sorted(given - set(allowed)):
        raise ValueError(f"This tool does not take these fields for {kind}: {', '.join(wrong)}.")
    if missing := [field for field in required if field not in given]:
        raise ValueError(f"Missing for {kind}: {', '.join(missing)}.")


# --- Limitation ------------------------------------------------------------------------------------


class _End(NamedTuple):
    """The last day of a period. `later` differs from `day` only when it is unclear whether the first day counts."""

    day: date
    later: date


NO_END = _End(date(9999, 1, 1), date(9999, 1, 1))


def _years(start: date, years: int, at_start_of_day: bool = False) -> _End:
    """The end of a period of `years` from `start`. The first day does not count, unless the right arose as that day began."""
    year = start.year + years
    same_date = date(year, start.month, min(start.day, monthrange(year, start.month)[1]))
    if not at_start_of_day:
        return _End(same_date, same_date)
    no_such_date = start.month == 2 and start.day == 29 and not isleap(year)
    return _End(same_date if no_such_date else same_date - timedelta(days=1), same_date)


def _latest(*ends: _End) -> _End:
    return _End(max(end.day for end in ends), max(end.later for end in ends))


def _earliest(*ends: _End) -> _End:
    return _End(min(end.day for end in ends), min(end.later for end in ends))


class _Calendar:
    """The days on which the court offices are open, as far as the holidays are on file."""

    def __init__(self, closures: list[dict[str, str]]) -> None:
        from hk_rules_mcp import mcp_server

        self.holidays, self.covered, self.closures = mcp_server.load_holidays(), mcp_server.load_holiday_coverage_years(), closures

    def closed(self, day: date) -> bool:
        return day.weekday() >= SATURDAY or day.isoformat() in self.holidays

    def nearest_open(self, day: date, step: int) -> date:
        while self.closed(day):
            day += timedelta(days=step)
        return day

    def on_file(self, *days: date) -> bool:
        return {day.year for day in days} <= self.covered

    def long_closure(self, day: date) -> dict[str, str] | None:
        """The long closure that `day` is in. A weekend or holiday straight after a closure belongs to it, as the offices had not opened again."""
        days = (day.isoformat(), self.nearest_open(day, -1).isoformat())
        return next((c for c in self.closures if any(c["from"] <= d <= c["to"] for d in days)), None)

    def possible_end(self, *days: date) -> date:
        """The latest day to which closed offices could have carried a period that ended on one of `days`."""
        return max(self._carried_to(day) for day in days)

    def _carried_to(self, day: date) -> date:
        # The holiday file does not show the long closures, so look for them first.
        if closure := self.long_closure(day):
            return date.fromisoformat(closure["to"]) + timedelta(days=UNSURE_DAYS)
        found = self.nearest_open(day, 1)
        return found if self.on_file(day, found) else day + timedelta(days=UNSURE_DAYS)


class _Clock:
    """One limitation calculation: `end` is None while time has not started to run out (a continuing disability)."""

    def __init__(self, kind: str, rule: dict[str, Any], days: dict[str, date | None], at_start: bool,
                 is_fresh: bool = False) -> None:
        """`is_fresh`: accrual_date is the date of an acknowledgment, not the day the right first arose."""
        self.is_fresh, self.at_start = is_fresh, at_start
        self.kind, self.rule, self.claim, self.days = kind, rule, rule["claims"][kind], days
        self.notes: list[str] = []
        self.unsure = False
        self.only_section_22 = False  # The claim of an estate that has only what s. 22 allows.
        self.arguable_until: _End | None = None  # A later end that an unsettled point of law would allow.
        self.sections = [self.claim["section"]]
        self.end = self._run(days["accrual_date"])

    def _run(self, accrual: date) -> _End | None:
        knowledge, discovery = self.days["knowledge_date"], self.days["discovery_date"]
        self.runs_from, self.reason = accrual, "accrual_date"
        if self.kind == "personal_injury" and knowledge and knowledge > accrual:
            self.runs_from, self.reason = knowledge, "knowledge_date"
        if discovery and discovery > self.runs_from:
            self.runs_from, self.reason = discovery, "discovery_date"
            self.sections.append("26(1)")
        end = _years(self.runs_from, self.claim["years"], self.at_start and self.reason == "accrual_date")
        if self.kind == "negligence_no_injury":
            return self._negligence(accrual, end)
        return self._disability(accrual, end)

    def _negligence(self, accrual: date, six_years: _End) -> _End | None:
        found = self.days["discovery_date"]
        still_hidden = found is not None and found > accrual
        if self.days["negligent_act_date"] > accrual and not still_hidden:
            self.unsure = True
            self.notes.append("negligent_act_date is after accrual_date, so check both dates. That is possible if there were several acts and an "
                              "earlier one had already caused damage: the 15 years run from the last act that caused at least part of the damage "
                              "claimed (s. 32(1)). If a later act caused separate damage, check that as another claim, with its own accrual_date.")
        if found:
            self.sections.append("26(6)")
            if still_hidden:  # Otherwise that is not settled: see _first_clock.
                self.notes.append("Because the defendant hid a relevant fact, the 3-year and 15-year rules in ss. 31 and 32 do not apply (s. 26(6)).")
            return self._disability(accrual, six_years)
        knowledge, end = self.days["knowledge_date"], six_years
        late = None
        if knowledge:
            three_years = _years(knowledge, self.rule["negligence_knowledge_years"])
            if knowledge > accrual:
                self.sections[0] = "31(4)(a)"
            if three_years.day > six_years.day:
                end, late, self.runs_from, self.reason = three_years, knowledge, knowledge, "knowledge_date"
                self.sections[0] = "31(4)(b)"
        extended = self._disability(accrual, end, late)
        longstop = _years(self.days["negligent_act_date"], self.rule["negligence_longstop_years"])
        # The 15 years end on one day. If the other period could end a day later than that, they decide.
        if extended and extended.later <= longstop.day:
            return extended
        self.runs_from, self.reason, self.sections = self.days["negligent_act_date"], "negligent_act_date", ["32(1)"]
        self.notes.append("The claim must be brought within 15 years of the last negligent act, even if the damage or the facts came to light later "
                          "(s. 32).")
        # s. 22 allows its 6 years even if the ordinary period has ended, or ends later, so compare them with the 15 years only.
        ended = self.days["disability_until"]
        by_section_22 = _years(ended, self.claim["after_disability_years"], at_start_of_day=True) if ended else NO_END
        if self._disabled_on(accrual) and by_section_22.later > longstop.day:
            self.unsure, self.arguable_until = True, by_section_22
            self.notes.append("Without the 15-year limit, s. 22 would allow more time because of the disability. No decision was found on which "
                              "of the two prevails, so the earlier date is given.")
        return longstop

    def _disabled_on(self, day: date) -> bool:
        began, ended = self.days["disability_from"], self.days["disability_until"]
        return bool(began and began <= day and (ended is None or day < ended))

    def _disability(self, accrual: date, end: _End, late_knowledge: date | None = None) -> _End | None:
        ended = self.days["disability_until"]
        if self.days["disability_from"] is None:
            return end
        if self._disabled_on(accrual):
            section, years = "22(1)", self.claim["after_disability_years"]
        elif late_knowledge and self._disabled_on(late_knowledge):
            section, years = "22A", self.rule["negligence_after_disability_at_knowledge_years"]
        else:
            if not self.is_fresh:
                self.notes.append("The disability did not exist on the day the right to sue arose, so it does not extend the period (s. 22).")
            return end
        # A person comes of age at the start of the birthday (Cap. 410 s. 5), so that day counts.
        extra = _years(ended, years, at_start_of_day=True) if ended else None
        if self.kind in SECURED_ON_LAND:
            # The 30 years run from the same event as the ordinary period, in the same words, so they count its first day in the same way.
            cap = _years(accrual, self.rule["land_disability_cap_years"], self.at_start)
            if extra is None or cap < extra:  # Earlier on at least one way of counting the first day, and later on neither.
                extra = cap
                self.notes.append("A disability cannot extend a claim for land, or for money charged on land, beyond 30 years (s. 22(1)(c)).")
        if extra and extra.day <= end.day:
            return _latest(end, extra)
        if self.kind == "penalty_under_ordinance":
            self.unsure, self.arguable_until = True, extra or NO_END
            until = f"to {extra.day.isoformat()}" if extra else "until 6 years after it ends"
            if extra and extra.day != extra.later:
                until += f", or to {extra.later.isoformat()} if its first day does not count"
            self.notes.append(f"If the claimant is an aggrieved party, the disability extends the period {until} (s. 22(1)(d)). Otherwise it does not.")
            return end
        self.sections.append(section)
        if self.kind in SECURED_ON_LAND and extra == cap:
            self.runs_from, self.reason = accrual, "accrual_date"
        else:
            self.runs_from, self.reason = ended, "disability_until" if ended else None
        return extra


def _other_end(given: _End, other: _End) -> str:
    """When the period ends on the other reading. If only its later day differs from the date given, that is the day to name."""
    if other.day == other.later:
        return f"ends on {other.day.isoformat()}."
    if other.day == given.day:
        return f"ends on {other.later.isoformat()}, if its first day does not count."
    return f"ends on {other.day.isoformat()}, or on {other.later.isoformat()} if its first day does not count."


def _first_clock(kind: str, rule: dict[str, Any], days: dict[str, date | None], at_start: bool) -> _Clock:
    """The clock from accrual_date. If a hidden fact was found by then, it is not settled whether ss. 31 and 32 apply to a negligence claim."""
    without = _Clock(kind, rule, days, at_start)
    if kind != "negligence_no_injury" or days["discovery_date"] is None or days["discovery_date"] > days["accrual_date"]:
        return without
    applied = _Clock(kind, rule, {**days, "discovery_date": None}, at_start)
    applied.sections.append("26(6)")
    clock, other = (without, applied) if (without.end or NO_END) < (applied.end or NO_END) else (applied, without)
    note = ("The claimant had found the hidden fact by the day the right to sue arose. No decision was found on whether s. 26(6) then still removes "
            "the 3-year and 15-year rules in ss. 31 and 32")
    if clock.end == other.end:
        clock.notes.append(f"{note}, but the period ends on the same day either way.")
    else:
        # If s. 22 is in doubt against the 15 years, the end without them is at least as late as what s. 22 allows, so that date is not lost.
        clock.unsure, clock.arguable_until = True, other.end or NO_END
        clock.notes.append(f"{note}, so the earlier date is given. Otherwise the period "
                           + (_other_end(clock.end, other.end) if other.end else "does not end while the disability continues."))
    return clock


def _acknowledged(kind: str, rule: dict[str, Any], days: dict[str, date | None], made: list[date], at_start: bool,
                  calendar: _Calendar) -> tuple[_Clock, bool]:
    """The clock after each acknowledgment or part payment in turn, and whether any of them revived a claim already out of time."""
    clock, revived = _first_clock(kind, rule, days, at_start), False
    for number, day in enumerate(made):
        too_late = clock.end is not None and day > clock.end.day
        again = _Clock(kind, rule, {**days, "accrual_date": day}, False, is_fresh=True)
        if too_late and kind == "recover_land":
            clock.notes.append(f"The acknowledgment of {day.isoformat()} came after the owner's title had ended, so it does not start time again "
                               "(ss. 17 and 23(1)).")
            if day <= calendar.possible_end(*clock.end):
                # If it did count, the later acknowledgments could count too.
                end = _acknowledged(kind, rule, {**days, "accrual_date": day}, made[number + 1:], False, calendar)[0].end
                clock.unsure, clock.arguable_until = True, end or NO_END
                clock.notes.append("It came so soon after the period that it could count if the period was carried on past days when the court "
                                   "offices were closed, or if its first day did not count.")
            return clock, False
        if clock.end is None or (again.end and again.end.day <= clock.end.day):
            continue
        if again.reason == "accrual_date":
            again.reason = "acknowledgment_dates"
        again.sections.append("23(1)" if kind == "recover_land" else "23(3)")
        clock, revived = again, revived or too_late
    if revived:
        clock.notes.append("The claim was out of time before one of these dates, but in Hong Kong a later acknowledgment or part payment revives a "
                           "debt (s. 23(3)). An acknowledgment binds only the person who made it and their successors, and a payment after the period "
                           "binds only the payer and their successors (s. 25(5) and (6)).")
    if kind == "judgment" and "23(3)" in clock.sections:
        clock.unsure = True
        clock.notes.append("This assumes that s. 23(3) applies to a judgment debt. The court considered an acknowledgment of one in [2019] HKCFI "
                           "2888, but held that the letter did not acknowledge the debt.")
    return clock, revived


def _after_death(kind: str, rule: dict[str, Any], days: dict[str, date | None], calendar: _Calendar) -> tuple[_Clock, bool]:
    """The clock after an injured person's death, and whether the person was already out of time when they died."""
    death, ended = days["death_date"], days["injured_disability_until"]
    if death < days["accrual_date"]:
        raise ValueError("death_date must not be before accrual_date.")
    if days["knowledge_date"] and days["knowledge_date"] > death:
        raise ValueError("knowledge_date is about the injured person, so it must not be after death_date. If they died without knowing, give the "
                         "death_date as knowledge_date. Do not leave it out.")
    if ended and ended > death:
        raise ValueError("Omit injured_disability_until if the injured person died before that date.")
    own_days = {**days, "disability_from": days["injured_disability_from"], "disability_until": ended}
    own = _Clock("personal_injury", rule, own_days, False)
    if own.end and death > own.end.day:
        own.sections.append("28(2)" if kind == "fatal_accident_dependant" else "27(5)")
        own.notes.append("The injured person was already out of time when they died, so this claim is out of time too"
                         + (" (s. 28(2))." if kind == "fatal_accident_dependant" else "."))
        if days["injured_disability_from"] is None:
            own.unsure = True
            own.notes.append("If they were a child or of unsound mind when they were injured, give injured_disability_from: this claim may then be in "
                             "time (s. 22).")
        if death <= calendar.possible_end(*own.end):
            end = _from_death(kind, rule, days, own).end
            own.unsure, own.arguable_until = True, end or NO_END
            own.notes.append("They died so soon after the period that they may still have been in time, if it was carried on past days when the court "
                             "offices were closed or if its first day did not count.")
        return own, True
    return _from_death(kind, rule, days, own), False


def _from_death(kind: str, rule: dict[str, Any], days: dict[str, date | None], own: _Clock) -> _Clock:
    """The clock from the death of an injured person whose own clock, `own`, had not run out."""
    death, ended = days["death_date"], days["injured_disability_until"]
    clock = _Clock(kind, rule, {**days, "accrual_date": death, "knowledge_date": None}, False)
    known = days["claimant_knowledge_date"]
    if known and known > death:
        by_knowledge = _years(known, clock.claim["years"])
        if clock.end and by_knowledge.day > clock.end.day:
            clock.end, clock.runs_from, clock.reason = by_knowledge, known, "claimant_knowledge_date"
            clock.sections = [clock.claim["section"]]
    if clock.reason == "accrual_date":
        clock.reason = "death_date"
    if kind == "estate_of_injured_person" and "22(1)" in own.sections:
        # s. 27(5) needs a death within the ordinary 3 years. After that, only s. 22 is left: 3 years from the end of the disability or the death.
        ordinary = _Clock("personal_injury", rule, {**days, "disability_from": None, "disability_until": None}, False).end
        if death > ordinary.day:
            clock.end, clock.sections = own.end or _years(death, own.claim["after_disability_years"]), own.sections
            clock.runs_from, clock.reason = (ended, "injured_disability_until") if ended else (death, "death_date")
            clock.only_section_22 = True
    return clock


def _limitation(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    rule = facts["limitation"]
    calendar = _Calendar(rule["registry_closures"])
    kind = req_enum(args, "claim_type", tuple(CLAIM_FIELDS))
    _check_fields(kind, set(args), (*_COMMON, *CLAIM_FIELDS[kind]), CLAIM_REQUIRED.get(kind, ()))
    first = rule["injury_accrual_from" if kind in INJURY else "other_accrual_from"]
    days = {field: _date(args, field) for field, schema in _FIELDS["limitation"].items() if schema.get("format") == "date"}
    accrual, today = days["accrual_date"], days["assessment_date"]
    if accrual.isoformat() < first:
        raise ValueError(f"accrual_date must be from {first} for {kind}. Claims that arose earlier are not covered. Do not enter a later date "
                         "instead.")
    if today and today < accrual:
        raise ValueError("assessment_date must not be before accrual_date.")
    for whose in ("", "injured_"):
        began, ended = days[f"{whose}disability_from"], days[f"{whose}disability_until"]
        if ended and not began:
            raise ValueError(f"{whose}disability_until needs {whose}disability_from.")
        if ended and ended <= began:
            raise ValueError(f"{whose}disability_until must be after {whose}disability_from.")
    made = _dates_in_order(args.get("acknowledgment_dates"), "acknowledgment_dates")
    if made and made[0] < accrual:
        raise ValueError("Leave out acknowledgment_dates before accrual_date. They do not affect the period.")
    if today and made and made[-1] > today:
        raise ValueError("Leave out acknowledgment_dates after assessment_date.")
    if today and days["death_date"] and days["death_date"] > today:
        raise ValueError("death_date must not be after assessment_date.")
    if today and days["negligent_act_date"] and days["negligent_act_date"] > today:
        raise ValueError("negligent_act_date must not be after assessment_date. If there were several acts, give the last one before the claim is "
                         "issued.")
    # After a death, knowledge_date is about the injured person, and _after_death checks it against death_date.
    for field in ("claimant_knowledge_date",) if kind in AFTER_DEATH else ("knowledge_date", "discovery_date"):
        if today and days[field] and days[field] > today:
            raise ValueError(f"{field} must not be after assessment_date. If the claimant still did not know when the claim was issued, give the "
                             f"assessment_date as {field}. Do not leave it out.")
    at_start = req_bool(args, _START, default=False)

    revived = barred = False
    if kind in AFTER_DEATH:
        clock, barred = _after_death(kind, rule, days, calendar)
    else:
        clock, revived = _acknowledged(kind, rule, days, made, at_start, calendar)

    end, notes = clock.end, clock.notes
    file_by = extended = status = days_left = None
    unsure = clock.unsure
    if barred:
        possible = clock.arguable_until and (today is None or today <= calendar.possible_end(*clock.arguable_until))
        status = "unclear" if possible else "expired"
    elif end is None:
        status = "in_time"
        notes.append("Time does not run out while the disability continues. The period starts when it ends or the person dies (s. 22(1)).")
    else:
        last_sure, last_possible = calendar.nearest_open(end.day, -1), calendar.possible_end(*end)
        closure = calendar.long_closure(end.day) or calendar.long_closure(end.later)
        on_file = not closure and calendar.on_file(last_sure, end.day, end.later, last_possible)
        if today:
            if clock.arguable_until:
                last_possible = max(last_possible, calendar.possible_end(*clock.arguable_until))
            status = "in_time" if today <= last_sure else "unclear" if today <= last_possible else "expired"
            days_left = (last_sure - today).days if status == "in_time" else None
        if on_file:
            file_by, extended = last_sure, calendar.nearest_open(end.later, 1)
            unsure |= file_by != extended
            if calendar.closed(end.day) and status != "expired":
                notes.append(f"The court offices are closed on {end.day.isoformat()}. Cap. 1 s. 71(1A) appears to carry the period on to the "
                             "next day they open, but no decision was found that applies it to Cap. 347. A claim filed after "
                             f"{file_by.isoformat()} may be late.")
        else:
            unsure |= status != "expired"
            if closure:
                unsure = True
                notes.append(f"Some or all of the court registries were closed for most business from {closure['from']} to about "
                             f"{closure['to']}, and the dates could differ between courts. Cap. 1 s. 71(1A) may have carried the period on to the day "
                             "the registry reopened. But in some closures the registries still took urgent documents, and in 2022 these included "
                             "claims about to run out of time.")
            elif status != "expired":
                notes.append(f"{end.day.isoformat()} is a {end.day.strftime('%A')}. The public holidays for that time are not on file. If the court "
                             "offices are closed that day, file before it.")
        if end.day != end.later:
            notes.append("The period is taken to include its first day, because the right may have arisen, or the disability may have ended, as that "
                         f"day began ([2021] UKSC 19). Otherwise it would end on {end.later.isoformat()}. In HCPI 22/2012 the court used the later "
                         "date for a person who had come of age, but did not discuss the point.")
    if kind in ("personal_injury", *AFTER_DEATH) and "knowledge_date" not in args:
        notes.append("This assumes that the injured person knew on the day of the injury that it was significant, what caused it and who was "
                     "responsible.")
    if clock.only_section_22:
        notes.append("The injured person died after the ordinary 3 years, so only s. 22 leaves time to claim, and claimant_knowledge_date makes no "
                     "difference.")
    elif kind in AFTER_DEATH and "claimant_knowledge_date" not in args and not barred:
        notes.append("This assumes that the claimant knew the same facts by the date of death.")
    if days["discovery_date"]:
        notes.append("Property that an innocent buyer has since bought cannot be claimed from that buyer by relying on s. 26 (s. 26(4)).")
    if kind == "judgment":
        notes.append("Interest on the judgment debt can be recovered only for 6 years from the date it fell due (s. 4(4)).")

    out_of_time = status in ("expired", "unclear")
    return {
        "claim_type": kind,
        "period_ends": _iso(end.day) if end else None,
        "file_by": _iso(file_by),
        "last_day_if_extended": _iso(extended),
        "status": status,
        "days_left": days_left,
        "years": clock.claim["years"],
        "time_runs_from": _iso(clock.runs_from),
        "time_runs_from_field": clock.reason,
        "sections": [f"Cap. 347 s. {section}" for section in dict.fromkeys(clock.sections)],
        "revived_by_acknowledgment": revived,
        "title_ends_with_the_period": kind == "recover_land",
        "court_may_allow_late_claim": kind in INJURY,
        "expiry_note": (
            "When the period ends, the owner's title to the land ends too (s. 17)." if kind == "recover_land"
            else "The court may still allow a late claim if that is fair to both sides (s. 30)." if kind in INJURY
            else "A late claim is not refused automatically. The defendant has to raise the time limit as a defence."
        ) if out_of_time or kind in ("recover_land", *INJURY) else None,
        "scope_note": "A claim is brought when the court issues it, not when it is posted or served. A gale or black rainstorm warning can also "
                      "close the court offices. Another Ordinance or an international "
                      "convention may set a shorter period, and then Cap. 347 does not apply (s. 40). A contract may also set one.",
        "notes": notes,
        "verification_tier": TIER1 if unsure else TIER3,
    }, end is not None and not barred


# --- Forum -----------------------------------------------------------------------------------------


def _within(values: list[int | None], limit: int) -> bool | None:
    """Whether the least of the values is within the limit. None if the known ones are over it and another is missing."""
    known = [value for value in values if value is not None]
    if known and min(known) <= limit:
        return True
    return False if len(known) == len(values) else None


def _forum(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    kind = req_enum(args, "proceeding_type", tuple(FORUM_FIELDS))
    _check_fields(kind, set(args), ("mode", "proceeding_type", "filing_date", *FORUM_FIELDS[kind]), FORUM_REQUIRED[kind])
    regimes = facts["forum"]["regimes"]
    filed = _date(args, "filing_date", regimes[0]["from"])
    limits = [regime for regime in regimes if regime["from"] <= filed.isoformat()][-1]
    cents = {field: req_int(args, field, max_val=MAX_CENTS) if field in args else None
             for field, schema in _FIELDS["forum"].items() if schema["type"] == "integer"}
    title = req_bool(args, "land_title_in_question", default=False)
    other_relief = req_bool(args, "other_relief", default=False)
    excluded = req_bool(args, "small_claims_excluded", default=False)
    rent, rateable, annual = cents["annual_rent_cents"], cents["rateable_value_cents"], cents["annual_value_cents"]
    if title and rateable is None:
        raise ValueError("land_title_in_question needs rateable_value_cents.")
    if not title and kind not in ("recovery_of_land", "land_title") and (rent, rateable, annual) != (None, None, None):
        raise ValueError(f"For {kind}, give the rent or value of the land only with land_title_in_question true.")

    let = [] if rent is None else [rent]  # No rent means that the land is not let.
    land_limit, amount, options = limits["district_land_value_cents"], None, []
    sections, notes = [], []
    unsure = False
    district: bool | None = True
    if kind in ("money", "sum_under_ordinance"):
        amount = cents["claim_cents"] - (cents["admitted_deductions_cents"] or 0)
        if amount <= 0:
            raise ValueError("claim_cents must be more than admitted_deductions_cents.")
        sections.append("Cap. 336 s. 32" if kind == "money" else "Cap. 336 s. 33")
        limit = limits["district_money_cents"]
    elif kind in ("recovery_of_land", "land_title"):
        limit = land_limit
        sections.append("Cap. 336 s. 35" if kind == "recovery_of_land" else "Cap. 336 s. 36")
        district = _within([*let, rateable, annual], limit)
    else:
        involved = req_enum(args, "land_involved", LAND_INVOLVED)
        amount, other = cents["claim_cents"], cents["non_land_cents"]
        if (involved == "partly") != (other is not None):
            raise ValueError("Give non_land_cents if, and only if, land_involved is partly.")
        if other is not None and other > amount:
            raise ValueError("non_land_cents is part of claim_cents, so it must not be more than claim_cents.")
        if title and involved == "none":
            raise ValueError("land_title_in_question does not fit land_involved none.")
        on_land = involved == "wholly" or (involved == "partly" and other <= limits["district_equity_cents"])
        limit = limits["district_equity_land_cents" if on_land else "district_equity_cents"]
        sections.append("Cap. 336 s. 37")
    if title:
        # s. 36 looks at the lower of two values, and s. 37(4) at the least of three.
        sections.append("Cap. 336 s. 37(4)" if kind == "equity" else "Cap. 336 s. 36")
        # Either test is at least as strict as s. 35, so for recovery_of_land it replaces that one.
        by_title = _within([rateable, annual], land_limit)
        district = _within([*let, rateable, annual], land_limit) if kind == "equity" else by_title
        if district and not by_title:
            unsure = True
            notes.append("Only the rent is within the limit for land. The rent counts under s. 37(4) but not under s. 36, which also deals with "
                         "title to land, and no decision was found on which applies here. The case may belong in the Court of First Instance.")
    elif kind == "equity" and involved != "none":
        notes.append("If the case will also decide who owns land, or who may have possession of it, set land_title_in_question: the value of the land "
                     "then matters too (s. 37(4)).")
    if title and kind == "equity":
        notes.append("If the claim is only about who owns the land, use land_title: only the rateable value and the annual value count then "
                     "(Cap. 336 s. 36).")
    small_limit = limits["small_claims_cents"]
    small = kind in ("money", "sum_under_ordinance") and not other_relief and not excluded
    if district is None and not (small and amount <= small_limit):
        notes.append("The land values given are over the District Court's limit. The lowest value decides, so another value that was not given "
                     "could bring the case within it.")
        unsure = True

    if small and amount <= small_limit:
        court, sections = SMALL_CLAIMS, ["Cap. 338 s. 5 and Schedule"]
        notes.append(("If the tribunal can hear this claim, no other court may, " if title else "No other court may hear this claim, ")
                     + "except on a transfer (Cap. 338 ss. 5(2) and 7).")
        if cents["admitted_deductions_cents"]:
            notes.append("Claim only the balance in the tribunal. Cap. 338 has no rule like Cap. 336 s. 32(2) that takes admitted deductions off a "
                         "larger claim.")
    elif district and (amount is None or amount <= limit):
        court = DISTRICT
        notes.append("If this claim is started in the Court of First Instance, that court must normally transfer it to the District Court (Cap. 336 "
                     "s. 43).")
    else:
        court = FIRST_INSTANCE
    if kind in ("money", "sum_under_ordinance"):
        if small and small_limit < amount and court == DISTRICT:
            options.append({"court": SMALL_CLAIMS, "give_up_cents": amount - small_limit, "section": "Cap. 338 s. 9"})
        elif district and amount > limit:
            options.append({"court": DISTRICT, "give_up_cents": amount - limit, "section": "Cap. 336 s. 34"})
    if title and SMALL_CLAIMS in (court, *(option["court"] for option in options)):
        unsure = True
        other_court = ("the District Court" if district else "the Court of First Instance" if district is False
                       else "the District Court if the annual value is within its limit for land, and otherwise in the Court of First Instance")
        notes.append("It is not settled that the tribunal can decide who owns land. The Schedule to Cap. 338 does not exclude it, but in [2022] HKCFI "
                     "2305 (HCSA 18/2022, para. 11, in Chinese), about a flat left by someone who had died, the court said that a dispute over who owned the flat was outside the "
                     "tribunal's jurisdiction. "
                     f"If that applies, the claim belongs in {other_court} (Cap. 336 s. 36).")
    if options:
        notes.append("A claimant may give up the part of the claim over the limit to use the lower court. That part cannot be claimed later. "
                     "Splitting one claim into several does not work (Cap. 336 s. 45 and Cap. 338 s. 8).")
    if other_relief:
        notes.append("Check that the court can also grant the other relief. The District Court has separate limits for injunctions and "
                     "declarations (Cap. 336 s. 52).")
    if kind == "recovery_of_land":
        notes.append("The Lands Tribunal can also order a tenant to give up premises (Cap. 17 s. 8(6)).")
    return {
        "proceeding_type": kind,
        "court": court,
        "amount_counted_cents": amount,
        "district_court_limit_cents": limit,
        "district_court_land_value_limit_cents": land_limit if title or kind in ("recovery_of_land", "land_title") else None,
        "small_claims_limit_cents": small_limit if small else None,
        "limits_in_force_from": limits["from"],
        "if_excess_given_up": options,
        "sections": sections,
        "scope_note": "This looks only at the limits on value and the kind of claim. Labour, family, probate, admiralty, employees' compensation "
                      "and tax cases have their own courts or rules.",
        "notes": notes,
        "verification_tier": TIER1 if unsure else TIER3,
    }, False


_EVALUATORS = {"limitation": _limitation, "forum": _forum}
_KIND = {"limitation": "claim_type", "forum": "proceeding_type"}
_LEAN_THEOREMS = {"limitation": LIMITATION_LEAN_THEOREMS, "forum": FORUM_LEAN_THEOREMS}


def handle_hk_limitation_civil_forum_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - {"mode", *_FIELDS[mode]}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    if missing := [key for key in _REQUIRED[mode] if key not in arguments]:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, uses_holidays = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    return {
        "ok": True, "mode": mode, **result,
        "lean_theorems": list(_LEAN_THEOREMS[mode][result[_KIND[mode]]]) if result["verification_tier"] == TIER3 else [],
        "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if uses_holidays else [])],
    }


HANDLERS = {TOOL: handle_hk_limitation_civil_forum_eval}
