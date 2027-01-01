"""Cap. 571I Client Money & Cap. 571H Client Securities segregation, standing authority, repledging, and penalty gates."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "securities"
FACT_FILE = "facts/cap571i_cap571h_client_money_securities.json"
RULE_ID = "securities.cap571i_cap571h_client_assets"
VERIFICATION_TIER = "tier3_lean4_proved"
STATUTORY_CUTOFFS = {
    "cap571i_commencement": "2003-04-01",
    "cap571h_commencement": "2003-04-01",
    "cap571h_s8a_transitional_180_commencement": "2006-10-01",
    "cap571h_s8a_permanent_140_commencement": "2007-10-01",
}

EVALUATION_MODES = (
    "cap571i_client_money",
    "cap571h_safe_custody",
    "standing_authority",
    "cap571h_repledging_limit",
)
MONEY_EVENT_TYPES = (
    "receipt_segregation",
    "non_client_money_removal",
    "non_compliance_notice",
)
AUTHORITY_REGIMES = (
    "cap571i_client_money",
    "cap571h_client_securities",
)

ALL_ALLOWED_KEYS = frozenset(
    {
        "evaluation_mode",
        "intent_to_defraud",
        # cap571i_client_money & cap571h_safe_custody
        "event_date",
        "action_date",
        "business_days_elapsed",
        # cap571i_client_money only
        "money_event_type",
        "settlement_or_margin_due_within_2bd",
        # cap571h_safe_custody only
        "deposited_in_safe_custody",
        # standing_authority only
        "authority_regime",
        "is_professional_investor",
        "authority_start_date",
        "authority_expiry_date",
        "is_deemed_renewal",
        "reminder_notice_days_before_expiry",
        "client_objected_before_expiry",
        "confirmation_sent_days_after_expiry",
        # cap571h_repledging_limit only
        "assessment_date",
        "intermediary_licensed_before_2006_10_01",
        "aggregate_repledged_value_cents",
        "aggregate_margin_loans_cents",
        "cure_business_days_elapsed",
    }
)

MODE_ALLOWED_KEYS: dict[str, frozenset[str]] = {
    "cap571i_client_money": frozenset(
        {
            "evaluation_mode",
            "money_event_type",
            "event_date",
            "action_date",
            "business_days_elapsed",
            "settlement_or_margin_due_within_2bd",
            "intent_to_defraud",
        }
    ),
    "cap571h_safe_custody": frozenset(
        {
            "evaluation_mode",
            "event_date",
            "action_date",
            "deposited_in_safe_custody",
            "business_days_elapsed",
            "intent_to_defraud",
        }
    ),
    "standing_authority": frozenset(
        {
            "evaluation_mode",
            "authority_regime",
            "is_professional_investor",
            "authority_start_date",
            "authority_expiry_date",
            "is_deemed_renewal",
            "reminder_notice_days_before_expiry",
            "client_objected_before_expiry",
            "confirmation_sent_days_after_expiry",
            "intent_to_defraud",
        }
    ),
    "cap571h_repledging_limit": frozenset(
        {
            "evaluation_mode",
            "assessment_date",
            "intermediary_licensed_before_2006_10_01",
            "aggregate_repledged_value_cents",
            "aggregate_margin_loans_cents",
            "cure_business_days_elapsed",
            "intent_to_defraud",
        }
    ),
}

LEAN_THEOREMS = [
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.cap571i_segregation_deadline_exact_1bd_unless_2bd_exempt",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.cap571i_non_client_and_notice_deadline_exact_1bd",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.cap571h_safe_custody_deposit_required",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.standing_authority_12m_cap_non_pi_only",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.calendar_days_between_self",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.standing_authority_deemed_renewal_gates",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.repledging_cap_effective_date_routing",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.repledging_excess_zero_when_within_cap",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.penalty_zero_when_compliant",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.fraud_penalty_strictly_dominates_non_fraud",
    "HKRules.Rules.SFC.Cap571iCap571hClientAssets.all_gates_passed_iff_empty_deficiencies",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571i_cap571h_client_assets_eval",
        "description": (
            "Deterministic Hong Kong Securities and Futures (Client Money) Rules (Cap. 571I, commenced 2003-04-01) "
            "and Client Securities Rules (Cap. 571H, commenced 2003-04-01; s.8A repledging limit 2006-10-01 "
            "transitional 180% -> 2007-10-01 permanent 140%) evaluator using discriminated evaluation_mode: "
            "'cap571i_client_money' (s.4(4) 1-BD segregation, s.4(3)(a)(ii) 2-BD settlement/margin exemption, "
            "s.10 1-BD non-client money removal, s.11 1-BD SFC non-compliance notice, s.12 penalties), "
            "'cap571h_safe_custody' (s.5 safe-custody deposit as soon as reasonably practicable, s.13 penalties), "
            "'standing_authority' (Cap. 571I s.8 / Cap. 571H s.4 12-month non-PI cap with PI exemption, "
            "14-day pre-expiry reminder, non-objection, 7-day post-expiry confirmation), and "
            "'cap571h_repledging_limit' (s.8A effective-date-routed 180%/140% aggregate margin collateral cap, "
            "s.8A(3) next-business-day cure window, s.12 1-BD notice, s.13 penalty ceilings)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "evaluation_mode": {
                    "type": "string",
                    "enum": list(EVALUATION_MODES),
                    "description": "Discriminated compliance check mode.",
                },
                "money_event_type": {
                    "type": "string",
                    "enum": list(MONEY_EVENT_TYPES),
                    "description": "Required when evaluation_mode='cap571i_client_money'.",
                },
                "event_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD receipt or awareness date (modes: cap571i_client_money, cap571h_safe_custody).",
                },
                "action_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD action or assessment date >= event_date.",
                },
                "business_days_elapsed": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36600,
                    "description": "Integer business days elapsed between event_date and action_date (must be <= calendar days elapsed).",
                },
                "settlement_or_margin_due_within_2bd": {
                    "type": "boolean",
                    "description": "Required when money_event_type='receipt_segregation' (Cap. 571I s.4(3)(a)(ii)).",
                },
                "deposited_in_safe_custody": {
                    "type": "boolean",
                    "description": "Required when evaluation_mode='cap571h_safe_custody' (Cap. 571H s.5).",
                },
                "authority_regime": {
                    "type": "string",
                    "enum": list(AUTHORITY_REGIMES),
                    "description": "Required when evaluation_mode='standing_authority'.",
                },
                "is_professional_investor": {
                    "type": "boolean",
                    "description": "True if client is a professional investor exempt from 12-month standing-authority cap.",
                },
                "authority_start_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD start date of standing authority.",
                },
                "authority_expiry_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD expiry date (> authority_start_date).",
                },
                "is_deemed_renewal": {
                    "type": "boolean",
                    "description": "True if relying on passive deemed renewal of standing authority.",
                },
                "reminder_notice_days_before_expiry": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36600,
                    "description": "Required only when is_deemed_renewal=True (must be >= 14 days).",
                },
                "client_objected_before_expiry": {
                    "type": "boolean",
                    "description": "Required only when is_deemed_renewal=True.",
                },
                "confirmation_sent_days_after_expiry": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36600,
                    "description": "Required only when is_deemed_renewal=True (must be <= 7 days).",
                },
                "assessment_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD assessment date for Cap. 571H s.8A repledging limit.",
                },
                "intermediary_licensed_before_2006_10_01": {
                    "type": "boolean",
                    "description": "True if intermediary was licensed before 2006-10-01 (transitional 180% cap until 2007-09-30).",
                },
                "aggregate_repledged_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1000000000000000,
                    "description": "Aggregate market value of repledged margin collateral in HK cents (integer only).",
                },
                "aggregate_margin_loans_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1000000000000000,
                    "description": "Aggregate margin loan balance in HK cents (integer only).",
                },
                "cure_business_days_elapsed": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36600,
                    "description": "Business days elapsed while repledged collateral remains above cap (s.8A(3) allows <= 1 BD).",
                },
                "intent_to_defraud": {
                    "type": "boolean",
                    "description": "Required boolean selecting standard vs intent-to-defraud statutory penalty tier.",
                },
            },
            "required": ["evaluation_mode", "intent_to_defraud"],
        },
    }
]


def _req_iso_date_strict(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or raw != raw.strip() or len(raw) != 10:
        raise ValueError(f"Field {field!r} must be an exact YYYY-MM-DD string with no whitespace.")
    return req_iso_date(raw, field)


def _req_bool_strict(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"Missing required boolean field: {key}")
    return req_bool(arguments, key, default=False)


def _reject_unexpected_keys(arguments: dict[str, Any], allowed: frozenset[str], context: str) -> None:
    extra = sorted(k for k in arguments if k not in allowed)
    if extra:
        raise ValueError(f"Unexpected or cross-mode field(s) for {context}: {', '.join(extra)}")


def _is_leap_year(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)


def _days_in_month(y: int, m: int) -> int:
    if m in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if m in (4, 6, 9, 11):
        return 30
    return 29 if _is_leap_year(y) else 28


def _exceeds_months_cap(start: dt.date, expiry: dt.date, max_months: int) -> bool:
    total_months = (start.month - 1) + max_months
    target_year = start.year + (total_months // 12)
    target_month = (total_months % 12) + 1
    target_day = min(start.day, _days_in_month(target_year, target_month))
    cap_date = dt.date(target_year, target_month, target_day)
    return expiry > cap_date


def _calendar_days_between(start: dt.date, end: dt.date) -> int:
    return (end - start).days


def _penalty_receipt(
    *,
    facts: dict[str, Any],
    compliant: bool,
    core_breach: bool,
    intent_to_defraud: bool,
    section_core_std: str,
    section_core_fraud: str,
    section_minor_std: str,
    section_minor_fraud: str,
) -> dict[str, Any]:
    if compliant:
        return {
            "penalty_section": "none",
            "penalty_indictable_fine_hkd": 0,
            "penalty_indictable_imprisonment_months": 0,
            "penalty_summary_fine_hkd": 0,
            "penalty_summary_imprisonment_months": 0,
        }
    if core_breach:
        if intent_to_defraud:
            return {
                "penalty_section": section_core_fraud,
                "penalty_indictable_fine_hkd": facts["fraud_core_indictable_fine_hkd"],
                "penalty_indictable_imprisonment_months": facts["fraud_core_indictable_months"],
                "penalty_summary_fine_hkd": facts["fraud_core_summary_fine_hkd"],
                "penalty_summary_imprisonment_months": facts["fraud_core_summary_months"],
            }
        return {
            "penalty_section": section_core_std,
            "penalty_indictable_fine_hkd": facts["core_breach_indictable_fine_hkd"],
            "penalty_indictable_imprisonment_months": facts["core_breach_indictable_months"],
            "penalty_summary_fine_hkd": facts["fine_level_6_hkd"],
            "penalty_summary_imprisonment_months": facts["core_breach_summary_months"],
        }
    fine = facts["fine_level_6_hkd"] if intent_to_defraud else facts["fine_level_3_hkd"]
    return {
        "penalty_section": section_minor_fraud if intent_to_defraud else section_minor_std,
        "penalty_indictable_fine_hkd": 0,
        "penalty_indictable_imprisonment_months": 0,
        "penalty_summary_fine_hkd": fine,
        "penalty_summary_imprisonment_months": 0,
    }


def _base_receipt(mode: str, facts: dict[str, Any]) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "evaluation_mode": mode,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
        "lean_theorems": LEAN_THEOREMS,
        "ordinance_ref": facts["ordinance"],
    }


def handle_cap571i_cap571h_client_assets_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    _reject_unexpected_keys(arguments, ALL_ALLOWED_KEYS, "hk_cap571i_cap571h_client_assets_eval")

    facts = load_fact_json(FACT_FILE)
    cap571i_comm = dt.date.fromisoformat(facts["cap571i_commencement_date"])
    cap571h_comm = dt.date.fromisoformat(facts["cap571h_commencement_date"])
    s8a_comm = dt.date.fromisoformat(facts["cap571h_s8a_commencement_date"])
    s8a_140_date = dt.date.fromisoformat(facts["cap571h_s8a_permanent_140_date"])

    mode = req_enum(arguments, "evaluation_mode", EVALUATION_MODES)
    _reject_unexpected_keys(arguments, MODE_ALLOWED_KEYS[mode], f"evaluation_mode={mode}")
    intent_to_defraud = _req_bool_strict(arguments, "intent_to_defraud")

    res = _base_receipt(mode, facts)
    deficiencies: list[str] = []

    if mode == "cap571i_client_money":
        event_type = req_enum(arguments, "money_event_type", MONEY_EVENT_TYPES)
        event_date = _req_iso_date_strict(arguments.get("event_date"), "event_date")
        action_date = _req_iso_date_strict(arguments.get("action_date"), "action_date")
        if event_date < cap571i_comm:
            raise ValueError(
                f"event_date must be on or after Cap. 571I commencement ({facts['cap571i_commencement_date']})."
            )
        if action_date < event_date:
            raise ValueError("action_date must be on or after event_date.")
        bd_elapsed = req_int(arguments, "business_days_elapsed", min_val=0, max_val=36600)
        cal_days = _calendar_days_between(event_date, action_date)
        if bd_elapsed > cal_days:
            raise ValueError(
                "business_days_elapsed cannot exceed calendar days elapsed between event_date and action_date."
            )

        seg_exempt = False
        if event_type == "receipt_segregation":
            due_2bd = _req_bool_strict(arguments, "settlement_or_margin_due_within_2bd")
            seg_exempt = due_2bd
            deadline_bd = (
                facts["cap571i_settlement_margin_exemption_bd"]
                if due_2bd
                else facts["cap571i_segregation_deadline_bd"]
            )
            compliant = bd_elapsed <= deadline_bd
            if not compliant:
                deficiencies.append("cap571i_s4_segregation_deadline_exceeded")
            core_breach = True
            sfc_notice_bd = 0 if compliant else facts["cap571i_non_compliance_notice_bd"]
            section_ref = "Cap. 571I s. 4(3)(a)(ii)" if seg_exempt else "Cap. 571I s. 4(4)"
        elif event_type == "non_client_money_removal":
            if "settlement_or_margin_due_within_2bd" in arguments:
                raise ValueError(
                    "settlement_or_margin_due_within_2bd is only valid for money_event_type='receipt_segregation'."
                )
            deadline_bd = facts["cap571i_non_client_money_removal_bd"]
            compliant = bd_elapsed <= deadline_bd
            if not compliant:
                deficiencies.append("cap571i_s10_non_client_money_removal_overdue")
            core_breach = False
            sfc_notice_bd = 0 if compliant else facts["cap571i_non_compliance_notice_bd"]
            section_ref = "Cap. 571I s. 10"
        else:  # non_compliance_notice
            if "settlement_or_margin_due_within_2bd" in arguments:
                raise ValueError(
                    "settlement_or_margin_due_within_2bd is only valid for money_event_type='receipt_segregation'."
                )
            deadline_bd = facts["cap571i_non_compliance_notice_bd"]
            compliant = bd_elapsed <= deadline_bd
            if not compliant:
                deficiencies.append("cap571i_s11_sfc_notice_overdue")
            core_breach = False
            sfc_notice_bd = deadline_bd
            section_ref = "Cap. 571I s. 11"

        pen = _penalty_receipt(
            facts=facts,
            compliant=compliant,
            core_breach=core_breach,
            intent_to_defraud=intent_to_defraud,
            section_core_std="Cap. 571I s. 12(1)",
            section_core_fraud="Cap. 571I s. 12(2)",
            section_minor_std="Cap. 571I s. 12(3)",
            section_minor_fraud="Cap. 571I s. 12(4)",
        )
        res.update(
            {
                "money_event_type": event_type,
                "section_ref": section_ref,
                "event_date": event_date.isoformat(),
                "action_date": action_date.isoformat(),
                "business_days_elapsed": bd_elapsed,
                "deadline_business_days": deadline_bd,
                "segregation_exempt": seg_exempt,
                "sfc_notice_deadline_business_days": sfc_notice_bd,
                "intent_to_defraud": intent_to_defraud,
                "all_gates_passed": len(deficiencies) == 0,
                "deficiencies": deficiencies,
                "statutory_note": facts["legacy_note"],
                **pen,
            }
        )
        if event_type == "receipt_segregation":
            res["legacy_pre_sfo_grace_business_days"] = facts["cap571i_legacy_pre_sfo_grace_bd"]
        return res

    if mode == "cap571h_safe_custody":
        event_date = _req_iso_date_strict(arguments.get("event_date"), "event_date")
        action_date = _req_iso_date_strict(arguments.get("action_date"), "action_date")
        if event_date < cap571h_comm:
            raise ValueError(
                f"event_date must be on or after Cap. 571H commencement ({facts['cap571h_commencement_date']})."
            )
        if action_date < event_date:
            raise ValueError("action_date must be on or after event_date.")
        deposited = _req_bool_strict(arguments, "deposited_in_safe_custody")
        bd_elapsed = req_int(arguments, "business_days_elapsed", min_val=0, max_val=36600)
        cal_days = _calendar_days_between(event_date, action_date)
        if bd_elapsed > cal_days:
            raise ValueError(
                "business_days_elapsed cannot exceed calendar days elapsed between event_date and action_date."
            )

        compliant = deposited
        promptness_review = deposited and (bd_elapsed > facts["cap571h_s5_promptness_review_advisory_bd"])
        if not deposited:
            deficiencies.append("cap571h_s5_not_deposited_in_safe_custody")
        sfc_notice_bd = 0 if compliant else facts["cap571h_non_compliance_notice_bd"]
        pen = _penalty_receipt(
            facts=facts,
            compliant=compliant,
            core_breach=True,
            intent_to_defraud=intent_to_defraud,
            section_core_std="Cap. 571H s. 13(3)",
            section_core_fraud="Cap. 571H s. 13(4)",
            section_minor_std="Cap. 571H s. 13(1)",
            section_minor_fraud="Cap. 571H s. 13(2)",
        )
        res.update(
            {
                "section_ref": "Cap. 571H s. 5",
                "event_date": event_date.isoformat(),
                "action_date": action_date.isoformat(),
                "deposited_in_safe_custody": deposited,
                "business_days_elapsed": bd_elapsed,
                "promptness_review_required": promptness_review,
                "sfc_notice_deadline_business_days": sfc_notice_bd,
                "intent_to_defraud": intent_to_defraud,
                "all_gates_passed": len(deficiencies) == 0,
                "deficiencies": deficiencies,
                "statutory_note": facts["cap571h_deposit_note"],
                **pen,
            }
        )
        return res

    if mode == "standing_authority":
        regime = req_enum(arguments, "authority_regime", AUTHORITY_REGIMES)
        is_pi = _req_bool_strict(arguments, "is_professional_investor")
        start_date = _req_iso_date_strict(arguments.get("authority_start_date"), "authority_start_date")
        expiry_date = _req_iso_date_strict(arguments.get("authority_expiry_date"), "authority_expiry_date")
        comm = cap571i_comm if regime == "cap571i_client_money" else cap571h_comm
        if start_date < comm:
            raise ValueError(f"authority_start_date must be on or after {comm.isoformat()}.")
        if expiry_date <= start_date:
            raise ValueError("authority_expiry_date must be strictly after authority_start_date.")
        is_renewal = _req_bool_strict(arguments, "is_deemed_renewal")

        renewal_keys = (
            "reminder_notice_days_before_expiry",
            "client_objected_before_expiry",
            "confirmation_sent_days_after_expiry",
        )
        if is_renewal:
            reminder_days = req_int(arguments, "reminder_notice_days_before_expiry", min_val=0, max_val=36600)
            client_objected = _req_bool_strict(arguments, "client_objected_before_expiry")
            confirmation_days = req_int(arguments, "confirmation_sent_days_after_expiry", min_val=0, max_val=36600)
        else:
            bad = [k for k in renewal_keys if k in arguments]
            if bad:
                raise ValueError(
                    f"Renewal-only field(s) rejected when is_deemed_renewal=False: {', '.join(bad)}"
                )
            reminder_days = 0
            client_objected = False
            confirmation_days = 0

        max_months = facts["standing_authority_max_months_non_pi"]
        req_reminder_days = facts["standing_authority_reminder_days"]
        max_confirm_days = facts["standing_authority_confirmation_days"]

        duration_days = _calendar_days_between(start_date, expiry_date)
        exceeds_12m_cap = (not is_pi) and _exceeds_months_cap(start_date, expiry_date, max_months)
        if exceeds_12m_cap:
            deficiencies.append("standing_authority_exceeds_12_month_cap")

        if is_renewal:
            if reminder_days < req_reminder_days:
                deficiencies.append("standing_authority_reminder_less_than_14_days")
            if client_objected:
                deficiencies.append("standing_authority_client_objected")
            if confirmation_days > max_confirm_days:
                deficiencies.append("standing_authority_confirmation_exceeds_7_days")

        compliant = len(deficiencies) == 0
        # Only a valid deemed renewal missing the 7-day post-expiry written confirmation
        # breaches Cap. 571I s. 8(4) / Cap. 571H s. 4(4) (s. 12(3)-(4) / s. 13(1)-(2)).
        confirmation_offence = (
            is_renewal
            and (not exceeds_12m_cap)
            and (reminder_days >= req_reminder_days)
            and (not client_objected)
            and (confirmation_days > max_confirm_days)
        )
        if regime == "cap571i_client_money":
            minor_std, minor_fraud = "Cap. 571I s. 12(3)", "Cap. 571I s. 12(4)"
        else:
            minor_std, minor_fraud = "Cap. 571H s. 13(1)", "Cap. 571H s. 13(2)"
        pen = _penalty_receipt(
            facts=facts,
            compliant=not confirmation_offence,
            core_breach=False,
            intent_to_defraud=intent_to_defraud,
            section_core_std=minor_std,
            section_core_fraud=minor_fraud,
            section_minor_std=minor_std,
            section_minor_fraud=minor_fraud,
        )
        section_ref = "Cap. 571I s. 8" if regime == "cap571i_client_money" else "Cap. 571H s. 4"
        res.update(
            {
                "authority_regime": regime,
                "section_ref": section_ref,
                "is_professional_investor": is_pi,
                "authority_start_date": start_date.isoformat(),
                "authority_expiry_date": expiry_date.isoformat(),
                "duration_calendar_days": duration_days,
                "max_months_cap_applicable": not is_pi,
                "max_months_cap": 0 if is_pi else max_months,
                "exceeds_12_month_cap": exceeds_12m_cap,
                "is_deemed_renewal": is_renewal,
                "reminder_notice_days_before_expiry": reminder_days if is_renewal else None,
                "required_reminder_days": req_reminder_days,
                "client_objected_before_expiry": client_objected if is_renewal else None,
                "confirmation_sent_days_after_expiry": confirmation_days if is_renewal else None,
                "max_confirmation_days": max_confirm_days,
                "intent_to_defraud": intent_to_defraud,
                "all_gates_passed": compliant,
                "deficiencies": deficiencies,
                "statutory_note": facts["standing_authority_note"],
                **pen,
            }
        )
        return res

    # mode == "cap571h_repledging_limit"
    assessment_date = _req_iso_date_strict(arguments.get("assessment_date"), "assessment_date")
    if assessment_date < cap571h_comm:
        raise ValueError(
            f"assessment_date must be on or after Cap. 571H commencement ({facts['cap571h_commencement_date']})."
        )
    licensed_pre = _req_bool_strict(arguments, "intermediary_licensed_before_2006_10_01")
    repledged_cents = req_int(arguments, "aggregate_repledged_value_cents", min_val=0, max_val=1000000000000000)
    margin_loans_cents = req_int(arguments, "aggregate_margin_loans_cents", min_val=0, max_val=1000000000000000)
    cure_bd = req_int(arguments, "cure_business_days_elapsed", min_val=0, max_val=36600)

    if assessment_date < s8a_comm:
        regime_name = "pre_section_8a_no_statutory_cap"
        limit_applies = False
        cap_pct = 0
    elif assessment_date < s8a_140_date and licensed_pre:
        regime_name = "transitional_180_pct"
        limit_applies = True
        cap_pct = facts["cap571h_s8a_transitional_repledging_cap_pct"]
    else:
        regime_name = "permanent_140_pct"
        limit_applies = True
        cap_pct = facts["cap571h_s8a_permanent_repledging_cap_pct"]

    max_repledged_cents = (margin_loans_cents * cap_pct) // 100 if limit_applies else 0
    exceeds_cap = limit_applies and (repledged_cents > max_repledged_cents)
    excess_cents = (repledged_cents - max_repledged_cents) if exceeds_cap else 0
    cure_deadline_bd = facts["cap571h_s8a_cure_deadline_bd"]
    within_cure_window = exceeds_cap and (cure_bd <= cure_deadline_bd)
    uncured_breach = exceeds_cap and (cure_bd > cure_deadline_bd)

    if uncured_breach:
        deficiencies.append("cap571h_s8a_uncured_excess_repledge")
    elif exceeds_cap:
        deficiencies.append("cap571h_s8a_repledging_cap_exceeded")

    compliant = not exceeds_cap
    sfc_notice_bd = facts["cap571h_non_compliance_notice_bd"] if uncured_breach else 0
    reporting_breach_fine = (
        (facts["fine_level_6_hkd"] if intent_to_defraud else facts["fine_level_3_hkd"])
        if uncured_breach
        else 0
    )
    pen = _penalty_receipt(
        facts=facts,
        compliant=not uncured_breach,
        core_breach=True,
        intent_to_defraud=intent_to_defraud,
        section_core_std="Cap. 571H s. 13(3)",
        section_core_fraud="Cap. 571H s. 13(4)",
        section_minor_std="Cap. 571H s. 13(1)",
        section_minor_fraud="Cap. 571H s. 13(2)",
    )
    res.update(
        {
            "section_ref": "Cap. 571H s. 8A",
            "assessment_date": assessment_date.isoformat(),
            "repledging_regime": regime_name,
            "limit_applies": limit_applies,
            "intermediary_licensed_before_2006_10_01": licensed_pre,
            "repledging_cap_pct": cap_pct,
            "aggregate_repledged_value_cents": repledged_cents,
            "aggregate_margin_loans_cents": margin_loans_cents,
            "max_repledged_value_cents": max_repledged_cents,
            "repledging_cap_exceeded": exceeds_cap,
            "excess_repledged_value_cents": excess_cents,
            "cure_business_days_elapsed": cure_bd,
            "cure_deadline_business_days": cure_deadline_bd,
            "within_next_bd_cure_window": within_cure_window,
            "uncured_s8a_breach": uncured_breach,
            "sfc_notice_deadline_business_days": sfc_notice_bd,
            "reporting_breach_max_fine_hkd": reporting_breach_fine,
            "intent_to_defraud": intent_to_defraud,
            "all_gates_passed": compliant,
            "deficiencies": deficiencies,
            "statutory_note": facts["cap571h_deposit_note"],
            **pen,
        }
    )
    return res


HANDLERS = {
    "hk_cap571i_cap571h_client_assets_eval": handle_cap571i_cap571h_client_assets_eval,
}
