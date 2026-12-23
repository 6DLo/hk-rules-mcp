"""Cap. 112 (2026 Fund & Carry Reform) YoA 2025/26 Transitional Claim, s.64 Objection & 2027/28 Substance Gate."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "funds"
FACT_FILE = "facts/cap112_funds_2026.json"
REGIMES = ("ufe", "carried_interest", "fihv")
STATUTORY_CUTOFFS = {
    "cap112_fund_reform_retroactive_2025": "2025-04-01",
    "cap112_ufe_substance_deferred_2027": "2027-04-01",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_fund_2526_transition_eval",
        "description": (
            "Deterministic Hong Kong Cap. 112 2026 Fund, Family Office & Carried Interest Amendment "
            "Ordinance transitional filing and objection router. Evaluates retroactive Year of Assessment "
            "2025/26 elections, the strict pre-1 April 2025 accrual exclusion on enhanced Schedule 16D "
            "carried interest, the deferred YoA 2027/28 UFR fund-level 2-FTE / HK$2M OPEX substance gate, "
            "and Cap. 112 s.64(1) 1-month assessment objection vs. s.70A revision routing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regime": {
                    "type": "string",
                    "enum": list(REGIMES),
                    "description": "Preferential Cap. 112 tax regime ('ufe', 'carried_interest', or 'fihv').",
                },
                "year_of_assessment": {
                    "type": "string",
                    "description": "Hong Kong Year of Assessment in 'YYYY/YY' format (e.g. '2025/26', '2026/27', '2027/28').",
                },
                "accrual_date": {
                    "type": "string",
                    "description": "Income or carried interest accrual/receipt date in YYYY-MM-DD.",
                },
                "return_filed": {
                    "type": "boolean",
                    "description": "True if the Profits Tax or Salaries Tax return for the YoA has already been filed.",
                },
                "assessment_issued": {
                    "type": "boolean",
                    "description": "True if IRD has already issued a Notice of Assessment for the YoA.",
                },
                "assessment_notice_date": {
                    "type": "string",
                    "description": "Required when assessment_issued is True: IRD Notice of Assessment issue date in YYYY-MM-DD.",
                },
                "evaluation_date": {
                    "type": "string",
                    "description": "Date on which the filing or s.64(1) objection action is evaluated (YYYY-MM-DD).",
                },
                "hk_qualified_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Average number of full-time qualified Hong Kong employees in the basis period (default 0).",
                },
                "hk_annual_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Annual Hong Kong operating expenditure incurred in exact HK cents (default 0).",
                },
            },
            "required": [
                "regime",
                "year_of_assessment",
                "accrual_date",
                "return_filed",
                "assessment_issued",
                "evaluation_date",
            ],
        },
    }
]


def _parse_yoa_start_year(yoa: Any) -> tuple[int, str]:
    if not isinstance(yoa, str):
        raise ValueError("year_of_assessment must be a string in 'YYYY/YY' format (e.g. '2025/26').")
    cleaned = yoa.strip()
    parts = cleaned.split("/")
    if (
        len(parts) != 2
        or len(parts[0]) != 4
        or len(parts[1]) != 2
        or not (parts[0].isascii() and parts[0].isdigit())
        or not (parts[1].isascii() and parts[1].isdigit())
    ):
        raise ValueError(f"Invalid year_of_assessment {yoa!r}; expected 'YYYY/YY' such as '2025/26'.")
    start_year = int(parts[0])
    end_two = int(parts[1])
    if start_year < 2020 or start_year > 2100 or end_two != (start_year + 1) % 100:
        raise ValueError(f"Inconsistent year_of_assessment {yoa!r}; second component must equal (YYYY + 1) % 100.")
    return start_year, cleaned


def _add_one_calendar_month(d: dt.date) -> dt.date:
    if d.month == 12:
        ny, nm = d.year + 1, 1
    else:
        ny, nm = d.year, d.month + 1
    max_day = calendar.monthrange(ny, nm)[1]
    return dt.date(ny, nm, min(d.day, max_day))


def eval_fund_2526_transition(
    *,
    regime: str,
    year_of_assessment: str,
    accrual_date: str,
    return_filed: bool,
    assessment_issued: bool,
    evaluation_date: str,
    assessment_notice_date: str | None = None,
    hk_qualified_employees: int = 0,
    hk_annual_opex_cents: int = 0,
) -> dict[str, Any]:
    if regime not in REGIMES:
        raise ValueError(f"Unsupported regime: {regime!r}")
    if hk_qualified_employees < 0 or hk_annual_opex_cents < 0:
        raise ValueError("hk_qualified_employees and hk_annual_opex_cents must be non-negative.")
    if assessment_issued and not return_filed:
        raise ValueError("assessment_issued cannot be True when return_filed is False.")

    yoa_start, yoa_norm = _parse_yoa_start_year(year_of_assessment)
    accrual_key, accrual_iso = parse_ymd_key(accrual_date)
    eval_key, eval_iso = parse_ymd_key(evaluation_date)

    schedule = load_fact_json(FACT_FILE)
    min_emps = int(schedule["substance_min_qualified_hk_employees"])
    min_opex = int(schedule["substance_min_hk_annual_opex_cents"])

    s64_deadline_iso: str | None = None
    within_s64_window = False
    if assessment_issued:
        if assessment_notice_date is None:
            raise ValueError("assessment_notice_date is required when assessment_issued is True.")
        notice_key, notice_iso = parse_ymd_key(assessment_notice_date)
        if eval_key < notice_key:
            raise ValueError("evaluation_date cannot precede assessment_notice_date.")
        deadline_dt = _add_one_calendar_month(dt.date.fromisoformat(notice_iso))
        s64_deadline_iso = deadline_dt.isoformat()
        within_s64_window = dt.date.fromisoformat(eval_iso) <= deadline_dt

    pre_commencement_excluded = (yoa_start < 2025) or (regime == "carried_interest" and accrual_key < 20250401)
    if regime == "ufe":
        substance_enforced_for_yoa = yoa_start >= 2027
    else:
        substance_enforced_for_yoa = yoa_start >= 2025

    raw_substance_met = hk_qualified_employees >= min_emps and hk_annual_opex_cents >= min_opex
    substance_satisfied = (not substance_enforced_for_yoa) or raw_substance_met
    ird_reporting_required = yoa_start >= 2025

    if pre_commencement_excluded:
        recommended_action = "ineligible_pre_2025_04_01_accrual"
    elif not substance_satisfied:
        recommended_action = "ineligible_substance_shortfall"
    elif not return_filed:
        recommended_action = "file_return_under_enhanced_regime"
    elif not assessment_issued:
        recommended_action = "amend_unassessed_return"
    elif within_s64_window:
        recommended_action = "lodge_s64_objection"
    else:
        recommended_action = "evaluate_s64_late_or_s70a_revision"

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.cap112.fund_transition_2026",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.IRD.FundTransition2026.pre_april_2025_carry_accrual_excluded",
            "HKRules.Rules.IRD.FundTransition2026.ufe_substance_deferred_until_yoa_2027_28",
            "HKRules.Rules.IRD.FundTransition2026.carry_and_fihv_substance_active_from_yoa_2025_26",
            "HKRules.Rules.IRD.FundTransition2026.s64_one_month_clamped_deadline_routing",
            "HKRules.Rules.IRD.FundTransition2026.transition_action_partition_exhaustive",
        ],
        "regime_applied": (
            "Cap. 112 2026 Fund, FIHV & Carried Interest Amendment Ordinance Transitional Rules "
            "(retroactive from YoA 2025/26 / 2025-04-01; UFR fund-level substance deferred to YoA 2027/28; "
            "Cap. 112 s.64(1) 1-month objection & s.70A 6-year revision)"
        ),
        "regime": regime,
        "year_of_assessment": yoa_norm,
        "accrual_date": accrual_iso,
        "evaluation_date": eval_iso,
        "pre_commencement_excluded": pre_commencement_excluded,
        "substance_enforced_for_yoa": substance_enforced_for_yoa,
        "substance_satisfied": substance_satisfied,
        "hk_qualified_employees": hk_qualified_employees,
        "hk_annual_opex_cents": hk_annual_opex_cents,
        "hk_annual_opex_hkd": format_hkd(hk_annual_opex_cents),
        "ird_reporting_required": ird_reporting_required,
        "s64_objection_deadline_date": s64_deadline_iso,
        "within_s64_objection_window": within_s64_window,
        "recommended_action": recommended_action,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }

    if pre_commencement_excluded and yoa_start >= 2025:
        res["stale_weight_warning"] = (
            "Amounts accrued prior to 1 April 2025 remain subject to pre-2026 Cap. 112 rules even if "
            "distributed during YoA 2025/26; enhanced Schedule 16D hedge-fund carry requires accrual >= 2025-04-01."
        )
    elif regime == "ufe" and 2025 <= yoa_start < 2027 and not raw_substance_met:
        res["stale_weight_warning"] = (
            "9 Dec 2026 Committee Stage Amendments deferred the UFR fund-level 2-FTE / HK$2M OPEX "
            "substantial activities gate until YoA 2027/28 (whereas Schedule 16D carry managers and "
            "Schedule 16E SFOs require substance from YoA 2025/26)."
        )
    elif assessment_issued:
        res["stale_weight_warning"] = (
            "Where IRD has already issued a YoA 2025/26 assessment before gazettal, retroactive relief "
            "requires a formal Cap. 112 s.64(1) objection within 1 calendar month of the assessment notice "
            "(or s.64(1) proviso / s.70A revision if past 1 month)."
        )
    return res


def handle_hk_fund_2526_transition_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    reg = req_enum(arguments, "regime", REGIMES)
    _, yoa_str = _parse_yoa_start_year(arguments.get("year_of_assessment"))
    acc_iso = req_iso_date(arguments.get("accrual_date"), "accrual_date").isoformat()
    if arguments.get("return_filed") is None or arguments.get("assessment_issued") is None:
        raise ValueError("Missing required boolean fields: 'return_filed' and 'assessment_issued'.")
    ret_filed = req_bool(arguments, "return_filed", default=False)
    ass_issued = req_bool(arguments, "assessment_issued", default=False)
    eval_iso = req_iso_date(arguments.get("evaluation_date"), "evaluation_date").isoformat()
    raw_notice = arguments.get("assessment_notice_date")
    notice_iso = req_iso_date(raw_notice, "assessment_notice_date").isoformat() if raw_notice is not None else None
    emps = req_int(arguments, "hk_qualified_employees", default=0, min_val=0)
    opex = req_int(arguments, "hk_annual_opex_cents", default=0, min_val=0)
    return eval_fund_2526_transition(
        regime=reg,
        year_of_assessment=yoa_str,
        accrual_date=acc_iso,
        return_filed=ret_filed,
        assessment_issued=ass_issued,
        assessment_notice_date=notice_iso,
        evaluation_date=eval_iso,
        hk_qualified_employees=emps,
        hk_annual_opex_cents=opex,
    )


HANDLERS = {"hk_fund_2526_transition_eval": handle_hk_fund_2526_transition_eval}
