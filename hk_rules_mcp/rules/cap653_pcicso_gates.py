"""Cap. 653 Protection of Critical Infrastructures (Computer Systems) Ordinance (PCICSO) gates (?packs=statutes)."""

from __future__ import annotations

import calendar
import datetime as dt
import re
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
TOOL = "hk_cap653_pcicso_eval"
FACT_FILE = "facts/cap653_pcicso_gates.json"
RULE_ID = "hk_statutes.cap653.pcicso_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap653_pcicso_commencement": "2026-01-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap653.PcicsoGates.commencement_routing_before_and_on_20260101",
    "HKRules.Rules.Cap653.PcicsoGates.schedule1_sector_count_and_scope_iff",
    "HKRules.Rules.Cap653.PcicsoGates.local_unit_requires_unit_and_employee_supervisor",
    "HKRules.Rules.Cap653.PcicsoGates.add_calendar_months_valid_and_clamped",
    "HKRules.Rules.Cap653.PcicsoGates.periodic_assurance_interval_boundaries",
    "HKRules.Rules.Cap653.PcicsoGates.incident_initial_deadline_12h_or_48h",
    "HKRules.Rules.Cap653.PcicsoGates.incident_followup_and_14d_report_boundaries",
    "HKRules.Rules.Cap653.PcicsoGates.penalty_total_exact_and_monotone_in_days",
    "HKRules.Rules.Cap653.PcicsoGates.indictment_dominates_summary_and_high_dominates_standard",
    "HKRules.Rules.Cap653.PcicsoGates.s58_confidentiality_applies_to_non_operators",
)

MODES: tuple[str, ...] = (
    "designation_and_governance",
    "periodic_assurance",
    "incident_reporting",
    "penalty_ceiling",
)

SECTORS: tuple[str, ...] = (
    "energy",
    "information_technology",
    "banking_and_financial_services",
    "air_transport",
    "land_transport",
    "maritime_transport",
    "healthcare_services",
    "telecommunications_and_broadcasting",
    "non_schedule1_other",
)

OFFENCE_CATEGORIES: tuple[str, ...] = (
    "s18_info_notice_noncompliance",
    "s19_hk_office_noncompliance",
    "s20_operator_change_notice",
    "s21_security_unit_noncompliance",
    "s22_material_change_notice",
    "s23_security_plan_noncompliance",
    "s24_risk_assessment_noncompliance",
    "s25_security_audit_noncompliance",
    "s26_security_drill_nonparticipation",
    "s27_emergency_plan_noncompliance",
    "s28_incident_notification",
    "s58_confidentiality_disclosure",
)

PROSECUTION_TRACKS: tuple[str, ...] = ("summary", "indictment")

_OFFENCE_CITATIONS: dict[str, str] = {
    "s18_info_notice_noncompliance": "Cap. 653 s. 18(2)(a)",
    "s19_hk_office_noncompliance": "Cap. 653 s. 19",
    "s20_operator_change_notice": "Cap. 653 s. 20",
    "s21_security_unit_noncompliance": "Cap. 653 s. 21",
    "s22_material_change_notice": "Cap. 653 s. 22",
    "s23_security_plan_noncompliance": "Cap. 653 s. 23",
    "s24_risk_assessment_noncompliance": "Cap. 653 s. 24",
    "s25_security_audit_noncompliance": "Cap. 653 s. 25",
    "s26_security_drill_nonparticipation": "Cap. 653 s. 26",
    "s27_emergency_plan_noncompliance": "Cap. 653 s. 27",
    "s28_incident_notification": "Cap. 653 s. 28",
    "s58_confidentiality_disclosure": "Cap. 653 s. 58",
}

_NON_OPERATOR_OFFENCES: frozenset[str] = frozenset(
    {
        "s18_info_notice_noncompliance",
        "s58_confidentiality_disclosure",
    }
)

_HIGH_TIER_OFFENCES: frozenset[str] = frozenset(
    {
        "s18_info_notice_noncompliance",
        "s20_operator_change_notice",
        "s26_security_drill_nonparticipation",
        "s28_incident_notification",
    }
)

_HIGH_TIER_NO_DAILY_OFFENCES: frozenset[str] = frozenset(
    {
        "s26_security_drill_nonparticipation",
        "s28_incident_notification",
    }
)

_ISO_DATE_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")
MAX_HOURS = 87_600
MAX_DEFAULT_DAYS = 3_650
MIN_YEAR = 1900
MAX_YEAR = 2100

_COMMON_KEYS: frozenset[str] = frozenset(
    {"mode", "assessment_date", "sector", "is_designated_operator"}
)
_GOVERNANCE_KEYS: frozenset[str] = frozenset(
    {
        "designation_date",
        "has_hk_office",
        "has_security_management_unit",
        "unit_supervised_by_employee",
    }
)
_ASSURANCE_KEYS: frozenset[str] = frozenset(
    {
        "designation_date",
        "last_risk_assessment_date",
        "last_risk_assessment_report_date",
        "last_security_audit_date",
        "last_security_audit_report_date",
    }
)
_INCIDENT_KEYS: frozenset[str] = frozenset(
    {
        "core_function_disrupted",
        "hours_since_awareness",
        "initial_notice_submitted",
        "initial_notice_in_specified_form",
        "hours_since_preliminary_notice",
        "written_followup_submitted",
        "written_report_submitted",
    }
)
_PENALTY_KEYS: frozenset[str] = frozenset(
    {"offence_category", "prosecution_track", "continuing_default_days"}
)
_ALLOWED_KEYS: frozenset[str] = (
    _COMMON_KEYS | _GOVERNANCE_KEYS | _ASSURANCE_KEYS | _INCIDENT_KEYS | _PENALTY_KEYS
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Cap. 653 Protection of Critical Infrastructures (Computer Systems) Ordinance (PCICSO, "
            "eff. 2026-01-01; Ord. No. 4 of 2025, L.N. 144 of 2025) deterministic compliance evaluator. "
            "Routes pre-commencement queries cleanly, checks Schedule 1 eight essential sectors and "
            "designated operator scope (including Category 2 designated infrastructures outside Schedule 1), "
            "Category 1 local office & security management unit supervision (ss. 19, 21), "
            "Category 2 security management plan (s. 23), annual risk assessment & biennial independent audit "
            "cadences anchored to period expiry (ss. 24-25), Category 3 emergency response plan (s. 27) and "
            "incident reporting deadlines (12h/48h/48h/14d under s. 28 & Sch. 6), and exact integer HK-cent "
            "statutory penalty ceilings up to HK$5,000,000 plus daily default fines (ss. 18-28, 58)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "assessment_date", "sector", "is_designated_operator"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode.",
                },
                "assessment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Canonical YYYY-MM-DD evaluation date (1900-01-01..2100-12-31; commencement 2026-01-01).",
                },
                "sector": {
                    "type": "string",
                    "enum": list(SECTORS),
                    "description": "Schedule 1 essential sector or non_schedule1_other.",
                },
                "is_designated_operator": {
                    "type": "boolean",
                    "description": "True if designated by the Commissioner as a Critical Infrastructure Operator (CIO).",
                },
                "designation_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Date of CIO designation in YYYY-MM-DD (required when is_designated_operator is true in governance/assurance modes).",
                },
                "has_hk_office": {
                    "type": "boolean",
                    "description": "True if maintaining a physical office in Hong Kong (s. 19; governance mode).",
                },
                "has_security_management_unit": {
                    "type": "boolean",
                    "description": "True if maintaining a dedicated computer-system security management unit (s. 21; governance mode).",
                },
                "unit_supervised_by_employee": {
                    "type": "boolean",
                    "description": "True if the unit is supervised by a direct employee with adequate expertise (s. 21; governance mode).",
                },
                "last_risk_assessment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Most recent s. 24 risk assessment completion date in YYYY-MM-DD (optional; assurance mode).",
                },
                "last_risk_assessment_report_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Submission date of the most recent s. 24 risk assessment report (optional; requires last_risk_assessment_date).",
                },
                "last_security_audit_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Most recent s. 25 independent security audit completion date in YYYY-MM-DD (optional; assurance mode).",
                },
                "last_security_audit_report_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Submission date of the most recent s. 25 security audit report (optional; requires last_security_audit_date).",
                },
                "core_function_disrupted": {
                    "type": "boolean",
                    "description": "True if the incident disrupted, is disrupting, or is likely to disrupt a core function (Sch. 6 item 1(a) 12h vs 48h).",
                },
                "hours_since_awareness": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_HOURS,
                    "description": "Whole hours elapsed since operator became aware of the security incident.",
                },
                "initial_notice_submitted": {
                    "type": "boolean",
                    "description": "True if an initial incident notification has been submitted to the Commissioner.",
                },
                "initial_notice_in_specified_form": {
                    "type": "boolean",
                    "description": "True if the initial notification was submitted in the specified written form.",
                },
                "hours_since_preliminary_notice": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_HOURS,
                    "description": "Whole hours elapsed since preliminary non-form notice (required iff initial_notice_submitted and not initial_notice_in_specified_form).",
                },
                "written_followup_submitted": {
                    "type": "boolean",
                    "description": "True if follow-up written notice under s. 28(3) was submitted (required iff initial_notice_submitted and not initial_notice_in_specified_form).",
                },
                "written_report_submitted": {
                    "type": "boolean",
                    "description": "True if the comprehensive written incident report under s. 28(4) (14 days / 336 hours) has been submitted.",
                },
                "offence_category": {
                    "type": "string",
                    "enum": list(OFFENCE_CATEGORIES),
                    "description": "Cap. 653 offence provision (penalty_ceiling mode).",
                },
                "prosecution_track": {
                    "type": "string",
                    "enum": list(PROSECUTION_TRACKS),
                    "description": "Summary conviction or conviction on indictment (penalty_ceiling mode).",
                },
                "continuing_default_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DEFAULT_DAYS,
                    "description": "Number of days the continuing offence persisted (penalty_ceiling mode).",
                },
            },
        },
    }
]


def _req_strict_iso_date(arguments: dict[str, Any], key: str) -> dt.date:
    if key not in arguments:
        raise ValueError(f"Missing required field {key!r}")
    raw = arguments[key]
    if not isinstance(raw, str) or len(raw) != 10 or not _ISO_DATE_RE.match(raw):
        raise ValueError(f"Field {key!r} must be strict YYYY-MM-DD, got {raw!r}")
    parsed = req_iso_date(raw, key)
    if not (MIN_YEAR <= parsed.year <= MAX_YEAR):
        raise ValueError(f"Field {key!r} year must be between {MIN_YEAR} and {MAX_YEAR}")
    return parsed


def _req_required_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field {key!r}")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"Field {key!r} must be a boolean")
    return req_bool(arguments, key, default=False)


def _add_calendar_months(d: dt.date, months: int) -> dt.date:
    total = (d.month - 1) + months
    year = d.year + total // 12
    month = (total % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _period_expiry_for(designation_date: dt.date, completed_date: dt.date, interval_months: int) -> dt.date:
    """First statutory cycle expiry `designation_date + k * interval_months` (k >= 1) >= completed_date."""
    for k in range(1, 201):
        expiry = _add_calendar_months(designation_date, k * interval_months)
        if expiry >= completed_date:
            return expiry
    return _add_calendar_months(designation_date, 200 * interval_months)


def _check_no_extra_keys(arguments: dict[str, Any], allowed: frozenset[str], mode: str) -> None:
    extras = sorted(set(arguments.keys()) - allowed)
    if extras:
        raise ValueError(f"Unexpected field(s) for mode {mode!r}: {extras}")


def _base_receipt(
    *,
    mode: str,
    assessment_date: dt.date,
    commencement_date: dt.date,
    sector: str,
    in_schedule1_sector: bool,
    is_designated_operator: bool,
    statute_in_force: bool,
    in_scope: bool,
    regime_applied: str,
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "mode": mode,
        "assessment_date": assessment_date.isoformat(),
        "commencement_date": commencement_date.isoformat(),
        "statute_in_force": statute_in_force,
        "regime_applied": regime_applied,
        "sector": sector,
        "in_schedule1_sector": in_schedule1_sector,
        "is_designated_operator": is_designated_operator,
        "in_scope": in_scope,
        "designation_date": None,
        "office_address_notify_due_date": None,
        "security_plan_due_date": None,
        "emergency_response_plan_due_date": None,
        "has_hk_office": None,
        "has_security_management_unit": None,
        "unit_supervised_by_employee": None,
        "local_unit_compliant": None,
        "risk_assessment_due_date": None,
        "risk_assessment_overdue": None,
        "risk_assessment_report_due_date": None,
        "risk_assessment_report_overdue": None,
        "annual_cadence_compliant": None,
        "security_audit_due_date": None,
        "security_audit_overdue": None,
        "security_audit_report_due_date": None,
        "security_audit_report_overdue": None,
        "biennial_cadence_compliant": None,
        "core_function_disrupted": None,
        "initial_notify_deadline_hours": None,
        "initial_notify_overdue": None,
        "written_followup_required": None,
        "written_followup_deadline_hours": None,
        "written_followup_overdue": None,
        "written_report_deadline_days": None,
        "written_report_deadline_hours": None,
        "written_report_overdue": None,
        "offence_category": None,
        "prosecution_track": None,
        "continuing_default_days": None,
        "penalty_tier": None,
        "statutory_citation": None,
        "applies_to_non_operator": None,
        "has_daily_default_fine": None,
        "base_max_fine_cents": None,
        "daily_max_fine_cents": None,
        "total_max_fine_cents": None,
        "max_imprisonment_months": None,
        "overall_compliant": None,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_governance(
    arguments: dict[str, Any],
    *,
    facts: dict[str, Any],
    assessment_date: dt.date,
    commencement_date: dt.date,
    sector: str,
    in_schedule1_sector: bool,
    is_designated_operator: bool,
    statute_in_force: bool,
) -> dict[str, Any]:
    allowed = _COMMON_KEYS | (_GOVERNANCE_KEYS if is_designated_operator else frozenset())
    _check_no_extra_keys(arguments, allowed, "designation_and_governance")

    in_scope = statute_in_force and is_designated_operator
    regime = (
        "pre_commencement"
        if not statute_in_force
        else ("designated_operator_in_scope" if in_scope else "out_of_scope")
    )
    res = _base_receipt(
        mode="designation_and_governance",
        assessment_date=assessment_date,
        commencement_date=commencement_date,
        sector=sector,
        in_schedule1_sector=in_schedule1_sector,
        is_designated_operator=is_designated_operator,
        statute_in_force=statute_in_force,
        in_scope=in_scope,
        regime_applied=regime,
    )

    if not is_designated_operator:
        return res

    designation_date = _req_strict_iso_date(arguments, "designation_date")
    if designation_date > assessment_date:
        raise ValueError("designation_date must be on or before assessment_date")
    if statute_in_force and designation_date < commencement_date:
        raise ValueError("designation_date cannot precede commencement date 2026-01-01 when statute is in force")
    has_hk_office = _req_required_bool(arguments, "has_hk_office")
    has_unit = _req_required_bool(arguments, "has_security_management_unit")
    supervised_by_emp = _req_required_bool(arguments, "unit_supervised_by_employee")

    res["designation_date"] = designation_date.isoformat()
    res["has_hk_office"] = has_hk_office
    res["has_security_management_unit"] = has_unit
    res["unit_supervised_by_employee"] = supervised_by_emp

    if not in_scope:
        return res

    cadences = facts["cadences"]
    office_months = cadences["office_and_changes_notify_months"]
    plan_months = cadences["security_plan_submit_months"]
    local_unit_compliant = has_unit and supervised_by_emp

    res["office_address_notify_due_date"] = _add_calendar_months(designation_date, office_months).isoformat()
    res["security_plan_due_date"] = _add_calendar_months(designation_date, plan_months).isoformat()
    res["emergency_response_plan_due_date"] = _add_calendar_months(designation_date, plan_months).isoformat()
    res["local_unit_compliant"] = local_unit_compliant
    res["overall_compliant"] = has_hk_office and local_unit_compliant
    return res


def _eval_assurance(
    arguments: dict[str, Any],
    *,
    facts: dict[str, Any],
    assessment_date: dt.date,
    commencement_date: dt.date,
    sector: str,
    in_schedule1_sector: bool,
    is_designated_operator: bool,
    statute_in_force: bool,
) -> dict[str, Any]:
    allowed = _COMMON_KEYS | (_ASSURANCE_KEYS if is_designated_operator else frozenset())
    _check_no_extra_keys(arguments, allowed, "periodic_assurance")

    in_scope = statute_in_force and is_designated_operator
    regime = (
        "pre_commencement"
        if not statute_in_force
        else ("designated_operator_in_scope" if in_scope else "out_of_scope")
    )
    res = _base_receipt(
        mode="periodic_assurance",
        assessment_date=assessment_date,
        commencement_date=commencement_date,
        sector=sector,
        in_schedule1_sector=in_schedule1_sector,
        is_designated_operator=is_designated_operator,
        statute_in_force=statute_in_force,
        in_scope=in_scope,
        regime_applied=regime,
    )

    if not is_designated_operator:
        return res

    designation_date = _req_strict_iso_date(arguments, "designation_date")
    if designation_date > assessment_date:
        raise ValueError("designation_date must be on or before assessment_date")
    if statute_in_force and designation_date < commencement_date:
        raise ValueError("designation_date cannot precede commencement date 2026-01-01 when statute is in force")

    last_ra = (
        _req_strict_iso_date(arguments, "last_risk_assessment_date")
        if "last_risk_assessment_date" in arguments
        else None
    )
    last_ra_report = (
        _req_strict_iso_date(arguments, "last_risk_assessment_report_date")
        if "last_risk_assessment_report_date" in arguments
        else None
    )
    last_audit = (
        _req_strict_iso_date(arguments, "last_security_audit_date")
        if "last_security_audit_date" in arguments
        else None
    )
    last_audit_report = (
        _req_strict_iso_date(arguments, "last_security_audit_report_date")
        if "last_security_audit_report_date" in arguments
        else None
    )

    if last_ra is not None and not (designation_date <= last_ra <= assessment_date):
        raise ValueError("last_risk_assessment_date must satisfy designation_date <= date <= assessment_date")
    if last_ra_report is not None:
        if last_ra is None:
            raise ValueError("last_risk_assessment_report_date requires last_risk_assessment_date")
        if not (last_ra <= last_ra_report <= assessment_date):
            raise ValueError("last_risk_assessment_report_date must satisfy last_risk_assessment_date <= date <= assessment_date")

    if last_audit is not None and not (designation_date <= last_audit <= assessment_date):
        raise ValueError("last_security_audit_date must satisfy designation_date <= date <= assessment_date")
    if last_audit_report is not None:
        if last_audit is None:
            raise ValueError("last_security_audit_report_date requires last_security_audit_date")
        if not (last_audit <= last_audit_report <= assessment_date):
            raise ValueError("last_security_audit_report_date must satisfy last_security_audit_date <= date <= assessment_date")

    res["designation_date"] = designation_date.isoformat()
    if not in_scope:
        return res

    cadences = facts["cadences"]
    ra_interval = cadences["risk_assessment_interval_months"]
    ra_report_months = cadences["risk_assessment_report_submit_months"]
    audit_interval = cadences["security_audit_interval_months"]
    audit_report_months = cadences["security_audit_report_submit_months"]

    if last_ra is None:
        ra_due = _add_calendar_months(designation_date, ra_interval)
        ra_report_due = _add_calendar_months(ra_due, ra_report_months)
        ra_report_overdue = False
    else:
        ra_completed_expiry = _period_expiry_for(designation_date, last_ra, ra_interval)
        ra_report_due = _add_calendar_months(ra_completed_expiry, ra_report_months)
        ra_due = _add_calendar_months(ra_completed_expiry, ra_interval)
        if last_ra_report is None:
            ra_report_overdue = assessment_date > ra_report_due
        else:
            ra_report_overdue = last_ra_report > ra_report_due
    ra_overdue = assessment_date > ra_due
    annual_ok = (not ra_overdue) and (not ra_report_overdue)

    if last_audit is None:
        audit_due = _add_calendar_months(designation_date, audit_interval)
        audit_report_due = _add_calendar_months(audit_due, audit_report_months)
        audit_report_overdue = False
    else:
        audit_completed_expiry = _period_expiry_for(designation_date, last_audit, audit_interval)
        audit_report_due = _add_calendar_months(audit_completed_expiry, audit_report_months)
        audit_due = _add_calendar_months(audit_completed_expiry, audit_interval)
        if last_audit_report is None:
            audit_report_overdue = assessment_date > audit_report_due
        else:
            audit_report_overdue = last_audit_report > audit_report_due
    audit_overdue = assessment_date > audit_due
    biennial_ok = (not audit_overdue) and (not audit_report_overdue)

    res["risk_assessment_due_date"] = ra_due.isoformat()
    res["risk_assessment_overdue"] = ra_overdue
    res["risk_assessment_report_due_date"] = ra_report_due.isoformat()
    res["risk_assessment_report_overdue"] = ra_report_overdue
    res["annual_cadence_compliant"] = annual_ok
    res["security_audit_due_date"] = audit_due.isoformat()
    res["security_audit_overdue"] = audit_overdue
    res["security_audit_report_due_date"] = audit_report_due.isoformat()
    res["security_audit_report_overdue"] = audit_report_overdue
    res["biennial_cadence_compliant"] = biennial_ok
    res["overall_compliant"] = annual_ok and biennial_ok
    return res


def _eval_incident(
    arguments: dict[str, Any],
    *,
    facts: dict[str, Any],
    assessment_date: dt.date,
    commencement_date: dt.date,
    sector: str,
    in_schedule1_sector: bool,
    is_designated_operator: bool,
    statute_in_force: bool,
) -> dict[str, Any]:
    _check_no_extra_keys(arguments, _COMMON_KEYS | _INCIDENT_KEYS, "incident_reporting")

    core_disrupted = _req_required_bool(arguments, "core_function_disrupted")
    hours_since_awareness = req_int(arguments, "hours_since_awareness", min_val=0, max_val=MAX_HOURS)
    initial_submitted = _req_required_bool(arguments, "initial_notice_submitted")
    initial_in_form = _req_required_bool(arguments, "initial_notice_in_specified_form")
    if (not initial_submitted) and initial_in_form:
        raise ValueError("initial_notice_in_specified_form cannot be true when initial_notice_submitted is false")
    written_report_submitted = _req_required_bool(arguments, "written_report_submitted")

    followup_required = initial_submitted and (not initial_in_form)
    if followup_required:
        hours_since_prelim = req_int(arguments, "hours_since_preliminary_notice", min_val=0, max_val=MAX_HOURS)
        if hours_since_prelim > hours_since_awareness:
            raise ValueError("hours_since_preliminary_notice cannot exceed hours_since_awareness")
        followup_submitted = _req_required_bool(arguments, "written_followup_submitted")
    else:
        if "hours_since_preliminary_notice" in arguments:
            raise ValueError("hours_since_preliminary_notice is only valid when initial_notice_submitted is true and initial_notice_in_specified_form is false")
        if "written_followup_submitted" in arguments:
            raise ValueError("written_followup_submitted is only valid when initial_notice_submitted is true and initial_notice_in_specified_form is false")
        hours_since_prelim = 0
        followup_submitted = False

    in_scope = statute_in_force and is_designated_operator
    regime = (
        "pre_commencement"
        if not statute_in_force
        else ("designated_operator_in_scope" if in_scope else "out_of_scope")
    )
    res = _base_receipt(
        mode="incident_reporting",
        assessment_date=assessment_date,
        commencement_date=commencement_date,
        sector=sector,
        in_schedule1_sector=in_schedule1_sector,
        is_designated_operator=is_designated_operator,
        statute_in_force=statute_in_force,
        in_scope=in_scope,
        regime_applied=regime,
    )
    res["core_function_disrupted"] = core_disrupted
    if not in_scope:
        return res

    inc = facts["incident_reporting"]
    initial_dl = inc["core_disruption_notify_hours"] if core_disrupted else inc["other_incident_notify_hours"]
    followup_dl = inc["written_followup_notify_hours"]
    report_days = inc["written_report_days"]
    report_hours = report_days * 24

    initial_overdue = (not initial_submitted) and (hours_since_awareness > initial_dl)
    followup_overdue = followup_required and (not followup_submitted) and (hours_since_prelim > followup_dl)
    report_overdue = (not written_report_submitted) and (hours_since_awareness > report_hours)

    res["initial_notify_deadline_hours"] = initial_dl
    res["initial_notify_overdue"] = initial_overdue
    res["written_followup_required"] = followup_required
    res["written_followup_deadline_hours"] = followup_dl if followup_required else None
    res["written_followup_overdue"] = followup_overdue
    res["written_report_deadline_days"] = report_days
    res["written_report_deadline_hours"] = report_hours
    res["written_report_overdue"] = report_overdue
    res["overall_compliant"] = (not initial_overdue) and (not followup_overdue) and (not report_overdue)
    return res


def _eval_penalty(
    arguments: dict[str, Any],
    *,
    facts: dict[str, Any],
    assessment_date: dt.date,
    commencement_date: dt.date,
    sector: str,
    in_schedule1_sector: bool,
    is_designated_operator: bool,
    statute_in_force: bool,
) -> dict[str, Any]:
    _check_no_extra_keys(arguments, _COMMON_KEYS | _PENALTY_KEYS, "penalty_ceiling")

    offence_category = req_enum(arguments, "offence_category", OFFENCE_CATEGORIES)
    prosecution_track = req_enum(arguments, "prosecution_track", PROSECUTION_TRACKS)
    continuing_days = req_int(arguments, "continuing_default_days", min_val=0, max_val=MAX_DEFAULT_DAYS)

    applies_to_non_operator = offence_category in _NON_OPERATOR_OFFENCES
    in_scope = statute_in_force and (applies_to_non_operator or is_designated_operator)
    is_s18_non_op = offence_category == "s18_info_notice_noncompliance" and (not is_designated_operator)
    regime = (
        "pre_commencement"
        if not statute_in_force
        else (
            "s58_general_confidentiality"
            if offence_category == "s58_confidentiality_disclosure"
            else (
                "s18_non_operator_info_notice"
                if is_s18_non_op
                else ("designated_operator_in_scope" if in_scope else "out_of_scope")
            )
        )
    )
    res = _base_receipt(
        mode="penalty_ceiling",
        assessment_date=assessment_date,
        commencement_date=commencement_date,
        sector=sector,
        in_schedule1_sector=in_schedule1_sector,
        is_designated_operator=is_designated_operator,
        statute_in_force=statute_in_force,
        in_scope=in_scope,
        regime_applied=regime,
    )
    res["offence_category"] = offence_category
    res["prosecution_track"] = prosecution_track
    res["continuing_default_days"] = continuing_days
    res["applies_to_non_operator"] = applies_to_non_operator

    if not in_scope:
        res["penalty_tier"] = "not_applicable"
        res["statutory_citation"] = None
        res["has_daily_default_fine"] = False
        res["base_max_fine_cents"] = 0
        res["daily_max_fine_cents"] = 0
        res["total_max_fine_cents"] = 0
        res["max_imprisonment_months"] = 0
        return res

    pen = facts["penalties"]
    citation = _OFFENCE_CITATIONS[offence_category]
    if offence_category == "s58_confidentiality_disclosure":
        tier = "confidentiality_s58"
        if prosecution_track == "indictment":
            base = pen["confidentiality_indictment_max_fine_cents"]
            imprisonment = pen["confidentiality_indictment_max_imprisonment_months"]
        else:
            base = pen["confidentiality_summary_max_fine_cents"]
            imprisonment = pen["confidentiality_summary_max_imprisonment_months"]
        daily = 0
        has_daily = False
    elif is_s18_non_op:
        tier = "s18_non_operator"
        citation = "Cap. 653 s. 18(2)(b)"
        imprisonment = 0
        if prosecution_track == "indictment":
            base = pen["standard_tier_indictment_max_fine_cents"]
            daily = pen["standard_tier_indictment_daily_fine_cents"]
        else:
            base = pen["standard_tier_summary_max_fine_cents"]
            daily = pen["standard_tier_summary_daily_fine_cents"]
        has_daily = True
    elif offence_category in _HIGH_TIER_OFFENCES:
        tier = "high_tier_operator"
        imprisonment = 0
        if prosecution_track == "indictment":
            base = pen["high_tier_indictment_max_fine_cents"]
            raw_daily = pen["high_tier_indictment_daily_fine_cents"]
        else:
            base = pen["high_tier_summary_max_fine_cents"]
            raw_daily = pen["high_tier_summary_daily_fine_cents"]
        has_daily = offence_category not in _HIGH_TIER_NO_DAILY_OFFENCES
        daily = raw_daily if has_daily else 0
    else:
        tier = "standard_tier_operator"
        imprisonment = 0
        if prosecution_track == "indictment":
            base = pen["standard_tier_indictment_max_fine_cents"]
            daily = pen["standard_tier_indictment_daily_fine_cents"]
        else:
            base = pen["standard_tier_summary_max_fine_cents"]
            daily = pen["standard_tier_summary_daily_fine_cents"]
        has_daily = True

    res["penalty_tier"] = tier
    res["statutory_citation"] = citation
    res["has_daily_default_fine"] = has_daily
    res["base_max_fine_cents"] = base
    res["daily_max_fine_cents"] = daily
    res["total_max_fine_cents"] = base + daily * continuing_days
    res["max_imprisonment_months"] = imprisonment
    return res


def handle_hk_cap653_pcicso_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object")
    unknown_top = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown_top:
        raise ValueError(f"Unknown argument(s): {unknown_top}")

    facts = load_fact_json(FACT_FILE)
    commencement_date = req_iso_date(facts["commencement_date"], "commencement_date")
    schedule1_sectors = frozenset(facts["schedule1_sectors"])

    mode = req_enum(arguments, "mode", MODES)
    assessment_date = _req_strict_iso_date(arguments, "assessment_date")
    sector = req_enum(arguments, "sector", SECTORS)
    is_designated_operator = _req_required_bool(arguments, "is_designated_operator")

    in_schedule1_sector = sector in schedule1_sectors
    statute_in_force = assessment_date >= commencement_date

    common = {
        "facts": facts,
        "assessment_date": assessment_date,
        "commencement_date": commencement_date,
        "sector": sector,
        "in_schedule1_sector": in_schedule1_sector,
        "is_designated_operator": is_designated_operator,
        "statute_in_force": statute_in_force,
    }
    if mode == "designation_and_governance":
        return _eval_governance(arguments, **common)
    if mode == "periodic_assurance":
        return _eval_assurance(arguments, **common)
    if mode == "incident_reporting":
        return _eval_incident(arguments, **common)
    return _eval_penalty(arguments, **common)


HANDLERS = {TOOL: handle_hk_cap653_pcicso_eval}
