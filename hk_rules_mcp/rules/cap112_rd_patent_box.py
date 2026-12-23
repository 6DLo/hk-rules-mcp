"""Cap. 112 Sch. 45 R&D Super-Deduction & Sch. 17FD Patent Box Evaluator (?packs=statutes)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import apply_schedule_coverage_guard, fact_pin_for, load_fact_json, req_bool, req_enum, req_int

PACK = "statutes"
FACT_FILE = "facts/cap112_rd_patent_box.json"
RULE_ID = "ird.cap112.sch45_rd_and_sch17fd_patent_box"
# Every input path is modelled by `evalRdPatentBox` in HKRules/Rules/IRD/RdPatentBox.lean and compared by
# tests/suites/test_cap112_rd_patent_box_lean_parity.py.
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.IRD.RdPatentBox.type_b_deduction_monotone_and_at_least_twice_type_a",
    "HKRules.Rules.IRD.RdPatentBox.rd_fraction_at_most_one_and_capped_iff_non_eligible_within_30pct",
    "HKRules.Rules.IRD.RdPatentBox.concessionary_portion_is_exact_fraction_of_ip_profits",
    "HKRules.Rules.IRD.RdPatentBox.more_eligible_rd_never_lowers_concession_or_raises_tax",
    "HKRules.Rules.IRD.RdPatentBox.no_concession_without_election_in_force_for_eligible_ip",
    "HKRules.Rules.IRD.RdPatentBox.s14_5_excludes_two_tiered_rates_only_for_electing_corporations",
    "HKRules.Rules.IRD.RdPatentBox.election_costs_only_corporations_and_at_most_hk165000",
)
STATUTORY_CUTOFFS: dict[str, str] = {
    "cap112_sch17fd_patent_box_gazetted": "2024-07-05",
    "cap112_sch45_rd_enhanced_deduction": "2018-04-01",
}

ENTITY_TYPES: tuple[str, ...] = ("corporation", "unincorporated")
IP_ASSET_TYPES: tuple[str, ...] = (
    "patent",
    "plant_variety_right",
    "copyrighted_software",
    "trademark",
    "other_ineligible_ip",
)
ELIGIBLE_IP_ASSET_TYPES: tuple[str, ...] = (
    "patent",
    "plant_variety_right",
    "copyrighted_software",
)
MIN_YOA_START = 2018
MAX_YOA_START = 2100
MAX_CENTS_BOUND = 10**16

_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "year_of_assessment_start",
        "entity_type",
        "type_b_hk_direct_or_dlri_rd_cents",
        "type_a_other_qualifying_rd_cents",
        "non_qualifying_or_subsidised_rd_cents",
        "patent_box_elected",
        "ip_asset_type",
        "eligible_ip_assessable_profits_cents",
        "nexus_eligible_rd_expenditure_cents",
        "nexus_non_eligible_expenditure_cents",
        "other_non_ip_assessable_profits_cents",
        "two_tiered_otherwise_available",
    }
)

_ALL_SCHEMA_FIELDS: tuple[str, ...] = (
    "year_of_assessment_start",
    "entity_type",
    "type_b_hk_direct_or_dlri_rd_cents",
    "type_a_other_qualifying_rd_cents",
    "non_qualifying_or_subsidised_rd_cents",
    "patent_box_elected",
    "ip_asset_type",
    "eligible_ip_assessable_profits_cents",
    "nexus_eligible_rd_expenditure_cents",
    "nexus_non_eligible_expenditure_cents",
    "other_non_ip_assessable_profits_cents",
    "two_tiered_otherwise_available",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_rd_patent_box_eval",
        "description": (
            "Evaluates Cap. 112 Sch. 45 R&D deductions (300%/200% Type B, 100% Type A), "
            "Sch. 17FD 5% Patent Box with 130% OECD nexus uplift cap, and s.14(5) two-tiered exclusion for corporations."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "year_of_assessment_start": {
                    "type": "integer",
                    "minimum": MIN_YOA_START,
                    "maximum": MAX_YOA_START,
                    "description": "Year of assessment start year (2018..2100, e.g. 2023 for YoA 2023/24).",
                },
                "entity_type": {
                    "type": "string",
                    "enum": list(ENTITY_TYPES),
                    "default": "corporation",
                    "description": (
                        "Taxpayer type for Cap. 112 profits tax rates. The s.14(5) loss of two-tiered rates applies only to "
                        "corporations. A corporate partner's share of partnership profits is not modelled."
                    ),
                },
                "type_b_hk_direct_or_dlri_rd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Direct HK R&D or DLRI payments in HK cents qualifying for Sch. 45 Type B (300%/200%).",
                },
                "type_a_other_qualifying_rd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Other s.16B qualifying R&D outlays in HK cents qualifying for 100% Sch. 45 Type A.",
                },
                "non_qualifying_or_subsidised_rd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Government-subsidised, recovered, or non-R&D overhead in HK cents (0 s.16B deduction).",
                },
                "patent_box_elected": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True when a valid written Sch. 17FD s.4 election covers this year, including one made earlier. "
                        "The caller checks s.6: some non-HK rights filed from 2026-07-05 need a matching HK right."
                    ),
                },
                "ip_asset_type": {
                    "type": "string",
                    "enum": list(IP_ASSET_TYPES),
                    "default": "patent",
                    "description": (
                        "IP category; pick an eligible one only if the caller has verified it, including that the IP came "
                        "from R&D. Standard patents (R) filed from 2026-07-05 are not eligible (Sch. 17FD s.8)."
                    ),
                },
                "eligible_ip_assessable_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Net assessable IP income attributable to the IP asset in HK cents.",
                },
                "nexus_eligible_rd_expenditure_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Cumulative eligible R&D expenditure EE under Sch. 17FD s.12 in HK cents.",
                },
                "nexus_non_eligible_expenditure_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Cumulative non-eligible expenditure NE (IP acquisition and non-HK related R&D) in HK cents.",
                },
                "other_non_ip_assessable_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Other non-IP assessable profits of the taxpayer in the same YoA in HK cents.",
                },
                "two_tiered_otherwise_available": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether s.14(1)/ss.14AAA-14AAC/Sch.8 two-tiered profits tax rates apply absent a Patent Box election.",
                },
            },
            "required": ["year_of_assessment_start"],
            "additionalProperties": False,
        },
    }
]


def _check_strict_int(val: Any, name: str, *, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {name!r} must be an integer.")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {name!r} out of range ({min_val}..{max_val}).")
    return val


def _check_strict_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"Field {name!r} must be a boolean.")
    return val


def eval_rd_patent_box(
    *,
    year_of_assessment_start: int,
    entity_type: str = "corporation",
    type_b_hk_direct_or_dlri_rd_cents: int = 0,
    type_a_other_qualifying_rd_cents: int = 0,
    non_qualifying_or_subsidised_rd_cents: int = 0,
    patent_box_elected: bool = False,
    ip_asset_type: str = "patent",
    eligible_ip_assessable_profits_cents: int = 0,
    nexus_eligible_rd_expenditure_cents: int = 0,
    nexus_non_eligible_expenditure_cents: int = 0,
    other_non_ip_assessable_profits_cents: int = 0,
    two_tiered_otherwise_available: bool = True,
) -> dict[str, Any]:
    """Evaluate Cap. 112 Sch. 45 R&D deductions and Sch. 17FD Patent Box in exact HKD cents."""
    _check_strict_int(
        year_of_assessment_start,
        "year_of_assessment_start",
        min_val=MIN_YOA_START,
        max_val=MAX_YOA_START,
    )
    if not isinstance(entity_type, str) or entity_type not in ENTITY_TYPES:
        raise ValueError(f"Field 'entity_type' must be one of {ENTITY_TYPES}.")
    _check_strict_int(
        type_b_hk_direct_or_dlri_rd_cents,
        "type_b_hk_direct_or_dlri_rd_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_int(
        type_a_other_qualifying_rd_cents,
        "type_a_other_qualifying_rd_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_int(
        non_qualifying_or_subsidised_rd_cents,
        "non_qualifying_or_subsidised_rd_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_bool(patent_box_elected, "patent_box_elected")
    if not isinstance(ip_asset_type, str) or ip_asset_type not in IP_ASSET_TYPES:
        raise ValueError(f"Field 'ip_asset_type' must be one of {IP_ASSET_TYPES}.")
    _check_strict_int(
        eligible_ip_assessable_profits_cents,
        "eligible_ip_assessable_profits_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_int(
        nexus_eligible_rd_expenditure_cents,
        "nexus_eligible_rd_expenditure_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_int(
        nexus_non_eligible_expenditure_cents,
        "nexus_non_eligible_expenditure_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_int(
        other_non_ip_assessable_profits_cents,
        "other_non_ip_assessable_profits_cents",
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    _check_strict_bool(two_tiered_otherwise_available, "two_tiered_otherwise_available")

    params = load_fact_json(FACT_FILE)
    bps_denom = int(params["bps_denominator"])

    sch45_cfg = params["schedule_45_rd_deduction"]
    sch45_cap_cents = int(sch45_cfg["type_b_tier1_cap_cents"])
    type_b_t1_mult = int(sch45_cfg["type_b_tier1_multiplier"])
    type_b_ex_mult = int(sch45_cfg["type_b_excess_multiplier"])
    type_a_mult = int(sch45_cfg["type_a_multiplier"])

    pb_cfg = params["schedule_17fd_patent_box"]
    pb_min_yoa = int(pb_cfg["effective_from_yoa_start"])
    pb_rate_bps = int(pb_cfg["concessionary_rate_bps"])
    uplift_num = int(pb_cfg["nexus_uplift_numerator"])
    uplift_den = int(pb_cfg["nexus_uplift_denominator"])
    eligible_ip_types = tuple(pb_cfg["eligible_ip_asset_types"])
    s14_5_entities = tuple(pb_cfg["s14_5_two_tiered_exclusion_entity_types"])

    rates_cfg = params["profits_tax_rates"]
    two_tier_cap_cents = int(rates_cfg["two_tiered_first_band_cap_cents"])
    entity_rates = rates_cfg[entity_type]
    std_bps = int(entity_rates["standard_rate_bps"])
    half_bps = int(entity_rates["two_tiered_first_band_bps"])

    # 1. Schedule 45 R&D Super-Deduction
    tier1_b = min(type_b_hk_direct_or_dlri_rd_cents, sch45_cap_cents)
    excess_b = type_b_hk_direct_or_dlri_rd_cents - tier1_b
    type_b_deduction_cents = tier1_b * type_b_t1_mult + excess_b * type_b_ex_mult
    type_b_extra_super_deduction_cents = tier1_b * (type_b_t1_mult - 1) + excess_b * (type_b_ex_mult - 1)
    type_a_deduction_cents = type_a_other_qualifying_rd_cents * type_a_mult
    total_sch45_rd_deduction_cents = type_a_deduction_cents + type_b_deduction_cents

    # 2. Schedule 17FD Patent Box & OECD R&D Nexus Fraction
    yoa_patent_box_in_force = year_of_assessment_start >= pb_min_yoa
    ip_asset_qualifies = ip_asset_type in eligible_ip_types
    trademark_or_ineligible_ip_excluded = not ip_asset_qualifies
    patent_box_active = patent_box_elected and yoa_patent_box_in_force and ip_asset_qualifies

    ee = nexus_eligible_rd_expenditure_cents
    ne = nexus_non_eligible_expenditure_cents
    te = ee + ne

    if patent_box_active and eligible_ip_assessable_profits_cents > 0 and te > 0:
        uplifted_num = min(te * uplift_den, ee * uplift_num)
        nexus_den = te * uplift_den
        nexus_uplift_capped_at_100pct = ee * uplift_num >= te * uplift_den
        nexus_ratio_bps = (uplifted_num * bps_denom) // nexus_den
        concessionary_ip_profits_cents = (eligible_ip_assessable_profits_cents * uplifted_num) // nexus_den
    else:
        nexus_uplift_capped_at_100pct = te > 0 and (ee * uplift_num >= te * uplift_den)
        nexus_ratio_bps = ((min(te * uplift_den, ee * uplift_num) * bps_denom) // (te * uplift_den)) if te > 0 else 0
        concessionary_ip_profits_cents = 0

    standard_rate_ip_profits_cents = eligible_ip_assessable_profits_cents - concessionary_ip_profits_cents

    # 3. Cap. 112 s.14(5) Two-Tiered Disqualification & Tax Comparison
    total_assessable_profits_cents = eligible_ip_assessable_profits_cents + other_non_ip_assessable_profits_cents

    def section_14_tax_bps_cents(profits_cents: int, two_tiered: bool) -> int:
        first_band = min(profits_cents, two_tier_cap_cents) if two_tiered else 0
        return first_band * half_bps + (profits_cents - first_band) * std_bps

    baseline_no_patent_box_tax_cents = (
        section_14_tax_bps_cents(total_assessable_profits_cents, two_tiered_otherwise_available) // bps_denom
    )

    # s.14(5) names only corporations. Anyone else stays under s.14(2) and Sch. 8A for the profits outside Sch. 17FD.
    two_tiered_disqualified_by_s14_5 = patent_box_active and entity_type in s14_5_entities
    if patent_box_active:
        effective_profits_tax_cents = (
            concessionary_ip_profits_cents * pb_rate_bps
            + section_14_tax_bps_cents(
                standard_rate_ip_profits_cents + other_non_ip_assessable_profits_cents,
                two_tiered_otherwise_available and not two_tiered_disqualified_by_s14_5,
            )
        ) // bps_denom
    else:
        effective_profits_tax_cents = baseline_no_patent_box_tax_cents

    patent_box_net_tax_saving_vs_baseline_cents = baseline_no_patent_box_tax_cents - effective_profits_tax_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "year_of_assessment_start": year_of_assessment_start,
        "entity_type": entity_type,
        "standard_tax_rate_bps": std_bps,
        "two_tiered_half_rate_bps": half_bps,
        "patent_box_concessionary_rate_bps": pb_rate_bps,
        "type_b_tier1_cents": tier1_b,
        "type_b_excess_cents": excess_b,
        "type_b_deduction_cents": type_b_deduction_cents,
        "type_b_extra_super_deduction_cents": type_b_extra_super_deduction_cents,
        "type_a_deduction_cents": type_a_deduction_cents,
        "non_qualifying_excluded_rd_cents": non_qualifying_or_subsidised_rd_cents,
        "total_sch45_rd_deduction_cents": total_sch45_rd_deduction_cents,
        "yoa_patent_box_in_force": yoa_patent_box_in_force,
        "ip_asset_type": ip_asset_type,
        "ip_asset_qualifies": ip_asset_qualifies,
        "trademark_or_ineligible_ip_excluded": trademark_or_ineligible_ip_excluded,
        "patent_box_elected": patent_box_elected,
        "patent_box_active": patent_box_active,
        "nexus_total_expenditure_cents": te,
        "nexus_uplift_capped_at_100pct": nexus_uplift_capped_at_100pct,
        "nexus_ratio_bps": nexus_ratio_bps,
        "concessionary_ip_profits_cents": concessionary_ip_profits_cents,
        "standard_rate_ip_profits_cents": standard_rate_ip_profits_cents,
        "total_assessable_profits_cents": total_assessable_profits_cents,
        "two_tiered_disqualified_by_s14_5": two_tiered_disqualified_by_s14_5,
        "baseline_no_patent_box_tax_cents": baseline_no_patent_box_tax_cents,
        "effective_profits_tax_cents": effective_profits_tax_cents,
        "patent_box_net_tax_saving_vs_baseline_cents": patent_box_net_tax_saving_vs_baseline_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    # Check the YoA end date (YYYY+1-03-31) when within engine.parse_ymd_key's 1900..2100 bound;
    # for MAX_YOA_START (2100), fall back to the YoA start date (2100-04-01).
    governing_date = (
        f"{year_of_assessment_start + 1}-03-31"
        if year_of_assessment_start < 2100
        else f"{year_of_assessment_start}-04-01"
    )
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=governing_date,
        schedule_label="Cap. 112 R&D and Patent Box rates and schedules",
    )


def handle_hk_rd_patent_box_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALL_SCHEMA_FIELDS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    year_of_assessment_start = req_int(
        arguments,
        "year_of_assessment_start",
        min_val=MIN_YOA_START,
        max_val=MAX_YOA_START,
    )
    entity_type = req_enum(arguments, "entity_type", ENTITY_TYPES, default="corporation")
    type_b_hk_direct_or_dlri_rd_cents = req_int(
        arguments,
        "type_b_hk_direct_or_dlri_rd_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    type_a_other_qualifying_rd_cents = req_int(
        arguments,
        "type_a_other_qualifying_rd_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    non_qualifying_or_subsidised_rd_cents = req_int(
        arguments,
        "non_qualifying_or_subsidised_rd_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    patent_box_elected = req_bool(arguments, "patent_box_elected", default=False)
    ip_asset_type = req_enum(arguments, "ip_asset_type", IP_ASSET_TYPES, default="patent")
    eligible_ip_assessable_profits_cents = req_int(
        arguments,
        "eligible_ip_assessable_profits_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    nexus_eligible_rd_expenditure_cents = req_int(
        arguments,
        "nexus_eligible_rd_expenditure_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    nexus_non_eligible_expenditure_cents = req_int(
        arguments,
        "nexus_non_eligible_expenditure_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    other_non_ip_assessable_profits_cents = req_int(
        arguments,
        "other_non_ip_assessable_profits_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS_BOUND,
    )
    two_tiered_otherwise_available = req_bool(arguments, "two_tiered_otherwise_available", default=True)

    return eval_rd_patent_box(
        year_of_assessment_start=year_of_assessment_start,
        entity_type=entity_type,
        type_b_hk_direct_or_dlri_rd_cents=type_b_hk_direct_or_dlri_rd_cents,
        type_a_other_qualifying_rd_cents=type_a_other_qualifying_rd_cents,
        non_qualifying_or_subsidised_rd_cents=non_qualifying_or_subsidised_rd_cents,
        patent_box_elected=patent_box_elected,
        ip_asset_type=ip_asset_type,
        eligible_ip_assessable_profits_cents=eligible_ip_assessable_profits_cents,
        nexus_eligible_rd_expenditure_cents=nexus_eligible_rd_expenditure_cents,
        nexus_non_eligible_expenditure_cents=nexus_non_eligible_expenditure_cents,
        other_non_ip_assessable_profits_cents=other_non_ip_assessable_profits_cents,
        two_tiered_otherwise_available=two_tiered_otherwise_available,
    )


HANDLERS = {"hk_rd_patent_box_eval": handle_hk_rd_patent_box_eval}
