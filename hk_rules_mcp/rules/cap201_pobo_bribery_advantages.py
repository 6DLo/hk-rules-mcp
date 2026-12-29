"""Cap. 201 Prevention of Bribery Ordinance Ceilings & Acceptance of Advantages Notice 2010."""

from __future__ import annotations

from datetime import date
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap201_pobo_eval"
RULE_ID = "cap201.pobo_bribery_advantages"
FACT_FILE = "facts/cap201_pobo_bribery_advantages.json"
STATUTORY_CUTOFFS = {
    "aan_2010_notice": "2010-04-09",
}

MODES = ("offence_penalty", "advantage_permission")
OFFENCE_SECTIONS = ("s3", "s4", "s5", "s6", "s9", "s10")
TRIAL_MODES = ("indictment", "summary")
ADVANTAGE_CATEGORIES = ("gift", "discount", "loan_of_money", "passage", "other_unrestricted")
OFFEROR_RELATIONSHIPS = (
    "relation",
    "tradesman_company_public_terms",
    "close_personal_friend",
    "other_person",
)
OCCASION_TYPES = ("special_occasion", "other_occasion")

TIER3 = "tier3_lean4_proved"
TIER1 = "tier1_official_vectors"

CAP201_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s3_single_ceiling_exact",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s4_s9_indictment_and_summary_exact",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s5_s6_indictment_ten_years",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s10_highest_ceiling_and_s12_3",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_indictment_ge_summary",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_restitution_partition_exact",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_pre_aan_2010_steps_down_tier1",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_unrestricted_or_relation_granted_post_2010",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_friend_gift_limit_exact",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_other_gift_limit_exact",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_loan_30_day_and_amount_gate",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_solicited_gift_or_passage_denied",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_official_dealings_or_subordinate_denied",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_s4_bribery_risk_never_shielded_by_aan",
    "HKRules.Rules.Cap201.PoboBriberyAdvantages.cap201_permission_and_s3_risk_exact",
)

_PENALTY_ONLY_KEYS = frozenset({"offence_section", "trial_mode"})
_ADVANTAGE_ONLY_KEYS = frozenset({
    "advantage_category",
    "offeror_relationship",
    "occasion_type",
    "is_solicited",
    "private_capacity",
    "has_official_dealings",
    "is_subordinate",
    "equal_public_terms",
    "loan_repayment_days",
    "has_special_permission",
    "corrupt_purpose_present",
})
_SHARED_KEYS = frozenset({"mode", "as_of_date", "advantage_value_cents"})
_ALLOWED_KEYS = _SHARED_KEYS | _PENALTY_ONLY_KEYS | _ADVANTAGE_ONLY_KEYS

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Cap. 201 Prevention of Bribery Ordinance (ss. 3, 4, 5, 6, 9, 10, 12) statutory "
            "penalty ceilings (exact integer HK cents and imprisonment months) and Acceptance of "
            "Advantages (Chief Executive's Permission) Notice 2010 (G.N. 1967, effective 2010-04-09) "
            "general-permission checks for prescribed officers (restricted vs unrestricted categories, "
            "HK$3,000/HK$1,500 special vs HK$500/HK$250 other occasions, 30-day loans, solicitation bar, "
            "and corrupt-purpose s. 4 risk). Pre-2010-04-09 advantage queries step down to Tier 1."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: offence_penalty (Cap. 201 s. 12 ceilings) or advantage_permission (AAN 2010 general permission).",
                },
                "as_of_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Strict canonical YYYY-MM-DD date (1900-01-01 to 2100-12-31). Routes AAN 2010 cutoff (2010-04-09).",
                },
                "offence_section": {
                    "type": "string",
                    "enum": list(OFFENCE_SECTIONS),
                    "description": "Required in offence_penalty mode: s3, s4, s5, s6, s9, or s10.",
                },
                "trial_mode": {
                    "type": "string",
                    "enum": list(TRIAL_MODES),
                    "description": "Required in offence_penalty mode: indictment or summary. For s3, s. 12(2) provides one statutory ceiling.",
                },
                "advantage_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100_000_000_000_000,
                    "description": "Value in integer HK cents (bribe/advantage value for ss. 3/4/5/6/9 restitution, unexplained property value for s. 10 s. 12(3), or gift/passage/loan value in AAN 2010 mode). Default 0.",
                },
                "advantage_category": {
                    "type": "string",
                    "enum": list(ADVANTAGE_CATEGORIES),
                    "description": "Required in advantage_permission mode: gift, discount, loan_of_money, passage, or other_unrestricted.",
                },
                "offeror_relationship": {
                    "type": "string",
                    "enum": list(OFFEROR_RELATIONSHIPS),
                    "description": "Required in advantage_permission mode: relation, tradesman_company_public_terms, close_personal_friend, or other_person.",
                },
                "occasion_type": {
                    "type": "string",
                    "enum": list(OCCASION_TYPES),
                    "description": "Occasion type for gifts/passages in advantage_permission mode (default other_occasion).",
                },
                "is_solicited": {
                    "type": "boolean",
                    "description": "True if the prescribed officer solicited the advantage (default false). Barred for gifts/passages from friends/other persons; allowed for permitted loans.",
                },
                "private_capacity": {
                    "type": "boolean",
                    "description": "True if offered strictly in private capacity (default true).",
                },
                "has_official_dealings": {
                    "type": "boolean",
                    "description": "True if offeror has official dealings with officer or department (default false).",
                },
                "is_subordinate": {
                    "type": "boolean",
                    "description": "True if offeror is a subordinate of the officer (default false).",
                },
                "equal_public_terms": {
                    "type": "boolean",
                    "description": "True if offer from tradesman/company is equally available on equal terms to non-prescribed officers (default false).",
                },
                "loan_repayment_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3650,
                    "description": "Loan repayment period in days (default 0; max 30 days under AAN 2010 ss. 5/6).",
                },
                "has_special_permission": {
                    "type": "boolean",
                    "description": "True if the officer holds Chief Executive special permission (default false).",
                },
                "corrupt_purpose_present": {
                    "type": "boolean",
                    "description": "True if advantage is linked to official acts or corrupt inducement (default false). AAN 2010 never shields s. 4 bribery.",
                },
            },
            "required": ["mode", "as_of_date"],
            "additionalProperties": False,
        },
    }
]


def _req_canonical_date(raw: Any, field: str, first_iso: str, last_iso: str) -> date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict canonical YYYY-MM-DD string.")
    day = req_iso_date(raw, field)
    if raw != day.isoformat():
        raise ValueError(f"{field} must match canonical YYYY-MM-DD with no whitespace.")
    if not (first_iso <= raw <= last_iso):
        raise ValueError(f"{field} must be between {first_iso} and {last_iso}.")
    return day


def handle_hk_cap201_pobo_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALLOWED_KEYS
    if extra:
        raise ValueError(f"Unknown arguments: {', '.join(sorted(extra))}.")
    if any(v is None for v in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    aan_cutoff_iso = str(facts["aan_2010_effective_date"])
    first_iso = str(facts["first_allowed_date"])
    last_iso = str(facts["last_allowed_date"])
    max_amount = int(facts["max_amount_cents"])
    max_loan_input = int(facts["max_loan_repayment_days_input"])
    penalties = facts["penalties"]
    restricted_set = frozenset(str(x) for x in facts["restricted_categories"])
    limits = facts["aan_2010_limits"]

    mode = req_enum(arguments, "mode", MODES)
    as_of = _req_canonical_date(arguments.get("as_of_date"), "as_of_date", first_iso, last_iso)
    as_of_iso = as_of.isoformat()
    aan_effective = as_of_iso >= aan_cutoff_iso
    value_cents = req_int(arguments, "advantage_value_cents", default=0, min_val=0, max_val=max_amount)

    notes: list[str] = []

    if mode == "offence_penalty":
        bad = set(arguments.keys()) & _ADVANTAGE_ONLY_KEYS
        if bad:
            raise ValueError(f"Advantage-mode arguments not valid in offence_penalty mode: {', '.join(sorted(bad))}.")
        section = req_enum(arguments, "offence_section", OFFENCE_SECTIONS)
        trial_mode = req_enum(arguments, "trial_mode", TRIAL_MODES)

        spec = penalties[section]
        provision = str(spec["provision"])
        sector_scope = str(spec["sector_scope"])
        trial_applies = bool(spec["trial_mode_applies"])
        if trial_mode == "indictment":
            max_fine = int(spec["indictment_fine_cents"])
            max_months = int(spec["indictment_months"])
        else:
            max_fine = int(spec["summary_fine_cents"])
            max_months = int(spec["summary_months"])

        restitution_kind = str(spec["restitution_kind"])
        if restitution_kind == "mandatory_advantage":
            mandatory_restitution = value_cents
            max_s12_3_order = 0
        else:
            mandatory_restitution = 0
            max_s12_3_order = value_cents

        if section == "s3":
            notes.append(
                "Cap. 201 s. 12(2) sets a single statutory ceiling (HK$100,000 and 1 year) for s. 3 "
                "plus mandatory repayment of the advantage value."
            )
        elif section in ("s5", "s6"):
            notes.append(
                "Under Cap. 201 s. 12(1), bribery relating to public contracts (s. 5) or withdrawal of "
                "tenders (s. 6) carries up to 10 years' imprisonment and HK$500,000 on indictment "
                "(not 7 years), or 3 years and HK$100,000 (Level 6) summarily."
            )
        elif section == "s10":
            notes.append(
                "Under Cap. 201 s. 12(1) and s. 12(3), a s. 10 unexplained property offence carries "
                "HK$1,000,000 / 10 years on indictment or HK$500,000 / 3 years summarily, plus a "
                "discretionary s. 12(3) payment order up to the unexplained value."
            )

        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": mode,
            "as_of_date": as_of_iso,
            "aan_2010_effective": aan_effective,
            "offence_section": section,
            "trial_mode": trial_mode,
            "penalty_provision": provision,
            "sector_scope": sector_scope,
            "trial_mode_applies": trial_applies,
            "max_fine_cents": max_fine,
            "max_imprisonment_months": max_months,
            "advantage_value_cents": value_cents,
            "mandatory_restitution_cents": mandatory_restitution,
            "max_unexplained_property_order_cents": max_s12_3_order,
            "advantage_category": None,
            "is_restricted_category": None,
            "offeror_relationship": None,
            "occasion_type": None,
            "applicable_limit_cents": None,
            "exceeds_monetary_limit": None,
            "loan_repayment_days_limit": None,
            "loan_repayment_exceeds_limit": None,
            "general_permission_granted": None,
            "special_permission_required": None,
            "s3_offence_risk": None,
            "s4_bribery_risk": None,
            "denial_reasons": [],
            "scope_note": (
                "Clean-room evaluation of Cap. 201 Prevention of Bribery Ordinance (ss. 3, 4, 5, 6, 9, 10, 12) "
                "penalty ceilings and AAN 2010 (G.N. 1967) general permission thresholds. Does not assess "
                "evidential sufficiency, sentencing discounts, or prosecutorial discretion."
            ),
            "notes": notes,
            "verification_tier": TIER3,
            "lean_theorems": list(CAP201_LEAN_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    bad = set(arguments.keys()) & _PENALTY_ONLY_KEYS
    if bad:
        raise ValueError(f"Penalty-mode arguments not valid in advantage_permission mode: {', '.join(sorted(bad))}.")

    category = req_enum(arguments, "advantage_category", ADVANTAGE_CATEGORIES)
    relationship = req_enum(arguments, "offeror_relationship", OFFEROR_RELATIONSHIPS)
    occasion = req_enum(arguments, "occasion_type", OCCASION_TYPES) if "occasion_type" in arguments else "other_occasion"
    is_solicited = req_bool(arguments, "is_solicited", default=False)
    private_capacity = req_bool(arguments, "private_capacity", default=True)
    official_dealings = req_bool(arguments, "has_official_dealings", default=False)
    is_subordinate = req_bool(arguments, "is_subordinate", default=False)
    equal_public_terms = req_bool(arguments, "equal_public_terms", default=False)
    loan_days = req_int(arguments, "loan_repayment_days", default=0, min_val=0, max_val=max_loan_input)
    has_special = req_bool(arguments, "has_special_permission", default=False)
    corrupt_purpose = req_bool(arguments, "corrupt_purpose_present", default=False)

    is_restricted = category in restricted_set
    denial_reasons: list[str] = []
    applicable_limit: int | None = None
    exceeds_limit = False
    loan_days_limit: int | None = None
    loan_days_exceeds = False
    tier = TIER3

    if not aan_effective:
        denial_reasons.append("pre_aan_2010_notice_cutoff")
        tier = TIER1
        notes.append(
            f"as_of_date precedes {aan_cutoff_iso} (Acceptance of Advantages Notice 2010 commencement); "
            "general-permission thresholds are not applied and verification_tier steps down to Tier 1."
        )
    elif not is_restricted:
        # Unrestricted category under AAN 2010 general permission
        pass
    elif relationship == "relation":
        # AAN 2010 s. 3: unrestricted for defined relations
        pass
    elif relationship == "tradesman_company_public_terms":
        if not private_capacity:
            denial_reasons.append("not_private_capacity")
        if official_dealings:
            denial_reasons.append("official_dealings_present")
        if not equal_public_terms:
            denial_reasons.append("not_equal_public_terms")
    else:
        if not private_capacity:
            denial_reasons.append("not_private_capacity")
        if official_dealings:
            denial_reasons.append("official_dealings_present")
        if is_subordinate:
            denial_reasons.append("subordinate_offeror")

        if category == "discount":
            denial_reasons.append("discount_not_covered_by_friend_or_other_permission")
        elif category in ("gift", "passage"):
            if is_solicited:
                denial_reasons.append("solicited_gift_or_passage_barred")
            if relationship == "close_personal_friend":
                applicable_limit = (
                    int(limits["close_personal_friend_special_cents"])
                    if occasion == "special_occasion"
                    else int(limits["close_personal_friend_other_cents"])
                )
            else:
                applicable_limit = (
                    int(limits["other_person_special_cents"])
                    if occasion == "special_occasion"
                    else int(limits["other_person_other_cents"])
                )
            exceeds_limit = value_cents > applicable_limit
            if exceeds_limit:
                denial_reasons.append("exceeds_monetary_limit")
        else:
            # loan_of_money: may solicit or accept on any occasion up to limit & 30-day repayment
            loan_days_limit = int(limits["loan_repayment_max_days"])
            applicable_limit = (
                int(limits["close_personal_friend_loan_cents"])
                if relationship == "close_personal_friend"
                else int(limits["other_person_loan_cents"])
            )
            exceeds_limit = value_cents > applicable_limit
            loan_days_exceeds = loan_days > loan_days_limit
            if exceeds_limit:
                denial_reasons.append("exceeds_monetary_limit")
            if loan_days_exceeds:
                denial_reasons.append("loan_repayment_exceeds_30_days")

    denial_reasons.sort()
    general_granted = len(denial_reasons) == 0
    special_required = not general_granted
    s3_risk = (not general_granted) and (not has_special)
    s4_risk = corrupt_purpose

    if corrupt_purpose:
        notes.append(
            "AAN 2010 general permission shields Cap. 201 s. 3 only and never excuses corrupt bribery "
            "under Cap. 201 s. 4 (or ss. 5, 6, 8, 9)."
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": mode,
        "as_of_date": as_of_iso,
        "aan_2010_effective": aan_effective,
        "offence_section": None,
        "trial_mode": None,
        "penalty_provision": None,
        "sector_scope": None,
        "trial_mode_applies": None,
        "max_fine_cents": None,
        "max_imprisonment_months": None,
        "advantage_value_cents": value_cents,
        "mandatory_restitution_cents": 0,
        "max_unexplained_property_order_cents": 0,
        "advantage_category": category,
        "is_restricted_category": is_restricted,
        "offeror_relationship": relationship,
        "occasion_type": occasion,
        "applicable_limit_cents": applicable_limit,
        "exceeds_monetary_limit": exceeds_limit,
        "loan_repayment_days_limit": loan_days_limit,
        "loan_repayment_exceeds_limit": loan_days_exceeds,
        "general_permission_granted": general_granted,
        "special_permission_required": special_required,
        "s3_offence_risk": s3_risk,
        "s4_bribery_risk": s4_risk,
        "denial_reasons": denial_reasons,
        "scope_note": (
            "Clean-room evaluation of Cap. 201 Prevention of Bribery Ordinance (ss. 3, 4, 5, 6, 9, 10, 12) "
            "penalty ceilings and AAN 2010 (G.N. 1967) general permission thresholds. Does not assess "
            "evidential sufficiency, departmental rules, or prosecutorial discretion."
        ),
        "notes": notes,
        "verification_tier": tier,
        "lean_theorems": list(CAP201_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_cap201_pobo_eval}
