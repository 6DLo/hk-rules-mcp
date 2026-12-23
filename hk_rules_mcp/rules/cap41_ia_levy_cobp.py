"""Policyholder levies and card loss limits. Each mode has its own authority and pin."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_ia_levy_card_cap_eval"
LEVY_FILE = "facts/cap41_ia_levy_cobp.json"
CARD_FILE = "facts/cap41_ia_levy_cobp_card.json"
LEVY_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap41.IaLevyCobp.levy_is_payable_exactly_under_section_4",
    "HKRules.Rules.Cap41.IaLevyCobp.rate_and_maximum_follow_the_schedule",
    "HKRules.Rules.Cap41.IaLevyCobp.levy_is_the_sum_of_the_charges_up_to_the_section_6_maximum",
    "HKRules.Rules.Cap41.IaLevyCobp.nearest_cent_is_the_only_one_within_half_a_cent",
    "HKRules.Rules.Cap41.IaLevyCobp.rounding_the_maximum_first_changes_nothing",
    "HKRules.Rules.Cap41.IaLevyCobp.class_I_and_2_business_is_treated_as_class_2",
    "HKRules.Rules.Cap41.IaLevyCobp.nonremittance_ceiling_is_the_greater_of_10000_and_20_times",
)
CARD_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap41.IaLevyCobp.cardholder_bears_the_whole_loss_exactly_for_fraud",
    "HKRules.Rules.Cap41.IaLevyCobp.issuer_bears_the_loss_exactly_in_the_section_39_1_cases",
    "HKRules.Rules.Cap41.IaLevyCobp.limit_applies_exactly_to_the_section_39_3_losses",
    "HKRules.Rules.Cap41.IaLevyCobp.no_figure_is_given_for_a_cash_advance_before_notice",
    "HKRules.Rules.Cap41.IaLevyCobp.result_is_left_open_exactly_for_conduct_visible_faults_and_late_reports",
    "HKRules.Rules.Cap41.IaLevyCobp.deadlines_are_60_and_90_days_later",
    "HKRules.Rules.Cap41.IaLevyCobp.in_time_flag_agrees_with_the_deadline_shown",
)
STATUTORY_CUTOFFS = {
    "ia_levy_phase_1": "2018-01-01",
    "ia_levy_phase_2": "2019-04-01",
    "ia_levy_phase_3": "2020-04-01",
    "ia_levy_phase_4": "2021-04-01",
}

MAX_PAYMENTS = 512
MAX_CENTS = 10**15
BUSINESSES = ("long_term", "general", "class_I_and_2")
CARD_TYPES = ("credit", "debit", "eps", "atm")
EVENTS = ("unauthorized_transaction", "cash_advance", "system_fault")
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_PAYMENTS = {"type": "array", "items": _CENTS, "minItems": 1, "maxItems": MAX_PAYMENTS}
_DATE = {"type": "string", "format": "date"}
# No "default" here: clients that fill in declared defaults would send fields of the other mode.
_FLAG = {"type": "boolean"}
_LEVY = {
    "policy_year_start": {
        **_DATE,
        "description": "Start of the policy year to which the payments belong (Cap. 41J s. 2). "
                       "Supply this directly, even for intervals over a year. Do not infer it from payment dates.",
    },
    "business": {
        "type": "string", "enum": list(BUSINESSES),
        "description": "Use class_I_and_2 for dual-class business including employer group life with medical cover.",
    },
    "general_class": {
        "type": "integer", "minimum": 1, "maximum": 17,
        "description": "Cap. 41 Sch. 1 Part 3 class number. Required only for general.",
    },
    "reinsurance": _FLAG,
    "captive_insurer": _FLAG,
    "scheduled": {
        "type": "boolean",
        "description": "Does the contract specify a premium payment schedule?",
    },
    "interval_months": {
        "type": "integer", "minimum": 0, "maximum": 10**9,
        "description": "Required only if scheduled. Whole months between successive scheduled due dates, "
                       "independent of the policy term. Use 12 for annual payments.",
    },
    "partial_month": {**_FLAG, "description": "A further fraction of a month in the scheduled interval. "
                                              "Can be true only if scheduled."},
    "payments_cents": {
        **_PAYMENTS,
        "description": "Each s. 3 premium in HK cents, after discounts and risk refunds, before commission "
                       "and ceded reinsurance. For scheduled business supply scheduled payments only, "
                       "one per annual or longer interval. Use one policy year and one cap group per call.",
    },
    "extra_payments_cents": {
        **_PAYMENTS,
        "description": "Extras sharing the scheduled cap, for the same policy year or s. 6(3) insurance period. "
                       "All entries must have the same governing policy-year start.",
    },
    "unremitted_levy_cents": {
        "type": "integer", "minimum": 1, "maximum": 10**14,
        "description": "Optional actual amount outstanding for the separate Cap. 41I s. 4(4) penalty ceiling.",
    },
}
_CARD = {
    "loss_date": {**_DATE, "description": "Date of the disputed transaction or direct loss, from 2023-12-07."},
    "card_type": {"type": "string", "enum": list(CARD_TYPES), "description": "Excludes stored value facilities."},
    "private_individual": {
        "type": "boolean",
        "description": "Must be true. Personal customer only. Business and corporate accounts are outside this tool.",
    },
    "event": {
        "type": "string", "enum": list(EVENTS),
        "description": "Unauthorized card-account loss, including loss from compromised credentials or card data. "
                       "Select cash_advance separately, or system_fault for direct terminal or system loss.",
    },
    "loss_cents": {**_CENTS, "description": "Affected card-account amount in HK cents, excluding indirect losses."},
    "fraudulent": {"type": "boolean", "description": "Fraud by the cardholder."},
    "gross_negligence": {"type": "boolean"},
    "prompt_notice": {
        "type": "boolean",
        "description": "Reported as soon as reasonably practicable on finding the card lost, stolen or compromised, "
                       "independent of statement deadlines. Does not affect undelivered or counterfeit cards or system "
                       "faults. A loss that arose because the issuer's reporting channels were down is outside this "
                       "tool, whatever is entered here (s. 38.3).",
    },
    "never_received": {**_FLAG, "description": "Misuse before the card arrived. Not for system_fault."},
    "after_adequate_notice": {
        **_FLAG,
        "description": "Unauthorized use after adequate notice of loss, theft or compromise to the issuer. "
                       "Not for system_fault.",
    },
    "counterfeit": {**_FLAG, "description": "Counterfeit card used. Not for system_fault."},
    "fault_obvious_or_warned": {
        "type": "boolean", "description": "Required only for system_fault. Obvious fault or displayed warning.",
    },
    "issuer_limit_cents": {
        **_CENTS, "description": "Optional issuer limit. If omitted, only the Code's outer ceiling is available.",
    },
    "statement_date": {**_DATE, "description": "Optional credit card statement date for s. 37.1."},
    "notice_received_date": {**_DATE, "description": "Optional date the issuer received the transaction dispute. "
                                            "Checked against the 60-day period if statement_date is given."},
}
_LEVY_REQUIRED = ["policy_year_start", "business", "scheduled", "payments_cents"]
_CARD_REQUIRED = ["loss_date", "card_type", "private_individual", "event", "loss_cents",
                  "fraudulent", "gross_negligence", "prompt_notice"]

TOOLS = [{
    "name": TOOL,
    "description": "Calculate a Cap. 41J insurance levy (levy) or assess personal card loss under the "
                   "non-statutory December 2023 Code of Banking Practice (card). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string", "enum": ["levy", "card"],
                "description": f"levy requires {', '.join(_LEVY_REQUIRED)}. card requires {', '.join(_CARD_REQUIRED)}. "
                               "Omitted optional flags count as false. Fields of the other mode are rejected.",
            },
            **_LEVY, **_CARD,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], key: str) -> date:
    day = req_iso_date(args.get(key), key)
    if day.isoformat() != args[key]:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return day


def _payments(args: dict[str, Any], key: str) -> list[int]:
    values = args[key]
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_PAYMENTS:
        raise ValueError(f"{key} must contain 1 to {MAX_PAYMENTS} payments.")
    return [req_int({key: v}, key, max_val=MAX_CENTS) for v in values]


def _nearest_cent(numerator: int, denominator: int) -> int:
    # Cap. 41J s. 7 specifies nearest cent. Exact halves go up by convention.
    return (2 * numerator + denominator) // (2 * denominator)


def _payment_group(args: dict[str, Any]) -> tuple[list[int], str, int]:
    """Return premiums, cap scope and the numerator of the cap ratio over 12."""
    payments = _payments(args, "payments_cents")
    if not req_bool(args, "scheduled", default=False):
        # partial_month=false says nothing about a schedule, so only true conflicts.
        if {"interval_months", "extra_payments_cents"} & args.keys() or req_bool(args, "partial_month", default=False):
            raise ValueError("Schedule fields require scheduled=true.")
        return payments, "per_payment", 12

    whole = req_int(args, "interval_months", max_val=10**9)
    part = req_bool(args, "partial_month", default=False)
    if whole == 0 and not part:
        raise ValueError("The scheduled interval must be positive.")
    if whole >= 12 and len(payments) != 1:
        raise ValueError("Supply one scheduled premium for an annual or longer interval.")
    if "extra_payments_cents" in args:
        payments += _payments(args, "extra_payments_cents")

    # s. 6(3) groups extras over the insurance period, even when it exceeds a year.
    if whole > 12 or (whole == 12 and part):
        return payments, "insurance_period", whole + (1 if part else 0)
    return payments, "policy_year", 12


def _levy(args: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(LEVY_FILE)
    start = _date(args, "policy_year_start").isoformat()
    business = req_enum(args, "business", BUSINESSES)
    if business == "general":
        general_class = req_int(args, "general_class", min_val=1, max_val=17)
        specified = general_class in facts["specified_general_classes"]
    else:
        if "general_class" in args:
            raise ValueError("general_class is only used with general business.")
        specified = True
    payments, scope, months = _payment_group(args)
    reinsurance = req_bool(args, "reinsurance", default=False)
    captive = req_bool(args, "captive_insurer", default=False)
    phase = next((p for p in reversed(facts["phases"]) if start >= p["start"]), None)
    exclusions = []
    if not phase:
        exclusions.append("outside_schedule")
    if not specified:
        exclusions.append("outside_specified_general_business")
    if reinsurance:
        exclusions.append("reinsurance")
    if captive:
        exclusions.append("captive_insurer")

    category = "long_term" if business == "long_term" else "general"
    rate = base = 0
    if phase and not exclusions:
        rate = phase["rate_ppm"]
        base = phase[category + "_cents"]
    cap = _nearest_cent(base * months, 12)
    # ss. 4-7 and Cap. 41I s. 3(1): charge each premium separately before aggregating.
    amounts = [_nearest_cent(p * rate, 1_000_000) for p in payments]
    if scope == "per_payment":
        total = sum(min(amount, cap) for amount in amounts)
    else:
        total = min(sum(amounts), cap)

    penalties = facts["penalty_limits"].copy()
    if "unremitted_levy_cents" in args:
        outstanding = req_int(args, "unremitted_levy_cents", min_val=1, max_val=10**14)
        penalties["nonremittance_max_cents"] = max(
            penalties["nonremittance_base_cents"], outstanding * penalties["nonremittance_multiple"]
        )
    return {
        "rule_id": "cap41j.policyholder_levy",
        "policy_year_start": start,
        "business": business,
        "exclusions": exclusions,
        "cap_category": category if not exclusions else None,
        "rate_ppm": rate,
        "base_cap_cents": base,
        "cap_scope": scope,
        "cap_months": months,
        "effective_cap_cents": cap,
        "payment_count": len(payments),
        "levy_cents": total,
        "rounding": "Nearest cent per payment. Exact half cents round up by assumption.",
        "penalty_limits_for_information_only": penalties,
        "nonremittance_rule": "Cap. 41I s. 4(4) uses the higher of the base and the multiple of unremitted levies. "
                              "Unpaid policyholder levies are subject to the separate reporting rule in s. 4(6).",
        "refund_rule": "Cap. 41I s. 8 requires a refund of levy amounts no longer due.",
        "fact_provenance": [fact_pin_for(LEVY_FILE)],
    }


def _dispute(args: dict[str, Any], facts: dict[str, Any], loss: date) -> dict[str, Any]:
    days = facts["investigation_days"]
    guidance: dict[str, Any] = {
        "investigation_days_from_receipt": days,
        "investigation_exception": "Circumstances outside the issuer's control (s. 37.2).",
        "interest_rule": "For reports before payment is due, the disputed sum can be withheld without interest, "
                         "finance charges or adverse credit reporting during investigation. Reserved charges "
                         "may be reinstated for the whole period if the claim proves unfounded (s. 37.3).",
    }
    if args["card_type"] == "credit":
        guidance["report_days_from_statement"] = facts["credit_statement_days"]
        guidance["statement_rule"] = (
            "The issuer may treat a credit card statement as final after late reporting, "
            "subject to s. 37.1(a)-(c). This period does not replace prompt loss notification."
        )
    elif "statement_date" in args:
        raise ValueError("The s. 37.1 statement period is for credit cards only.")
    for key, limit, field in (
        ("statement_date", facts["credit_statement_days"], "report_by"),
        ("notice_received_date", days, "investigation_target"),
    ):
        if key in args:
            start = _date(args, key)
            if start < loss:
                raise ValueError(f"{key} cannot precede the disputed transaction.")
            guidance[field] = (start + timedelta(days=limit)).isoformat()
    if "report_by" in guidance and "notice_received_date" in args:
        guidance["within_statement_window"] = args["notice_received_date"] <= guidance["report_by"]
    return guidance


def _card(args: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(CARD_FILE)
    loss_date = _date(args, "loss_date")
    if loss_date.isoformat() < facts["effective_from"]:
        raise ValueError("This edition of the Code applies from 2023-12-07.")
    if not req_bool(args, "private_individual", default=False):
        raise ValueError("Only private individual customers are supported.")
    card = req_enum(args, "card_type", CARD_TYPES)
    event = req_enum(args, "event", EVENTS)
    loss = req_int(args, "loss_cents", max_val=MAX_CENTS)
    fraud = req_bool(args, "fraudulent", default=False)
    gross = req_bool(args, "gross_negligence", default=False)
    prompt = req_bool(args, "prompt_notice", default=False)
    never_received = req_bool(args, "never_received", default=False)
    after_notice = req_bool(args, "after_adequate_notice", default=False)
    counterfeit = req_bool(args, "counterfeit", default=False)
    if (event == "system_fault") != ("fault_obvious_or_warned" in args):
        raise ValueError("Supply fault_obvious_or_warned exactly for a direct system fault.")
    fault_excluded = req_bool(args, "fault_obvious_or_warned", default=False)
    if event == "system_fault" and (never_received or after_notice or counterfeit):
        raise ValueError(
            "never_received, after_adequate_notice and counterfeit describe card misuse, not a system_fault. "
            "Use event=unauthorized_transaction or cash_advance."
        )
    ceiling = facts["card_limit_cents"]
    limit = req_int(args, "issuer_limit_cents", default=ceiling, max_val=MAX_CENTS)

    dispute = _dispute(args, facts, loss_date)
    receipt: dict[str, Any] = {
        "rule_id": "cobp.card_loss",
        "authority": "Non-statutory Code of Banking Practice (December 2023), issued on a voluntary basis by the "
                     "Hong Kong Association of Banks and the DTC Association and endorsed by the HKMA, which expects "
                     "all authorized institutions to comply (s. 1.4).",
        "loss_date": loss_date.isoformat(),
        "card_type": card,
        "event": event,
        "dispute": dispute,
        "reporting_outage_note": "Not tested here. If the issuer's reporting channels were down, the issuer is liable for "
                                 "any loss due to non-notification, provided the cardholder gives notice within a "
                                 "reasonable time after they are back (s. 38.3).",
        "fact_provenance": [fact_pin_for(CARD_FILE)],
    }
    if loss_date.isoformat() < facts["transition_ends"]:
        receipt["transition_note"] = (
            "Institutions had 6 months from 7 December 2023 to comply in full, or 12 months for provisions "
            "needing system changes (s. 1.5)."
        )
    if event == "cash_advance":
        # Only the s. 39.3 ceiling is excluded. Other loss allocation rules remain separate.
        receipt["cash_advance_cap"] = "not_applicable"
    # s. 39.1(a), (c) and (d) have no exception for late notice: that limb of s. 39.4 is about lost or stolen cards.
    # Only s. 39.1(b), use after adequate notice, is expressly subject to s. 39.4.
    issuer_case = never_received or counterfeit or (event == "system_fault" and not fault_excluded)
    late = not prompt and event != "system_fault"
    # Validate all fields before applying the priority rules, including overlapping cases.
    if fraud:
        receipt.update(result="full_loss", section="39.4", holder_liability_cents=loss)
    elif issuer_case and gross:
        receipt.update(
            result="undetermined", section="39.1 and 39.4", max_liability_cents=loss,
            conflict_note="s. 39.1 puts this loss on the issuer, but s. 39.4 says a grossly negligent cardholder may "
                          "be liable. The Code does not say which prevails.",
        )
    elif not issuer_case and (gross or late):
        receipt.update(result="undetermined", section="39.4", max_liability_cents=loss)
    elif event == "system_fault" and fault_excluded:
        # A visible or announced fault alone establishes neither full liability nor a card-loss cap.
        receipt.update(result="undetermined", section="39.1(c)", max_liability_cents=loss)
    elif dispute.get("within_statement_window") is False:
        # s. 37.1 is not limited to losses under the s. 39.3 cap, so it also puts the s. 39.1 cases in doubt.
        receipt.update(
            result="undetermined", section="37.1", max_liability_cents=loss,
            statement_note="Reported after the statement period, so the issuer may treat the statement as conclusive. "
                           "It should not do so for (a) third-party forgery or fraud where it failed to exercise "
                           "reasonable care and skill, (b) forgery or fraud by its own staff or agents, or (c) other "
                           "transactions arising from its own or their default or negligence. The Code does not say "
                           "how s. 37.1 affects the loss allocation in s. 39.",
        )
    elif issuer_case or after_notice:
        receipt.update(result="issuer_bears_loss", section="39.1", holder_liability_cents=0,
                       issuer_scope="Incorrect account charges and related interest (s. 39.2).")
    elif event == "cash_advance":
        receipt.update(result="cap_not_applicable", section="39.3")
    else:
        receipt.update(
            result="capped", section="39.3", max_liability_cents=min(loss, limit, ceiling),
            issuer_limit_supplied="issuer_limit_cents" in args,
            limit_note="Upper bound only. The issuer may specify a lower limit.",
        )
    return receipt


def handle_hk_ia_levy_card_cap_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", ("levy", "card"))
    fields, required = (_LEVY, _LEVY_REQUIRED) if mode == "levy" else (_CARD, _CARD_REQUIRED)
    if arguments.keys() - fields.keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode} mode.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in required if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode} mode: {', '.join(missing)}.")
    result, theorems = (
        (_levy(arguments), LEVY_LEAN_THEOREMS) if mode == "levy" else (_card(arguments), CARD_LEAN_THEOREMS)
    )
    return {
        "ok": True, "mode": mode, "verification_tier": "tier3_lean4_proved", "lean_theorems": list(theorems), **result,
    }


HANDLERS = {TOOL: handle_hk_ia_levy_card_cap_eval}
