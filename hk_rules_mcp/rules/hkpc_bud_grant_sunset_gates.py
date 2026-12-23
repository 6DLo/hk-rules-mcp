"""HKPC BUD Fund (14 Mar 2025 1:3 matching, 15 Jun 2026 HK$150k Easy BUD, 1 Jul 2026 EMF merger) & TVP sunset evaluator."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/hkpc_bud_grant_sunset_gates.json"
RULE_ID = "hk_statutes.hkpc.bud_grant_sunset_gates"

STATUTORY_CUTOFFS = {
    "tvp_permanent_closure": "2024-12-31",
    "bud_emf_1to3_matching": "2025-03-14",
    "easy_bud_150k_cap": "2026-06-15",
    "emf_bud_consolidation": "2026-07-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKPC.BudGrantSunset.bud_grant_four_cap_upper_bound",
    "HKRules.Rules.HKPC.BudGrantSunset.bud_1to3_le_legacy_1to1",
    "HKRules.Rules.HKPC.BudGrantSunset.bud_initial_payment_cut_2025",
    "HKRules.Rules.HKPC.BudGrantSunset.easy_bud_cap_expansion_2026",
    "HKRules.Rules.HKPC.BudGrantSunset.easy_bud_cooldown_and_next_day_soundness",
    "HKRules.Rules.HKPC.BudGrantSunset.tvp_and_standalone_emf_sunset_soundness",
    "HKRules.Rules.HKPC.BudGrantSunset.bud_ecommerce_and_ip_subcaps_bound",
    "HKRules.Rules.HKPC.BudGrantSunset.emf_standalone_cap_and_window_bound",
    "HKRules.Rules.HKPC.BudGrantSunset.bud_procurement_quotations_monotone",
)

PROGRAMMES = ("bud_general", "bud_ecommerce_easy", "easy_bud", "emf_standalone", "tvp")
BUD_PROGRAMMES = frozenset({"bud_general", "bud_ecommerce_easy", "easy_bud"})

MAX_AMOUNT_CENTS = 100_000_000_000  # HK$1B input sanity bound
MAX_PROJECTS = 10_000
MAX_DURATION_MONTHS = 120

_PROPERTIES: dict[str, Any] = {
    "programme": {
        "type": "string",
        "enum": list(PROGRAMMES),
        "description": "Funding programme/track: bud_general, bud_ecommerce_easy, easy_bud, emf_standalone, or tvp.",
    },
    "application_date": {
        "type": "string",
        "format": "date",
        "description": "Application submission/receipt date (YYYY-MM-DD).",
    },
    "eligible_spend_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Eligible project expenditure excluding audit fee, in HK cents.",
    },
    "audit_fee_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "External CPA project audit fee in HK cents (capped at HK$5,000 Easy BUD / HK$10,000 General & E-commerce Easy).",
    },
    "has_valid_br": {
        "type": "boolean",
        "default": True,
        "description": "Whether the applicant holds a valid Cap. 310 Business Registration.",
    },
    "is_listed_company": {
        "type": "boolean",
        "default": False,
        "description": "Whether the applicant is listed on HKEX Main Board, GEM, or an overseas exchange.",
    },
    "has_substantive_hk_ops": {
        "type": "boolean",
        "default": True,
        "description": "Whether the applicant maintains substantive business operations in Hong Kong.",
    },
    "project_duration_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DURATION_MONTHS,
        "default": 12,
        "description": "Proposed project duration in calendar months (max 12 Easy BUD; max 24 General/E-commerce Easy).",
    },
    "active_bud_funding_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Current ongoing approved BUD Fund funding in HK cents (against HK$800,000 concurrent ceiling).",
    },
    "cumulative_bud_used_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Cumulative lifetime BUD Fund funding already approved/used in HK cents (against HK$7,000,000 ceiling).",
    },
    "cumulative_bud_projects": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_PROJECTS,
        "default": 0,
        "description": "Cumulative lifetime approved BUD Fund projects (max 70).",
    },
    "cumulative_ecom_used_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Cumulative lifetime E-commerce Easy funding used in HK cents (against HK$1,000,000 ceiling).",
    },
    "ip_spend_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "IP registration spend portion inside eligible_spend_cents in HK cents.",
    },
    "cumulative_ip_used_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Cumulative lifetime IP registration grant used in HK cents (against HK$600,000 sub-cap).",
    },
    "emf_prior_cumulative_grant_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Prior cumulative standalone EMF grant used in HK cents (against HK$1,000,000 enterprise ceiling).",
    },
    "prior_easy_bud_submission_date": {
        "type": "string",
        "format": "date",
        "description": "Prior Easy BUD submission date (YYYY-MM-DD), regardless of outcome, for the 3-month cooldown.",
    },
    "earliest_contract_or_deposit_date": {
        "type": "string",
        "format": "date",
        "description": "Earliest contract signing or deposit payment date (YYYY-MM-DD) for Easy BUD next-day rule.",
    },
    "activity_completion_date": {
        "type": "string",
        "format": "date",
        "description": "Activity completion date (YYYY-MM-DD) for standalone EMF transitional claims (on or before 2026-06-30).",
    },
    "procurement_item_value_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Single-item procurement value in HK cents for mandatory quotation tier routing.",
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS = [
    {
        "name": "hk_sme_grant_bud_eval",
        "description": (
            "Evaluate Hong Kong SME grant eligibility, sunset gates, matching ratios, initial payments, "
            "track/concurrent/lifetime caps, Easy BUD 3-month cooldown and next-day commencement rule, "
            "and mandatory procurement quotation tiers for BUD Fund, Easy BUD, E-commerce Easy, EMF, and TVP "
            "in exact integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["programme", "application_date", "eligible_spend_cents"],
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_iso_date(args: dict[str, Any], key: str) -> dt.date:
    val = args.get(key)
    d = req_iso_date(val, key)
    if d.isoformat() != val:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return d


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _procurement_tier(value_cents: int, facts: dict[str, Any]) -> tuple[str, int, bool]:
    t1 = int(facts["procurement_tier1_max_cents"])
    t2 = int(facts["procurement_tier2_max_cents"])
    t3 = int(facts["procurement_tier3_max_cents"])
    t4 = int(facts["procurement_tier4_max_cents"])
    if value_cents <= t1:
        return "up_to_5k", 0, False
    if value_cents <= t2:
        return "over_5k_to_50k", 2, False
    if value_cents <= t3:
        return "over_50k_to_300k", 3, False
    if value_cents <= t4:
        return "over_300k_to_1_36m", 5, False
    return "open_tender", 5, True


def evaluate_bud_grant_sunset(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = set(arguments.keys()) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown parameter(s): {sorted(unknown)}")

    facts = load_fact_json(FACT_FILE)

    programme = req_enum(arguments, "programme", PROGRAMMES)
    app_date = _strict_iso_date(arguments, "application_date")
    eligible_spend = req_int(arguments, "eligible_spend_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    audit_fee = req_int(arguments, "audit_fee_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    has_valid_br = req_bool(arguments, "has_valid_br", default=True)
    is_listed = req_bool(arguments, "is_listed_company", default=False)
    has_hk_ops = req_bool(arguments, "has_substantive_hk_ops", default=True)
    duration_months = req_int(arguments, "project_duration_months", default=12, min_val=0, max_val=MAX_DURATION_MONTHS)
    active_bud = req_int(arguments, "active_bud_funding_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    cum_bud = req_int(arguments, "cumulative_bud_used_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    cum_projects = req_int(arguments, "cumulative_bud_projects", default=0, min_val=0, max_val=MAX_PROJECTS)
    cum_ecom = req_int(arguments, "cumulative_ecom_used_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    ip_spend = req_int(arguments, "ip_spend_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    cum_ip = req_int(arguments, "cumulative_ip_used_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    emf_prior_cum = req_int(arguments, "emf_prior_cumulative_grant_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    proc_val = req_int(arguments, "procurement_item_value_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)

    if ip_spend > eligible_spend:
        raise ValueError("ip_spend_cents cannot exceed eligible_spend_cents.")

    prior_easy_date: dt.date | None = None
    if "prior_easy_bud_submission_date" in arguments:
        prior_easy_date = _strict_iso_date(arguments, "prior_easy_bud_submission_date")

    contract_date: dt.date | None = None
    if "earliest_contract_or_deposit_date" in arguments:
        contract_date = _strict_iso_date(arguments, "earliest_contract_or_deposit_date")

    completion_date: dt.date | None = None
    if "activity_completion_date" in arguments:
        completion_date = _strict_iso_date(arguments, "activity_completion_date")

    tvp_last = dt.date.fromisoformat(facts["tvp_permanent_closure_last_date"])
    match_1to3_date = dt.date.fromisoformat(facts["bud_emf_1to3_matching_effective_date"])
    easy_150k_date = dt.date.fromisoformat(facts["easy_bud_150k_cap_effective_date"])
    emf_merger_date = dt.date.fromisoformat(facts["emf_bud_consolidation_effective_date"])
    emf_last_act = dt.date.fromisoformat(facts["emf_last_activity_completion_date"])

    reasons: list[str] = []
    if not has_valid_br:
        reasons.append("missing_valid_br_cap310")
    if is_listed:
        reasons.append("listed_company_ineligible")
    if not has_hk_ops:
        reasons.append("no_substantive_hk_operations")

    eligible_economies = (
        int(facts["economies_from_2026_06_15"])
        if app_date >= easy_150k_date
        else int(facts["economies_pre_2026_06_15"])
    )

    is_post_1to3 = app_date >= match_1to3_date
    matching_bps = int(facts["new_matching_ratio_bps"]) if is_post_1to3 else int(facts["legacy_matching_ratio_bps"])
    matching_label = "1:3" if is_post_1to3 else "1:1"
    initial_pct = int(facts["new_initial_payment_pct"]) if is_post_1to3 else int(facts["legacy_initial_payment_pct"])

    sunset_blocked = False
    stale_warning: str | None = None
    verification_tier = "tier3_lean4_proved"
    emf_claim_deadline: str | None = None

    emf_per_app_cap = int(facts["emf_per_app_cap_cents"])
    emf_cum_cap = int(facts["emf_cumulative_cap_cents"])
    emf_window_days = int(facts["emf_claim_window_calendar_days"])
    rem_emf = max(0, emf_cum_cap - emf_prior_cum)

    if programme == "tvp":
        matching_bps = 0
        initial_pct = 0
        audit_cap = 0
        per_app_cap = 0
        max_duration = 0
        if app_date > tvp_last:
            matching_label = "closed"
            sunset_blocked = True
            reasons.append("tvp_permanently_closed_2024_12_31")
            regime = "tvp_permanently_closed"
            stale_warning = (
                "TVP permanently closed to new applications after 2024-12-31. "
                "Do not recommend new TVP submissions."
            )
        else:
            matching_label = "legacy_unmodeled_pre_closure"
            regime = "tvp_pre_closure_legacy"
            verification_tier = "tier1_official_vectors"
    elif programme == "emf_standalone":
        audit_cap = 0
        per_app_cap = emf_per_app_cap
        max_duration = 0
        eff_act_date = completion_date if completion_date is not None else app_date
        if completion_date is not None:
            claim_deadline_dt = completion_date + dt.timedelta(days=emf_window_days)
            emf_claim_deadline = claim_deadline_dt.isoformat()
            if app_date > claim_deadline_dt and eff_act_date <= emf_last_act:
                reasons.append("emf_claim_window_60d_expired")
        if eff_act_date > emf_last_act:
            sunset_blocked = True
            reasons.append("emf_consolidated_into_bud_2026_07_01")
            regime = "emf_consolidated_closed"
            stale_warning = (
                "Standalone EMF consolidated into BUD Fund on 2026-07-01. "
                "Activities completed after 2026-06-30 must route to BUD Fund."
            )
        elif app_date >= emf_merger_date:
            regime = "emf_transitional_post_merger_claim"
        elif is_post_1to3:
            regime = "emf_1to3_matching_2025"
        else:
            regime = "emf_legacy_1to1_matching"
    elif programme == "easy_bud":
        initial_pct = int(facts["easy_bud_initial_payment_pct"])
        audit_cap = int(facts["easy_bud_audit_fee_cap_cents"])
        max_duration = int(facts["easy_bud_max_duration_months"])
        if app_date >= easy_150k_date:
            per_app_cap = int(facts["easy_bud_cap_from_2026_06_15_cents"])
            regime = "easy_bud_150k_1to3_2026"
        elif is_post_1to3:
            per_app_cap = int(facts["easy_bud_cap_pre_2026_06_15_cents"])
            regime = "easy_bud_100k_1to3_2025"
        else:
            per_app_cap = int(facts["easy_bud_cap_pre_2026_06_15_cents"])
            regime = "easy_bud_100k_legacy_1to1"
        if duration_months > max_duration:
            reasons.append("project_duration_exceeds_track_limit")
        if prior_easy_date is not None:
            cooldown_end = _add_months_clamped(prior_easy_date, int(facts["easy_bud_cooldown_months"]))
            if app_date < cooldown_end:
                reasons.append("easy_bud_3m_cooldown_active")
        if contract_date is not None and contract_date <= app_date:
            reasons.append("easy_bud_commenced_before_next_day")
        if is_post_1to3:
            stale_warning = (
                "Post-2025-03-14 BUD uses 1:3 (25%) matching and 0% upfront on Easy BUD; "
                "from 2026-06-15 Easy BUD cap is HK$150,000 across 48 economies."
            )
    else:
        audit_cap = int(facts["general_audit_fee_cap_cents"])
        max_duration = int(facts["general_max_duration_months"])
        if programme == "bud_general":
            per_app_cap = int(facts["general_bud_per_app_cap_cents"])
            regime = "bud_general_1to3_2025" if is_post_1to3 else "bud_general_legacy_1to1"
        else:
            per_app_cap = int(facts["ecommerce_easy_per_app_cap_cents"])
            regime = "bud_ecommerce_easy_1to3_2025" if is_post_1to3 else "bud_ecommerce_easy_legacy_1to1"
        if duration_months > max_duration:
            reasons.append("project_duration_exceeds_track_limit")
        if is_post_1to3:
            stale_warning = (
                "Post-2025-03-14 BUD uses 1:3 (25%) matching and 20% initial payment "
                "(down from legacy 1:1 / 75% upfront)."
            )

    concurrent_cap = int(facts["concurrent_active_funding_cap_cents"])
    lifetime_cap = int(facts["lifetime_cumulative_cap_cents"])
    lifetime_proj_limit = int(facts["lifetime_project_limit"])
    ecom_cap = int(facts["ecommerce_easy_cumulative_cap_cents"])
    ip_cap = int(facts["ip_lifetime_sub_cap_cents"])

    rem_concurrent = max(0, concurrent_cap - active_bud)
    rem_lifetime = max(0, lifetime_cap - cum_bud)
    rem_ecom = max(0, ecom_cap - cum_ecom)
    rem_ip = max(0, ip_cap - cum_ip)

    if programme in BUD_PROGRAMMES and cum_projects >= lifetime_proj_limit:
        reasons.append("bud_lifetime_project_limit_reached")

    capped_audit = min(audit_fee, audit_cap)
    total_eligible = eligible_spend + capped_audit
    raw_matched_grant = (total_eligible * matching_bps) // 10000
    max_audit_grant = (capped_audit * matching_bps) // 10000

    ip_raw_grant = (ip_spend * matching_bps) // 10000
    ip_grant_capped = min(ip_raw_grant, rem_ip)
    ip_excess_grant = ip_raw_grant - ip_grant_capped
    effective_raw_grant = raw_matched_grant - ip_excess_grant

    eligible = len(reasons) == 0

    if not eligible:
        approved_grant = 0
    elif programme == "tvp":
        approved_grant = 0
    elif programme == "emf_standalone":
        approved_grant = min(raw_matched_grant, per_app_cap, rem_emf)
    else:
        approved_grant = min(
            effective_raw_grant,
            per_app_cap,
            rem_concurrent,
            rem_lifetime,
        )
        if programme == "bud_ecommerce_easy":
            approved_grant = min(approved_grant, rem_ecom)

    initial_payment_cents = (approved_grant * initial_pct) // 100
    enterprise_cash_cents = total_eligible - approved_grant
    cooldown_next_date = (
        _add_months_clamped(prior_easy_date, int(facts["easy_bud_cooldown_months"])).isoformat()
        if prior_easy_date is not None
        else None
    )

    proc_tier, req_quotes, open_tender = _procurement_tier(proc_val, facts)

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": verification_tier,
        "regime_applied": regime,
        "programme": programme,
        "application_date": app_date.isoformat(),
        "eligible": eligible,
        "sunset_blocked": sunset_blocked,
        "ineligibility_reasons": reasons,
        "eligible_economies_count": eligible_economies,
        "matching_ratio_label": matching_label,
        "matching_ratio_bps": matching_bps,
        "initial_payment_pct": initial_pct,
        "per_app_cap_cents": per_app_cap,
        "max_duration_months": max_duration,
        "audit_fee_cap_cents": audit_cap,
        "capped_audit_fee_cents": capped_audit,
        "max_audit_grant_cents": max_audit_grant,
        "total_eligible_spend_cents": total_eligible,
        "raw_matched_grant_cents": raw_matched_grant,
        "ip_raw_grant_cents": ip_raw_grant,
        "ip_grant_capped_cents": ip_grant_capped,
        "remaining_concurrent_cents": rem_concurrent,
        "remaining_lifetime_cents": rem_lifetime,
        "remaining_ecom_cents": rem_ecom,
        "remaining_ip_cents": rem_ip,
        "remaining_emf_cents": rem_emf,
        "emf_claim_deadline_date": emf_claim_deadline,
        "approved_grant_cents": approved_grant,
        "initial_payment_cents": initial_payment_cents,
        "enterprise_cash_cents": enterprise_cash_cents,
        "easy_bud_cooldown_next_eligible_date": cooldown_next_date,
        "procurement_tier": proc_tier,
        "required_quotations": req_quotes,
        "open_tender_required": open_tender,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if stale_warning is not None:
        res["stale_weight_warning"] = stale_warning

    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=app_date.isoformat(),
        schedule_label="HKPC BUD Fund / Easy BUD / EMF / TVP schedule parameters",
    )


HANDLERS = {
    "hk_sme_grant_bud_eval": evaluate_bud_grant_sunset,
}
