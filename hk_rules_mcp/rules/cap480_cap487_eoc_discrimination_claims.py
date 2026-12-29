"""Clean-room HK EOC anti-discrimination ordinances (Cap. 480/487/527/602) evaluator (?packs=statutes)."""

from __future__ import annotations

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
FACT_FILE = "facts/cap480_cap487_eoc_discrimination_claims.json"
RULE_ID = "eoc.cap480_cap487_cap527_cap602.discrimination_claims"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_effective_act_date_and_commencement",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_2020_and_2021_amendment_routing",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_rdo_small_employer_grace_expired",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_exemption_requires_covered_in_force",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_deadlines_monotone_in_act_end_date",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_toll_bounded_and_eligible",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_toll_preserves_unadjusted_timeliness",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_vicarious_liability_defence_gate",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_exemption_never_excuses_harassment_or_vilification",
    "HKRules.Rules.Cap480.EocDiscriminationClaims.eoc_civil_days_roundtrip_key_dates",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap480_cap487_commencement": "1996-12-20",
    "cap527_commencement": "1997-11-21",
    "cap602_enactment": "2008-07-17",
    "cap602_commencement": "2009-07-10",
    "cap602_small_employer_grace_end": "2011-07-17",
    "eoc_2020_amendment_commencement": "2020-06-19",
    "cap480_breastfeeding_commencement": "2021-06-19",
}

ORDINANCES: tuple[str, ...] = ("sdo_cap480", "ddo_cap487", "fsdo_cap527", "rdo_cap602")
CLAIM_BASES: tuple[str, ...] = (
    "direct_discrimination",
    "indirect_discrimination",
    "harassment",
    "victimisation",
    "vilification",
    "breastfeeding",
    "workplace_participant_harassment",
)
EXEMPTIONS: tuple[str, ...] = (
    "none",
    "goq",
    "inherent_requirements_or_hardship",
    "special_measures",
    "rdo_special_skills_overseas",
    "rdo_existing_overseas_terms",
    "rdo_small_employer_transitional",
)

MAX_EMPLOYEES = 10_000_000
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "ordinance": {
        "type": "string",
        "enum": list(ORDINANCES),
        "description": "Governing ordinance: sdo_cap480 (Cap. 480), ddo_cap487 (Cap. 487), fsdo_cap527 (Cap. 527), or rdo_cap602 (Cap. 602).",
    },
    "claim_basis": {
        "type": "string",
        "enum": list(CLAIM_BASES),
        "description": "Alleged unlawful conduct basis under the selected ordinance (breastfeeding models discrimination under Ord. 8 of 2020 eff. 2021-06-19, not separate harassment claims where s. 48 does not apply).",
    },
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": "Evaluation date in YYYY-MM-DD format (1900-01-01 to 2100-12-31).",
    },
    "act_date": {
        "type": "string",
        "format": "date",
        "description": "Date of alleged act (or start date of a continuing act) in YYYY-MM-DD format.",
    },
    "act_end_date": {
        "type": "string",
        "format": "date",
        "description": "Optional end date for an act extending over a period (defaults to act_date; must be >= act_date and <= assessment_date).",
    },
    "employee_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_EMPLOYEES,
        "description": "Employer headcount (used for historical Cap. 602 5-employee grace period before 2011-07-17, s. 10(3)/(8)).",
    },
    "exemption_claimed": {
        "type": "string",
        "enum": list(EXEMPTIONS),
        "default": "none",
        "description": "Statutory exemption claimed by respondent (defaults to none). Non-headcount exemptions are caller-asserted flags and not independently verified from facts.",
    },
    "eoc_complaint_filed": {
        "type": "boolean",
        "description": "True if a written complaint was lodged with the EOC.",
    },
    "eoc_complaint_date": {
        "type": "string",
        "format": "date",
        "description": "Date EOC complaint was lodged (required iff eoc_complaint_filed=true; effective_act_date <= date <= assessment_date).",
    },
    "eoc_disposed": {
        "type": "boolean",
        "default": False,
        "description": "True if the EOC complaint has been concluded or discontinued (forbidden as true if eoc_complaint_filed=false).",
    },
    "eoc_disposal_date": {
        "type": "string",
        "format": "date",
        "description": "Date EOC complaint was disposed (required iff eoc_disposed=true; eoc_complaint_date <= date <= assessment_date).",
    },
    "court_proceedings_filed": {
        "type": "boolean",
        "description": "True if District Court civil proceedings have been instituted.",
    },
    "court_filing_date": {
        "type": "string",
        "format": "date",
        "description": "Date District Court proceedings were filed (required iff court_proceedings_filed=true; effective_act_date <= date <= assessment_date).",
    },
    "acted_in_course_of_employment": {
        "type": "boolean",
        "description": "True if the impugned act was done by an employee or agent in the course of employment.",
    },
    "has_written_policy": {
        "type": "boolean",
        "description": "Reasonably practicable step 1: written anti-discrimination and anti-harassment policy maintained.",
    },
    "has_staff_training": {
        "type": "boolean",
        "description": "Reasonably practicable step 2: regular staff anti-discrimination training conducted.",
    },
    "has_grievance_mechanism": {
        "type": "boolean",
        "description": "Reasonably practicable step 3: accessible internal complaint and investigation channel maintained.",
    },
    "took_prompt_remedial_action": {
        "type": "boolean",
        "description": "Reasonably practicable step 4: prompt impartial investigation and remedial action taken (strictly required alongside preventive steps in this 4/4 defence model).",
    },
}

_REQUIRED_KEYS = [
    "ordinance",
    "claim_basis",
    "assessment_date",
    "act_date",
    "employee_count",
    "eoc_complaint_filed",
    "court_proceedings_filed",
    "acted_in_course_of_employment",
    "has_written_policy",
    "has_staff_training",
    "has_grievance_mechanism",
    "took_prompt_remedial_action",
]
_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_eoc_discrimination_claims_eval",
        "description": (
            "Evaluates Hong Kong EOC anti-discrimination ordinances: SDO (Cap. 480), DDO (Cap. 487), "
            "FSDO (Cap. 527), and RDO (Cap. 602). Routes employment-field commencement dates (Cap. 480/487 "
            "non-employment provisions commenced 1996-09-20 and are not separately modeled), the 2020-06-19 "
            "workplace-participant harassment amendments, the 2021-06-19 SDO breastfeeding discrimination protection "
            "(Ord. 8 of 2020), and the expired 2011-07-17 RDO 5-employee grace period (Cap. 602 s. 10(3)/(8), "
            "3rd anniversary of 2008-07-17 enactment/assent); validates statutory exemptions (GOQ, inherent "
            "requirements/unjustifiable hardship, special measures, RDO overseas skills/terms); computes exact "
            "12-month EOC complaint and 24-month District Court limitation deadlines with continuing-act end-date "
            "and EOC conciliation disregard tolling; and gates the vicarious liability reasonably-practicable-steps defence."
        ),
        "inputSchema": {
            "type": "object",
            "required": _REQUIRED_KEYS,
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date_tuple(arguments: dict[str, Any], key: str) -> tuple[int, int, int]:
    raw = arguments.get(key)
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return (parsed.year, parsed.month, parsed.day)


def _parse_iso_tuple(iso: str) -> tuple[int, int, int]:
    parsed = req_iso_date(iso, "fact_date")
    return (parsed.year, parsed.month, parsed.day)


def _fmt_date(ymd: tuple[int, int, int]) -> str:
    return f"{ymd[0]:04d}-{ymd[1]:02d}-{ymd[2]:02d}"


def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    if month == 2:
        return 29 if _is_leap_year(year) else 28
    return 0


def _to_civil_days(ymd: tuple[int, int, int]) -> int:
    """Exact pure-integer proleptic Gregorian day count since 0000-03-01 (valid for year >= 1900)."""
    y, m, d = ymd
    y0 = y - 1 if m <= 2 else y
    era = y0 // 400
    yoe = y0 - era * 400
    mp = m + 9 if m <= 2 else m - 3
    doy = (153 * mp + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe


def _from_civil_days(z: int) -> tuple[int, int, int]:
    """Exact pure-integer inverse of `_to_civil_days`."""
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y0 = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    y = y0 + 1 if m <= 2 else y0
    return (y, m, d)


def _add_months_clamped(ymd: tuple[int, int, int], months: int) -> tuple[int, int, int]:
    total = ymd[0] * 12 + (ymd[1] - 1) + months
    ny = total // 12
    nm = (total % 12) + 1
    nd = min(ymd[2], _days_in_month(ny, nm))
    return (ny, nm, nd)


def _req_bool_explicit(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required field '{key}'.")
    return req_bool(arguments, key, default=False)


def handle_hk_eoc_discrimination_claims_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    for req_key in _REQUIRED_KEYS:
        if req_key not in arguments:
            raise ValueError(f"Missing required field '{req_key}'.")

    ordinance = req_enum(arguments, "ordinance", ORDINANCES)
    claim_basis = req_enum(arguments, "claim_basis", CLAIM_BASES)
    assessment_ymd = _strict_date_tuple(arguments, "assessment_date")
    act_ymd = _strict_date_tuple(arguments, "act_date")
    act_end_ymd = _strict_date_tuple(arguments, "act_end_date") if "act_end_date" in arguments else act_ymd
    employee_count = req_int(arguments, "employee_count", min_val=0, max_val=MAX_EMPLOYEES)
    exemption_claimed = req_enum(arguments, "exemption_claimed", EXEMPTIONS, default="none")
    eoc_complaint_filed = _req_bool_explicit(arguments, "eoc_complaint_filed")
    eoc_disposed = req_bool(arguments, "eoc_disposed", default=False)
    court_proceedings_filed = _req_bool_explicit(arguments, "court_proceedings_filed")
    acted_in_course = _req_bool_explicit(arguments, "acted_in_course_of_employment")
    has_written_policy = _req_bool_explicit(arguments, "has_written_policy")
    has_staff_training = _req_bool_explicit(arguments, "has_staff_training")
    has_grievance_mechanism = _req_bool_explicit(arguments, "has_grievance_mechanism")
    took_prompt_remedial_action = _req_bool_explicit(arguments, "took_prompt_remedial_action")

    assessment_days = _to_civil_days(assessment_ymd)
    act_days = _to_civil_days(act_ymd)
    act_end_days = _to_civil_days(act_end_ymd)
    if act_end_days < act_days:
        raise ValueError("act_end_date must be on or after act_date.")
    if act_end_days > assessment_days:
        raise ValueError("act_end_date (and act_date) must be on or before assessment_date.")

    effective_act_ymd = act_end_ymd
    effective_act_days = act_end_days
    is_continuing_act = act_end_days > act_days

    if eoc_complaint_filed:
        if "eoc_complaint_date" not in arguments:
            raise ValueError("eoc_complaint_date is required when eoc_complaint_filed is true.")
        eoc_complaint_ymd = _strict_date_tuple(arguments, "eoc_complaint_date")
        eoc_complaint_days = _to_civil_days(eoc_complaint_ymd)
        if eoc_complaint_days < effective_act_days:
            raise ValueError("eoc_complaint_date must be on or after effective act date.")
        if eoc_complaint_days > assessment_days:
            raise ValueError("eoc_complaint_date must be on or before assessment_date.")
    else:
        if "eoc_complaint_date" in arguments:
            raise ValueError("eoc_complaint_date is forbidden when eoc_complaint_filed is false.")
        if eoc_disposed:
            raise ValueError("eoc_disposed cannot be true when eoc_complaint_filed is false.")
        if "eoc_disposal_date" in arguments:
            raise ValueError("eoc_disposal_date is forbidden when eoc_complaint_filed is false.")
        eoc_complaint_ymd = None
        eoc_complaint_days = 0

    if eoc_disposed:
        if "eoc_disposal_date" not in arguments:
            raise ValueError("eoc_disposal_date is required when eoc_disposed is true.")
        eoc_disposal_ymd = _strict_date_tuple(arguments, "eoc_disposal_date")
        eoc_disposal_days = _to_civil_days(eoc_disposal_ymd)
        if eoc_disposal_days < eoc_complaint_days:
            raise ValueError("eoc_disposal_date must be on or after eoc_complaint_date.")
        if eoc_disposal_days > assessment_days:
            raise ValueError("eoc_disposal_date must be on or before assessment_date.")
    else:
        if "eoc_disposal_date" in arguments:
            raise ValueError("eoc_disposal_date is forbidden when eoc_disposed is false.")
        eoc_disposal_ymd = None
        eoc_disposal_days = 0

    if court_proceedings_filed:
        if "court_filing_date" not in arguments:
            raise ValueError("court_filing_date is required when court_proceedings_filed is true.")
        court_filing_ymd = _strict_date_tuple(arguments, "court_filing_date")
        court_filing_days = _to_civil_days(court_filing_ymd)
        if court_filing_days < effective_act_days:
            raise ValueError("court_filing_date must be on or after effective act date.")
        if court_filing_days > assessment_days:
            raise ValueError("court_filing_date must be on or before assessment_date.")
        if eoc_complaint_filed and eoc_complaint_days > court_filing_days:
            raise ValueError("eoc_complaint_date must be on or before court_filing_date.")
    else:
        if "court_filing_date" in arguments:
            raise ValueError("court_filing_date is forbidden when court_proceedings_filed is false.")
        court_filing_ymd = None
        court_filing_days = 0

    facts = load_fact_json(FACT_FILE)
    ord_meta = facts["ordinances"][ordinance]
    eoc_window_months = facts["eoc_complaint_window_months"]
    court_window_months = facts["district_court_limitation_months"]
    rdo_small_threshold = facts["rdo_small_employer_threshold_employees"]
    rdo_grace_years = facts["rdo_small_employer_grace_years"]
    amendment_2020_days = _to_civil_days(_parse_iso_tuple(facts["amendment_2020_effective_date"]))
    breastfeeding_days = _to_civil_days(_parse_iso_tuple(facts["sdo_breastfeeding_effective_date"]))
    rdo_enactment_ymd = _parse_iso_tuple(facts["rdo_enactment_date"])
    rdo_grace_end_ymd = _add_months_clamped(rdo_enactment_ymd, rdo_grace_years * 12)
    if _fmt_date(rdo_grace_end_ymd) != facts["rdo_small_employer_grace_end_date"]:
        raise ValueError("Pinned rdo_small_employer_grace_end_date does not match enactment + grace years.")
    rdo_grace_end_days = _to_civil_days(rdo_grace_end_ymd)
    commencement_days = _to_civil_days(_parse_iso_tuple(ord_meta["commencement_date"]))

    ordinance_in_force = effective_act_days >= commencement_days

    if not ordinance_in_force:
        claim_basis_covered = False
    elif claim_basis in ("direct_discrimination", "indirect_discrimination", "victimisation"):
        claim_basis_covered = True
    elif claim_basis == "harassment":
        claim_basis_covered = ordinance in ("sdo_cap480", "ddo_cap487", "rdo_cap602")
    elif claim_basis == "vilification":
        claim_basis_covered = ordinance in ("ddo_cap487", "rdo_cap602")
    elif claim_basis == "breastfeeding":
        claim_basis_covered = ordinance == "sdo_cap480" and effective_act_days >= breastfeeding_days
    else:  # workplace_participant_harassment
        claim_basis_covered = (
            ordinance in ("sdo_cap480", "ddo_cap487", "rdo_cap602") and effective_act_days >= amendment_2020_days
        )

    is_discrim_basis = claim_basis in ("direct_discrimination", "indirect_discrimination")
    is_discrim_or_breastfeeding = is_discrim_basis or claim_basis == "breastfeeding"
    rdo_small_employer_grace_active = (
        ordinance_in_force
        and ordinance == "rdo_cap602"
        and employee_count <= rdo_small_threshold
        and effective_act_days < rdo_grace_end_days
    )
    exemption_is_caller_asserted = exemption_claimed in (
        "goq",
        "inherent_requirements_or_hardship",
        "special_measures",
        "rdo_special_skills_overseas",
        "rdo_existing_overseas_terms",
    )

    if not (ordinance_in_force and claim_basis_covered):
        exemption_valid = False
    elif exemption_claimed == "none":
        exemption_valid = False
    elif exemption_claimed == "goq":
        exemption_valid = ordinance in ("sdo_cap480", "rdo_cap602") and is_discrim_basis
    elif exemption_claimed == "inherent_requirements_or_hardship":
        exemption_valid = ordinance == "ddo_cap487" and is_discrim_basis
    elif exemption_claimed == "special_measures":
        exemption_valid = is_discrim_or_breastfeeding
    elif exemption_claimed == "rdo_special_skills_overseas":
        exemption_valid = ordinance == "rdo_cap602" and is_discrim_basis
    elif exemption_claimed == "rdo_existing_overseas_terms":
        exemption_valid = ordinance == "rdo_cap602" and is_discrim_basis
    else:  # rdo_small_employer_transitional
        exemption_valid = rdo_small_employer_grace_active and is_discrim_basis

    eoc_deadline_ymd = _add_months_clamped(effective_act_ymd, eoc_window_months)
    eoc_deadline_days = _to_civil_days(eoc_deadline_ymd)
    base_court_deadline_ymd = _add_months_clamped(effective_act_ymd, court_window_months)
    base_court_deadline_days = _to_civil_days(base_court_deadline_ymd)

    eoc_toll_eligible = eoc_complaint_filed and eoc_complaint_days <= base_court_deadline_days

    if eoc_complaint_filed:
        eoc_check_days = eoc_complaint_days
        eoc_complaint_pending = not eoc_disposed
        if eoc_toll_eligible:
            toll_raw_end = eoc_disposal_days if eoc_disposed else assessment_days
            toll_end_days = min(toll_raw_end, court_filing_days) if court_proceedings_filed else toll_raw_end
            eoc_disregarded_days = toll_end_days - eoc_complaint_days
        else:
            eoc_disregarded_days = 0
    else:
        eoc_check_days = assessment_days
        eoc_complaint_pending = False
        eoc_disregarded_days = 0

    eoc_within_12m_window = eoc_check_days <= eoc_deadline_days
    eoc_days_remaining = eoc_deadline_days - eoc_check_days if eoc_within_12m_window else 0
    eoc_days_overdue = 0 if eoc_within_12m_window else eoc_check_days - eoc_deadline_days

    adjusted_court_deadline_days = base_court_deadline_days + eoc_disregarded_days
    adjusted_court_deadline_ymd = _from_civil_days(adjusted_court_deadline_days)
    court_check_days = court_filing_days if court_proceedings_filed else assessment_days
    court_within_24m_unadjusted_limit = court_check_days <= base_court_deadline_days
    court_within_24m_adjusted_limit = court_check_days <= adjusted_court_deadline_days
    eoc_toll_saved_claim = court_within_24m_adjusted_limit and (not court_within_24m_unadjusted_limit)
    court_days_remaining = adjusted_court_deadline_days - court_check_days if court_within_24m_adjusted_limit else 0
    court_days_overdue = 0 if court_within_24m_adjusted_limit else court_check_days - adjusted_court_deadline_days

    steps_met_count = (
        (1 if has_written_policy else 0)
        + (1 if has_staff_training else 0)
        + (1 if has_grievance_mechanism else 0)
        + (1 if took_prompt_remedial_action else 0)
    )
    reasonable_steps_defence_available = acted_in_course and steps_met_count == 4
    substantive_claim_actionable = claim_basis_covered and (not exemption_valid)
    employer_vicariously_liable = (
        acted_in_course and substantive_claim_actionable and (not reasonable_steps_defence_available)
    )
    timely_for_district_court = substantive_claim_actionable and court_within_24m_adjusted_limit

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "ordinance": ordinance,
        "ordinance_chapter": ord_meta["chapter"],
        "claim_basis": claim_basis,
        "assessment_date": _fmt_date(assessment_ymd),
        "act_date": _fmt_date(act_ymd),
        "effective_act_date": _fmt_date(effective_act_ymd),
        "is_continuing_act": is_continuing_act,
        "employee_count": employee_count,
        "ordinance_in_force": ordinance_in_force,
        "claim_basis_covered": claim_basis_covered,
        "rdo_small_employer_grace_years": rdo_grace_years,
        "rdo_small_employer_grace_active": rdo_small_employer_grace_active,
        "exemption_claimed": exemption_claimed,
        "exemption_is_caller_asserted": exemption_is_caller_asserted,
        "exemption_valid": exemption_valid,
        "substantive_claim_actionable": substantive_claim_actionable,
        "eoc_complaint_filed": eoc_complaint_filed,
        "eoc_complaint_pending": eoc_complaint_pending,
        "eoc_disposed": eoc_disposed,
        "eoc_toll_eligible": eoc_toll_eligible,
        "eoc_complaint_deadline_date": _fmt_date(eoc_deadline_ymd),
        "eoc_within_12m_window": eoc_within_12m_window,
        "eoc_days_remaining": eoc_days_remaining,
        "eoc_days_overdue": eoc_days_overdue,
        "eoc_disregarded_days": eoc_disregarded_days,
        "court_proceedings_filed": court_proceedings_filed,
        "base_court_deadline_date": _fmt_date(base_court_deadline_ymd),
        "adjusted_court_deadline_date": _fmt_date(adjusted_court_deadline_ymd),
        "court_within_24m_unadjusted_limit": court_within_24m_unadjusted_limit,
        "court_within_24m_adjusted_limit": court_within_24m_adjusted_limit,
        "eoc_toll_saved_claim": eoc_toll_saved_claim,
        "court_days_remaining": court_days_remaining,
        "court_days_overdue": court_days_overdue,
        "timely_for_district_court": timely_for_district_court,
        "acted_in_course_of_employment": acted_in_course,
        "reasonable_steps_met_count": steps_met_count,
        "reasonable_steps_defence_available": reasonable_steps_defence_available,
        "employer_vicariously_liable": employer_vicariously_liable,
        "vicarious_liability_section": ord_meta["vicarious_liability_section"],
        "eoc_complaint_section": ord_meta["eoc_complaint_section"],
        "court_limitation_section": ord_meta["court_limitation_section"],
        "eoc_disregard_section": ord_meta["eoc_disregard_section"],
        "special_measures_section": ord_meta["special_measures_section"],
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_eoc_discrimination_claims_eval": handle_hk_eoc_discrimination_claims_eval}
