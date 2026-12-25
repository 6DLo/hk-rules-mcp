"""Where an employment claim is filed (Cap. 453, Cap. 25 or a court), and the time limits that apply (Cap. 57 and Cap. 347)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.engine import _add_calendar_months_clamped
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_employment_tribunal_eval"
FACT_FILE = "facts/employment_tribunal_router.json"
STATUTORY_CUTOFFS = {"cap453_mecab_limit_15000": "2021-09-17"}

MONEY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_monotone_claimants",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_monotone_amount",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_limits_cutoffs_exact",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_total_excess_zero_iff_all_le",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_total_excess_le_total",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_forum_mecab_iff",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_abandoned_conservation",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_money_outside_empty_iff_mecab",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_mecab_fee_bands_monotone_and_bounded",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_bands_monotone_and_bounded",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_le_mecab_fee",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_representation_no_lawyers",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_insolvency_proof_overrides_and_tier3",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty",
)
SEVERANCE_LEAN_THEOREMS: tuple[str, ...] = MONEY_LEAN_THEOREMS + (
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_period_beginning_with_le_add_months",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_notice_or_filing_met_iff",
)
PART_VIA_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_period_beginning_with_le_add_months",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_notice_or_filing_met_iff",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_part_via_forum_iff",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_part_via_ignores_amount",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_lt_fee_bands_monotone_and_bounded",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_representation_no_lawyers",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_insolvency_proof_overrides_and_tier3",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty",
)
COURT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tort_forum_thresholds",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_employees_comp_always_district_court",
    "HKRules.Rules.Statutes.EmploymentTribunalRouter.employment_tier_stepdown_honesty",
)
_LEAN_THEOREMS_BY_CLAIM_TYPE: dict[str, tuple[str, ...]] = {
    "contract_or_ordinance": MONEY_LEAN_THEOREMS,
    "severance_payment": SEVERANCE_LEAN_THEOREMS,
    "part_via": PART_VIA_LEAN_THEOREMS,
    "employees_compensation": COURT_LEAN_THEOREMS,
    "tort": COURT_LEAN_THEOREMS,
}

MAX_CENTS = 10**12
MAX_CLAIMANTS = 200
# Being late by more than this cannot be explained by a holiday, severe weather or a closed registry on the last day.
MAX_CLOSED_DAYS = 7

_DAY = {"type": "string", "format": "date"}
_FILING = {"filing_date": {**_DAY, "description": "Date the claim is or will be filed, from 2021-09-17."}}
_AMOUNTS = {
    "claimant_amounts_cents": {
        "type": "array", "minItems": 1, "maxItems": MAX_CLAIMANTS,
        "items": {"type": "integer", "minimum": 1, "maximum": MAX_CENTS},
        "description": "One amount for each claimant, in HK cents: the total that claimant claims from this employer in "
                       "contract_or_ordinance and severance_payment together, before giving up any excess. A claim may not be "
                       "split to fit under a limit (Cap. 453 s. 9). For part_via or tort, that claim alone. For tort, one "
                       "claimant only.",
    },
}
_PROOF = {
    "submitted_to_proof": {
        "type": "boolean", "description": "true if the claim has been submitted to proof in a bankruptcy or winding up.",
    },
}
_MEMORANDUM = {
    "memorandum_filed": {
        "type": "boolean",
        "description": "true if the parties sign and file a memorandum agreeing to jurisdiction although the claim is late "
                       "(Cap. 453 s. 7(1), or Cap. 57 s. 32J(2) for part_via).",
    },
}
_RELEVANT = {
    "relevant_date": {
        **_DAY,
        "description": "Date employment ended (Cap. 57 s. 2): expiry of the notice, or the date up to which wages in lieu are "
                       "calculated. For part_via it can be the date a change of terms took effect (s. 32F). For a lay-off, see "
                       "s. 31E(3). Check claimants with different dates separately.",
    },
    "written_notice_date": {**_DAY, "description": "Date the employee gave the employer written notice of this claim. Omit if none."},
    "commissioner_extended_to": {
        **_DAY,
        "description": "Last day of any extension of the 3 months by the Commissioner for Labour. Omit if none.",
    },
}
_MONEY = {
    **_FILING, **_AMOUNTS,
    "right_of_action_from": {**_DAY, "description": "Earliest date on which any part of the money fell due and was not paid."},
    "right_of_action_to": {**_DAY, "description": "Latest such date, if parts fell due on different dates."},
    "abandon_excess": {
        "type": "boolean",
        "description": "true if each claimant above the limit of the Minor Employment Claims Adjudication Board gives up the "
                       "excess for good (Cap. 453 s. 10).",
    },
    **_MEMORANDUM, **_PROOF,
}
_FIELDS: dict[str, dict[str, Any]] = {
    "contract_or_ordinance": _MONEY,
    "severance_payment": {**_MONEY, **_RELEVANT},
    "part_via": {**_FILING, **_AMOUNTS, **_RELEVANT, **_MEMORANDUM, **_PROOF},
    "employees_compensation": _FILING,
    "tort": {**_FILING, **_AMOUNTS},
}
_REQUIRED: dict[str, list[str]] = {
    "contract_or_ordinance": ["filing_date", "claimant_amounts_cents", "right_of_action_from"],
    "severance_payment": ["filing_date", "claimant_amounts_cents", "right_of_action_from", "relevant_date"],
    "part_via": ["filing_date", "relevant_date"],
    "employees_compensation": ["filing_date"],
    "tort": ["filing_date", "claimant_amounts_cents"],
}
CLAIM_TYPES = tuple(_FIELDS)

TOOLS = [{
    "name": TOOL,
    "description": "Where an employment claim appears to belong: the Minor Employment Claims Adjudication Board (MECAB, Cap. 453), "
                   "the Labour Tribunal (Cap. 25) or a court. Also gives the time limits, the filing fee and whether lawyers "
                   "may appear. Not for discrimination claims. It does not assess whether the claim will succeed.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another claim type.
        "properties": {
            "claim_type": {
                "type": "string", "enum": list(CLAIM_TYPES),
                "description": "contract_or_ordinance: money due under an employment or apprenticeship contract or under Cap. 57, "
                               "608 or 47, such as wages, holiday pay or wages in lieu of notice. severance_payment: Cap. 57 "
                               "Part VA. part_via: remedies for unreasonable dismissal or change of terms. "
                               "employees_compensation: Cap. 282. tort: such as negligence. The Small Claims Tribunal cannot hear "
                               "defamation, whatever the amount. If there are several kinds, check each for its "
                               "time limits, but enter the total of the first two each time. Not checked: the notice that a "
                               "subcontractor's employee must give the principal contractor within 60 days (Cap. 57 s. 43D). "
                               + " ".join(f"{t} requires {', '.join(_REQUIRED[t])}." for t in CLAIM_TYPES)
                               + " Fields that do not apply are rejected.",
            },
            **_MONEY, **_RELEVANT,
        },
        "required": ["claim_type", "filing_date"],
        "additionalProperties": False,
    },
}]

_LATE_CLAIM_NOTE = (
    "The Board cannot hear a claim that arose more than 12 months before filing unless the parties agree. Its jurisdiction in the "
    "Cap. 453 Schedule is subject to section 7, so the claim is not one that Cap. 25 leaves to the Board. The Labour Department's "
    "guide to the Board also says that it goes to the Labour Tribunal. Cap. 453 s. 7(3) does not name that Tribunal, and no "
    "judgment on this was found."
)
_NOTE_PARTLY_LATE = (
    "The amounts are within the Board's limits, but only part of the claim arose more than 12 months before filing. This treats it "
    "as one claim. Filed separately, the part from the last 12 months would belong to the Board. Ask the Labour Tribunal registry "
    "before filing."
)
_NOTE_MIXED_AMOUNTS = (
    "Some claimants are above the Board's limit and some are not. This treats them as one claim. Filed separately, the smaller "
    "claims would belong to the Board, and the Ordinances do not say how a joint claim is treated."
)
_NOTE_LATE_BEFORE_BOARD = (
    "The memorandum deals with the Board's 12 months. Whether the employer can still rely on the 6 years in Cap. 347 before the "
    "Board is not settled here."
)
# Cap. 1 s. 71(1A) is about any "period of time" for an act at a court office, which s. 71(2) defines. s. 71(1)(b) is not.
_NOTE_REGISTRY_CLOSED = (
    f"A time limit for filing at the Labour Tribunal was missed by {MAX_CLOSED_DAYS} days or less. If its registry was closed on "
    "the last day (a Saturday, public holiday, gale or black rainstorm warning day, or other closure day), the time may run to "
    "the next day it was open (Cap. 1 s. 71(1A)(a)). That is not taken into account here."
)
_NOTE_NOT_EXTENDED = (
    f"A time limit for written notice or for filing with the Board was missed by {MAX_CLOSED_DAYS} days or less. It is not "
    "extended here if the last day was a public holiday or a severe weather day: the Court of Appeal has said that Cap. 1 "
    "s. 71(1)(b) extends periods of days, not months or years (Li Tat Kong v Official Receiver, CACV 220/2000, para. 29). That "
    "view was not needed for its decision. The Board is not a court office for s. 71(1A)."
)
_NOTE_EARLY_NOTICE = "The written notice was given before the relevant date. Whether that is too early is not settled here."


def _dates(args: dict[str, Any], verified_from: str) -> dict[str, date]:
    days = {}
    for key in ("filing_date", "right_of_action_from", "right_of_action_to", "relevant_date", "written_notice_date",
                "commissioner_extended_to"):
        if key in args:
            days[key] = req_iso_date(args[key], key)
            if days[key].isoformat() != args[key]:
                raise ValueError(f"{key} must use YYYY-MM-DD.")
    filing = days["filing_date"]
    if filing.isoformat() < verified_from:
        raise ValueError(f"Claims filed before {verified_from} are not supported.")
    for key in ("right_of_action_from", "right_of_action_to", "relevant_date", "written_notice_date"):
        if key in days and days[key] > filing:
            raise ValueError(f"{key} must not be after filing_date.")
    if days.get("right_of_action_to", filing) < days.get("right_of_action_from", filing):
        raise ValueError("right_of_action_to must not be before right_of_action_from.")
    if "relevant_date" in days and days.get("right_of_action_from", filing) < days["relevant_date"]:
        raise ValueError("A right to a severance payment cannot arise before relevant_date.")
    return days


def _amounts(args: dict[str, Any]) -> list[int]:
    raw = args["claimant_amounts_cents"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_CLAIMANTS:
        raise ValueError(f"claimant_amounts_cents must list 1 to {MAX_CLAIMANTS} amounts.")
    return [req_int({"claimant_amounts_cents": n}, "claimant_amounts_cents", min_val=1, max_val=MAX_CENTS) for n in raw]


def _period_beginning_with(start: date, months: int) -> date:
    """Last day of a period of months that counts `start` as its first day."""
    end = _add_calendar_months_clamped(start, months)
    return end - timedelta(days=1) if end.day == start.day else end


def _just_missed(done: date, last_day: date) -> bool:
    return 0 < (done - last_day).days <= MAX_CLOSED_DAYS


def _late_filing_note(forum: str) -> str:
    return _NOTE_NOT_EXTENDED if forum == "mecab" else _NOTE_REGISTRY_CLOSED


def _status(filing: date, *last_days: date) -> str:
    in_time = [filing <= day for day in last_days]
    return "in_time" if all(in_time) else "partly_in_time" if any(in_time) else "out_of_time"


def _fees(forum: str, total: int | None, facts: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if total is not None:
        out["filing_fee_cents"] = next(row["fee_cents"] for row in facts[f"{forum}_filing_fees"]
                                       if row["max_claim_cents"] is None or total <= row["max_claim_cents"])
    service_fee = facts["labour_tribunal_service_fee_per_address_cents"] // 100
    return out | {
        "review_application_fee_cents": facts["review_fee_cents"],
        "leave_to_appeal_application_fee_cents": facts["leave_to_appeal_fee_cents"],
        "fee_note": ("Cap. 453A." if forum == "mecab" else
                     f"Cap. 25B. The Tribunal also charges HK${service_fee} for each defendant's address.")
                    + " The registrar may reduce, remit or defer a fee.",
    }


def _notice_or_filing(
    days: dict[str, date], facts: dict[str, Any], filing_months: int, forum: str, notes: list[str],
) -> dict[str, Any]:
    """Cap. 57 ss. 31N and 32I: written notice to the employer in time, or a claim filed in time. Either is enough."""
    relevant, filing = days["relevant_date"], days["filing_date"]
    notice_last = _period_beginning_with(relevant, facts["written_notice_months"])
    filing_last = _period_beginning_with(relevant, filing_months)
    if extended := days.get("commissioner_extended_to"):
        if extended <= notice_last:
            raise ValueError(f"commissioner_extended_to must be after {notice_last.isoformat()}, the end of the 3 months.")
        if filing_months == facts["written_notice_months"]:  # s. 31N extends the time for both.
            filing_last = extended
        elif extended > (latest := _period_beginning_with(
            notice_last + timedelta(days=1), facts["part_via_notice_extension_max_months"],
        )):
            raise ValueError(f"The Commissioner can extend the 3 months by up to 6 more (Cap. 57 s. 32I(a)), to {latest.isoformat()}.")
        notice_last = extended
    notice = days.get("written_notice_date")
    by_notice, by_filing = notice is not None and notice <= notice_last, filing <= filing_last
    if not by_filing:
        if by_notice and notice is not None and notice < relevant:
            notes.append(_NOTE_EARLY_NOTICE)
        if not by_notice and _just_missed(filing, filing_last):
            notes.append(_late_filing_note(forum))
        if notice is not None and _just_missed(notice, notice_last):
            notes.append(_NOTE_NOT_EXTENDED)
    return {
        "met": by_notice or by_filing,
        "last_day_for_written_notice": notice_last.isoformat(), "met_by_written_notice": by_notice,
        "last_day_for_filing": filing_last.isoformat(), "met_by_filing": by_filing,
    }


def _money(args: dict[str, Any], days: dict[str, date], facts: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    amounts, filing, first = _amounts(args), days["filing_date"], days["right_of_action_from"]
    last = days.get("right_of_action_to", first)
    limits = next(row for row in facts["mecab_limits"]
                  if row["arose_wholly_before"] is None or last.isoformat() < row["arose_wholly_before"])
    limit = limits["max_cents_per_claimant"]
    too_many = len(amounts) > limits["max_claimants"]
    excess = sum(max(0, n - limit) for n in amounts)
    memorandum = req_bool(args, "memorandum_filed", default=False)
    abandon = req_bool(args, "abandon_excess", default=False)
    if abandon and not excess:
        raise ValueError(f"abandon_excess: no claimant is above the Board's limit of {limit} cents.")

    board_days = [_add_calendar_months_clamped(day, facts["mecab_time_limit_months"]) for day in (first, last)]
    limitation_days = [_add_calendar_months_clamped(day, facts["limitation_months"]) for day in (first, last)]
    board_status, limitation = _status(filing, *board_days), _status(filing, *limitation_days)
    late = board_status != "in_time" and not memorandum
    abandoned = abandon and not too_many and not late
    outside = [reason for reason, applies in (
        ("over_claimant_limit", too_many),
        ("over_amount_limit", excess > 0 and not abandoned),
        ("over_12_months" if board_status == "out_of_time" else "partly_over_12_months", late),
    ) if applies]

    all_late = late and board_status == "out_of_time"  # Then no part of the claim could go to the Board.
    if outside == ["partly_over_12_months"]:
        notes.append(_NOTE_PARTLY_LATE)
    if excess and not abandoned and not too_many and not all_late and min(amounts) <= limit:
        notes.append(_NOTE_MIXED_AMOUNTS)
    if not outside and limitation != "in_time":
        notes.append(_NOTE_LATE_BEFORE_BOARD)
    forum = "labour_tribunal" if outside else "mecab"
    if not memorandum and any(_just_missed(filing, day) for day in board_days):
        notes.append(_NOTE_NOT_EXTENDED)
    if any(_just_missed(filing, day) for day in limitation_days):
        notes.append(_late_filing_note(forum))

    out: dict[str, Any] = {
        "forum": forum,
        "section": "Cap. 25 s. 7 and Sch." if outside else "Cap. 453 s. 5 and Sch.",
        "claimants": len(amounts),
        "total_claimed_cents": sum(amounts),
        "mecab": {
            "max_claimants": limits["max_claimants"],
            "max_cents_per_claimant": limit,
            "outside_because": outside,
            # What would bring the claim within the Board. Nothing does if there are too many claimants.
            **({"possible_with": [step for step, needed in (
                ("abandon_excess", excess > 0), ("memorandum_filed", late)) if needed]} if outside and not too_many else {}),
            **({"abandoned_cents": excess, "most_recoverable_cents": sum(amounts) - excess} if abandoned else {}),
            "last_filing_day_for_earliest_part": board_days[0].isoformat(),
            "last_filing_day_for_latest_part": board_days[1].isoformat(),
            "time_status": board_status,
        },
        "limitation": {
            "section": "Cap. 347 s. 4(1)",
            "last_filing_day_for_earliest_part": limitation_days[0].isoformat(),
            "last_filing_day_for_latest_part": limitation_days[1].isoformat(),
            "time_status": limitation,
            "note": "6 years. A defence for the employer to raise. Cap. 347 also allows more time in some cases, for example after "
                    "a written acknowledgment of the debt.",
        },
    }
    if outside == ["over_12_months"]:
        out["late_claim_note"] = _LATE_CLAIM_NOTE
    if late and board_status == "partly_in_time":
        out["mecab"]["severance_of_late_part"] = (
            "Cap. 453 s. 7(2): if the parties consent, the Board may hear only the part that arose in the last 12 months."
        )
    if "relevant_date" in days:
        out["severance_payment_condition"] = {
            "section": "Cap. 57 s. 31N", **_notice_or_filing(days, facts, facts["written_notice_months"], forum, notes),
            "note": "If this is not met, there is no right to a severance payment unless it was agreed and paid in that time.",
        }
    return out | _fees(forum, sum(amounts) - (excess if abandoned else 0), facts)


def _part_via(args: dict[str, Any], days: dict[str, date], facts: dict[str, Any], notes: list[str]) -> dict[str, Any]:
    filing, months = days["filing_date"], facts["part_via_filing_months"]
    # s. 32J(2) counts back from filing and allows exactly 9 months. s. 32I(b) counts the relevant date as day one.
    last_day = _add_calendar_months_clamped(days["relevant_date"], months)
    memorandum = req_bool(args, "memorandum_filed", default=False)
    in_time = filing <= last_day
    amounts = _amounts(args) if "claimant_amounts_cents" in args else None
    condition = _notice_or_filing(days, facts, months, "labour_tribunal", notes)
    if not memorandum and _just_missed(filing, last_day):
        notes.append(_NOTE_REGISTRY_CLOSED)
    allowed = in_time or memorandum
    return {
        "forum": "labour_tribunal" if allowed else "none",
        "section": "Cap. 57 s. 32J and Cap. 25 Sch. para. 7",
        "jurisdiction": {
            "section": "Cap. 57 s. 32J(2)", "last_filing_day": last_day.isoformat(), "in_time": in_time,
            **({} if allowed else {"possible_with": ["memorandum_filed"]}),
            "note": "The amount does not matter. The Board cannot hear this claim, and the District Court and the Court of First "
                    "Instance can only if the Labour Tribunal transfers it (s. 32J(3) and (5)).",
        },
        "remedies_condition": {
            "section": "Cap. 57 s. 32I", **condition,
            "note": "Notice or filing in time is enough. If neither is, there is no right to these remedies, even with a memorandum.",
        },
        **(_fees("labour_tribunal", sum(amounts) if amounts else None, facts) if allowed else {}),
    }


def _court(claim_type: str, args: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    if claim_type == "employees_compensation":
        return {
            "forum": "district_court", "section": "Cap. 282 s. 18A",
            "time_note": "Time limits are not checked here. The amount does not matter. Some claims are settled by agreement or by "
                         "a certificate instead. For the amounts, use hk_employees_comp_eval.",
        }
    amounts, extra = _amounts(args), {}
    if len(amounts) != 1:
        raise ValueError("For tort, check one claimant at a time.")
    if amounts[0] <= facts["small_claims_max_cents"]:
        forum, section = "small_claims_tribunal", "Cap. 338 s. 5 and Sch. para. 1"
        extra = {"defamation_note": "Not for defamation. The Small Claims Tribunal cannot hear it, whatever the amount (Cap. 338 Sch. "
                                    "para. 1(a)(i)). A defamation claim of this amount belongs to the District Court (Cap. 336 s. 32)."}
    elif amounts[0] <= facts["district_court_max_cents"]:
        forum, section = "district_court", "Cap. 336 s. 32"
    else:
        forum, section = "court_of_first_instance", "Above the limit in Cap. 336 s. 32"
    return {
        "forum": forum, "section": section, **extra,
        "excluded_from": "MECAB (Cap. 453 s. 5(3)(a)) and the Labour Tribunal (Cap. 25 Sch. para. 3), even if the tort is also a "
                         "breach of contract.",
        "time_note": "Time limits are not checked here. In general 6 years (Cap. 347 s. 4(1)), but 3 years for personal injuries "
                     "(s. 27).",
    }


def handle_hk_employment_tribunal_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    claim_type = req_enum(arguments, "claim_type", CLAIM_TYPES)
    if arguments.keys() - _FIELDS[claim_type].keys() - {"claim_type"}:
        raise ValueError(f"Unknown or inapplicable fields for {claim_type}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[claim_type] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {claim_type}: {', '.join(missing)}.")
    facts = load_fact_json(FACT_FILE)
    days = _dates(arguments, facts["verified_from"])
    notes: list[str] = []
    if claim_type in ("employees_compensation", "tort"):
        result = _court(claim_type, arguments, facts)
    else:
        result = (_part_via if claim_type == "part_via" else _money)(arguments, days, facts, notes)
        if req_bool(arguments, "submitted_to_proof", default=False):
            notes.clear()
            result = {
                "forum": "insolvency_proof", "section": "Cap. 453 s. 5(3)(b) and Cap. 25 s. 8A(1)(b)",
                "insolvency_note": "The claim is dealt with in the bankruptcy or winding up. For payments from the Protection of "
                                   "Wages on Insolvency Fund, use hk_pwif_insolvency_eval.",
            }
    if result["forum"] in ("mecab", "labour_tribunal"):
        result |= {
            "lawyers_may_appear": False,
            "representation_section": "Cap. 453 s. 22(2)" if result["forum"] == "mecab" else "Cap. 25 s. 23(2)",
            "representation_note": "A barrister or solicitor may appear only as a party. With leave, an office-bearer of a "
                                   "registered trade union or an employers' association may represent a party.",
            "conciliation_note": "The hearing needs a conciliation certificate first (Cap. 453 s. 14 or Cap. 25 s. 15).",
            "unpaid_award_note": f"Cap. 57 s. 43P: an employer who wilfully and without reasonable excuse does not pay an award of "
                                 f"wages or other specified entitlements within {facts['unpaid_award_days']} days can be fined "
                                 f"HK${facts['unpaid_award_max_fine_cents'] // 100:,} and imprisoned for "
                                 f"{facts['unpaid_award_max_prison_years']} years.",
            "scope_note": "Where the claim appears to belong. The Board or the Tribunal may still decline or transfer it (Cap. 453 "
                          "s. 8, Cap. 25 s. 10), for example if the same claimant's claims before the Board add up to more than "
                          "its limit.",
        }
    notes = list(dict.fromkeys(notes))
    return {
        "ok": True, "rule_id": "employment.claim_forum", "claim_type": claim_type,
        "filing_date": days["filing_date"].isoformat(),
        "verification_tier": "tier1_official_vectors" if notes else "tier3_lean4_proved",
        "lean_theorems": [] if notes else list(_LEAN_THEOREMS_BY_CLAIM_TYPE[claim_type]),
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_employment_tribunal_eval}
