"""Cap. 486 (privacy): data access requests and fees, direct marketing (Part 6A), doxxing (s. 64) and the Commissioner's notices."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_pdpo_compliance_eval"
FACT_FILE = "facts/cap486_pdpo_compliance.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
STATUTORY_CUTOFFS = {"cap486_doxxing_offences_and_cessation_notices": "2021-10-08"}
VERIFICATION_TIER = "tier3_lean4_proved"

ACCESS_REQUEST_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap486.PdpoCompliance.dar_rollover_non_regressing_and_unblocked",
    "HKRules.Rules.Cap486.PdpoCompliance.dar_on_time_antitone_in_response",
    "HKRules.Rules.Cap486.PdpoCompliance.dar_non_holiday_saturday_does_not_roll",
    "HKRules.Rules.Cap486.PdpoCompliance.dar_refusal_mandatory_vs_discretionary",
)
ACCESS_FEE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap486.PdpoCompliance.access_fee_cap_and_excess_conservation",
    "HKRules.Rules.Cap486.PdpoCompliance.access_fee_other_form_ceiling",
)
DIRECT_MARKETING_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap486.PdpoCompliance.dm_for_gain_strictly_dominates_standard_penalty",
    "HKRules.Rules.Cap486.PdpoCompliance.dm_oral_consent_requires_timely_prior_confirmation",
    "HKRules.Rules.Cap486.PdpoCompliance.dm_provide_to_others_rejects_oral_consent",
    "HKRules.Rules.Cap486.PdpoCompliance.dm_exemption_scope_35b_vs_35d_vs_35l7",
)
DOXXING_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap486.PdpoCompliance.doxxing_two_tier_dominance_and_consent_gate",
)
NOTICE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap486.PdpoCompliance.notice_cessation_never_suspended",
    "HKRules.Rules.Cap486.PdpoCompliance.notice_enforcement_suspension_iff",
    "HKRules.Rules.Cap486.PdpoCompliance.notice_later_conviction_penalty_dominates_and_monotone",
)
_MODE_THEOREMS: dict[str, tuple[str, ...]] = {
    "access_request": ACCESS_REQUEST_LEAN_THEOREMS,
    "access_fee": ACCESS_FEE_LEAN_THEOREMS,
    "direct_marketing": DIRECT_MARKETING_LEAN_THEOREMS,
    "doxxing": DOXXING_LEAN_THEOREMS,
    "notice": NOTICE_LEAN_THEOREMS,
}

LAST_DATE = "2099-12-31"
MAX_CENTS = 10**11
MAX_DAYS = 36500
MAX_WEATHER_DATES = 30
SUNDAY = 6
MODES = ("access_request", "access_fee", "direct_marketing", "doxxing", "notice")

RESPONSES = ("complied", "told_unable", "refused")
# Ground: (section, whether the data user must or may refuse, what else it has to do).
REFUSALS = {
    "identity_not_shown": ("20(1)(a)", "must", None),
    "names_another_person": (
        "20(1)(b)", "must", "Not if that person consents. Supply whatever can be supplied without identifying them, for example by "
                            "removing names (s. 20(2)(b))."),
    "prohibited_by_law": ("20(1)(c)", "must", None),
    "not_written_in_chinese_or_english": ("20(3)(a)", "may", None),
    "cannot_locate_data": ("20(3)(b)", "may", None),
    "repeated_request": (
        "20(3)(c)", "may", "Only if there were 2 or more similar requests before it and complying is unreasonable in all the "
                           "circumstances."),
    "controlled_by_another_data_user": (
        "20(3)(d)", "may", "Still say whether the data is held, comply as far as possible (s. 20(4)), and give the other data user's "
                           "name and address (s. 21(1)(c))."),
    "not_on_specified_form": ("20(3)(e)", "may", None),
    "entitled_by_law": ("20(3)(ea)", "may", None),
    "exemption": ("20(3)(f)", "may", "The exemptions are in Part 8. This does not check whether one applies."),
    "fee_unpaid": (
        "20(3)(ea) and 28(5)", "may", "Only until the fee is paid. Ask for it early enough for the data to be supplied within the 40 "
                                      "days (AAB 17/2004)."),
}
FEES = ("access_copy", "further_copy", "refusal", "correction_request")
ACTIVITIES = ("own_use", "provide_to_others")
CONSENTS = ("none", "oral", "written")
STOPS = ("none", "data_subject", "supplier")
EXEMPTIONS = {
    "social_or_health_services": ("35B", "35I(1)"),
    "own_agent": (None, "35I(2)"),
    "used_before_april_2013": ("35D(1)", None),
    "supplier_confirmed_consent": ("35D(2)", None),
}
MINDS = ("intent", "reckless", "neither")
NOTICES = ("cessation_notice", "enforcement_notice")

_DAY = {"type": "string", "format": "date"}
_BOOL = {"type": "boolean"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_WEATHER = {
    "type": "array", "maxItems": MAX_WEATHER_DATES, "items": _DAY,
    "description": "Dates with a gale (No. 8 or above) or black rainstorm warning for any part of the day. A time limit ending on one "
                   "moves on. Sundays and public holidays are already covered.",
}

_FIELDS: dict[str, dict[str, Any]] = {
    "access_request": {
        "received_date": {**_DAY, "description": "The date the data user received the data access request."},
        "response": {
            "type": "string", "enum": list(RESPONSES),
            "description": "What the data user did, with response_date. complied: supplied a copy, or said in writing that it holds no "
                           "data. told_unable: gave written notice that it cannot comply in time and why, and supplied what it "
                           "could. "
                           "refused: gave written notice of refusal with reasons.",
        },
        "response_date": {
            **_DAY,
            "description": "The day the requestor was served with the copy or notice (ss. 29 and 68), not the day it was written.",
        },
        "refusal_ground": {
            "type": "string", "enum": list(REFUSALS), "description": "Required with a response of refused, and only then.",
        },
        "severe_weather_dates": _WEATHER,
    },
    "access_fee": {
        "fee_for": {
            "type": "string", "enum": list(FEES),
            "description": "access_copy: complying with a data access request. further_copy: another copy of data already supplied. "
                           "refusal: refusing a request. correction_request: handling a data correction request.",
        },
        "fee_cents": {**_CENTS, "description": "The fee charged or proposed."},
        "cost_cents": {
            **_CENTS,
            "description": "Required for access_copy and further_copy, and only then. For access_copy, only costs directly related to "
                           "and necessary for complying, such as copying, postage and clerical time: no overheads, legal advice or "
                           "cost of redacting exempt data. For further_copy, the administrative and other costs of that copy.",
        },
        "lowest_fee_in_other_form_cents": {
            **_CENTS,
            "description": "Only for access_copy, if the data could be supplied in more than one form: the lowest fee the data user "
                           "charges for any of them.",
        },
    },
    "direct_marketing": {
        "activity": {
            "type": "string", "enum": list(ACTIVITIES),
            "description": "own_use: the data user markets to the person itself. provide_to_others: it gives the data to someone else "
                           "for their direct marketing.",
        },
        "for_gain": {
            **_BOOL, "description": "Required for provide_to_others, and only then: provided in return for money or other property.",
        },
        "exemption": {
            "type": "string", "enum": list(EXEMPTIONS),
            "description": "Only if one applies. social_or_health_services: services of the Social Welfare Department (or subvented by "
                           "it), Hospital Authority or Department of Health, or care whose absence would likely cause serious "
                           "harm; for "
                           "provide_to_others, only without gain. own_agent: given to an agent that markets for the data user. "
                           "Check the marketing itself with own_use. "
                           "used_before_april_2013: own_use for the same class of goods or services as before 1 April 2013, "
                           "meeting all "
                           "of s. 35D(1). supplier_confirmed_consent: own_use of data whose supplier confirmed in writing that "
                           "ss. 35J "
                           "and 35K were complied with, for the class of goods or services it named.",
        },
        "informed": {
            **_BOOL,
            "description": "The person was first given everything in s. 35C(2) (own_use) or, in writing, s. 35J(2) (provide_to_others): "
                           "the intention and need for consent, kinds of data, classes of goods or services, a free channel to "
                           "reply "
                           "and, for provide_to_others, the classes of recipients and whether it is for gain.",
        },
        "consent": {
            "type": "string", "enum": list(CONSENTS),
            "description": "The person's reply. An indication of no objection counts as consent, but silence is none. A signed form with "
                           "a clear objection box left unticked normally counts as written.",
        },
        "within_consent": {
            **_BOOL,
            "description": "Required if there was consent, and only then: the data, the goods or services and any recipient are of the "
                           "kinds and classes consented to.",
        },
        "consent_date": {**_DAY, "description": "Required for own_use with oral consent, and only then."},
        "confirmation_sent_date": {
            **_DAY,
            "description": "Only for own_use with oral consent: when written confirmation of the consent was sent. Omit if it was not.",
        },
        "use_date": {**_DAY, "description": "Required for own_use with oral consent, and only then: when the data is used."},
        "told_of_right_to_stop": {
            **_BOOL,
            "description": "Required for own_use: when first using the data in direct marketing, the data user told the person that it "
                           "must stop, free of charge, if asked.",
        },
        "stop_request": {
            "type": "string", "enum": list(STOPS),
            "description": "Who asked the data user, or its marketing agent, to stop before this use or provision. "
                           "supplier: only for own_use, a written notice under s. 35L(4) from the data user that supplied the data.",
        },
        "severe_weather_dates": {**_WEATHER, "description": "Only for own_use with oral consent. " + _WEATHER["description"]},
    },
    "doxxing": {
        "disclosure_date": {**_DAY, "description": "When the personal data was disclosed, from 2021-10-08."},
        "relevant_consent": {
            **_BOOL, "description": "The person whose data it is (or the person who can consent for them) consented to the disclosure.",
        },
        "state_of_mind": {
            "type": "string", "enum": list(MINDS),
            "description": "Towards specified harm to that person or a family member: harassment, molestation, pestering, threat or "
                           "intimidation; bodily or psychological harm; reasonable concern for safety or well-being; or damage to "
                           "property. reckless: as to whether it would, or would likely, be caused.",
        },
        "harm_caused": {**_BOOL, "description": "The disclosure did cause such harm to that person or a family member."},
        "taken_from_data_user_for_gain_or_loss": {
            **_BOOL,
            "description": "The data was obtained from a data user and disclosed without that data user's consent, intending to gain money "
                           "or property or to cause the person such a loss.",
        },
    },
    "notice": {
        "notice_kind": {
            "type": "string", "enum": list(NOTICES),
            "description": "cessation_notice: to stop or restrict a doxxing disclosure (s. 66M). enforcement_notice: to remedy a "
                           "contravention by a data user (s. 50).",
        },
        "served_date": {**_DAY, "description": "The date the notice was served."},
        "urgent": {
            **_BOOL,
            "description": "Required for an enforcement_notice, and only then: the notice says that its steps must be taken as a matter "
                           "of urgency, and why (s. 50(5)).",
        },
        "appeal_date": {**_DAY, "description": "Only if an appeal was lodged with the Administrative Appeals Board: the date."},
        "offence_days": {
            "type": "integer", "minimum": 0, "maximum": MAX_DAYS,
            "description": "Only to find the highest total fine. cessation_notice: days the offence continues. enforcement_notice: days "
                           "it continues after the conviction.",
        },
        "severe_weather_dates": _WEATHER,
    },
}
_REQUIRED = {
    "access_request": ["received_date"],
    "access_fee": ["fee_for", "fee_cents"],
    "direct_marketing": ["activity", "stop_request"],
    "doxxing": ["disclosure_date", "relevant_consent", "state_of_mind", "harm_caused"],
    "notice": ["notice_kind", "served_date"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong Personal Data (Privacy) Ordinance (Cap. 486): the 40-day limit and grounds of refusal for a data access "
                   "request (access_request), its fee (access_fee), consent and penalties in direct marketing "
                   "(direct_marketing), the "
                   "doxxing offences (doxxing), and appeals and fines for the Commissioner's notices (notice). Law from 8 "
                   "October 2021. "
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
            "severe_weather_dates": {
                **_WEATHER,
                "description": "For access_request, notice, and direct_marketing with oral consent. " + _WEATHER["description"],
            },
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]

_Result = tuple[dict[str, Any], "list[date]"]


def _date(raw: Any, field: str, facts: dict[str, Any]) -> date:
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    if raw < facts["law_from"]:
        raise ValueError(f"{field} must be on or after {facts['law_from']}. Earlier law, with other offences, is not covered.")
    return day


def _only_when(args: dict[str, Any], field: str, wanted: bool, when: str) -> None:
    if (field in args) != wanted:
        raise ValueError(f"Supply {field} {when}, and only then.")


def _time_limit(args: dict[str, Any], facts: dict[str, Any], start: date, days: int) -> tuple[date, date, dict[str, Any]]:
    """The last day counted, and the last day allowed: it moves on from a holiday or severe weather day (Cap. 1 s. 71(1))."""
    from hk_rules_mcp import mcp_server

    raw = args.get("severe_weather_dates", [])
    if not isinstance(raw, list) or len(raw) > MAX_WEATHER_DATES:
        raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
    closed = {_date(day, "severe_weather_dates", facts).isoformat() for day in raw} | mcp_server.load_holidays().keys()
    counted = last = start + timedelta(days=days)
    while last.weekday() == SUNDAY or last.isoformat() in closed:
        last += timedelta(days=1)
    note = {} if "severe_weather_dates" in args else {
        "severe_weather_note": f"Assumes no gale (No. 8 or above) or black rainstorm warning on {last.isoformat()}. A warning on any "
                               "part of that day extends the time (Cap. 1 s. 71(1)(b)).",
    }
    return counted, last, note


def _access_request(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    received = _date(args["received_date"], "received_date", facts)
    counted, last, weather = _time_limit(args, facts, received, facts["access_request_days"])
    _only_when(args, "response_date", "response" in args, "with response")
    response = req_enum(args, "response", RESPONSES) if "response" in args else None
    _only_when(args, "refusal_ground", response == "refused", "with a response of refused")
    result: dict[str, Any] = {
        "rule_id": "cap486.access_request",
        "section": "19, 20 and 21",
        "received_date": received.isoformat(),
        "day_40": counted.isoformat(),
        "last_date": last.isoformat(),
        "status": "awaiting_response",
        "on_time": None,
        "days_late": None,
        "refusal": None,
    }
    if response:
        given = _date(args["response_date"], "response_date", facts)
        if given < received:
            raise ValueError("response_date is before received_date.")
        on_time = given <= last
        result.update({
            "status": {"complied": "complied", "told_unable": "must_still_comply", "refused": "refused"}[response],
            "on_time": on_time,
            "days_late": max(0, (given - last).days),
        })
    if response == "told_unable":
        result["next_step"] = "Comply in full as soon as practicable after the time limit (s. 19(2)(b)). The Ordinance sets no new date."
    if response == "refused":
        section, duty, condition = REFUSALS[req_enum(args, "refusal_ground", tuple(REFUSALS))]
        result["refusal"] = {"section": section, "data_user": f"{duty}_refuse", **({"condition": condition} if condition else {})}
        result["next_step"] = (
            f"Record the reasons in the log book on or before giving the notice, and keep the entry for {facts['refusal_log_years']} "
            "years (s. 27).")
    return {
        **result,
        "breach_max_fine_cents": facts["access_breach_max_fine_cents"],
        "time_note": "40 days after the request is received, not counting that day. They are calendar days, not working days, but a last "
                     "day that is a Sunday, public holiday, gale or black rainstorm warning day moves to the next day that is "
                     "not (Cap. "
                     "1 s. 71(1)).",
        **weather,
        "breach_note": "The fine is the maximum (level 3) for a breach of ss. 19 to 21 without reasonable excuse (s. 64A). A late answer "
                       "does not end the duty to comply.",
        "scope_note": "This does not check that the request is valid or that a ground of refusal is made out. The Police may answer "
                      "orally that there is no criminal conviction record (s. 19(1A)).",
    }, [counted, last]


def _access_fee(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    kind = req_enum(args, "fee_for", FEES)
    fee = req_int(args, "fee_cents", max_val=MAX_CENTS)
    _only_when(args, "cost_cents", kind in ("access_copy", "further_copy"), "for access_copy or further_copy")
    if "lowest_fee_in_other_form_cents" in args and kind != "access_copy":
        raise ValueError("lowest_fee_in_other_form_cents applies only to access_copy.")
    limit = req_int(args, "cost_cents", default=0, max_val=MAX_CENTS)
    if "lowest_fee_in_other_form_cents" in args:
        limit = min(limit, req_int(args, "lowest_fee_in_other_form_cents", max_val=MAX_CENTS))
    section, basis = {
        "access_copy": ("28(2)-(5)", "Not excessive (s. 28(3)), and no higher than the lowest fee for another form (s. 28(4)). The "
                                     "Ordinance does not define excessive. The Administrative Appeals Board allows only costs "
                                     "directly "
                                     "related to and necessary for complying (AAB 37/2009), by the cheapest way available (AAB "
                                     "52/2011)."),
        "further_copy": ("28(6)", "No more than the administrative and other costs of supplying the further copy."),
        "refusal": ("28(1)", "No fee is allowed for refusing a request."),
        "correction_request": ("28(1)", "No fee is allowed for a data correction request, whether the data user complies or refuses."),
    }[kind]
    return {
        "rule_id": "cap486.access_fee",
        "section": section,
        "fee_for": kind,
        "fee_can_be_charged": kind in ("access_copy", "further_copy"),
        "max_fee_cents": limit,
        "within_limit": fee <= limit,
        "excess_cents": max(0, fee - limit),
        "can_wait_for_payment": kind == "access_copy" and fee <= limit,
        "basis": basis,
        "breach_max_fine_cents": facts["access_breach_max_fine_cents"],
        "timing_note": "The data user may wait for payment of a proper fee before complying (s. 28(5)). It should give notice of the fee early enough to be "
                       "paid, and the data supplied, within the 40 days (AAB 17/2004). The Commissioner's guidance is to do so "
                       "as soon as "
                       "possible and within those 40 days. s. 28 itself sets no date.",
    }, []


def _direct_marketing(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    own = req_enum(args, "activity", ACTIVITIES) == "own_use"
    _only_when(args, "for_gain", not own, "for provide_to_others")
    gain = req_bool(args, "for_gain", default=False)
    stop = req_enum(args, "stop_request", STOPS)
    if stop == "supplier" and not own:
        raise ValueError("A stop_request from the supplier applies only to own_use.")
    _only_when(args, "told_of_right_to_stop", own, "for own_use")
    told = req_bool(args, "told_of_right_to_stop", default=True)
    exempt_under = None
    if "exemption" in args:
        exemption = req_enum(args, "exemption", tuple(EXEMPTIONS))
        exempt_under = EXEMPTIONS[exemption][0 if own else 1]
        if exempt_under is None:
            raise ValueError(f"The exemption {exemption} does not apply to this activity.")
        if exemption == "social_or_health_services" and gain:
            raise ValueError("s. 35I(1) covers social and health services only if the data is not provided for gain. Omit exemption.")
    for field in ("informed", "consent"):
        _only_when(args, field, exempt_under is None, "unless an exemption applies")
    informed = req_bool(args, "informed", default=False)
    consent = req_enum(args, "consent", CONSENTS) if "consent" in args else "none"
    _only_when(args, "within_consent", consent != "none", "if there was consent")
    within = req_bool(args, "within_consent", default=False)
    oral = own and consent == "oral"
    for field in ("consent_date", "use_date"):
        _only_when(args, field, oral, "for own_use with oral consent")
    if not oral and {"confirmation_sent_date", "severe_weather_dates"} & args.keys():
        raise ValueError("confirmation_sent_date and severe_weather_dates apply only to own_use with oral consent.")

    checked: list[date] = []
    result: dict[str, Any] = {}
    problems = []
    if exempt_under is None:
        if consent == "none":
            problems.append("no consent")
        elif not within:
            problems.append("outside what was consented to")
        if consent == "oral" and not own:
            problems.append("the consent must be in writing")
    if oral:
        given, used = (_date(args[key], key, facts) for key in ("consent_date", "use_date"))
        counted, last, result = _time_limit(args, facts, given, facts["oral_consent_confirmation_days"])
        checked = [counted, last]
        result = {"confirm_consent_by": last.isoformat(), **result}
        if used < given:
            raise ValueError("use_date is before consent_date.")
        if "confirmation_sent_date" not in args:
            problems.append("the oral consent was not confirmed in writing")
        else:
            sent = _date(args["confirmation_sent_date"], "confirmation_sent_date", facts)
            if sent < given:
                raise ValueError("confirmation_sent_date is before consent_date.")
            if sent > last:
                problems.append("the oral consent was confirmed too late")
            if used < sent:
                problems.append("the data was used before the oral consent was confirmed in writing")

    penalties = facts["marketing_penalties"]
    penalty = penalties["provided_for_gain" if gain else "standard"]
    breaches = []

    def breach(section: str, reason: str, limits: dict[str, Any]) -> None:
        breaches.append({"section": section, "reason": reason, **limits})

    # Division 2 or 3 does not apply at all to these. The exemptions in s. 35D lift only the duties to inform and get consent.
    outside = exempt_under is not None and not exempt_under.startswith("35D")
    if exempt_under is None and not informed:
        breach("35C(5)" if own else "35J(5)", "The person was not first given all the required information.", penalty)
    elif problems:
        breach("35E(4)" if own else "35K(4)", f"Consent: {'; '.join(problems)}.", penalty)
    if not outside:
        if not told:
            breach("35F(3)", "The person was not told, at the first use, of the right to have it stopped free of charge.", penalty)
        # Only a person who was given the information in s. 35J(2)(b) can ask under s. 35L(1).
        if stop == "data_subject" and (own or informed):
            breach("35G(4)" if own else "35L(6)", "The person had asked the data user to stop.", penalty)
    if stop == "supplier":
        breach("35L(7)", "The supplier of the data had told the data user in writing to stop.", penalties["standard"])
    agent = exempt_under == "35I(2)"
    return {
        "rule_id": "cap486.direct_marketing",
        "section": "Part 6A, Division 2" if own else "Part 6A, Division 3",
        "allowed": not breaches,
        "exempt_under": exempt_under,
        **({"agent_note": "Only giving the data to the agent is exempt. The agent's marketing is the data user's own use, so Division 2 "
                          "(ss. 35C and 35E to 35G) applies to it: consent, and stopping when asked. Check it with own_use."}
           if agent else {}),
        "breaches": breaches,
        **result,
        "penalty_note": "Maximums on conviction for each offence. It is a defence to prove that all reasonable precautions were taken and "
                        "all due diligence exercised.",
        "scope_note": "Part 6A covers marketing addressed to specific persons by name, or calls to specific persons. If the person was not "
                      "first informed, the offences in ss. 35E, 35K and 35L(6) are not listed: they depend on that information "
                      "having "
                      "been given. After a request under s. 35L(1)(b) the data user must also tell those who already have the "
                      "data, "
                      "in writing, to stop (s. 35L(4)). This does not check that. The data protection principles are not covered.",
    }, checked


def _doxxing(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    day = _date(args["disclosure_date"], "disclosure_date", facts)
    consent = req_bool(args, "relevant_consent", default=False)
    mind = req_enum(args, "state_of_mind", MINDS)
    harm = req_bool(args, "harm_caused", default=False)
    sections = []
    if not consent and mind != "neither":
        sections.append("64(3C)" if harm else "64(3A)")
    if req_bool(args, "taken_from_data_user_for_gain_or_loss", default=False):
        sections.append("64(1)")
    return {
        "rule_id": "cap486.doxxing",
        "section": "64",
        "disclosure_date": day.isoformat(),
        "offences": [
            {"section": section, **facts["disclosure_penalties"][section],
             **({"trial": "on indictment" if section == "64(3C)" else "summary"} if section != "64(1)" else {})}
            for section in sections
        ],
        "tier_note": "s. 64(3A) needs intent or recklessness as to specified harm, not actual harm. s. 64(3C) also needs the disclosure to "
                     "have caused it. If s. 64(3C) is listed, s. 64(3A) is also made out.",
        "defence_note": "Maximums on conviction. Defences in s. 64(4): reasonable belief that disclosure was needed to prevent or detect "
                        "crime, or that there was consent; disclosure required or authorized by law or a court; and lawful news "
                        "activity "
                        "reasonably believed to be in the public interest.",
        "time_note": "A summary offence must be prosecuted within 2 years of being committed (s. 64B).",
    }, []


def _notice(args: dict[str, Any], facts: dict[str, Any]) -> _Result:
    cessation = req_enum(args, "notice_kind", NOTICES) == "cessation_notice"
    served = _date(args["served_date"], "served_date", facts)
    _only_when(args, "urgent", not cessation, "for an enforcement_notice")
    urgent = req_bool(args, "urgent", default=False)
    counted, last, weather = _time_limit(args, facts, served, facts["appeal_days"])
    in_time = None
    if "appeal_date" in args:
        lodged = _date(args["appeal_date"], "appeal_date", facts)
        if lodged < served:
            raise ValueError("appeal_date is before served_date.")
        in_time = lodged <= last
    # Only an appeal in time suspends a notice. Without an appeal, this says whether one would.
    suspends = not cessation and not urgent and in_time is not False
    penalties = facts["notice_penalties"]
    if "offence_days" in args:
        days = req_int(args, "offence_days", max_val=MAX_DAYS)
        for limits in penalties.values():
            limits["max_total_fine_cents"] = limits["max_fine_cents"] + days * limits["daily_fine_cents"]
    return {
        "rule_id": "cap486.cessation_notice" if cessation else "cap486.enforcement_notice",
        "section": "66M, 66N and 66O" if cessation else "50 and 50A",
        "served_date": served.isoformat(),
        "appeal_by": last.isoformat(),
        "appeal_in_time": in_time,
        "appeal_suspends_notice": suspends,
        "must_comply_by_date_in_notice": not (suspends and in_time),
        "who_can_appeal": "the person served, or anyone else affected by the notice" if cessation else "the data user served",
        "penalties": penalties,
        "daily_fine_runs": "each day the offence continues" if cessation else "each day the offence continues after the conviction",
        "appeal_note": (
            "An appeal does not affect the notice (s. 66N(2)). It must be complied with by the date it specifies."
            if cessation else
            "The steps need not be taken while an appeal lodged in time is pending (s. 50(4)), unless the notice says they are "
            "urgent (s. "
            "50(5)). The notice cannot require them before the time to appeal ends (s. 50(1B) and (4)) or, if urgent, within 7 "
            "days "
            "beginning with the date of service."),
        "late_appeal_note": "The Chairman of the Board may extend the time to appeal for good cause, on a written application, even after "
                            "it has passed (Cap. 442 s. 27).",
        "time_note": "14 days after service, not counting the day of service. A last day that is a Sunday, public holiday, gale or black "
                     "rainstorm warning day moves on (Cap. 1 s. 71(1)).",
        **weather,
        "defence_note": (
            "Maximums on conviction. A reasonable excuse is a defence, including that compliance could not reasonably be "
            "expected given its "
            "difficulty, the technology available or the risk of substantial loss to others (s. 66O(2))."
            if cessation else
            "Maximums on conviction. All due diligence to comply is a defence (s. 50A(2)). Repeating the same act on purpose "
            "after complying "
            "is a separate offence, with the penalties for a first conviction (s. 50A(3))."),
    }, [counted, last]


_EVALUATORS = {
    "access_request": _access_request, "access_fee": _access_fee, "direct_marketing": _direct_marketing, "doxxing": _doxxing,
    "notice": _notice,
}


def handle_hk_pdpo_compliance_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, checked = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    receipt = {
        "ok": True, "mode": mode, "verification_tier": VERIFICATION_TIER, **result,
        "fact_provenance": [fact_pin_for(FACT_FILE), *([fact_pin_for(HOLIDAY_FILE)] if checked else [])],
    }
    if checked:
        mcp_server._apply_holiday_coverage_guard(
            receipt, tuple(sorted({day.year for day in checked})), mcp_server.load_holiday_coverage_years())
    receipt["lean_theorems"] = (
        list(_MODE_THEOREMS[mode]) if receipt["verification_tier"] == VERIFICATION_TIER else []
    )
    return receipt


HANDLERS = {TOOL: handle_hk_pdpo_compliance_eval}
