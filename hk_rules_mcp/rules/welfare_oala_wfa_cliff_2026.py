"""SWD Old Age Living Allowance (OALA) & WFSFAA Working Family Allowance (WFA) 2026/27 & Benefit-Cliff Compositor."""

from __future__ import annotations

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
TOOL_OALA_WFA = "hk_oala_wfa_eval"
TOOL_CLIFF = "hk_benefit_cliff_eval"
FACT_FILE = "facts/welfare_oala_wfa_cliff_2026.json"
HA_FACT_FILE = "facts/ha_income_asset_limits.json"
LAD_FACT_FILE = "facts/cap91_legal_aid_means.json"
RULE_ID_OALA = "swd.oala.2026_02_01"
RULE_ID_WFA = "wfsfaa.wfa.2026_27"
RULE_ID_CLIFF = "hk.welfare.benefit_cliff.compositor"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS = {
    "swd_oala_2026_02_01_limits": "2026-02-01",
    "wfsfaa_wfa_2026_27_limits": "2026-04-01",
}

OALA_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.OalaWfaCliff.oala_regime_cutoff_routing",
    "HKRules.Rules.Statutes.OalaWfaCliff.oala_income_asset_limit_order",
    "HKRules.Rules.Statutes.OalaWfaCliff.oala_co_residing_children_irrelevant",
    "HKRules.Rules.Statutes.OalaWfaCliff.oala_annuity_premium_disregarded_and_surrender_counted",
    "HKRules.Rules.Statutes.OalaWfaCliff.oala_spouse_under65_mpf_disregards_only_help",
)

WFA_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_regime_cutoff_routing",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_income_plateau_4p_eq_5p_and_6p_plus",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_asset_limits_strictly_climb_1_to_10",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_2026_asset_limits_match_prh_ordinary",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_single_parent_hour_dominance",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_cssa_blocks_allowance",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_allowance_monotone_in_hours_and_antitone_in_income",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_total_equals_household_plus_children",
    "HKRules.Rules.Statutes.OalaWfaCliff.wfa_six_month_total_is_six_times_monthly",
)

CLIFF_LEAN_THEOREMS: tuple[str, ...] = (
    *OALA_LEAN_THEOREMS,
    *WFA_LEAN_THEOREMS,
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_iff_loss_gt_delta",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_iff_net_cash_negative",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_detected_implies_loss_bps_ge_10000",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_zero_delta_never_triggers",
    "HKRules.Rules.Statutes.OalaWfaCliff.cliff_gate_breach_soundness",
)

SCHEMES = ("oala", "wfa")
MARITAL_STATUSES = ("single", "married")

MAX_AGE = 130
MAX_HOUSEHOLD_SIZE = 20
MAX_HOURS_TENTHS = 20_000
MAX_INCOME_CENTS = 10**12
MAX_ASSET_CENTS = 10**13
BPS_DENOMINATOR = 10_000
PRH_MIN_DATE = dt.date(2026, 4, 1)
LAD_MIN_DATE = dt.date(2026, 3, 27)
LAD_UPGRADE_DATE = dt.date(2026, 12, 4)
ELDER_LEGAL_AID_AGE = 60

_OALA_FIELDS = {
    "applicant_age": {"type": "integer", "minimum": 0, "maximum": MAX_AGE},
    "marital_status": {"type": "string", "enum": list(MARITAL_STATUSES)},
    "base_monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
    "gross_assets_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
    "spouse_age": {"type": "integer", "minimum": 0, "maximum": MAX_AGE},
    "spouse_also_eligible_oala": {"type": "boolean"},
    "annuity_lump_sum_premium_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
    "annuity_monthly_payout_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
    "annuity_surrender_value_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
    "spouse_under_65_mpf_tvc_accrued_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
    "spouse_under_65_mandatory_mpf_monthly_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
    "co_residing_children_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
    "co_residing_children_assets_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
}
_OALA_REQUIRED = ("applicant_age", "marital_status", "base_monthly_income_cents", "gross_assets_cents")

_WFA_FIELDS = {
    "household_size": {"type": "integer", "minimum": 1, "maximum": MAX_HOUSEHOLD_SIZE},
    "eligible_children": {"type": "integer", "minimum": 0, "maximum": MAX_HOUSEHOLD_SIZE - 1},
    "working_hours_tenths": {"type": "integer", "minimum": 0, "maximum": MAX_HOURS_TENTHS},
    "monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
    "household_assets_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
    "is_single_parent": {"type": "boolean"},
    "receiving_cssa": {"type": "boolean"},
}
_WFA_REQUIRED = ("household_size", "eligible_children", "working_hours_tenths", "monthly_income_cents", "household_assets_cents")

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_OALA_WFA,
        "description": (
            "Evaluates Hong Kong SWD Old Age Living Allowance (OALA: 1 Feb 2026 HK$4,345/mo, single "
            "HK$10,900/HK$415k, couple HK$16,680/HK$630k, HKMC Annuity lump-sum premium and under-65 spouse "
            "mandatory/TVC MPF disregards, co-residing adult children excluded) and WFSFAA Working Family Allowance "
            "(WFA 2025/26 & 2026/27: 144h/168h/192h vs single-parent 36h/54h/72h, 4p==5p and 6p+ income plateaus, "
            "PRH-aligned 1..10+ asset limits, Full/3-4/Half household and HK$1,610/HK$1,208/HK$805 child allowances). "
            "All money is in exact integer HK cents and working hours in integer tenths."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scheme": {
                    "type": "string",
                    "enum": list(SCHEMES),
                    "description": (
                        "oala requires applicant_age, marital_status, base_monthly_income_cents, gross_assets_cents. "
                        "wfa requires household_size, eligible_children, working_hours_tenths, monthly_income_cents, "
                        "household_assets_cents. Fields of the other scheme are rejected."
                    ),
                },
                "assessment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Assessment or claim month date in canonical YYYY-MM-DD format.",
                },
                **_OALA_FIELDS,
                **_WFA_FIELDS,
            },
            "required": ["scheme", "assessment_date"],
            "additionalProperties": False,
        },
    },
    {
        "name": TOOL_CLIFF,
        "description": (
            "Cross-scheme Hong Kong benefit-cliff compositor comparing base vs new monthly household income across "
            "WFA, optional OALA, optional 2026/27 PRH ordinary-family gate, and optional Cap. 91 OLAS legal aid gate. "
            "Flags cliff_detected whenever discrete benefit_loss_cents exceeds income_delta_cents (>100% effective "
            "marginal loss) with exact integer basis points."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "assessment_date": {"type": "string", "format": "date"},
                "household_size": {"type": "integer", "minimum": 1, "maximum": MAX_HOUSEHOLD_SIZE},
                "eligible_children": {"type": "integer", "minimum": 0, "maximum": MAX_HOUSEHOLD_SIZE - 1},
                "working_hours_tenths": {"type": "integer", "minimum": 0, "maximum": MAX_HOURS_TENTHS},
                "household_assets_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "base_monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "new_monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "is_single_parent": {"type": "boolean"},
                "receiving_cssa": {"type": "boolean"},
                "include_oala": {"type": "boolean"},
                "oala_applicant_age": {"type": "integer", "minimum": 0, "maximum": MAX_AGE},
                "oala_marital_status": {"type": "string", "enum": list(MARITAL_STATUSES)},
                "oala_base_monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "oala_new_monthly_income_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "oala_gross_assets_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "oala_annuity_lump_sum_premium_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "oala_annuity_monthly_payout_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "oala_annuity_surrender_value_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "oala_spouse_age": {"type": "integer", "minimum": 0, "maximum": MAX_AGE},
                "oala_spouse_also_eligible": {"type": "boolean"},
                "oala_spouse_under_65_mpf_tvc_accrued_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "oala_spouse_under_65_mandatory_mpf_monthly_cents": {"type": "integer", "minimum": 0, "maximum": MAX_INCOME_CENTS},
                "include_prh_gate": {"type": "boolean"},
                "include_legal_aid_gate": {"type": "boolean"},
                "legal_aid_disposable_capital_cents": {"type": "integer", "minimum": 0, "maximum": MAX_ASSET_CENTS},
                "legal_aid_applicant_age": {"type": "integer", "minimum": 0, "maximum": MAX_AGE},
            },
            "required": [
                "assessment_date",
                "household_size",
                "eligible_children",
                "working_hours_tenths",
                "household_assets_cents",
                "base_monthly_income_cents",
                "new_monthly_income_cents",
            ],
            "additionalProperties": False,
        },
    },
]


def _strict_date(args: dict[str, Any], key: str) -> dt.date:
    raw = args.get(key)
    day = req_iso_date(raw, key)
    if day.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return day


def _opt_int(args: dict[str, Any], key: str, *, min_val: int = 0, max_val: int) -> int | None:
    if key not in args or args[key] is None:
        return None
    return req_int(args, key, min_val=min_val, max_val=max_val)


def _eval_oala_core(
    facts: dict[str, Any],
    *,
    assessment_date: dt.date,
    applicant_age: int,
    marital_status: str,
    base_monthly_income_cents: int,
    gross_assets_cents: int,
    spouse_age: int | None,
    spouse_also_eligible_oala: bool,
    annuity_lump_sum_premium_cents: int,
    annuity_monthly_payout_cents: int,
    annuity_surrender_value_cents: int,
    spouse_under_65_mpf_tvc_accrued_cents: int,
    spouse_under_65_mandatory_mpf_monthly_cents: int,
) -> dict[str, Any]:
    cutoff = dt.date.fromisoformat(facts["oala_cutoff_2026"])
    regime = "2026_27" if assessment_date >= cutoff else "2025_26"
    sched = facts["oala_schedules"][regime]
    is_married = marital_status == "married"
    min_age = int(facts["oala_min_age"])
    allowance_cents = int(sched["monthly_allowance_cents"])
    income_limit_cents = int(sched["couple_income_limit_cents"] if is_married else sched["single_income_limit_cents"])
    asset_limit_cents = int(sched["couple_asset_limit_cents"] if is_married else sched["single_asset_limit_cents"])

    spouse_under_65 = is_married and spouse_age is not None and spouse_age < min_age
    disregarded_mpf_asset_cents = spouse_under_65_mpf_tvc_accrued_cents if spouse_under_65 else 0
    disregarded_mpf_income_cents = spouse_under_65_mandatory_mpf_monthly_cents if spouse_under_65 else 0

    remaining_base_assets = max(0, gross_assets_cents - annuity_lump_sum_premium_cents - disregarded_mpf_asset_cents)
    countable_assets_cents = remaining_base_assets + annuity_surrender_value_cents
    countable_monthly_income_cents = max(0, base_monthly_income_cents - disregarded_mpf_income_cents) + annuity_monthly_payout_cents

    age_pass = applicant_age >= min_age
    income_pass = countable_monthly_income_cents <= income_limit_cents
    asset_pass = countable_assets_cents <= asset_limit_cents
    eligible = age_pass and income_pass and asset_pass

    monthly_allowance_cents = allowance_cents if eligible else 0
    spouse_receives = eligible and is_married and spouse_age is not None and spouse_age >= min_age and spouse_also_eligible_oala
    couple_total_monthly_allowance_cents = (allowance_cents * 2 if spouse_receives else allowance_cents) if eligible else 0

    return {
        "regime": regime,
        "income_limit_cents": income_limit_cents,
        "asset_limit_cents": asset_limit_cents,
        "spouse_under_65_disregard_applied": spouse_under_65,
        "co_residing_children_excluded": True,
        "disregarded_mpf_tvc_asset_cents": disregarded_mpf_asset_cents,
        "disregarded_mpf_income_cents": disregarded_mpf_income_cents,
        "countable_monthly_income_cents": countable_monthly_income_cents,
        "countable_assets_cents": countable_assets_cents,
        "age_pass": age_pass,
        "income_pass": income_pass,
        "asset_pass": asset_pass,
        "eligible": eligible,
        "monthly_allowance_cents": monthly_allowance_cents,
        "couple_total_monthly_allowance_cents": couple_total_monthly_allowance_cents,
    }


def _wfa_hour_tier(facts: dict[str, Any], working_hours_tenths: int, is_single_parent: bool) -> str:
    thresholds = facts["wfa_working_hours_tenths"]["single_parent" if is_single_parent else "standard"]
    if working_hours_tenths >= int(thresholds["higher"]):
        return "higher"
    if working_hours_tenths >= int(thresholds["medium"]):
        return "medium"
    if working_hours_tenths >= int(thresholds["basic"]):
        return "basic"
    return "none"


def _eval_wfa_core(
    facts: dict[str, Any],
    *,
    assessment_date: dt.date,
    household_size: int,
    eligible_children: int,
    working_hours_tenths: int,
    monthly_income_cents: int,
    household_assets_cents: int,
    is_single_parent: bool,
    receiving_cssa: bool,
) -> dict[str, Any]:
    if eligible_children >= household_size:
        raise ValueError("eligible_children must be less than household_size.")
    if is_single_parent and eligible_children < 1:
        raise ValueError("single_parent household requires at least 1 eligible child.")

    cutoff = dt.date.fromisoformat(facts["wfa_cutoff_2026"])
    regime = "2026_27" if assessment_date >= cutoff else "2025_26"
    rows = facts["wfa_schedules"][regime]["limits"]
    capped_size = min(household_size, 10)
    row = rows[capped_size - 1]
    assert int(row["household_size"]) == capped_size

    full_limit = int(row["full_income_limit_cents"])
    tq_limit = int(row["three_quarter_income_limit_cents"])
    half_limit = int(row["half_income_limit_cents"])
    asset_limit = int(row["asset_limit_cents"])

    hour_tier = _wfa_hour_tier(facts, working_hours_tenths, is_single_parent)
    if monthly_income_cents <= full_limit:
        income_band = "full"
    elif monthly_income_cents <= tq_limit:
        income_band = "three_quarter"
    elif monthly_income_cents <= half_limit:
        income_band = "half"
    else:
        income_band = "none"

    asset_pass = household_assets_cents <= asset_limit
    eligible = (not receiving_cssa) and (hour_tier != "none") and (income_band != "none") and asset_pass

    rates = facts["wfa_monthly_rates_cents"]
    if eligible:
        household_monthly_allowance_cents = int(rates[hour_tier][income_band])
        child_unit_monthly_allowance_cents = int(rates["child"][income_band])
        child_total_monthly_allowance_cents = eligible_children * child_unit_monthly_allowance_cents
    else:
        household_monthly_allowance_cents = 0
        child_unit_monthly_allowance_cents = 0
        child_total_monthly_allowance_cents = 0

    total_monthly_allowance_cents = household_monthly_allowance_cents + child_total_monthly_allowance_cents
    six_month_claim_total_cents = total_monthly_allowance_cents * int(facts["wfa_claim_period_months"])

    if household_size in (4, 5):
        plateau_kind = "4p_5p_plateau"
    elif household_size >= 6:
        plateau_kind = "6p_plus_plateau"
    else:
        plateau_kind = "none"

    return {
        "regime": regime,
        "size_bucket": str(row["label"]),
        "income_plateau_kind": plateau_kind,
        "full_income_limit_cents": full_limit,
        "three_quarter_income_limit_cents": tq_limit,
        "half_income_limit_cents": half_limit,
        "asset_limit_cents": asset_limit,
        "hour_tier": hour_tier,
        "income_band": income_band,
        "asset_pass": asset_pass,
        "receiving_cssa": receiving_cssa,
        "eligible": eligible,
        "household_monthly_allowance_cents": household_monthly_allowance_cents,
        "child_unit_monthly_allowance_cents": child_unit_monthly_allowance_cents,
        "child_total_monthly_allowance_cents": child_total_monthly_allowance_cents,
        "total_monthly_allowance_cents": total_monthly_allowance_cents,
        "six_month_claim_total_cents": six_month_claim_total_cents,
    }


def _eval_prh_gate(household_size: int, monthly_income_cents: int, net_asset_cents: int) -> bool:
    ha = load_fact_json(HA_FACT_FILE)
    rows = ha["prh_ordinary_family_2026_27"]
    capped_size = min(household_size, 10)
    row = rows[capped_size - 1]
    return monthly_income_cents <= int(row["monthly_income_limit_cents"]) and net_asset_cents <= int(row["net_asset_limit_cents"])


def _eval_olas_gate(assessment_date: dt.date, applicant_age: int, monthly_income_cents: int, disposable_capital_cents: int) -> bool:
    lad = load_fact_json(LAD_FACT_FILE)
    sched_key = "2026-12-04_current" if assessment_date >= LAD_UPGRADE_DATE else "2026-03-27_to_2026-12-03"
    sched = lad["schedules"][sched_key]
    olas_limit = int(sched["olas_limit_cents"])
    elder_disregard = int(sched["elder_capital_disregard_cents"]) if applicant_age >= ELDER_LEGAL_AID_AGE else 0
    countable_capital = max(0, disposable_capital_cents - elder_disregard)
    annualized_resources = monthly_income_cents * 12 + countable_capital
    return annualized_resources <= olas_limit


def _apply_coverage(res: dict[str, Any], governing_date: str) -> dict[str, Any]:
    res = apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=governing_date,
        schedule_label="SWD OALA and WFSFAA WFA schedules",
    )
    if not res["schedule_coverage_complete"]:
        res["lean_theorems"] = []
    return res


def handle_oala_wfa_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(FACT_FILE)
    scheme = req_enum(arguments, "scheme", SCHEMES)
    assessment_date = _strict_date(arguments, "assessment_date")

    if scheme == "oala":
        allowed = set(_OALA_FIELDS) | {"scheme", "assessment_date"}
        extra = sorted(set(arguments) - allowed)
        if extra:
            raise ValueError(f"Unexpected fields for scheme='oala': {', '.join(extra)}.")
        for req_k in _OALA_REQUIRED:
            if req_k not in arguments:
                raise ValueError(f"Missing required field '{req_k}' for scheme='oala'.")
        applicant_age = req_int(arguments, "applicant_age", min_val=0, max_val=MAX_AGE)
        marital_status = req_enum(arguments, "marital_status", MARITAL_STATUSES)
        base_income = req_int(arguments, "base_monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
        gross_assets = req_int(arguments, "gross_assets_cents", min_val=0, max_val=MAX_ASSET_CENTS)
        spouse_age = _opt_int(arguments, "spouse_age", min_val=0, max_val=MAX_AGE)
        spouse_also = req_bool(arguments, "spouse_also_eligible_oala", default=False)
        annuity_premium = req_int(arguments, "annuity_lump_sum_premium_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        annuity_payout = req_int(arguments, "annuity_monthly_payout_cents", default=0, min_val=0, max_val=MAX_INCOME_CENTS)
        annuity_surrender = req_int(arguments, "annuity_surrender_value_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        mpf_tvc_accrued = req_int(arguments, "spouse_under_65_mpf_tvc_accrued_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        mpf_monthly = req_int(arguments, "spouse_under_65_mandatory_mpf_monthly_cents", default=0, min_val=0, max_val=MAX_INCOME_CENTS)
        # Accepted only to prove co-residing adult children are excluded from individual/couple means.
        req_int(arguments, "co_residing_children_income_cents", default=0, min_val=0, max_val=MAX_INCOME_CENTS)
        req_int(arguments, "co_residing_children_assets_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)

        core = _eval_oala_core(
            facts,
            assessment_date=assessment_date,
            applicant_age=applicant_age,
            marital_status=marital_status,
            base_monthly_income_cents=base_income,
            gross_assets_cents=gross_assets,
            spouse_age=spouse_age,
            spouse_also_eligible_oala=spouse_also,
            annuity_lump_sum_premium_cents=annuity_premium,
            annuity_monthly_payout_cents=annuity_payout,
            annuity_surrender_value_cents=annuity_surrender,
            spouse_under_65_mpf_tvc_accrued_cents=mpf_tvc_accrued,
            spouse_under_65_mandatory_mpf_monthly_cents=mpf_monthly,
        )
        res = {
            "ok": True,
            "rule_id": RULE_ID_OALA,
            "scheme": "oala",
            "assessment_date": assessment_date.isoformat(),
            **core,
            "verification_tier": VERIFICATION_TIER,
            "lean_theorems": list(OALA_LEAN_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }
        return _apply_coverage(res, assessment_date.isoformat())

    allowed = set(_WFA_FIELDS) | {"scheme", "assessment_date"}
    extra = sorted(set(arguments) - allowed)
    if extra:
        raise ValueError(f"Unexpected fields for scheme='wfa': {', '.join(extra)}.")
    for req_k in _WFA_REQUIRED:
        if req_k not in arguments:
            raise ValueError(f"Missing required field '{req_k}' for scheme='wfa'.")
    household_size = req_int(arguments, "household_size", min_val=1, max_val=MAX_HOUSEHOLD_SIZE)
    eligible_children = req_int(arguments, "eligible_children", min_val=0, max_val=MAX_HOUSEHOLD_SIZE - 1)
    working_hours_tenths = req_int(arguments, "working_hours_tenths", min_val=0, max_val=MAX_HOURS_TENTHS)
    monthly_income_cents = req_int(arguments, "monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
    household_assets_cents = req_int(arguments, "household_assets_cents", min_val=0, max_val=MAX_ASSET_CENTS)
    is_single_parent = req_bool(arguments, "is_single_parent", default=False)
    receiving_cssa = req_bool(arguments, "receiving_cssa", default=False)

    core = _eval_wfa_core(
        facts,
        assessment_date=assessment_date,
        household_size=household_size,
        eligible_children=eligible_children,
        working_hours_tenths=working_hours_tenths,
        monthly_income_cents=monthly_income_cents,
        household_assets_cents=household_assets_cents,
        is_single_parent=is_single_parent,
        receiving_cssa=receiving_cssa,
    )
    res = {
        "ok": True,
        "rule_id": RULE_ID_WFA,
        "scheme": "wfa",
        "assessment_date": assessment_date.isoformat(),
        **core,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(WFA_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return _apply_coverage(res, assessment_date.isoformat())


def handle_benefit_cliff_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    facts = load_fact_json(FACT_FILE)
    assessment_date = _strict_date(arguments, "assessment_date")
    household_size = req_int(arguments, "household_size", min_val=1, max_val=MAX_HOUSEHOLD_SIZE)
    eligible_children = req_int(arguments, "eligible_children", min_val=0, max_val=MAX_HOUSEHOLD_SIZE - 1)
    working_hours_tenths = req_int(arguments, "working_hours_tenths", min_val=0, max_val=MAX_HOURS_TENTHS)
    household_assets_cents = req_int(arguments, "household_assets_cents", min_val=0, max_val=MAX_ASSET_CENTS)
    base_income = req_int(arguments, "base_monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
    new_income = req_int(arguments, "new_monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
    if new_income < base_income:
        raise ValueError("new_monthly_income_cents must be greater than or equal to base_monthly_income_cents.")

    is_single_parent = req_bool(arguments, "is_single_parent", default=False)
    receiving_cssa = req_bool(arguments, "receiving_cssa", default=False)

    include_oala = req_bool(arguments, "include_oala", default=False)
    include_prh_gate = req_bool(arguments, "include_prh_gate", default=False)
    include_legal_aid_gate = req_bool(arguments, "include_legal_aid_gate", default=False)

    if include_prh_gate and assessment_date < PRH_MIN_DATE:
        raise ValueError("PRH 2026/27 gate is covered from 2026-04-01.")
    if include_legal_aid_gate and assessment_date < LAD_MIN_DATE:
        raise ValueError("Legal Aid OLAS gate is covered from 2026-03-27.")

    wfa_base = _eval_wfa_core(
        facts,
        assessment_date=assessment_date,
        household_size=household_size,
        eligible_children=eligible_children,
        working_hours_tenths=working_hours_tenths,
        monthly_income_cents=base_income,
        household_assets_cents=household_assets_cents,
        is_single_parent=is_single_parent,
        receiving_cssa=receiving_cssa,
    )
    wfa_new = _eval_wfa_core(
        facts,
        assessment_date=assessment_date,
        household_size=household_size,
        eligible_children=eligible_children,
        working_hours_tenths=working_hours_tenths,
        monthly_income_cents=new_income,
        household_assets_cents=household_assets_cents,
        is_single_parent=is_single_parent,
        receiving_cssa=receiving_cssa,
    )

    base_oala_monthly = 0
    new_oala_monthly = 0
    if include_oala:
        oala_age = req_int(arguments, "oala_applicant_age", default=65, min_val=0, max_val=MAX_AGE)
        oala_marital = req_enum(arguments, "oala_marital_status", MARITAL_STATUSES, default="single")
        oala_base_inc = _opt_int(arguments, "oala_base_monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
        oala_new_inc = _opt_int(arguments, "oala_new_monthly_income_cents", min_val=0, max_val=MAX_INCOME_CENTS)
        oala_assets = _opt_int(arguments, "oala_gross_assets_cents", min_val=0, max_val=MAX_ASSET_CENTS)
        oala_annuity_prem = req_int(arguments, "oala_annuity_lump_sum_premium_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        oala_annuity_pay = req_int(arguments, "oala_annuity_monthly_payout_cents", default=0, min_val=0, max_val=MAX_INCOME_CENTS)
        oala_annuity_surr = req_int(arguments, "oala_annuity_surrender_value_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        oala_sp_age = _opt_int(arguments, "oala_spouse_age", min_val=0, max_val=MAX_AGE)
        oala_sp_also = req_bool(arguments, "oala_spouse_also_eligible", default=False)
        oala_sp_mpf_tvc = req_int(arguments, "oala_spouse_under_65_mpf_tvc_accrued_cents", default=0, min_val=0, max_val=MAX_ASSET_CENTS)
        oala_sp_mpf_mo = req_int(arguments, "oala_spouse_under_65_mandatory_mpf_monthly_cents", default=0, min_val=0, max_val=MAX_INCOME_CENTS)

        o_base_in = base_income if oala_base_inc is None else oala_base_inc
        o_new_in = new_income if oala_new_inc is None else oala_new_inc
        o_assets_in = household_assets_cents if oala_assets is None else oala_assets

        oala_base = _eval_oala_core(
            facts,
            assessment_date=assessment_date,
            applicant_age=oala_age,
            marital_status=oala_marital,
            base_monthly_income_cents=o_base_in,
            gross_assets_cents=o_assets_in,
            spouse_age=oala_sp_age,
            spouse_also_eligible_oala=oala_sp_also,
            annuity_lump_sum_premium_cents=oala_annuity_prem,
            annuity_monthly_payout_cents=oala_annuity_pay,
            annuity_surrender_value_cents=oala_annuity_surr,
            spouse_under_65_mpf_tvc_accrued_cents=oala_sp_mpf_tvc,
            spouse_under_65_mandatory_mpf_monthly_cents=oala_sp_mpf_mo,
        )
        oala_new = _eval_oala_core(
            facts,
            assessment_date=assessment_date,
            applicant_age=oala_age,
            marital_status=oala_marital,
            base_monthly_income_cents=o_new_in,
            gross_assets_cents=o_assets_in,
            spouse_age=oala_sp_age,
            spouse_also_eligible_oala=oala_sp_also,
            annuity_lump_sum_premium_cents=oala_annuity_prem,
            annuity_monthly_payout_cents=oala_annuity_pay,
            annuity_surrender_value_cents=oala_annuity_surr,
            spouse_under_65_mpf_tvc_accrued_cents=oala_sp_mpf_tvc,
            spouse_under_65_mandatory_mpf_monthly_cents=oala_sp_mpf_mo,
        )
        base_oala_monthly = oala_base["couple_total_monthly_allowance_cents"]
        new_oala_monthly = oala_new["couple_total_monthly_allowance_cents"]

    base_wfa_monthly = wfa_base["total_monthly_allowance_cents"]
    new_wfa_monthly = wfa_new["total_monthly_allowance_cents"]
    wfa_loss_cents = max(0, base_wfa_monthly - new_wfa_monthly)
    oala_loss_cents = max(0, base_oala_monthly - new_oala_monthly)

    base_total_benefit = base_wfa_monthly + base_oala_monthly
    new_total_benefit = new_wfa_monthly + new_oala_monthly
    benefit_loss_cents = max(0, base_total_benefit - new_total_benefit)
    income_delta_cents = new_income - base_income
    net_cash_delta_cents = (new_income + new_total_benefit) - (base_income + base_total_benefit)
    cliff_detected = income_delta_cents > 0 and benefit_loss_cents > income_delta_cents
    effective_loss_bps = (benefit_loss_cents * BPS_DENOMINATOR) // income_delta_cents if income_delta_cents > 0 else 0

    prh_base = _eval_prh_gate(household_size, base_income, household_assets_cents) if include_prh_gate else False
    prh_new = _eval_prh_gate(household_size, new_income, household_assets_cents) if include_prh_gate else False
    prh_breached = prh_base and (not prh_new)

    lad_cap = _opt_int(arguments, "legal_aid_disposable_capital_cents", min_val=0, max_val=MAX_ASSET_CENTS)
    lad_age = req_int(arguments, "legal_aid_applicant_age", default=40, min_val=0, max_val=MAX_AGE)
    lad_cap_in = household_assets_cents if lad_cap is None else lad_cap
    olas_base = _eval_olas_gate(assessment_date, lad_age, base_income, lad_cap_in) if include_legal_aid_gate else False
    olas_new = _eval_olas_gate(assessment_date, lad_age, new_income, lad_cap_in) if include_legal_aid_gate else False
    olas_breached = olas_base and (not olas_new)

    pins = [fact_pin_for(FACT_FILE)]
    if include_prh_gate:
        pins.append(fact_pin_for(HA_FACT_FILE))
    if include_legal_aid_gate:
        pins.append(fact_pin_for(LAD_FACT_FILE))

    res = {
        "ok": True,
        "rule_id": RULE_ID_CLIFF,
        "assessment_date": assessment_date.isoformat(),
        "wfa_regime": wfa_base["regime"],
        "income_delta_cents": income_delta_cents,
        "base_wfa_monthly_cents": base_wfa_monthly,
        "new_wfa_monthly_cents": new_wfa_monthly,
        "wfa_loss_cents": wfa_loss_cents,
        "base_oala_monthly_cents": base_oala_monthly,
        "new_oala_monthly_cents": new_oala_monthly,
        "oala_loss_cents": oala_loss_cents,
        "base_total_monthly_benefit_cents": base_total_benefit,
        "new_total_monthly_benefit_cents": new_total_benefit,
        "benefit_loss_cents": benefit_loss_cents,
        "six_month_benefit_loss_cents": benefit_loss_cents * 6,
        "net_monthly_cash_delta_cents": net_cash_delta_cents,
        "effective_loss_bps": effective_loss_bps,
        "cliff_detected": cliff_detected,
        "prh_eligible_base": prh_base,
        "prh_eligible_new": prh_new,
        "prh_gate_breached": prh_breached,
        "olas_eligible_base": olas_base,
        "olas_eligible_new": olas_new,
        "olas_gate_breached": olas_breached,
        "any_gate_breached": prh_breached or olas_breached,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(CLIFF_LEAN_THEOREMS),
        "fact_provenance": pins,
    }
    return _apply_coverage(res, assessment_date.isoformat())


HANDLERS = {
    TOOL_OALA_WFA: handle_oala_wfa_eval,
    TOOL_CLIFF: handle_benefit_cliff_eval,
}
