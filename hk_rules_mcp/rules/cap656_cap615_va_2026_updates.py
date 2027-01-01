"""Clean-room 2026 Relevant Stablecoins VATP retail exemption & SFC Dec 2026 VA circular gates (?packs=securities)."""

from __future__ import annotations

import datetime as dt
import re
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

PACK = "securities"
FACT_FILE = "facts/cap656_cap615_va_2026_updates.json"
RULE_ID = "hkma_sfc.cap656_cap615.va_2026_updates"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Securities.Va2026Updates.relevant_stablecoin_exemption_cutoff_and_criteria",
    "HKRules.Rules.Securities.Va2026Updates.relevant_stablecoin_pi_only_vatp_and_ri_gates",
    "HKRules.Rules.Securities.Va2026Updates.withdrawal_controls_wind_down_gate",
    "HKRules.Rules.Securities.Va2026Updates.withdrawal_third_party_verification_required",
    "HKRules.Rules.Securities.Va2026Updates.cyber_reporting_never_exempt_and_phased_sla",
    "HKRules.Rules.Securities.Va2026Updates.data_breach_and_withdrawal_containment_gates",
    "HKRules.Rules.Securities.Va2026Updates.va_exam_two_ro_transition_and_new_applicant_gates",
    "HKRules.Rules.Securities.Va2026Updates.va_exam_monotonic_in_ro_count",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap656_first_hkma_frs_licence": "2026-04-10",
    "hkma_sfc_relevant_stablecoin_joint_circular": "2026-05-27",
    "sfc_client_data_breach_circular": "2026-12-15",
    "sfc_cyber_and_withdrawal_circulars": "2026-12-21",
    "sfc_va_exam_circular": "2026-12-23",
    "sfc_va_exam_transition_end": "2027-06-23",
}

GATE_MODES: tuple[str, ...] = (
    "relevant_stablecoin_exemption",
    "va_withdrawal_controls",
    "cyber_incident_reporting",
    "va_exam_routing",
)
INVESTOR_CLASSES: tuple[str, ...] = ("retail", "professional_investor")
INCIDENT_KINDS: tuple[str, ...] = (
    "cybersecurity_incident",
    "client_data_breach",
    "unauthorised_va_withdrawal",
)
FIRM_STATUSES: tuple[str, ...] = ("existing_approved", "new_or_pending_applicant")
VA_ACTIVITY_ROLES: tuple[str, ...] = ("responsible_officer", "licensed_representative")
EXAM_PATHWAYS: tuple[str, ...] = ("none", "hksi_cvap_core", "hksi_va_foundational")

MAX_MONTHS = 1200
MAX_COUNT = 1000
MAX_INDEX_COUNT = 100
MAX_HOURS = 8760
MAX_DAYS = 3650
MIN_YEAR = 1900
MAX_YEAR = 2100

_ISO_DATE_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

_COMMON_KEYS: frozenset[str] = frozenset({"gate_mode", "assessment_date"})

_MODE_KEYS: dict[str, frozenset[str]] = {
    "relevant_stablecoin_exemption": frozenset(
        {
            "is_cap656_specified_stablecoin",
            "is_hkma_licensed_issuer",
            "investor_class",
            "track_record_months",
            "acceptable_index_count",
            "independent_index_provider_count",
            "services_limited_to_relevant_stablecoins",
            "vatp_pi_only_condition",
            "token_cleared_retail_review",
            "is_ri_or_ai_intermediary",
            "prior_hkma_consultation_completed",
        }
    ),
    "va_withdrawal_controls": frozenset(
        {
            "end_to_end_process_safeguarded",
            "least_privilege_credentials_enforced",
            "wallet_whitelist_controls_enforced",
            "automated_transfer_limits_enforced",
            "independent_tx_verification_enforced",
            "realtime_monitoring_and_freeze",
            "uses_third_party_infra",
            "third_party_controls_verified",
        }
    ),
    "cyber_incident_reporting": frozenset(
        {
            "incident_kind",
            "incident_identified_date",
            "initial_notice_submitted",
            "initial_notice_hours",
            "wings_written_report_submitted",
            "wings_written_report_hours",
            "final_report_submitted",
            "final_report_days",
            "bcp_activated",
            "no_service_disruption",
            "affected_clients_notified_asap",
            "compromised_channel_suspended",
        }
    ),
    "va_exam_routing": frozenset(
        {
            "firm_status",
            "va_activity_role",
            "exam_passed_ro_count",
            "individual_exam_passed",
            "exam_pathway",
            "months_since_approval",
        }
    ),
}

_ALLOWED_KEYS: frozenset[str] = _COMMON_KEYS.union(*_MODE_KEYS.values())

_PROPERTIES: dict[str, Any] = {
    "gate_mode": {
        "type": "string",
        "enum": list(GATE_MODES),
        "description": "Which 2026 HKMA/SFC circular gate to evaluate.",
    },
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": "Strict YYYY-MM-DD assessment date (1900-01-01 to 2100-12-31).",
    },
    # relevant_stablecoin_exemption
    "is_cap656_specified_stablecoin": {
        "type": "boolean",
        "description": "Required in relevant_stablecoin_exemption mode: true if specified stablecoin under Cap. 656 s. 4.",
    },
    "is_hkma_licensed_issuer": {
        "type": "boolean",
        "description": "Required in relevant_stablecoin_exemption mode: true if issued by an HKMA-licensed issuer.",
    },
    "investor_class": {
        "type": "string",
        "enum": list(INVESTOR_CLASSES),
        "description": "Required in relevant_stablecoin_exemption mode: retail or professional_investor.",
    },
    "track_record_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "description": "Token track record in integer months (standard retail VATP gate: >= 12).",
    },
    "acceptable_index_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_INDEX_COUNT,
        "description": "Number of acceptable indices including the token (standard retail gate: >= 2).",
    },
    "independent_index_provider_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_INDEX_COUNT,
        "description": "Distinct independent index providers covering the token (standard retail gate: >= 2).",
    },
    "services_limited_to_relevant_stablecoins": {
        "type": "boolean",
        "default": False,
        "description": "True if client-enabled VA services are limited exclusively to Relevant Stablecoins.",
    },
    "vatp_pi_only_condition": {
        "type": "boolean",
        "default": False,
        "description": "True if the partnered VATP carries a Professional Investor-only licensing condition.",
    },
    "token_cleared_retail_review": {
        "type": "boolean",
        "default": False,
        "description": "True if the Relevant Stablecoin cleared the VATP retail-targeted token review.",
    },
    "is_ri_or_ai_intermediary": {
        "type": "boolean",
        "default": False,
        "description": "True if the intermediary is an HKMA-supervised RI or AI subject to prior HKMA consultation.",
    },
    "prior_hkma_consultation_completed": {
        "type": "boolean",
        "default": False,
        "description": "True if advance discussion with the HKMA was completed before launching Relevant Stablecoin services.",
    },
    # va_withdrawal_controls
    "end_to_end_process_safeguarded": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: full withdrawal pipeline including signing systems safeguarded.",
    },
    "least_privilege_credentials_enforced": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: privileged accounts and API credentials follow least privilege.",
    },
    "wallet_whitelist_controls_enforced": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: strict governance over new/modified withdrawal addresses.",
    },
    "automated_transfer_limits_enforced": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: preset amount/frequency limits on automated withdrawals.",
    },
    "independent_tx_verification_enforced": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: independent verification before withdrawal execution.",
    },
    "realtime_monitoring_and_freeze": {
        "type": "boolean",
        "description": "Required in va_withdrawal_controls mode: real-time anomaly detection and halt before assets leave control.",
    },
    "uses_third_party_infra": {
        "type": "boolean",
        "default": False,
        "description": "True if withdrawal workflow relies on third-party infrastructure or vendors.",
    },
    "third_party_controls_verified": {
        "type": "boolean",
        "default": False,
        "description": "True if third-party vendor withdrawal controls have been independently verified.",
    },
    # cyber_incident_reporting
    "incident_kind": {
        "type": "string",
        "enum": list(INCIDENT_KINDS),
        "description": "Required in cyber_incident_reporting mode: incident category.",
    },
    "incident_identified_date": {
        "type": "string",
        "format": "date",
        "description": "Required in cyber_incident_reporting mode: strict YYYY-MM-DD date identified (<= assessment_date).",
    },
    "initial_notice_submitted": {
        "type": "boolean",
        "description": "Required in cyber_incident_reporting mode: true if initial SFC notice was submitted.",
    },
    "initial_notice_hours": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_HOURS,
        "description": "Integer hours from identification to initial SFC notice (required when initial_notice_submitted is true; omit or 0 when false).",
    },
    "wings_written_report_submitted": {
        "type": "boolean",
        "description": "Required in cyber_incident_reporting mode: true if follow-up written WINGS report was submitted.",
    },
    "wings_written_report_hours": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_HOURS,
        "description": "Integer hours from identification to WINGS written report (required when wings_written_report_submitted is true; omit or 0 when false).",
    },
    "final_report_submitted": {
        "type": "boolean",
        "description": "Required in cyber_incident_reporting mode: true if final written report was submitted.",
    },
    "final_report_days": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "description": "Integer days from identification to final report (required when final_report_submitted is true; omit or 0 when false).",
    },
    "bcp_activated": {
        "type": "boolean",
        "default": False,
        "description": "True if business continuity plan was activated (does NOT exempt reporting).",
    },
    "no_service_disruption": {
        "type": "boolean",
        "default": False,
        "description": "True if no client-facing service disruption occurred (does NOT exempt reporting).",
    },
    "affected_clients_notified_asap": {
        "type": "boolean",
        "default": False,
        "description": "True if affected clients were notified as soon as practicable (client_data_breach).",
    },
    "compromised_channel_suspended": {
        "type": "boolean",
        "default": False,
        "description": "True if compromised withdrawal path was suspended pending verification (unauthorised_va_withdrawal).",
    },
    # va_exam_routing
    "firm_status": {
        "type": "string",
        "enum": list(FIRM_STATUSES),
        "description": "Required in va_exam_routing mode: existing_approved or new_or_pending_applicant.",
    },
    "va_activity_role": {
        "type": "string",
        "enum": list(VA_ACTIVITY_ROLES),
        "description": "Required in va_exam_routing mode: responsible_officer or licensed_representative.",
    },
    "exam_passed_ro_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_COUNT,
        "description": "Required in va_exam_routing mode: ROs who passed an approved VA exam supervising this activity.",
    },
    "individual_exam_passed": {
        "type": "boolean",
        "description": "Required in va_exam_routing mode: true if the individual has passed an approved VA exam.",
    },
    "exam_pathway": {
        "type": "string",
        "enum": list(EXAM_PATHWAYS),
        "description": "Required in va_exam_routing mode: none, hksi_cvap_core, or hksi_va_foundational.",
    },
    "months_since_approval": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "default": 0,
        "description": "For new_or_pending_applicant: 0 if pre-approval, else integer months since approval.",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap656_cap615_va_2026_eval",
        "description": (
            "Evaluate 2026 HKMA/SFC non-statutory VA circular gates (clean-room parameters, zero floats, Tier 3 Lean 4.36.0): "
            "Relevant Stablecoins retail exemptions (2026-05-27, post-2026-04-10 HKMA licences), "
            "unauthorised VA withdrawal controls (2026-12-21), client data breach & cybersecurity incident reporting SLAs "
            "(2026-12-15 / 2026-12-21: 12h/24h/30d), and VA licensing examination routing (2026-12-23: 2-RO, 6-month transition). "
            "Tracks the uncommenced Virtual Asset Services Legislation (Amendment) Bill 2026 (Types A-E) as watch metadata only."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["gate_mode", "assessment_date"],
            "properties": _PROPERTIES,
        },
    }
]


def _req_strict_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or len(raw) != 10 or not _ISO_DATE_RE.match(raw):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD ISO date")
    parsed = req_iso_date(raw, field)
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{field} year must be between {MIN_YEAR} and {MAX_YEAR}")
    return parsed


def _req_required_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"{key} is required for this gate_mode")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"{key} must be a boolean")
    return val


def _req_required_int(arguments: dict[str, Any], key: str, *, max_val: int) -> int:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"{key} is required for this gate_mode")
    return req_int(arguments, key, min_val=0, max_val=max_val)


def _req_required_enum(arguments: dict[str, Any], key: str, allowed: tuple[str, ...]) -> str:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"{key} is required for this gate_mode")
    return req_enum(arguments, key, allowed)


def _reject_inactive_keys(arguments: dict[str, Any], active_mode: str) -> None:
    unknown = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown parameter(s): {', '.join(unknown)}")
    allowed_for_mode = _COMMON_KEYS | _MODE_KEYS[active_mode]
    inactive = sorted(k for k, v in arguments.items() if k not in allowed_for_mode and v is not None)
    if inactive:
        raise ValueError(f"Parameter(s) not allowed for gate_mode={active_mode!r}: {', '.join(inactive)}")


def _base_receipt(
    *,
    gate_mode: str,
    assessment_date_iso: str,
    regime_stage: str,
    in_force: bool,
    overall_compliant: bool,
    watch_doc: dict[str, Any],
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "gate_mode": gate_mode,
        "assessment_date": assessment_date_iso,
        "regime_stage": regime_stage,
        "in_force": in_force,
        "overall_compliant": overall_compliant,
        # Mode: relevant_stablecoin_exemption
        "is_relevant_stablecoin": None,
        "exemption_active": None,
        "track_record_exempt": None,
        "two_indices_exempt": None,
        "not_automatically_complex": None,
        "knowledge_assessment_waivable": None,
        "pi_only_vatp_partnership_permitted": None,
        "retail_liquidity_index_met": None,
        "retail_access_permitted": None,
        "exemption_reason": None,
        # Mode: va_withdrawal_controls
        "all_withdrawal_controls_met": None,
        "failed_control_count": None,
        "orderly_wind_down_required": None,
        "withdrawal_service_permitted": None,
        # Mode: cyber_incident_reporting
        "incident_kind": None,
        "incident_identified_date": None,
        "reporting_exempt": None,
        "initial_notice_timely": None,
        "written_report_timely": None,
        "final_report_timely": None,
        "client_notice_compliant": None,
        "channel_containment_compliant": None,
        "reporting_compliant": None,
        # Mode: va_exam_routing
        "firm_status": None,
        "va_activity_role": None,
        "required_ro_count": None,
        "target_full_ro_count": None,
        "in_transition_window": None,
        "transition_deadline_date": None,
        "two_ro_requirement_met": None,
        "firm_ro_compliant_now": None,
        "individual_exam_compliant": None,
        "expedited_route_eligible": None,
        # Uncommenced Bill watch metadata (no hardcoded statutory parameters)
        "va_bill_2026_status": watch_doc["status"],
        "va_bill_2026_gazette_date": watch_doc["gazette_date"],
        "va_bill_2026_first_reading_date": watch_doc["first_reading_date"],
        "va_bill_2026_categories": watch_doc["categories"],
        "va_bill_2026_parameters_hardcoded": watch_doc["parameters_hardcoded"],
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_relevant_stablecoin(arguments: dict[str, Any], assessment_date: dt.date, facts: dict[str, Any]) -> dict[str, Any]:
    is_specified = _req_required_bool(arguments, "is_cap656_specified_stablecoin")
    is_licensed_issuer = _req_required_bool(arguments, "is_hkma_licensed_issuer")
    investor_class = _req_required_enum(arguments, "investor_class", INVESTOR_CLASSES)
    track_record_months = _req_required_int(arguments, "track_record_months", max_val=MAX_MONTHS)
    acceptable_indices = _req_required_int(arguments, "acceptable_index_count", max_val=MAX_INDEX_COUNT)
    independent_providers = _req_required_int(arguments, "independent_index_provider_count", max_val=MAX_INDEX_COUNT)
    services_limited = req_bool(arguments, "services_limited_to_relevant_stablecoins", default=False)
    vatp_pi_only = req_bool(arguments, "vatp_pi_only_condition", default=False)
    cleared_retail_review = req_bool(arguments, "token_cleared_retail_review", default=False)
    is_ri_or_ai = req_bool(arguments, "is_ri_or_ai_intermediary", default=False)
    prior_hkma_consult = req_bool(arguments, "prior_hkma_consultation_completed", default=False)

    first_licence_date = dt.date.fromisoformat(facts["first_hkma_frs_licence_date"])
    joint_circular_date = dt.date.fromisoformat(facts["joint_circular_effective_date"])
    min_track = int(facts["standard_retail_min_track_record_months"])
    min_indices = int(facts["standard_retail_min_indices"])
    min_providers = int(facts["standard_retail_min_independent_providers"])

    if assessment_date < first_licence_date:
        regime_stage = "pre_first_hkma_licence"
        in_force = False
    elif assessment_date < joint_circular_date:
        regime_stage = "post_first_licence_pre_joint_circular"
        in_force = False
    else:
        regime_stage = "relevant_stablecoin_exemption_in_force"
        in_force = True

    is_relevant = is_specified and is_licensed_issuer and (assessment_date >= first_licence_date)
    exemption_active = is_relevant and in_force
    standard_retail_met = (
        (track_record_months >= min_track)
        and (acceptable_indices >= min_indices)
        and (independent_providers >= min_providers)
    )

    track_record_exempt = exemption_active
    two_indices_exempt = exemption_active
    not_auto_complex = exemption_active
    knowledge_waivable = exemption_active and services_limited
    pi_vatp_partnership_permitted = exemption_active and ((not vatp_pi_only) or cleared_retail_review)

    if investor_class == "professional_investor":
        retail_liquidity_index_met = True
        retail_access_permitted = True
        exemption_reason = "professional_investor_exempt"
    elif exemption_active:
        retail_liquidity_index_met = True
        if vatp_pi_only and (not cleared_retail_review):
            retail_access_permitted = False
            exemption_reason = "relevant_stablecoin_pi_vatp_needs_retail_review"
        elif is_ri_or_ai and (not prior_hkma_consult):
            retail_access_permitted = False
            exemption_reason = "relevant_stablecoin_needs_hkma_consultation"
        else:
            retail_access_permitted = True
            exemption_reason = "relevant_stablecoin_exempt"
    else:
        retail_liquidity_index_met = standard_retail_met
        if vatp_pi_only:
            retail_access_permitted = False
            exemption_reason = "pi_only_vatp_blocks_retail"
        elif not in_force:
            retail_access_permitted = standard_retail_met
            exemption_reason = "pre_joint_circular_standard_criteria"
        else:
            retail_access_permitted = standard_retail_met
            exemption_reason = "non_relevant_stablecoin_standard_criteria"

    res = _base_receipt(
        gate_mode="relevant_stablecoin_exemption",
        assessment_date_iso=assessment_date.isoformat(),
        regime_stage=regime_stage,
        in_force=in_force,
        overall_compliant=retail_access_permitted,
        watch_doc=facts["va_services_bill_2026_watch"],
    )
    res.update(
        {
            "is_relevant_stablecoin": is_relevant,
            "exemption_active": exemption_active,
            "track_record_exempt": track_record_exempt,
            "two_indices_exempt": two_indices_exempt,
            "not_automatically_complex": not_auto_complex,
            "knowledge_assessment_waivable": knowledge_waivable,
            "pi_only_vatp_partnership_permitted": pi_vatp_partnership_permitted,
            "retail_liquidity_index_met": retail_liquidity_index_met,
            "retail_access_permitted": retail_access_permitted,
            "exemption_reason": exemption_reason,
        }
    )
    return res


def _eval_withdrawal_controls(arguments: dict[str, Any], assessment_date: dt.date, facts: dict[str, Any]) -> dict[str, Any]:
    e2e = _req_required_bool(arguments, "end_to_end_process_safeguarded")
    least_priv = _req_required_bool(arguments, "least_privilege_credentials_enforced")
    whitelist = _req_required_bool(arguments, "wallet_whitelist_controls_enforced")
    limits = _req_required_bool(arguments, "automated_transfer_limits_enforced")
    indep_verif = _req_required_bool(arguments, "independent_tx_verification_enforced")
    realtime_freeze = _req_required_bool(arguments, "realtime_monitoring_and_freeze")
    uses_third_party = req_bool(arguments, "uses_third_party_infra", default=False)
    third_party_ok = req_bool(arguments, "third_party_controls_verified", default=False)

    if (not uses_third_party) and third_party_ok:
        raise ValueError("third_party_controls_verified must be false when uses_third_party_infra is false")

    circular_date = dt.date.fromisoformat(facts["cyber_withdrawal_circular_date"])
    in_force = assessment_date >= circular_date
    regime_stage = "withdrawal_circular_in_force" if in_force else "pre_withdrawal_circular"

    checks = [e2e, least_priv, whitelist, limits, indep_verif, realtime_freeze]
    if uses_third_party:
        checks.append(third_party_ok)
    failed_count = sum(0 if ok else 1 for ok in checks)
    all_met = failed_count == 0
    orderly_wind_down = in_force and (not all_met)
    withdrawal_permitted = not orderly_wind_down

    res = _base_receipt(
        gate_mode="va_withdrawal_controls",
        assessment_date_iso=assessment_date.isoformat(),
        regime_stage=regime_stage,
        in_force=in_force,
        overall_compliant=withdrawal_permitted,
        watch_doc=facts["va_services_bill_2026_watch"],
    )
    res.update(
        {
            "all_withdrawal_controls_met": all_met,
            "failed_control_count": failed_count,
            "orderly_wind_down_required": orderly_wind_down,
            "withdrawal_service_permitted": withdrawal_permitted,
        }
    )
    return res


def _eval_cyber_reporting(arguments: dict[str, Any], assessment_date: dt.date, facts: dict[str, Any]) -> dict[str, Any]:
    incident_kind = _req_required_enum(arguments, "incident_kind", INCIDENT_KINDS)
    raw_ident = arguments.get("incident_identified_date")
    if raw_ident is None:
        raise ValueError("incident_identified_date is required for cyber_incident_reporting mode")
    ident_date = _req_strict_iso_date(raw_ident, "incident_identified_date")
    if ident_date > assessment_date:
        raise ValueError("incident_identified_date cannot be after assessment_date")

    init_sub = _req_required_bool(arguments, "initial_notice_submitted")
    if init_sub:
        init_hours = _req_required_int(arguments, "initial_notice_hours", max_val=MAX_HOURS)
    else:
        init_hours = req_int(arguments, "initial_notice_hours", default=0, min_val=0, max_val=MAX_HOURS)
    written_sub = _req_required_bool(arguments, "wings_written_report_submitted")
    if written_sub:
        written_hours = _req_required_int(arguments, "wings_written_report_hours", max_val=MAX_HOURS)
    else:
        written_hours = req_int(arguments, "wings_written_report_hours", default=0, min_val=0, max_val=MAX_HOURS)
    final_sub = _req_required_bool(arguments, "final_report_submitted")
    if final_sub:
        final_days = _req_required_int(arguments, "final_report_days", max_val=MAX_DAYS)
    else:
        final_days = req_int(arguments, "final_report_days", default=0, min_val=0, max_val=MAX_DAYS)
    _bcp_activated = req_bool(arguments, "bcp_activated", default=False)
    _no_disruption = req_bool(arguments, "no_service_disruption", default=False)
    clients_notified = req_bool(arguments, "affected_clients_notified_asap", default=False)
    channel_suspended = req_bool(arguments, "compromised_channel_suspended", default=False)

    if (not init_sub) and init_hours != 0:
        raise ValueError("initial_notice_hours must be 0 when initial_notice_submitted is false")
    if (not written_sub) and written_hours != 0:
        raise ValueError("wings_written_report_hours must be 0 when wings_written_report_submitted is false")
    if (not final_sub) and final_days != 0:
        raise ValueError("final_report_days must be 0 when final_report_submitted is false")
    if init_sub and written_sub and written_hours < init_hours:
        raise ValueError("wings_written_report_hours cannot be less than initial_notice_hours")
    if final_sub and written_sub and final_days * 24 < written_hours:
        raise ValueError("final_report_days * 24 cannot be less than wings_written_report_hours")

    span_days = (assessment_date - ident_date).days
    max_span_hours = (span_days + 1) * 24
    if init_sub and init_hours > max_span_hours:
        raise ValueError("initial_notice_hours exceeds calendar span from incident_identified_date to assessment_date")
    if written_sub and written_hours > max_span_hours:
        raise ValueError("wings_written_report_hours exceeds calendar span from incident_identified_date to assessment_date")
    if final_sub and final_days > span_days + 1:
        raise ValueError("final_report_days exceeds calendar span from incident_identified_date to assessment_date")

    breach_date = dt.date.fromisoformat(facts["data_breach_circular_date"])
    cyber_date = dt.date.fromisoformat(facts["cyber_withdrawal_circular_date"])
    max_init_hours = int(facts["cyber_initial_notice_max_hours"])
    max_written_hours = int(facts["cyber_written_report_max_hours"])
    max_final_days = int(facts["cyber_final_report_max_days"])

    if assessment_date < breach_date:
        regime_stage = "pre_dec2026_circulars"
        in_force = False
        initial_timely = True
        written_timely = True
        final_timely = True
        client_notice_ok = True
        channel_ok = True
    elif assessment_date < cyber_date:
        regime_stage = "data_breach_circular_in_force"
        in_force = incident_kind == "client_data_breach"
        initial_timely = init_sub if in_force else True
        written_timely = True
        final_timely = True
        client_notice_ok = clients_notified if in_force else True
        channel_ok = True
    else:
        regime_stage = "dec2026_cyber_reporting_in_force"
        in_force = True
        initial_timely = init_sub and (init_hours <= max_init_hours)
        written_timely = written_sub and (written_hours <= max_written_hours)
        final_timely = final_sub and (final_days <= max_final_days)
        client_notice_ok = clients_notified if incident_kind == "client_data_breach" else True
        channel_ok = channel_suspended if incident_kind == "unauthorised_va_withdrawal" else True

    # BCP activation and absence of service disruption NEVER exempt reporting.
    reporting_exempt = False
    reporting_compliant = (
        initial_timely and written_timely and final_timely and client_notice_ok and channel_ok
    )

    res = _base_receipt(
        gate_mode="cyber_incident_reporting",
        assessment_date_iso=assessment_date.isoformat(),
        regime_stage=regime_stage,
        in_force=in_force,
        overall_compliant=reporting_compliant,
        watch_doc=facts["va_services_bill_2026_watch"],
    )
    res.update(
        {
            "incident_kind": incident_kind,
            "incident_identified_date": ident_date.isoformat(),
            "reporting_exempt": reporting_exempt,
            "initial_notice_timely": initial_timely,
            "written_report_timely": written_timely,
            "final_report_timely": final_timely,
            "client_notice_compliant": client_notice_ok,
            "channel_containment_compliant": channel_ok,
            "reporting_compliant": reporting_compliant,
        }
    )
    return res


def _eval_va_exam(arguments: dict[str, Any], assessment_date: dt.date, facts: dict[str, Any]) -> dict[str, Any]:
    firm_status = _req_required_enum(arguments, "firm_status", FIRM_STATUSES)
    role = _req_required_enum(arguments, "va_activity_role", VA_ACTIVITY_ROLES)
    ro_count = _req_required_int(arguments, "exam_passed_ro_count", max_val=MAX_COUNT)
    exam_passed = _req_required_bool(arguments, "individual_exam_passed")
    pathway = _req_required_enum(arguments, "exam_pathway", EXAM_PATHWAYS)
    months_since = req_int(arguments, "months_since_approval", default=0, min_val=0, max_val=MAX_MONTHS)

    if exam_passed and pathway == "none":
        raise ValueError("exam_pathway must be hksi_cvap_core or hksi_va_foundational when individual_exam_passed is true")
    if (not exam_passed) and pathway != "none":
        raise ValueError("exam_pathway must be 'none' when individual_exam_passed is false")
    if firm_status == "existing_approved" and months_since != 0:
        raise ValueError("months_since_approval must be 0 for existing_approved firms")

    exam_date = dt.date.fromisoformat(facts["va_exam_circular_date"])
    transition_end = dt.date.fromisoformat(facts["va_exam_transition_end_date"])
    full_ro_req = int(facts["va_exam_required_ro_count"])
    init_ro_req = int(facts["va_exam_new_applicant_initial_ro_count"])
    transition_months = int(facts["va_exam_transition_months"])

    two_ro_met = ro_count >= full_ro_req
    if assessment_date < exam_date:
        regime_stage = "pre_exam_circular"
        in_force = False
        required_ro_now = 0
        in_transition = False
        firm_ro_ok = True
        individual_ok = True
        expedited_ok = False
    elif firm_status == "existing_approved":
        in_force = True
        if assessment_date <= transition_end:
            regime_stage = "in_six_month_transition"
            required_ro_now = full_ro_req
            in_transition = True
            firm_ro_ok = True
            individual_ok = True
        else:
            regime_stage = "post_transition_deadline"
            required_ro_now = full_ro_req
            in_transition = False
            firm_ro_ok = two_ro_met
            individual_ok = exam_passed
        expedited_ok = two_ro_met and exam_passed
    else:
        in_force = True
        if months_since <= transition_months:
            regime_stage = "new_applicant_scaleup_window"
            required_ro_now = init_ro_req
            in_transition = True
            firm_ro_ok = ro_count >= init_ro_req
        else:
            regime_stage = "new_applicant_post_scaleup"
            required_ro_now = full_ro_req
            in_transition = False
            firm_ro_ok = two_ro_met
        individual_ok = exam_passed
        expedited_ok = two_ro_met and exam_passed

    overall_ok = firm_ro_ok and individual_ok

    res = _base_receipt(
        gate_mode="va_exam_routing",
        assessment_date_iso=assessment_date.isoformat(),
        regime_stage=regime_stage,
        in_force=in_force,
        overall_compliant=overall_ok,
        watch_doc=facts["va_services_bill_2026_watch"],
    )
    res.update(
        {
            "firm_status": firm_status,
            "va_activity_role": role,
            "required_ro_count": required_ro_now,
            "target_full_ro_count": full_ro_req if in_force else 0,
            "in_transition_window": in_transition,
            "transition_deadline_date": transition_end.isoformat() if (in_force and firm_status == "existing_approved") else None,
            "two_ro_requirement_met": two_ro_met,
            "firm_ro_compliant_now": firm_ro_ok,
            "individual_exam_compliant": individual_ok,
            "expedited_route_eligible": expedited_ok,
        }
    )
    return res


def handle_hk_cap656_cap615_va_2026_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    gate_mode = _req_required_enum(arguments, "gate_mode", GATE_MODES)
    _reject_inactive_keys(arguments, gate_mode)
    assessment_date = _req_strict_iso_date(arguments.get("assessment_date"), "assessment_date")
    facts = load_fact_json(FACT_FILE)

    if gate_mode == "relevant_stablecoin_exemption":
        res = _eval_relevant_stablecoin(arguments, assessment_date, facts)
    elif gate_mode == "va_withdrawal_controls":
        res = _eval_withdrawal_controls(arguments, assessment_date, facts)
    elif gate_mode == "cyber_incident_reporting":
        res = _eval_cyber_reporting(arguments, assessment_date, facts)
    else:
        res = _eval_va_exam(arguments, assessment_date, facts)

    guarded = apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=assessment_date.isoformat(),
        schedule_label="HKMA/SFC 2026 VA circular parameters",
    )
    if guarded.get("schedule_coverage_complete") is False:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {"hk_cap656_cap615_va_2026_eval": handle_hk_cap656_cap615_va_2026_eval}
