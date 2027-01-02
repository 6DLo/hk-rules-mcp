"""Clean-room Cap. 161 Medical Registration Ordinance, Special Registration & MCHK/HKAM CME evaluator.

Covers:
- Cap. 161 Medical Registration Ordinance ss. 7A(1)(b)(ii), 8(1)(ba), 14A, 14C-14F, 20A(2A)(d),
  20K-20O, 21, 25, 26, 28, Schedules 1, 1A & 1B, routed across all statutory effective-date cutoffs:
  * Ord. No. 15 of 2018 (eff. 2018-04-06): s. 14A Limited Registration extended from 1y to 3y;
    Inquiry Panels introduced.
  * Ord. No. 37 of 2021 (eff. 2021-10-29): ss. 14C-14F Special Registration (validity <= 3y) in
    Schedule 1B specified institutions (HA, DH, HKU, CUHK), s. 14C(10)(c) 5-year Limited
    Registration bridging route, and s. 8(1)(ba) 5-year post-specialist Special Registration
    pathway to Full Registration without Licensing Examination.
  * Ord. No. 18 of 2026 (eff. 2026-12-18): repeals non-HKPR disparity on s. 14C(10)(a) RMQ direct
    Special Registration while retaining HKPR under s. 7A(1)(b)(ii) / s. 14C(10)(b) (Bill Clause 11
    withdrawn at Committee Stage, CB(2)1718/2026(01)); adds HKUST to Schedule 1 / Schedule 1B
    specified local universities; renames Inquiry Panels to Medical Tribunal Panels (MTP) with
    s. 21(1)(iia)/(iib) practice conditions and immediate suspension powers; adds s. 26(1B)
    Secretary for Health appeal standing subject to Council finding of insufficiency for public
    protection; anchors s. 20A(2A)(d) Mandatory CME for practising certificate renewals
    (transitional waiver on enactment; mandatory rollout from 2028-01-01; first-time applicants exempt).
- Non-statutory MCHK & HKAM CME programme rules pinned separately (`facts/cap161_mchk_cme_programme.json`,
  `hk_regulator_nonstatutory`, Issue #142 `covered_until: "2027-12-31"` annual-review horizon guard):
  * MCHK non-specialist CME: 3-year cycle, 90 pts for 'CME-Certified', 30 pts/yr annual certificate
    benchmark, 20 pts/yr self-study cap, zero carry-forward.
  * HKAM Specialist CME/CPD (statutory hook Cap. 161 ss. 20K, 20L, 20N): 3-year cycle, 90 pts
    mandatory, max 75 passive pts/cycle, zero carry-forward; positive self-study points step down to
    `tier1_official_vectors` because constituent College self-study sub-caps are not parameterized.
- Cap. 161 s. 21 disciplinary powers (zero statutory monetary fine ceiling; no civil compensation
  power; s. 21(1)(iv) suspended execution max 36 months) & s. 26(3)/(3A) 1-month Court of Appeal
  window anchored on the later of s. 25(1)/(1A) order service and s. 21(4B) review determination,
  with High Court Registry Saturday/Sunday/general-holiday rollover (Cap. 4A O. 3 r. 4 & Cap. 1
  s. 71(1)(b)) and pinned 1823 holiday coverage guard.
- Cap. 161 s. 28 criminal offence ceilings (s. 28(1) title misuse Level 6 + 3y summary only;
  s. 28(2)(a) unlicensed practice Level 6 + 3y summary / 5y indictment; s. 28(2)(b) causing personal
  injury HK$200,000 + 3y summary / 7y indictment; s. 28(3) statutory exemptions).
"""

from __future__ import annotations

import calendar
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

PACK = "statutes"
TOOL_NAME = "hk_cap161_medical_registration_eval"
RULE_ID = "statutes.cap161.medical_registration_cpd_ethics"
FACT_FILE = "facts/cap161_medical_registration_cpd_ethics.json"
CME_FACT_FILE = "facts/cap161_mchk_cme_programme.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"
CME_SCHEDULE_LABEL = "MCHK/HKAM CME programme point schedule"

_FACTS = load_fact_json(FACT_FILE)
_CME_FACTS = load_fact_json(CME_FACT_FILE)

_CUTOFFS = _FACTS["cutoffs"]
CUTOFF_2018: str = str(_CUTOFFS["ord15_2018_limited_reg_3y"])
CUTOFF_2021: str = str(_CUTOFFS["ord37_2021_special_reg"])
CUTOFF_2026: str = str(_CUTOFFS["ord18_2026_governance_and_hkpr_repeal"])
CUTOFF_2028: str = str(_CUTOFFS["mandatory_cme_pc_renewal_rollout"])

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap161_ord15_2018_limited_reg_3y": CUTOFF_2018,
    "cap161_ord37_2021_special_reg": CUTOFF_2021,
    "cap161_ord18_2026_governance": CUTOFF_2026,
    "cap161_mandatory_cme_pc_renewal_2028": CUTOFF_2028,
}

_REG_LIMITS = _FACTS["registration_limits"]
LIMITED_REG_PRE_2018_MAX_YEARS: int = int(_REG_LIMITS["limited_reg_pre_2018_max_years"])
LIMITED_REG_POST_2018_MAX_YEARS: int = int(_REG_LIMITS["limited_reg_post_2018_max_years"])
SPECIAL_REG_MAX_VALIDITY_YEARS: int = int(_REG_LIMITS["special_reg_max_validity_years"])
LIMITED_REG_BRIDGE_MIN_MONTHS: int = int(_REG_LIMITS["limited_reg_bridge_min_months"])
SPECIAL_REG_POST_SPECIALIST_MIN_MONTHS: int = int(_REG_LIMITS["special_reg_post_specialist_min_months"])
MAX_SERVICE_MONTHS: int = int(_REG_LIMITS["max_service_months"])

SPECIFIED_INSTITUTIONS_SCH1B: frozenset[str] = frozenset(
    str(x) for x in _FACTS["specified_institutions_sch1b"]
)
SPECIFIED_INSTITUTIONS_SCH1B_ADDED_2026: frozenset[str] = frozenset(
    str(x) for x in _FACTS["specified_institutions_sch1b_added_2026"]
)

_DISC = _FACTS["disciplinary_s21_s26"]
S21_MONETARY_FINE_CEILING_CENTS: int = int(_DISC["s21_monetary_fine_ceiling_cents"])
S21_SUSPENDED_ORDER_MAX_MONTHS: int = int(_DISC["s21_suspended_order_max_months"])
S26_APPEAL_WINDOW_MONTHS: int = int(_DISC["s26_appeal_window_months"])
MAX_SUSPENSION_MONTHS: int = int(_DISC["max_suspension_months"])

_S28 = _FACTS["offences_s28"]
LEVEL6_FINE_CENTS: int = int(_S28["level6_fine_cents"])
S28_2_B_INJURY_SUMMARY_FINE_CENTS: int = int(_S28["s28_2_b_injury_summary_fine_cents"])
SUMMARY_MAX_IMPRISONMENT_MONTHS: int = int(_S28["summary_max_imprisonment_months"])
S28_2_A_INDICTMENT_MAX_IMPRISONMENT_MONTHS: int = int(_S28["s28_2_a_indictment_max_imprisonment_months"])
S28_2_B_INDICTMENT_MAX_IMPRISONMENT_MONTHS: int = int(_S28["s28_2_b_indictment_max_imprisonment_months"])
MAX_FINE_CENTS: int = int(_S28["max_fine_cents"])
MAX_IMPRISONMENT_MONTHS: int = int(_S28["max_imprisonment_months"])

CME_COVERAGE_KIND: str = str(_CME_FACTS["coverage_kind"])
CME_COVERED_UNTIL: str = str(_CME_FACTS["covered_until"])
CME_CYCLE_YEARS: int = int(_CME_FACTS["cycle_years"])
CME_CYCLE_MIN_POINTS: int = int(_CME_FACTS["cycle_min_points"])
MCHK_ANNUAL_CERT_MIN_POINTS: int = int(_CME_FACTS["mchk_non_specialist"]["annual_certificate_min_points"])
MCHK_ANNUAL_SELF_STUDY_CAP: int = int(_CME_FACTS["mchk_non_specialist"]["annual_self_study_cap_points"])
HKAM_CYCLE_PASSIVE_CAP: int = int(_CME_FACTS["hkam_specialist"]["cycle_passive_cap_points"])
CME_CARRY_FORWARD_ALLOWED: bool = bool(_CME_FACTS["carry_forward_allowed"])
MAX_CME_POINTS_PER_BUCKET: int = int(_CME_FACTS["max_points_per_bucket"])

FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
_ROLLOVER_MAX_DAYS = 366

MODES: tuple[str, ...] = (
    "special_registration_pathway",
    "cme_cycle_compliance",
    "disciplinary_and_appeal",
    "criminal_offence_s28",
)

APPLICANT_PATHWAYS: tuple[str, ...] = (
    "rmq_direct",
    "licensing_exam_assessment",
    "limited_reg_bridge",
    "limited_registration_only",
)

EMPLOYING_INSTITUTIONS: tuple[str, ...] = (
    "hospital_authority",
    "department_of_health",
    "hku",
    "cuhk",
    "hkust",
    "private_or_other_institution",
)

CME_TRACKS: tuple[str, ...] = (
    "non_specialist_mchk",
    "specialist_hkam",
)

PROPOSED_ORDER_KINDS: tuple[str, ...] = (
    "permanent_removal",
    "specified_period_removal",
    "reprimand",
    "suspended_order",
    "warning_letter",
    "health_committee_referral",
    "practice_conditions_order",
    "immediate_suspension_order",
    "no_s21_order_decision",
    "monetary_fine",
    "complainant_compensation",
)

APPELLANT_ROLES: tuple[str, ...] = (
    "registered_medical_practitioner",
    "secretary_for_health",
    "complainant_patient",
)

OFFENCE_KINDS: tuple[str, ...] = (
    "unlawful_use_of_title_s28_1",
    "unlicensed_practice_s28_2_a",
    "unlicensed_practice_personal_injury_s28_2_b",
)

CONVICTION_MODES: tuple[str, ...] = (
    "summary",
    "indictment",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "special_registration_pathway": frozenset(
        {
            "mode",
            "evaluation_date",
            "applicant_pathway",
            "employing_institution",
            "is_hk_permanent_resident",
            "holds_recognized_medical_qualification",
            "registered_in_qualifying_place",
            "holds_hkam_specialist_or_comparable",
            "hkam_cme_compliant",
            "limited_reg_full_time_months",
            "special_reg_post_specialist_months",
            "special_reg_pre_specialist_months",
            "satisfactory_and_competent_certified",
        }
    ),
    "cme_cycle_compliance": frozenset(
        {
            "mode",
            "evaluation_date",
            "cme_track",
            "is_first_time_pc_applicant",
            "year1_active_points",
            "year1_passive_points",
            "year1_self_study_points",
            "year2_active_points",
            "year2_passive_points",
            "year2_self_study_points",
            "year3_active_points",
            "year3_passive_points",
            "year3_self_study_points",
            "prior_cycle_excess_points",
        }
    ),
    "disciplinary_and_appeal": frozenset(
        {
            "mode",
            "order_date",
            "review_determination_date",
            "proposed_order_kind",
            "proposed_fine_cents",
            "suspension_period_months",
            "appellant_role",
            "council_considers_insufficient_for_public_protection",
            "appeal_filing_date",
        }
    ),
    "criminal_offence_s28": frozenset(
        {
            "mode",
            "offence_kind",
            "conviction_mode",
            "exempt_under_s28_3",
            "proposed_fine_cents",
            "proposed_imprisonment_months",
        }
    ),
}

_SPECIAL_REG_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.pre_2021_never_special_or_full_reg_eligible",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.limited_reg_validity_jumps_1y_to_3y_at_2018",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_specified_institution_never_special_reg_eligible",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkust_specified_institution_only_from_2026_12_18",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_hkpr_non_specialist_rmq_blocked_under_2021_allowed_from_2026",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s14c_10_b_retains_hkpr_after_2026",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.limited_reg_bridge_requires_60_months_and_specialist_cme",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.full_reg_s8_1_ba_requires_60_post_specialist_months_independent_of_pre_months",
)

_CME_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.cme_prior_cycle_excess_never_changes_countable_points",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.mchk_self_study_capped_at_20_per_year",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkam_passive_capped_at_75_per_cycle",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.cme_shortfall_conservation_and_monotonicity",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.non_specialist_pc_renewal_mandatory_from_2028_unless_first_time",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.hkam_positive_self_study_or_post_2027_steps_down_tier1",
)

_DISCIPLINARY_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s21_monetary_fine_always_ultra_vires",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s21_suspended_order_capped_at_36_months",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.ord18_2026_orders_only_available_from_2026_12_18",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_secretary_for_health_standing_requires_2026_and_council_finding",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_appeal_deadline_monotone_after_order",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_registry_rollover_never_earlier_and_avoids_weekend",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s26_holiday_coverage_stepdown_honesty",
)

_OFFENCE_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_1_title_misuse_never_exempt_and_summary_only",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_2_exempt_practitioner_zero_liability",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_2_injury_strictly_dominates_non_injury_ceilings",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_sentence_excess_conservation",
    "HKRules.Rules.Cap161.MedicalRegistrationCpd.s28_summary_fine_never_exceeds_200k_ceiling",
)

_HKAM_SELF_STUDY_STEPDOWN_NOTE = (
    "Constituent HKAM College self-study sub-caps vary by College and are not parameterized; "
    "verification_tier stepped down to tier1_official_vectors."
)

_SCOPE_SPECIAL_REG = (
    "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14A, 14C-14F & Schedules 1, 1A & 1B across Ord. No. 15 of 2018 "
    "(eff. 2018-04-06), Ord. No. 37 of 2021 (eff. 2021-10-29), and Ord. No. 18 of 2026 (eff. 2026-12-18: "
    "repeals non-HKPR bar on s. 14C(10)(a) RMQ direct only while retaining HKPR on s. 14C(10)(b) after "
    "Committee Stage withdrawal of Bill Clause 11; adds HKUST to Schedule 1/1B). "
    "Full registration under s. 8(1)(ba) requires >=60 months full-time Special Registration service "
    "after obtaining recognized specialist status; prior Limited Registration and pre-specialist months do not count."
)

_SCOPE_CME = (
    "Non-statutory MCHK non-specialist CME (3y cycle, 90 pts, 30/y annual cert, max 20/y self-study) and "
    "HKAM Specialist CME/CPD (3y cycle, 90 pts, max 75 passive pts/cycle; statutory hook Cap. 161 ss. 20K, 20L, 20N) "
    "plus Ord. No. 18 of 2026 s. 20A(2A)(d) Mandatory CME PC-renewal rollout from 2028-01-01. "
    "Pinned with covered_until 2027-12-31 (annual_review); positive HKAM specialist self-study points and "
    "post-2027 dates step verification_tier down to tier1_official_vectors."
)

_SCOPE_DISCIPLINARY = (
    "Cap. 161 s. 21 disciplinary orders (zero statutory monetary fine ceiling; no complainant compensation power; "
    "s. 21(1)(iv) suspended execution max 36 months) and s. 26(3)/(3A) 1-month Court of Appeal window anchored "
    "on the later of s. 25(1)/(1A) order service and s. 21(4B) review determination, with High Court Registry "
    "Saturday/Sunday/holiday rollover (Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)). Ord. No. 18 of 2026 (eff. 2026-12-18) "
    "introduces Medical Tribunal Panels, s. 21(1)(iia)/(iib) practice conditions, immediate suspension, and "
    "s. 26(1B) Secretary for Health appeal standing where the Council considers an order/decision insufficient "
    "for public protection."
)

_SCOPE_OFFENCE = (
    "Cap. 161 s. 28 criminal offence ceilings: s. 28(1) title misuse (Level 6 HK$100,000 + 3y summary only; "
    "s. 28(3) practice exemption inapplicable), s. 28(2)(a) unlicensed practice (Level 6 + 3y summary / 5y indictment), "
    "and s. 28(2)(b) unlicensed practice causing personal injury (HK$200,000 + 3y summary / 7y indictment). "
    "On indictment s. 28(2) fixes maximum imprisonment terms without a separate statutory fine cap."
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluate Hong Kong Medical Registration Ordinance (Cap. 161) across 4 modes: "
            "(1) special_registration_pathway: Ord. No. 15 of 2018 (2018-04-06) s. 14A 3y Limited Registration, "
            "Ord. No. 37 of 2021 (2021-10-29) ss. 14C-14F Special Registration & s. 8(1)(ba) 5y post-specialist "
            "Full Registration pathway (Schedules 1, 1A & 1B), and Ord. No. 18 of 2026 (2026-12-18) repeal of "
            "s. 14C(10)(a) non-HKPR disparity (retaining HKPR on s. 14C(10)(b) / s. 7A(1)(b)(ii)) & addition of HKUST; "
            "(2) cme_cycle_compliance: 3-year 90-point CME/CPD cycle for MCHK non-specialists (30/y cert, 20/y "
            "self-study cap, zero carry-forward, s. 20A(2A)(d) Mandatory CME PC-renewal rollout from 2028-01-01) "
            "and HKAM specialists (Cap. 161 ss. 20K/20L/20N, 75-pt passive cap, zero carry-forward, covered_until "
            "2027-12-31 guard & HKAM self-study Tier-1 step-down); "
            "(3) disciplinary_and_appeal: s. 21 disciplinary powers (zero statutory fine ceiling, max 36m suspended "
            "order, 2026-12-18 Medical Tribunal Panel & conditions/immediate-suspension powers) and s. 26(3)/(3A) "
            "1-month Court of Appeal window (s. 25 service / s. 21(4B) review anchor, Cap. 4A O. 3 r. 4 Registry "
            "rollover, and s. 26(1B) Secretary for Health standing precondition); "
            "(4) criminal_offence_s28: s. 28(1) title misuse, s. 28(2)(a) unlicensed practice, s. 28(2)(b) personal "
            "injury ceilings, and s. 28(3) exemptions. All monetary amounts in integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode"],
            "properties": {
                "mode": {"type": "string", "enum": list(MODES)},
                "evaluation_date": {"type": "string", "format": "date"},
                "applicant_pathway": {"type": "string", "enum": list(APPLICANT_PATHWAYS)},
                "employing_institution": {"type": "string", "enum": list(EMPLOYING_INSTITUTIONS)},
                "is_hk_permanent_resident": {"type": "boolean", "default": True},
                "holds_recognized_medical_qualification": {"type": "boolean", "default": False},
                "registered_in_qualifying_place": {"type": "boolean", "default": False},
                "holds_hkam_specialist_or_comparable": {"type": "boolean", "default": False},
                "hkam_cme_compliant": {"type": "boolean", "default": False},
                "limited_reg_full_time_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SERVICE_MONTHS,
                    "default": 0,
                },
                "special_reg_post_specialist_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SERVICE_MONTHS,
                    "default": 0,
                },
                "special_reg_pre_specialist_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SERVICE_MONTHS,
                    "default": 0,
                },
                "satisfactory_and_competent_certified": {"type": "boolean", "default": False},
                "cme_track": {"type": "string", "enum": list(CME_TRACKS)},
                "is_first_time_pc_applicant": {"type": "boolean", "default": False},
                "year1_active_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year1_passive_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year1_self_study_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year2_active_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year2_passive_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year2_self_study_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year3_active_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year3_passive_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "year3_self_study_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "prior_cycle_excess_points": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CME_POINTS_PER_BUCKET,
                    "default": 0,
                },
                "order_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Service date of disciplinary order or decision under Cap. 161 s. 25(1)/(1A).",
                },
                "review_determination_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Optional s. 21(4B) review determination announcement date (>= order_date) anchoring s. 26(3A).",
                },
                "proposed_order_kind": {"type": "string", "enum": list(PROPOSED_ORDER_KINDS)},
                "proposed_fine_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_FINE_CENTS,
                    "default": 0,
                },
                "suspension_period_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SUSPENSION_MONTHS,
                    "default": 0,
                },
                "appellant_role": {
                    "type": "string",
                    "enum": list(APPELLANT_ROLES),
                    "default": "registered_medical_practitioner",
                },
                "council_considers_insufficient_for_public_protection": {
                    "type": "boolean",
                    "default": False,
                    "description": "Cap. 161 s. 26(1B) precondition for Secretary for Health appeal on/after 2026-12-18.",
                },
                "appeal_filing_date": {"type": "string", "format": "date"},
                "offence_kind": {"type": "string", "enum": list(OFFENCE_KINDS)},
                "conviction_mode": {"type": "string", "enum": list(CONVICTION_MODES)},
                "exempt_under_s28_3": {"type": "boolean", "default": False},
                "proposed_imprisonment_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_IMPRISONMENT_MONTHS,
                    "default": 0,
                },
            },
        },
    }
]


def _req_strict_iso(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"{key} must be a strict canonical ISO date YYYY-MM-DD (ASCII digits, no whitespace).")
    parsed = req_iso_date(raw, key)
    iso = parsed.isoformat()
    if iso < FIRST_DATE or iso > LAST_DATE:
        raise ValueError(f"{key} must be between {FIRST_DATE} and {LAST_DATE}.")
    return parsed


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = d.year * 12 + (d.month - 1) + months
    y = total_m // 12
    m = (total_m % 12) + 1
    max_day = calendar.monthrange(y, m)[1]
    day = d.day if d.day <= max_day else max_day
    return dt.date(y, m, day)


def _rollover_registry_open_day(raw_date: dt.date, holidays: dict[str, str]) -> dt.date:
    """Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b): High Court Registry closed Sat/Sun/general holidays."""
    cur = raw_date
    for _ in range(_ROLLOVER_MAX_DAYS):
        if cur.weekday() in (5, 6) or cur.isoformat() in holidays:
            cur = cur + dt.timedelta(days=1)
        else:
            return cur
    raise ValueError("Unable to resolve an open High Court Registry date within 366 days.")


def eval_special_registration_pathway(
    *,
    evaluation_date: dt.date,
    applicant_pathway: str,
    employing_institution: str,
    is_hk_permanent_resident: bool,
    holds_recognized_medical_qualification: bool,
    registered_in_qualifying_place: bool,
    holds_hkam_specialist_or_comparable: bool,
    hkam_cme_compliant: bool,
    limited_reg_full_time_months: int,
    special_reg_post_specialist_months: int,
    special_reg_pre_specialist_months: int,
    satisfactory_and_competent_certified: bool,
) -> dict[str, Any]:
    eval_iso = evaluation_date.isoformat()
    if eval_iso < CUTOFF_2018:
        regime = "pre_2018_limited_reg_1y_only"
        sr_in_force = False
        hkpr_active = False
        lr_max_years = LIMITED_REG_PRE_2018_MAX_YEARS
        sr_max_years: int | None = None
    elif eval_iso < CUTOFF_2021:
        regime = "ord15_2018_limited_reg_3y_no_special_reg"
        sr_in_force = False
        hkpr_active = False
        lr_max_years = LIMITED_REG_POST_2018_MAX_YEARS
        sr_max_years = None
    elif eval_iso < CUTOFF_2026:
        regime = "ord37_2021_special_reg_hkpr_tiered"
        sr_in_force = True
        hkpr_active = True
        lr_max_years = LIMITED_REG_POST_2018_MAX_YEARS
        sr_max_years = SPECIAL_REG_MAX_VALIDITY_YEARS
    else:
        regime = "ord18_2026_special_reg_hkpr_removed_s14c_10_a"
        sr_in_force = True
        hkpr_active = False
        lr_max_years = LIMITED_REG_POST_2018_MAX_YEARS
        sr_max_years = SPECIAL_REG_MAX_VALIDITY_YEARS

    is_spec_inst = (employing_institution in SPECIFIED_INSTITUTIONS_SCH1B) or (
        eval_iso >= CUTOFF_2026 and employing_institution in SPECIFIED_INSTITUTIONS_SCH1B_ADDED_2026
    )
    bridge_shortfall = (
        max(0, LIMITED_REG_BRIDGE_MIN_MONTHS - limited_reg_full_time_months)
        if applicant_pathway == "limited_reg_bridge"
        else 0
    )
    non_qualifying_prior = limited_reg_full_time_months + special_reg_pre_specialist_months
    full_reg_shortfall = max(0, SPECIAL_REG_POST_SPECIALIST_MIN_MONTHS - special_reg_post_specialist_months)

    reasons: list[str] = []
    if not sr_in_force:
        reasons.append("special_registration_not_in_force_before_2021_10_29")
    if applicant_pathway == "limited_registration_only":
        reasons.append("limited_registration_s14a_only_no_direct_full_reg")
    if not is_spec_inst:
        reasons.append("employer_not_schedule_1b_specified_institution")

    pathway_ok = False
    if applicant_pathway == "rmq_direct":
        pathway_ok = True
        if not holds_recognized_medical_qualification:
            pathway_ok = False
            reasons.append("missing_schedule_1a_recognized_medical_qualification")
        if not registered_in_qualifying_place:
            pathway_ok = False
            reasons.append("not_registered_in_qualifying_place")
        if hkpr_active and not is_hk_permanent_resident:
            if not holds_hkam_specialist_or_comparable:
                pathway_ok = False
                reasons.append("non_hkpr_rmq_requires_specialist_before_2026_12_18")
            if not hkam_cme_compliant:
                pathway_ok = False
                reasons.append("non_hkpr_rmq_requires_hkam_cme_before_2026_12_18")
    elif applicant_pathway == "licensing_exam_assessment":
        pathway_ok = True
        if not holds_recognized_medical_qualification:
            pathway_ok = False
            reasons.append("missing_schedule_1a_recognized_medical_qualification")
        # Ord. No. 18 of 2026 retained HKPR on s. 7A(1)(b)(ii) / s. 14C(10)(b) (Bill Clause 11 withdrawn).
        if not is_hk_permanent_resident:
            pathway_ok = False
            reasons.append("s14c_10_b_requires_hkpr")
    elif applicant_pathway == "limited_reg_bridge":
        pathway_ok = True
        if limited_reg_full_time_months < LIMITED_REG_BRIDGE_MIN_MONTHS:
            pathway_ok = False
            reasons.append("limited_reg_bridge_below_60_months")
        if not holds_hkam_specialist_or_comparable:
            pathway_ok = False
            reasons.append("limited_reg_bridge_missing_hkam_specialist")
        if not hkam_cme_compliant:
            pathway_ok = False
            reasons.append("limited_reg_bridge_missing_hkam_cme")

    sr_eligible = sr_in_force and is_spec_inst and applicant_pathway != "limited_registration_only" and pathway_ok

    full_reg_ok = sr_eligible
    if sr_in_force and applicant_pathway != "limited_registration_only":
        if not holds_hkam_specialist_or_comparable:
            full_reg_ok = False
            if "full_reg_missing_hkam_specialist" not in reasons:
                reasons.append("full_reg_missing_hkam_specialist")
        if not hkam_cme_compliant:
            full_reg_ok = False
            if "full_reg_missing_hkam_cme" not in reasons:
                reasons.append("full_reg_missing_hkam_cme")
        if special_reg_post_specialist_months < SPECIAL_REG_POST_SPECIALIST_MIN_MONTHS:
            full_reg_ok = False
            reasons.append("full_reg_post_specialist_service_below_60_months")
        if not satisfactory_and_competent_certified:
            full_reg_ok = False
            reasons.append("full_reg_missing_satisfactory_and_competent_certification")
    else:
        full_reg_ok = False

    if not sr_in_force:
        citation = (
            "Cap. 161 s. 14A (pre-2018 1y max limited registration)"
            if eval_iso < CUTOFF_2018
            else "Cap. 161 s. 14A as amended by Ord. No. 15 of 2018 (eff. 2018-04-06: 3y max limited registration)"
        )
    elif applicant_pathway == "limited_registration_only":
        citation = "Cap. 161 s. 14A (Ord. No. 15 of 2018: limited registration up to 3 years, renewable)"
    elif eval_iso < CUTOFF_2026:
        citation = (
            "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14C, 14D, 14E, 14F, Schedules 1A & 1B "
            "(Ord. No. 37 of 2021, eff. 2021-10-29)"
        )
    else:
        citation = (
            "Cap. 161 ss. 7A(1)(b)(ii), 8(1)(ba), 14C(10)(a)-(c), 14D-14F, Schedules 1, 1A & 1B "
            "(as amended by Ord. No. 18 of 2026, eff. 2026-12-18)"
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "special_registration_pathway",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "evaluation_date": eval_iso,
        "registration_regime": regime,
        "special_registration_in_force": sr_in_force,
        "hkpr_restriction_active": hkpr_active,
        "limited_reg_max_validity_years": lr_max_years,
        "special_reg_max_validity_years": sr_max_years,
        "applicant_pathway": applicant_pathway,
        "employing_institution": employing_institution,
        "is_specified_institution_sch1b": is_spec_inst,
        "is_hk_permanent_resident": is_hk_permanent_resident,
        "holds_recognized_medical_qualification": holds_recognized_medical_qualification,
        "registered_in_qualifying_place": registered_in_qualifying_place,
        "holds_hkam_specialist_or_comparable": holds_hkam_specialist_or_comparable,
        "hkam_cme_compliant": hkam_cme_compliant,
        "limited_reg_full_time_months": limited_reg_full_time_months,
        "limited_reg_bridge_min_months": LIMITED_REG_BRIDGE_MIN_MONTHS,
        "limited_reg_bridge_shortfall_months": bridge_shortfall,
        "special_reg_post_specialist_months": special_reg_post_specialist_months,
        "special_reg_pre_specialist_months": special_reg_pre_specialist_months,
        "non_qualifying_prior_months": non_qualifying_prior,
        "full_reg_post_specialist_min_months": SPECIAL_REG_POST_SPECIALIST_MIN_MONTHS,
        "full_reg_post_specialist_shortfall_months": full_reg_shortfall,
        "satisfactory_and_competent_certified": satisfactory_and_competent_certified,
        "special_registration_eligible": sr_eligible,
        "full_registration_eligible": full_reg_ok,
        "exempt_from_licensing_exam_for_full_reg": full_reg_ok,
        "blocking_reasons": reasons,
        "statutory_citation": citation,
        "lean_theorems": list(_SPECIAL_REG_THEOREMS),
        "scope_note": _SCOPE_SPECIAL_REG,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def eval_cme_cycle_compliance(
    *,
    evaluation_date: dt.date,
    cme_track: str,
    is_first_time_pc_applicant: bool,
    year1_active_points: int,
    year1_passive_points: int,
    year1_self_study_points: int,
    year2_active_points: int,
    year2_passive_points: int,
    year2_self_study_points: int,
    year3_active_points: int,
    year3_passive_points: int,
    year3_self_study_points: int,
    prior_cycle_excess_points: int,
) -> dict[str, Any]:
    eval_iso = evaluation_date.isoformat()
    total_active = year1_active_points + year2_active_points + year3_active_points
    total_passive = year1_passive_points + year2_passive_points + year3_passive_points
    total_self_study = year1_self_study_points + year2_self_study_points + year3_self_study_points

    if cme_track == "non_specialist_mchk":
        y1_ss = min(year1_self_study_points, MCHK_ANNUAL_SELF_STUDY_CAP)
        y2_ss = min(year2_self_study_points, MCHK_ANNUAL_SELF_STUDY_CAP)
        y3_ss = min(year3_self_study_points, MCHK_ANNUAL_SELF_STUDY_CAP)
        ss_counted = y1_ss + y2_ss + y3_ss
        ss_excess = total_self_study - ss_counted
        ss_cap_applied = ss_excess > 0

        y1_count: int | None = year1_active_points + year1_passive_points + y1_ss
        y2_count: int | None = year2_active_points + year2_passive_points + y2_ss
        y3_count: int | None = year3_active_points + year3_passive_points + y3_ss
        cycle_countable = int(y1_count) + int(y2_count) + int(y3_count)
        cycle_shortfall = max(0, CME_CYCLE_MIN_POINTS - cycle_countable)
        cycle_met = cycle_countable >= CME_CYCLE_MIN_POINTS

        certs = (
            (1 if int(y1_count) >= MCHK_ANNUAL_CERT_MIN_POINTS else 0)
            + (1 if int(y2_count) >= MCHK_ANNUAL_CERT_MIN_POINTS else 0)
            + (1 if int(y3_count) >= MCHK_ANNUAL_CERT_MIN_POINTS else 0)
        )
        all_3y_bench: bool | None = certs == 3
        cme_title_elig: bool | None = cycle_met
        spec_reg_sat: bool | None = None
        ss_cap_out: int | None = MCHK_ANNUAL_SELF_STUDY_CAP
        passive_cap_out: int | None = None
        passive_counted = total_passive
        passive_excess = 0
        passive_cap_applied = False
        ann_min_out: int | None = MCHK_ANNUAL_CERT_MIN_POINTS
        ann_certs_out: int | None = certs
        hkam_ss_stepdown = False

        if eval_iso < CUTOFF_2026:
            legal_status = "voluntary_mchk_programme"
            pc_gate_ok = True
            citation = "MCHK CME Programme for Practising Doctors (non-statutory; voluntary prior to Ord. No. 18 of 2026)"
        elif eval_iso < CUTOFF_2028:
            legal_status = "ord18_2026_transitional_waiver"
            pc_gate_ok = True
            citation = (
                "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026, eff. 2026-12-18; "
                "transitional waiver until 2028-01-01 renewals) & MCHK CME Programme"
            )
        elif is_first_time_pc_applicant:
            legal_status = "exempt_first_time_pc_applicant"
            pc_gate_ok = True
            citation = "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026: first-time PC applicant exempt from Mandatory CME)"
        else:
            legal_status = "mandatory_pc_renewal_s20a_2a_d"
            pc_gate_ok = cycle_met
            citation = "Cap. 161 s. 20A(2A)(d) (Ord. No. 18 of 2026 Mandatory CME from 2028-01-01) & MCHK CME Programme"
    else:
        passive_counted = min(total_passive, HKAM_CYCLE_PASSIVE_CAP)
        passive_excess = total_passive - passive_counted
        passive_cap_applied = passive_excess > 0

        ss_counted = total_self_study
        ss_excess = 0
        ss_cap_applied = False
        ss_cap_out = None
        passive_cap_out = HKAM_CYCLE_PASSIVE_CAP

        y1_count = None
        y2_count = None
        y3_count = None
        cycle_countable = total_active + total_self_study + passive_counted
        cycle_shortfall = max(0, CME_CYCLE_MIN_POINTS - cycle_countable)
        cycle_met = cycle_countable >= CME_CYCLE_MIN_POINTS

        ann_min_out = None
        ann_certs_out = None
        all_3y_bench = None
        cme_title_elig = None
        spec_reg_sat = cycle_met
        hkam_ss_stepdown = total_self_study > 0
        legal_status = "mandatory_specialist_register_s20l"
        pc_gate_ok = True if (eval_iso < CUTOFF_2028 or is_first_time_pc_applicant) else cycle_met
        citation = (
            "Cap. 161 ss. 20K, 20L, 20N, 20O (Specialist Register mandatory CME) & "
            "HKAM Principles and Guidelines on CME/CPD (90 pts/3y; max 75 passive pts)"
        )

    tier = VERIFICATION_TIER_STEP_DOWN if hkam_ss_stepdown else VERIFICATION_TIER_PROVED
    theorems = [] if hkam_ss_stepdown else list(_CME_THEOREMS)
    stepdown_note = _HKAM_SELF_STUDY_STEPDOWN_NOTE if hkam_ss_stepdown else None

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "cme_cycle_compliance",
        "verification_tier": tier,
        "evaluation_date": eval_iso,
        "cme_track": cme_track,
        "cme_legal_status": legal_status,
        "is_first_time_pc_applicant": is_first_time_pc_applicant,
        "cycle_years": CME_CYCLE_YEARS,
        "cycle_min_points": CME_CYCLE_MIN_POINTS,
        "carry_forward_allowed": CME_CARRY_FORWARD_ALLOWED,
        "prior_cycle_excess_forfeited": prior_cycle_excess_points,
        "year1_countable_points": y1_count,
        "year2_countable_points": y2_count,
        "year3_countable_points": y3_count,
        "self_study_cap_per_year": ss_cap_out,
        "self_study_points_counted": ss_counted,
        "self_study_points_excess": ss_excess,
        "self_study_cap_applied": ss_cap_applied,
        "passive_cap_per_cycle": passive_cap_out,
        "passive_points_counted": passive_counted,
        "passive_points_excess": passive_excess,
        "passive_cap_applied": passive_cap_applied,
        "cycle_countable_points": cycle_countable,
        "cycle_shortfall_points": cycle_shortfall,
        "cycle_90_point_met": cycle_met,
        "annual_certificate_min_points": ann_min_out,
        "annual_certificates_earned_count": ann_certs_out,
        "all_three_years_met_30_point_benchmark": all_3y_bench,
        "cme_certified_title_eligible": cme_title_elig,
        "specialist_register_cme_satisfied": spec_reg_sat,
        "pc_renewal_cme_gate_satisfied": pc_gate_ok,
        "hkam_college_self_study_stepdown_applied": hkam_ss_stepdown,
        "tier_stepdown_note": stepdown_note,
        "statutory_citation": citation,
        "lean_theorems": theorems,
        "scope_note": _SCOPE_CME,
        "fact_provenance": [fact_pin_for(CME_FACT_FILE), fact_pin_for(FACT_FILE)],
    }
    guarded = apply_schedule_coverage_guard(
        res,
        fact_file=CME_FACT_FILE,
        governing_date=eval_iso,
        schedule_label=CME_SCHEDULE_LABEL,
        note=(
            f"Pinned schedule ({CME_COVERAGE_KIND}, covered_until={CME_COVERED_UNTIL}) predates MCHK's "
            "binding 2028 Mandatory CME point schedule under Cap. 161 s. 20A(2A)(d)."
        ),
    )
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


def eval_disciplinary_and_appeal(
    *,
    order_date: dt.date,
    review_determination_date: dt.date | None,
    proposed_order_kind: str,
    proposed_fine_cents: int,
    suspension_period_months: int,
    appellant_role: str,
    council_considers_insufficient_for_public_protection: bool,
    appeal_filing_date: dt.date | None,
) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    order_iso = order_date.isoformat()
    if review_determination_date is not None and review_determination_date < order_date:
        raise ValueError("review_determination_date cannot precede order_date.")
    anchor_date = review_determination_date if review_determination_date is not None else order_date
    if appeal_filing_date is not None and appeal_filing_date < anchor_date:
        raise ValueError("appeal_filing_date cannot precede the s. 26(3)/(3A) appeal clock anchor date.")

    if order_iso < CUTOFF_2018:
        body = "medical_council_full"
        ord18_active = False
    elif order_iso < CUTOFF_2026:
        body = "inquiry_panel"
        ord18_active = False
    else:
        body = "medical_tribunal_panel"
        ord18_active = True

    invalidity_reasons: list[str] = []
    if proposed_order_kind == "monetary_fine":
        invalidity_reasons.append("s21_confers_no_monetary_fine_power")
    elif proposed_order_kind == "complainant_compensation":
        invalidity_reasons.append("s21_confers_no_civil_compensation_power")
    elif proposed_order_kind in ("practice_conditions_order", "immediate_suspension_order"):
        if not ord18_active:
            invalidity_reasons.append("order_requires_ord18_2026_on_or_after_2026_12_18")
    elif proposed_order_kind == "suspended_order":
        if suspension_period_months < 1:
            invalidity_reasons.append("suspended_order_requires_positive_period")
        elif suspension_period_months > S21_SUSPENDED_ORDER_MAX_MONTHS:
            invalidity_reasons.append("suspended_order_exceeds_36_month_s21_1_iv_ceiling")
    elif proposed_order_kind == "specified_period_removal":
        if suspension_period_months < 1:
            invalidity_reasons.append("specified_period_removal_requires_positive_period")

    if proposed_fine_cents > S21_MONETARY_FINE_CEILING_CENTS:
        invalidity_reasons.append("proposed_fine_exceeds_zero_s21_ceiling")

    order_valid = len(invalidity_reasons) == 0

    holidays = mcp_server.load_holidays()
    raw_deadline_date = _add_months_clamped(anchor_date, S26_APPEAL_WINDOW_MONTHS)
    eff_deadline_date = _rollover_registry_open_day(raw_deadline_date, holidays)
    rollover_applied = eff_deadline_date > raw_deadline_date

    if appellant_role == "registered_medical_practitioner":
        has_standing = True
    elif appellant_role == "secretary_for_health":
        has_standing = ord18_active and council_considers_insufficient_for_public_protection
    else:
        has_standing = False

    if appeal_filing_date is not None:
        filing_iso: str | None = appeal_filing_date.isoformat()
        within_window: bool | None = appeal_filing_date <= eff_deadline_date
        competent_timely: bool | None = has_standing and bool(within_window)
    else:
        filing_iso = None
        within_window = None
        competent_timely = None

    if ord18_active:
        citation = (
            "Cap. 161 ss. 21(1), 21(1)(iia)-(iib), 21(4B), 25, 26(1B), 26(3)-(3A) as amended by Ord. No. 18 of 2026 "
            "(eff. 2026-12-18: Medical Tribunal Panel, conditions/immediate suspension, s. 26(1B) Secretary for Health "
            "appeal); Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
        )
    elif order_iso >= CUTOFF_2018:
        citation = (
            "Cap. 161 ss. 21(1), 21(1A), 21(4B), 25, 26(3)-(3A) as amended by Ord. No. 15 of 2018 "
            "(eff. 2018-04-06: Inquiry Panel; no s. 21 monetary fine; 1-month s. 26 Court of Appeal window); "
            "Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
        )
    else:
        citation = (
            "Cap. 161 ss. 21(1), 25, 26 (pre-2018 Medical Council disciplinary powers; "
            "no s. 21 monetary fine; 1-month s. 26 Court of Appeal window); "
            "Cap. 4A O. 3 r. 4 & Cap. 1 s. 71(1)(b)"
        )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "disciplinary_and_appeal",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "order_date": order_iso,
        "review_determination_date": review_determination_date.isoformat() if review_determination_date else None,
        "appeal_clock_anchor_date": anchor_date.isoformat(),
        "disciplinary_body": body,
        "ord18_2026_in_force": ord18_active,
        "proposed_order_kind": proposed_order_kind,
        "proposed_fine_cents": proposed_fine_cents,
        "statutory_s21_fine_ceiling_cents": S21_MONETARY_FINE_CEILING_CENTS,
        "monetary_fine_power_exists": False,
        "compensation_power_exists": False,
        "suspension_period_months": suspension_period_months,
        "s21_suspended_order_max_months": S21_SUSPENDED_ORDER_MAX_MONTHS,
        "order_within_s21_powers": order_valid,
        "invalidity_reasons": invalidity_reasons,
        "appeal_window_months": S26_APPEAL_WINDOW_MONTHS,
        "raw_appeal_deadline_date": raw_deadline_date.isoformat(),
        "appeal_deadline_date": eff_deadline_date.isoformat(),
        "appeal_deadline_rollover_applied": rollover_applied,
        "appellant_role": appellant_role,
        "council_considers_insufficient_for_public_protection": council_considers_insufficient_for_public_protection,
        "appellant_has_s26_standing": has_standing,
        "appeal_filing_date": filing_iso,
        "appeal_within_1m_window": within_window,
        "appeal_competent_and_timely": competent_timely,
        "statutory_citation": citation,
        "lean_theorems": list(_DISCIPLINARY_THEOREMS),
        "scope_note": _SCOPE_DISCIPLINARY,
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    checked_years = tuple(sorted({raw_deadline_date.year, eff_deadline_date.year}))
    mcp_server._apply_holiday_coverage_guard(res, checked_years, mcp_server.load_holiday_coverage_years())
    if res.get("holiday_coverage_complete") is False:
        res["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
        res["lean_theorems"] = []
    return res


def eval_criminal_offence_s28(
    *,
    offence_kind: str,
    conviction_mode: str,
    exempt_under_s28_3: bool,
    proposed_fine_cents: int,
    proposed_imprisonment_months: int,
) -> dict[str, Any]:
    if offence_kind == "unlawful_use_of_title_s28_1":
        exemption_applies = False
        offence_committed = True
        indictment_avail = False
        if conviction_mode == "summary":
            mode_valid = True
            fine_cap_appl = True
            max_fine: int | None = LEVEL6_FINE_CENTS
            max_impr: int | None = SUMMARY_MAX_IMPRISONMENT_MONTHS
        else:
            mode_valid = False
            fine_cap_appl = False
            max_fine = None
            max_impr = None
        citation = "Cap. 161 s. 28(1) & Cap. 221 Sch. 8 Level 6 (HK$100,000 + 3y imprisonment; s. 28(3) inapplicable)"
    elif offence_kind == "unlicensed_practice_s28_2_a":
        exemption_applies = exempt_under_s28_3
        offence_committed = not exemption_applies
        indictment_avail = True
        mode_valid = True
        if exemption_applies:
            fine_cap_appl = True
            max_fine = 0
            max_impr = 0
        elif conviction_mode == "summary":
            fine_cap_appl = True
            max_fine = LEVEL6_FINE_CENTS
            max_impr = SUMMARY_MAX_IMPRISONMENT_MONTHS
        else:
            fine_cap_appl = False
            max_fine = None
            max_impr = S28_2_A_INDICTMENT_MAX_IMPRISONMENT_MONTHS
        citation = (
            "Cap. 161 s. 28(2)(a) & s. 28(3) (exempt under s. 28(3))"
            if exemption_applies
            else "Cap. 161 s. 28(2)(a) & Cap. 221 Sch. 8 Level 6 (summary: HK$100,000 + 3y; indictment: 5y)"
        )
    else:
        exemption_applies = exempt_under_s28_3
        offence_committed = not exemption_applies
        indictment_avail = True
        mode_valid = True
        if exemption_applies:
            fine_cap_appl = True
            max_fine = 0
            max_impr = 0
        elif conviction_mode == "summary":
            fine_cap_appl = True
            max_fine = S28_2_B_INJURY_SUMMARY_FINE_CENTS
            max_impr = SUMMARY_MAX_IMPRISONMENT_MONTHS
        else:
            fine_cap_appl = False
            max_fine = None
            max_impr = S28_2_B_INDICTMENT_MAX_IMPRISONMENT_MONTHS
        citation = (
            "Cap. 161 s. 28(2)(b) & s. 28(3) (exempt under s. 28(3))"
            if exemption_applies
            else "Cap. 161 s. 28(2)(b) (personal injury — summary: HK$200,000 + 3y; indictment: 7y)"
        )

    if not mode_valid:
        fine_ok = False
        fine_excess = 0
        impr_ok = False
        impr_excess = 0
        sentence_ok = False
    else:
        if max_fine is not None:
            fine_ok = proposed_fine_cents <= max_fine
            fine_excess = max(0, proposed_fine_cents - max_fine)
        else:
            fine_ok = True
            fine_excess = 0
        assert max_impr is not None
        impr_ok = proposed_imprisonment_months <= max_impr
        impr_excess = max(0, proposed_imprisonment_months - max_impr)
        sentence_ok = fine_ok and impr_ok

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "criminal_offence_s28",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "offence_kind": offence_kind,
        "conviction_mode": conviction_mode,
        "exempt_under_s28_3": exempt_under_s28_3,
        "exemption_applies": exemption_applies,
        "offence_committed": offence_committed,
        "indictment_route_available": indictment_avail,
        "conviction_mode_valid": mode_valid,
        "fine_cap_applicable": fine_cap_appl,
        "max_statutory_fine_cents": max_fine,
        "max_imprisonment_months": max_impr,
        "proposed_fine_cents": proposed_fine_cents,
        "proposed_imprisonment_months": proposed_imprisonment_months,
        "fine_within_ceiling": fine_ok,
        "fine_excess_cents": fine_excess,
        "imprisonment_within_ceiling": impr_ok,
        "imprisonment_excess_months": impr_excess,
        "sentence_within_statutory_ceilings": sentence_ok,
        "statutory_citation": citation,
        "lean_theorems": list(_OFFENCE_THEOREMS),
        "scope_note": _SCOPE_OFFENCE,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_cap161_medical_registration(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    null_keys = sorted(k for k, v in arguments.items() if v is None)
    if null_keys:
        raise ValueError(f"Explicit null is not permitted for field(s): {', '.join(null_keys)}.")
    mode = req_enum(arguments, "mode", MODES)
    extra = sorted(set(arguments.keys()) - _ALLOWED_KEYS_BY_MODE[mode])
    if extra:
        raise ValueError(f"Unsupported argument(s) for mode {mode!r}: {', '.join(extra)}")

    if mode == "special_registration_pathway":
        return eval_special_registration_pathway(
            evaluation_date=_req_strict_iso(arguments, "evaluation_date"),
            applicant_pathway=req_enum(arguments, "applicant_pathway", APPLICANT_PATHWAYS),
            employing_institution=req_enum(arguments, "employing_institution", EMPLOYING_INSTITUTIONS),
            is_hk_permanent_resident=req_bool(arguments, "is_hk_permanent_resident", default=True),
            holds_recognized_medical_qualification=req_bool(
                arguments, "holds_recognized_medical_qualification", default=False
            ),
            registered_in_qualifying_place=req_bool(arguments, "registered_in_qualifying_place", default=False),
            holds_hkam_specialist_or_comparable=req_bool(
                arguments, "holds_hkam_specialist_or_comparable", default=False
            ),
            hkam_cme_compliant=req_bool(arguments, "hkam_cme_compliant", default=False),
            limited_reg_full_time_months=req_int(
                arguments, "limited_reg_full_time_months", default=0, min_val=0, max_val=MAX_SERVICE_MONTHS
            ),
            special_reg_post_specialist_months=req_int(
                arguments, "special_reg_post_specialist_months", default=0, min_val=0, max_val=MAX_SERVICE_MONTHS
            ),
            special_reg_pre_specialist_months=req_int(
                arguments, "special_reg_pre_specialist_months", default=0, min_val=0, max_val=MAX_SERVICE_MONTHS
            ),
            satisfactory_and_competent_certified=req_bool(
                arguments, "satisfactory_and_competent_certified", default=False
            ),
        )

    if mode == "cme_cycle_compliance":
        return eval_cme_cycle_compliance(
            evaluation_date=_req_strict_iso(arguments, "evaluation_date"),
            cme_track=req_enum(arguments, "cme_track", CME_TRACKS),
            is_first_time_pc_applicant=req_bool(arguments, "is_first_time_pc_applicant", default=False),
            year1_active_points=req_int(
                arguments, "year1_active_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year1_passive_points=req_int(
                arguments, "year1_passive_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year1_self_study_points=req_int(
                arguments, "year1_self_study_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year2_active_points=req_int(
                arguments, "year2_active_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year2_passive_points=req_int(
                arguments, "year2_passive_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year2_self_study_points=req_int(
                arguments, "year2_self_study_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year3_active_points=req_int(
                arguments, "year3_active_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year3_passive_points=req_int(
                arguments, "year3_passive_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            year3_self_study_points=req_int(
                arguments, "year3_self_study_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
            prior_cycle_excess_points=req_int(
                arguments, "prior_cycle_excess_points", default=0, min_val=0, max_val=MAX_CME_POINTS_PER_BUCKET
            ),
        )

    if mode == "disciplinary_and_appeal":
        review_date: dt.date | None = None
        if "review_determination_date" in arguments:
            review_date = _req_strict_iso(arguments, "review_determination_date")
        filing_date: dt.date | None = None
        if "appeal_filing_date" in arguments:
            filing_date = _req_strict_iso(arguments, "appeal_filing_date")
        return eval_disciplinary_and_appeal(
            order_date=_req_strict_iso(arguments, "order_date"),
            review_determination_date=review_date,
            proposed_order_kind=req_enum(arguments, "proposed_order_kind", PROPOSED_ORDER_KINDS),
            proposed_fine_cents=req_int(
                arguments, "proposed_fine_cents", default=0, min_val=0, max_val=MAX_FINE_CENTS
            ),
            suspension_period_months=req_int(
                arguments, "suspension_period_months", default=0, min_val=0, max_val=MAX_SUSPENSION_MONTHS
            ),
            appellant_role=req_enum(
                arguments, "appellant_role", APPELLANT_ROLES, default="registered_medical_practitioner"
            ),
            council_considers_insufficient_for_public_protection=req_bool(
                arguments, "council_considers_insufficient_for_public_protection", default=False
            ),
            appeal_filing_date=filing_date,
        )

    return eval_criminal_offence_s28(
        offence_kind=req_enum(arguments, "offence_kind", OFFENCE_KINDS),
        conviction_mode=req_enum(arguments, "conviction_mode", CONVICTION_MODES),
        exempt_under_s28_3=req_bool(arguments, "exempt_under_s28_3", default=False),
        proposed_fine_cents=req_int(arguments, "proposed_fine_cents", default=0, min_val=0, max_val=MAX_FINE_CENTS),
        proposed_imprisonment_months=req_int(
            arguments, "proposed_imprisonment_months", default=0, min_val=0, max_val=MAX_IMPRISONMENT_MONTHS
        ),
    )


HANDLERS: dict[str, Any] = {
    TOOL_NAME: handle_cap161_medical_registration,
}
