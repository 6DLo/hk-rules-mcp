"""Cap. 112 Schedule 16D (9 Dec 2026 CSA) Multi-Strategy Hedge Fund Pod Carry & Pillar Two GMT Delinking."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

FACT_FILE = "facts/cap112_funds_2026.json"
PACK = "funds"
WATERFALL_SCOPES = ("pod", "whole_fund")
MAX_SIGNED_PNL_CENTS = 10_000_000_000_000_000
STATUTORY_CUTOFFS = {"cap112_sch16d_carry_reform_2026": "2025-04-01"}

LEAN_THEOREMS = [
    "HKRules.Rules.IRD.CarriedInterest2026.pod_carry_non_tainting",
    "HKRules.Rules.IRD.CarriedInterest2026.gmt_employee_salaries_delinked",
    "HKRules.Rules.IRD.CarriedInterest2026.pre_april_2025_accrual_zero",
    "HKRules.Rules.IRD.CarriedInterest2026.carry_allocation_conservation",
    "HKRules.Rules.IRD.CarriedInterest2026.employee_holdco_preserves_salaries_exclusion",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_carried_interest_eval",
        "description": (
            "Proof-carrying Hong Kong Cap. 112 ss.40AC-40AD & Schedule 16D Eligible Carried Interest "
            "evaluator (9 Dec 2026 Amendment Ordinance & Committee Stage Amendments, retroactive from "
            "2025-04-01 / YoA 2025/26; Tier 3 Lean 4.36.0 verified). Supports multi-strategy hedge fund "
            "pod/sub-portfolio performance waterfalls (non-tainted by sibling pod losses), abolishes HKMA "
            "certification and hurdle-rate gates, delinks employee 100% Salaries Tax exclusion from "
            "BEPS 2.0 Pillar Two manager 0% Profits Tax elections (including via employee-owned carry "
            "entities), and rejects pre-2025-04-01 accruals, prop trading, and management-fee bonuses."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "is_qualifying_fund": {
                    "type": "boolean",
                    "description": "True if the payer fund qualifies under Cap. 112 s.20AM (false for proprietary trading desks; default True).",
                },
                "is_qualifying_payer": {
                    "type": "boolean",
                    "description": "True if paid by a qualifying fund, associated SPE/entity, or Innovation and Technology Venture Fund Corporation (default True).",
                },
                "waterfall_scope": {
                    "type": "string",
                    "enum": list(WATERFALL_SCOPES),
                    "description": "Performance waterfall reference portfolio ('pod' for multi-strategy sub-portfolio right or 'whole_fund'; default 'pod').",
                },
                "target_pod_profit_cents": {
                    "type": "integer",
                    "description": "Signed net investment profit/loss of the target pod or portfolio in exact HK cents (may be negative).",
                },
                "other_pods_net_cents": {
                    "type": "integer",
                    "description": "Signed net investment profit/loss across all sibling pods in the umbrella fund in exact HK cents (default 0).",
                },
                "has_non_discretionary_specified_right": {
                    "type": "boolean",
                    "description": "True if carried interest arises under an upfront, non-discretionary 'specified right' agreement (default True).",
                },
                "has_significant_non_accrual_risk": {
                    "type": "boolean",
                    "description": "True if payment bears significant risk of zero receipt/accrual depending on investment performance (default True).",
                },
                "is_attributable_to_capital_or_mgmt_fee_pool": {
                    "type": "boolean",
                    "description": "True if return is attributable to invested capital or funded from a fixed/discretionary management-fee bonus pool (default False).",
                },
                "accrual_date": {
                    "type": "string",
                    "description": "Date on which the carried interest accrued or was received in YYYY-MM-DD (must be >= 2025-04-01 to qualify).",
                },
                "manager_is_qualifying_person": {
                    "type": "boolean",
                    "description": "True if the investment manager is a Schedule 16D qualifying person providing HK investment management services (default True).",
                },
                "manager_hk_qualified_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Manager's average full-time qualified Hong Kong employees in the basis period (>= 2 required).",
                },
                "manager_hk_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Manager's annual Hong Kong operating expenditure in exact HK cents (>= HK$2,000,000 = 200000000 required).",
                },
                "manager_claims_profits_tax_concession": {
                    "type": "boolean",
                    "description": "True if the corporate manager claims the 0% Profits Tax concession (False for BEPS 2.0 Pillar Two GMT groups foregoing corporate claim; default True).",
                },
                "employee_performs_hk_im_services": {
                    "type": "boolean",
                    "description": "True if the individual performs investment management duties in Hong Kong for/on behalf of the qualifying person (default True).",
                },
                "paid_via_employee_owned_entity": {
                    "type": "boolean",
                    "description": "True if carried interest is routed via an entity wholly owned by qualifying employees (permitted under 2026 amendments; default False).",
                },
                "manager_carry_allocation_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Carried interest allocated to the corporate investment manager in exact HK cents (default 0).",
                },
                "employee_carry_allocation_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Carried interest allocated to the individual PM/analyst (directly or via employee-owned entity) in exact HK cents (default 0).",
                },
            },
            "required": [
                "target_pod_profit_cents",
                "accrual_date",
                "manager_hk_qualified_employees",
                "manager_hk_opex_cents",
            ],
        },
    }
]


def eval_carried_interest_2026(
    *,
    target_pod_profit_cents: int,
    accrual_date: str,
    manager_hk_qualified_employees: int,
    manager_hk_opex_cents: int,
    is_qualifying_fund: bool = True,
    is_qualifying_payer: bool = True,
    waterfall_scope: str = "pod",
    other_pods_net_cents: int = 0,
    has_non_discretionary_specified_right: bool = True,
    has_significant_non_accrual_risk: bool = True,
    is_attributable_to_capital_or_mgmt_fee_pool: bool = False,
    manager_is_qualifying_person: bool = True,
    manager_claims_profits_tax_concession: bool = True,
    employee_performs_hk_im_services: bool = True,
    paid_via_employee_owned_entity: bool = False,
    manager_carry_allocation_cents: int = 0,
    employee_carry_allocation_cents: int = 0,
) -> dict[str, Any]:
    if waterfall_scope not in WATERFALL_SCOPES:
        raise ValueError(f"Unsupported waterfall_scope: {waterfall_scope!r}")
    if (
        manager_hk_qualified_employees < 0
        or manager_hk_opex_cents < 0
        or manager_carry_allocation_cents < 0
        or employee_carry_allocation_cents < 0
    ):
        raise ValueError("Employee count, HK OPEX, and carry allocations must be non-negative integers.")

    accrual_key, accrual_iso = parse_ymd_key(accrual_date)
    schedule = load_fact_json(FACT_FILE)
    min_emps = int(schedule["substance_min_qualified_hk_employees"])
    min_opex = int(schedule["substance_min_hk_annual_opex_cents"])

    umbrella_fund_net_profit_cents = target_pod_profit_cents + other_pods_net_cents
    relevant_reference_profit_cents = (
        target_pod_profit_cents if waterfall_scope == "pod" else umbrella_fund_net_profit_cents
    )
    manager_substance_passed = (
        manager_hk_qualified_employees >= min_emps and manager_hk_opex_cents >= min_opex
    )

    disqualification_reason: str | None = None
    if accrual_key < 20250401:
        disqualification_reason = "accrued_before_2025_04_01"
    elif not is_qualifying_fund:
        disqualification_reason = "not_a_qualifying_fund_or_prop_trading"
    elif not is_qualifying_payer:
        disqualification_reason = "not_a_qualifying_payer"
    elif is_attributable_to_capital_or_mgmt_fee_pool:
        disqualification_reason = "attributable_to_capital_or_mgmt_fee_pool"
    elif not has_non_discretionary_specified_right:
        disqualification_reason = "missing_non_discretionary_specified_right"
    elif not has_significant_non_accrual_risk:
        disqualification_reason = "missing_significant_non_accrual_risk"
    elif relevant_reference_profit_cents <= 0:
        disqualification_reason = "non_positive_reference_portfolio_profit"
    elif not manager_is_qualifying_person:
        disqualification_reason = "not_a_qualifying_person_manager"
    elif not manager_substance_passed:
        disqualification_reason = "manager_substance_shortfall"

    eligible_carried_interest = disqualification_reason is None

    if eligible_carried_interest and manager_claims_profits_tax_concession:
        manager_profits_tax_exempt_cents = manager_carry_allocation_cents
    else:
        manager_profits_tax_exempt_cents = 0
    manager_taxable_carry_cents = manager_carry_allocation_cents - manager_profits_tax_exempt_cents

    employee_qualifies_for_salaries_concession = eligible_carried_interest and employee_performs_hk_im_services
    if employee_qualifies_for_salaries_concession:
        employee_salaries_tax_excluded_cents = employee_carry_allocation_cents
    else:
        employee_salaries_tax_excluded_cents = 0
    employee_taxable_salaries_cents = employee_carry_allocation_cents - employee_salaries_tax_excluded_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.cap112.sch16d_carry_2026",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": (
            "Cap. 112 ss.40AC-40AD & Schedule 16D Eligible Carried Interest (9 Dec 2026 Amendment "
            "Ordinance & CSA, retroactive >= 2025-04-01: 0% Profits Tax & 100% Salaries Tax exclusion; "
            "HKMA certification & hurdle rate abolished; pod waterfalls & Pillar Two GMT delinking)"
        ),
        "accrual_date": accrual_iso,
        "waterfall_scope": waterfall_scope,
        "eligible_carried_interest": eligible_carried_interest,
        "relevant_reference_profit_cents": relevant_reference_profit_cents,
        "umbrella_fund_net_profit_cents": umbrella_fund_net_profit_cents,
        "manager_substance_passed": manager_substance_passed,
        "manager_claims_profits_tax_concession": manager_claims_profits_tax_concession,
        "paid_via_employee_owned_entity": paid_via_employee_owned_entity,
        "employee_qualifies_for_salaries_concession": employee_qualifies_for_salaries_concession,
        "manager_profits_tax_exempt_cents": manager_profits_tax_exempt_cents,
        "manager_profits_tax_exempt_hkd": format_hkd(manager_profits_tax_exempt_cents),
        "manager_taxable_carry_cents": manager_taxable_carry_cents,
        "employee_salaries_tax_excluded_cents": employee_salaries_tax_excluded_cents,
        "employee_salaries_tax_excluded_hkd": format_hkd(employee_salaries_tax_excluded_cents),
        "employee_taxable_salaries_cents": employee_taxable_salaries_cents,
        "disqualification_reason": disqualification_reason,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
        "lean_theorems": list(LEAN_THEOREMS),
    }

    if eligible_carried_interest and waterfall_scope == "pod" and umbrella_fund_net_profit_cents <= 0:
        res["stale_weight_warning"] = (
            "9 Dec 2026 Committee Stage Amendments to Cap. 112 Schedule 16D confirm that a pod PM's "
            "non-discretionary 'specified right' tied to positive pod profit qualifies even when sibling "
            "pod losses push umbrella-fund net P&L negative."
        )
    elif (
        eligible_carried_interest
        and not manager_claims_profits_tax_concession
        and employee_salaries_tax_excluded_cents > 0
    ):
        res["stale_weight_warning"] = (
            "2026 Cap. 112 Schedule 16D delinks employee 100% Salaries Tax exclusion from the corporate "
            "manager's 0% Profits Tax election so BEPS 2.0 Pillar Two (GMT) groups do not forfeit PM relief."
        )
    elif disqualification_reason == "accrued_before_2025_04_01":
        res["stale_weight_warning"] = (
            "Enhanced Schedule 16D hedge-fund carried interest relief applies retroactively from "
            "1 April 2025 (YoA 2025/26); carry accrued prior to 2025-04-01 remains excluded."
        )
    return res


def handle_hk_carried_interest_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    return eval_carried_interest_2026(
        is_qualifying_fund=req_bool(arguments, "is_qualifying_fund", default=True),
        is_qualifying_payer=req_bool(arguments, "is_qualifying_payer", default=True),
        waterfall_scope=req_enum(arguments, "waterfall_scope", WATERFALL_SCOPES, default="pod"),
        target_pod_profit_cents=req_int(
            arguments,
            "target_pod_profit_cents",
            min_val=-MAX_SIGNED_PNL_CENTS,
            max_val=MAX_SIGNED_PNL_CENTS,
        ),
        other_pods_net_cents=req_int(
            arguments,
            "other_pods_net_cents",
            default=0,
            min_val=-MAX_SIGNED_PNL_CENTS,
            max_val=MAX_SIGNED_PNL_CENTS,
        ),
        has_non_discretionary_specified_right=req_bool(
            arguments, "has_non_discretionary_specified_right", default=True
        ),
        has_significant_non_accrual_risk=req_bool(arguments, "has_significant_non_accrual_risk", default=True),
        is_attributable_to_capital_or_mgmt_fee_pool=req_bool(
            arguments, "is_attributable_to_capital_or_mgmt_fee_pool", default=False
        ),
        accrual_date=req_iso_date(arguments.get("accrual_date"), "accrual_date").isoformat(),
        manager_is_qualifying_person=req_bool(arguments, "manager_is_qualifying_person", default=True),
        manager_hk_qualified_employees=req_int(arguments, "manager_hk_qualified_employees", min_val=0),
        manager_hk_opex_cents=req_int(arguments, "manager_hk_opex_cents", min_val=0),
        manager_claims_profits_tax_concession=req_bool(
            arguments, "manager_claims_profits_tax_concession", default=True
        ),
        employee_performs_hk_im_services=req_bool(arguments, "employee_performs_hk_im_services", default=True),
        paid_via_employee_owned_entity=req_bool(arguments, "paid_via_employee_owned_entity", default=False),
        manager_carry_allocation_cents=req_int(
            arguments, "manager_carry_allocation_cents", default=0, min_val=0
        ),
        employee_carry_allocation_cents=req_int(
            arguments, "employee_carry_allocation_cents", default=0, min_val=0
        ),
    )


HANDLERS = {"hk_carried_interest_eval": handle_hk_carried_interest_eval}
