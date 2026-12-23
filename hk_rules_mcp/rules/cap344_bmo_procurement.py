"""Clean-room Cap. 344 Building Management Ordinance (BMO) 2025 Procurement, Quorum & CPA Audit Evaluator."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap344_bmo_procurement.json"
RULE_ID = "had.cap344.bmo_2025_procurement_and_quorum"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.Cap344.BmoProcurement.regime_routing_at_2025_07_13",
    "HKRules.Rules.Cap344.BmoProcurement.exceeds_20pct_reference_exact_and_mono",
    "HKRules.Rules.Cap344.BmoProcurement.tender_band_classification_and_monotonicity",
    "HKRules.Rules.Cap344.BmoProcurement.lsmp_threshold_boundary_and_subject_exclusion",
    "HKRules.Rules.Cap344.BmoProcurement.lsmp_monotone_in_amount_and_antitone_in_flats",
    "HKRules.Rules.Cap344.BmoProcurement.in_person_floor_proxy_invariant_and_capped_at_100",
    "HKRules.Rules.Cap344.BmoProcurement.gm_resolution_and_voting_gates_exact",
    "HKRules.Rules.Cap344.BmoProcurement.s27_cpa_audit_gate_routing",
)
STATUTORY_CUTOFFS = {
    "cap344_bmo_2024_amendment_commencement": "2025-07-13",
}

PROCUREMENT_SUBJECTS = (
    "building_maintenance_or_works",
    "cleaning_or_security",
    "building_manager",
    "general_supplies_or_services",
)

MAX_CENTS_BOUND = 10**16
MAX_FLATS_BOUND = 100_000
MAX_OWNERS_BOUND = 200_000

_ALLOWED_KEYS = frozenset(
    {
        "procurement_date",
        "procurement_amount_cents",
        "procurement_subject",
        "past_annual_expenditures_cents",
        "annual_budget_cents",
        "eligible_flats_excl_carparks",
        "total_owners",
        "owners_voting_in_person",
        "owners_voting_by_proxy",
        "annual_income_or_expenditure_max_cents",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap344_bmo_procurement_eval",
        "description": (
            "Evaluates Hong Kong Cap. 344 Building Management Ordinance OC procurement tiers, "
            "tender counts, LSMP 5%/100 in-person vote floor, 10% GM quorum, and s.27 CPA audit gates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "procurement_date": {
                    "type": "string",
                    "description": "Procurement date in YYYY-MM-DD format (>= 2025-07-13 amended vs < 2025-07-13 s.20A).",
                },
                "procurement_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "description": "Procurement contract value in integer HK cents (0..10^16).",
                },
                "procurement_subject": {
                    "type": "string",
                    "enum": list(PROCUREMENT_SUBJECTS),
                    "default": "building_maintenance_or_works",
                    "description": "Procurement subject; only building_maintenance_or_works triggers post-2025 LSMP.",
                },
                "past_annual_expenditures_cents": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 3,
                    "items": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": MAX_CENTS_BOUND,
                    },
                    "description": "1 to 3 preceding financial years annual OC expenditures in HK cents.",
                },
                "annual_budget_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "description": "Current-year annual OC budget in HK cents (pre-2025 primary; post-2025 new-OC fallback).",
                },
                "eligible_flats_excl_carparks": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_FLATS_BOUND,
                    "description": "Building flats carrying undivided shares excluding garages and carpark spaces.",
                },
                "total_owners": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_OWNERS_BOUND,
                    "description": "Total number of owners in the Owners' Corporation (1..200000).",
                },
                "owners_voting_in_person": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_OWNERS_BOUND,
                    "default": 0,
                    "description": "Owners personally attending and voting in person (proxies excluded).",
                },
                "owners_voting_by_proxy": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_OWNERS_BOUND,
                    "default": 0,
                    "description": "Valid proxy votes cast at general meeting (in-person + proxy <= total_owners).",
                },
                "annual_income_or_expenditure_max_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "description": "Max of annual OC income and annual expenditure in HK cents for s.27 CPA audit.",
                },
            },
            "required": [
                "procurement_date",
                "procurement_amount_cents",
                "eligible_flats_excl_carparks",
                "total_owners",
            ],
            "additionalProperties": False,
        },
    }
]


def _check_strict_int(val: Any, field: str, *, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {field!r} must be an integer (no booleans or decimals).")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {field!r} out of range ({min_val}..{max_val}).")
    return val


def _validate_past_expenditures(raw: Any, *, max_years: int) -> list[int] | None:
    if raw is None:
        return None
    if not isinstance(raw, list):
        raise ValueError("Field 'past_annual_expenditures_cents' must be an array of integers.")
    if len(raw) < 1 or len(raw) > max_years:
        raise ValueError(f"Field 'past_annual_expenditures_cents' must contain 1 to {max_years} items.")
    validated: list[int] = []
    for idx, item in enumerate(raw):
        validated.append(
            _check_strict_int(
                item,
                f"past_annual_expenditures_cents[{idx}]",
                min_val=0,
                max_val=MAX_CENTS_BOUND,
            )
        )
    return validated


def eval_cap344_bmo_procurement(
    *,
    procurement_date: str,
    procurement_amount_cents: int,
    eligible_flats_excl_carparks: int,
    total_owners: int,
    procurement_subject: str = "building_maintenance_or_works",
    past_annual_expenditures_cents: list[int] | None = None,
    annual_budget_cents: int | None = None,
    owners_voting_in_person: int = 0,
    owners_voting_by_proxy: int = 0,
    annual_income_or_expenditure_max_cents: int | None = None,
) -> dict[str, Any]:
    """Evaluate Cap. 344 BMO procurement tier, tenders, quorum, LSMP in-person floor, and s.27 CPA audit."""
    fact_data = load_fact_json(FACT_FILE)
    cutoff_date = dt.date.fromisoformat(str(fact_data["amendment_commencement_date"]))

    tt = fact_data["tender_thresholds"]
    three_tender_floor = int(tt["three_tender_floor_cents"])
    three_tender_min = int(tt["three_tender_min_count"])
    five_tender_floor = int(tt["five_tender_floor_cents"])
    five_tender_min = int(tt["five_tender_min_count"])

    hv = fact_data["high_value_reference"]
    twenty_pct_mult = int(hv["twenty_pct_denominator_multiplier"])
    max_lookback_years = int(hv["max_lookback_financial_years"])

    lsmp_cfg = fact_data["large_scale_maintenance"]
    lsmp_unit_cents = int(lsmp_cfg["per_flat_threshold_cents"])
    in_person_num = int(lsmp_cfg["in_person_voting_pct_numerator"])
    in_person_den = int(lsmp_cfg["in_person_voting_pct_denominator"])
    in_person_cap = int(lsmp_cfg["in_person_voting_cap_owners"])
    lsmp_eligible_subject = str(lsmp_cfg["eligible_subject"])

    gm_cfg = fact_data["general_meeting_quorum"]
    quorum_num = int(gm_cfg["quorum_pct_numerator"])
    quorum_den = int(gm_cfg["quorum_pct_denominator"])

    audit_cfg = fact_data["cpa_audit_gates"]
    post_2025_audit_floor = int(audit_cfg["post_2025_income_or_expenditure_floor_cents"])
    pre_2025_audit_flats_floor = int(audit_cfg["pre_2025_flats_floor"])

    proc_date = req_iso_date(procurement_date, "procurement_date")
    _check_strict_int(procurement_amount_cents, "procurement_amount_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    if not isinstance(procurement_subject, str) or procurement_subject not in PROCUREMENT_SUBJECTS:
        raise ValueError(f"Field 'procurement_subject' must be one of {PROCUREMENT_SUBJECTS}.")

    past_exps = _validate_past_expenditures(past_annual_expenditures_cents, max_years=max_lookback_years)
    budget_cents = (
        None
        if annual_budget_cents is None
        else _check_strict_int(annual_budget_cents, "annual_budget_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    )
    if past_exps is None and budget_cents is None:
        raise ValueError("At least one of 'past_annual_expenditures_cents' or 'annual_budget_cents' is required.")

    _check_strict_int(
        eligible_flats_excl_carparks,
        "eligible_flats_excl_carparks",
        min_val=1,
        max_val=MAX_FLATS_BOUND,
    )
    _check_strict_int(total_owners, "total_owners", min_val=1, max_val=MAX_OWNERS_BOUND)
    _check_strict_int(owners_voting_in_person, "owners_voting_in_person", min_val=0, max_val=MAX_OWNERS_BOUND)
    _check_strict_int(owners_voting_by_proxy, "owners_voting_by_proxy", min_val=0, max_val=MAX_OWNERS_BOUND)

    if owners_voting_in_person + owners_voting_by_proxy > total_owners:
        raise ValueError("owners_voting_in_person + owners_voting_by_proxy cannot exceed total_owners.")

    if annual_income_or_expenditure_max_cents is not None:
        audit_basis_cents = _check_strict_int(
            annual_income_or_expenditure_max_cents,
            "annual_income_or_expenditure_max_cents",
            min_val=0,
            max_val=MAX_CENTS_BOUND,
        )
    elif past_exps is not None:
        audit_basis_cents = past_exps[0]
    else:
        audit_basis_cents = budget_cents if budget_cents is not None else 0

    is_post_2025 = proc_date >= cutoff_date
    schedule_regime = "2025-07-13_amended" if is_post_2025 else "pre_2025-07-13_s20a"

    if is_post_2025:
        if past_exps is not None:
            ref_sum_cents = sum(past_exps)
            ref_years = len(past_exps)
        else:
            assert budget_cents is not None
            ref_sum_cents = budget_cents
            ref_years = 1
    else:
        if budget_cents is not None:
            ref_sum_cents = budget_cents
            ref_years = 1
        else:
            assert past_exps is not None
            ref_sum_cents = past_exps[0]
            ref_years = 1

    # Exact zero-rounding > 20% check: procurement_amount > (ref_sum / ref_years) / 5
    exceeds_20pct_reference = (procurement_amount_cents * twenty_pct_mult * ref_years) > ref_sum_cents
    reference_amount_floor_cents = ref_sum_cents // ref_years
    twenty_pct_reference_floor_cents = ref_sum_cents // (twenty_pct_mult * ref_years)

    lsmp_per_flat_threshold_cents = lsmp_unit_cents * eligible_flats_excl_carparks
    is_large_scale_maintenance = (
        is_post_2025
        and (procurement_subject == lsmp_eligible_subject)
        and (procurement_amount_cents > lsmp_per_flat_threshold_cents)
    )

    if is_large_scale_maintenance:
        procurement_category = "large_scale_maintenance"
    elif exceeds_20pct_reference:
        procurement_category = "type_2_high_value" if is_post_2025 else "pre_2025_s20a_2b_over_20pct_budget"
    elif procurement_amount_cents > five_tender_floor:
        procurement_category = "type_1_high_value" if is_post_2025 else "pre_2025_s20a_over_200k"
    elif procurement_amount_cents > three_tender_floor:
        procurement_category = "standard_3_tender_band"
    else:
        procurement_category = "petty_below_10k_no_tender"

    if procurement_amount_cents > five_tender_floor:
        min_tenders_required = five_tender_min
    elif procurement_amount_cents > three_tender_floor:
        min_tenders_required = three_tender_min
    else:
        min_tenders_required = 0

    oc_general_meeting_resolution_required = (
        (exceeds_20pct_reference or is_large_scale_maintenance)
        if is_post_2025
        else exceeds_20pct_reference
    )

    general_meeting_10pct_quorum_owners = (quorum_num * total_owners + (quorum_den - 1)) // quorum_den
    general_meeting_quorum_met = (
        owners_voting_in_person + owners_voting_by_proxy
    ) >= general_meeting_10pct_quorum_owners

    required_in_person_voting_owners = (
        min((in_person_num * total_owners + (in_person_den - 1)) // in_person_den, in_person_cap)
        if is_large_scale_maintenance
        else 0
    )
    in_person_voting_threshold_met = owners_voting_in_person >= required_in_person_voting_owners

    mandatory_cpa_audit_required = (
        (audit_basis_cents > post_2025_audit_floor)
        if is_post_2025
        else (eligible_flats_excl_carparks > pre_2025_audit_flats_floor)
    )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": schedule_regime,
        "schedule_regime": schedule_regime,
        "procurement_date": proc_date.isoformat(),
        "procurement_subject": procurement_subject,
        "procurement_amount_cents": procurement_amount_cents,
        "reference_sum_cents": ref_sum_cents,
        "reference_years": ref_years,
        "reference_amount_floor_cents": reference_amount_floor_cents,
        "twenty_pct_reference_floor_cents": twenty_pct_reference_floor_cents,
        "exceeds_20pct_reference": exceeds_20pct_reference,
        "lsmp_per_flat_threshold_cents": lsmp_per_flat_threshold_cents,
        "is_large_scale_maintenance": is_large_scale_maintenance,
        "procurement_category": procurement_category,
        "min_tenders_required": min_tenders_required,
        "oc_general_meeting_resolution_required": oc_general_meeting_resolution_required,
        "management_committee_resolution_sufficient": not oc_general_meeting_resolution_required,
        "general_meeting_10pct_quorum_owners": general_meeting_10pct_quorum_owners,
        "general_meeting_quorum_met": general_meeting_quorum_met,
        "required_in_person_voting_owners": required_in_person_voting_owners,
        "in_person_voting_threshold_met": in_person_voting_threshold_met,
        "resolution_voting_gates_met": (
            (general_meeting_quorum_met and in_person_voting_threshold_met)
            if oc_general_meeting_resolution_required
            else True
        ),
        "audit_basis_cents": audit_basis_cents,
        "mandatory_cpa_audit_required": mandatory_cpa_audit_required,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=proc_date.isoformat(),
        schedule_label="Cap. 344 BMO procurement thresholds",
    )


def handle_hk_cap344_bmo_procurement_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    proc_iso = req_iso_date(arguments.get("procurement_date"), "procurement_date").isoformat()
    proc_amount = req_int(arguments, "procurement_amount_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    proc_subject = req_enum(
        arguments,
        "procurement_subject",
        PROCUREMENT_SUBJECTS,
        default="building_maintenance_or_works",
    )

    raw_past = arguments.get("past_annual_expenditures_cents")
    past_exps = _validate_past_expenditures(raw_past, max_years=3)

    raw_budget = arguments.get("annual_budget_cents")
    budget_cents = (
        None
        if raw_budget is None
        else req_int(arguments, "annual_budget_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    )

    flats = req_int(arguments, "eligible_flats_excl_carparks", min_val=1, max_val=MAX_FLATS_BOUND)
    total_owners = req_int(arguments, "total_owners", min_val=1, max_val=MAX_OWNERS_BOUND)
    in_person = req_int(arguments, "owners_voting_in_person", default=0, min_val=0, max_val=MAX_OWNERS_BOUND)
    by_proxy = req_int(arguments, "owners_voting_by_proxy", default=0, min_val=0, max_val=MAX_OWNERS_BOUND)

    raw_audit_max = arguments.get("annual_income_or_expenditure_max_cents")
    audit_max_cents = (
        None
        if raw_audit_max is None
        else req_int(arguments, "annual_income_or_expenditure_max_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    )

    return eval_cap344_bmo_procurement(
        procurement_date=proc_iso,
        procurement_amount_cents=proc_amount,
        procurement_subject=proc_subject,
        past_annual_expenditures_cents=past_exps,
        annual_budget_cents=budget_cents,
        eligible_flats_excl_carparks=flats,
        total_owners=total_owners,
        owners_voting_in_person=in_person,
        owners_voting_by_proxy=by_proxy,
        annual_income_or_expenditure_max_cents=audit_max_cents,
    )


HANDLERS = {"hk_cap344_bmo_procurement_eval": handle_hk_cap344_bmo_procurement_eval}
