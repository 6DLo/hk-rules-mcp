"""Cap. 485 Part IVA MPF Intermediary Registration, Frontline Regulators, CPD & Penalty Ceilings (?packs=statutes)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap485_mpfa_intermediary_eval"
RULE_ID = "hk_statutes.cap485.part_iva_mpfa_intermediary_registration"
STATUTE_FACT_FILE = "facts/cap485_mpfa_intermediary_registration.json"
CPD_FACT_FILE = "facts/cap485_mpfa_guidelines_vi4_cpd.json"

_FACTS = load_fact_json(STATUTE_FACT_FILE)
_CPD_FACTS = load_fact_json(CPD_FACT_FILE)

_COMM = _FACTS["commencement_dates"]
_REG = _FACTS["registration_gates"]
_S34N = _FACTS["s34n_criminal_penalties"]
_S34ZW = _FACTS["s34zw_disciplinary_penalty"]
_S34ZP = _FACTS["s34zp_cpd_enforcement"]
_S34ZN_ZO = _FACTS["s34zn_s34zo_compliance"]
_FEES = _FACTS["cap485c_fees_cents"]
_APPEAL = _FACTS["appeal_window"]
_BOUNDS = _FACTS["bounds"]

_VI4_V1 = _CPD_FACTS["v1_hours_tenths"]
_VI4_V2 = _CPD_FACTS["v2_hours_tenths"]

PART_IVA_CUTOFF: str = str(_COMM["part_iva_commencement"])
IA_INSURER_CUTOFF: str = str(_COMM["ia_insurer_takeover"])
FEES_CUTOFF: str = str(_COMM["intermediary_fees_commencement"])
IA_INTERMEDIARY_CUTOFF: str = str(_COMM["ia_intermediary_takeover"])
CPD_V1_CUTOFF: str = str(_CPD_FACTS["v1_effective_date"])
CPD_V2_CUTOFF: str = str(_CPD_FACTS["v2_effective_date"])

STATUTORY_CUTOFFS = {
    "cap485_part_iva_commencement_2012": PART_IVA_CUTOFF,
    "cap485_vi4_cpd_v1_2013": CPD_V1_CUTOFF,
    "cap485_ia_insurer_takeover_2017": IA_INSURER_CUTOFF,
    "cap485c_intermediary_fees_2018": FEES_CUTOFF,
    "cap485_ia_intermediary_takeover_2019": IA_INTERMEDIARY_CUTOFF,
    "cap485_vi4_cpd_v2_15h_2024": CPD_V2_CUTOFF,
}

MIN_ROS_PER_PI: int = int(_REG["min_responsible_officers_per_pi"])
DISCIPLINARY_LOOKBACK_YEARS: int = int(_REG["disciplinary_revocation_lookback_years"])
SI_EXAM_VALIDITY_YEARS: int = int(_REG["si_exam_validity_years"])
SI_PRIOR_REG_EXEMPTION_YEARS: int = int(_REG["si_prior_registration_exam_exemption_years"])
PI_WITHOUT_RO_GRACE_DAYS: int = int(_REG["pi_without_ro_revocation_grace_days"])
SI_UNATTACHED_GRACE_DAYS: int = int(_REG["si_unattached_revocation_grace_days"])

S34N_GEN_IND_FINE: int = int(_S34N["general_indictment_fine_cents"])
S34N_GEN_IND_JAIL_M: int = int(_S34N["general_indictment_imprisonment_months"])
S34N_GEN_IND_DAILY: int = int(_S34N["general_indictment_daily_fine_cents"])
S34N_GEN_SUM_FINE: int = int(_S34N["general_summary_fine_cents"])
S34N_GEN_SUM_JAIL_M: int = int(_S34N["general_summary_imprisonment_months"])
S34N_GEN_SUM_DAILY: int = int(_S34N["general_summary_daily_fine_cents"])

S34N_EMP_IND_FINE: int = int(_S34N["employee_indictment_fine_cents"])
S34N_EMP_IND_JAIL_M: int = int(_S34N["employee_indictment_imprisonment_months"])
S34N_EMP_IND_DAILY: int = int(_S34N["employee_indictment_daily_fine_cents"])
S34N_EMP_SUM_FINE: int = int(_S34N["employee_summary_fine_cents"])
S34N_EMP_SUM_JAIL_M: int = int(_S34N["employee_summary_imprisonment_months"])
S34N_EMP_SUM_DAILY: int = int(_S34N["employee_summary_daily_fine_cents"])

S34N_TITLE_FINE: int = int(_S34N["restricted_title_fine_cents"])
S34N_TITLE_DAILY: int = int(_S34N["restricted_title_daily_fine_cents"])

S34ZW_FIXED_CEILING_CENTS: int = int(_S34ZW["fixed_ceiling_cents"])
S34ZW_PROFIT_LOSS_MULTIPLIER: int = int(_S34ZW["profit_loss_multiplier"])

S34ZP_NOTICE_MIN_DAYS: int = int(_S34ZP["remedial_notice_min_days"])
S34ZP_POST_SUSP_REVOCATION_DAYS: int = int(_S34ZP["post_suspension_revocation_days"])

ANNUAL_RETURN_DUE_MONTHS: int = int(_S34ZN_ZO["annual_return_due_months"])
ANNUAL_FEE_DUE_MONTHS: int = int(_S34ZN_ZO["annual_fee_due_months"])
ANNUAL_FEE_LATE_SURCHARGE_BPS: int = int(_S34ZN_ZO["annual_fee_late_surcharge_bps"])
SUSPENSION_OVERDUE_MONTHS: int = int(_S34ZN_ZO["suspension_overdue_months"])
SUSPENSION_PRIOR_NOTICE_WD: int = int(_S34ZN_ZO["suspension_prior_notice_working_days"])
ANNUAL_POST_SUSP_REVOCATION_DAYS: int = int(_S34ZN_ZO["post_suspension_revocation_days"])

PI_APP_FEE_CENTS: int = int(_FEES["pi_application_fee_cents"])
SI_APP_FEE_CENTS: int = int(_FEES["si_application_fee_cents"])
SI_ATTACH_FEE_CENTS: int = int(_FEES["si_attachment_fee_cents"])
RO_APP_FEE_CENTS: int = int(_FEES["ro_approval_fee_cents"])
PI_ANNUAL_FEE_CENTS: int = int(_FEES["pi_annual_fee_cents"])
SI_ANNUAL_FEE_CENTS: int = int(_FEES["si_annual_fee_cents"])

ENACTED_APPEAL_MONTHS: int = int(_APPEAL["enacted_appeal_months"])
UNENACTED_2026_BILL_APPEAL_DAYS: int = int(_APPEAL["unenacted_2026_bill_appeal_days"])

VI4_V1_FULL_TOTAL: int = int(_VI4_V1["full_or_q1_total"])
VI4_V1_FULL_CORE: int = int(_VI4_V1["full_or_q1_core"])
VI4_V1_Q2_TOTAL: int = int(_VI4_V1["q2_total"])
VI4_V1_Q2_CORE: int = int(_VI4_V1["q2_core"])
VI4_V1_Q3_TOTAL: int = int(_VI4_V1["q3_total"])
VI4_V1_Q3_CORE: int = int(_VI4_V1["q3_core"])
VI4_V1_Q4_TOTAL: int = int(_VI4_V1["q4_total"])
VI4_V1_Q4_CORE: int = int(_VI4_V1["q4_core"])

VI4_V2_FULL_TOTAL: int = int(_VI4_V2["full_or_q1_total"])
VI4_V2_FULL_CORE: int = int(_VI4_V2["full_or_q1_core"])
VI4_V2_Q2_TOTAL: int = int(_VI4_V2["q2_total"])
VI4_V2_Q2_CORE: int = int(_VI4_V2["q2_core"])
VI4_V2_Q3_TOTAL: int = int(_VI4_V2["q3_total"])
VI4_V2_Q3_CORE: int = int(_VI4_V2["q3_core"])
VI4_V2_Q4_TOTAL: int = int(_VI4_V2["q4_total"])
VI4_V2_Q4_CORE: int = int(_VI4_V2["q4_core"])

VI4_REPORTING_MONTH: int = int(_CPD_FACTS["reporting_deadline_month"])
VI4_REPORTING_DAY: int = int(_CPD_FACTS["reporting_deadline_day"])
VI4_RECORD_RETENTION_YEARS: int = int(_CPD_FACTS["record_retention_years"])

MAX_AMOUNT_CENTS: int = int(_BOUNDS["max_amount_cents"])
MAX_RO_COUNT: int = int(_BOUNDS["max_ro_count"])
MAX_CONTINUING_DAYS: int = int(_BOUNDS["max_continuing_days"])
MAX_CPD_HOURS_TENTHS: int = int(_CPD_FACTS["max_cpd_hours_tenths"])

FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
VERIFICATION_TIER = "tier3_lean4_proved"

APPLICANT_ROLES: tuple[str, ...] = (
    "principal_intermediary",
    "subsidiary_intermediary",
    "responsible_officer",
    "unregistered_person",
)
REGULATORS: tuple[str, ...] = ("none", "hkma", "ia", "sfc")
ACTIVITY_CONDUCTS: tuple[str, ...] = (
    "none",
    "regulated_activity_inducement",
    "regulated_advice_only",
    "holding_out_business_or_reward",
    "restricted_title_only",
)
STATUTORY_EXEMPTIONS: tuple[str, ...] = (
    "none",
    "trustee_employer_service_provider_statutory_duty",
    "mpfa_statutory_function",
    "solicitor_counsel_cpa_trust_company_wholly_incidental",
    "public_media_or_broadcast",
    "intra_group_wholly_owned_company",
    "sfc_s105_authorized_ad",
)
CPD_QUARTERS: tuple[str, ...] = (
    "existing_or_q1",
    "new_q2_apr_jun",
    "new_q3_jul_sep",
    "new_q4_oct_dec",
)
DISCIPLINARY_BASES: tuple[str, ...] = (
    "none",
    "performance_requirement_breach",
    "criminal_conviction_under_cap485",
)

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_part_iva_inactive_before_2012_11_01",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_hkma_default_priority",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_ia_beats_sfc_without_hkma",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34z_majority_override_hkma",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34u_type_a_disqualifies_si",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34u5_cpd_revocation_strips_exam_exemption",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34t_pi_requires_type_a_and_ro",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_ceiling_ge_10m_and_3x",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_ceiling_monotone",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw6_exact_crossover_333333333_vs_333333334",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zw2_conviction_blocks_pecuniary_penalty",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34zz_required_on_s34zw2_conviction_order",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34w_ro_authority_failure_not_s34l_crime",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34n_general_strictly_exceeds_employee_penalties",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_s34m4_6_advice_only_does_not_exempt_inducement",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_vi4_v2_2024_ge_v1_and_q4_exempt",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_vi4_cpd_shortfall_conservation",
    "HKRules.Rules.Cap485.MpfaIntermediaryRegistration.cap485_cap485c_fees_zero_before_2018_and_overall_compliant_iff",
)

_ALLOWED_KEYS = frozenset(
    {
        "evaluation_date",
        "applicant_role",
        "type_a_hkma",
        "type_a_ia",
        "type_a_sfc",
        "majority_business_regulator",
        "type_b_hkma",
        "type_b_ia",
        "type_b_sfc",
        "is_individual",
        "is_licensed_insurance_agency",
        "approved_ro_count",
        "attached_to_active_pi",
        "pi_frontline_regulator",
        "industry_qual_revoked_within_1y",
        "industry_qual_suspended",
        "mpf_reg_or_ro_revoked_within_1y",
        "mpf_disqualified",
        "exam_passed_within_1y",
        "prior_si_revoked_within_3y",
        "prior_revocation_under_s34zp_cpd",
        "ro_has_sufficient_authority_and_resources",
        "registration_or_attachment_suspended",
        "activity_conduct",
        "statutory_exemption",
        "acting_as_employee_agent_or_rep",
        "continuing_offence_days",
        "evaluate_cpd",
        "cpd_registration_quarter",
        "cpd_core_hours_tenths",
        "cpd_non_core_hours_tenths",
        "cpd_prior_year_remedial_core_tenths",
        "cpd_prior_year_remedial_non_core_tenths",
        "disciplinary_basis",
        "profit_gained_or_loss_avoided_cents",
        "proposed_pecuniary_penalty_cents",
        "frontline_regulator_investigated_s34zu",
        "s34zz_notice_and_representation_given",
        "decision_notice_date",
        "annual_fee_late",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluate Hong Kong Cap. 485 Part IVA (eff. 2012-11-01) MPF intermediary registration, "
            "frontline regulator assignment (ss. 34Z-34ZB across HKMA/IA/SFC), PI/SI/RO eligibility "
            "(ss. 34T-34W, 34ZD, 34ZG), s. 34L/34M/34N prohibitions & criminal penalties, "
            "MPFA Guidelines VI.4 annual CPD (10h/2h core pre-2024 vs 15h/4h core eff. 2024-01-01 "
            "with quarterly pro-rata & s. 34ZP enforcement), Cap. 485C Sch. 1 fees (eff. 2018-01-01), "
            "s. 34ZW(6) max(HK$10M, 3x profit/loss avoided) penalty ceiling, and enacted 2-month "
            "MPFSAB appeal window (Cap. 485 s. 35(1), Sch. 6 items 15-16; Cap. 485A s. 204)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "evaluation_date": {
                    "type": "string",
                    "description": "Governing evaluation date in strict canonical YYYY-MM-DD format (1900-01-01..2100-12-31).",
                },
                "applicant_role": {
                    "type": "string",
                    "enum": list(APPLICANT_ROLES),
                    "description": "Role evaluated under Cap. 485 Part IVA.",
                },
                "type_a_hkma": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type A regulatee status with HKMA (Cap. 571 s. 119 RI for Type 1/4 RA).",
                },
                "type_a_ia": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type A regulatee status with IA (authorized long-term insurer or licensed broker company).",
                },
                "type_a_sfc": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type A regulatee status with SFC (Cap. 571 s. 116 LC for Type 1/4 RA).",
                },
                "majority_business_regulator": {
                    "type": "string",
                    "enum": list(REGULATORS),
                    "default": "none",
                    "description": "Optional MPFA majority-business frontline regulator override under s. 34Z(5)(b)/(6)(b) for PIs.",
                },
                "type_b_hkma": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type B regulatee status with HKMA (Cap. 155 s. 20 RI staff / s. 71C EO for Type 1/4).",
                },
                "type_b_ia": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type B regulatee status with IA (licensed long-term agent, agency, or technical rep).",
                },
                "type_b_sfc": {
                    "type": "boolean",
                    "default": False,
                    "description": "Applicant holds Type B regulatee status with SFC (Cap. 571 s. 120 LR for Type 1/4 RA).",
                },
                "is_individual": {
                    "type": "boolean",
                    "description": (
                        "True for a natural person; False for a corporate body (defaults to false for "
                        "principal_intermediary and true otherwise; natural persons cannot be a PI or Type A regulatee)."
                    ),
                },
                "is_licensed_insurance_agency": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if applicant is a Cap. 41 licensed long-term insurance agency (Type B / SI only, not Type A / PI).",
                },
                "approved_ro_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RO_COUNT,
                    "default": 0,
                    "description": "Number of approved or concurrently applied Responsible Officers for a PI (s. 34T requires >= 1).",
                },
                "attached_to_active_pi": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether SI/RO is (or applies under s. 34V to be) attached to an active non-suspended PI.",
                },
                "pi_frontline_regulator": {
                    "type": "string",
                    "enum": list(REGULATORS),
                    "default": "none",
                    "description": "Frontline regulator assigned to the attached PI (for SI/RO under ss. 34V(4)(d), 34ZA, 34ZB).",
                },
                "industry_qual_revoked_within_1y": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether applicant had a Type A/B qualification revoked on disciplinary grounds within 1 year.",
                },
                "industry_qual_suspended": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether applicant has any Type A/B qualification currently suspended.",
                },
                "mpf_reg_or_ro_revoked_within_1y": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether applicant had MPF registration (s. 34ZW(3)(a)(i)) or RO approval (s. 34ZW(4)(a)(i)) revoked within 1 year.",
                },
                "mpf_disqualified": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether applicant is disqualified under s. 34ZW(3)(a)(ii) or s. 34ZW(4)(a)(ii).",
                },
                "exam_passed_within_1y": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether individual SI passed an MPFA-specified qualifying examination within 1 year (s. 34U(4)(f)).",
                },
                "prior_si_revoked_within_3y": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether applicant was registered as an SI whose registration was revoked within 3 years (s. 34U(5)(a)).",
                },
                "prior_revocation_under_s34zp_cpd": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether that prior SI revocation was under s. 34ZP(4) for CPD non-compliance (forfeits s. 34U(5) exemption).",
                },
                "ro_has_sufficient_authority_and_resources": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether RO applicant has sufficient authority, resources and support within the PI (s. 34W(4)(b)).",
                },
                "registration_or_attachment_suspended": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether existing MPF registration or SI attachment approval is suspended (ss. 34M(9), 34W(7), VI.4 para. 16).",
                },
                "activity_conduct": {
                    "type": "string",
                    "enum": list(ACTIVITY_CONDUCTS),
                    "default": "none",
                    "description": "Regulated activity or restricted-title conduct assessed under ss. 34L-34N.",
                },
                "statutory_exemption": {
                    "type": "string",
                    "enum": list(STATUTORY_EXEMPTIONS),
                    "default": "none",
                    "description": "Applicable statutory exemption under s. 34F(2) or s. 34M(3)-(6).",
                },
                "acting_as_employee_agent_or_rep": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if contravening s. 34L(1)/(2) as employee/agent/rep for another (routes to s. 34N(3) vs s. 34N(2)).",
                },
                "continuing_offence_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "default": 0,
                    "description": "Number of days a s. 34N continuing offence continued.",
                },
                "evaluate_cpd": {
                    "type": "boolean",
                    "default": False,
                    "description": "True to evaluate annual CPD compliance under s. 34ZP and MPFA Guidelines VI.4.",
                },
                "cpd_registration_quarter": {
                    "type": "string",
                    "enum": list(CPD_QUARTERS),
                    "default": "existing_or_q1",
                    "description": "Registration timing in reporting calendar year for Guidelines VI.4 pro-rata schedule.",
                },
                "cpd_core_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPD_HOURS_TENTHS,
                    "default": 0,
                    "description": "MPFA-approved core CPD hours completed in integer hour-tenths (e.g. 4.0h = 40).",
                },
                "cpd_non_core_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPD_HOURS_TENTHS,
                    "default": 0,
                    "description": "Non-core CPD hours completed in integer hour-tenths (e.g. 11.0h = 110).",
                },
                "cpd_prior_year_remedial_core_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPD_HOURS_TENTHS,
                    "default": 0,
                    "description": "Core hours spent satisfying a prior-year s. 34ZP(2) notice (disregarded per VI.4 para. 9).",
                },
                "cpd_prior_year_remedial_non_core_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPD_HOURS_TENTHS,
                    "default": 0,
                    "description": "Non-core hours spent satisfying a prior-year s. 34ZP(2) notice (disregarded per VI.4 para. 9).",
                },
                "disciplinary_basis": {
                    "type": "string",
                    "enum": list(DISCIPLINARY_BASES),
                    "default": "none",
                    "description": "Disciplinary order basis under s. 34ZW(1) (performance breach) vs s. 34ZW(2) (Cap. 485 conviction).",
                },
                "profit_gained_or_loss_avoided_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Profit gained or loss avoided from performance-requirement breach in exact HK cents.",
                },
                "proposed_pecuniary_penalty_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Proposed MPFA pecuniary penalty under s. 34ZW(6) in exact HK cents.",
                },
                "frontline_regulator_investigated_s34zu": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether frontline regulator exercised s. 34ZU investigation powers (required under s. 34ZW(7)(a)).",
                },
                "s34zz_notice_and_representation_given": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether MPFA complied with s. 34ZZ written notice and representation opportunity (s. 34ZW(7)(c)).",
                },
                "decision_notice_date": {
                    "type": "string",
                    "description": "Optional date (YYYY-MM-DD) MPFA gave written notice of an appealable Sch. 6 decision.",
                },
                "annual_fee_late": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if s. 34ZN annual fee is unpaid past 1 month after chargeable period start (10% surcharge).",
                },
            },
            "required": ["evaluation_date", "applicant_role"],
        },
    }
]


def _req_strict_iso_date(raw: Any, field: str) -> str:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD string.")
    if raw != raw.strip() or len(raw) != 10:
        raise ValueError(f"{field} must be canonical 10-char YYYY-MM-DD without surrounding whitespace.")
    parsed = req_iso_date(raw, field)
    iso = parsed.isoformat()
    if iso != raw:
        raise ValueError(f"{field} must be canonical YYYY-MM-DD.")
    if not (FIRST_DATE <= iso <= LAST_DATE):
        raise ValueError(f"{field} must be between {FIRST_DATE} and {LAST_DATE}.")
    return iso


def _is_leap_year(y: int) -> bool:
    return (y % 4 == 0 and y % 100 != 0) or (y % 400 == 0)


def _days_in_month(y: int, m: int) -> int:
    if m in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if m in (4, 6, 9, 11):
        return 30
    if m == 2:
        return 29 if _is_leap_year(y) else 28
    return 0


def _add_months_clamped(iso_date: str, months: int) -> str:
    d = dt.date.fromisoformat(iso_date)
    total_m0 = d.year * 12 + (d.month - 1) + months
    ny = total_m0 // 12
    nm = (total_m0 % 12) + 1
    nd = min(d.day, _days_in_month(ny, nm))
    return f"{ny:04d}-{nm:02d}-{nd:02d}"


def _assign_pi_frontline_regulator(
    *,
    type_a_hkma: bool,
    type_a_ia: bool,
    type_a_sfc: bool,
    majority_business_regulator: str,
) -> tuple[str, str]:
    count = int(type_a_hkma) + int(type_a_ia) + int(type_a_sfc)
    if count == 0:
        return "none", "none"
    if count == 1:
        if type_a_hkma:
            return "hkma", "s34z_4_sole_type_a_regulator"
        if type_a_ia:
            return "ia", "s34z_4_sole_type_a_regulator"
        return "sfc", "s34z_4_sole_type_a_regulator"
    if type_a_hkma:
        if majority_business_regulator == "ia" and type_a_ia:
            return "ia", "s34z_5b_majority_business_override"
        if majority_business_regulator == "sfc" and type_a_sfc:
            return "sfc", "s34z_5b_majority_business_override"
        return "hkma", "s34z_5a_hkma_default_priority"
    # Both IA and SFC (not HKMA)
    if majority_business_regulator == "sfc":
        return "sfc", "s34z_6b_majority_business_override"
    return "ia", "s34z_6a_ia_default_priority"


def _has_type_b_for_regulator(reg: str, *, type_b_hkma: bool, type_b_ia: bool, type_b_sfc: bool) -> bool:
    if reg == "hkma":
        return type_b_hkma
    if reg == "ia":
        return type_b_ia
    if reg == "sfc":
        return type_b_sfc
    return False


def _required_vi4_cpd_tenths(eval_iso: str, quarter: str) -> tuple[str, int, int]:
    if eval_iso < CPD_V1_CUTOFF:
        return "pre_vi4_guidelines", 0, 0
    if eval_iso < CPD_V2_CUTOFF:
        if quarter == "existing_or_q1":
            return "vi4_v1_2013_to_2023", VI4_V1_FULL_TOTAL, VI4_V1_FULL_CORE
        if quarter == "new_q2_apr_jun":
            return "vi4_v1_2013_to_2023", VI4_V1_Q2_TOTAL, VI4_V1_Q2_CORE
        if quarter == "new_q3_jul_sep":
            return "vi4_v1_2013_to_2023", VI4_V1_Q3_TOTAL, VI4_V1_Q3_CORE
        return "vi4_v1_2013_to_2023", VI4_V1_Q4_TOTAL, VI4_V1_Q4_CORE
    if quarter == "existing_or_q1":
        return "vi4_v2_2024_onwards", VI4_V2_FULL_TOTAL, VI4_V2_FULL_CORE
    if quarter == "new_q2_apr_jun":
        return "vi4_v2_2024_onwards", VI4_V2_Q2_TOTAL, VI4_V2_Q2_CORE
    if quarter == "new_q3_jul_sep":
        return "vi4_v2_2024_onwards", VI4_V2_Q3_TOTAL, VI4_V2_Q3_CORE
    return "vi4_v2_2024_onwards", VI4_V2_Q4_TOTAL, VI4_V2_Q4_CORE


def eval_cap485_mpfa_intermediary(
    *,
    evaluation_date: str,
    applicant_role: str,
    type_a_hkma: bool = False,
    type_a_ia: bool = False,
    type_a_sfc: bool = False,
    majority_business_regulator: str = "none",
    type_b_hkma: bool = False,
    type_b_ia: bool = False,
    type_b_sfc: bool = False,
    is_individual: bool | None = None,
    is_licensed_insurance_agency: bool = False,
    approved_ro_count: int = 0,
    attached_to_active_pi: bool = False,
    pi_frontline_regulator: str = "none",
    industry_qual_revoked_within_1y: bool = False,
    industry_qual_suspended: bool = False,
    mpf_reg_or_ro_revoked_within_1y: bool = False,
    mpf_disqualified: bool = False,
    exam_passed_within_1y: bool = False,
    prior_si_revoked_within_3y: bool = False,
    prior_revocation_under_s34zp_cpd: bool = False,
    ro_has_sufficient_authority_and_resources: bool = False,
    registration_or_attachment_suspended: bool = False,
    activity_conduct: str = "none",
    statutory_exemption: str = "none",
    acting_as_employee_agent_or_rep: bool = False,
    continuing_offence_days: int = 0,
    evaluate_cpd: bool = False,
    cpd_registration_quarter: str = "existing_or_q1",
    cpd_core_hours_tenths: int = 0,
    cpd_non_core_hours_tenths: int = 0,
    cpd_prior_year_remedial_core_tenths: int = 0,
    cpd_prior_year_remedial_non_core_tenths: int = 0,
    disciplinary_basis: str = "none",
    profit_gained_or_loss_avoided_cents: int = 0,
    proposed_pecuniary_penalty_cents: int = 0,
    frontline_regulator_investigated_s34zu: bool = True,
    s34zz_notice_and_representation_given: bool = True,
    decision_notice_date: str | None = None,
    annual_fee_late: bool = False,
) -> dict[str, Any]:
    eval_iso = _req_strict_iso_date(evaluation_date, "evaluation_date")
    notice_iso: str | None = (
        _req_strict_iso_date(decision_notice_date, "decision_notice_date")
        if decision_notice_date is not None
        else None
    )

    if applicant_role not in APPLICANT_ROLES:
        raise ValueError(f"applicant_role must be one of {APPLICANT_ROLES}.")
    if majority_business_regulator not in REGULATORS:
        raise ValueError(f"majority_business_regulator must be one of {REGULATORS}.")
    if pi_frontline_regulator not in REGULATORS:
        raise ValueError(f"pi_frontline_regulator must be one of {REGULATORS}.")
    if activity_conduct not in ACTIVITY_CONDUCTS:
        raise ValueError(f"activity_conduct must be one of {ACTIVITY_CONDUCTS}.")
    if statutory_exemption not in STATUTORY_EXEMPTIONS:
        raise ValueError(f"statutory_exemption must be one of {STATUTORY_EXEMPTIONS}.")
    if cpd_registration_quarter not in CPD_QUARTERS:
        raise ValueError(f"cpd_registration_quarter must be one of {CPD_QUARTERS}.")
    if disciplinary_basis not in DISCIPLINARY_BASES:
        raise ValueError(f"disciplinary_basis must be one of {DISCIPLINARY_BASES}.")

    if is_individual is None:
        is_individual = applicant_role != "principal_intermediary"

    for bname, bval in (
        ("type_a_hkma", type_a_hkma),
        ("type_a_ia", type_a_ia),
        ("type_a_sfc", type_a_sfc),
        ("type_b_hkma", type_b_hkma),
        ("type_b_ia", type_b_ia),
        ("type_b_sfc", type_b_sfc),
        ("is_individual", is_individual),
        ("is_licensed_insurance_agency", is_licensed_insurance_agency),
        ("attached_to_active_pi", attached_to_active_pi),
        ("industry_qual_revoked_within_1y", industry_qual_revoked_within_1y),
        ("industry_qual_suspended", industry_qual_suspended),
        ("mpf_reg_or_ro_revoked_within_1y", mpf_reg_or_ro_revoked_within_1y),
        ("mpf_disqualified", mpf_disqualified),
        ("exam_passed_within_1y", exam_passed_within_1y),
        ("prior_si_revoked_within_3y", prior_si_revoked_within_3y),
        ("prior_revocation_under_s34zp_cpd", prior_revocation_under_s34zp_cpd),
        ("ro_has_sufficient_authority_and_resources", ro_has_sufficient_authority_and_resources),
        ("registration_or_attachment_suspended", registration_or_attachment_suspended),
        ("acting_as_employee_agent_or_rep", acting_as_employee_agent_or_rep),
        ("evaluate_cpd", evaluate_cpd),
        ("frontline_regulator_investigated_s34zu", frontline_regulator_investigated_s34zu),
        ("s34zz_notice_and_representation_given", s34zz_notice_and_representation_given),
        ("annual_fee_late", annual_fee_late),
    ):
        if not isinstance(bval, bool):
            raise ValueError(f"{bname} must be a boolean.")

    for iname, ival, lo, hi in (
        ("approved_ro_count", approved_ro_count, 0, MAX_RO_COUNT),
        ("continuing_offence_days", continuing_offence_days, 0, MAX_CONTINUING_DAYS),
        ("cpd_core_hours_tenths", cpd_core_hours_tenths, 0, MAX_CPD_HOURS_TENTHS),
        ("cpd_non_core_hours_tenths", cpd_non_core_hours_tenths, 0, MAX_CPD_HOURS_TENTHS),
        (
            "cpd_prior_year_remedial_core_tenths",
            cpd_prior_year_remedial_core_tenths,
            0,
            MAX_CPD_HOURS_TENTHS,
        ),
        (
            "cpd_prior_year_remedial_non_core_tenths",
            cpd_prior_year_remedial_non_core_tenths,
            0,
            MAX_CPD_HOURS_TENTHS,
        ),
        (
            "profit_gained_or_loss_avoided_cents",
            profit_gained_or_loss_avoided_cents,
            0,
            MAX_AMOUNT_CENTS,
        ),
        ("proposed_pecuniary_penalty_cents", proposed_pecuniary_penalty_cents, 0, MAX_AMOUNT_CENTS),
    ):
        if isinstance(ival, bool) or not isinstance(ival, int) or not (lo <= ival <= hi):
            raise ValueError(f"{iname} must be an integer between {lo} and {hi}.")

    # Cross-field domain invariants (strict parity with Lean CLI)
    if is_individual and applicant_role == "principal_intermediary":
        raise ValueError(
            "A principal_intermediary must be a body corporate (is_individual=false); "
            "natural persons cannot be Type A regulatees under Cap. 485 s. 34E."
        )
    if is_individual and (type_a_hkma or type_a_ia or type_a_sfc):
        raise ValueError(
            "Natural persons (is_individual=true) cannot hold Type A regulatee qualifications under Cap. 485 s. 34E."
        )
    if notice_iso is not None:
        if notice_iso < PART_IVA_CUTOFF:
            raise ValueError(
                f"decision_notice_date must be on or after Part IVA commencement ({PART_IVA_CUTOFF})."
            )
        if notice_iso > eval_iso:
            raise ValueError(
                "decision_notice_date cannot be after evaluation_date."
            )
    if majority_business_regulator != "none":
        if applicant_role != "principal_intermediary":
            raise ValueError(
                "majority_business_regulator is valid only when applicant_role is principal_intermediary."
            )
        if (
            (majority_business_regulator == "hkma" and not type_a_hkma)
            or (majority_business_regulator == "ia" and not type_a_ia)
            or (majority_business_regulator == "sfc" and not type_a_sfc)
        ):
            raise ValueError(
                "majority_business_regulator must correspond to a held type_a_* qualification."
            )
    if applicant_role == "principal_intermediary" and pi_frontline_regulator != "none":
        raise ValueError(
            "pi_frontline_regulator applies only to subsidiary_intermediary or responsible_officer."
        )
    if prior_revocation_under_s34zp_cpd and not prior_si_revoked_within_3y:
        raise ValueError(
            "prior_revocation_under_s34zp_cpd requires prior_si_revoked_within_3y to be true."
        )
    if cpd_prior_year_remedial_core_tenths > cpd_core_hours_tenths:
        raise ValueError(
            "cpd_prior_year_remedial_core_tenths cannot exceed cpd_core_hours_tenths."
        )
    if cpd_prior_year_remedial_non_core_tenths > cpd_non_core_hours_tenths:
        raise ValueError(
            "cpd_prior_year_remedial_non_core_tenths cannot exceed cpd_non_core_hours_tenths."
        )

    # 1. Effective-date regime routing
    part_iva_active = eval_iso >= PART_IVA_CUTOFF
    fees_active = eval_iso >= FEES_CUTOFF
    if not part_iva_active:
        regime_phase = "pre_part_iva"
        ia_regulatory_phase = "legacy_oci_sro"
    elif eval_iso < IA_INSURER_CUTOFF:
        regime_phase = "part_iva_legacy_oci_sro"
        ia_regulatory_phase = "legacy_oci_sro"
    elif eval_iso < FEES_CUTOFF:
        regime_phase = "part_iva_ia_insurer_nil_fees"
        ia_regulatory_phase = "ia_insurer_sro_intermediary"
    elif eval_iso < IA_INTERMEDIARY_CUTOFF:
        regime_phase = "part_iva_ia_insurer_fees_active"
        ia_regulatory_phase = "ia_insurer_sro_intermediary"
    elif eval_iso < CPD_V2_CUTOFF:
        regime_phase = "part_iva_ia_direct_cpd_v1"
        ia_regulatory_phase = "ia_direct_licensing"
    else:
        regime_phase = "part_iva_ia_direct_cpd_v2"
        ia_regulatory_phase = "ia_direct_licensing"

    # 2. Frontline regulator assignment (ss. 34Z, 34ZA, 34ZB) & Registration gates (ss. 34T-34W)
    has_type_a = type_a_hkma or type_a_ia or type_a_sfc
    has_type_b = type_b_hkma or type_b_ia or type_b_sfc

    if not part_iva_active:
        assigned_fr = "none"
        fr_basis = "not_applicable_pre_part_iva"
    elif applicant_role == "principal_intermediary":
        assigned_fr, fr_basis = _assign_pi_frontline_regulator(
            type_a_hkma=type_a_hkma,
            type_a_ia=type_a_ia,
            type_a_sfc=type_a_sfc,
            majority_business_regulator=majority_business_regulator,
        )
    elif applicant_role == "subsidiary_intermediary":
        if attached_to_active_pi and pi_frontline_regulator != "none":
            assigned_fr = pi_frontline_regulator
            fr_basis = "s34za_1_inherits_pi_frontline_regulator"
        else:
            assigned_fr = "none"
            fr_basis = "none"
    elif applicant_role == "responsible_officer":
        if attached_to_active_pi and pi_frontline_regulator != "none":
            assigned_fr = pi_frontline_regulator
            fr_basis = "s34zb_1_inherits_pi_frontline_regulator"
        else:
            assigned_fr = "none"
            fr_basis = "none"
    else:
        assigned_fr = "none"
        fr_basis = "none"

    si_matches_pi_fr = (
        attached_to_active_pi
        and pi_frontline_regulator != "none"
        and _has_type_b_for_regulator(
            pi_frontline_regulator,
            type_b_hkma=type_b_hkma,
            type_b_ia=type_b_ia,
            type_b_sfc=type_b_sfc,
        )
    )

    si_exam_exempt_s34u5 = prior_si_revoked_within_3y and not prior_revocation_under_s34zp_cpd
    si_exam_gate_ok = (not is_individual) or exam_passed_within_1y or si_exam_exempt_s34u5

    reasons: list[str] = []
    if not part_iva_active:
        registration_eligible = False
    elif applicant_role == "principal_intermediary":
        if is_licensed_insurance_agency and not has_type_a:
            reasons.append("cap485_s34e_insurance_agency_is_type_b_not_type_a")
        if not has_type_a:
            reasons.append("s34t_missing_type_a_regulatee_qualification")
        if industry_qual_revoked_within_1y:
            reasons.append("s34t_type_a_revoked_within_1y")
        if industry_qual_suspended:
            reasons.append("s34t_type_a_suspended")
        if mpf_reg_or_ro_revoked_within_1y:
            reasons.append("s34t_mpf_registration_revoked_within_1y")
        if mpf_disqualified:
            reasons.append("s34t_mpf_disqualified")
        if approved_ro_count < MIN_ROS_PER_PI:
            reasons.append("s34t_missing_responsible_officer_min_1")
        registration_eligible = len(reasons) == 0
    elif applicant_role == "subsidiary_intermediary":
        if has_type_a:
            reasons.append("s34u_applicant_cannot_be_type_a_regulatee")
        if not has_type_b:
            reasons.append("s34u_missing_type_b_regulatee_qualification")
        if industry_qual_revoked_within_1y:
            reasons.append("s34u_type_b_revoked_within_1y")
        if industry_qual_suspended:
            reasons.append("s34u_type_b_suspended")
        if mpf_reg_or_ro_revoked_within_1y:
            reasons.append("s34u_mpf_registration_revoked_within_1y")
        if mpf_disqualified:
            reasons.append("s34u_mpf_disqualified")
        if not si_exam_gate_ok:
            if prior_si_revoked_within_3y and prior_revocation_under_s34zp_cpd:
                reasons.append("s34u_exam_required_cpd_revocation_forfeited_exemption")
            else:
                reasons.append("s34u_missing_qualifying_exam_within_1y")
        if not attached_to_active_pi:
            reasons.append("s34u_not_attached_to_active_pi")
        elif not si_matches_pi_fr:
            reasons.append("s34v_type_b_mismatch_with_pi_frontline_regulator")
        registration_eligible = len(reasons) == 0
    elif applicant_role == "responsible_officer":
        if not is_individual:
            reasons.append("s34w_ro_must_be_individual")
        if has_type_a:
            reasons.append("s34w_applicant_cannot_be_type_a_regulatee")
        if not attached_to_active_pi:
            reasons.append("s34w_not_attached_si_of_pi")
        if registration_or_attachment_suspended:
            reasons.append("s34w_si_registration_or_attachment_suspended")
        if attached_to_active_pi and not si_matches_pi_fr:
            reasons.append("s34w_type_b_mismatch_with_pi_frontline_regulator")
        if industry_qual_revoked_within_1y or industry_qual_suspended:
            reasons.append("s34w_industry_qual_not_in_good_standing")
        if not ro_has_sufficient_authority_and_resources:
            reasons.append("s34w_insufficient_authority_resources_or_support")
        if mpf_reg_or_ro_revoked_within_1y:
            reasons.append("s34w_ro_approval_revoked_within_1y")
        if mpf_disqualified:
            reasons.append("s34w_ro_disqualified")
        registration_eligible = len(reasons) == 0
    else:
        registration_eligible = False

    # 3. Prohibitions (s. 34L), Exemptions (s. 34F(2), s. 34M), Criminal Penalties (s. 34N)
    # Under s. 34M(1)(b)/(2)(b), an active attached SI is exempt from s. 34L even if they fail RO-only s. 34W gates.
    ro_underlying_attached_si_ok = (
        is_individual
        and (not has_type_a)
        and has_type_b
        and attached_to_active_pi
        and si_matches_pi_fr
        and (not industry_qual_revoked_within_1y)
        and (not industry_qual_suspended)
    )
    if applicant_role == "principal_intermediary":
        active_intermediary_exempt = registration_eligible and not registration_or_attachment_suspended
        title_intermediary_exempt = registration_eligible
    elif applicant_role == "subsidiary_intermediary":
        active_intermediary_exempt = (
            registration_eligible
            and attached_to_active_pi
            and not registration_or_attachment_suspended
        )
        title_intermediary_exempt = registration_eligible
    elif applicant_role == "responsible_officer":
        active_intermediary_exempt = (
            ro_underlying_attached_si_ok and not registration_or_attachment_suspended
        )
        title_intermediary_exempt = ro_underlying_attached_si_ok
    else:
        active_intermediary_exempt = False
        title_intermediary_exempt = False

    if (not part_iva_active) or activity_conduct == "none":
        s34l_breach = False
        s34m_exemption_applied = "not_applicable"
        s34n_offence_provision = "none"
        s34n_ind_fine = 0
        s34n_ind_jail_m = 0
        s34n_ind_daily = 0
        s34n_sum_fine = 0
        s34n_sum_jail_m = 0
        s34n_sum_daily = 0
    elif activity_conduct == "restricted_title_only":
        if title_intermediary_exempt:
            s34l_breach = False
            s34m_exemption_applied = "s34m_2_registered_intermediary_title"
            s34n_offence_provision = "none"
            s34n_ind_fine = 0
            s34n_ind_jail_m = 0
            s34n_ind_daily = 0
            s34n_sum_fine = 0
            s34n_sum_jail_m = 0
            s34n_sum_daily = 0
        else:
            s34l_breach = True
            s34m_exemption_applied = "none"
            s34n_offence_provision = "s34n_4_restricted_title"
            s34n_ind_fine = 0
            s34n_ind_jail_m = 0
            s34n_ind_daily = 0
            s34n_sum_fine = S34N_TITLE_FINE
            s34n_sum_jail_m = 0
            s34n_sum_daily = S34N_TITLE_DAILY
            reasons.append("s34l3_unauthorized_restricted_title")
    else:
        broad_exempt = statutory_exemption in (
            "trustee_employer_service_provider_statutory_duty",
            "mpfa_statutory_function",
            "sfc_s105_authorized_ad",
        )
        advice_only_exempt = activity_conduct == "regulated_advice_only" and statutory_exemption in (
            "solicitor_counsel_cpa_trust_company_wholly_incidental",
            "public_media_or_broadcast",
            "intra_group_wholly_owned_company",
        )
        if active_intermediary_exempt:
            s34l_breach = False
            s34m_exemption_applied = "s34m_1_active_registered_intermediary"
            s34n_offence_provision = "none"
            s34n_ind_fine = 0
            s34n_ind_jail_m = 0
            s34n_ind_daily = 0
            s34n_sum_fine = 0
            s34n_sum_jail_m = 0
            s34n_sum_daily = 0
        elif broad_exempt:
            s34l_breach = False
            s34m_exemption_applied = (
                "s34f_2_sfc_s105_authorized_ad"
                if statutory_exemption == "sfc_s105_authorized_ad"
                else f"s34m_3_{statutory_exemption}"
            )
            s34n_offence_provision = "none"
            s34n_ind_fine = 0
            s34n_ind_jail_m = 0
            s34n_ind_daily = 0
            s34n_sum_fine = 0
            s34n_sum_jail_m = 0
            s34n_sum_daily = 0
        elif advice_only_exempt:
            s34l_breach = False
            s34m_exemption_applied = f"s34m_4_to_6_{statutory_exemption}"
            s34n_offence_provision = "none"
            s34n_ind_fine = 0
            s34n_ind_jail_m = 0
            s34n_ind_daily = 0
            s34n_sum_fine = 0
            s34n_sum_jail_m = 0
            s34n_sum_daily = 0
        else:
            s34l_breach = True
            s34m_exemption_applied = "none"
            if acting_as_employee_agent_or_rep:
                s34n_offence_provision = "s34n_3_employee_agent_or_rep"
                s34n_ind_fine = S34N_EMP_IND_FINE
                s34n_ind_jail_m = S34N_EMP_IND_JAIL_M
                s34n_ind_daily = S34N_EMP_IND_DAILY
                s34n_sum_fine = S34N_EMP_SUM_FINE
                s34n_sum_jail_m = S34N_EMP_SUM_JAIL_M
                s34n_sum_daily = S34N_EMP_SUM_DAILY
            else:
                s34n_offence_provision = "s34n_2_general_prohibition"
                s34n_ind_fine = S34N_GEN_IND_FINE
                s34n_ind_jail_m = S34N_GEN_IND_JAIL_M
                s34n_ind_daily = S34N_GEN_IND_DAILY
                s34n_sum_fine = S34N_GEN_SUM_FINE
                s34n_sum_jail_m = S34N_GEN_SUM_JAIL_M
                s34n_sum_daily = S34N_GEN_SUM_DAILY
            reasons.append("s34l_prohibited_unregistered_or_suspended_regulated_activity")

    s34n_ind_total_monetary = s34n_ind_fine + continuing_offence_days * s34n_ind_daily
    s34n_sum_total_monetary = s34n_sum_fine + continuing_offence_days * s34n_sum_daily

    # 4. Annual CPD & Annual Return (s. 34ZO, s. 34ZP & MPFA Guidelines VI.4 non-statutory pin)
    eval_year = int(eval_iso[:4])
    cpd_regime, raw_req_total, raw_req_core = _required_vi4_cpd_tenths(eval_iso, cpd_registration_quarter)
    cpd_applicable = (
        evaluate_cpd
        and part_iva_active
        and eval_iso >= CPD_V1_CUTOFF
        and is_individual
        and applicant_role in ("subsidiary_intermediary", "responsible_officer")
    )
    cpd_qualifying_core_tenths = cpd_core_hours_tenths - cpd_prior_year_remedial_core_tenths
    cpd_qualifying_non_core_tenths = cpd_non_core_hours_tenths - cpd_prior_year_remedial_non_core_tenths
    cpd_qualifying_total_tenths = cpd_qualifying_core_tenths + cpd_qualifying_non_core_tenths

    if cpd_applicable:
        cpd_required_total_tenths = raw_req_total
        cpd_required_core_tenths = raw_req_core
        cpd_total_shortfall_tenths = max(0, cpd_required_total_tenths - cpd_qualifying_total_tenths)
        cpd_core_shortfall_tenths = max(0, cpd_required_core_tenths - cpd_qualifying_core_tenths)
        cpd_compliant = cpd_total_shortfall_tenths == 0 and cpd_core_shortfall_tenths == 0
        cpd_completion_deadline: str | None = f"{eval_year:04d}-12-31"
        cpd_annual_return_deadline: str | None = (
            f"{eval_year + 1:04d}-{VI4_REPORTING_MONTH:02d}-{VI4_REPORTING_DAY:02d}"
        )
        if cpd_total_shortfall_tenths > 0:
            reasons.append("vi4_cpd_total_hours_shortfall")
        if cpd_core_shortfall_tenths > 0:
            reasons.append("vi4_cpd_core_hours_shortfall")
    else:
        cpd_required_total_tenths = 0
        cpd_required_core_tenths = 0
        cpd_total_shortfall_tenths = 0
        cpd_core_shortfall_tenths = 0
        cpd_compliant = True
        cpd_completion_deadline = None
        cpd_annual_return_deadline = None

    # 5. Disciplinary Sanctions & s. 34ZW(6) Pecuniary Penalty Ceiling
    three_times_profit_loss_cents = S34ZW_PROFIT_LOSS_MULTIPLIER * profit_gained_or_loss_avoided_cents
    if not part_iva_active:
        s34zw_penalty_ceiling_cents = 0
        s34zw_binding_limb = "not_applicable_pre_part_iva"
        s34zw_pecuniary_penalty_empowered = False
        s34zw_procedural_prerequisites_met = True
        proposed_penalty_within_ceiling = True
        proposed_penalty_excess_cents = 0
    else:
        s34zw_penalty_ceiling_cents = max(S34ZW_FIXED_CEILING_CENTS, three_times_profit_loss_cents)
        s34zw_binding_limb = (
            "three_times_profit_or_loss_avoided"
            if three_times_profit_loss_cents > S34ZW_FIXED_CEILING_CENTS
            else "fixed_10m_hkd"
        )
        if disciplinary_basis == "performance_requirement_breach":
            s34zw_pecuniary_penalty_empowered = True
            s34zw_procedural_prerequisites_met = (
                frontline_regulator_investigated_s34zu and s34zz_notice_and_representation_given
            )
            if not frontline_regulator_investigated_s34zu:
                reasons.append("s34zw7_missing_frontline_regulator_s34zu_investigation")
            if not s34zz_notice_and_representation_given:
                reasons.append("s34zw7_missing_s34zz_notice_and_representations")
            proposed_penalty_within_ceiling = (
                proposed_pecuniary_penalty_cents <= s34zw_penalty_ceiling_cents
            )
            proposed_penalty_excess_cents = max(
                0, proposed_pecuniary_penalty_cents - s34zw_penalty_ceiling_cents
            )
            if not proposed_penalty_within_ceiling:
                reasons.append("s34zw6_penalty_exceeds_statutory_ceiling")
        elif disciplinary_basis == "criminal_conviction_under_cap485":
            s34zw_pecuniary_penalty_empowered = False
            s34zw_procedural_prerequisites_met = s34zz_notice_and_representation_given
            if not s34zz_notice_and_representation_given:
                reasons.append("s34zz_missing_notice_and_representations")
            proposed_penalty_within_ceiling = proposed_pecuniary_penalty_cents == 0
            proposed_penalty_excess_cents = proposed_pecuniary_penalty_cents
            if proposed_pecuniary_penalty_cents > 0:
                reasons.append("s34zw2_pecuniary_penalty_not_empowered_on_conviction")
        else:
            s34zw_pecuniary_penalty_empowered = False
            s34zw_procedural_prerequisites_met = True
            proposed_penalty_within_ceiling = (
                proposed_pecuniary_penalty_cents <= s34zw_penalty_ceiling_cents
            )
            proposed_penalty_excess_cents = max(
                0, proposed_pecuniary_penalty_cents - s34zw_penalty_ceiling_cents
            )
            if not proposed_penalty_within_ceiling:
                reasons.append("s34zw6_penalty_exceeds_statutory_ceiling")

    # 6. Cap. 485C Sch. 1 Statutory Fees (eff. 2018-01-01) & s. 34ZN(2) 10% late additional fee
    if (not fees_active) or applicant_role == "unregistered_person":
        application_fee_cents = 0
        attachment_fee_cents = 0
        annual_fee_cents = 0
    elif applicant_role == "principal_intermediary":
        application_fee_cents = PI_APP_FEE_CENTS
        attachment_fee_cents = 0
        annual_fee_cents = PI_ANNUAL_FEE_CENTS
    elif applicant_role == "subsidiary_intermediary":
        application_fee_cents = SI_APP_FEE_CENTS
        attachment_fee_cents = SI_ATTACH_FEE_CENTS
        annual_fee_cents = SI_ANNUAL_FEE_CENTS
    else:
        application_fee_cents = RO_APP_FEE_CENTS
        attachment_fee_cents = 0
        annual_fee_cents = SI_ANNUAL_FEE_CENTS

    annual_fee_late_surcharge_cents = (
        (annual_fee_cents * ANNUAL_FEE_LATE_SURCHARGE_BPS) // 10000
        if (annual_fee_late and annual_fee_cents > 0)
        else 0
    )
    total_annual_fee_payable_cents = annual_fee_cents + annual_fee_late_surcharge_cents
    if annual_fee_late and annual_fee_cents > 0:
        reasons.append("s34zn_annual_fee_overdue_10pct_surcharge")

    # 7. Enacted Appeal Window (Cap. 485 s. 35(1), Sch. 6 items 15-16; Cap. 485A s. 204)
    appeal_deadline_date: str | None = (
        _add_months_clamped(notice_iso, ENACTED_APPEAL_MONTHS)
        if (notice_iso is not None and part_iva_active)
        else None
    )

    overall_compliant = len(reasons) == 0

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "evaluation_date": eval_iso,
        "part_iva_active": part_iva_active,
        "regime_phase": regime_phase,
        "ia_regulatory_phase": ia_regulatory_phase,
        "fees_regime_active": fees_active,
        "applicant_role": applicant_role,
        "is_individual": is_individual,
        "is_licensed_insurance_agency": is_licensed_insurance_agency,
        "assigned_frontline_regulator": assigned_fr,
        "frontline_regulator_basis": fr_basis,
        "registration_eligible": registration_eligible,
        "si_exam_exempt_s34u5": si_exam_exempt_s34u5,
        "si_exam_gate_ok": si_exam_gate_ok,
        "min_responsible_officers_per_pi": MIN_ROS_PER_PI,
        "disciplinary_revocation_lookback_years": DISCIPLINARY_LOOKBACK_YEARS,
        "si_exam_validity_years": SI_EXAM_VALIDITY_YEARS,
        "si_prior_registration_exam_exemption_years": SI_PRIOR_REG_EXEMPTION_YEARS,
        "pi_without_ro_revocation_grace_days": PI_WITHOUT_RO_GRACE_DAYS,
        "si_unattached_revocation_grace_days": SI_UNATTACHED_GRACE_DAYS,
        "activity_conduct": activity_conduct,
        "statutory_exemption": statutory_exemption,
        "s34l_breach": s34l_breach,
        "s34m_exemption_applied": s34m_exemption_applied,
        "s34n_offence_provision": s34n_offence_provision,
        "continuing_offence_days": continuing_offence_days,
        "s34n_indictment_max_fine_cents": s34n_ind_fine,
        "s34n_indictment_max_imprisonment_months": s34n_ind_jail_m,
        "s34n_indictment_daily_fine_cents": s34n_ind_daily,
        "s34n_indictment_total_monetary_cents": s34n_ind_total_monetary,
        "s34n_summary_max_fine_cents": s34n_sum_fine,
        "s34n_summary_max_imprisonment_months": s34n_sum_jail_m,
        "s34n_summary_daily_fine_cents": s34n_sum_daily,
        "s34n_summary_total_monetary_cents": s34n_sum_total_monetary,
        "cpd_applicable": cpd_applicable,
        "cpd_regime": cpd_regime,
        "cpd_registration_quarter": cpd_registration_quarter,
        "cpd_required_total_tenths": cpd_required_total_tenths,
        "cpd_required_core_tenths": cpd_required_core_tenths,
        "cpd_qualifying_core_tenths": cpd_qualifying_core_tenths,
        "cpd_qualifying_non_core_tenths": cpd_qualifying_non_core_tenths,
        "cpd_qualifying_total_tenths": cpd_qualifying_total_tenths,
        "cpd_total_shortfall_tenths": cpd_total_shortfall_tenths,
        "cpd_core_shortfall_tenths": cpd_core_shortfall_tenths,
        "cpd_compliant": cpd_compliant,
        "cpd_completion_deadline": cpd_completion_deadline,
        "cpd_annual_return_deadline": cpd_annual_return_deadline,
        "cpd_record_retention_years": VI4_RECORD_RETENTION_YEARS,
        "s34zp_remedial_notice_min_days": S34ZP_NOTICE_MIN_DAYS,
        "s34zp_post_suspension_revocation_days": S34ZP_POST_SUSP_REVOCATION_DAYS,
        "annual_return_due_months": ANNUAL_RETURN_DUE_MONTHS,
        "annual_fee_due_months": ANNUAL_FEE_DUE_MONTHS,
        "annual_suspension_overdue_months": SUSPENSION_OVERDUE_MONTHS,
        "annual_suspension_prior_notice_working_days": SUSPENSION_PRIOR_NOTICE_WD,
        "annual_post_suspension_revocation_days": ANNUAL_POST_SUSP_REVOCATION_DAYS,
        "disciplinary_basis": disciplinary_basis,
        "profit_gained_or_loss_avoided_cents": profit_gained_or_loss_avoided_cents,
        "three_times_profit_loss_cents": three_times_profit_loss_cents,
        "s34zw_penalty_ceiling_cents": s34zw_penalty_ceiling_cents,
        "s34zw_binding_limb": s34zw_binding_limb,
        "s34zw_pecuniary_penalty_empowered": s34zw_pecuniary_penalty_empowered,
        "s34zw_procedural_prerequisites_met": s34zw_procedural_prerequisites_met,
        "proposed_pecuniary_penalty_cents": proposed_pecuniary_penalty_cents,
        "proposed_penalty_within_ceiling": proposed_penalty_within_ceiling,
        "proposed_penalty_excess_cents": proposed_penalty_excess_cents,
        "application_fee_cents": application_fee_cents,
        "attachment_fee_cents": attachment_fee_cents,
        "annual_fee_cents": annual_fee_cents,
        "annual_fee_late_surcharge_cents": annual_fee_late_surcharge_cents,
        "total_annual_fee_payable_cents": total_annual_fee_payable_cents,
        "decision_notice_date": notice_iso,
        "enacted_appeal_window_months": ENACTED_APPEAL_MONTHS,
        "appeal_deadline_date": appeal_deadline_date,
        "unenacted_2026_bill_appeal_days": UNENACTED_2026_BILL_APPEAL_DAYS,
        "overall_compliant": overall_compliant,
        "non_compliance_reasons": reasons,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(STATUTE_FACT_FILE), fact_pin_for(CPD_FACT_FILE)],
        "scope_note": (
            "Cap. 485 Part IVA (eff. 2012-11-01) registration, frontline regulator assignment (ss. 34Z-34ZB), "
            "prohibitions/offences (ss. 34L-34N), s. 34ZW(6) max(HK$10M, 3x) ceiling, Cap. 485C Sch. 1 fees "
            "(eff. 2018-01-01), and Cap. 485A s. 204 2-month appeal window (Nov 2026 Bill 21-day proposal unenacted) "
            "are statutory; Guidelines VI.4 CPD hours (10h/2h v1 vs 15h/4h v2 eff. 2024-01-01) are non-statutory MPFA guidelines."
        ),
    }


def handle_cap485_mpfa_intermediary(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if extra:
        raise ValueError(f"Unsupported argument(s): {', '.join(extra)}")
    for key, val in arguments.items():
        if val is None:
            raise ValueError(f"Field '{key}' must not be null.")

    eval_iso = _req_strict_iso_date(arguments.get("evaluation_date"), "evaluation_date")
    applicant_role = req_enum(arguments, "applicant_role", APPLICANT_ROLES)
    type_a_hkma = req_bool(arguments, "type_a_hkma", default=False)
    type_a_ia = req_bool(arguments, "type_a_ia", default=False)
    type_a_sfc = req_bool(arguments, "type_a_sfc", default=False)
    maj_reg = req_enum(arguments, "majority_business_regulator", REGULATORS, default="none")
    type_b_hkma = req_bool(arguments, "type_b_hkma", default=False)
    type_b_ia = req_bool(arguments, "type_b_ia", default=False)
    type_b_sfc = req_bool(arguments, "type_b_sfc", default=False)
    default_is_ind = applicant_role != "principal_intermediary"
    is_ind = req_bool(arguments, "is_individual", default=default_is_ind)
    is_ins_agency = req_bool(arguments, "is_licensed_insurance_agency", default=False)
    ro_count = req_int(arguments, "approved_ro_count", default=0, min_val=0, max_val=MAX_RO_COUNT)
    attached = req_bool(arguments, "attached_to_active_pi", default=False)
    pi_fr = req_enum(arguments, "pi_frontline_regulator", REGULATORS, default="none")
    qual_rev = req_bool(arguments, "industry_qual_revoked_within_1y", default=False)
    qual_susp = req_bool(arguments, "industry_qual_suspended", default=False)
    mpf_rev = req_bool(arguments, "mpf_reg_or_ro_revoked_within_1y", default=False)
    mpf_disq = req_bool(arguments, "mpf_disqualified", default=False)
    exam_ok = req_bool(arguments, "exam_passed_within_1y", default=False)
    prior_3y = req_bool(arguments, "prior_si_revoked_within_3y", default=False)
    prior_cpd = req_bool(arguments, "prior_revocation_under_s34zp_cpd", default=False)
    ro_auth = req_bool(arguments, "ro_has_sufficient_authority_and_resources", default=False)
    reg_susp = req_bool(arguments, "registration_or_attachment_suspended", default=False)
    conduct = req_enum(arguments, "activity_conduct", ACTIVITY_CONDUCTS, default="none")
    exemption = req_enum(arguments, "statutory_exemption", STATUTORY_EXEMPTIONS, default="none")
    emp_rep = req_bool(arguments, "acting_as_employee_agent_or_rep", default=False)
    cont_days = req_int(arguments, "continuing_offence_days", default=0, min_val=0, max_val=MAX_CONTINUING_DAYS)
    eval_cpd = req_bool(arguments, "evaluate_cpd", default=False)
    cpd_qtr = req_enum(arguments, "cpd_registration_quarter", CPD_QUARTERS, default="existing_or_q1")
    cpd_core = req_int(arguments, "cpd_core_hours_tenths", default=0, min_val=0, max_val=MAX_CPD_HOURS_TENTHS)
    cpd_non_core = req_int(
        arguments, "cpd_non_core_hours_tenths", default=0, min_val=0, max_val=MAX_CPD_HOURS_TENTHS
    )
    cpd_rem_core = req_int(
        arguments,
        "cpd_prior_year_remedial_core_tenths",
        default=0,
        min_val=0,
        max_val=MAX_CPD_HOURS_TENTHS,
    )
    cpd_rem_non_core = req_int(
        arguments,
        "cpd_prior_year_remedial_non_core_tenths",
        default=0,
        min_val=0,
        max_val=MAX_CPD_HOURS_TENTHS,
    )
    disc_basis = req_enum(arguments, "disciplinary_basis", DISCIPLINARY_BASES, default="none")
    profit_loss = req_int(
        arguments, "profit_gained_or_loss_avoided_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    proposed_pen = req_int(
        arguments, "proposed_pecuniary_penalty_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    fr_inv = req_bool(arguments, "frontline_regulator_investigated_s34zu", default=True)
    s34zz_ok = req_bool(arguments, "s34zz_notice_and_representation_given", default=True)
    if "decision_notice_date" in arguments:
        notice_iso: str | None = _req_strict_iso_date(arguments["decision_notice_date"], "decision_notice_date")
    else:
        notice_iso = None
    fee_late = req_bool(arguments, "annual_fee_late", default=False)

    return eval_cap485_mpfa_intermediary(
        evaluation_date=eval_iso,
        applicant_role=applicant_role,
        type_a_hkma=type_a_hkma,
        type_a_ia=type_a_ia,
        type_a_sfc=type_a_sfc,
        majority_business_regulator=maj_reg,
        type_b_hkma=type_b_hkma,
        type_b_ia=type_b_ia,
        type_b_sfc=type_b_sfc,
        is_individual=is_ind,
        is_licensed_insurance_agency=is_ins_agency,
        approved_ro_count=ro_count,
        attached_to_active_pi=attached,
        pi_frontline_regulator=pi_fr,
        industry_qual_revoked_within_1y=qual_rev,
        industry_qual_suspended=qual_susp,
        mpf_reg_or_ro_revoked_within_1y=mpf_rev,
        mpf_disqualified=mpf_disq,
        exam_passed_within_1y=exam_ok,
        prior_si_revoked_within_3y=prior_3y,
        prior_revocation_under_s34zp_cpd=prior_cpd,
        ro_has_sufficient_authority_and_resources=ro_auth,
        registration_or_attachment_suspended=reg_susp,
        activity_conduct=conduct,
        statutory_exemption=exemption,
        acting_as_employee_agent_or_rep=emp_rep,
        continuing_offence_days=cont_days,
        evaluate_cpd=eval_cpd,
        cpd_registration_quarter=cpd_qtr,
        cpd_core_hours_tenths=cpd_core,
        cpd_non_core_hours_tenths=cpd_non_core,
        cpd_prior_year_remedial_core_tenths=cpd_rem_core,
        cpd_prior_year_remedial_non_core_tenths=cpd_rem_non_core,
        disciplinary_basis=disc_basis,
        profit_gained_or_loss_avoided_cents=profit_loss,
        proposed_pecuniary_penalty_cents=proposed_pen,
        frontline_regulator_investigated_s34zu=fr_inv,
        s34zz_notice_and_representation_given=s34zz_ok,
        decision_notice_date=notice_iso,
        annual_fee_late=fee_late,
    )


HANDLERS: dict[str, Any] = {
    TOOL: handle_cap485_mpfa_intermediary,
}
