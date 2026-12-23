"""Cap. 112 Special Corporate Regimes Evaluator (?packs=accounting): QCTC, Aircraft Leasing & Ship Leasing."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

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
)
STATUTORY_CUTOFFS: dict[str, str] = {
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
MAX_PRIOR_YEARS = 50
MAX_MONTHS = 1200
BPS_DENOMINATOR = 10000

_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "regime",
        "year_of_assessment_start",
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
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corporate_concession_eval",
        "description": (
            "Evaluates Cap. 112 special corporate tax regimes: QCTC 8.25% (ss.14C-14F), "
            "Aircraft Leasing 2024 reform (ss.14G-14N: 20% base grandfathering, FTE/OPEX floors, "
            "associated financier subject-to-tax & beneficial ownership gates), and "
            "Ship Leasing 2026 reform (ss.14O-14RH: 0%/8.25%/15%, s.14RA cost deduction, s.14RH(2) clawback)."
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
                    "description": "Ship lessor: disposal consideration in HK cents for s.14RH(2) clawback.",
                },
                "s14r2_completed_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "default": 0,
                    "description": "Ship lessor: s.14R(2)-related completed months.",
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
                    "description": "Ship lessor: prior depreciation allowances or prior s.14RA deductions already granted (adds to clawback cap).",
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
            },
            "required": ["regime", "year_of_assessment_start"],
            "additionalProperties": False,
        },
    }
]


def _check_allowed_keys(arguments: dict[str, Any]) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object")
    unknown = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown parameter(s): {', '.join(unknown)}")


def _reducing_balance_wdv(cost_cents: int, years: int, rate_pct: int) -> int:
    wdv = cost_cents
    for _ in range(years):
        wdv -= (wdv * rate_pct) // 100
    return wdv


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


def eval_corporate_concession(arguments: dict[str, Any]) -> dict[str, Any]:
    _check_allowed_keys(arguments)
    facts = load_fact_json(FACT_FILE)

    regime = req_enum(arguments, "regime", REGIMES)
    ya_start = req_int(arguments, "year_of_assessment_start", min_val=MIN_YOA_START, max_val=MAX_YOA_START)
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

    standard_corp_rate_bps = int(facts["standard_corp_rate_bps"])
    qctc_facts = facts["qctc"]
    air_facts = facts["aircraft_leasing"]
    ship_facts = facts["ship_leasing"]

    if regime == "qctc":
        regime_in_force = ya_start >= qctc_facts["effective_from_yoa_start"]
    elif regime in ("aircraft_lessor", "aircraft_leasing_manager"):
        regime_in_force = ya_start >= air_facts["effective_from_yoa_start"]
    else:
        regime_in_force = ya_start >= ship_facts["effective_from_yoa_start"]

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

    # QCTC safe harbour (75% CTP and 75% CTA via exact integer cross-multiplication)
    safe_harbour_pct = int(qctc_facts["safe_harbour_pct"])
    qctc_ctp_safe_harbour_met = (
        qctc_total_profits_cents > 0 and qctc_ctp_cents * 100 >= qctc_total_profits_cents * safe_harbour_pct
    )
    qctc_cta_safe_harbour_met = (
        qctc_total_assets_cents > 0 and qctc_cta_cents * 100 >= qctc_total_assets_cents * safe_harbour_pct
    )
    if regime == "qctc":
        if qctc_track in ("safe_harbour_1yr", "safe_harbour_3yr"):
            qctc_track_met = qctc_ctp_safe_harbour_met and qctc_cta_safe_harbour_met
        else:
            qctc_track_met = True
        qctc_gate_met = (not is_financial_institution) and central_mgmt_control_in_hk and qctc_track_met
    else:
        qctc_track_met = True
        qctc_gate_met = True

    concession_eligible = regime_in_force and election_made and substance_met and lease_type_eligible and qctc_gate_met
    concessionary_rate_bps = _concessionary_rate_bps(
        regime, ya_start, elect_15pct_rate, is_associated_management, facts
    )
    applied_tax_rate_bps = concessionary_rate_bps if concession_eligible else standard_corp_rate_bps
    elect_15pct_applied = (
        regime in ("ship_lessor", "ship_leasing_manager")
        and elect_15pct_rate
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
    )

    # 20% deemed net-lease tax base gate
    if regime == "aircraft_lessor":
        # Pre-YA 2023/24 operating leases qualify automatically under the 2017 regime;
        # from YA 2023/24 onward, grandfathering requires both acquisition and qualifying
        # leasing use before YA 2023/24 (IRD Aircraft Leasing FAQ Q1-Q4).
        pre_reform_or_grandfathered = (
            ya_start < air_facts["amendment_2024_from_yoa_start"]
            or (acquired_before_ya_2023_24 and used_in_qualifying_before_ya_2023_24)
        )
        eligible_for_20pct_tax_base = (
            concession_eligible
            and lease_type == "operating_lease"
            and pre_reform_or_grandfathered
            and (not connected_person_unclawedback_foreign_allowance)
            and (not elected_actual_basis)
        )
    elif regime == "ship_lessor":
        eligible_for_20pct_tax_base = (
            concession_eligible
            and lease_type == "operating_lease"
            and ya_start < ship_facts["amendment_2026_from_yoa_start"]
        )
    else:
        eligible_for_20pct_tax_base = False

    # Capex deduction (aircraft 2024 reform & ship s.14RA 2026 reform).
    # Funding leases are taxed on net finance charges/actual basis rather than upfront
    # asset acquisition-cost deductions (ship s.14RA replaces the s.14R(2) 20% operating-lease base;
    # aircraft funding leases are excluded from upfront aircraft acquisition-cost deduction).
    if (
        regime == "aircraft_lessor"
        and concession_eligible
        and ya_start >= air_facts["amendment_2024_from_yoa_start"]
        and lease_type != "funding_lease"
        and not eligible_for_20pct_tax_base
    ):
        capex_deduction_cents = max(0, acquisition_cost_cents - notional_allowance_cents)
    elif (
        regime == "ship_lessor"
        and concession_eligible
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
        and lease_type == "operating_lease"
    ):
        capex_deduction_cents = _reducing_balance_wdv(
            acquisition_cost_cents, prior_s14r2_years, int(ship_facts["notional_annual_allowance_pct"])
        )
    else:
        capex_deduction_cents = 0

    # Ship lessor s.14RH(2) disposal clawback
    clawback_cap_cents = capex_deduction_cents + prior_da_granted_cents
    total_completed_months = s14r2_completed_months + s14ra_completed_months
    if (
        regime == "ship_lessor"
        and ya_start >= ship_facts["amendment_2026_from_yoa_start"]
        and disposal_consideration_cents > 0
        and total_completed_months > 0
    ):
        raw_clawback_cents = (disposal_consideration_cents * s14ra_completed_months) // total_completed_months
        disposal_clawback_cents = min(raw_clawback_cents, clawback_cap_cents)
        disposal_clawback_capped = raw_clawback_cents > clawback_cap_cents
    else:
        raw_clawback_cents = 0
        disposal_clawback_cents = 0
        disposal_clawback_capped = False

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

    effective_tax_cents = (assessable_profits_cents * applied_tax_rate_bps) // BPS_DENOMINATOR
    baseline_assessable_cents = max(
        0, qualifying_profits_cents + disposal_clawback_cents - capex_deduction_cents - deductible_interest_cents
    )
    baseline_standard_corp_tax_cents = (baseline_assessable_cents * standard_corp_rate_bps) // BPS_DENOMINATOR
    tax_saving_vs_standard_cents = baseline_standard_corp_tax_cents - effective_tax_cents

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime": regime,
        "year_of_assessment_start": ya_start,
        "regime_in_force": regime_in_force,
        "election_made": election_made,
        "elect_15pct_applied": elect_15pct_applied,
        "lease_type": lease_type,
        "lease_type_eligible": lease_type_eligible,
        "substance_floor_applies": substance_floor_applies,
        "min_fte_required": min_fte_required,
        "min_opex_cents_required": min_opex_cents_required,
        "substance_met": substance_met,
        "qctc_ctp_safe_harbour_met": qctc_ctp_safe_harbour_met,
        "qctc_cta_safe_harbour_met": qctc_cta_safe_harbour_met,
        "qctc_gate_met": qctc_gate_met,
        "concession_eligible": concession_eligible,
        "standard_corp_rate_bps": standard_corp_rate_bps,
        "concessionary_rate_bps": concessionary_rate_bps,
        "applied_tax_rate_bps": applied_tax_rate_bps,
        "eligible_for_20pct_tax_base": eligible_for_20pct_tax_base,
        "effective_rate_bps_on_base": effective_rate_bps_on_base,
        "capex_deduction_cents": capex_deduction_cents,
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
        "tax_saving_vs_standard_cents": tax_saving_vs_standard_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {
    "hk_corporate_concession_eval": eval_corporate_concession,
}
