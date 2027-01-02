"""Cap. 112 Special Corporate Regimes Evaluator (`?packs=accounting`): QCTC, Aircraft Leasing & Ship Leasing.

Extended for Issue #450 with:
- Multi-year unweighted annual-percentage safe harbours (>= 75%) using exact integer cross-multiplication:
  s. 14E & Sch. 17B (QCTC, CIR s. 14F), s. 14K & Sch. 17F (aircraft leasing manager, CIR s. 14L),
  and s. 14U & Sch. 17FA (ship leasing manager, CIR s. 14V).
- Strict pre-reform > 12-month head-lease term gates (sub-leases exempt):
  s. 14G(1) (Ord. No. 9 of 2017, repealed from YA 2023/24 by Ord. No. 5 of 2024) and
  s. 14O(1) (Ord. No. 5 of 2020, repealed from YA 2025/26 by Ord. No. 15 of 2026).
- Hardened ship disposal clawback: operating leases only, no double-claimed s. 14RB capex in disposal years,
  and s. 14RG un-apportioned clawback when s14r2_completed_months == 0.
- Optional canonical ISO `governing_date` enforcement against statutory commencement dates.
- Non-distorted `standard_corp_tax_excl_concession_capex_cents` alongside backwards-compatible baseline fields.
"""

from __future__ import annotations

import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap112_special_regimes.json"
RULE_ID = "ird.cap112.special_corporate_regimes"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_concession_le_standard_corp",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_aircraft_20pct_base_gate",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_substance_gate_monotone",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_s14rh_clawback_bounded",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_interest_gate_requires_bo_and_stt",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_manager_rate_routing",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_effective_tax_le_baseline",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_qctc_safe_harbour_requires_75pct",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_ratio_ge_75_iff",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_monotone",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_safe_harbour_one_year_implies_overall",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_head_lease_term_gt_12_gate",
    "HKRules.Rules.IRD.SpecialCorporateRegimes.cap112_ship_clawback_operating_only",
)
STATUTORY_CUTOFFS: dict[str, str] = {
    "cap112_qctc_2016_commencement": "2016-04-01",
    "cap112_aircraft_leasing_ord9_2017_commencement": "2017-04-01",
    "cap112_ship_leasing_ord5_2020_commencement": "2020-04-01",
    "cap112_aircraft_leasing_2024_reform": "2023-04-01",
    "cap112_ship_leasing_2026_reform": "2025-04-01",
}

REGIMES: tuple[str, ...] = (
    "qctc",
    "aircraft_lessor",
    "aircraft_leasing_manager",
    "ship_lessor",
    "ship_leasing_manager",
)
QCTC_TRACKS: tuple[str, ...] = (
    "dedicated",
    "safe_harbour_1yr",
    "safe_harbour_3yr",
    "commissioner_determination",
)
LEASE_TYPES: tuple[str, ...] = (
    "operating_lease",
    "wet_lease",
    "funding_lease",
)

MIN_YOA_START = 2016
MAX_YOA_START = 2100
MAX_CENTS_BOUND = 10**16
MAX_SH_CENTS_BOUND = 10**15
MAX_PRIOR_YEARS = 50
MAX_MONTHS = 1200
MAX_YEARS_IN_HK = 200
MIN_YEAR_ISO = 1900
MAX_YEAR_ISO = 2100
BPS_DENOMINATOR = 10000

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

_SH_KEYS: tuple[str, ...] = (
    "sh_qp_y0_cents",
    "sh_tp_y0_cents",
    "sh_qa_y0_cents",
    "sh_ta_y0_cents",
    "sh_qp_y1_cents",
    "sh_tp_y1_cents",
    "sh_qa_y1_cents",
    "sh_ta_y1_cents",
    "sh_qp_y2_cents",
    "sh_tp_y2_cents",
    "sh_qa_y2_cents",
    "sh_ta_y2_cents",
)

_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "regime",
        "year_of_assessment_start",
        "governing_date",
        "qualifying_profits_cents",
        "hk_fte_count",
        "hk_opex_cents",
        "election_made",
        "elect_15pct_rate",
        "is_financial_institution",
        "central_mgmt_control_in_hk",
        "qctc_track",
        "qctc_ctp_cents",
        "qctc_total_profits_cents",
        "qctc_cta_cents",
        "qctc_total_assets_cents",
        "lease_type",
        "lease_term_months",
        "is_sublease",
        "acquired_before_ya_2023_24",
        "used_in_qualifying_before_ya_2023_24",
        "elected_actual_basis",
        "connected_person_unclawedback_foreign_allowance",
        "acquisition_cost_cents",
        "notional_allowance_cents",
        "prior_s14r2_years",
        "disposal_consideration_cents",
        "s14r2_completed_months",
        "s14ra_completed_months",
        "prior_da_granted_cents",
        "is_associated_management",
        "associated_interest_paid_cents",
        "lender_is_non_hk_associate",
        "lender_overseas_tax_rate_bps",
        "lender_tax_actually_paid",
        "lender_is_beneficial_owner",
        "lender_deferred_by_loss",
        "years_in_hk_business",
        *_SH_KEYS,
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corporate_concession_eval",
        "description": (
            "Evaluates Cap. 112 special corporate tax regimes: QCTC 8.25% (ss.14C-14F, Sch. 17B), "
            "Aircraft Leasing 2024 reform (ss.14G-14N, 14IA-14IG, 14IL-14IM, Sch. 17F: 20% base grandfathering, "
            "pre-2024 >12m head-lease gate, FTE/OPEX floors, associated financier subject-to-tax & BO gates), "
            "Ship Leasing 2026 reform (ss.14O-14ZB, 14PA, 14RA-14RI, Sch. 17FA: 0%/8.25%/15%, pre-2026 >12m "
            "head-lease gate, s.14RB cost deduction, ss.14RG/14RH(2) operating-lease clawback), and "
            "multi-year unweighted >=75% safe harbours (ss. 14E/14K/14U)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regime": {
                    "type": "string",
                    "enum": list(REGIMES),
                    "description": "Special corporate tax regime under Cap. 112.",
                },
                "year_of_assessment_start": {
                    "type": "integer",
                    "minimum": MIN_YOA_START,
                    "maximum": MAX_YOA_START,
                    "description": "Year of assessment start year (e.g. 2023 for YA 2023/24, 2025 for YA 2025/26).",
                },
                "governing_date": {
                    "type": "string",
                    "description": "Optional canonical ISO YYYY-MM-DD date checked against statutory commencement (1900-2100).",
                },
                "qualifying_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Qualifying profits or net lease payments before capex/interest/clawback adjustments, in HK cents.",
                },
                "hk_fte_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100000,
                    "default": 0,
                    "description": "Number of qualified full-time employees carrying out core income-generating activities in HK.",
                },
                "hk_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Annual operating expenditure incurred in HK in HK cents.",
                },
                "election_made": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether the required written election for the concessionary regime was made.",
                },
                "elect_15pct_rate": {
                    "type": "boolean",
                    "default": False,
                    "description": "Annual 15% concessionary rate election for ship lessor/manager from YA 2025/26.",
                },
                "is_financial_institution": {
                    "type": "boolean",
                    "default": False,
                    "description": "QCTC only: whether the corporation is a financial institution (disqualified).",
                },
                "central_mgmt_control_in_hk": {
                    "type": "boolean",
                    "default": True,
                    "description": "QCTC only: whether central management and control is exercised in HK.",
                },
                "qctc_track": {
                    "type": "string",
                    "enum": list(QCTC_TRACKS),
                    "default": "dedicated",
                    "description": "QCTC qualification track under ss.14D-14F.",
                },
                "qctc_ctp_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "QCTC safe harbour: qualifying corporate treasury profits (1-yr or 3-yr aggregate) in HK cents.",
                },
                "qctc_total_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "QCTC safe harbour: total profits (1-yr or 3-yr aggregate) in HK cents.",
                },
                "qctc_cta_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "QCTC safe harbour: qualifying corporate treasury assets (1-yr or 3-yr aggregate) in HK cents.",
                },
                "qctc_total_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "QCTC safe harbour: total assets (1-yr or 3-yr aggregate) in HK cents.",
                },
                "lease_type": {
                    "type": "string",
                    "enum": list(LEASE_TYPES),
                    "default": "operating_lease",
                    "description": "Lease type (wet_lease and funding_lease allowed for aircraft leasing from YA 2023/24).",
                },
                "lease_term_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "description": "Optional lease term in months (pre-reform head leases require strictly > 12 months).",
                },
                "is_sublease": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the lease is a sub-lease (exempt from pre-reform > 12-month head-lease gate).",
                },
                "acquired_before_ya_2023_24": {
                    "type": "boolean",
                    "default": False,
                    "description": "Aircraft lessor: whether aircraft was acquired before YA 2023/24.",
                },
                "used_in_qualifying_before_ya_2023_24": {
                    "type": "boolean",
                    "default": False,
                    "description": "Aircraft lessor: whether aircraft was used in qualifying leasing before YA 2023/24.",
                },
                "elected_actual_basis": {
                    "type": "boolean",
                    "default": False,
                    "description": "Aircraft lessor: whether lessor elected actual profits basis instead of legacy 20% base.",
                },
                "connected_person_unclawedback_foreign_allowance": {
                    "type": "boolean",
                    "default": False,
                    "description": "Aircraft lessor: whether a connected person claimed unclawedback non-HK capital/balancing allowance.",
                },
                "acquisition_cost_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Aircraft/ship capital acquisition cost in HK cents.",
                },
                "notional_allowance_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Aircraft lessor: prior notional allowances deducted from pre-YA 2023/24 aircraft cost in HK cents.",
                },
                "prior_s14r2_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRIOR_YEARS,
                    "default": 0,
                    "description": "Ship lessor: prior years under s.14R(2) 20% base (10% reducing-balance notional allowance per year).",
                },
                "disposal_consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Ship lessor: operating-lease disposal consideration in HK cents for ss.14RG/14RH(2) clawback.",
                },
                "s14r2_completed_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "default": 0,
                    "description": "Ship lessor: s.14R(2)-related completed months (0 invokes s.14RG un-apportioned clawback).",
                },
                "s14ra_completed_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "default": 0,
                    "description": "Ship lessor: s.14RA-related completed months in the specified period.",
                },
                "prior_da_granted_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Ship lessor: prior depreciation allowances or prior s.14RB deductions already granted (clawback cap).",
                },
                "is_associated_management": {
                    "type": "boolean",
                    "default": True,
                    "description": "Ship leasing manager: true for associated corporation activities (0%), false for non-associated (8.25%).",
                },
                "associated_interest_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Interest paid/payable on aircraft or ship acquisition financing in HK cents.",
                },
                "lender_is_non_hk_associate": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the financier is an associated entity located outside HK.",
                },
                "lender_overseas_tax_rate_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": BPS_DENOMINATOR,
                    "default": 0,
                    "description": "Overseas income tax rate applicable to the non-HK associated lender's interest in bps.",
                },
                "lender_tax_actually_paid": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether non-HK income tax on the interest was actually paid.",
                },
                "lender_is_beneficial_owner": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether the lender passes the beneficial ownership (non-conduit) test.",
                },
                "lender_deferred_by_loss": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether non-HK associated lender paid zero tax due to current or prior losses (deferral allowed).",
                },
                "years_in_hk_business": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_YEARS_IN_HK,
                    "default": 0,
                    "description": "Multi-year safe harbour (ss.14E/14K/14U): HK track-record years (0=off, 1=1yr, 2=2yr avg, >=3=3yr avg).",
                },
                "sh_qp_y0_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour subject-year qualifying profits in HK cents (<= sh_tp_y0_cents).",
                },
                "sh_tp_y0_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour subject-year total profits in HK cents.",
                },
                "sh_qa_y0_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour subject-year qualifying assets in HK cents (<= sh_ta_y0_cents).",
                },
                "sh_ta_y0_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour subject-year total assets in HK cents.",
                },
                "sh_qp_y1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-1 qualifying profits in HK cents (<= sh_tp_y1_cents).",
                },
                "sh_tp_y1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-1 total profits in HK cents.",
                },
                "sh_qa_y1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-1 qualifying assets in HK cents (<= sh_ta_y1_cents).",
                },
                "sh_ta_y1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-1 total assets in HK cents.",
                },
                "sh_qp_y2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-2 qualifying profits in HK cents (<= sh_tp_y2_cents).",
                },
                "sh_tp_y2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-2 total profits in HK cents.",
                },
                "sh_qa_y2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-2 qualifying assets in HK cents (<= sh_ta_y2_cents).",
                },
                "sh_ta_y2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SH_CENTS_BOUND,
                    "default": 0,
                    "description": "Safe harbour preceding year-2 total assets in HK cents.",
                },
            },
            "required": ["regime", "year_of_assessment_start"],
            "additionalProperties": False,
        },
    }
]


def _check_allowed_keys(arguments: dict[str, Any]) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Parameter {k!r} must not be null")
    unknown = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown parameter(s): {', '.join(unknown)}")


def _req_optional_canonical_iso_date(arguments: dict[str, Any], key: str) -> str | None:
    if key not in arguments:
        return None
    raw = arguments[key]
    if not isinstance(raw, str) or not _CANONICAL_ISO_RE.match(raw):
        raise ValueError(f"{key!r} must be a canonical ISO YYYY-MM-DD date string with no surrounding whitespace")
    d = req_iso_date(raw, key)
    if d.year < MIN_YEAR_ISO or d.year > MAX_YEAR_ISO:
        raise ValueError(f"{key!r} year must be between {MIN_YEAR_ISO} and {MAX_YEAR_ISO}")
    return d.isoformat()


def _reducing_balance_wdv(cost_cents: int, years: int, rate_pct: int) -> int:
    wdv = cost_cents
    for _ in range(years):
        wdv -= (wdv * rate_pct) // 100
    return wdv


def _ratio_ge_75(q: int, t: int, num: int, den: int) -> bool:
    return t > 0 and den * q >= num * t


def _avg2_ge_75(q0: int, t0: int, q1: int, t1: int, num: int, den: int) -> bool:
    return t0 > 0 and t1 > 0 and den * (q0 * t1 + q1 * t0) >= 2 * num * t0 * t1


def _avg3_ge_75(q0: int, t0: int, q1: int, t1: int, q2: int, t2: int, num: int, den: int) -> bool:
    return (
        t0 > 0
        and t1 > 0
        and t2 > 0
        and den * (q0 * t1 * t2 + q1 * t0 * t2 + q2 * t0 * t1) >= 3 * num * t0 * t1 * t2
    )


def _substance_requirements(
    regime: str, ya_start: int, elect_15pct_rate: bool, facts: dict[str, Any]
) -> tuple[bool, int, int]:
    """Return `(floor_applies, min_fte, min_opex_cents)`."""
    air = facts["aircraft_leasing"]
    ship = facts["ship_leasing"]
    if regime == "qctc":
        return False, 0, 0
    if regime == "aircraft_lessor":
        if ya_start >= air["amendment_2024_from_yoa_start"]:
            return True, air["lessor_min_fte"], air["lessor_min_opex_cents"]
        return False, 0, 0
    if regime == "aircraft_leasing_manager":
        if ya_start >= air["amendment_2024_from_yoa_start"]:
            return True, air["manager_min_fte"], air["manager_min_opex_cents"]
        return False, 0, 0
    if regime == "ship_lessor":
        if ya_start < ship["effective_from_yoa_start"]:
            return False, 0, 0
        if elect_15pct_rate and ya_start >= ship["amendment_2026_from_yoa_start"]:
            return True, ship["lessor_15pct_min_fte"], ship["lessor_15pct_min_opex_cents"]
        return True, ship["lessor_zero_rate_min_fte"], ship["lessor_zero_rate_min_opex_cents"]
    # ship_leasing_manager
    if ya_start < ship["effective_from_yoa_start"]:
        return False, 0, 0
    if elect_15pct_rate and ya_start >= ship["amendment_2026_from_yoa_start"]:
        return True, ship["manager_15pct_min_fte"], ship["manager_15pct_min_opex_cents"]
    return True, ship["manager_standard_min_fte"], ship["manager_standard_min_opex_cents"]


def _concessionary_rate_bps(
    regime: str, ya_start: int, elect_15pct_rate: bool, is_associated_management: bool, facts: dict[str, Any]
) -> int:
    ship = facts["ship_leasing"]
    if regime in ("qctc", "aircraft_lessor", "aircraft_leasing_manager"):
        return int(facts["half_rate_bps"])
    if regime == "ship_lessor":
        if elect_15pct_rate and ya_start >= ship["amendment_2026_from_yoa_start"]:
            return int(facts["ship_elective_15_rate_bps"])
        return int(facts["ship_zero_rate_bps"])
    # ship_leasing_manager
    if elect_15pct_rate and ya_start >= ship["amendment_2026_from_yoa_start"]:
        return int(facts["ship_elective_15_rate_bps"])
    if is_associated_management:
        return int(facts["ship_zero_rate_bps"])
    return int(facts["half_rate_bps"])


def _statutory_citation(regime: str, facts: dict[str, Any]) -> str:
    qctc = facts["qctc"]
    air = facts["aircraft_leasing"]
    ship = facts["ship_leasing"]
    if regime == "qctc":
        return f"Cap. 112 ss. 14C-14F & Sch. 17B (Ord. No. 12 of 2016, gazetted {qctc['gazette_date']})"
    if regime == "aircraft_lessor":
        return (
            f"Cap. 112 ss. 14G-14I, 14IA-14IG, 14IL-14IM & Sch. 17F "
            f"(Ord. No. 9 of 2017, commenced {air['commencement_date']}, gazetted {air['gazette_date']}; "
            f"Ord. No. 5 of 2024, {air['amendment_2024_gazette_date']}; aircraft disposals out of scope)"
        )
    if regime == "aircraft_leasing_manager":
        return (
            f"Cap. 112 ss. 14J-14L & Sch. 17F "
            f"(Ord. No. 9 of 2017, commenced {air['commencement_date']}, gazetted {air['gazette_date']}; "
            f"Ord. No. 5 of 2024, {air['amendment_2024_gazette_date']})"
        )
    if regime == "ship_lessor":
        return (
            f"Cap. 112 ss. 14O-14S, 14PA, 14RA-14RI & Sch. 17FA "
            f"(Ord. No. 5 of 2020, {ship['commencement_date']}; Ord. No. 15 of 2026, {ship['amendment_2026_gazette_date']})"
        )
    return (
        f"Cap. 112 ss. 14T-14V & Sch. 17FA "
        f"(Ord. No. 5 of 2020, {ship['commencement_date']}; Ord. No. 15 of 2026, {ship['amendment_2026_gazette_date']})"
    )


def eval_corporate_concession(arguments: dict[str, Any]) -> dict[str, Any]:
    _check_allowed_keys(arguments)
    facts = load_fact_json(FACT_FILE)

    regime = req_enum(arguments, "regime", REGIMES)
    ya_start = req_int(arguments, "year_of_assessment_start", min_val=MIN_YOA_START, max_val=MAX_YOA_START)
    governing_date = _req_optional_canonical_iso_date(arguments, "governing_date")
    qualifying_profits_cents = req_int(
        arguments, "qualifying_profits_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    hk_fte_count = req_int(arguments, "hk_fte_count", default=0, min_val=0, max_val=100000)
    hk_opex_cents = req_int(arguments, "hk_opex_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)
    election_made = req_bool(arguments, "election_made", default=True)
    elect_15pct_rate = req_bool(arguments, "elect_15pct_rate", default=False)

    is_financial_institution = req_bool(arguments, "is_financial_institution", default=False)
    central_mgmt_control_in_hk = req_bool(arguments, "central_mgmt_control_in_hk", default=True)
    qctc_track = req_enum(arguments, "qctc_track", QCTC_TRACKS, default="dedicated")
    qctc_ctp_cents = req_int(arguments, "qctc_ctp_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)
    qctc_total_profits_cents = req_int(
        arguments, "qctc_total_profits_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    qctc_cta_cents = req_int(arguments, "qctc_cta_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)
    qctc_total_assets_cents = req_int(
        arguments, "qctc_total_assets_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )

    lease_type = req_enum(arguments, "lease_type", LEASE_TYPES, default="operating_lease")
    has_lease_term = "lease_term_months" in arguments
    lease_term_months = (
        req_int(arguments, "lease_term_months", min_val=0, max_val=MAX_MONTHS) if has_lease_term else 0
    )
    is_sublease = req_bool(arguments, "is_sublease", default=False)
    acquired_before_ya_2023_24 = req_bool(arguments, "acquired_before_ya_2023_24", default=False)
    used_in_qualifying_before_ya_2023_24 = req_bool(
        arguments, "used_in_qualifying_before_ya_2023_24", default=False
    )
    elected_actual_basis = req_bool(arguments, "elected_actual_basis", default=False)
    connected_person_unclawedback_foreign_allowance = req_bool(
        arguments, "connected_person_unclawedback_foreign_allowance", default=False
    )
    acquisition_cost_cents = req_int(
        arguments, "acquisition_cost_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    notional_allowance_cents = req_int(
        arguments, "notional_allowance_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    prior_s14r2_years = req_int(arguments, "prior_s14r2_years", default=0, min_val=0, max_val=MAX_PRIOR_YEARS)
    disposal_consideration_cents = req_int(
        arguments, "disposal_consideration_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    s14r2_completed_months = req_int(
        arguments, "s14r2_completed_months", default=0, min_val=0, max_val=MAX_MONTHS
    )
    s14ra_completed_months = req_int(
        arguments, "s14ra_completed_months", default=0, min_val=0, max_val=MAX_MONTHS
    )
    prior_da_granted_cents = req_int(
        arguments, "prior_da_granted_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    is_associated_management = req_bool(arguments, "is_associated_management", default=True)

    associated_interest_paid_cents = req_int(
        arguments, "associated_interest_paid_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
    )
    lender_is_non_hk_associate = req_bool(arguments, "lender_is_non_hk_associate", default=False)
    lender_overseas_tax_rate_bps = req_int(
        arguments, "lender_overseas_tax_rate_bps", default=0, min_val=0, max_val=BPS_DENOMINATOR
    )
    lender_tax_actually_paid = req_bool(arguments, "lender_tax_actually_paid", default=False)
    lender_is_beneficial_owner = req_bool(arguments, "lender_is_beneficial_owner", default=True)
    lender_deferred_by_loss = req_bool(arguments, "lender_deferred_by_loss", default=False)

    years_in_hk_business = req_int(
        arguments, "years_in_hk_business", default=0, min_val=0, max_val=MAX_YEARS_IN_HK
    )
    sh_vals = {
        k: req_int(arguments, k, default=0, min_val=0, max_val=MAX_SH_CENTS_BOUND) for k in _SH_KEYS
    }
    if years_in_hk_business >= 1:
        for yr in ("y0", "y1", "y2"):
            if sh_vals[f"sh_qp_{yr}_cents"] > sh_vals[f"sh_tp_{yr}_cents"]:
                raise ValueError(f"sh_qp_{yr}_cents must not exceed sh_tp_{yr}_cents")
            if sh_vals[f"sh_qa_{yr}_cents"] > sh_vals[f"sh_ta_{yr}_cents"]:
                raise ValueError(f"sh_qa_{yr}_cents must not exceed sh_ta_{yr}_cents")
        if regime == "qctc" and qctc_track == "dedicated":
            active_yrs = ("y0",) if years_in_hk_business == 1 else (("y0", "y1") if years_in_hk_business == 2 else ("y0", "y1", "y2"))
            for yr in active_yrs:
                if sh_vals[f"sh_qp_{yr}_cents"] < sh_vals[f"sh_tp_{yr}_cents"] or sh_vals[f"sh_qa_{yr}_cents"] < sh_vals[f"sh_ta_{yr}_cents"]:
                    raise ValueError(
                        "qctc_track='dedicated' is incompatible with non-100% corporate treasury profits or assets; "
                        "use 'safe_harbour_1yr', 'safe_harbour_3yr', or 'commissioner_determination'"
                    )

    bps_den = int(facts["bps_denominator"])
    standard_corp_rate_bps = int(facts["standard_corp_rate_bps"])
    sh_num = int(facts["safe_harbour_num"])
    sh_den = int(facts["safe_harbour_den"])
    qctc_facts = facts["qctc"]
    air_facts = facts["aircraft_leasing"]
    ship_facts = facts["ship_leasing"]

    if regime == "qctc":
        ya_in_force = ya_start >= qctc_facts["effective_from_yoa_start"]
        commencement_date = qctc_facts["commencement_date"]
    elif regime in ("aircraft_lessor", "aircraft_leasing_manager"):
        ya_in_force = ya_start >= air_facts["effective_from_yoa_start"]
        commencement_date = air_facts["commencement_date"]
    else:
        ya_in_force = ya_start >= ship_facts["effective_from_yoa_start"]
        commencement_date = ship_facts["commencement_date"]

    regime_in_force = ya_in_force and (governing_date is None or governing_date >= commencement_date)

    # Substance requirements
    substance_floor_applies, min_fte_required, min_opex_cents_required = _substance_requirements(
        regime, ya_start, elect_15pct_rate, facts
    )
    substance_met = (hk_fte_count >= min_fte_required) and (hk_opex_cents >= min_opex_cents_required)

    # Lease type check (pre-YA 2023/24 aircraft leasing excluded wet & funding leases)
    if regime == "aircraft_lessor" and ya_start < air_facts["amendment_2024_from_yoa_start"]:
        lease_type_eligible = lease_type == "operating_lease"
    else:
        lease_type_eligible = True

    # Pre-reform > 12-month head-lease term gate:
    # - aircraft s. 14G(1): operating sub-leases exempt;
    # - ship s. 14O(1): only operating_lease sub-leases exempt (funding_lease sub-leases stay gated).
    if (
        regime == "aircraft_lessor"
        and ya_start < air_facts["amendment_2024_from_yoa_start"]
        and not is_sublease
    ):
        head_lease_gt_months = int(air_facts["pre_reform_head_lease_gt_months"])
    elif (
        regime == "ship_lessor"
        and ya_start < ship_facts["amendment_2026_from_yoa_start"]
        and (not is_sublease or lease_type == "funding_lease")
    ):
        head_lease_gt_months = int(ship_facts["pre_reform_head_lease_gt_months"])
    else:
        head_lease_gt_months = 0

    lease_term_eligible = (not has_lease_term) or (head_lease_gt_months == 0) or (lease_term_months > head_lease_gt_months)

    # Multi-year unweighted annual-percentage safe harbour (>= 75%) for ss. 14E / 14K / 14U
    sh_evaluated = years_in_hk_business >= 1 and regime in (
        "qctc",
        "aircraft_leasing_manager",
        "ship_leasing_manager",
    )
    if regime == "qctc":
        safe_harbour_section = "s. 14E & Sch. 17B (CIR s. 14F)"
    elif regime == "aircraft_leasing_manager":
        safe_harbour_section = "s. 14K & Sch. 17F (CIR s. 14L)"
    elif regime == "ship_leasing_manager":
        safe_harbour_section = "s. 14U & Sch. 17FA (CIR s. 14V)"
    else:
        safe_harbour_section = ""

    if sh_evaluated:
        qp0, tp0 = sh_vals["sh_qp_y0_cents"], sh_vals["sh_tp_y0_cents"]
        qa0, ta0 = sh_vals["sh_qa_y0_cents"], sh_vals["sh_ta_y0_cents"]
        qp1, tp1 = sh_vals["sh_qp_y1_cents"], sh_vals["sh_tp_y1_cents"]
        qa1, ta1 = sh_vals["sh_qa_y1_cents"], sh_vals["sh_ta_y1_cents"]
        qp2, tp2 = sh_vals["sh_qp_y2_cents"], sh_vals["sh_tp_y2_cents"]
        qa2, ta2 = sh_vals["sh_qa_y2_cents"], sh_vals["sh_ta_y2_cents"]
        sh_1yr_p = _ratio_ge_75(qp0, tp0, sh_num, sh_den)
        sh_1yr_a = _ratio_ge_75(qa0, ta0, sh_num, sh_den)
        sh_1yr_passed = sh_1yr_p and sh_1yr_a
        if years_in_hk_business == 1:
            sh_multi_p, sh_multi_a = False, False
        elif years_in_hk_business == 2:
            sh_multi_p = _avg2_ge_75(qp0, tp0, qp1, tp1, sh_num, sh_den)
            sh_multi_a = _avg2_ge_75(qa0, ta0, qa1, ta1, sh_num, sh_den)
        else:
            sh_multi_p = _avg3_ge_75(qp0, tp0, qp1, tp1, qp2, tp2, sh_num, sh_den)
            sh_multi_a = _avg3_ge_75(qa0, ta0, qa1, ta1, qa2, ta2, sh_num, sh_den)
        sh_multi_passed = sh_multi_p and sh_multi_a
        sh_overall_passed = sh_1yr_passed or sh_multi_passed
        if sh_1yr_passed:
            sh_track = "one_year_safe_harbour"
        elif sh_multi_passed and years_in_hk_business == 2:
            sh_track = "two_year_average_safe_harbour"
        elif sh_multi_passed:
            sh_track = "three_year_average_safe_harbour"
        else:
            sh_track = "failed_safe_harbour_needs_cir_determination"
    else:
        sh_1yr_passed = False
        sh_multi_passed = False
        sh_overall_passed = True
        sh_track = "not_evaluated"

    # QCTC safe harbour (legacy aggregate fields preserved when years_in_hk_business == 0)
    safe_harbour_pct = int(qctc_facts["safe_harbour_pct"])
    qctc_ctp_safe_harbour_met = (
        qctc_total_profits_cents > 0 and qctc_ctp_cents * 100 >= qctc_total_profits_cents * safe_harbour_pct
    )
    qctc_cta_safe_harbour_met = (
        qctc_total_assets_cents > 0 and qctc_cta_cents * 100 >= qctc_total_assets_cents * safe_harbour_pct
    )
    if regime == "qctc":
        if sh_evaluated:
            qctc_track_met = True if qctc_track == "commissioner_determination" else sh_overall_passed
        elif qctc_track in ("safe_harbour_1yr", "safe_harbour_3yr"):
            qctc_track_met = qctc_ctp_safe_harbour_met and qctc_cta_safe_harbour_met
        else:
            qctc_track_met = True
        qctc_gate_met = (not is_financial_institution) and central_mgmt_control_in_hk and qctc_track_met
        manager_sh_gate = True
    else:
        qctc_track_met = True
        qctc_gate_met = True
        manager_sh_gate = sh_overall_passed if sh_evaluated else True

    concession_eligible = (
        regime_in_force
        and election_made
        and substance_met
        and lease_type_eligible
        and lease_term_eligible
        and qctc_gate_met
        and manager_sh_gate
    )
    concessionary_rate_bps = _concessionary_rate_bps(
        regime, ya_start, elect_15pct_rate, is_associated_management, facts
    )
    applied_tax_rate_bps = concessionary_rate_bps if concession_eligible else standard_corp_rate_bps
    elect_15pct_applied = (
        regime in ("ship_lessor", "ship_leasing_manager")
        and elect_15pct_rate
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
    )

    # 20% deemed net-lease tax base gate (owner-only; sub-leases excluded under ss. 14I(3)(a)/14R(3))
    if regime == "aircraft_lessor":
        pre_reform_or_grandfathered = (
            ya_start < air_facts["amendment_2024_from_yoa_start"]
            or (acquired_before_ya_2023_24 and used_in_qualifying_before_ya_2023_24)
        )
        eligible_for_20pct_tax_base = (
            concession_eligible
            and lease_type == "operating_lease"
            and (not is_sublease)
            and pre_reform_or_grandfathered
            and (not connected_person_unclawedback_foreign_allowance)
            and (not elected_actual_basis)
        )
    elif regime == "ship_lessor":
        eligible_for_20pct_tax_base = (
            concession_eligible
            and lease_type == "operating_lease"
            and (not is_sublease)
            and ya_start < ship_facts["amendment_2026_from_yoa_start"]
        )
    else:
        eligible_for_20pct_tax_base = False

    # Capex deduction (owner-only; sub-leases under ss. 14IL/14RI excluded; no double-claim in ship disposal year)
    ship_disposal_year = (
        regime == "ship_lessor"
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
        and lease_type == "operating_lease"
        and disposal_consideration_cents > 0
    )
    if (
        regime == "aircraft_lessor"
        and concession_eligible
        and ya_start >= air_facts["amendment_2024_from_yoa_start"]
        and lease_type != "funding_lease"
        and (not is_sublease)
        and not eligible_for_20pct_tax_base
    ):
        capex_deduction_cents = max(0, acquisition_cost_cents - notional_allowance_cents)
    elif (
        regime == "ship_lessor"
        and concession_eligible
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
        and lease_type == "operating_lease"
        and (not is_sublease)
        and not ship_disposal_year
    ):
        capex_deduction_cents = _reducing_balance_wdv(
            acquisition_cost_cents, prior_s14r2_years, int(ship_facts["notional_annual_allowance_pct"])
        )
    else:
        capex_deduction_cents = 0

    # Ship lessor operating-lease disposal clawback (s.14RH(2) apportioned vs s.14RG un-apportioned; 0 for non-ship)
    clawback_cap_cents = (capex_deduction_cents + prior_da_granted_cents) if regime == "ship_lessor" else 0
    total_completed_months = s14r2_completed_months + s14ra_completed_months
    if ship_disposal_year:
        if s14r2_completed_months > 0:
            raw_clawback_cents = (disposal_consideration_cents * s14ra_completed_months) // total_completed_months
            disposal_clawback_basis = "s14rh2_apportioned"
        else:
            raw_clawback_cents = disposal_consideration_cents
            disposal_clawback_basis = "s14rg_unapportioned"
        disposal_clawback_cents = min(raw_clawback_cents, clawback_cap_cents)
        disposal_clawback_capped = raw_clawback_cents > clawback_cap_cents
    else:
        raw_clawback_cents = 0
        disposal_clawback_cents = 0
        disposal_clawback_capped = False
        disposal_clawback_basis = "none"

    # Associated non-HK financier interest deduction gate
    interest_reference_rate_bps = applied_tax_rate_bps
    if associated_interest_paid_cents == 0:
        deductible_interest_cents = 0
        interest_deduction_status = "none"
    elif not lender_is_non_hk_associate:
        deductible_interest_cents = associated_interest_paid_cents
        interest_deduction_status = "allowed_non_associated_or_hk_lender"
    elif not lender_is_beneficial_owner:
        deductible_interest_cents = 0
        interest_deduction_status = "disallowed_conduit_not_beneficial_owner"
    elif lender_overseas_tax_rate_bps < interest_reference_rate_bps:
        deductible_interest_cents = 0
        interest_deduction_status = "disallowed_below_reference_tax_rate"
    elif interest_reference_rate_bps > 0 and not lender_tax_actually_paid:
        deductible_interest_cents = 0
        if lender_deferred_by_loss:
            interest_deduction_status = "deferred_lender_loss"
        else:
            interest_deduction_status = "disallowed_tax_not_paid"
    else:
        deductible_interest_cents = associated_interest_paid_cents
        interest_deduction_status = "allowed"

    disallowed_or_deferred_interest_cents = associated_interest_paid_cents - deductible_interest_cents

    # Assessable profits & tax
    if eligible_for_20pct_tax_base:
        net_before_tax_base = max(0, qualifying_profits_cents - deductible_interest_cents)
        assessable_profits_cents = (net_before_tax_base * int(air_facts["legacy_tax_base_pct"])) // 100
        effective_rate_bps_on_base = (applied_tax_rate_bps * int(air_facts["legacy_tax_base_pct"])) // 100
    else:
        assessable_profits_cents = max(
            0, qualifying_profits_cents + disposal_clawback_cents - capex_deduction_cents - deductible_interest_cents
        )
        effective_rate_bps_on_base = applied_tax_rate_bps

    effective_tax_cents = (assessable_profits_cents * applied_tax_rate_bps) // bps_den
    baseline_assessable_cents = max(
        0, qualifying_profits_cents + disposal_clawback_cents - capex_deduction_cents - deductible_interest_cents
    )
    baseline_standard_corp_tax_cents = (baseline_assessable_cents * standard_corp_rate_bps) // bps_den
    tax_saving_vs_standard_cents = baseline_standard_corp_tax_cents - effective_tax_cents
    standard_corp_tax_excl_concession_capex_cents = (
        max(0, qualifying_profits_cents - deductible_interest_cents) * standard_corp_rate_bps
    ) // bps_den

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime": regime,
        "year_of_assessment_start": ya_start,
        "governing_date": governing_date if governing_date is not None else "",
        "statutory_citation": _statutory_citation(regime, facts),
        "regime_in_force": regime_in_force,
        "election_made": election_made,
        "elect_15pct_applied": elect_15pct_applied,
        "lease_type": lease_type,
        "lease_type_eligible": lease_type_eligible,
        "head_lease_gt_months_required": head_lease_gt_months,
        "lease_term_eligible": lease_term_eligible,
        "is_sublease": is_sublease,
        "substance_floor_applies": substance_floor_applies,
        "min_fte_required": min_fte_required,
        "min_opex_cents_required": min_opex_cents_required,
        "substance_met": substance_met,
        "qctc_ctp_safe_harbour_met": qctc_ctp_safe_harbour_met,
        "qctc_cta_safe_harbour_met": qctc_cta_safe_harbour_met,
        "qctc_gate_met": qctc_gate_met,
        "safe_harbour_evaluated": sh_evaluated,
        "safe_harbour_section": safe_harbour_section,
        "one_year_safe_harbour_passed": sh_1yr_passed,
        "multi_year_safe_harbour_passed": sh_multi_passed,
        "safe_harbour_passed": sh_overall_passed,
        "safe_harbour_track": sh_track,
        "concession_eligible": concession_eligible,
        "standard_corp_rate_bps": standard_corp_rate_bps,
        "concessionary_rate_bps": concessionary_rate_bps,
        "applied_tax_rate_bps": applied_tax_rate_bps,
        "eligible_for_20pct_tax_base": eligible_for_20pct_tax_base,
        "effective_rate_bps_on_base": effective_rate_bps_on_base,
        "capex_deduction_cents": capex_deduction_cents,
        "disposal_clawback_basis": disposal_clawback_basis,
        "disposal_clawback_cap_cents": clawback_cap_cents,
        "disposal_clawback_raw_cents": raw_clawback_cents,
        "disposal_clawback_cents": disposal_clawback_cents,
        "disposal_clawback_capped": disposal_clawback_capped,
        "interest_reference_rate_bps": interest_reference_rate_bps,
        "deductible_interest_cents": deductible_interest_cents,
        "disallowed_or_deferred_interest_cents": disallowed_or_deferred_interest_cents,
        "interest_deduction_status": interest_deduction_status,
        "assessable_profits_cents": assessable_profits_cents,
        "effective_tax_cents": effective_tax_cents,
        "baseline_standard_corp_tax_cents": baseline_standard_corp_tax_cents,
        "standard_corp_tax_excl_concession_capex_cents": standard_corp_tax_excl_concession_capex_cents,
        "tax_saving_vs_standard_cents": tax_saving_vs_standard_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {
    "hk_corporate_concession_eval": eval_corporate_concession,
}
