"""Cap. 456 Consumer Goods Safety & Cap. 424 Toys and Children's Products Safety plugin."""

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

PACK = "statutes"
FACT_FILE = "facts/cap456_cap424_consumer_product_safety.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
RULE_ID = "cap456_cap424.consumer_product_safety"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_repeat_strictly_dominates_first",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_continuing_fine_exact_and_monotone",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_not_in_force_zeroes_penalties",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_bilingual_warning_iff_both_and_legible",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_no_warning_no_warning_breach",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_identification_marking_exact",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_cap_cross_mult_exact",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_cap_monotone",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_phthalate_no_floor_ppm_trap",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_class2_requires_class1_applicable",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_pre_2014_cap424c_inactive",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_appeal_timely_iff_le_deadline",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_prohibition_exceeds_6m_iff_gt_6",
    "HKRules.Rules.Cap456.ConsumerProductSafety.evalSafety_overall_compliant_iff_no_breaches",
)
STATUTORY_CUTOFFS = {
    "cap424_commencement": "1993-07-01",
    "cap456_commencement": "1995-10-20",
    "cap456a_bilingual_warning_commencement": "1998-04-01",
    "cap424b_labelling_commencement": "1998-04-01",
    "cap424c_phthalates_labelling_commencement": "2014-07-01",
}

APPEAL_DEADLINE_NOTE_TEXT = (
    "Rolled forward from Sundays and pinned HK general holidays under Cap. 1 s. 71(1)(b); "
    "assumes no gale (No. 8 or above) or black rainstorm warning on the deadline day "
    "(which would extend the period further)."
)

EARLIEST_ALLOWED_DATE = dt.date(1993, 7, 1)
LAST_ALLOWED_DATE = dt.date(2099, 12, 31)
MAX_CONTINUING_DAYS = 36_500
MAX_WEIGHT_MG = 1_000_000_000
MAX_PROHIBITION_MONTHS = 12

REGIMES = ("consumer_goods_cap456", "toy_cap424", "childrens_product_cap424")
NOTICE_TYPES = ("none", "notice_to_warn", "prohibition_notice", "recall_notice")

_CAP424_ONLY_KEYS = frozenset(
    {
        "has_identification_marking",
        "identification_has_hk_address",
        "child_under_4_designated_product",
        "plasticized_material_weight_mg",
        "class1_phthalate_weight_mg",
        "class2_phthalate_weight_mg",
        "can_be_mouthed",
    }
)

_ALLOWED_KEYS = frozenset(
    {
        "assessment_date",
        "regime",
        "is_repeat_conviction",
        "continuing_offence_days",
        "has_safety_warning",
        "warning_has_english",
        "warning_has_chinese",
        "warning_legible_conspicuous",
        "notice_type",
        "notice_date",
        "appeal_filing_date",
        "prohibition_duration_months",
    }
    | _CAP424_ONLY_KEYS
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap456_cap424_safety_eval",
        "description": (
            "Cap. 456 Consumer Goods Safety Ordinance / Cap. 456A and Cap. 424 Toys and Children's "
            "Products Safety Ordinance / historical Cap. 424B (1998-04-01..2014-06-30) & Cap. 424C (eff. 2014-07-01) "
            "evaluator: first vs repeat conviction penalty ceilings (HK$100k/12m vs HK$500k/24m + HK$1k/day "
            "continuing offence), enforcement notice citations (notice to warn, prohibition notice 6-month cap, "
            "recall notice), 14-day Appeal Board notice deadline (Cap. 456 s. 13 / Cap. 424 s. 14; "
            "rolled forward from Sundays and pinned HK general holidays under Cap. 1 s. 71(1)(b), stepping "
            "verification_tier down outside holiday coverage), bilingual English and Chinese safety warning gates (Cap. 456A & "
            "Cap. 424B eff. 1998-04-01; Cap. 424C eff. 2014-07-01), Cap. 424B/424C identification marking with "
            "HK address, and exact integer 0.1% (1/1000) Class 1 (BBP/DBP/DEHP) and Class 2 (DIDP/DINP/DNOP "
            "mouthable) phthalate concentration caps (Cap. 424C eff. 2014-07-01)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "assessment_date": {
                    "type": "string",
                    "description": "Assessment date in strict YYYY-MM-DD (1993-07-01..2099-12-31).",
                },
                "regime": {
                    "type": "string",
                    "enum": list(REGIMES),
                    "description": "Statutory product regime (Cap. 456 consumer goods, Cap. 424 toy, or Cap. 424 children's product).",
                },
                "is_repeat_conviction": {
                    "type": "boolean",
                    "description": "True for subsequent conviction penalty tier (HK$500k/24m); false for first conviction (HK$100k/12m).",
                },
                "continuing_offence_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "description": (
                        "Days a continuing offence persisted after conviction (HK$1,000/day under parent Ordinance "
                        "Cap. 456 s. 28 / Cap. 424 s. 31(2); default 0). Standalone Cap. 456A s. 2(3) warning-only "
                        "offences do not carry a daily continuing fine; pass 0."
                    ),
                },
                "has_safety_warning": {
                    "type": "boolean",
                    "description": "True if the product, package, affixed label, or enclosed document carries any safety warning or caution.",
                },
                "warning_has_english": {
                    "type": "boolean",
                    "description": "Required when has_safety_warning is true: whether warning appears in English.",
                },
                "warning_has_chinese": {
                    "type": "boolean",
                    "description": "Required when has_safety_warning is true: whether warning appears in Chinese.",
                },
                "warning_legible_conspicuous": {
                    "type": "boolean",
                    "description": "Required when has_safety_warning is true: whether warning is legible and conspicuously placed.",
                },
                "has_identification_marking": {
                    "type": "boolean",
                    "description": "Cap. 424B (1998-04-01..2014-06-30) / Cap. 424C (from 2014-07-01): whether name/trademark identification marking is present.",
                },
                "identification_has_hk_address": {
                    "type": "boolean",
                    "description": "Cap. 424B/424C; required when has_identification_marking is true: whether a local HK address is marked.",
                },
                "child_under_4_designated_product": {
                    "type": "boolean",
                    "description": "Cap. 424 childrens_product_cap424 only: whether item facilitates feeding, hygiene, relaxation, sleep, sucking, or teething for a child under 4.",
                },
                "plasticized_material_weight_mg": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_WEIGHT_MG,
                    "description": (
                        "Cap. 424C only: total weight of accessible plasticized material in milligrams (1..1,000,000,000). "
                        "For partially mouthable items (Cap. 424C ss. 9 & 15), supply the mouthable component part's "
                        "plasticized material weight as denominator for Class 2 checks (evaluate whole-item Class 1 separately if denominators differ)."
                    ),
                },
                "class1_phthalate_weight_mg": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_WEIGHT_MG,
                    "description": "Cap. 424C only: total BBP+DBP+DEHP weight in milligrams (<= plasticized_material_weight_mg).",
                },
                "class2_phthalate_weight_mg": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_WEIGHT_MG,
                    "description": (
                        "Cap. 424C only: total DIDP+DINP+DNOP weight in milligrams (requires can_be_mouthed; <= plasticized_material_weight_mg). "
                        "For partially mouthable items (ss. 9 & 15), test against the mouthable part's plasticized weight."
                    ),
                },
                "can_be_mouthed": {
                    "type": "boolean",
                    "description": "Cap. 424C only: whether product or component part can be placed in the mouth of a child under 4.",
                },
                "notice_type": {
                    "type": "string",
                    "enum": list(NOTICE_TYPES),
                    "description": "Enforcement notice served by Commissioner of Customs and Excise (default 'none').",
                },
                "notice_date": {
                    "type": "string",
                    "description": "Date notice was served/action taken in strict YYYY-MM-DD (required when notice_type != 'none'; <= assessment_date).",
                },
                "appeal_filing_date": {
                    "type": "string",
                    "description": "Date notice of appeal was delivered to Commissioner in strict YYYY-MM-DD (>= notice_date).",
                },
                "prohibition_duration_months": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_PROHIBITION_MONTHS,
                    "description": "Specified prohibition notice duration in months (valid only for prohibition_notice; statutory cap is 6 months).",
                },
            },
            "required": [
                "assessment_date",
                "regime",
                "is_repeat_conviction",
                "has_safety_warning",
            ],
            "additionalProperties": False,
        },
    }
]


def _strict_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or raw != raw.strip() or len(raw) != 10:
        raise ValueError(f"Field {field!r} must be strict YYYY-MM-DD without surrounding whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed < EARLIEST_ALLOWED_DATE or parsed > LAST_ALLOWED_DATE:
        raise ValueError(f"Field {field!r} must be within 1993-07-01..2099-12-31.")
    return parsed


def _req_bool_strict(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"Missing required field: {key}")
    return req_bool(arguments, key, default=False)


def _floor_ppm(weight_mg: int, total_mg: int) -> int:
    return (weight_mg * 1_000_000) // total_mg


def eval_cap456_cap424_safety(
    *,
    assessment_date: str,
    regime: str,
    is_repeat_conviction: bool,
    has_safety_warning: bool,
    continuing_offence_days: int = 0,
    warning_has_english: bool | None = None,
    warning_has_chinese: bool | None = None,
    warning_legible_conspicuous: bool | None = None,
    has_identification_marking: bool | None = None,
    identification_has_hk_address: bool | None = None,
    child_under_4_designated_product: bool | None = None,
    plasticized_material_weight_mg: int | None = None,
    class1_phthalate_weight_mg: int | None = None,
    class2_phthalate_weight_mg: int | None = None,
    can_be_mouthed: bool | None = None,
    notice_type: str = "none",
    notice_date: str | None = None,
    appeal_filing_date: str | None = None,
    prohibition_duration_months: int | None = None,
) -> dict[str, Any]:
    """Evaluate Cap. 456/456A and Cap. 424/424C consumer product safety gates."""
    assess_d = _strict_iso_date(assessment_date, "assessment_date")
    checked_regime = req_enum({"regime": regime}, "regime", REGIMES)
    checked_repeat = _req_bool_strict({"is_repeat_conviction": is_repeat_conviction}, "is_repeat_conviction")
    checked_has_warn = _req_bool_strict({"has_safety_warning": has_safety_warning}, "has_safety_warning")
    checked_cont_days = req_int(
        {"continuing_offence_days": continuing_offence_days},
        "continuing_offence_days",
        min_val=0,
        max_val=MAX_CONTINUING_DAYS,
    )
    checked_notice = req_enum({"notice_type": notice_type}, "notice_type", NOTICE_TYPES)

    if checked_has_warn:
        if warning_has_english is None:
            raise ValueError("Field 'warning_has_english' is required when has_safety_warning is true.")
        if warning_has_chinese is None:
            raise ValueError("Field 'warning_has_chinese' is required when has_safety_warning is true.")
        if warning_legible_conspicuous is None:
            raise ValueError("Field 'warning_legible_conspicuous' is required when has_safety_warning is true.")
    elif (
        warning_has_english is not None
        or warning_has_chinese is not None
        or warning_legible_conspicuous is not None
    ):
        raise ValueError("Warning detail fields are invalid when has_safety_warning is false.")

    checked_warn_en = (
        _req_bool_strict({"warning_has_english": warning_has_english}, "warning_has_english")
        if warning_has_english is not None
        else None
    )
    checked_warn_zh = (
        _req_bool_strict({"warning_has_chinese": warning_has_chinese}, "warning_has_chinese")
        if warning_has_chinese is not None
        else None
    )
    checked_warn_legible = (
        _req_bool_strict({"warning_legible_conspicuous": warning_legible_conspicuous}, "warning_legible_conspicuous")
        if warning_legible_conspicuous is not None
        else None
    )

    is_cap456 = checked_regime == "consumer_goods_cap456"
    if is_cap456 and any(
        val is not None
        for val in (
            has_identification_marking,
            identification_has_hk_address,
            child_under_4_designated_product,
            plasticized_material_weight_mg,
            class1_phthalate_weight_mg,
            class2_phthalate_weight_mg,
            can_be_mouthed,
        )
    ):
        raise ValueError("Cap. 424C identification and phthalate fields apply only to toy_cap424 or childrens_product_cap424.")

    if has_identification_marking is not None:
        checked_has_id = _req_bool_strict(
            {"has_identification_marking": has_identification_marking},
            "has_identification_marking",
        )
        if checked_has_id and identification_has_hk_address is None:
            raise ValueError(
                "Field 'identification_has_hk_address' is required when has_identification_marking is true."
            )
        if not checked_has_id and identification_has_hk_address is not None:
            raise ValueError(
                "Field 'identification_has_hk_address' is invalid when has_identification_marking is false."
            )
    else:
        if identification_has_hk_address is not None:
            raise ValueError(
                "Field 'identification_has_hk_address' requires 'has_identification_marking'."
            )
        checked_has_id = None

    checked_id_hk = (
        _req_bool_strict({"identification_has_hk_address": identification_has_hk_address}, "identification_has_hk_address")
        if identification_has_hk_address is not None
        else None
    )

    if checked_regime == "toy_cap424" and child_under_4_designated_product is not None:
        raise ValueError("Field 'child_under_4_designated_product' applies only to childrens_product_cap424.")

    checked_u4_prod = (
        _req_bool_strict(
            {"child_under_4_designated_product": child_under_4_designated_product},
            "child_under_4_designated_product",
        )
        if child_under_4_designated_product is not None
        else None
    )

    if (
        class1_phthalate_weight_mg is not None or class2_phthalate_weight_mg is not None
    ) and plasticized_material_weight_mg is None:
        raise ValueError("Field 'plasticized_material_weight_mg' is required when phthalate weights are supplied.")

    if (
        checked_regime == "childrens_product_cap424"
        and (
            plasticized_material_weight_mg is not None
            or class1_phthalate_weight_mg is not None
            or class2_phthalate_weight_mg is not None
        )
        and checked_u4_prod is None
    ):
        raise ValueError(
            "Field 'child_under_4_designated_product' is required when evaluating phthalates for childrens_product_cap424."
        )

    if class2_phthalate_weight_mg is not None and can_be_mouthed is None:
        raise ValueError("Field 'can_be_mouthed' is required when class2_phthalate_weight_mg is supplied.")

    checked_can_mouth = (
        _req_bool_strict({"can_be_mouthed": can_be_mouthed}, "can_be_mouthed")
        if can_be_mouthed is not None
        else None
    )

    checked_plast_mg = (
        req_int(
            {"plasticized_material_weight_mg": plasticized_material_weight_mg},
            "plasticized_material_weight_mg",
            min_val=1,
            max_val=MAX_WEIGHT_MG,
        )
        if plasticized_material_weight_mg is not None
        else None
    )
    checked_c1_mg = (
        req_int(
            {"class1_phthalate_weight_mg": class1_phthalate_weight_mg},
            "class1_phthalate_weight_mg",
            min_val=0,
            max_val=MAX_WEIGHT_MG,
        )
        if class1_phthalate_weight_mg is not None
        else None
    )
    checked_c2_mg = (
        req_int(
            {"class2_phthalate_weight_mg": class2_phthalate_weight_mg},
            "class2_phthalate_weight_mg",
            min_val=0,
            max_val=MAX_WEIGHT_MG,
        )
        if class2_phthalate_weight_mg is not None
        else None
    )

    if checked_plast_mg is not None:
        if checked_c1_mg is not None and checked_c1_mg > checked_plast_mg:
            raise ValueError("class1_phthalate_weight_mg cannot exceed plasticized_material_weight_mg.")
        if checked_c2_mg is not None and checked_c2_mg > checked_plast_mg:
            raise ValueError("class2_phthalate_weight_mg cannot exceed plasticized_material_weight_mg.")
        if (
            checked_c1_mg is not None
            and checked_c2_mg is not None
            and (checked_c1_mg + checked_c2_mg) > checked_plast_mg
        ):
            raise ValueError(
                "Combined class1_phthalate_weight_mg and class2_phthalate_weight_mg cannot exceed plasticized_material_weight_mg."
            )

    if checked_notice == "none":
        if notice_date is not None:
            raise ValueError("Field 'notice_date' is invalid when notice_type is 'none'.")
        if appeal_filing_date is not None:
            raise ValueError("Field 'appeal_filing_date' is invalid when notice_type is 'none'.")
        if prohibition_duration_months is not None:
            raise ValueError("Field 'prohibition_duration_months' is invalid when notice_type is 'none'.")
        notice_d: dt.date | None = None
        appeal_d: dt.date | None = None
        checked_prohib_m: int | None = None
    else:
        if notice_date is None:
            raise ValueError("Field 'notice_date' is required when notice_type is not 'none'.")
        notice_d = _strict_iso_date(notice_date, "notice_date")
        if notice_d > assess_d:
            raise ValueError("notice_date cannot be after assessment_date.")
        if appeal_filing_date is not None:
            appeal_d = _strict_iso_date(appeal_filing_date, "appeal_filing_date")
            if appeal_d < notice_d:
                raise ValueError("appeal_filing_date cannot precede notice_date.")
            if appeal_d > assess_d:
                raise ValueError("appeal_filing_date cannot be after assessment_date.")
        else:
            appeal_d = None
        if prohibition_duration_months is not None:
            if checked_notice != "prohibition_notice":
                raise ValueError("Field 'prohibition_duration_months' applies only to notice_type 'prohibition_notice'.")
            checked_prohib_m = req_int(
                {"prohibition_duration_months": prohibition_duration_months},
                "prohibition_duration_months",
                min_val=1,
                max_val=MAX_PROHIBITION_MONTHS,
            )
        else:
            checked_prohib_m = None

    facts = load_fact_json(FACT_FILE)
    if checked_regime not in tuple(facts["regimes"]):
        raise ValueError(f"Unsupported regime: {checked_regime!r}")
    if checked_notice not in tuple(facts["notice_types"]):
        raise ValueError(f"Unsupported notice_type: {checked_notice!r}")

    cap456_from = dt.date.fromisoformat(facts["cap456_commencement_date"])
    cap456a_from = dt.date.fromisoformat(facts["cap456a_commencement_date"])
    cap424_from = dt.date.fromisoformat(facts["cap424_commencement_date"])
    cap424b_from = dt.date.fromisoformat(facts["cap424b_commencement_date"])
    cap424c_from = dt.date.fromisoformat(facts["cap424c_commencement_date"])

    first_fine = facts["first_conviction_max_fine_cents"]
    first_months = facts["first_conviction_max_imprisonment_months"]
    repeat_fine = facts["repeat_conviction_max_fine_cents"]
    repeat_months = facts["repeat_conviction_max_imprisonment_months"]
    daily_fine = facts["continuing_offence_daily_fine_cents"]
    appeal_days = facts["appeal_window_days"]
    prohib_cap_months = facts["prohibition_notice_max_months"]
    phthalate_cap_ppm = facts["phthalate_cap_ppm"]
    phthalate_denom = facts["phthalate_cap_denominator"]

    ordinance_cap = "Cap. 456" if is_cap456 else "Cap. 424"
    regime_in_force = (assess_d >= cap456_from) if is_cap456 else (assess_d >= cap424_from)
    bilingual_in_force = (assess_d >= cap456a_from) if is_cap456 else (assess_d >= cap424b_from)
    cap424b_or_c_id_in_force = (not is_cap456) and (assess_d >= cap424b_from)
    cap424c_in_force = (not is_cap456) and (assess_d >= cap424c_from)

    if not regime_in_force:
        base_fine = 0
        max_months = 0
        daily_rate = 0
    elif checked_repeat:
        base_fine = repeat_fine
        max_months = repeat_months
        daily_rate = daily_fine
    else:
        base_fine = first_fine
        max_months = first_months
        daily_rate = daily_fine

    continuing_fine = checked_cont_days * daily_rate
    total_max_fine = base_fine + continuing_fine

    penalty_cite = facts["penalty_section_cites"][checked_regime]
    breaches: list[str] = []

    if checked_has_warn and bilingual_in_force:
        if is_cap456 or cap424c_in_force:
            warn_cite: str | None = facts["warning_section_cites"][checked_regime]
        else:
            warn_cite = facts["warning_section_cites_cap424b"][checked_regime]
        warn_compliant: bool | None = (
            checked_warn_en is True and checked_warn_zh is True and checked_warn_legible is True
        )
        if not warn_compliant:
            breaches.append("bilingual_warning_noncompliant")
    else:
        warn_cite = None
        warn_compliant = None

    if cap424b_or_c_id_in_force:
        if cap424c_in_force:
            id_cite: str | None = facts["identification_section_cites"][checked_regime]
        else:
            id_cite = facts["identification_section_cites_cap424b"][checked_regime]
        if checked_has_id is None:
            id_compliant: bool | None = None
        elif checked_has_id:
            id_compliant = checked_id_hk is True
            if not id_compliant:
                breaches.append("identification_marking_missing_hk_address")
        else:
            id_compliant = False
            breaches.append("identification_marking_missing")
    else:
        id_cite = None
        id_compliant = None

    class1_applicable = cap424c_in_force and (
        checked_regime == "toy_cap424"
        or (checked_regime == "childrens_product_cap424" and checked_u4_prod is True)
    )
    class2_applicable = class1_applicable and (checked_can_mouth is True)

    if class1_applicable and checked_plast_mg is not None and checked_c1_mg is not None:
        c1_ppm: int | None = _floor_ppm(checked_c1_mg, checked_plast_mg)
        c1_exceeds: bool | None = (checked_c1_mg * phthalate_denom) > checked_plast_mg
        if c1_exceeds:
            breaches.append("class1_phthalate_over_0_1_pct")
    else:
        c1_ppm = None
        c1_exceeds = None

    if class2_applicable and checked_plast_mg is not None and checked_c2_mg is not None:
        c2_ppm: int | None = _floor_ppm(checked_c2_mg, checked_plast_mg)
        c2_exceeds: bool | None = (checked_c2_mg * phthalate_denom) > checked_plast_mg
        if c2_exceeds:
            breaches.append("class2_phthalate_over_0_1_pct")
    else:
        c2_ppm = None
        c2_exceeds = None

    regime_start_d = cap456_from if is_cap456 else cap424_from
    notice_in_force = (
        checked_notice != "none"
        and notice_d is not None
        and regime_in_force
        and notice_d >= regime_start_d
    )
    years_checked: list[int] = []
    coverage_years: frozenset[int] = frozenset()
    if notice_in_force and notice_d is not None:
        from hk_rules_mcp import mcp_server

        holidays = mcp_server.load_holidays()
        coverage_years = mcp_server.load_holiday_coverage_years()
        notice_cite: str | None = facts["notice_section_cites"][checked_regime][checked_notice]
        appeal_cite: str | None = facts["appeal_section_cites"][checked_regime]
        appeal_deadline_d = notice_d + dt.timedelta(days=appeal_days)
        years_checked.append(appeal_deadline_d.year)
        while appeal_deadline_d.weekday() == 6 or appeal_deadline_d.isoformat() in holidays:
            appeal_deadline_d = appeal_deadline_d + dt.timedelta(days=1)
            if appeal_deadline_d.year not in years_checked:
                years_checked.append(appeal_deadline_d.year)
        appeal_deadline_iso: str | None = appeal_deadline_d.isoformat()
        appeal_deadline_note: str | None = APPEAL_DEADLINE_NOTE_TEXT
        if appeal_d is not None:
            appeal_timely: bool | None = appeal_d <= appeal_deadline_d
            if not appeal_timely:
                breaches.append("appeal_out_of_time")
        else:
            appeal_timely = None
        if checked_notice == "prohibition_notice" and checked_prohib_m is not None:
            prohib_exceeds: bool | None = checked_prohib_m > prohib_cap_months
            if prohib_exceeds:
                breaches.append("prohibition_duration_over_6m")
        else:
            prohib_exceeds = None
    else:
        notice_cite = None
        appeal_cite = None
        appeal_deadline_iso = None
        appeal_deadline_note = None
        appeal_timely = None
        prohib_exceeds = None

    fact_provenance = [fact_pin_for(FACT_FILE)]
    if notice_in_force:
        fact_provenance.append(fact_pin_for(HOLIDAY_FILE))

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assess_d.isoformat(),
        "regime": checked_regime,
        "ordinance_cap": ordinance_cap,
        "regime_in_force": regime_in_force,
        "bilingual_regulation_in_force": bilingual_in_force,
        "cap424c_in_force": cap424c_in_force,
        "penalty_section_cite": penalty_cite,
        "is_repeat_conviction": checked_repeat,
        "base_max_fine_cents": base_fine,
        "max_imprisonment_months": max_months,
        "continuing_offence_days": checked_cont_days,
        "daily_fine_rate_cents": daily_rate,
        "continuing_fine_cents": continuing_fine,
        "total_max_fine_cents": total_max_fine,
        "has_safety_warning": checked_has_warn,
        "warning_section_cite": warn_cite,
        "bilingual_warning_compliant": warn_compliant,
        "identification_section_cite": id_cite,
        "identification_marking_compliant": id_compliant,
        "phthalate_cap_ppm": phthalate_cap_ppm,
        "class1_phthalate_substances": list(facts["class1_phthalates"]),
        "class2_phthalate_substances": list(facts["class2_phthalates"]),
        "class1_phthalate_applicable": class1_applicable,
        "class1_phthalate_ppm": c1_ppm,
        "class1_phthalate_exceeds_cap": c1_exceeds,
        "class2_phthalate_applicable": class2_applicable,
        "class2_phthalate_ppm": c2_ppm,
        "class2_phthalate_exceeds_cap": c2_exceeds,
        "notice_type": checked_notice,
        "notice_section_cite": notice_cite,
        "appeal_section_cite": appeal_cite,
        "notice_date": notice_d.isoformat() if notice_d is not None else None,
        "appeal_deadline": appeal_deadline_iso,
        "appeal_deadline_note": appeal_deadline_note,
        "appeal_filing_date": appeal_d.isoformat() if appeal_d is not None else None,
        "appeal_timely": appeal_timely,
        "prohibition_duration_months": checked_prohib_m,
        "prohibition_exceeds_6m_cap": prohib_exceeds,
        "breaches_detected": breaches,
        "overall_compliant": len(breaches) == 0,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": fact_provenance,
    }
    if notice_in_force:
        from hk_rules_mcp import mcp_server

        mcp_server._apply_holiday_coverage_guard(res, tuple(years_checked), coverage_years)
    return res


def handle_hk_cap456_cap424_safety_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    for req_field in ("assessment_date", "regime", "is_repeat_conviction", "has_safety_warning"):
        if req_field not in arguments:
            raise ValueError(f"Missing required field: {req_field}")

    return eval_cap456_cap424_safety(
        assessment_date=_strict_iso_date(arguments["assessment_date"], "assessment_date").isoformat(),
        regime=req_enum(arguments, "regime", REGIMES),
        is_repeat_conviction=_req_bool_strict(arguments, "is_repeat_conviction"),
        has_safety_warning=_req_bool_strict(arguments, "has_safety_warning"),
        continuing_offence_days=(
            req_int(arguments, "continuing_offence_days", min_val=0, max_val=MAX_CONTINUING_DAYS)
            if "continuing_offence_days" in arguments
            else 0
        ),
        warning_has_english=(
            _req_bool_strict(arguments, "warning_has_english") if "warning_has_english" in arguments else None
        ),
        warning_has_chinese=(
            _req_bool_strict(arguments, "warning_has_chinese") if "warning_has_chinese" in arguments else None
        ),
        warning_legible_conspicuous=(
            _req_bool_strict(arguments, "warning_legible_conspicuous")
            if "warning_legible_conspicuous" in arguments
            else None
        ),
        has_identification_marking=(
            _req_bool_strict(arguments, "has_identification_marking")
            if "has_identification_marking" in arguments
            else None
        ),
        identification_has_hk_address=(
            _req_bool_strict(arguments, "identification_has_hk_address")
            if "identification_has_hk_address" in arguments
            else None
        ),
        child_under_4_designated_product=(
            _req_bool_strict(arguments, "child_under_4_designated_product")
            if "child_under_4_designated_product" in arguments
            else None
        ),
        plasticized_material_weight_mg=(
            req_int(arguments, "plasticized_material_weight_mg", min_val=1, max_val=MAX_WEIGHT_MG)
            if "plasticized_material_weight_mg" in arguments
            else None
        ),
        class1_phthalate_weight_mg=(
            req_int(arguments, "class1_phthalate_weight_mg", min_val=0, max_val=MAX_WEIGHT_MG)
            if "class1_phthalate_weight_mg" in arguments
            else None
        ),
        class2_phthalate_weight_mg=(
            req_int(arguments, "class2_phthalate_weight_mg", min_val=0, max_val=MAX_WEIGHT_MG)
            if "class2_phthalate_weight_mg" in arguments
            else None
        ),
        can_be_mouthed=(
            _req_bool_strict(arguments, "can_be_mouthed") if "can_be_mouthed" in arguments else None
        ),
        notice_type=req_enum(arguments, "notice_type", NOTICE_TYPES, default="none"),
        notice_date=(
            _strict_iso_date(arguments["notice_date"], "notice_date").isoformat()
            if "notice_date" in arguments
            else None
        ),
        appeal_filing_date=(
            _strict_iso_date(arguments["appeal_filing_date"], "appeal_filing_date").isoformat()
            if "appeal_filing_date" in arguments
            else None
        ),
        prohibition_duration_months=(
            req_int(arguments, "prohibition_duration_months", min_val=1, max_val=MAX_PROHIBITION_MONTHS)
            if "prohibition_duration_months" in arguments
            else None
        ),
    )


HANDLERS = {"hk_cap456_cap424_safety_eval": handle_hk_cap456_cap424_safety_eval}
