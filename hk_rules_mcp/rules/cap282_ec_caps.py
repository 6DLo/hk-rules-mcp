"""Cap. 282 Employees' Compensation Ordinance Statutory Caps & s.40 Insurance Cover plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_int, req_iso_date

FACT_FILE = "facts/cap282_ec_caps.json"
PACK = "statutes"
STATUTORY_CUTOFFS = {"cap282_ec_caps_2025_upgrade": "2025-04-17"}

CLAIM_TYPES = (
    "fatal",
    "permanent_total_incapacity",
    "permanent_partial_incapacity",
    "periodical_sick_leave",
)
MIN_SUPPORTED_DATE = dt.date(2023, 4, 13)
UPGRADE_DATE = dt.date(2025, 4, 17)
MAX_SICK_LEAVE_DAYS = 1096
MAX_AGE = 150
BPS_DENOMINATOR = 10_000

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_employees_comp_eval",
        "description": (
            "Deterministic Hong Kong Cap. 282 Employees' Compensation Ordinance statutory cap evaluator "
            "(ss. 6, 6E, 7, 8, 9, 10, 11(5), 40 & 4th/6th Schedules). Routes accident_date across the "
            "2025-04-17 upgraded schedule (HK$38,670 ceiling, HK$514,510 fatal min, HK$98,950 funeral cap, "
            "HK$584,220 PTI min, HK$700,390 constant-attention cap, HK$5,710 s.11(5) min) and the "
            "2023-04-13..2025-04-16 schedule, keeps s.10 periodical sick-leave pay uncapped, and checks "
            "s.40 compulsory insurance cover (HK$100M <= 200 staff, HK$200M > 200 staff)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "accident_date": {
                    "type": "string",
                    "description": "Date of work accident in YYYY-MM-DD format (supported from 2023-04-13 onward).",
                },
                "claim_type": {
                    "type": "string",
                    "enum": list(CLAIM_TYPES),
                    "description": "Statutory compensation claim category under Cap. 282.",
                },
                "age_at_accident": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_AGE,
                    "description": "Employee age at accident date (1..150; brackets <40, 40..55, >=56).",
                },
                "monthly_earnings_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Pre-accident monthly earnings in exact HK cents (>= 0).",
                },
                "funeral_expenses_claimed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Claimed funeral and medical attendance expenses in HK cents (s.6E, fatal claims).",
                },
                "constant_attention_claimed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Claimed constant-attention allowance in HK cents (s.8, permanent total incapacity).",
                },
                "loss_of_earning_capacity_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": BPS_DENOMINATOR,
                    "description": "Assessed loss of earning capacity in basis points (0..10000; 1..10000 for PPI).",
                },
                "post_accident_earning_power_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Monthly post-accident earning power in HK cents (for s.10 periodical pay).",
                },
                "sick_leave_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SICK_LEAVE_DAYS,
                    "description": "Certified work-injury sick-leave days under s.10 (0..1096).",
                },
                "employee_headcount": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Total employee headcount for s.40 Fourth Schedule minimum insurance cover (>= 1).",
                },
            },
            "required": ["accident_date", "claim_type", "age_at_accident", "monthly_earnings_cents"],
        },
    }
]


def _age_bracket_for(age_at_accident: int) -> str:
    if age_at_accident < 40:
        return "under_40"
    if age_at_accident <= 55:
        return "40_to_55"
    return "56_or_above"


def eval_employees_comp(
    *,
    accident_date: str,
    claim_type: str,
    age_at_accident: int,
    monthly_earnings_cents: int,
    funeral_expenses_claimed_cents: int = 0,
    constant_attention_claimed_cents: int = 0,
    loss_of_earning_capacity_bps: int = 0,
    post_accident_earning_power_cents: int = 0,
    sick_leave_days: int = 0,
    employee_headcount: int = 1,
) -> dict[str, Any]:
    """Evaluate Cap. 282 statutory compensation caps and s.40 minimum insurance cover."""
    acc_date = req_iso_date(accident_date, "accident_date")
    if acc_date < MIN_SUPPORTED_DATE:
        raise ValueError(
            f"Unsupported accident_date {acc_date.isoformat()}: must be on or after {MIN_SUPPORTED_DATE.isoformat()}."
        )
    if claim_type not in CLAIM_TYPES:
        raise ValueError(f"Unsupported claim_type: {claim_type!r}")
    if age_at_accident < 1 or age_at_accident > MAX_AGE:
        raise ValueError(f"age_at_accident must be in 1..{MAX_AGE}.")
    if monthly_earnings_cents < 0:
        raise ValueError("monthly_earnings_cents must be >= 0.")
    if funeral_expenses_claimed_cents < 0:
        raise ValueError("funeral_expenses_claimed_cents must be >= 0.")
    if constant_attention_claimed_cents < 0:
        raise ValueError("constant_attention_claimed_cents must be >= 0.")
    if loss_of_earning_capacity_bps < 0 or loss_of_earning_capacity_bps > BPS_DENOMINATOR:
        raise ValueError(f"loss_of_earning_capacity_bps must be in 0..{BPS_DENOMINATOR}.")
    if claim_type == "permanent_partial_incapacity" and loss_of_earning_capacity_bps < 1:
        raise ValueError("loss_of_earning_capacity_bps must be >= 1 for permanent_partial_incapacity.")
    if post_accident_earning_power_cents < 0:
        raise ValueError("post_accident_earning_power_cents must be >= 0.")
    if sick_leave_days < 0 or sick_leave_days > MAX_SICK_LEAVE_DAYS:
        raise ValueError(f"sick_leave_days must be in 0..{MAX_SICK_LEAVE_DAYS}.")
    if employee_headcount < 1:
        raise ValueError("employee_headcount must be >= 1.")

    fact_data = load_fact_json(FACT_FILE)
    schedule_regime = "2025-04-17_current" if acc_date >= UPGRADE_DATE else "2023-04-13_to_2025-04-16"
    sched = fact_data["schedules"][schedule_regime]

    ceiling = int(sched["monthly_earnings_ceiling_cents"])
    s11_5_min = int(sched["s11_5_min_monthly_earnings_cents"])
    fatal_min = int(sched["fatal_min_compensation_cents"])
    funeral_cap = int(sched["funeral_expenses_cap_cents"])
    pti_min = int(sched["pti_min_compensation_cents"])
    constant_attention_cap = int(sched["constant_attention_cap_cents"])

    age_bracket = _age_bracket_for(age_at_accident)
    age_row = fact_data["age_multipliers"][age_bracket]
    fatal_months = int(age_row["fatal_months"])
    pti_months = int(age_row["pti_months"])

    s40_cfg = fact_data["s40_fourth_schedule_insurance_cents"]
    headcount_threshold = int(s40_cfg["employee_headcount_threshold"])
    s40_min_insurance_cover_cents = (
        int(s40_cfg["up_to_200_employees_cents"])
        if employee_headcount <= headcount_threshold
        else int(s40_cfg["over_200_employees_cents"])
    )

    s10_cfg = fact_data["s10_sick_leave"]
    s10_num = int(s10_cfg["numerator"])
    s10_den = int(s10_cfg["denominator"])
    s10_days_per_month = int(s10_cfg["days_per_month"])

    monthly_earnings_ceiling_cents: int | None
    base_pti_compensation_cents: int | None

    if claim_type == "fatal":
        monthly_earnings_ceiling_cents = ceiling
        age_multiplier_months = fatal_months
        effective_monthly_earnings_cents = min(max(monthly_earnings_cents, s11_5_min), ceiling)
        raw_lump_sum = effective_monthly_earnings_cents * age_multiplier_months
        minimum_floor_applied = raw_lump_sum < fatal_min
        lump_sum_compensation_cents = max(raw_lump_sum, fatal_min)
        base_pti_compensation_cents = None
        funeral_reimbursement_cents = min(funeral_expenses_claimed_cents, funeral_cap)
        constant_attention_award_cents = 0
        periodical_payment_cents = 0
        total_statutory_payable_cents = lump_sum_compensation_cents + funeral_reimbursement_cents
    elif claim_type == "permanent_total_incapacity":
        monthly_earnings_ceiling_cents = ceiling
        age_multiplier_months = pti_months
        effective_monthly_earnings_cents = min(max(monthly_earnings_cents, s11_5_min), ceiling)
        raw_pti = effective_monthly_earnings_cents * age_multiplier_months
        minimum_floor_applied = raw_pti < pti_min
        base_pti_compensation_cents = max(raw_pti, pti_min)
        lump_sum_compensation_cents = base_pti_compensation_cents
        funeral_reimbursement_cents = 0
        constant_attention_award_cents = min(constant_attention_claimed_cents, constant_attention_cap)
        periodical_payment_cents = 0
        total_statutory_payable_cents = lump_sum_compensation_cents + constant_attention_award_cents
    elif claim_type == "permanent_partial_incapacity":
        monthly_earnings_ceiling_cents = ceiling
        age_multiplier_months = pti_months
        effective_monthly_earnings_cents = min(max(monthly_earnings_cents, s11_5_min), ceiling)
        raw_pti = effective_monthly_earnings_cents * age_multiplier_months
        minimum_floor_applied = raw_pti < pti_min
        base_pti_compensation_cents = max(raw_pti, pti_min)
        lump_sum_compensation_cents = (base_pti_compensation_cents * loss_of_earning_capacity_bps) // BPS_DENOMINATOR
        funeral_reimbursement_cents = 0
        constant_attention_award_cents = 0
        periodical_payment_cents = 0
        total_statutory_payable_cents = lump_sum_compensation_cents
    else:
        monthly_earnings_ceiling_cents = None
        age_multiplier_months = 0
        effective_monthly_earnings_cents = max(monthly_earnings_cents, s11_5_min)
        minimum_floor_applied = monthly_earnings_cents < s11_5_min
        base_pti_compensation_cents = None
        lump_sum_compensation_cents = 0
        funeral_reimbursement_cents = 0
        constant_attention_award_cents = 0
        monthly_loss = max(0, effective_monthly_earnings_cents - post_accident_earning_power_cents)
        periodical_payment_cents = (monthly_loss * s10_num * sick_leave_days) // (s10_den * s10_days_per_month)
        total_statutory_payable_cents = periodical_payment_cents

    return {
        "ok": True,
        "rule_id": "labour.cap282.ec_compensation_caps",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap282.EmployeesComp.ec_2025_04_17_schedule_dominates_prior_schedule",
            "HKRules.Rules.Cap282.EmployeesComp.ec_age_multiplier_antitone_and_pti_exceeds_fatal",
            "HKRules.Rules.Cap282.EmployeesComp.ec_lump_sum_bounded_by_floor_and_ceiling",
            "HKRules.Rules.Cap282.EmployeesComp.ec_s10_periodical_pay_uncapped_above_monthly_ceiling",
            "HKRules.Rules.Cap282.EmployeesComp.ec_s40_compulsory_insurance_step_at_200_headcount",
        ],
        "schedule_regime": schedule_regime,
        "claim_type": claim_type,
        "age_bracket": age_bracket,
        "age_multiplier_months": age_multiplier_months,
        "monthly_earnings_ceiling_cents": monthly_earnings_ceiling_cents,
        "effective_monthly_earnings_cents": effective_monthly_earnings_cents,
        "minimum_floor_applied": minimum_floor_applied,
        "base_pti_compensation_cents": base_pti_compensation_cents,
        "lump_sum_compensation_cents": lump_sum_compensation_cents,
        "funeral_reimbursement_cents": funeral_reimbursement_cents,
        "constant_attention_award_cents": constant_attention_award_cents,
        "periodical_payment_cents": periodical_payment_cents,
        "s10_earnings_ceiling_applied": False,
        "total_statutory_payable_cents": total_statutory_payable_cents,
        "s40_min_insurance_cover_cents": s40_min_insurance_cover_cents,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_employees_comp_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    acc_date = req_iso_date(arguments.get("accident_date"), "accident_date")
    claim_type = req_enum(arguments, "claim_type", CLAIM_TYPES)
    age_at_accident = req_int(arguments, "age_at_accident", min_val=1, max_val=MAX_AGE)
    monthly_earnings_cents = req_int(arguments, "monthly_earnings_cents", min_val=0)
    funeral_expenses_claimed_cents = req_int(arguments, "funeral_expenses_claimed_cents", default=0, min_val=0)
    constant_attention_claimed_cents = req_int(arguments, "constant_attention_claimed_cents", default=0, min_val=0)
    loss_of_earning_capacity_bps = req_int(
        arguments,
        "loss_of_earning_capacity_bps",
        default=0,
        min_val=0,
        max_val=BPS_DENOMINATOR,
    )
    post_accident_earning_power_cents = req_int(arguments, "post_accident_earning_power_cents", default=0, min_val=0)
    sick_leave_days = req_int(arguments, "sick_leave_days", default=0, min_val=0, max_val=MAX_SICK_LEAVE_DAYS)
    employee_headcount = req_int(arguments, "employee_headcount", default=1, min_val=1)
    return eval_employees_comp(
        accident_date=acc_date.isoformat(),
        claim_type=claim_type,
        age_at_accident=age_at_accident,
        monthly_earnings_cents=monthly_earnings_cents,
        funeral_expenses_claimed_cents=funeral_expenses_claimed_cents,
        constant_attention_claimed_cents=constant_attention_claimed_cents,
        loss_of_earning_capacity_bps=loss_of_earning_capacity_bps,
        post_accident_earning_power_cents=post_accident_earning_power_cents,
        sick_leave_days=sick_leave_days,
        employee_headcount=employee_headcount,
    )


HANDLERS = {"hk_employees_comp_eval": handle_hk_employees_comp_eval}
