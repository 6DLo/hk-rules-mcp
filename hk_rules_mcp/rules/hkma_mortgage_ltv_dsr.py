"""HKMA 16 Oct 2024 Uniform 70% LTV and 50% DSR Macroprudential Gate & HKMC MIP Evaluator (?packs=statutes)."""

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
FACT_FILE = "facts/hkma_mortgage_ltv_dsr.json"
RULE_ID = "hkma.prudential.mortgage_ltv_dsr"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKMA.MortgageLtvDsr.post_2024_10_16_uniform_70pct_ltv_50pct_dsr_eliminates_multi_haircut",
    "HKRules.Rules.HKMA.MortgageLtvDsr.hkmc_mip_9m_and_12m_notch_continuity_and_loan_monotonicity",
    "HKRules.Rules.HKMA.MortgageLtvDsr.dsr_cross_mult_sound_no_bps_floor_false_pass",
    "HKRules.Rules.HKMA.MortgageLtvDsr.standalone_car_park_180m_vs_standard_360m_tenor_gate",
    "HKRules.Rules.HKMA.MortgageLtvDsr.net_worth_basis_bypasses_dsr_and_blocks_mip",
)
STATUTORY_CUTOFFS: dict[str, str] = {
    "hkma_mortgage_stress_test_200bps_suspension": "2024-02-28",
    "hkma_mortgage_uniform_70_ltv_50_dsr": "2024-10-16",
}

PROPERTY_TYPES = (
    "residential_completed",
    "residential_uncompleted",
    "commercial",
    "industrial",
    "standalone_car_park",
)
RESIDENTIAL_TYPES = ("residential_completed", "residential_uncompleted")
ASSESSMENT_BASES = ("income_dsr", "net_worth")

MIN_SUPPORTED_DATE = dt.date(2024, 2, 28)
UNIFORM_REGIME_DATE = dt.date(2024, 10, 16)
BPS_DENOMINATOR = 10_000
MAX_CENT_BOUND = 10**15

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_mortgage_ltv_dsr_eval",
        "description": (
            "Evaluates Hong Kong Monetary Authority (HKMA) macroprudential property mortgage LTV, DSR, "
            "and tenor gates (routing the 2024-10-16 uniform 70% LTV and 50% DSR regime vs. the "
            "2024-02-28..2024-10-15 tiered schedule, with +200 bps stress test suspended from 2024-02-28 "
            "and 180-month standalone car-park vs. 360-month standard max tenor) plus HKMC Insurance "
            "Limited Mortgage Insurance Programme (MIP) 90% (<=HK$10M, HK$9M notch to HK$11.25M) and "
            "80% (<=HK$15M, HK$12M notch to HK$17.15M) self-occupied completed residential overlays "
            "using exact integer HKD cents and cross-multiplied DSR checks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "application_date": {
                    "type": "string",
                    "description": (
                        "Mortgage application or provisional S&P date in YYYY-MM-DD format "
                        "(must be >= 2024-02-28; >= 2024-10-16 routes uniform 70% LTV and 50% DSR)."
                    ),
                },
                "property_type": {
                    "type": "string",
                    "enum": list(PROPERTY_TYPES),
                    "description": (
                        "Property category: 'residential_completed', 'residential_uncompleted', "
                        "'commercial', 'industrial', or 'standalone_car_park'."
                    ),
                },
                "property_value_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Property valuation or purchase price in integer HKD cents (>= 1).",
                },
                "requested_loan_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Requested mortgage loan principal in integer HKD cents (>= 0).",
                },
                "requested_tenor_months": {
                    "type": "integer",
                    "minimum": 1,
                    "default": 360,
                    "description": "Requested loan repayment tenor in integer months (>= 1; default 360).",
                },
                "is_self_occupied": {
                    "type": "boolean",
                    "description": "True if property is for self-occupation; False for investment or non-self-use.",
                },
                "assessment_basis": {
                    "type": "string",
                    "enum": list(ASSESSMENT_BASES),
                    "default": "income_dsr",
                    "description": "Underwriting assessment basis: 'income_dsr' (default) or 'net_worth'.",
                },
                "existing_or_guaranteed_mortgages_count": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Count of existing or guaranteed outstanding property mortgages (>= 0; default 0).",
                },
                "is_mip_requested": {
                    "type": "boolean",
                    "default": False,
                    "description": "True to evaluate HKMC MIP high-LTV eligibility on completed self-occupied residential.",
                },
                "is_first_time_hk_owner": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if applicant holds no Hong Kong residential property at application (default False).",
                },
                "has_regular_salaried_income": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if applicant earns regular salaried income for MIP 90% eligibility (default False).",
                },
                "gross_monthly_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Gross monthly qualifying income in integer HKD cents (>= 1 when assessment_basis='income_dsr').",
                },
                "new_mortgage_monthly_payment_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Monthly repayment for the new mortgage in integer HKD cents (>= 0; default 0).",
                },
                "other_monthly_debt_service_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Other monthly debt-servicing obligations in integer HKD cents (>= 0; default 0).",
                },
            },
            "required": [
                "application_date",
                "property_type",
                "property_value_cents",
                "requested_loan_cents",
                "is_self_occupied",
            ],
        },
    }
]


def _check_strict_int(val: Any, name: str, *, min_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {name!r} must be an integer (no booleans or non-integers).")
    if val < min_val or val > MAX_CENT_BOUND:
        raise ValueError(f"Field {name!r} out of range ({min_val}..{MAX_CENT_BOUND}).")
    return val


def _check_strict_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"Field {name!r} must be a boolean.")
    return val


def eval_hk_mortgage_ltv_dsr(
    *,
    application_date: dt.date | str,
    property_type: str,
    property_value_cents: int,
    requested_loan_cents: int,
    requested_tenor_months: int = 360,
    is_self_occupied: bool,
    assessment_basis: str = "income_dsr",
    existing_or_guaranteed_mortgages_count: int = 0,
    is_mip_requested: bool = False,
    is_first_time_hk_owner: bool = False,
    has_regular_salaried_income: bool = False,
    gross_monthly_income_cents: int = 0,
    new_mortgage_monthly_payment_cents: int = 0,
    other_monthly_debt_service_cents: int = 0,
) -> dict[str, Any]:
    app_date = (
        application_date
        if isinstance(application_date, dt.date) and not isinstance(application_date, dt.datetime)
        else req_iso_date(application_date, "application_date")
    )
    if app_date < MIN_SUPPORTED_DATE:
        raise ValueError(
            "application_date must be >= 2024-02-28 (HKMA +200 bps stress-test suspension cutoff)."
        )
    if property_type not in PROPERTY_TYPES:
        raise ValueError(f"Unsupported property_type: {property_type!r}")
    if assessment_basis not in ASSESSMENT_BASES:
        raise ValueError(f"Unsupported assessment_basis: {assessment_basis!r}")

    _check_strict_int(property_value_cents, "property_value_cents", min_val=1)
    _check_strict_int(requested_loan_cents, "requested_loan_cents", min_val=0)
    _check_strict_int(requested_tenor_months, "requested_tenor_months", min_val=1)
    _check_strict_int(
        existing_or_guaranteed_mortgages_count,
        "existing_or_guaranteed_mortgages_count",
        min_val=0,
    )
    _check_strict_int(gross_monthly_income_cents, "gross_monthly_income_cents", min_val=0)
    _check_strict_int(
        new_mortgage_monthly_payment_cents,
        "new_mortgage_monthly_payment_cents",
        min_val=0,
    )
    _check_strict_int(
        other_monthly_debt_service_cents,
        "other_monthly_debt_service_cents",
        min_val=0,
    )
    _check_strict_bool(is_self_occupied, "is_self_occupied")
    _check_strict_bool(is_mip_requested, "is_mip_requested")
    _check_strict_bool(is_first_time_hk_owner, "is_first_time_hk_owner")
    _check_strict_bool(has_regular_salaried_income, "has_regular_salaried_income")

    if assessment_basis == "income_dsr" and gross_monthly_income_cents < 1:
        raise ValueError(
            "gross_monthly_income_cents must be >= 1 when assessment_basis is 'income_dsr'."
        )

    facts = load_fact_json(FACT_FILE)
    bps_denom = int(facts["bps_denominator"])
    stress_test_200bps_required = bool(facts["stress_test_200bps_required"])

    tenor_cfg = facts["max_tenor_months"]
    max_tenor_months = (
        int(tenor_cfg["standalone_car_park"])
        if property_type == "standalone_car_park"
        else int(tenor_cfg["standard"])
    )
    tenor_pass = requested_tenor_months <= max_tenor_months

    max_dsr_bps: int | None
    if app_date >= UNIFORM_REGIME_DATE:
        u_cfg = facts["uniform_2024_10_16"]
        regime_applied = "2024-10-16_uniform_70_50"
        multiple_mortgage_haircut_applied = False
        base_bank_max_ltv_bps = int(u_cfg["max_ltv_bps"])
        base_bank_max_loan_cents = (property_value_cents * base_bank_max_ltv_bps) // bps_denom
        max_dsr_bps = int(u_cfg["max_dsr_bps"]) if assessment_basis == "income_dsr" else None
    else:
        p_cfg = facts["pre_uniform_2024_02_28_to_2024_10_15"]
        regime_applied = "2024-02-28_to_2024-10-15_tiered"
        multiple_mortgage_haircut_applied = existing_or_guaranteed_mortgages_count > 0
        non_self_or_multi = (not is_self_occupied) or multiple_mortgage_haircut_applied
        haircut_bps = (
            int(p_cfg["multiple_mortgage_haircut_bps"])
            if multiple_mortgage_haircut_applied
            else 0
        )

        if assessment_basis == "net_worth":
            base_bank_max_ltv_bps = int(p_cfg["net_worth_ltv_bps"]) - haircut_bps
            base_bank_max_loan_cents = (property_value_cents * base_bank_max_ltv_bps) // bps_denom
            max_dsr_bps = None
        else:
            max_dsr_bps = (
                int(p_cfg["dsr_non_self_or_multi_bps"])
                if non_self_or_multi
                else int(p_cfg["dsr_self_single_bps"])
            )
            if property_type in RESIDENTIAL_TYPES:
                res_70_cap = int(p_cfg["residential_self_70pct_max_value_cents"])
                if is_self_occupied and not multiple_mortgage_haircut_applied:
                    res_trans_max = int(p_cfg["residential_self_transitional_max_value_cents"])
                    res_trans_loan = int(p_cfg["residential_self_transitional_loan_cap_cents"])
                    if property_value_cents <= res_70_cap:
                        base_bank_max_ltv_bps = int(p_cfg["residential_self_low_band_ltv_bps"])
                        base_bank_max_loan_cents = (
                            property_value_cents * base_bank_max_ltv_bps
                        ) // bps_denom
                    elif property_value_cents <= res_trans_max:
                        base_bank_max_loan_cents = res_trans_loan
                        base_bank_max_ltv_bps = (
                            res_trans_loan * bps_denom
                        ) // property_value_cents
                    else:
                        base_bank_max_ltv_bps = int(p_cfg["residential_high_or_non_self_ltv_bps"])
                        base_bank_max_loan_cents = (
                            property_value_cents * base_bank_max_ltv_bps
                        ) // bps_denom
                elif is_self_occupied and multiple_mortgage_haircut_applied:
                    multi_trans_max = int(
                        p_cfg["residential_self_multi_transitional_max_value_cents"]
                    )
                    multi_trans_loan = int(
                        p_cfg["residential_self_multi_transitional_loan_cap_cents"]
                    )
                    if property_value_cents <= res_70_cap:
                        base_bank_max_ltv_bps = (
                            int(p_cfg["residential_self_low_band_ltv_bps"]) - haircut_bps
                        )
                        base_bank_max_loan_cents = (
                            property_value_cents * base_bank_max_ltv_bps
                        ) // bps_denom
                    elif property_value_cents <= multi_trans_max:
                        base_bank_max_loan_cents = multi_trans_loan
                        base_bank_max_ltv_bps = (
                            multi_trans_loan * bps_denom
                        ) // property_value_cents
                    else:
                        base_bank_max_ltv_bps = (
                            int(p_cfg["residential_high_or_non_self_ltv_bps"]) - haircut_bps
                        )
                        base_bank_max_loan_cents = (
                            property_value_cents * base_bank_max_ltv_bps
                        ) // bps_denom
                else:
                    base_bank_max_ltv_bps = (
                        int(p_cfg["residential_high_or_non_self_ltv_bps"]) - haircut_bps
                    )
                    base_bank_max_loan_cents = (
                        property_value_cents * base_bank_max_ltv_bps
                    ) // bps_denom
            else:
                base_bank_max_ltv_bps = int(p_cfg["non_residential_ltv_bps"]) - haircut_bps
                base_bank_max_loan_cents = (
                    property_value_cents * base_bank_max_ltv_bps
                ) // bps_denom

    mip_cfg = facts["hkmc_mip_completed_self_occupied"]
    mip_90_max_val = int(mip_cfg["first_time_90pct_max_value_cents"])
    mip_90_bps = int(mip_cfg["first_time_90pct_ltv_bps"])
    mip_9m_max_val = int(mip_cfg["first_time_9m_notch_max_value_cents"])
    mip_9m_cap = int(mip_cfg["first_time_9m_notch_loan_cap_cents"])
    mip_80_max_val = int(mip_cfg["general_80pct_max_value_cents"])
    mip_80_bps = int(mip_cfg["general_80pct_ltv_bps"])
    mip_12m_max_val = int(mip_cfg["general_12m_notch_max_value_cents"])
    mip_12m_cap = int(mip_cfg["general_12m_notch_loan_cap_cents"])

    mip_tier_applied = "none"
    mip_notch_cap_applied = False
    max_loan_cents = base_bank_max_loan_cents

    if (
        is_mip_requested
        and property_type == "residential_completed"
        and is_self_occupied
        and assessment_basis == "income_dsr"
        and existing_or_guaranteed_mortgages_count == 0
        and property_value_cents <= mip_12m_max_val
    ):
        if (
            is_first_time_hk_owner
            and has_regular_salaried_income
            and property_value_cents <= mip_9m_max_val
        ):
            if property_value_cents <= mip_90_max_val:
                mip_tier_applied = "mip_90pct"
                mip_notch_cap_applied = False
                max_loan_cents = (property_value_cents * mip_90_bps) // bps_denom
            else:
                mip_tier_applied = "mip_9m_notch"
                mip_notch_cap_applied = True
                max_loan_cents = mip_9m_cap
        elif property_value_cents <= mip_80_max_val:
            mip_tier_applied = "mip_80pct"
            mip_notch_cap_applied = False
            max_loan_cents = (property_value_cents * mip_80_bps) // bps_denom
        else:
            mip_tier_applied = "mip_12m_notch"
            mip_notch_cap_applied = True
            max_loan_cents = max(mip_12m_cap, base_bank_max_loan_cents)

    effective_max_ltv_bps_floor = (max_loan_cents * bps_denom) // property_value_cents
    ltv_pass = requested_loan_cents <= max_loan_cents

    actual_dsr_bps_floor: int | None
    if assessment_basis == "income_dsr":
        assert max_dsr_bps is not None
        total_monthly_debt_cents = (
            new_mortgage_monthly_payment_cents + other_monthly_debt_service_cents
        )
        actual_dsr_bps_floor = (
            total_monthly_debt_cents * bps_denom
        ) // gross_monthly_income_cents
        dsr_pass = (total_monthly_debt_cents * bps_denom) <= (
            max_dsr_bps * gross_monthly_income_cents
        )
    else:
        actual_dsr_bps_floor = None
        dsr_pass = True

    eligible = ltv_pass and dsr_pass and tenor_pass

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "application_date": app_date.isoformat(),
        "property_type": property_type,
        "assessment_basis": assessment_basis,
        "regime_applied": regime_applied,
        "stress_test_200bps_required": stress_test_200bps_required,
        "multiple_mortgage_haircut_applied": multiple_mortgage_haircut_applied,
        "mip_tier_applied": mip_tier_applied,
        "mip_notch_cap_applied": mip_notch_cap_applied,
        "base_bank_max_ltv_bps": base_bank_max_ltv_bps,
        "effective_max_ltv_bps_floor": effective_max_ltv_bps_floor,
        "max_loan_cents": max_loan_cents,
        "ltv_pass": ltv_pass,
        "max_dsr_bps": max_dsr_bps,
        "actual_dsr_bps_floor": actual_dsr_bps_floor,
        "dsr_pass": dsr_pass,
        "max_tenor_months": max_tenor_months,
        "tenor_pass": tenor_pass,
        "eligible": eligible,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_mortgage_ltv_dsr_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if "application_date" not in arguments or arguments["application_date"] is None:
        raise ValueError("Missing required field: application_date")
    application_date = req_iso_date(arguments["application_date"], "application_date")
    property_type = req_enum(arguments, "property_type", PROPERTY_TYPES)
    property_value_cents = req_int(arguments, "property_value_cents", min_val=1)
    requested_loan_cents = req_int(arguments, "requested_loan_cents", min_val=0)
    requested_tenor_months = req_int(arguments, "requested_tenor_months", default=360, min_val=1)
    if "is_self_occupied" not in arguments or arguments["is_self_occupied"] is None:
        raise ValueError("Missing required boolean field: is_self_occupied")
    is_self_occupied = req_bool(arguments, "is_self_occupied", default=False)
    assessment_basis = req_enum(arguments, "assessment_basis", ASSESSMENT_BASES, default="income_dsr")
    existing_or_guaranteed_mortgages_count = req_int(
        arguments, "existing_or_guaranteed_mortgages_count", default=0, min_val=0
    )
    is_mip_requested = req_bool(arguments, "is_mip_requested", default=False)
    is_first_time_hk_owner = req_bool(arguments, "is_first_time_hk_owner", default=False)
    has_regular_salaried_income = req_bool(arguments, "has_regular_salaried_income", default=False)
    gross_monthly_income_cents = req_int(
        arguments, "gross_monthly_income_cents", default=0, min_val=0
    )
    new_mortgage_monthly_payment_cents = req_int(
        arguments, "new_mortgage_monthly_payment_cents", default=0, min_val=0
    )
    other_monthly_debt_service_cents = req_int(
        arguments, "other_monthly_debt_service_cents", default=0, min_val=0
    )

    return eval_hk_mortgage_ltv_dsr(
        application_date=application_date,
        property_type=property_type,
        property_value_cents=property_value_cents,
        requested_loan_cents=requested_loan_cents,
        requested_tenor_months=requested_tenor_months,
        is_self_occupied=is_self_occupied,
        assessment_basis=assessment_basis,
        existing_or_guaranteed_mortgages_count=existing_or_guaranteed_mortgages_count,
        is_mip_requested=is_mip_requested,
        is_first_time_hk_owner=is_first_time_hk_owner,
        has_regular_salaried_income=has_regular_salaried_income,
        gross_monthly_income_cents=gross_monthly_income_cents,
        new_mortgage_monthly_payment_cents=new_mortgage_monthly_payment_cents,
        other_monthly_debt_service_cents=other_monthly_debt_service_cents,
    )


HANDLERS = {"hk_mortgage_ltv_dsr_eval": handle_hk_mortgage_ltv_dsr_eval}
