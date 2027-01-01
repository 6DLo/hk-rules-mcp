"""Cap. 571 Part V SFC licensing, Type 13 depositary, RO gates, s. 194 ceiling & CPT hours."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
TOOL = "hk_cap571_licensing_cpt_ro_eval"
RULE_ID = "sfo.cap571.part_v_licensing_cpt_ro"
FACT_FILE = "facts/cap571_sfc_licensing_cpt_ro.json"
CPT_FACT_FILE = "facts/cap571_sfc_cpt_guidelines.json"

_FACTS = load_fact_json(FACT_FILE)
_CPT_FACTS = load_fact_json(CPT_FACT_FILE)

_COMMENCEMENT = _FACTS["commencement_dates"]
_RO_REQ = _FACTS["ro_requirements"]
_S194 = _FACTS["s194_penalty"]
_CPT_POST = _CPT_FACTS["cpt_post_2022"]
_CPT_PRE = _CPT_FACTS["cpt_pre_2022"]

PART_V_BASE_CUTOFF: str = str(_COMMENCEMENT["part_v_base"])
TYPE_10_CUTOFF: str = str(_COMMENCEMENT["type_10"])
TYPE_13_CUTOFF: str = str(_COMMENCEMENT["type_13"])
CPT_2022_CUTOFF: str = str(_CPT_FACTS["cpt_revised_regime"])

STATUTORY_CUTOFFS = {
    "cap571_type10_cra_2011": TYPE_10_CUTOFF,
    "cap571_cpt_revised_2022": CPT_2022_CUTOFF,
    "cap571_type13_depositary_2024": TYPE_13_CUTOFF,
}

NOT_YET_COMMENCED_RAS: frozenset[int] = frozenset(int(x) for x in _FACTS["not_yet_commenced_ra_types"])
MIN_RA_TYPE: int = int(_FACTS["min_ra_type"])
MAX_RA_TYPE: int = int(_FACTS["max_ra_type"])
MIN_ROS_PER_RA: int = int(_RO_REQ["min_ros_per_ra"])
MIN_ED_ROS_PER_RA: int = int(_RO_REQ["min_executive_director_ros_per_ra"])
MIN_HK_RESIDENT_ROS_PER_RA: int = int(_CPT_FACTS["min_hk_resident_ros_per_ra"])
PRE_2022_EXCLUDED_RA_TYPE: int = int(_CPT_FACTS["pre_2022_excluded_ra_type"])

S194_FIXED_CEILING_CENTS: int = int(_S194["fixed_ceiling_cents"])
S194_PROFIT_LOSS_MULTIPLIER: int = int(_S194["profit_loss_multiplier"])

CPT_LR_TOTAL_TENTHS: int = int(_CPT_POST["lr_total_hours_tenths"])
CPT_RO_TOTAL_TENTHS: int = int(_CPT_POST["ro_total_hours_tenths"])
CPT_MIN_DIRECT_TENTHS: int = int(_CPT_POST["min_directly_relevant_hours_tenths"])
CPT_MIN_ETHICS_OR_COMP_TENTHS: int = int(_CPT_POST["min_ethics_or_compliance_hours_tenths"])
CPT_RO_ADDITIONAL_REG_COMP_TENTHS: int = int(_CPT_POST["ro_additional_regulatory_compliance_hours_tenths"])
CPT_NEW_JOINER_ETHICS_TENTHS: int = int(_CPT_POST["new_joiner_ethics_hours_tenths"])
CPT_PRE_2022_PER_GROUP_TENTHS: int = int(_CPT_PRE["hours_per_competence_group_tenths"])

MAX_RA_COUNT: int = int(_FACTS["max_ra_count"])
MAX_RO_COUNT: int = int(_FACTS["max_ro_count"])
MAX_AMOUNT_CENTS: int = int(_FACTS["max_amount_cents"])
MAX_CPT_HOURS_TENTHS: int = int(_CPT_FACTS["max_cpt_hours_tenths"])

FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
TIER1 = "tier1_official_vectors"
TIER3 = "tier3_lean4_proved"
CPT_GROUP_WARNING = (
    "Pre-2022 CPT applied per competence group (excluding Type 7), not per RA; "
    "pass cpt_competence_group_count explicitly for Tier 3 exactness."
)

ENTITY_TYPES = ("licensed_corporation", "registered_institution")
INDIVIDUAL_ROLES = ("none", "licensed_representative", "responsible_officer")

CAP571_LICENSING_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.LicensingCptRo.ra_1_to_9_commenced_from_2003",
    "HKRules.Rules.SFC.LicensingCptRo.ra_10_commences_2011_06_01",
    "HKRules.Rules.SFC.LicensingCptRo.ra_11_12_not_yet_commenced",
    "HKRules.Rules.SFC.LicensingCptRo.ra_13_commences_2024_10_02",
    "HKRules.Rules.SFC.LicensingCptRo.s114_breach_iff_commenced_and_unlicensed",
    "HKRules.Rules.SFC.LicensingCptRo.s115_requires_s114_breach",
    "HKRules.Rules.SFC.LicensingCptRo.ro_gate_exempt_for_ri_or_uncommenced",
    "HKRules.Rules.SFC.LicensingCptRo.ro_statutory_s125_iff",
    "HKRules.Rules.SFC.LicensingCptRo.ro_all_gates_implies_s125_and_hk_resident",
    "HKRules.Rules.SFC.LicensingCptRo.s194_ceiling_ge_fixed_10m_and_3x",
    "HKRules.Rules.SFC.LicensingCptRo.s194_binding_limb_exact",
    "HKRules.Rules.SFC.LicensingCptRo.s194_ceiling_monotone_in_profit_loss",
    "HKRules.Rules.SFC.LicensingCptRo.s194_penalty_exempt_when_uncommenced",
    "HKRules.Rules.SFC.LicensingCptRo.s194_excess_conservation",
    "HKRules.Rules.SFC.LicensingCptRo.cpt_pre_2022_per_competence_group_and_type7_excluded",
    "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_lr_vs_ro_required_hours",
    "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_ro_requires_2h_reg_compliance",
    "HKRules.Rules.SFC.LicensingCptRo.cpt_post_2022_new_joiner_requires_2h_ethics",
    "HKRules.Rules.SFC.LicensingCptRo.overall_compliant_iff_no_reasons",
)

_ALLOWED_KEYS = frozenset({
    "evaluation_date",
    "regulated_activity_type",
    "entity_type",
    "has_sfc_licence_or_registration",
    "active_marketing_from_outside_hk",
    "ro_count",
    "executive_director_ro_count",
    "unapproved_executive_director_count",
    "hk_resident_ro_count",
    "profit_gained_or_loss_avoided_cents",
    "proposed_penalty_cents",
    "individual_role",
    "licensed_ra_count",
    "cpt_competence_group_count",
    "is_new_joiner",
    "cpt_total_hours_tenths",
    "cpt_directly_relevant_hours_tenths",
    "cpt_ethics_hours_tenths",
    "cpt_regulatory_compliance_hours_tenths",
})

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluate Hong Kong Cap. 571 Part V (ss. 114-126) SFC regulated activity licensing gates "
            "(Types 1-13 including Type 13 depositary effective 2024-10-02 and uncommenced Types 11-12), "
            "Responsible Officer requirements (>=2 ROs, >=1 ED, zero unapproved EDs, >=1 HK-resident RO policy), "
            "s. 194(2)/s. 196(2) pecuniary penalty ceiling max(HK$10M, 3x profit/loss avoided), and "
            "non-statutory SFC CPT hours (pre-2022 5h/competence-group excl. Type 7 vs post-2022 eff. 2022-01-01: "
            "10h LR / 12h RO). All money in integer HK cents and hours in integer tenths."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "evaluation_date",
                "regulated_activity_type",
                "entity_type",
            ],
            "properties": {
                "evaluation_date": {"type": "string", "format": "date"},
                "regulated_activity_type": {
                    "type": "integer",
                    "minimum": MIN_RA_TYPE,
                    "maximum": MAX_RA_TYPE,
                },
                "entity_type": {"type": "string", "enum": list(ENTITY_TYPES)},
                "has_sfc_licence_or_registration": {"type": "boolean", "default": True},
                "active_marketing_from_outside_hk": {"type": "boolean", "default": False},
                "ro_count": {"type": "integer", "minimum": 0, "maximum": MAX_RO_COUNT, "default": 0},
                "executive_director_ro_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RO_COUNT,
                    "default": 0,
                },
                "unapproved_executive_director_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RO_COUNT,
                    "default": 0,
                },
                "hk_resident_ro_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RO_COUNT,
                    "default": 0,
                },
                "profit_gained_or_loss_avoided_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                },
                "proposed_penalty_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                },
                "individual_role": {
                    "type": "string",
                    "enum": list(INDIVIDUAL_ROLES),
                    "default": "none",
                },
                "licensed_ra_count": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_RA_COUNT,
                    "default": 1,
                },
                "cpt_competence_group_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RA_COUNT,
                    "description": (
                        "Optional explicit pre-2022 CPT competence group count (0..13). "
                        "When supplied it overrides licensed_ra_count directly. "
                        "Omit to exclude Type 7 only when licensed_ra_count == 1 (0 groups) "
                        "or infer from licensed_ra_count (licensed_ra_count - 1 for Type 7 with >1 RA; "
                        "steps down to tier1_official_vectors when inferred)."
                    ),
                },
                "is_new_joiner": {"type": "boolean", "default": False},
                "cpt_total_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPT_HOURS_TENTHS,
                    "default": 0,
                },
                "cpt_directly_relevant_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPT_HOURS_TENTHS,
                    "default": 0,
                },
                "cpt_ethics_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPT_HOURS_TENTHS,
                    "default": 0,
                },
                "cpt_regulatory_compliance_hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CPT_HOURS_TENTHS,
                    "default": 0,
                },
            },
        },
    }
]


def _req_strict_iso_date(arguments: dict[str, Any], field: str) -> str:
    raw = arguments.get(field)
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string.")
    parsed = req_iso_date(raw, field)
    canonical = parsed.isoformat()
    if raw != canonical or not (FIRST_DATE <= canonical <= LAST_DATE):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD date within {FIRST_DATE}..{LAST_DATE}.")
    return canonical


def _commencement_date_for_ra(ra_type: int) -> str | None:
    if ra_type in NOT_YET_COMMENCED_RAS:
        return None
    if 1 <= ra_type <= 9:
        return PART_V_BASE_CUTOFF
    if ra_type == 10:
        return TYPE_10_CUTOFF
    if ra_type == 13:
        return TYPE_13_CUTOFF
    raise ValueError(f"Unsupported regulated_activity_type: {ra_type}")


def eval_cap571_licensing_cpt_ro(
    *,
    evaluation_date: str,
    regulated_activity_type: int,
    entity_type: str,
    has_sfc_licence_or_registration: bool = True,
    active_marketing_from_outside_hk: bool = False,
    ro_count: int = 0,
    executive_director_ro_count: int = 0,
    unapproved_executive_director_count: int = 0,
    hk_resident_ro_count: int = 0,
    profit_gained_or_loss_avoided_cents: int = 0,
    proposed_penalty_cents: int = 0,
    individual_role: str = "none",
    licensed_ra_count: int = 1,
    cpt_competence_group_count: int | None = None,
    is_new_joiner: bool = False,
    cpt_total_hours_tenths: int = 0,
    cpt_directly_relevant_hours_tenths: int = 0,
    cpt_ethics_hours_tenths: int = 0,
    cpt_regulatory_compliance_hours_tenths: int = 0,
) -> dict[str, Any]:
    eval_iso = _req_strict_iso_date({"evaluation_date": evaluation_date}, "evaluation_date")
    if isinstance(regulated_activity_type, bool) or not isinstance(regulated_activity_type, int):
        raise ValueError("regulated_activity_type must be an integer.")
    if not (MIN_RA_TYPE <= regulated_activity_type <= MAX_RA_TYPE):
        raise ValueError(f"regulated_activity_type must be between {MIN_RA_TYPE} and {MAX_RA_TYPE}.")
    if entity_type not in ENTITY_TYPES:
        raise ValueError(f"entity_type must be one of {ENTITY_TYPES}.")
    if individual_role not in INDIVIDUAL_ROLES:
        raise ValueError(f"individual_role must be one of {INDIVIDUAL_ROLES}.")
    for bname, bval in (
        ("has_sfc_licence_or_registration", has_sfc_licence_or_registration),
        ("active_marketing_from_outside_hk", active_marketing_from_outside_hk),
        ("is_new_joiner", is_new_joiner),
    ):
        if not isinstance(bval, bool):
            raise ValueError(f"{bname} must be a boolean.")
    for name, val, lo, hi in (
        ("ro_count", ro_count, 0, MAX_RO_COUNT),
        ("executive_director_ro_count", executive_director_ro_count, 0, MAX_RO_COUNT),
        ("unapproved_executive_director_count", unapproved_executive_director_count, 0, MAX_RO_COUNT),
        ("hk_resident_ro_count", hk_resident_ro_count, 0, MAX_RO_COUNT),
        ("profit_gained_or_loss_avoided_cents", profit_gained_or_loss_avoided_cents, 0, MAX_AMOUNT_CENTS),
        ("proposed_penalty_cents", proposed_penalty_cents, 0, MAX_AMOUNT_CENTS),
        ("licensed_ra_count", licensed_ra_count, 1, MAX_RA_COUNT),
        ("cpt_total_hours_tenths", cpt_total_hours_tenths, 0, MAX_CPT_HOURS_TENTHS),
        ("cpt_directly_relevant_hours_tenths", cpt_directly_relevant_hours_tenths, 0, MAX_CPT_HOURS_TENTHS),
        ("cpt_ethics_hours_tenths", cpt_ethics_hours_tenths, 0, MAX_CPT_HOURS_TENTHS),
        ("cpt_regulatory_compliance_hours_tenths", cpt_regulatory_compliance_hours_tenths, 0, MAX_CPT_HOURS_TENTHS),
    ):
        if isinstance(val, bool) or not isinstance(val, int) or not (lo <= val <= hi):
            raise ValueError(f"{name} must be an integer between {lo} and {hi}.")
    if cpt_competence_group_count is not None:
        if (
            isinstance(cpt_competence_group_count, bool)
            or not isinstance(cpt_competence_group_count, int)
            or not (0 <= cpt_competence_group_count <= MAX_RA_COUNT)
        ):
            raise ValueError(f"cpt_competence_group_count must be an integer between 0 and {MAX_RA_COUNT}.")

    if executive_director_ro_count > ro_count:
        raise ValueError("executive_director_ro_count cannot exceed ro_count.")
    if hk_resident_ro_count > ro_count:
        raise ValueError("hk_resident_ro_count cannot exceed ro_count.")
    if cpt_directly_relevant_hours_tenths > cpt_total_hours_tenths:
        raise ValueError("cpt_directly_relevant_hours_tenths cannot exceed cpt_total_hours_tenths.")
    if cpt_ethics_hours_tenths + cpt_regulatory_compliance_hours_tenths > cpt_total_hours_tenths:
        raise ValueError(
            "cpt_ethics_hours_tenths + cpt_regulatory_compliance_hours_tenths cannot exceed cpt_total_hours_tenths."
        )

    # 1. Schedule 5 / Part V regulated activity commencement & licensing gate
    comm_date = _commencement_date_for_ra(regulated_activity_type)
    ra_commenced = comm_date is not None and eval_iso >= comm_date
    ra_status = "commenced" if ra_commenced else "not_yet_commenced"
    type13_regime_active = eval_iso >= TYPE_13_CUTOFF
    if not ra_commenced:
        licensing_regime = "not_yet_commenced"
    elif entity_type == "registered_institution":
        licensing_regime = "cap571_s119_registered_institution"
    else:
        licensing_regime = "cap571_s116_licensed_corporation"

    s114_unlicensed_breach = ra_commenced and not has_sfc_licence_or_registration
    s115_active_marketing_caught = s114_unlicensed_breach and active_marketing_from_outside_hk

    # 2. RO gates (s. 125 statutory + SFC Licensing Handbook HK-resident RO policy)
    ro_gate_applicable = ra_commenced and entity_type == "licensed_corporation"
    if ro_gate_applicable:
        ro_count_ok = ro_count >= MIN_ROS_PER_RA
        ed_ro_ok = executive_director_ro_count >= MIN_ED_ROS_PER_RA
        unapproved_ed_ok = unapproved_executive_director_count == 0
        hk_resident_ro_ok = hk_resident_ro_count >= MIN_HK_RESIDENT_ROS_PER_RA
        ro_shortfall = max(0, MIN_ROS_PER_RA - ro_count)
        ed_ro_shortfall = max(0, MIN_ED_ROS_PER_RA - executive_director_ro_count)
        hk_resident_ro_shortfall = max(0, MIN_HK_RESIDENT_ROS_PER_RA - hk_resident_ro_count)
    else:
        ro_count_ok = True
        ed_ro_ok = True
        unapproved_ed_ok = True
        hk_resident_ro_ok = True
        ro_shortfall = 0
        ed_ro_shortfall = 0
        hk_resident_ro_shortfall = 0

    ro_statutory_s125_compliant = ro_count_ok and ed_ro_ok and unapproved_ed_ok
    ro_all_gates_compliant = ro_statutory_s125_compliant and hk_resident_ro_ok

    # 3. Disciplinary pecuniary penalty ceiling (s. 194(2) / s. 196(2))
    penalty_provision = (
        "s196_2_registered_institution"
        if entity_type == "registered_institution"
        else "s194_2_licensed_person"
    )
    three_times_profit_loss_cents = S194_PROFIT_LOSS_MULTIPLIER * profit_gained_or_loss_avoided_cents
    statutory_penalty_ceiling_cents = max(S194_FIXED_CEILING_CENTS, three_times_profit_loss_cents)
    penalty_binding_limb = (
        "three_times_profit_or_loss_avoided"
        if three_times_profit_loss_cents > S194_FIXED_CEILING_CENTS
        else "fixed_hkd_10m_floor"
    )
    penalty_gate_applicable = ra_commenced
    if penalty_gate_applicable:
        penalty_within_statutory_cap = proposed_penalty_cents <= statutory_penalty_ceiling_cents
        penalty_excess_cents = max(0, proposed_penalty_cents - statutory_penalty_ceiling_cents)
    else:
        penalty_within_statutory_cap = True
        penalty_excess_cents = 0

    # 4. SFC CPT Guidelines (non-statutory; revised regime effective 2022-01-01)
    cpt_effective_groups = 0
    cpt_group_inferred = False
    if individual_role == "none" or not ra_commenced:
        cpt_regime = "not_applicable"
        cpt_req_total = 0
        cpt_req_direct = 0
        cpt_req_ec = 0
        cpt_req_ro_reg = 0
        cpt_req_nj_eth = 0
        cpt_total_shortfall = 0
        cpt_direct_shortfall = 0
        cpt_ec_shortfall = 0
        cpt_ro_reg_shortfall = 0
        cpt_nj_eth_shortfall = 0
    elif eval_iso < CPT_2022_CUTOFF:
        if cpt_competence_group_count is not None:
            cpt_regime = "pre_2022_per_competence_group"
            cpt_effective_groups = cpt_competence_group_count
            cpt_group_inferred = False
        elif regulated_activity_type == PRE_2022_EXCLUDED_RA_TYPE and licensed_ra_count == 1:
            cpt_regime = "pre_2022_type7_excluded"
            cpt_effective_groups = 0
            cpt_group_inferred = False
        elif regulated_activity_type == PRE_2022_EXCLUDED_RA_TYPE:
            cpt_regime = "pre_2022_per_competence_group"
            cpt_effective_groups = licensed_ra_count - 1
            cpt_group_inferred = True
        else:
            cpt_regime = "pre_2022_per_competence_group"
            cpt_effective_groups = licensed_ra_count
            cpt_group_inferred = licensed_ra_count > 1
        cpt_req_total = CPT_PRE_2022_PER_GROUP_TENTHS * cpt_effective_groups
        cpt_req_direct = 0
        cpt_req_ec = 0
        cpt_req_ro_reg = 0
        cpt_req_nj_eth = 0
        cpt_total_shortfall = max(0, cpt_req_total - cpt_total_hours_tenths)
        cpt_direct_shortfall = 0
        cpt_ec_shortfall = 0
        cpt_ro_reg_shortfall = 0
        cpt_nj_eth_shortfall = 0
    else:
        cpt_regime = "post_2022_flat_hours"
        is_ro = individual_role == "responsible_officer"
        cpt_req_total = CPT_RO_TOTAL_TENTHS if is_ro else CPT_LR_TOTAL_TENTHS
        cpt_req_direct = CPT_MIN_DIRECT_TENTHS
        cpt_req_ec = (
            CPT_MIN_ETHICS_OR_COMP_TENTHS + CPT_RO_ADDITIONAL_REG_COMP_TENTHS
            if is_ro
            else CPT_MIN_ETHICS_OR_COMP_TENTHS
        )
        cpt_req_ro_reg = CPT_RO_ADDITIONAL_REG_COMP_TENTHS if is_ro else 0
        cpt_req_nj_eth = CPT_NEW_JOINER_ETHICS_TENTHS if is_new_joiner else 0

        combined_ec = cpt_ethics_hours_tenths + cpt_regulatory_compliance_hours_tenths
        cpt_total_shortfall = max(0, cpt_req_total - cpt_total_hours_tenths)
        cpt_direct_shortfall = max(0, cpt_req_direct - cpt_directly_relevant_hours_tenths)
        cpt_ec_shortfall = max(0, cpt_req_ec - combined_ec)
        cpt_ro_reg_shortfall = max(0, cpt_req_ro_reg - cpt_regulatory_compliance_hours_tenths)
        cpt_nj_eth_shortfall = max(0, cpt_req_nj_eth - cpt_ethics_hours_tenths)

    cpt_compliant = (
        cpt_total_shortfall == 0
        and cpt_direct_shortfall == 0
        and cpt_ec_shortfall == 0
        and cpt_ro_reg_shortfall == 0
        and cpt_nj_eth_shortfall == 0
    )

    verification_tier = TIER1 if cpt_group_inferred else TIER3
    cpt_group_warning = CPT_GROUP_WARNING if cpt_group_inferred else None

    # 5. Deterministic non-compliance reasons & overall status
    reasons: list[str] = []
    if s114_unlicensed_breach:
        reasons.append("s114_unlicensed_regulated_activity")
    if s115_active_marketing_caught:
        reasons.append("s115_active_marketing_without_licence")
    if ro_gate_applicable and not ro_count_ok:
        reasons.append("s125_insufficient_ros_min_2")
    if ro_gate_applicable and not ed_ro_ok:
        reasons.append("s125_missing_executive_director_ro")
    if ro_gate_applicable and not unapproved_ed_ok:
        reasons.append("s125_unapproved_executive_director")
    if ro_gate_applicable and not hk_resident_ro_ok:
        reasons.append("sfc_policy_missing_hk_resident_ro")
    if penalty_gate_applicable and not penalty_within_statutory_cap:
        reasons.append(
            "s196_penalty_exceeds_statutory_ceiling"
            if entity_type == "registered_institution"
            else "s194_penalty_exceeds_statutory_ceiling"
        )
    if cpt_total_shortfall > 0:
        reasons.append("cpt_total_hours_shortfall")
    if cpt_direct_shortfall > 0:
        reasons.append("cpt_directly_relevant_shortfall")
    if cpt_ec_shortfall > 0:
        reasons.append("cpt_ethics_or_compliance_shortfall")
    if cpt_ro_reg_shortfall > 0:
        reasons.append("cpt_ro_regulatory_compliance_shortfall")
    if cpt_nj_eth_shortfall > 0:
        reasons.append("cpt_new_joiner_ethics_shortfall")

    overall_compliant = len(reasons) == 0

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "evaluation_date": eval_iso,
        "regulated_activity_type": regulated_activity_type,
        "ra_commencement_date": comm_date,
        "ra_status": ra_status,
        "type13_regime_active": type13_regime_active,
        "entity_type": entity_type,
        "licensing_regime": licensing_regime,
        "has_sfc_licence_or_registration": has_sfc_licence_or_registration,
        "active_marketing_from_outside_hk": active_marketing_from_outside_hk,
        "s114_unlicensed_breach": s114_unlicensed_breach,
        "s115_active_marketing_caught": s115_active_marketing_caught,
        "ro_gate_applicable": ro_gate_applicable,
        "ro_count_ok": ro_count_ok,
        "ed_ro_ok": ed_ro_ok,
        "unapproved_ed_ok": unapproved_ed_ok,
        "hk_resident_ro_ok": hk_resident_ro_ok,
        "ro_shortfall": ro_shortfall,
        "ed_ro_shortfall": ed_ro_shortfall,
        "hk_resident_ro_shortfall": hk_resident_ro_shortfall,
        "ro_statutory_s125_compliant": ro_statutory_s125_compliant,
        "ro_all_gates_compliant": ro_all_gates_compliant,
        "penalty_provision": penalty_provision,
        "penalty_gate_applicable": penalty_gate_applicable,
        "profit_gained_or_loss_avoided_cents": profit_gained_or_loss_avoided_cents,
        "three_times_profit_loss_cents": three_times_profit_loss_cents,
        "statutory_penalty_ceiling_cents": statutory_penalty_ceiling_cents,
        "penalty_binding_limb": penalty_binding_limb,
        "proposed_penalty_cents": proposed_penalty_cents,
        "penalty_within_statutory_cap": penalty_within_statutory_cap,
        "penalty_excess_cents": penalty_excess_cents,
        "individual_role": individual_role,
        "licensed_ra_count": licensed_ra_count,
        "cpt_competence_group_count": cpt_competence_group_count,
        "cpt_effective_competence_groups": cpt_effective_groups,
        "cpt_group_count_inferred": cpt_group_inferred,
        "cpt_competence_group_warning": cpt_group_warning,
        "is_new_joiner": is_new_joiner,
        "cpt_regime": cpt_regime,
        "cpt_required_total_tenths": cpt_req_total,
        "cpt_required_directly_relevant_tenths": cpt_req_direct,
        "cpt_required_ethics_or_compliance_tenths": cpt_req_ec,
        "cpt_required_ro_regulatory_compliance_tenths": cpt_req_ro_reg,
        "cpt_required_new_joiner_ethics_tenths": cpt_req_nj_eth,
        "cpt_total_shortfall_tenths": cpt_total_shortfall,
        "cpt_directly_relevant_shortfall_tenths": cpt_direct_shortfall,
        "cpt_ethics_or_compliance_shortfall_tenths": cpt_ec_shortfall,
        "cpt_ro_reg_compliance_shortfall_tenths": cpt_ro_reg_shortfall,
        "cpt_new_joiner_ethics_shortfall_tenths": cpt_nj_eth_shortfall,
        "cpt_compliant": cpt_compliant,
        "overall_compliant": overall_compliant,
        "non_compliance_reasons": reasons,
        "verification_tier": verification_tier,
        "lean_theorems": list(CAP571_LICENSING_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(CPT_FACT_FILE)],
        "scope_note": (
            "Cap. 571 Part V ss. 114-126 licensing gates, Schedule 5 RA commencement "
            "(incl. Type 13 eff. 2024-10-02; Types 11-12 not yet commenced), and s. 194(2)/s. 196(2) "
            "penalty ceilings are statutory. HK-resident RO policy and CPT hours (pre-2022 5h/competence-group "
            "excl. Type 7; post-2022 eff. 2022-01-01) derive from non-statutory SFC Guidelines and Licensing Handbook."
        ),
    }


def handle_cap571_licensing_cpt_ro(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if extra:
        raise ValueError(f"Unsupported argument(s): {', '.join(extra)}")
    eval_date = _req_strict_iso_date(arguments, "evaluation_date")
    ra_type = req_int(arguments, "regulated_activity_type", min_val=MIN_RA_TYPE, max_val=MAX_RA_TYPE)
    entity_type = req_enum(arguments, "entity_type", ENTITY_TYPES)
    has_lic = req_bool(arguments, "has_sfc_licence_or_registration", default=True)
    active_mkt = req_bool(arguments, "active_marketing_from_outside_hk", default=False)
    ro_count = req_int(arguments, "ro_count", default=0, min_val=0, max_val=MAX_RO_COUNT)
    ed_ro_count = req_int(arguments, "executive_director_ro_count", default=0, min_val=0, max_val=MAX_RO_COUNT)
    unapp_ed_count = req_int(arguments, "unapproved_executive_director_count", default=0, min_val=0, max_val=MAX_RO_COUNT)
    hk_ro_count = req_int(arguments, "hk_resident_ro_count", default=0, min_val=0, max_val=MAX_RO_COUNT)
    profit_loss = req_int(arguments, "profit_gained_or_loss_avoided_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    proposed_pen = req_int(arguments, "proposed_penalty_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    ind_role = req_enum(arguments, "individual_role", INDIVIDUAL_ROLES, default="none")
    lic_ra_count = req_int(arguments, "licensed_ra_count", default=1, min_val=1, max_val=MAX_RA_COUNT)
    if "cpt_competence_group_count" in arguments:
        group_count: int | None = req_int(
            arguments,
            "cpt_competence_group_count",
            min_val=0,
            max_val=MAX_RA_COUNT,
        )
    else:
        group_count = None
    is_nj = req_bool(arguments, "is_new_joiner", default=False)
    cpt_total = req_int(arguments, "cpt_total_hours_tenths", default=0, min_val=0, max_val=MAX_CPT_HOURS_TENTHS)
    cpt_direct = req_int(arguments, "cpt_directly_relevant_hours_tenths", default=0, min_val=0, max_val=MAX_CPT_HOURS_TENTHS)
    cpt_ethics = req_int(arguments, "cpt_ethics_hours_tenths", default=0, min_val=0, max_val=MAX_CPT_HOURS_TENTHS)
    cpt_reg = req_int(arguments, "cpt_regulatory_compliance_hours_tenths", default=0, min_val=0, max_val=MAX_CPT_HOURS_TENTHS)

    return eval_cap571_licensing_cpt_ro(
        evaluation_date=eval_date,
        regulated_activity_type=ra_type,
        entity_type=entity_type,
        has_sfc_licence_or_registration=has_lic,
        active_marketing_from_outside_hk=active_mkt,
        ro_count=ro_count,
        executive_director_ro_count=ed_ro_count,
        unapproved_executive_director_count=unapp_ed_count,
        hk_resident_ro_count=hk_ro_count,
        profit_gained_or_loss_avoided_cents=profit_loss,
        proposed_penalty_cents=proposed_pen,
        individual_role=ind_role,
        licensed_ra_count=lic_ra_count,
        cpt_competence_group_count=group_count,
        is_new_joiner=is_nj,
        cpt_total_hours_tenths=cpt_total,
        cpt_directly_relevant_hours_tenths=cpt_direct,
        cpt_ethics_hours_tenths=cpt_ethics,
        cpt_regulatory_compliance_hours_tenths=cpt_reg,
    )


HANDLERS: dict[str, Any] = {
    TOOL: handle_cap571_licensing_cpt_ro,
}
