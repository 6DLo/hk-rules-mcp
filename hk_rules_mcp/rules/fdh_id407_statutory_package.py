"""Foreign domestic helpers: the standard employment contract (ID 407), what is due when it ends, and agency commission."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
TOOL = "hk_fdh_contract_eval"
FACT_FILE = "facts/fdh_id407_statutory_package.json"
SEVERANCE_FACT_FILE = "facts/cap57_sp_lsp_mpf_offset_20250501.json"
STATUTORY_CUTOFFS = {"fdh_minimum_allowable_wage_5220": "2026-10-03"}

CONTRACT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.FdhId407.fdh_schedule_on_monotone_wage",
    "HKRules.Rules.Statutes.FdhId407.fdh_schedule_on_monotone_food",
    "HKRules.Rules.Statutes.FdhId407.fdh_contract_meets_minimums_iff",
    "HKRules.Rules.Statutes.FdhId407.fdh_contract_exemptions_live_in_and_mpf",
    "HKRules.Rules.Statutes.FdhId407.fdh_contract_late_only_when_below_current_minimums",
    "HKRules.Rules.Statutes.FdhId407.fdh_contract_tier_stepdown_honesty",
)
END_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.FdhId407.fdh_month_of_notice_ends_strictly_after_given",
    "HKRules.Rules.Statutes.FdhId407.fdh_pay_in_lieu_bounds_and_served",
    "HKRules.Rules.Statutes.FdhId407.fdh_cap57_payment_zero_offset_and_390k_cap",
    "HKRules.Rules.Statutes.FdhId407.fdh_cap57_payment_monotone_in_wages",
    "HKRules.Rules.Statutes.FdhId407.fdh_employer_pays_conservation",
    "HKRules.Rules.Statutes.FdhId407.fdh_helper_died_clause14_zero_travel",
    "HKRules.Rules.Statutes.FdhId407.fdh_early_termination_notice_deadlines",
    "HKRules.Rules.Statutes.FdhId407.fdh_end_tier_stepdown_honesty",
)
AGENCY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.FdhId407.fdh_agency_commission_cap_and_conservation",
    "HKRules.Rules.Statutes.FdhId407.fdh_agency_commission_monotone_in_wages",
)
_MODE_LEAN_THEOREMS: dict[str, tuple[str, ...]] = {
    "contract_check": CONTRACT_LEAN_THEOREMS,
    "end_of_contract": END_LEAN_THEOREMS,
    "agency_fee": AGENCY_LEAN_THEOREMS,
}

MAX_CENTS = 10**9
LAST_DATE = "2099-12-31"
MODES = ("contract_check", "end_of_contract", "agency_fee")

# Reason: how Cap. 57 treats it. "dismissed" also covers a fixed term that is not renewed (ss. 31D(1)(b) and 31T(1)(b)) and a
# helper who leaves because of the employer's conduct (ss. 31D(1)(c) and 31T(1)(c)). "own_right" is long service pay without
# a dismissal (ss. 31R(1)(a)(ii), 31R(1)(b) and 31RA). `notice` names the party who must give a month's notice.
REASONS: dict[str, dict[str, Any]] = {
    "expired_not_renewed": {"payment": "dismissed", "notice": None, "early": False},
    "renewal_offer_unreasonably_refused": {"payment": None, "notice": None, "early": False},
    "ended_by_employer": {"payment": "dismissed", "notice": "employer", "early": True},
    "dismissed_for_serious_misconduct": {"payment": None, "notice": None, "early": True},
    "ended_by_helper": {"payment": None, "notice": "helper", "early": True},
    "helper_left_over_employer_conduct": {"payment": "dismissed", "notice": None, "early": True},
    "helper_certified_permanently_unfit": {"payment": "own_right", "notice": None, "early": True},
    "ended_by_helper_aged_65": {"payment": "own_right", "notice": "helper", "early": True},
    "helper_died": {"payment": "own_right", "notice": None, "early": True},
}
ASK_REDUNDANCY = ("expired_not_renewed", "ended_by_employer", "helper_left_over_employer_conduct")

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DAY = {"type": "string", "format": "date"}
_FIELDS: dict[str, dict[str, Any]] = {
    "contract_check": {
        "signed_date": {**_DAY, "description": "Date of the contract, from 2022-10-01."},
        "contract_wages_cents": {**_CENTS, "description": "Monthly wages in clause 5(a), without any food allowance."},
        "food_provided": {"type": "boolean", "description": "The employer provides food free of charge."},
        "food_allowance_cents": {
            **_CENTS,
            "description": "Monthly food allowance written in clause 5(b). Required if food_provided is false. If it is "
                           "true, give it only if the contract states one.",
        },
        "lives_in_free_of_charge": {
            "type": "boolean", "description": "The helper lives in the employer's home and pays nothing for it.",
        },
        "immigration_received_date": {
            **_DAY, "description": "When the application reached the Immigration Department. Omit if not yet known.",
        },
    },
    "end_of_contract": {
        "reason": {
            "type": "string", "enum": list(REASONS),
            "description": "How the employment ended. ended_by_employer: with notice, or with pay instead. "
                           "dismissed_for_serious_misconduct: without notice under Cap. 57 s. 9. "
                           "helper_left_over_employer_conduct: without notice because of, for example, ill-treatment (s. 10). "
                           "If the helper left because wages were over a month late, use ended_by_employer without "
                           "notice_given_date (s. 10A). helper_certified_permanently_unfit: s. 10(aa). "
                           "renewal_offer_unreasonably_refused: at least 7 days before the end, the employer offered to renew "
                           "from the end of the contract, and the helper unreasonably refused. If any term would "
                           "change, the offer must also be in writing, for suitable work, and no less favourable than before "
                           "(ss. 31C(2), (3) and 31S(3), (4)). If these conditions are not met, use expired_not_renewed.",
        },
        "redundancy": {
            "type": "boolean",
            "description": f"Required for {', '.join(ASK_REDUNDANCY)}, and only for them. The only or main reason the "
                           "employment ended is that the household no longer needs, or needs fewer, helpers, or that it breaks up or "
                           "leaves Hong Kong, even if it will employ a helper elsewhere (s. 31B(2) and (3)).",
        },
        "aged_65_or_certified_unfit": {
            "type": "boolean",
            "description": "Required for renewal_offer_unreasonably_refused, and only for it. When the contract ran out, the helper "
                           "was at least 65 or certified permanently unfit for the work (ss. 10(aa) and 31S(6)).",
        },
        "employed_since": {
            **_DAY,
            "description": "Start of unbroken employment with this employer, counting earlier contracts and the home leave "
                           "between them.",
        },
        "last_day": {**_DAY, "description": "Last day of employment."},
        "last_month_wages_cents": {
            **_CENTS,
            "description": "Wages for the last full month before the end. Add a food allowance paid in cash, but not the value "
                           "of food provided (Cap. 57 s. 2).",
        },
        "average_monthly_wages_cents": {
            **_CENTS,
            "description": "Only if it differs from last_month_wages_cents: average for the last 12 months, or since employment "
                           "began if shorter. Used for pay instead of notice (s. 7).",
        },
        "notice_given_date": {
            **_DAY, "description": "Only for a reason that needs notice. Omit if no written notice was given.",
        },
        "notice_ends_on": {
            **_DAY,
            "description": "Last day of the notice as it was given, long enough or not, even if the letter also offered pay for "
                           "the rest of the month. Needs notice_given_date. If only that is given, the result assumes a month of "
                           "notice, or notice up to last_day if that is later.",
        },
        "travel_days": {
            "type": "integer", "minimum": 1, "maximum": 30,
            "description": "Required unless the helper died. Days to reach the place of origin by the most direct route, "
                           "counting the day of departure and the day of arrival.",
        },
    },
    "agency_fee": {
        "first_month_wages_cents": {
            **_CENTS, "description": "Wages the helper actually received for the first month after the placement.",
        },
        "charged_to_helper_cents": {
            **_CENTS,
            "description": "Everything the Hong Kong agency took from the helper, whatever it is called, such as training, "
                           "document or loan fees. Leave out what the employer paid.",
        },
    },
}
_OPTIONAL = {
    "food_allowance_cents", "immigration_received_date", "redundancy", "aged_65_or_certified_unfit",
    "average_monthly_wages_cents", "notice_given_date", "notice_ends_on", "travel_days",
}
_REQUIRED = {mode: [key for key in fields if key not in _OPTIONAL] for mode, fields in _FIELDS.items()}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong foreign domestic helpers under the standard employment contract (ID 407): whether a contract meets "
                   "the minimum allowable wage and food allowance (contract_check), what is due when it ends (end_of_contract), "
                   "and the most an agency may charge the helper (agency_fee). Amounts are in HK cents.",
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


def _date(args: dict[str, Any], field: str) -> date:
    day = req_iso_date(args.get(field), field)
    if day.isoformat() != args[field] or args[field] > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    return day


def _exactly_if(args: dict[str, Any], field: str, needed: bool, when: str) -> None:
    if needed != (field in args):
        raise ValueError(f"Supply {field} exactly if {when}.")


def _schedule_on(schedules: list[dict[str, Any]], day: date) -> dict[str, Any]:
    return [row for row in schedules if row["signed_from"] <= day.isoformat()][-1]


def _contract_check(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    schedules = facts["schedules"]
    signed = _date(args, "signed_date")
    if signed.isoformat() < schedules[0]["signed_from"]:
        raise ValueError(f"Contracts signed before {schedules[0]['signed_from']} are not supported.")
    wages = req_int(args, "contract_wages_cents", max_val=MAX_CENTS)
    fed = req_bool(args, "food_provided", default=False)
    if not fed and "food_allowance_cents" not in args:
        raise ValueError("Supply food_allowance_cents if food_provided is false. Use 0 if there is no allowance.")
    allowance = req_int(args, "food_allowance_cents", max_val=MAX_CENTS) if "food_allowance_cents" in args else None
    lives_in = req_bool(args, "lives_in_free_of_charge", default=False)

    def shortfalls(row: dict[str, Any]) -> tuple[int, int]:
        food = 0 if allowance is None else max(0, row["monthly_food_allowance_cents"] - allowance)
        return max(0, row["monthly_wage_cents"] - wages), food

    row = _schedule_on(schedules, signed)
    wage_short, food_short = shortfalls(row)
    out: dict[str, Any] = {
        "rule_id": "fdh.id407_contract_check",
        "section": "ID 407 clauses 3 and 5",
        "signed_date": signed.isoformat(),
        "minimum_wage_cents": row["monthly_wage_cents"],
        "wage_shortfall_cents": wage_short,
        "minimum_food_allowance_cents": row["monthly_food_allowance_cents"],
        "food_allowance_shortfall_cents": food_short,
        "meets_minimums": not wage_short and not food_short,
        "statutory_minimum_wage_applies": not lives_in,
        "mpf_contributions_required": False,
    }
    notes: list[str] = []
    checked = signed
    if "immigration_received_date" in args:
        received = checked = _date(args, "immigration_received_date")
        if received < signed:
            raise ValueError("immigration_received_date is before signed_date.")
        later = next((r for r in schedules if r["signed_from"] > signed.isoformat()), None)
        if later is None or received.isoformat() < later["signed_from"]:
            status = "no_deadline"
        elif received.isoformat() <= later["earlier_contracts_received_by"]:
            status = "in_time"
        elif not any(shortfalls(_schedule_on(schedules, received))):
            status = "late_but_meets_current_minimums"
        else:
            status = "late"
            notes.append(
                f"The announcement keeps the old terms only for applications that arrive by "
                f"{later['earlier_contracts_received_by']}. It does not say what happens after that. The Immigration Department "
                f"may ask for a new contract at the current minimums, and should be asked."
            )
        out |= {
            "submission_status": status,
            "submission_deadline": None if status == "no_deadline" else later["earlier_contracts_received_by"],
            "current_minimum_wage_cents": _schedule_on(schedules, received)["monthly_wage_cents"],
        }
    out |= {
        "live_in_note": "The helper must live in the employer's home (clause 3). Exceptions are rare: an approval from before "
                        "1 April 2003 with no gap of more than 6 months since, or consent from the Commissioner for Labour.",
        "minimum_wage_note": "Cap. 608 leaves out domestic workers who live in the household free of charge (s. 7(3)). For "
                             "others, also check the hourly minimum wage with hk_employment_eval.",
        "mpf_note": "Domestic employees who work in the employer's home are exempt (Cap. 485 Sch. 1 Part 2 item 1).",
    }
    return out, notes, checked


def _month_of_notice_ends(given: date) -> date:
    """s. 6(4): the day before the same date next month, or the last day of that month if there is no such date or if notice
    was given on the last day of a month."""
    year, month = (given.year + 1, 1) if given.month == 12 else (given.year, given.month + 1)
    last = monthrange(year, month)[1]
    if given.day > last or given.day == monthrange(given.year, given.month)[1]:
        return date(year, month, last)
    return date(year, month, given.day) - timedelta(days=1)


def _notice(
    args: dict[str, Any], giver: str | None, reason: str, since: date, last_day: date, average: int,
) -> tuple[dict[str, Any], list[str]]:
    """Notice, or pay instead of it (ID 407 clause 10, Cap. 57 ss. 6 to 8A)."""
    given_fields = [key for key in ("notice_given_date", "notice_ends_on") if key in args]
    if given_fields and giver is None:
        raise ValueError(f"{' and '.join(given_fields)} {'do' if len(given_fields) > 1 else 'does'} not apply to {reason}.")
    if given_fields == ["notice_ends_on"]:
        raise ValueError("notice_ends_on needs notice_given_date. If no written notice was given, omit both.")
    notes: list[str] = []
    extra: dict[str, Any] = {}
    ends: date | None = None
    pay: int | None = average if giver else 0
    if given_fields:
        given = _date(args, "notice_given_date")
        if not since <= given <= last_day:
            raise ValueError("notice_given_date must fall within the employment.")
        ends = _month_of_notice_ends(given)
        stated = _date(args, "notice_ends_on") if "notice_ends_on" in args else None
        if stated and stated < given:
            raise ValueError("notice_ends_on is before notice_given_date.")
        if stated and stated < last_day:
            raise ValueError("notice_ends_on is before last_day. If both sides agreed to a later end, give that date. If the work "
                             "simply went on, this tool cannot tell whether the notice still counts. Ask the Labour Department.")
        days = (ends - given).days + 1
        in_proportion = (2 * average * max(0, (ends - last_day).days) + days) // (2 * days)
        if stated:
            extra["notice_is_long_enough"] = stated >= ends
        if stated and stated < ends:
            extra["payment_if_in_proportion_cents"] = in_proportion
            notes.append(
                f"The notice ended on {stated.isoformat()}, but a month of notice ends on {ends.isoformat()}. This gives a full "
                "month's wages (s. 8A(1)), because ss. 7(2) and 8A(2), which count only the days left, need proper notice first. No "
                "decision was found on this, so the amount in proportion is also given. That one may fit if the letter "
                "also offered pay for the rest of the month: the Labour Department's sample letters have a line for days of "
                "notice and another for days of pay."
            )
        elif stated and ends < stated and last_day < stated:
            pay = None
            notes.append(
                "The notice was longer than a month, and the employment ended before it did. If the side that gave notice ended it "
                "early, a payment is due for the rest of the notice, but the Ordinance does not say how to work it out in proportion "
                "to one month's wages. If only a month of notice was meant, " + (
                    f"use {ends.isoformat()} as notice_ends_on." if last_day < ends else
                    "nothing is due." if last_day == ends else
                    f"it ended on {ends.isoformat()} and the work went on, so this tool cannot tell whether it still counts.")
            )
        else:
            pay = in_proportion
            if stated is None and last_day < ends:
                extra["payment_if_notice_too_short_cents"] = average
                notes.append(
                    f"This assumes that a full month of notice was given, to {ends.isoformat()}, and that the employment ended "
                    "before it did. If the notice itself was shorter, a full month's wages may be due (s. 8A(1)). Give "
                    "notice_ends_on to check."
                )
            elif stated is None and last_day > ends:
                notes.append(
                    f"This assumes that the notice ran to last_day, so nothing is due. A month of notice ended sooner, on "
                    f"{ends.isoformat()}. If the notice was to end after last_day, a payment may be due: give notice_ends_on. If it "
                    "ended before last_day and the work simply went on, this tool cannot tell whether it still counts."
                )
    return {
        "notice_required_from": giver,
        "notice_ends": ends.isoformat() if ends else None,
        "pay_instead_of_notice_cents": pay,
        **extra,
        "pay_instead_of_notice_from": None if pay == 0 else giver,
    }, notes


def _end_of_contract(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    from hk_rules_mcp import engine

    reason = req_enum(args, "reason", tuple(REASONS))
    rule = REASONS[reason]
    since, last_day = _date(args, "employed_since"), _date(args, "last_day")
    if since > last_day:
        raise ValueError("employed_since is after last_day.")
    if since < date(1970, 1, 1):
        raise ValueError("employed_since must be on or after 1970-01-01.")
    _exactly_if(args, "redundancy", reason in ASK_REDUNDANCY, f"reason is one of {', '.join(ASK_REDUNDANCY)}")
    redundancy = req_bool(args, "redundancy", default=False)
    _exactly_if(args, "aged_65_or_certified_unfit", reason == "renewal_offer_unreasonably_refused",
                "reason is renewal_offer_unreasonably_refused")
    # s. 31S(6): refusing the offer does not take away long service pay that is due without a dismissal.
    own_right = rule["payment"] == "own_right" or req_bool(args, "aged_65_or_certified_unfit", default=False)
    _exactly_if(args, "travel_days", reason != "helper_died", "the helper did not die")
    wages = req_int(args, "last_month_wages_cents", max_val=MAX_CENTS)
    average = req_int(args, "average_monthly_wages_cents", default=wages, max_val=MAX_CENTS)

    notice, notes = _notice(args, rule["notice"], reason, since, last_day, average)
    in_lieu = notice["pay_instead_of_notice_cents"]

    # Severance or long service payment: two thirds of the last month's wages for every year (ss. 31G(1)(a) and 31V(1)(a)). The
    # split at 1 May 2025 is not for helpers: Sch. 11 needs MPF or occupational retirement contributions (s. 31ZEA(2)(c)).
    payment, amount = "none", 0
    if rule["payment"] or own_right:
        due = engine.eval_severance_lsp(
            commencement_date=since.isoformat(), termination_date=last_day.isoformat(), termination_monthly_wage_cents=wages,
            payment_type="sp" if redundancy else "lsp", scheme_contributions_payable=False,
        )
        if due["qualifying_service_met"]:
            payment = "severance_payment" if redundancy else "long_service_payment"
            amount = due["total_sp_lsp_cents"]
        elif reason == "helper_certified_permanently_unfit":
            raise ValueError("s. 10(aa) needs 5 years of service. Use ended_by_helper.")

    died = reason == "helper_died"
    travel = 0 if died else req_int(args, "travel_days", min_val=1, max_val=30) * facts["daily_travel_allowance_cents"]
    by_employer = in_lieu if rule["notice"] == "employer" else 0
    if by_employer is None:
        notes.append("employer_pays_cents is null for the same reason.")
    return {
        "rule_id": "fdh.id407_end_of_contract",
        "section": "ID 407 clauses 7, 10 to 12 and 14, Cap. 57 ss. 6 to 8A, 31B and 31R",
        "reason": reason,
        **notice,
        "cap57_payment": payment,
        "cap57_payment_cents": amount,
        "mpf_offset_cents": 0,
        "return_passage_due": not died,
        "travel_allowance_cents": travel,
        "employer_pays_cents": None if by_employer is None else by_employer + amount + travel,
        "notify_immigration_by": (
            (last_day + timedelta(days=facts["immigration_notice_days"])).isoformat() if rule["early"] else None
        ),
        "helper_may_stay_until": (
            (last_day + timedelta(days=facts["stay_after_termination_days"])).isoformat() if rule["early"] and not died else None
        ),
        "other_items_note": "employer_pays_cents leaves out unpaid wages, untaken annual leave and statutory holidays, and the "
                            "return ticket." + (" For a helper who died, the employer pays to send home the remains and personal "
                                                "property (clause 14)." if died else ""),
        "immigration_note": "Both sides notify the Immigration Department in writing if the contract ends early (clause 12). The "
                            "helper may stay for two weeks at most, or until their permission to stay ends if that is earlier.",
        "notice_note": "Annual leave does not count towards notice given by the employer (s. 6(2A)), but a helper who resigns "
                       "may take statutory annual leave during it (Kao, Lee & Yip v Lau Wing, FACV 7/2008). Maternity leave does "
                       "not count either (s. 6(2B)); that case did not deal with it. Either side may waive notice or payment when "
                       "notice is due (s. 8(a)). An employer may not give notice "
                       "during paid sick leave or after notice of pregnancy. A helper who leaves before the employer's notice ends, "
                       "without consent or payment, loses the Cap. 57 payment (ss. 31C(5) and 31S(2)).",
        "payment_note": "Severance pay needs redundancy and 24 months of service. Long service pay needs 5 years. Both use the last "
                        "month's wages for all the years, before and after 1 May 2025. (If the employer pays into an occupational "
                        "retirement scheme for the helper, use hk_severance_lsp_eval: s. 31ZEA(2).) The helper may choose the "
                        "average of the last 12 months instead (ss. 31G(2) and 31V(1A)). A gratuity for length of service under "
                        "the contract would be taken off (ss. 31I and 31Y)." + (
                            " After a death, the family has 30 days from the next day to apply, unless the Commissioner for Labour "
                            "allows longer (s. 31RA(2))." if died else ""),
    }, notes, None


def _agency_fee(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    wages = req_int(args, "first_month_wages_cents", max_val=MAX_CENTS)
    charged = req_int(args, "charged_to_helper_cents", max_val=MAX_CENTS)
    limit = wages * facts["agency_commission_percent"] // 100
    return {
        "rule_id": "cap57a.agency_commission",
        "section": "Cap. 57 s. 57 and Cap. 57A Sch. 2 Part II",
        "maximum_commission_cents": limit,
        "excess_cents": max(0, charged - limit),
        "within_limit": charged <= limit,
        "commission_note": "The only charge an agency may make to a job seeker, and only on wages already received. It does not "
                           "limit what the agency charges the employer.",
    }, [], None


_EVALUATORS = {"contract_check": _contract_check, "end_of_contract": _end_of_contract, "agency_fee": _agency_fee}


def handle_hk_fdh_contract_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes, last_date_checked = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    files = [FACT_FILE, *([SEVERANCE_FACT_FILE] if mode == "end_of_contract" else [])]
    # The Lean model does not take notice_ends_on.
    tier = ("tier1_official_vectors" if notes else "tier2_boundary_swept" if "notice_ends_on" in arguments
            else "tier3_lean4_proved")
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": tier,
        "lean_theorems": list(_MODE_LEAN_THEOREMS[mode]) if tier == "tier3_lean4_proved" else [],
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(file) for file in files],
    }
    if last_date_checked is None:
        return receipt
    guarded = apply_schedule_coverage_guard(
        receipt, fact_file=FACT_FILE, governing_date=last_date_checked.isoformat(),
        schedule_label="minimum allowable wage and food allowance",
    )
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {TOOL: handle_hk_fdh_contract_eval}
