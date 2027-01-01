"""Cap. 639 Mainland Judgments in Matrimonial and Family Cases (Reciprocal Recognition and Enforcement) Evaluator."""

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
TOOL = "hk_cap639_mainland_matrimonial_eval"
FACT_FILE = "facts/cap639_mainland_matrimonial_enforcement.json"
RULE_ID = "litigation.cap639.mainland_matrimonial_enforcement"
VERIFICATION_TIER = "tier3_lean4_proved"

COMMENCEMENT_DATE = "2022-02-15"
ORDER_TYPES: tuple[str, ...] = (
    "care_related",
    "status_related",
    "maintenance_related",
    "divorce_certificate",
)
DEFAULT_SET_ASIDE_DAYS = 14
MIN_SET_ASIDE_DAYS = 1
MAX_SET_ASIDE_DAYS = 365
MIN_YEAR = 1900
MAX_YEAR = 2100
MAX_AMOUNT_CENTS = 1_000_000_000_000_000

_ALLOWED_KEYS = frozenset({
    "order_type",
    "effective_date",
    "application_date",
    "is_effective_in_mainland",
    "has_non_compliance",
    "first_non_compliance_date",
    "leave_granted",
    "maintenance_default_cents",
    "notice_served_date",
    "set_aside_window_days",
    "as_of_date",
    "set_aside_application_pending",
    "set_aside_granted",
    "is_cap192_part_iia_claim",
    "minor_under_18_involved",
})

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap639_commencement": COMMENCEMENT_DATE,
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Litigation.MainlandMatrimonial.eligible_requires_commencement_and_effectiveness",
    "HKRules.Rules.Litigation.MainlandMatrimonial.two_yr_window_applies_iff_care_or_maintenance",
    "HKRules.Rules.Litigation.MainlandMatrimonial.past_2yr_window_requires_leave",
    "HKRules.Rules.Litigation.MainlandMatrimonial.ready_requires_eligible_unblocked_and_expired",
    "HKRules.Rules.Litigation.MainlandMatrimonial.parallel_bar_carves_out_cap192_part_iia",
    "HKRules.Rules.Litigation.MainlandMatrimonial.reapplication_bar_iff_part3_set_aside",
    "HKRules.Rules.Litigation.MainlandMatrimonial.enforceable_maintenance_le_and_zero_unless_ready",
    "HKRules.Rules.Litigation.MainlandMatrimonial.days_remaining_zero_when_expired_or_unset",
    "HKRules.Rules.Litigation.MainlandMatrimonial.addMonthsClamped_valid_calendar",
    "HKRules.Rules.Litigation.MainlandMatrimonial.nextDay_valid_calendar",
    "HKRules.Rules.Litigation.MainlandMatrimonial.addDays_valid_calendar",
    "HKRules.Rules.Litigation.MainlandMatrimonial.toOrdinal_nextDay_succ",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates Hong Kong Mainland Judgments in Matrimonial and Family Cases "
            "(Reciprocal Recognition and Enforcement) Ordinance (Cap. 639, eff. 2022-02-15) "
            "registration/recognition gates before the District Court (distinct from CFI under Cap. 645): "
            "care-related (Sch. 2 Part 1), status-related (Sch. 2 Part 2), maintenance-related "
            "(Sch. 2 Part 3) orders, and Mainland divorce certificates (Part 3 ss. 29-34). "
            "Computes the 2-year non-compliance registration window (s. 9), court-specified setting-aside "
            "period (ss. 14-16 / 31-33; configurable 14-day default convention, 1..365), enforcement hold, "
            "s. 16(1)(a)-(i) (9 grounds) vs s. 33(1) (3 grounds), s. 16(2) child best-interests flag, "
            "s. 27 parallel-proceedings bar (with Cap. 192 Part IIA carve-out), s. 28 common-law "
            "recovery bar, and s. 34 re-application bar."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_type": {
                    "type": "string",
                    "enum": list(ORDER_TYPES),
                    "description": (
                        "Order category: care_related (Sch. 2 Part 1), status_related (Sch. 2 Part 2), "
                        "maintenance_related (Sch. 2 Part 3), or divorce_certificate (Part 3 ss. 29-34)."
                    ),
                },
                "effective_date": {
                    "type": "string",
                    "description": "ISO date (YYYY-MM-DD) when the Mainland judgment became effective or divorce certificate was issued.",
                },
                "application_date": {
                    "type": "string",
                    "description": "ISO date (YYYY-MM-DD, >= effective_date) of the District Court application.",
                },
                "is_effective_in_mainland": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether the judgment is effective in the Mainland (s. 5) or the divorce certificate is valid.",
                },
                "has_non_compliance": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether non-compliance or payment default has occurred (care_related / maintenance_related).",
                },
                "first_non_compliance_date": {
                    "type": "string",
                    "description": "ISO date (YYYY-MM-DD) when non-compliance first occurred (required if has_non_compliance is true on care/maintenance orders).",
                },
                "leave_granted": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the District Court granted leave for an out-of-time registration application (s. 9).",
                },
                "maintenance_default_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Unpaid maintenance/property sum in integer HK cents (maintenance_related only; must be 0 otherwise).",
                },
                "notice_served_date": {
                    "type": "string",
                    "description": "ISO date (YYYY-MM-DD, >= application_date) when notice of registration/recognition was served.",
                },
                "set_aside_window_days": {
                    "type": "integer",
                    "minimum": MIN_SET_ASIDE_DAYS,
                    "maximum": MAX_SET_ASIDE_DAYS,
                    "default": DEFAULT_SET_ASIDE_DAYS,
                    "description": "Court-specified setting-aside period in days (Cap. 639 ss. 14/31 direct the Court to specify the period; 14 is a configurable default convention).",
                },
                "as_of_date": {
                    "type": "string",
                    "description": "ISO date (YYYY-MM-DD, >= application_date) on which enforcement/recognition readiness is checked (defaults to application_date).",
                },
                "set_aside_application_pending": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether a setting-aside application (s. 15 / s. 32) is pending.",
                },
                "set_aside_granted": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether registration or recognition was set aside (s. 16 / s. 33).",
                },
                "is_cap192_part_iia_claim": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether prospective HK proceedings are for financial relief under Cap. 192 Part IIA (carved out of s. 27 bar).",
                },
                "minor_under_18_involved": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether a person under 18 is involved (triggers s. 16(2) best-interests public-policy review in Part 2).",
                },
            },
            "required": ["order_type", "effective_date", "application_date"],
            "additionalProperties": False,
        },
    }
]


def _parse_strict_date(arguments: dict[str, Any], field: str, min_year: int, max_year: int) -> dt.date:
    raw = arguments.get(field)
    if not isinstance(raw, str):
        raise ValueError(f"Field '{field}' must be an ISO YYYY-MM-DD date string.")
    if raw != raw.strip():
        raise ValueError(f"Field '{field}' must not contain leading or trailing whitespace.")
    parsed = req_iso_date(raw, field)
    if raw != parsed.isoformat():
        raise ValueError(f"Field '{field}' must be in strict YYYY-MM-DD format.")
    if not (min_year <= parsed.year <= max_year):
        raise ValueError(f"Field '{field}' year must be between {min_year} and {max_year}.")
    return parsed


def _parse_optional_strict_date(
    arguments: dict[str, Any],
    field: str,
    min_year: int,
    max_year: int,
) -> dt.date | None:
    if field not in arguments or arguments[field] is None:
        return None
    return _parse_strict_date(arguments, field, min_year, max_year)


def _add_months_clamped(base: dt.date, months: int) -> dt.date:
    total = base.year * 12 + (base.month - 1) + months
    year = total // 12
    month = total % 12 + 1
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(base.day, last_day))


def _evaluate(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALLOWED_KEYS
    if extra:
        raise ValueError(f"Unknown arguments: {', '.join(sorted(extra))}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    bounds = facts["validation_bounds"]
    min_year = int(bounds["min_year"])
    max_year = int(bounds["max_year"])
    max_amount = int(bounds["max_amount_cents"])
    set_aside_cfg = facts["setting_aside"]
    default_set_aside_days = int(set_aside_cfg["default_window_days"])
    min_set_aside_days = int(set_aside_cfg["min_window_days"])
    max_set_aside_days = int(set_aside_cfg["max_window_days"])
    part2_grounds_count = int(set_aside_cfg["part2_grounds_count"])
    part3_grounds_count = int(set_aside_cfg["part3_grounds_count"])
    jurisdiction_cfg = facts["jurisdiction"]
    registering_court = str(jurisdiction_cfg["registering_court"])
    contrast_court = str(jurisdiction_cfg["contrast_cap645_court"])
    commencement_dt = req_iso_date(facts["commencement_date"], "commencement_date")
    order_cfg_map = facts["order_types"]
    cap192_carveout_enabled = bool(facts["parallel_proceedings"]["cap192_part_iia_carveout"])

    order_type = req_enum(arguments, "order_type", tuple(order_cfg_map.keys()))
    order_cfg = order_cfg_map[order_type]
    part = str(order_cfg["part"])
    window_months = int(order_cfg["window_months"])

    effective_dt = _parse_strict_date(arguments, "effective_date", min_year, max_year)
    application_dt = _parse_strict_date(arguments, "application_date", min_year, max_year)
    if application_dt < effective_dt:
        raise ValueError("Field 'application_date' must be on or after 'effective_date'.")

    is_effective = req_bool(arguments, "is_effective_in_mainland", default=True)
    has_non_compliance = req_bool(arguments, "has_non_compliance", default=False)
    first_nc_dt = _parse_optional_strict_date(arguments, "first_non_compliance_date", min_year, max_year)
    leave_granted = req_bool(arguments, "leave_granted", default=False)
    maintenance_default_cents = req_int(
        arguments, "maintenance_default_cents", default=0, min_val=0, max_val=max_amount
    )
    notice_served_dt = _parse_optional_strict_date(arguments, "notice_served_date", min_year, max_year)
    if notice_served_dt is not None and notice_served_dt < application_dt:
        raise ValueError("Field 'notice_served_date' must be on or after 'application_date'.")
    set_aside_window_days = req_int(
        arguments,
        "set_aside_window_days",
        default=default_set_aside_days,
        min_val=min_set_aside_days,
        max_val=max_set_aside_days,
    )
    as_of_dt = _parse_optional_strict_date(arguments, "as_of_date", min_year, max_year)
    if as_of_dt is None:
        as_of_dt = notice_served_dt if notice_served_dt is not None else application_dt
    if as_of_dt < application_dt:
        raise ValueError("Field 'as_of_date' must be on or after 'application_date'.")
    if notice_served_dt is not None and as_of_dt < notice_served_dt:
        raise ValueError("Field 'as_of_date' must be on or after 'notice_served_date'.")

    set_aside_pending = req_bool(arguments, "set_aside_application_pending", default=False)
    set_aside_granted = req_bool(arguments, "set_aside_granted", default=False)
    is_cap192_part_iia = req_bool(arguments, "is_cap192_part_iia_claim", default=False)
    minor_under_18 = req_bool(arguments, "minor_under_18_involved", default=False)

    subject_to_2yr_window = window_months > 0

    if maintenance_default_cents > 0 and order_type != "maintenance_related":
        raise ValueError("Field 'maintenance_default_cents' must be 0 unless order_type is 'maintenance_related'.")

    if maintenance_default_cents > 0 and not has_non_compliance:
        raise ValueError("Field 'maintenance_default_cents' must be 0 when has_non_compliance is false.")

    if subject_to_2yr_window and has_non_compliance:
        if first_nc_dt is None:
            raise ValueError("Field 'first_non_compliance_date' is required when has_non_compliance is true.")
        if first_nc_dt < effective_dt or first_nc_dt > application_dt:
            raise ValueError(
                "Field 'first_non_compliance_date' must be between 'effective_date' and 'application_date'."
            )
    elif first_nc_dt is not None:
        raise ValueError(
            "Field 'first_non_compliance_date' is only permitted for care_related or maintenance_related orders with has_non_compliance=true."
        )

    if set_aside_pending and set_aside_granted:
        raise ValueError("Fields 'set_aside_application_pending' and 'set_aside_granted' cannot both be true.")

    regime_in_force = effective_dt >= commencement_dt

    registration_deadline_dt: dt.date | None = None
    if subject_to_2yr_window and has_non_compliance and first_nc_dt is not None:
        registration_deadline_dt = _add_months_clamped(first_nc_dt, window_months)

    within_registration_window = (
        True if registration_deadline_dt is None else (application_dt <= registration_deadline_dt)
    )
    leave_required = not within_registration_window
    timely_or_leave = within_registration_window or leave_granted
    eligible = regime_in_force and is_effective and timely_or_leave

    setting_aside_grounds_count = part3_grounds_count if part == "part_3" else part2_grounds_count
    best_interests_review_required = (part == "part_2") and minor_under_18
    notice_served = notice_served_dt is not None

    set_aside_deadline_dt: dt.date | None = None
    if eligible and (not set_aside_granted) and notice_served_dt is not None:
        set_aside_deadline_dt = notice_served_dt + dt.timedelta(days=set_aside_window_days)

    set_aside_window_expired = (
        False if set_aside_deadline_dt is None else (as_of_dt > set_aside_deadline_dt)
    )
    days_remaining_to_set_aside = (
        (set_aside_deadline_dt - as_of_dt).days
        if (set_aside_deadline_dt is not None and as_of_dt <= set_aside_deadline_dt)
        else 0
    )

    ready = eligible and (not set_aside_granted) and (not set_aside_pending) and set_aside_window_expired
    reapplication_barred = (part == "part_3") and regime_in_force and is_effective and set_aside_granted
    carved_out = cap192_carveout_enabled and is_cap192_part_iia
    parallel_barred = (part == "part_2") and eligible and (not set_aside_granted) and (not carved_out)
    common_law_barred = (
        (part == "part_2") and (order_type == "maintenance_related") and regime_in_force and is_effective
    )
    enforceable_maintenance_cents = (
        maintenance_default_cents if (order_type == "maintenance_related" and ready) else 0
    )

    if not regime_in_force:
        status_code = "pre_commencement"
    elif not is_effective:
        status_code = "not_effective_in_mainland"
    elif not timely_or_leave:
        status_code = "out_of_time_needs_leave"
    elif set_aside_granted:
        status_code = "set_aside_granted"
    elif not notice_served:
        status_code = "awaiting_notice_service"
    elif set_aside_pending:
        status_code = "set_aside_pending"
    elif not set_aside_window_expired:
        status_code = "within_set_aside_window"
    else:
        status_code = "ready"

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "order_type": order_type,
        "statutory_part": part,
        "jurisdiction_court": registering_court,
        "contrast_cap645_court": contrast_court,
        "effective_date": effective_dt.isoformat(),
        "application_date": application_dt.isoformat(),
        "as_of_date": as_of_dt.isoformat(),
        "regime_in_force": regime_in_force,
        "is_effective_in_mainland": is_effective,
        "subject_to_2yr_window": subject_to_2yr_window,
        "registration_window_months": window_months,
        "registration_deadline_date": (
            registration_deadline_dt.isoformat() if registration_deadline_dt is not None else None
        ),
        "within_registration_window": within_registration_window,
        "leave_required": leave_required,
        "leave_granted": leave_granted,
        "registration_or_recognition_eligible": eligible,
        "setting_aside_grounds_count": setting_aside_grounds_count,
        "best_interests_review_required": best_interests_review_required,
        "notice_served": notice_served,
        "set_aside_window_days": set_aside_window_days,
        "set_aside_deadline_date": (
            set_aside_deadline_dt.isoformat() if set_aside_deadline_dt is not None else None
        ),
        "set_aside_window_expired": set_aside_window_expired,
        "days_remaining_to_set_aside": days_remaining_to_set_aside,
        "set_aside_application_pending": set_aside_pending,
        "set_aside_granted": set_aside_granted,
        "enforcement_or_recognition_ready": ready,
        "status_code": status_code,
        "reapplication_barred_after_set_aside": reapplication_barred,
        "parallel_hk_proceedings_barred": parallel_barred,
        "common_law_recovery_barred": common_law_barred,
        "maintenance_default_cents": maintenance_default_cents,
        "enforceable_maintenance_cents": enforceable_maintenance_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": fact_pin_for(FACT_FILE),
    }


HANDLERS = {
    TOOL: _evaluate,
}
