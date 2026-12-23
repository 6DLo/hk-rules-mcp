"""Clean-room Cap. 622 ss. 359-366A & Schedule 3 Reporting Exemption Evaluator (?packs=accounting)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

PACK = "accounting"
ENTITY_TYPES = ("private", "guarantee", "public_or_other")
PRIOR_QUAL_ROUTES = ("none", "small_private", "eligible_private", "small_guarantee", "unanimous_s359_1_b")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_sch3_mixed_group_amendment": "2019-02-01",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap622_sch3_reporting_eval",
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) ss. 359-366A & Schedule 3 reporting-exemption "
            "eligibility (simplified SME financial reporting gates): Small Private 2-of-3 (HK$100M / HK$100M / 100), "
            "Eligible Private 2-of-3 (HK$200M / HK$200M / 100 + >=75% vote & 0 objection), s.359(1)(b) standalone "
            "100% written agreement, Small Guarantee (HK$25M), Sch. 3 s.2(1) non-12m revenue pro-rating, "
            "s.359(4) regulated exclusions, and 2-consecutive-year entry/exit transitions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity_type": {
                    "type": "string",
                    "enum": list(ENTITY_TYPES),
                    "description": "'private' (limited by shares), 'guarantee' (limited by guarantee), or 'public_or_other'.",
                },
                "annual_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total revenue for the accounting period in integer HKD cents (post-elimination if group).",
                },
                "total_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total assets at end of financial year in integer HKD cents (required when entity_type='private').",
                },
                "average_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10_000_000,
                    "description": "Average number of employees during financial year (required when entity_type='private').",
                },
                "accounting_period_months": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 18,
                    "default": 12,
                    "description": "Financial year length in months (1..18; Sch. 3 s.2(1) pro-rates revenue cap only, not assets/employees).",
                },
                "is_group": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when evaluating a holding company and its consolidated group under ss. 359(2)/(3), 364-366A.",
                },
                "is_member_of_corporate_group": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the company was a parent or subsidiary in any corporate group during the year (blocks s.359(1)(b)).",
                },
                "is_ineligible_regulated_entity": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if entity (or any group member) is a bank, SFC-licensed corp, insurer, or deposit-taker under s.359(4).",
                },
                "member_approval_voting_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10_000,
                    "default": 0,
                    "description": "Voting rights in favour of s.360 reporting exemption in basis points (7500 = 75.00%).",
                },
                "any_member_voted_against_or_objected": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if any member voted against the s.360 resolution or lodged timely written objection.",
                },
                "unanimous_written_member_agreement": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if 100% of members agreed in writing for the financial year under s.359(1)(b).",
                },
                "is_first_financial_year": {
                    "type": "boolean",
                    "default": True,
                    "description": "True for the company's first financial year; False triggers 2-consecutive-year entry/exit rules (ss. 361-366).",
                },
                "prior_year_qualification_route": {
                    "type": "string",
                    "enum": list(PRIOR_QUAL_ROUTES),
                    "default": "none",
                    "description": (
                        "When is_first_financial_year=False, the route under which the company/group qualified in the "
                        "prior financial year: 'none', 'small_private', 'eligible_private', 'small_guarantee', or 'unanimous_s359_1_b'."
                    ),
                },
                "prior_year_size_met_small": {
                    "type": "boolean",
                    "default": False,
                    "description": "When is_first_financial_year=False, True if the small size test (HK$100M / HK$25M) passed last year.",
                },
                "prior_year_size_met_eligible": {
                    "type": "boolean",
                    "default": False,
                    "description": "When is_first_financial_year=False, True if the higher eligible private size test (HK$200M) passed last year.",
                },
            },
            "required": ["entity_type", "annual_revenue_cents"],
        },
    }
]


def _two_year_size_gate(*, is_first_year: bool, qualified_prior: bool, prior_met: bool, curr_met: bool) -> tuple[bool, str]:
    if is_first_year:
        return curr_met, ("first_year_pass" if curr_met else "first_year_fail")
    if qualified_prior:
        if curr_met:
            return True, "continuing_size_met"
        if prior_met:
            return True, "retained_under_one_year_grace"
        return False, "exited_after_two_consecutive_failures"
    if curr_met and prior_met:
        return True, "entered_after_two_consecutive_passes"
    if curr_met and not prior_met:
        return False, "blocked_pending_second_consecutive_qualifying_year"
    return False, "size_not_met"


def handle_cap622_sch3(arguments: dict[str, Any]) -> dict[str, Any]:
    params = load_fact_json("facts/cap622_sch3_reporting.json")
    th = params["thresholds"]

    entity_type = req_enum(arguments, "entity_type", ENTITY_TYPES)
    rev_cents = req_int(arguments, "annual_revenue_cents", min_val=0)
    months = req_int(arguments, "accounting_period_months", default=12, min_val=1, max_val=18)

    is_group = req_bool(arguments, "is_group", default=False)
    is_corp_group_member = req_bool(arguments, "is_member_of_corporate_group", default=False)
    in_corp_group = is_group or is_corp_group_member
    is_regulated = req_bool(arguments, "is_ineligible_regulated_entity", default=False)

    vote_bps = req_int(arguments, "member_approval_voting_bps", default=0, min_val=0, max_val=10_000)
    any_objected = req_bool(arguments, "any_member_voted_against_or_objected", default=False)
    unanimous_written = req_bool(arguments, "unanimous_written_member_agreement", default=False)

    is_first_yr = req_bool(arguments, "is_first_financial_year", default=True)
    prior_route = req_enum(arguments, "prior_year_qualification_route", PRIOR_QUAL_ROUTES, default="none")
    prior_small = req_bool(arguments, "prior_year_size_met_small", default=False)
    prior_elig_raw = req_bool(arguments, "prior_year_size_met_eligible", default=False)
    prior_eligible = prior_small or prior_elig_raw

    qualified_prior_guar = prior_route == "small_guarantee"
    qualified_prior_small = prior_route == "small_private"
    qualified_prior_elig = prior_route == "eligible_private"

    if entity_type == "private":
        if "total_assets_cents" not in arguments or arguments["total_assets_cents"] is None:
            raise ValueError("Field 'total_assets_cents' is required when entity_type='private'.")
        if "average_employees" not in arguments or arguments["average_employees"] is None:
            raise ValueError("Field 'average_employees' is required when entity_type='private'.")
    assets_cents = req_int(arguments, "total_assets_cents", default=0, min_val=0)
    employees = req_int(arguments, "average_employees", default=0, min_val=0, max_val=10_000_000)

    std_months = int(th["standard_financial_year_months"])
    small_rev_cap = int(th["small_private_revenue_max_cents"])
    small_ast_cap = int(th["small_private_assets_max_cents"])
    small_emp_cap = int(th["small_private_employees_max"])
    elig_rev_cap = int(th["eligible_private_revenue_max_cents"])
    elig_ast_cap = int(th["eligible_private_assets_max_cents"])
    elig_emp_cap = int(th["eligible_private_employees_max"])
    elig_min_bps = int(th["eligible_private_min_voting_approval_bps"])
    guar_rev_cap = int(th["small_guarantee_revenue_max_cents"])

    base_out: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap622.sch3.reporting_exemption",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_regulated_or_public_always_ineligible",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_small_private_antitone_in_metrics",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_small_size_implies_eligible_size",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_s360_single_objection_blocks_eligible_route",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_s359_1_b_blocked_for_group_members",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_two_year_grace_retains_single_spike_year",
            "HKRules.Rules.Cap622.Sch3Reporting.sch3_non_small_prior_route_requires_two_consecutive_years",
        ],
        "regime_applied": "Companies Ordinance (Cap. 622) ss. 359-366A & Schedule 3 reporting exemption",
        "entity_type": entity_type,
        "is_group": is_group,
        "accounting_period_months": months,
        "revenue_prorated_to_12m": months != std_months,
        "fact_provenance": [fact_pin_for("facts/cap622_sch3_reporting.json")],
    }

    if is_regulated or entity_type == "public_or_other":
        reason = (
            "cap622_s359_4_excluded_regulated_entity"
            if is_regulated
            else "public_company_not_eligible_for_reporting_exemption"
        )
        return {
            **base_out,
            "eligible": False,
            "qualification_route": "disqualified",
            "member_approval_required": False,
            "small_2of3_criteria_passed": 0,
            "eligible_2of3_criteria_passed": 0,
            "two_year_transition_state": "disqualified",
            "disqualification_reasons": [reason],
        }

    warnings: list[str] = []

    if entity_type == "guarantee":
        # Exact cross-multiplication: (rev / months) * 12 <= guar_rev_cap  <=>  rev * 12 <= guar_rev_cap * months
        curr_guar_ok = (rev_cents * std_months) <= (guar_rev_cap * months)
        gate_ok, transition_state = _two_year_size_gate(
            is_first_year=is_first_yr,
            qualified_prior=qualified_prior_guar,
            prior_met=prior_small,
            curr_met=curr_guar_ok,
        )
        if transition_state == "retained_under_one_year_grace":
            warnings.append(
                "Cap. 622 ss. 363/366 two-year exit rule retains small guarantee exemption after a single year above HK$25M."
            )
        elif transition_state == "blocked_pending_second_consecutive_qualifying_year":
            warnings.append(
                "Cap. 622 ss. 363/366 requires meeting the HK$25M revenue limit for 2 consecutive financial years to re-enter after year 1."
            )
        out = {
            **base_out,
            "eligible": gate_ok,
            "qualification_route": (
                "small_guarantee_group" if (gate_ok and is_group) else ("small_guarantee_company" if gate_ok else "disqualified")
            ),
            "small_2of3_criteria_passed": 0,
            "eligible_2of3_criteria_passed": 0,
            "current_year_small_size_met": curr_guar_ok,
            "two_year_transition_state": transition_state,
            "member_approval_required": False,
            "disqualification_reasons": [] if gate_ok else [transition_state],
        }
        if warnings:
            out["stale_weight_warning"] = " | ".join(warnings)
        return out

    # entity_type == "private": evaluate 2-of-3 Small (HK$100M) and Eligible (HK$200M)
    rev_100m_ok = (rev_cents * std_months) <= (small_rev_cap * months)
    ast_100m_ok = assets_cents <= small_ast_cap
    emp_100_ok = employees <= small_emp_cap
    small_passed_count = int(rev_100m_ok) + int(ast_100m_ok) + int(emp_100_ok)
    curr_small_ok = small_passed_count >= int(th["two_of_three_min_conditions"])

    rev_200m_ok = (rev_cents * std_months) <= (elig_rev_cap * months)
    ast_200m_ok = assets_cents <= elig_ast_cap
    emp_elig_ok = employees <= elig_emp_cap
    elig_passed_count = int(rev_200m_ok) + int(ast_200m_ok) + int(emp_elig_ok)
    curr_elig_ok = elig_passed_count >= int(th["two_of_three_min_conditions"])

    small_gate_ok, small_transition = _two_year_size_gate(
        is_first_year=is_first_yr,
        qualified_prior=qualified_prior_small,
        prior_met=prior_small,
        curr_met=curr_small_ok,
    )
    elig_gate_ok, elig_transition = _two_year_size_gate(
        is_first_year=is_first_yr,
        qualified_prior=qualified_prior_elig,
        prior_met=prior_eligible,
        curr_met=curr_elig_ok,
    )

    s360_vote_ok = (vote_bps >= elig_min_bps) and (not any_objected)
    s359_1_b_ok = unanimous_written and (not in_corp_group)

    reasons: list[str] = []
    if small_gate_ok:
        eligible = True
        route = "small_private_group" if is_group else "small_private_company"
        member_vote_req = False
        active_transition = small_transition
        if small_transition == "retained_under_one_year_grace":
            warnings.append(
                "Cap. 622 ss. 361/364 two-year grace retains Small Private exemption despite failing 2-of-3 HK$100M tests in 1 year."
            )
    elif elig_gate_ok and s360_vote_ok:
        eligible = True
        route = "eligible_private_group_s360" if is_group else "eligible_private_company_s360"
        member_vote_req = True
        active_transition = elig_transition
        if elig_transition == "retained_under_one_year_grace":
            warnings.append(
                "Cap. 622 ss. 362/365 two-year grace retains Eligible Private size status with valid s.360 >=75% approval."
            )
    elif s359_1_b_ok:
        eligible = True
        route = "standalone_private_unanimous_s359_1_b"
        member_vote_req = True
        active_transition = "annual_unanimous_written_agreement"
    else:
        eligible = False
        route = "disqualified"
        member_vote_req = not small_gate_ok
        active_transition = elig_transition if (curr_elig_ok and s360_vote_ok) else small_transition

        if small_transition == "blocked_pending_second_consecutive_qualifying_year":
            reasons.append("small_private_blocked_pending_second_consecutive_year")
            warnings.append(
                "Cap. 622 ss. 361/364 requires passing 2-of-3 Small Private tests for 2 consecutive financial years to enter after year 1."
            )
        if elig_gate_ok and not s360_vote_ok:
            if any_objected and vote_bps >= elig_min_bps:
                reasons.append("s360_blocked_by_member_vote_against_or_objection")
                warnings.append(
                    "Cap. 622 s.360 disqualifies Eligible Private approval if even 1 member votes against or objects, despite >=75% votes in favour."
                )
            else:
                reasons.append("s360_member_approval_below_75pct")
        elif not elig_gate_ok:
            reasons.append(f"size_or_transition_failed_{active_transition}")

        if unanimous_written and in_corp_group:
            reasons.append("s359_1_b_unanimous_agreement_unavailable_to_corporate_group_members")
            warnings.append(
                "Cap. 622 s.359(1)(b) 100% written member agreement applies only to standalone private companies not in a corporate group."
            )

    out = {
        **base_out,
        "eligible": eligible,
        "qualification_route": route,
        "member_approval_required": member_vote_req,
        "small_2of3_criteria_passed": small_passed_count,
        "eligible_2of3_criteria_passed": elig_passed_count,
        "small_checks": {
            "revenue_le_100m_prorated": rev_100m_ok,
            "assets_le_100m": ast_100m_ok,
            "employees_le_100": emp_100_ok,
        },
        "eligible_checks": {
            "revenue_le_200m_prorated": rev_200m_ok,
            "assets_le_200m": ast_200m_ok,
            "employees_le_100": emp_elig_ok,
            "s360_vote_ge_75pct_and_zero_objection": s360_vote_ok,
        },
        "two_year_transition_state": active_transition,
        "disqualification_reasons": reasons,
    }
    if warnings:
        out["stale_weight_warning"] = " | ".join(warnings)
    return out


HANDLERS = {"hk_cap622_sch3_reporting_eval": handle_cap622_sch3}
