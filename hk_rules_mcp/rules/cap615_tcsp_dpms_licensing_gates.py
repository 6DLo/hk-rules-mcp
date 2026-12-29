"""Cap. 615 Part 5A (TCSP) & Part 5C (DPMS) registration, renewal, cash cliff, and penalty gates (?packs=statutes)."""

from __future__ import annotations

import calendar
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

PACK = "statutes"
FACT_FILE = "facts/cap615_tcsp_dpms_licensing_gates.json"
RULE_ID = "amlo.cap615.tcsp_dpms_licensing_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_tcsp_commencement_cutoff_2018_03_01",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_tcsp_validity_and_renewal_gates",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_commencement_and_transitional_window",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_hk120k_cash_cat_b_cliff",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_cat_a_vs_cat_b_renewal_and_expiry",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_unlicensed_penalty_exact_level6",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_disciplinary_penalty_ceilings",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_change_notification_one_month_deadline",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_dpms_transaction_amount_monotonic",
    "HKRules.Rules.Cap615.TcspDpmsLicensingGates.cap615_overall_compliant_iff_all_gates",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap615_part5a_tcsp_commencement": "2018-03-01",
    "cap615_part5a_tcsp_transitional_end": "2018-06-28",
    "cap615_part5c_dpms_commencement": "2023-04-01",
    "cap615_part5c_dpms_transitional_end": "2023-12-31",
}

REGIMES: tuple[str, ...] = ("tcsp", "dpms")
REGISTRATION_STATUSES: tuple[str, ...] = (
    "none",
    "tcsp_licensed",
    "dpms_cat_a",
    "dpms_cat_b",
    "dpms_deemed_transitional",
)
PAYMENT_CHANNELS: tuple[str, ...] = ("not_applicable", "cash", "non_cash")

MAX_AMOUNT_CENTS = 10**15
MAX_MONTHS = 1200
MAX_DAYS = 3650
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Assessment or transaction date in strict YYYY-MM-DD format "
            "(1900-01-01 to 2100-12-31; TCSP eff. 2018-03-01; DPMS eff. 2023-04-01, transitional end 2023-12-31)."
        ),
    },
    "regime": {
        "type": "string",
        "enum": list(REGIMES),
        "description": "Cap. 615 licensing regime: tcsp (Part 5A) or dpms (Part 5C).",
    },
    "registration_status": {
        "type": "string",
        "enum": list(REGISTRATION_STATUSES),
        "description": (
            "Current licence or registration status: none, tcsp_licensed, dpms_cat_a, dpms_cat_b, "
            "or dpms_deemed_transitional (pre-2023-04-01 DPMS applicants during 2023-04-01..2023-12-31)."
        ),
    },
    "payment_channel": {
        "type": "string",
        "enum": list(PAYMENT_CHANNELS),
        "description": (
            "Payment method for the transaction: must be 'cash' or 'non_cash' for regime='dpms', "
            "and 'not_applicable' for regime='tcsp'."
        ),
    },
    "transaction_amount_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Single or linked transaction value in integer HK cents (1 HKD = 100; DPMS cliff: HK$120,000 = 12000000).",
    },
    "existing_dealer_pre_commencement": {
        "type": "boolean",
        "description": "True if the TCSP (pre-2018-03-01, s. 53ZQ) or DPMS dealer (pre-2023-04-01, s. 53ZW) held valid BR and operated immediately before commencement.",
    },
    "applied_during_transitional_pending": {
        "type": "boolean",
        "default": False,
        "description": "True if an existing pre-commencement TCSP (by 2018-06-28, s. 53ZQ) or DPMS dealer (by 2023-12-31, s. 53ZW) applied during the transitional window and awaits final determination.",
    },
    "licence_duration_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "description": "Granted or renewed licence/registration validity period in months (36 max for TCSP s. 53O and DPMS Cat B).",
    },
    "renewal_application_lodged": {
        "type": "boolean",
        "description": "True if a renewal application has been lodged for an expiring TCSP licence or DPMS Cat B registration.",
    },
    "renewal_days_before_expiry": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "description": "Days before expiry that the renewal application was lodged (s. 53K / s. 53ZUQ gate: >= 60 days; initial Cat B 3y validity is s. 53ZUP).",
    },
    "change_occurred": {
        "type": "boolean",
        "description": "True if registrable particulars changed, triggering the 1-month 'beginning on' notification rule (s. 53W / s. 53ZVA).",
    },
    "change_date": {
        "type": "string",
        "format": "date",
        "description": "Date the registrable change occurred (strict YYYY-MM-DD; required iff change_occurred is true).",
    },
    "notification_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Date written change notice was filed (strict YYYY-MM-DD; required iff change_occurred is true; "
            "must be on or after change_date)."
        ),
    },
    "disciplinary_breach": {
        "type": "boolean",
        "description": "True if a contravention triggers Cap. 615 disciplinary powers (s. 53Z / s. 53ZVE / s. 53ZVF).",
    },
    "remedial_non_compliance_days": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "description": (
            "Days of continued non-compliance with a remedial order after its deadline "
            "(up to HK$10,000/day under s. 53Z / s. 53ZVF; must be 0 when disciplinary_breach is false)."
        ),
    },
}

_REQUIRED_KEYS: list[str] = [
    "assessment_date",
    "regime",
    "registration_status",
    "payment_channel",
    "transaction_amount_cents",
    "existing_dealer_pre_commencement",
    "licence_duration_months",
    "renewal_application_lodged",
    "renewal_days_before_expiry",
    "change_occurred",
    "disciplinary_breach",
    "remedial_non_compliance_days",
]

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap615_tcsp_dpms_eval",
        "description": (
            "Evaluates Hong Kong Anti-Money Laundering and Counter-Terrorist Financing Ordinance (Cap. 615) "
            "Part 5A Trust or Company Service Provider (TCSP, eff. 2018-03-01, s. 53ZQ 120-day transitional window to 2018-06-28) licensing gates "
            "(s. 53O 3-year validity, s. 53K >= 60-day renewal window, s. 53W 1-month 'beginning on' change notification, "
            "s. 53F HK$100,000 / 6-month unlicensed offence, s. 53Z HK$500,000 + HK$10,000/day disciplinary cap) "
            "and Part 5C Dealers in Precious Metals and Stones (DPMS, eff. 2023-04-01, s. 53ZW transitional end 2023-12-31) "
            "Category A vs Category B registration gates (HK$120,000 specified transaction / cash cliff, "
            "s. 53ZUP/s. 53ZUQ Cat B 3-year validity and >= 60-day renewal, s. 53ZVA 1-month 'beginning on' change notification, "
            "s. 53ZUE HK$100,000 / 6-month offence, s. 53ZVE Cat A non-pecuniary vs s. 53ZVF Cat B "
            "HK$500,000 + HK$10,000/day disciplinary cap)."
        ),
        "inputSchema": {
            "type": "object",
            "required": _REQUIRED_KEYS,
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    parsed = req_iso_date(raw, key)
    if not isinstance(raw, str) or parsed.isoformat() != raw:
        raise ValueError(f"{key} must use canonical YYYY-MM-DD format without surrounding whitespace.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed


def _require_bool_explicit(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required field '{key}'.")
    return req_bool(arguments, key, default=False)


def _add_calendar_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    day = min(d.day, max_day)
    return dt.date(year, month, day)


def _period_beginning_with(start: dt.date, months: int) -> dt.date:
    """Last day of a period of months counting `start` as Day 1 (Cap. 615 ss. 53W, 53ZVA)."""
    end = _add_calendar_months_clamped(start, months)
    return end - dt.timedelta(days=1) if end.day == start.day else end


def handle_hk_cap615_tcsp_dpms_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Input must be a JSON object.")
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused optional fields instead of passing null.")

    for req_key in _REQUIRED_KEYS:
        if req_key not in arguments:
            raise ValueError(f"Missing required field '{req_key}'.")

    assessment_dt = _strict_date(arguments, "assessment_date")
    assessment_date = assessment_dt.isoformat()
    regime = req_enum(arguments, "regime", REGIMES)
    registration_status = req_enum(arguments, "registration_status", REGISTRATION_STATUSES)
    payment_channel = req_enum(arguments, "payment_channel", PAYMENT_CHANNELS)
    amount_cents = req_int(arguments, "transaction_amount_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    existing_pre = _require_bool_explicit(arguments, "existing_dealer_pre_commencement")
    applied_pending = req_bool(arguments, "applied_during_transitional_pending", default=False)
    duration_months = req_int(arguments, "licence_duration_months", min_val=0, max_val=MAX_MONTHS)
    renewal_lodged = _require_bool_explicit(arguments, "renewal_application_lodged")
    renewal_days = req_int(arguments, "renewal_days_before_expiry", min_val=0, max_val=MAX_DAYS)
    change_occurred = _require_bool_explicit(arguments, "change_occurred")
    disciplinary_breach = _require_bool_explicit(arguments, "disciplinary_breach")
    remedial_days = req_int(arguments, "remedial_non_compliance_days", min_val=0, max_val=MAX_DAYS)

    if regime == "dpms" and payment_channel == "not_applicable":
        raise ValueError("payment_channel must be 'cash' or 'non_cash' for regime='dpms'.")
    if regime == "tcsp" and payment_channel != "not_applicable":
        raise ValueError("payment_channel must be 'not_applicable' for regime='tcsp'.")

    if applied_pending and not existing_pre:
        raise ValueError("applied_during_transitional_pending requires existing_dealer_pre_commencement=true.")
    if not disciplinary_breach and remedial_days > 0:
        raise ValueError("remedial_non_compliance_days must be 0 when disciplinary_breach is false.")

    facts = load_fact_json(FACT_FILE)
    tcsp_start = facts["tcsp_commencement_date"]
    tcsp_trans_end = facts["tcsp_transitional_end_date"]
    dpms_start = facts["dpms_commencement_date"]
    dpms_trans_end = facts["dpms_transitional_end_date"]
    dpms_threshold_cents = facts["dpms_specified_transaction_threshold_cents"]
    max_validity_months = facts["licence_max_validity_months"]
    min_renewal_days = facts["renewal_min_advance_days"]
    change_max_months = facts["change_notification_max_months"]
    unlicensed_fine_cap = facts["unlicensed_max_fine_cents"]
    unlicensed_impr_months = facts["unlicensed_max_imprisonment_months"]
    disc_fine_cap = facts["disciplinary_max_fine_cents"]
    disc_daily_cap = facts["disciplinary_daily_remedial_cap_cents"]

    if change_occurred:
        if "change_date" not in arguments or "notification_date" not in arguments:
            raise ValueError("change_date and notification_date are required when change_occurred is true.")
        change_dt = _strict_date(arguments, "change_date")
        notif_dt = _strict_date(arguments, "notification_date")
        if notif_dt < change_dt:
            raise ValueError("notification_date cannot precede change_date.")
        if change_dt > assessment_dt:
            raise ValueError("change_date cannot be after assessment_date.")
        if notif_dt > assessment_dt:
            raise ValueError("notification_date cannot be after assessment_date.")
        change_deadline_dt = _period_beginning_with(change_dt, change_max_months)
        computed_change_deadline_date: str | None = change_deadline_dt.isoformat()
        on_time_change_notice = notif_dt <= change_deadline_dt
    else:
        if "change_date" in arguments or "notification_date" in arguments:
            raise ValueError("change_date and notification_date must be omitted when change_occurred is false.")
        computed_change_deadline_date = None
        on_time_change_notice = True

    if regime == "tcsp":
        regime_in_force = assessment_date >= tcsp_start
        in_transitional_window = regime_in_force and (assessment_date <= tcsp_trans_end)
        deemed_transitional_exempt = (
            regime_in_force and existing_pre and (registration_status == "none") and (in_transitional_window or applied_pending)
        )
        if not regime_in_force:
            effective_stage = "pre_commencement"
            authorization_required = "none"
            authorization_compliant = True
            unlicensed_offence = False
            expiring_licence_held = False
            change_notification_applicable = False
            disciplinary_power_applies = False
            disciplinary_pecuniary_available = False
            governing_section = "pre_commencement"
        else:
            effective_stage = "transitional_window" if in_transitional_window else "in_force"
            authorization_required = "tcsp_licensed"
            authorization_compliant = (registration_status == "tcsp_licensed") or deemed_transitional_exempt
            unlicensed_offence = not authorization_compliant
            expiring_licence_held = registration_status == "tcsp_licensed"
            licensed_or_deemed = (registration_status == "tcsp_licensed") or deemed_transitional_exempt
            change_notification_applicable = change_occurred and licensed_or_deemed
            disciplinary_power_applies = disciplinary_breach and licensed_or_deemed
            disciplinary_pecuniary_available = disciplinary_power_applies
            if unlicensed_offence:
                governing_section = "Cap. 615 s. 53F"
            elif disciplinary_power_applies:
                governing_section = "Cap. 615 s. 53Z"
            else:
                governing_section = "Cap. 615 Part 5A"
    else:
        regime_in_force = assessment_date >= dpms_start
        in_transitional_window = regime_in_force and (assessment_date <= dpms_trans_end)
        deemed_transitional_exempt = (
            regime_in_force
            and existing_pre
            and (registration_status == "dpms_deemed_transitional")
            and (in_transitional_window or applied_pending)
        )
        if not regime_in_force:
            effective_stage = "pre_commencement"
            authorization_required = "none"
            authorization_compliant = True
            unlicensed_offence = False
            expiring_licence_held = False
            change_notification_applicable = False
            disciplinary_power_applies = False
            disciplinary_pecuniary_available = False
            governing_section = "pre_commencement"
        else:
            effective_stage = "transitional_window" if in_transitional_window else "full_enforcement"
            if amount_cents < dpms_threshold_cents:
                authorization_required = "none"
                authorization_compliant = True
            elif payment_channel == "cash":
                authorization_required = "dpms_cat_b"
                authorization_compliant = (registration_status == "dpms_cat_b") or deemed_transitional_exempt
            else:
                authorization_required = "dpms_cat_a_or_b"
                authorization_compliant = (
                    registration_status in ("dpms_cat_a", "dpms_cat_b") or deemed_transitional_exempt
                )
            unlicensed_offence = (authorization_required != "none") and (not authorization_compliant)
            expiring_licence_held = registration_status == "dpms_cat_b"
            registered_or_deemed_dpms = (registration_status in ("dpms_cat_a", "dpms_cat_b")) or deemed_transitional_exempt
            change_notification_applicable = change_occurred and registered_or_deemed_dpms
            disciplinary_power_applies = disciplinary_breach and registered_or_deemed_dpms
            disciplinary_pecuniary_available = disciplinary_power_applies and (
                registration_status == "dpms_cat_b" or deemed_transitional_exempt
            )
            if unlicensed_offence:
                governing_section = "Cap. 615 s. 53ZUE"
            elif disciplinary_power_applies and (registration_status == "dpms_cat_b" or deemed_transitional_exempt):
                governing_section = "Cap. 615 s. 53ZVF"
            elif disciplinary_power_applies and registration_status == "dpms_cat_a":
                governing_section = "Cap. 615 s. 53ZVE"
            else:
                governing_section = "Cap. 615 Part 5C"

    if expiring_licence_held:
        licence_duration_max_months = max_validity_months
        licence_duration_compliant = duration_months <= max_validity_months
        renewal_window_applicable = renewal_lodged
        renewal_window_compliant = (renewal_days >= min_renewal_days) if renewal_lodged else True
    else:
        licence_duration_max_months = 0
        licence_duration_compliant = True
        renewal_window_applicable = False
        renewal_window_compliant = True

    change_deadline_date = computed_change_deadline_date if change_notification_applicable else None
    change_notification_compliant = on_time_change_notice if change_notification_applicable else True

    if unlicensed_offence:
        unlicensed_max_fine_cents = unlicensed_fine_cap
        unlicensed_max_imprisonment_months = unlicensed_impr_months
    else:
        unlicensed_max_fine_cents = 0
        unlicensed_max_imprisonment_months = 0

    if disciplinary_pecuniary_available:
        disciplinary_max_fine_cents = disc_fine_cap
        disciplinary_daily_remedial_cap_cents = disc_daily_cap
        disciplinary_daily_total_cap_cents = remedial_days * disc_daily_cap
    else:
        disciplinary_max_fine_cents = 0
        disciplinary_daily_remedial_cap_cents = 0
        disciplinary_daily_total_cap_cents = 0

    overall_compliant = (
        authorization_compliant
        and licence_duration_compliant
        and renewal_window_compliant
        and change_notification_compliant
        and (not disciplinary_power_applies)
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_date,
        "regime": regime,
        "registration_status": registration_status,
        "payment_channel": payment_channel,
        "regime_in_force": regime_in_force,
        "effective_stage": effective_stage,
        "in_transitional_window": in_transitional_window,
        "deemed_transitional_exempt": deemed_transitional_exempt,
        "authorization_required": authorization_required,
        "authorization_compliant": authorization_compliant,
        "unlicensed_offence": unlicensed_offence,
        "unlicensed_max_fine_cents": unlicensed_max_fine_cents,
        "unlicensed_max_imprisonment_months": unlicensed_max_imprisonment_months,
        "expiring_licence_held": expiring_licence_held,
        "licence_duration_max_months": licence_duration_max_months,
        "licence_duration_compliant": licence_duration_compliant,
        "renewal_window_applicable": renewal_window_applicable,
        "renewal_window_compliant": renewal_window_compliant,
        "change_notification_applicable": change_notification_applicable,
        "change_deadline_date": change_deadline_date,
        "change_notification_compliant": change_notification_compliant,
        "disciplinary_power_applies": disciplinary_power_applies,
        "disciplinary_pecuniary_available": disciplinary_pecuniary_available,
        "disciplinary_max_fine_cents": disciplinary_max_fine_cents,
        "disciplinary_daily_remedial_cap_cents": disciplinary_daily_remedial_cap_cents,
        "disciplinary_daily_total_cap_cents": disciplinary_daily_total_cap_cents,
        "governing_section": governing_section,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_cap615_tcsp_dpms_eval": handle_hk_cap615_tcsp_dpms_eval}
