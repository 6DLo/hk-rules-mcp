"""Money Lenders Ordinance (Cap. 163) effective interest caps, statutory gates, and 2026-08-01 low-income DSR caps."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_money_lenders_eval"
FACT_FILE = "facts/cap163_money_lenders_caps.json"

STATUTORY_CUTOFFS = {
    "cap163_rate_cap_48_36_reform": "2022-12-30",
    "cap163_cr_low_income_dsr_phase1": "2026-08-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap163.MoneyLendersCaps.rateCapBps_post_reform_strictly_tighter",
    "HKRules.Rules.Cap163.MoneyLendersCaps.rateCapBps_extortionate_lt_criminal",
    "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRate_monotone_in_deduction",
    "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRate_monotone_in_instalment",
    "HKRules.Rules.Cap163.MoneyLendersCaps.effectiveRateBps_monotone_in_deduction",
    "HKRules.Rules.Cap163.MoneyLendersCaps.principal_plus_interest_appropriation_eq_10000",
    "HKRules.Rules.Cap163.MoneyLendersCaps.exempt_ai_always_compliant",
    "HKRules.Rules.Cap163.MoneyLendersCaps.s24_exceeded_implies_s25_exceeded",
    "HKRules.Rules.Cap163.MoneyLendersCaps.post_reform_illegal_if_pre_reform_illegal",
    "HKRules.Rules.Cap163.MoneyLendersCaps.s22_rejects_illegal_clauses",
    "HKRules.Rules.Cap163.MoneyLendersCaps.s29_10_rejects_positive_separate_fee",
    "HKRules.Rules.Cap163.MoneyLendersCaps.s18_rejects_unsigned_memorandum",
    "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_cap_routing_exact",
    "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_cap_monotone_in_income",
    "HKRules.Rules.Cap163.MoneyLendersCaps.dsr_exceeded_iff_over_max_repayment",
    "HKRules.Rules.Cap163.MoneyLendersCaps.eval_rate_status_matches_flags",
    "HKRules.Rules.Cap163.MoneyLendersCaps.mr_a_cr_example_729_bps",
)

MIN_DATE_ISO = "1980-12-12"
MAX_DATE_ISO = "2100-12-31"
MAX_CENTS = 10**13
MAX_FEE_CENTS = 10**12
MAX_INSTALMENTS = 600
MAX_INTERVAL_PERIODS = 52
MAX_INTERVAL_DAYS = 365
INSTALMENT_UNITS = ("month", "week")

_SCHEMA_PROPS: dict[str, Any] = {
    "agreement_date": {
        "type": "string",
        "format": "date",
        "description": "Loan agreement date (YYYY-MM-DD, 1980-12-12 to 2100-12-31).",
    },
    "amount_borrowed_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_CENTS,
        "description": "Gross amount borrowed (A) in HK cents.",
    },
    "amount_deducted_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CENTS,
        "description": "Upfront deductions (B) in HK cents (interest, service or handling fees withheld). Must be < A.",
    },
    "instalment_amount_cents": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_CENTS,
        "description": "Fixed amount payable per instalment (D) in HK cents.",
    },
    "instalment_count": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_INSTALMENTS,
        "description": "Total number of equal instalments (E).",
    },
    "instalment_unit": {
        "type": "string",
        "enum": list(INSTALMENT_UNITS),
        "default": "month",
        "description": "Interval unit between successive instalments.",
    },
    "interval_complete_period": {
        "type": "boolean",
        "default": True,
        "description": "True for complete months/weeks; false for an incomplete period expressed in days.",
    },
    "interval_periods": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_INTERVAL_PERIODS,
        "description": "Complete months or weeks between instalments when interval_complete_period is true (default 1).",
    },
    "interval_days": {
        "type": "integer",
        "minimum": 1,
        "maximum": MAX_INTERVAL_DAYS,
        "description": "Days between instalments when interval_complete_period is false.",
    },
    "is_authorized_institution_or_exempt": {
        "type": "boolean",
        "default": False,
        "description": "True if lender is a Cap. 155 Authorized Institution (s. 3) or Sch. 1 exempted person.",
    },
    "memorandum_signed_within_7_days": {
        "type": "boolean",
        "default": True,
        "description": "Cap. 163 s. 18(1): note or memorandum signed personally within 7 days and before money lent.",
    },
    "has_compound_interest": {
        "type": "boolean",
        "default": False,
        "description": "Cap. 163 s. 22(1)(a): agreement provides for payment of compound interest.",
    },
    "prohibits_instalments": {
        "type": "boolean",
        "default": False,
        "description": "Cap. 163 s. 22(1)(b): agreement prohibits repayment by instalments.",
    },
    "default_rate_exceeds_simple_contract_rate": {
        "type": "boolean",
        "default": False,
        "description": "Cap. 163 s. 22(1)(c): increases rate or amount due on default above simple contractual rate.",
    },
    "separate_arrangement_fee_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_FEE_CENTS,
        "default": 0,
        "description": "Cap. 163 s. 29(10): separate handling, arrangement or broker fee charged to borrower in HK cents.",
    },
    "is_unsecured_personal_loan": {
        "type": "boolean",
        "default": True,
        "description": "Scope flag for CR Licensing Condition 16 low-income DSR cap (effective 2026-08-01).",
    },
    "borrower_monthly_income_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CENTS,
        "description": "Borrower current monthly income (or higher of 3m/12m average) in HK cents. Omit if unknown.",
    },
    "existing_monthly_unsecured_repayment_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CENTS,
        "default": 0,
        "description": "Existing monthly unsecured personal loan repayment obligations in HK cents.",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates Hong Kong Money Lenders Ordinance (Cap. 163) loans using exact integer arithmetic: "
            "Schedule 2 Paragraph 4 effective annual interest rate after upfront deductions (C = A - B, G = F - C), "
            "pre/post-2022-12-30 s. 24 criminal cap (60% -> 48%) and s. 25 extortionate threshold (48% -> 36%), "
            "Cap. 155 / Sch. 1 AI exemption, s. 18 7-day memorandum, s. 22 no-compound/default step-up, "
            "s. 29(10) separate fee ban, and 2026-08-01 CR Licensing Condition 16 low-income DSR caps (35% / 40%)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _SCHEMA_PROPS,
            "required": [
                "agreement_date",
                "amount_borrowed_cents",
                "amount_deducted_cents",
                "instalment_amount_cents",
                "instalment_count",
            ],
            "additionalProperties": False,
        },
    }
]


def _ceil_div(a: int, b: int) -> int:
    return (a + b - 1) // b


def _round_half_up_bps(num: int, den: int) -> int:
    return (num * 10_000 + den // 2) // den


def handle_hk_money_lenders_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = set(arguments.keys()) - set(_SCHEMA_PROPS.keys())
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(sorted(unknown))}")
    if any(v is None for v in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    agreement_date: dt.date = req_iso_date(arguments.get("agreement_date"), "agreement_date")
    agreement_iso = agreement_date.isoformat()
    if agreement_iso < MIN_DATE_ISO or agreement_iso > MAX_DATE_ISO:
        raise ValueError(f"agreement_date must be between {MIN_DATE_ISO} and {MAX_DATE_ISO}")

    amount_borrowed = req_int(arguments, "amount_borrowed_cents", min_val=1, max_val=MAX_CENTS)
    amount_deducted = req_int(arguments, "amount_deducted_cents", min_val=0, max_val=MAX_CENTS)
    if amount_deducted >= amount_borrowed:
        raise ValueError("amount_deducted_cents must be strictly less than amount_borrowed_cents")
    instalment_amount = req_int(arguments, "instalment_amount_cents", min_val=1, max_val=MAX_CENTS)
    instalment_count = req_int(arguments, "instalment_count", min_val=1, max_val=MAX_INSTALMENTS)

    net_principal = amount_borrowed - amount_deducted
    total_payable = instalment_amount * instalment_count
    if total_payable < net_principal:
        raise ValueError("total payable (instalment_amount_cents * instalment_count) must be >= net principal (A - B)")
    total_interest = total_payable - net_principal

    instalment_unit = req_enum(arguments, "instalment_unit", INSTALMENT_UNITS, default="month")
    interval_complete = req_bool(arguments, "interval_complete_period", default=True)
    if interval_complete:
        if "interval_days" in arguments:
            raise ValueError("interval_days must be omitted when interval_complete_period is true")
        interval_value = req_int(
            arguments,
            "interval_periods",
            default=1,
            min_val=1,
            max_val=MAX_INTERVAL_PERIODS,
        )
    else:
        if "interval_periods" in arguments:
            raise ValueError("interval_periods must be omitted when interval_complete_period is false")
        if "interval_days" not in arguments:
            raise ValueError("interval_days is required when interval_complete_period is false")
        interval_value = req_int(arguments, "interval_days", min_val=1, max_val=MAX_INTERVAL_DAYS)

    exempt = req_bool(arguments, "is_authorized_institution_or_exempt", default=False)
    memo_signed = req_bool(arguments, "memorandum_signed_within_7_days", default=True)
    has_compound = req_bool(arguments, "has_compound_interest", default=False)
    prohibits_instalments = req_bool(arguments, "prohibits_instalments", default=False)
    default_stepup = req_bool(arguments, "default_rate_exceeds_simple_contract_rate", default=False)
    separate_fee = req_int(arguments, "separate_arrangement_fee_cents", default=0, min_val=0, max_val=MAX_FEE_CENTS)
    is_unsecured = req_bool(arguments, "is_unsecured_personal_loan", default=True)

    income_cents: int | None
    if "borrower_monthly_income_cents" in arguments:
        income_cents = req_int(arguments, "borrower_monthly_income_cents", min_val=0, max_val=MAX_CENTS)
    else:
        income_cents = None
    existing_repayment = req_int(
        arguments,
        "existing_monthly_unsecured_repayment_cents",
        default=0,
        min_val=0,
        max_val=MAX_CENTS,
    )

    # Schedule 2 Paragraph 4 effective annual rate (exact rational numerator / denominator)
    months_per_year = int(facts["schedule2_months_per_year"])
    month_days = int(facts["schedule2_month_days"])
    weeks_per_year = int(facts["schedule2_weeks_per_year"])
    week_days = int(facts["schedule2_week_days"])

    if instalment_unit == "month":
        if interval_complete:
            annual_factor = months_per_year
            new_monthly_repayment = _ceil_div(instalment_amount, interval_value)
        else:
            annual_factor = months_per_year * month_days
            new_monthly_repayment = _ceil_div(instalment_amount * month_days, interval_value)
    else:
        if interval_complete:
            annual_factor = weeks_per_year
            new_monthly_repayment = _ceil_div(instalment_amount * weeks_per_year, months_per_year * interval_value)
        else:
            annual_factor = weeks_per_year * week_days
            new_monthly_repayment = _ceil_div(
                instalment_amount * weeks_per_year * week_days,
                months_per_year * interval_value,
            )

    rate_num = 2 * annual_factor * total_interest
    rate_den = net_principal * (instalment_count + 1) * interval_value
    effective_rate_bps = _round_half_up_bps(rate_num, rate_den)

    principal_app_bps = _round_half_up_bps(net_principal, total_payable)
    interest_app_bps = 10_000 - principal_app_bps

    # Effective-date routed s. 24 / s. 25 caps
    if agreement_iso < facts["rate_cap_reform_date"]:
        rate_regime = "pre_2022_12_30"
        s24_cap_bps = int(facts["pre_reform_s24_criminal_cap_bps"])
        s25_threshold_bps = int(facts["pre_reform_s25_extortionate_threshold_bps"])
    else:
        rate_regime = "post_2022_12_30"
        s24_cap_bps = int(facts["post_reform_s24_criminal_cap_bps"])
        s25_threshold_bps = int(facts["post_reform_s25_extortionate_threshold_bps"])

    exceeds_s24 = (not exempt) and (rate_num * 10_000 > s24_cap_bps * rate_den)
    exceeds_s25 = (not exempt) and (rate_num * 10_000 > s25_threshold_bps * rate_den)

    if exempt:
        rate_status = "exempt_authorized_institution"
    elif exceeds_s24:
        rate_status = "illegal_criminal_rate"
    elif exceeds_s25:
        rate_status = "presumed_extortionate"
    else:
        rate_status = "within_statutory_cap"

    s18_ok = exempt or memo_signed
    s22_compound_ok = exempt or (not has_compound)
    s22_instalments_ok = exempt or (not prohibits_instalments)
    s22_default_ok = exempt or (not default_stepup)
    s22_ok = s22_compound_ok and s22_instalments_ok and s22_default_ok
    s29_10_ok = exempt or (separate_fee == 0)

    # CR Licensing Condition 16 low-income DSR cap (effective 2026-08-01)
    dsr_regime_active = agreement_iso >= facts["dsr_phase1_effective_date"]
    total_monthly_repayment = existing_repayment + new_monthly_repayment
    dsr_cap_bps: int | None = None
    dsr_max_repayment: int | None = None
    dsr_bps: int | None = None
    dsr_exceeds = False

    if exempt:
        dsr_status = "exempt_authorized_institution"
    elif not dsr_regime_active:
        dsr_status = "before_2026_08_01_effective_date"
    elif not is_unsecured:
        dsr_status = "not_unsecured_personal_loan"
    elif income_cents is None:
        dsr_status = "income_not_provided"
    elif income_cents <= int(facts["dsr_tier1_max_income_cents"]):
        dsr_cap_bps = int(facts["dsr_tier1_cap_bps"])
        dsr_max_repayment = (income_cents * dsr_cap_bps) // 10_000
        if income_cents == 0:
            if total_monthly_repayment == 0:
                dsr_bps = 0
                dsr_exceeds = False
                dsr_status = "compliant"
            else:
                dsr_bps = None
                dsr_exceeds = True
                dsr_status = "exceeds_cap"
        else:
            dsr_bps = _round_half_up_bps(total_monthly_repayment, income_cents)
            dsr_exceeds = total_monthly_repayment * 10_000 > dsr_cap_bps * income_cents
            dsr_status = "exceeds_cap" if dsr_exceeds else "compliant"
    elif income_cents <= int(facts["dsr_tier2_max_income_cents"]):
        dsr_cap_bps = int(facts["dsr_tier2_cap_bps"])
        dsr_max_repayment = (income_cents * dsr_cap_bps) // 10_000
        dsr_bps = _round_half_up_bps(total_monthly_repayment, income_cents)
        dsr_exceeds = total_monthly_repayment * 10_000 > dsr_cap_bps * income_cents
        dsr_status = "exceeds_cap" if dsr_exceeds else "compliant"
    else:
        dsr_status = "above_low_income_threshold"

    dsr_ok = dsr_status not in ("exceeds_cap", "income_not_provided")
    overall_compliant = exempt or (
        (not exceeds_s24) and s18_ok and s22_ok and s29_10_ok and dsr_ok
    )

    return {
        "ok": True,
        "rule_id": "cap163.money_lenders_caps",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": list(LEAN_THEOREMS),
        "agreement_date": agreement_iso,
        "commencement_date": facts["commencement_date"],
        "rate_regime": rate_regime,
        "s24_criminal_cap_bps": s24_cap_bps,
        "s25_extortionate_threshold_bps": s25_threshold_bps,
        "amount_borrowed_cents": amount_borrowed,
        "amount_deducted_cents": amount_deducted,
        "net_principal_cents": net_principal,
        "instalment_amount_cents": instalment_amount,
        "instalment_count": instalment_count,
        "instalment_unit": instalment_unit,
        "interval_complete_period": interval_complete,
        "interval_value": interval_value,
        "total_payable_cents": total_payable,
        "total_interest_cents": total_interest,
        "principal_appropriation_bps": principal_app_bps,
        "interest_appropriation_bps": interest_app_bps,
        "effective_rate_numerator": rate_num,
        "effective_rate_denominator": rate_den,
        "effective_rate_bps": effective_rate_bps,
        "is_authorized_institution_or_exempt": exempt,
        "exceeds_s24_criminal_cap": exceeds_s24,
        "exceeds_s25_extortionate_threshold": exceeds_s25,
        "requires_court_extortionate_review": exceeds_s25,
        "rate_status": rate_status,
        "s18_memorandum_compliant": s18_ok,
        "s22_compound_compliant": s22_compound_ok,
        "s22_instalments_compliant": s22_instalments_ok,
        "s22_default_rate_compliant": s22_default_ok,
        "s22_compliant": s22_ok,
        "s29_10_no_separate_fee_compliant": s29_10_ok,
        "separate_arrangement_fee_cents": separate_fee,
        "dsr_regime_active": dsr_regime_active,
        "is_unsecured_personal_loan": is_unsecured,
        "new_monthly_repayment_cents": new_monthly_repayment,
        "existing_monthly_unsecured_repayment_cents": existing_repayment,
        "total_monthly_repayment_cents": total_monthly_repayment,
        "borrower_monthly_income_cents": income_cents,
        "dsr_cap_bps": dsr_cap_bps,
        "dsr_max_monthly_repayment_cents": dsr_max_repayment,
        "dsr_bps": dsr_bps,
        "dsr_exceeds_cap": dsr_exceeds,
        "dsr_status": dsr_status,
        "overall_compliant": overall_compliant,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_money_lenders_eval}
