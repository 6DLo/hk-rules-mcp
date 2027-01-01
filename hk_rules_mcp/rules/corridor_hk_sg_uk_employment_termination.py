"""HK + SG + UK Cross-Border Employment Termination Notice & Redundancy Corridor."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp import engine
from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)
from hk_rules_mcp.rules.cap57_notice_layoff_gates import (
    FACT_FILE as _HK_NOTICE_FACT_FILE,
    HOLIDAY_FILE as _HK_HOLIDAY_FILE,
    _notice_ends as _hk_notice_ends,
    handle_hk_cap57_notice_layoff_eval,
)

PACK = "statutes"
TOOL = "hk_corridor_employment_termination_eval"
FACT_FILE = "facts/corridor_hk_sg_uk_employment_termination.json"
HK_SP_LSP_FACT_FILE = "facts/cap57_sp_lsp_mpf_offset_20250501.json"
RULE_ID = "corridor.hk_sg_uk.employment_termination"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS: dict[str, str] = {
    "uk_era1996_week_pay_cap_2023": "2023-04-06",
    "uk_era1996_week_pay_cap_2024": "2024-04-06",
    "uk_era1996_week_pay_cap_2025": "2025-04-06",
    "uk_era1996_week_pay_cap_2026": "2026-04-06",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_notice_ladder_monotone_and_bounded",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_notice_exact_boundaries",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.sg_retrenchment_2y_gate_iff",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_employer_notice_ladder_bounds",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_employee_notice_at_most_one_week",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_contractual_notice_floor",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_redundancy_2y_gate_and_cap_20y",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_redundancy_pay_max_30_weeks_cap",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.uk_week_pay_cap_routing_exact",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.corridor_hk_leg_delegation_exact",
    "HKRules.Rules.Corridor.HkSgUkEmploymentTermination.corridor_tier_stepdown_honesty",
)

MAX_CENTS = 10**15
MAX_NOTICE_DAYS = 366
MAX_NOTICE_WEEKS = 104
MAX_NOTICE_MONTHS = 24
HK_NOTICE_MIN_DATE = dt.date(2007, 7, 13)
MAX_AGE_YEARS = 120

TERMINATING_PARTIES = ("employer", "employee")
DISMISSAL_REASONS = ("redundancy", "dismissal_other", "resignation")
CONTRACT_TERMS = ("open_ended", "fixed_term", "fixed_term_treated_as_monthly")
NOTICE_UNITS = ("days", "weeks", "months")
HK_PAYMENT_TYPES = ("sp", "lsp")

ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "commencement_date",
        "notice_date",
        "termination_date",
        "employee_dob",
        "terminating_party",
        "on_probation",
        "has_continuous_contract",
        "contract_term",
        "agreed_notice_length",
        "agreed_notice_unit",
        "dismissal_reason",
        "hk_payment_type",
        "hk_termination_monthly_wage_cents",
        "hk_pre_transition_monthly_wage_cents",
        "hk_employer_mandatory_mpf_cents",
        "hk_employer_voluntary_mpf_or_gratuity_cents",
        "hk_scheme_contributions_payable",
        "sg_has_contractual_notice",
        "sg_contractual_notice_days",
        "uk_weekly_pay_pence",
        "uk_contractual_notice_weeks",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Cross-border Hong Kong, Singapore, and United Kingdom employment termination notice "
            "and statutory redundancy corridor. Delegates the HK leg directly to Cap. 57 notice "
            "(ss. 5-8A) and SP/LSP 1 May 2025 MPF-offset abolition rules, evaluates Singapore "
            "Employment Act 1968 notice ladder (s. 10(3), 1d-4w) and 2-year retrenchment "
            "eligibility (s. 45), and evaluates UK Employment Rights Act 1996 notice ladder "
            "(s. 86, 1w-12w), 2-year redundancy gate (s. 155), age-tiered 20-year formula "
            "(s. 162), and dated week's pay cap (s. 227(1), S.I. 2023/318-2026/310). "
            "Reports all monetary amounts in native minor units only (HK cents, GBP pence) "
            "with zero FX conversion."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "commencement_date": {"type": "string", "format": "date"},
                "notice_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Date notice is given (defaults to termination_date when no advance notice given). Must satisfy commencement_date <= notice_date <= termination_date and >= 2007-07-13.",
                },
                "termination_date": {"type": "string", "format": "date"},
                "employee_dob": {"type": "string", "format": "date"},
                "terminating_party": {"type": "string", "enum": list(TERMINATING_PARTIES)},
                "on_probation": {"type": "boolean", "default": False},
                "has_continuous_contract": {"type": "boolean", "default": True},
                "contract_term": {"type": "string", "enum": list(CONTRACT_TERMS), "default": "open_ended"},
                "agreed_notice_length": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_NOTICE_DAYS,
                    "description": "HK contract notice length; supply together with agreed_notice_unit.",
                },
                "agreed_notice_unit": {"type": "string", "enum": list(NOTICE_UNITS)},
                "dismissal_reason": {"type": "string", "enum": list(DISMISSAL_REASONS), "default": "redundancy"},
                "hk_payment_type": {"type": "string", "enum": list(HK_PAYMENT_TYPES), "default": "sp"},
                "hk_termination_monthly_wage_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "hk_pre_transition_monthly_wage_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Required when HK service straddles 2025-05-01 and hk_scheme_contributions_payable is true.",
                },
                "hk_employer_mandatory_mpf_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "default": 0,
                },
                "hk_employer_voluntary_mpf_or_gratuity_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "default": 0,
                },
                "hk_scheme_contributions_payable": {"type": "boolean", "default": True},
                "sg_has_contractual_notice": {"type": "boolean", "default": False},
                "sg_contractual_notice_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_NOTICE_DAYS,
                    "description": "Required when sg_has_contractual_notice is true; disallowed when false.",
                },
                "uk_weekly_pay_pence": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "uk_contractual_notice_weeks": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_NOTICE_WEEKS,
                    "description": "Optional UK contractual notice weeks; ERA 1996 s. 86(3) enforces statutory minimum as a floor.",
                },
            },
            "required": [
                "commencement_date",
                "termination_date",
                "employee_dob",
                "terminating_party",
                "hk_termination_monthly_wage_cents",
                "uk_weekly_pay_pence",
            ],
        },
    }
]


def _req_strict_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or not raw.isascii() or raw != raw.strip():
        raise ValueError(f"Field '{field}' must be a canonical YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.isoformat() != raw:
        raise ValueError(f"Field '{field}' must be a canonical YYYY-MM-DD string.")
    if not (1900 <= parsed.year <= 2100):
        raise ValueError(f"Field '{field}' year must be between 1900 and 2100.")
    return parsed


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    idx = d.year * 12 + (d.month - 1) + months
    year, month = divmod(idx, 12)
    month += 1
    last_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, last_day))


def _anniversary_date(d: dt.date, years_delta: int) -> dt.date:
    target_year = d.year + years_delta
    if d.month == 2 and d.day == 29 and not calendar.isleap(target_year):
        return dt.date(target_year, 2, 28)
    return dt.date(target_year, d.month, d.day)


def _complete_years(start: dt.date, end_excl: dt.date) -> int:
    if end_excl <= start:
        return 0
    years = end_excl.year - start.year
    if _anniversary_date(start, years) > end_excl:
        years -= 1
    return years


def _uk_year_start(term_end_excl: dt.date, years_back: int) -> dt.date:
    """Start of the `years_back`-th complete year backwards from `term_end_excl` (leap Feb 28 -> Mar 1)."""
    target_year = term_end_excl.year - years_back
    if term_end_excl.month == 2 and term_end_excl.day == 29 and not calendar.isleap(target_year):
        return dt.date(target_year, 3, 1)
    return _anniversary_date(term_end_excl, -years_back)


def _uk_age_at(dob: dt.date, as_of: dt.date) -> int:
    """Attained age under UK Family Law Reform Act 1969 s. 9 (Feb 29 -> Mar 1 in non-leap years)."""
    if as_of <= dob:
        return 0
    years = as_of.year - dob.year
    if dob.month == 2 and dob.day == 29 and not calendar.isleap(as_of.year):
        bday = dt.date(as_of.year, 3, 1)
    else:
        bday = dt.date(as_of.year, dob.month, dob.day)
    return years - 1 if bday > as_of else years


def _select_uk_week_pay_cap(term_iso: str, caps: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(caps, key=lambda row: row["effective_from"])
    selected = ordered[0]
    for row in ordered:
        if term_iso >= row["effective_from"]:
            selected = row
    return selected


def _eval_sg_leg(
    *,
    service_days: int,
    complete_years: int,
    dismissal_reason: str,
    has_contractual_notice: bool,
    contractual_notice_days: int | None,
    facts: dict[str, Any],
) -> dict[str, Any]:
    if has_contractual_notice:
        assert contractual_notice_days is not None
        notice_days = contractual_notice_days
        notice_basis = "contract"
        notice_section = "s.10(1)/(2)"
    elif service_days < facts["sg_notice_week_26_days"]:
        notice_days = facts["sg_notice_under_26_weeks_days"]
        notice_basis = "statutory_default"
        notice_section = "s.10(3)(a)"
    elif complete_years < facts["sg_notice_tier_2y"]:
        notice_days = facts["sg_notice_26w_to_2y_days"]
        notice_basis = "statutory_default"
        notice_section = "s.10(3)(b)"
    elif complete_years < facts["sg_notice_tier_5y"]:
        notice_days = facts["sg_notice_2y_to_5y_days"]
        notice_basis = "statutory_default"
        notice_section = "s.10(3)(c)"
    else:
        notice_days = facts["sg_notice_5y_plus_days"]
        notice_basis = "statutory_default"
        notice_section = "s.10(3)(d)"

    qualifying_service_met = complete_years >= facts["sg_retrenchment_min_years"]
    retrenchment_eligible = dismissal_reason == "redundancy" and qualifying_service_met
    return {
        "statute": "Singapore Employment Act 1968",
        "currency": "SGD",
        "minor_unit": "sgd_cents",
        "continuous_service_days": service_days,
        "complete_service_years": complete_years,
        "required_notice_days": notice_days,
        "notice_basis": notice_basis,
        "notice_section": notice_section,
        "retrenchment_section": "s.45",
        "retrenchment_qualifying_service_met": qualifying_service_met,
        "retrenchment_eligible": retrenchment_eligible,
        "retrenchment_statute_prescribes_amount": False,
        "retrenchment_note": (
            "EA 1968 s. 45 bars retrenchment benefit claims below 2 years of continuous service; "
            "above 2 years, statute does not mandate a fixed formula (amount is governed by contract or collective agreement)."
        ),
    }


def _eval_uk_leg(
    *,
    comm_dt: dt.date,
    term_dt: dt.date,
    term_end_excl: dt.date,
    dob_dt: dt.date,
    complete_years: int,
    terminating_party: str,
    dismissal_reason: str,
    weekly_pay_pence: int,
    contractual_notice_weeks: int | None,
    facts: dict[str, Any],
) -> dict[str, Any]:
    has_one_month = term_end_excl >= _add_months_clamped(comm_dt, facts["uk_notice_min_months"])

    if not has_one_month:
        statutory_notice_weeks = 0
        notice_section = "s.86(1)" if terminating_party == "employer" else "s.86(2)"
    elif terminating_party == "employee":
        statutory_notice_weeks = facts["uk_notice_employee_weeks"]
        notice_section = "s.86(2)"
    elif complete_years < facts["uk_notice_tier_2y"]:
        statutory_notice_weeks = 1
        notice_section = "s.86(1)(a)"
    elif complete_years < facts["uk_notice_cap_years"]:
        statutory_notice_weeks = complete_years
        notice_section = "s.86(1)(b)"
    else:
        statutory_notice_weeks = facts["uk_notice_cap_years"]
        notice_section = "s.86(1)(c)"

    if contractual_notice_weeks is None:
        effective_notice_weeks = statutory_notice_weeks
        notice_basis = "statutory_minimum"
    elif contractual_notice_weeks < statutory_notice_weeks:
        effective_notice_weeks = statutory_notice_weeks
        notice_basis = "statutory_floor_overrides_contract"
    else:
        effective_notice_weeks = contractual_notice_weeks
        notice_basis = "contract"

    qualifying_service_met = complete_years >= facts["uk_redundancy_min_years"]
    redundancy_eligible = dismissal_reason == "redundancy" and qualifying_service_met
    reckonable_years = min(complete_years, facts["uk_redundancy_max_reckonable_years"])

    years_under_22 = 0
    years_22_to_40 = 0
    years_41_plus = 0
    age_22 = facts["uk_redundancy_age_22_threshold"]
    age_41 = facts["uk_redundancy_age_41_threshold"]
    for i in range(reckonable_years):
        year_start = _uk_year_start(term_end_excl, i + 1)
        age_at_start = _uk_age_at(dob_dt, year_start)
        if age_at_start >= age_41:
            years_41_plus += 1
        elif age_at_start >= age_22:
            years_22_to_40 += 1
        else:
            years_under_22 += 1

    total_half_weeks = (
        years_under_22 * facts["uk_redundancy_half_weeks_under_22"]
        + years_22_to_40 * facts["uk_redundancy_half_weeks_22_to_40"]
        + years_41_plus * facts["uk_redundancy_half_weeks_41_plus"]
    )

    cap_row = _select_uk_week_pay_cap(term_dt.isoformat(), facts["uk_week_pay_caps_gbp_pence"])
    week_pay_cap_pence = req_int(cap_row, "cap_pence", min_val=0, max_val=MAX_CENTS)
    capped_weekly_pay_pence = min(weekly_pay_pence, week_pay_cap_pence)
    formula_redundancy_pay_pence = (total_half_weeks * capped_weekly_pay_pence) // 2
    redundancy_pay_pence = formula_redundancy_pay_pence if redundancy_eligible else 0

    return {
        "statute": "UK Employment Rights Act 1996",
        "currency": "GBP",
        "minor_unit": "gbp_pence",
        "complete_service_years": complete_years,
        "has_one_month_service": has_one_month,
        "statutory_notice_weeks": statutory_notice_weeks,
        "effective_notice_weeks": effective_notice_weeks,
        "notice_basis": notice_basis,
        "notice_section": notice_section,
        "redundancy_section": "s.155/s.162/s.227(1)",
        "redundancy_qualifying_service_met": qualifying_service_met,
        "redundancy_eligible": redundancy_eligible,
        "reckonable_years": reckonable_years,
        "years_under_22": years_under_22,
        "years_22_to_40": years_22_to_40,
        "years_41_plus": years_41_plus,
        "total_half_weeks": total_half_weeks,
        "week_pay_cap_si_ref": cap_row["si_ref"],
        "week_pay_cap_effective_from": cap_row["effective_from"],
        "week_pay_cap_pence": week_pay_cap_pence,
        "capped_weekly_pay_pence": capped_weekly_pay_pence,
        "statutory_redundancy_pay_pence": redundancy_pay_pence,
        "formula_redundancy_pay_pence": formula_redundancy_pay_pence,
    }


def handle_hk_corridor_employment_termination_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown = sorted(set(arguments.keys()) - ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s) for {TOOL}: {', '.join(unknown)}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    comm_dt = _req_strict_iso_date(arguments.get("commencement_date"), "commencement_date")
    term_dt = _req_strict_iso_date(arguments.get("termination_date"), "termination_date")
    dob_dt = _req_strict_iso_date(arguments.get("employee_dob"), "employee_dob")
    if "notice_date" in arguments:
        notice_dt = _req_strict_iso_date(arguments.get("notice_date"), "notice_date")
    else:
        notice_dt = term_dt

    if dob_dt >= comm_dt:
        raise ValueError("employee_dob must be strictly before commencement_date.")
    if not (comm_dt <= notice_dt <= term_dt):
        raise ValueError("Dates must satisfy commencement_date <= notice_date <= termination_date.")
    if notice_dt < HK_NOTICE_MIN_DATE:
        raise ValueError("notice_date before 2007-07-13 is not supported by HK Cap. 57 notice rules.")
    if _complete_years(dob_dt, term_dt) > MAX_AGE_YEARS:
        raise ValueError("Employee age at termination exceeds supported maximum (120).")

    terminating_party = req_enum(arguments, "terminating_party", TERMINATING_PARTIES)
    on_probation = req_bool(arguments, "on_probation", default=False)
    has_continuous_contract = req_bool(arguments, "has_continuous_contract", default=True)
    contract_term = req_enum(arguments, "contract_term", CONTRACT_TERMS, default="open_ended")
    dismissal_reason = req_enum(arguments, "dismissal_reason", DISMISSAL_REASONS, default="redundancy")
    if terminating_party == "employee" and dismissal_reason != "resignation":
        raise ValueError("terminating_party='employee' requires dismissal_reason='resignation'.")
    if terminating_party == "employer" and dismissal_reason == "resignation":
        raise ValueError("terminating_party='employer' cannot use dismissal_reason='resignation'.")
    hk_payment_type = req_enum(arguments, "hk_payment_type", HK_PAYMENT_TYPES, default="sp")

    if ("agreed_notice_length" in arguments) != ("agreed_notice_unit" in arguments):
        raise ValueError("Supply agreed_notice_length and agreed_notice_unit together.")
    agreed_notice_length: int | None = None
    agreed_notice_unit: str | None = None
    if "agreed_notice_unit" in arguments:
        agreed_notice_unit = req_enum(arguments, "agreed_notice_unit", NOTICE_UNITS)
        max_len = (
            MAX_NOTICE_DAYS if agreed_notice_unit == "days"
            else MAX_NOTICE_WEEKS if agreed_notice_unit == "weeks"
            else MAX_NOTICE_MONTHS
        )
        agreed_notice_length = req_int(
            arguments,
            "agreed_notice_length",
            min_val=0 if agreed_notice_unit == "days" else 1,
            max_val=max_len,
        )

    hk_term_wage = req_int(arguments, "hk_termination_monthly_wage_cents", min_val=0, max_val=MAX_CENTS)
    hk_pre_wage = (
        req_int(arguments, "hk_pre_transition_monthly_wage_cents", min_val=0, max_val=MAX_CENTS)
        if "hk_pre_transition_monthly_wage_cents" in arguments
        else None
    )
    hk_ermc = req_int(arguments, "hk_employer_mandatory_mpf_cents", default=0, min_val=0, max_val=MAX_CENTS)
    hk_ervc = req_int(arguments, "hk_employer_voluntary_mpf_or_gratuity_cents", default=0, min_val=0, max_val=MAX_CENTS)
    hk_scheme_payable = req_bool(arguments, "hk_scheme_contributions_payable", default=True)

    sg_has_contractual = req_bool(arguments, "sg_has_contractual_notice", default=False)
    sg_contractual_days: int | None = None
    if sg_has_contractual:
        if "sg_contractual_notice_days" not in arguments:
            raise ValueError("sg_contractual_notice_days is required when sg_has_contractual_notice is true.")
        sg_contractual_days = req_int(arguments, "sg_contractual_notice_days", min_val=0, max_val=MAX_NOTICE_DAYS)
    elif "sg_contractual_notice_days" in arguments:
        raise ValueError("sg_contractual_notice_days is disallowed when sg_has_contractual_notice is false.")

    uk_weekly_pay_pence = req_int(arguments, "uk_weekly_pay_pence", min_val=0, max_val=MAX_CENTS)
    uk_contractual_weeks = (
        req_int(arguments, "uk_contractual_notice_weeks", min_val=0, max_val=MAX_NOTICE_WEEKS)
        if "uk_contractual_notice_weeks" in arguments
        else None
    )

    facts = load_fact_json(FACT_FILE)

    # 1. Delegate HK leg directly to existing Cap. 57 notice and SP/LSP rules.
    free_until = _hk_notice_ends(comm_dt, 1, "months")[0]
    hk_notice_args: dict[str, Any] = {
        "mode": "termination_notice",
        "employment_start_date": comm_dt.isoformat(),
        "notice_date": notice_dt.isoformat(),
        "on_probation": on_probation,
        "has_continuous_contract": has_continuous_contract,
        "contract_term": contract_term,
    }
    if on_probation and notice_dt <= free_until < term_dt:
        hk_notice_args["notice_ends_on"] = term_dt.isoformat()
        hk_notice_args["last_day"] = term_dt.isoformat()
    if agreed_notice_length is not None and agreed_notice_unit is not None:
        hk_notice_args["agreed_notice_length"] = agreed_notice_length
        hk_notice_args["agreed_notice_unit"] = agreed_notice_unit
    hk_notice = handle_hk_cap57_notice_layoff_eval(hk_notice_args)

    hk_sev = engine.eval_severance_lsp(
        payment_type=hk_payment_type,
        termination_date=term_dt.isoformat(),
        commencement_date=comm_dt.isoformat(),
        termination_monthly_wage_cents=hk_term_wage,
        pre_transition_monthly_wage_cents=hk_pre_wage,
        employer_mandatory_mpf_cents=hk_ermc,
        employer_voluntary_mpf_or_gratuity_cents=hk_ervc,
        scheme_contributions_payable=hk_scheme_payable,
    )

    term_end_excl = term_dt + dt.timedelta(days=1)
    service_days = (term_end_excl - comm_dt).days
    complete_years = _complete_years(comm_dt, term_end_excl)

    # 2. Evaluate Singapore leg.
    sg_leg = _eval_sg_leg(
        service_days=service_days,
        complete_years=complete_years,
        dismissal_reason=dismissal_reason,
        has_contractual_notice=sg_has_contractual,
        contractual_notice_days=sg_contractual_days,
        facts=facts,
    )

    # 3. Evaluate UK leg.
    uk_leg = _eval_uk_leg(
        comm_dt=comm_dt,
        term_dt=term_dt,
        term_end_excl=term_end_excl,
        dob_dt=dob_dt,
        complete_years=complete_years,
        terminating_party=terminating_party,
        dismissal_reason=dismissal_reason,
        weekly_pay_pence=uk_weekly_pay_pence,
        contractual_notice_weeks=uk_contractual_weeks,
        facts=facts,
    )

    hk_qual_met = bool(hk_sev["qualifying_service_met"])
    hk_redundancy_eligible = has_continuous_contract and (dismissal_reason == "redundancy") and (complete_years >= 2)
    # Under Cap. 57 ss. 31B(1)/31R(1)(a)(i), continuous contract is required; LSP applies only to dismissal_other (>= 5y).
    hk_lsp_eligible = has_continuous_contract and (dismissal_reason == "dismissal_other") and (complete_years >= 5)
    hk_payment_eligible = (
        (hk_payment_type == "sp" and hk_redundancy_eligible)
        or (hk_payment_type == "lsp" and hk_lsp_eligible)
    )

    hk_notice_tier = hk_notice.get("verification_tier")
    hk_sev_tier = hk_sev.get("verification_tier")
    hk_by_days = bool(hk_notice.get("required_notice_length")) and hk_notice.get("required_notice_unit") != "months"
    hk_holiday_cov_complete = hk_notice.get("holiday_coverage_complete") if hk_by_days else None
    hk_holiday_cov_warning = hk_notice.get("stale_weight_warning") if hk_by_days else None
    all_tier3 = hk_notice_tier == "tier3_lean4_proved" and hk_sev_tier == "tier3_lean4_proved"

    hk_notice_summary: dict[str, Any] = {
        "section": hk_notice["section"],
        "notice_basis": hk_notice["notice_basis"],
        "required_notice_length": hk_notice["required_notice_length"],
        "required_notice_unit": hk_notice["required_notice_unit"],
        "earliest_last_day_with_notice": hk_notice.get("earliest_last_day_with_notice"),
        "verification_tier": hk_notice_tier,
    }
    if hk_notice.get("last_day_if_extended") is not None:
        hk_notice_summary["last_day_if_extended"] = hk_notice["last_day_if_extended"]
    if hk_by_days:
        hk_notice_summary["holiday_coverage_complete"] = hk_holiday_cov_complete
        if hk_holiday_cov_warning is not None:
            hk_notice_summary["holiday_coverage_warning"] = hk_holiday_cov_warning
    if hk_notice.get("verification_scope_note"):
        hk_notice_summary["verification_scope_note"] = hk_notice["verification_scope_note"]

    hk_sev_summary: dict[str, Any] = {
        "payment_type": hk_sev["payment_type"],
        "regime_applied": hk_sev["regime_applied"],
        "qualifying_service_met": hk_qual_met,
        "payment_eligible": hk_payment_eligible,
        "total_sp_lsp_cents": hk_sev["total_sp_lsp_cents"] if hk_payment_eligible else 0,
        "formula_total_sp_lsp_cents": hk_sev["total_sp_lsp_cents"],
        "ermc_offset_cents": hk_sev["ermc_offset_cents"] if hk_payment_eligible else 0,
        "ervc_offset_cents": hk_sev["ervc_offset_cents"] if hk_payment_eligible else 0,
        "net_employer_cash_payable_cents": (
            hk_sev["net_employer_cash_payable_cents"] if hk_payment_eligible else 0
        ),
        "formula_net_employer_cash_payable_cents": hk_sev["net_employer_cash_payable_cents"],
        "ermc_retained_by_employee_cents": (
            hk_sev["ermc_retained_by_employee_cents"] if hk_payment_eligible else hk_ermc
        ),
        "cap_390k_applied": hk_sev["cap_390k_applied"] if hk_payment_eligible else False,
        "verification_tier": hk_sev_tier,
    }
    if hk_scheme_payable:
        hk_sev_summary["pre_transition_cents"] = hk_sev["pre_transition_cents"] if hk_payment_eligible else 0
        hk_sev_summary["post_transition_cents"] = hk_sev["post_transition_cents"] if hk_payment_eligible else 0
    if hk_sev.get("qualifying_service_note"):
        hk_sev_summary["qualifying_service_note"] = hk_sev["qualifying_service_note"]
    if hk_qual_met and not hk_payment_eligible:
        hk_sev_summary["eligibility_note"] = (
            f"Requested hk_payment_type='{hk_payment_type}' is ineligible for "
            f"dismissal_reason='{dismissal_reason}' (has_continuous_contract={has_continuous_contract}) "
            "under Cap. 57 (continuous contract required; SP applies to redundancy >= 2y; "
            "LSP applies to dismissal_other >= 5y under ss. 31B(1)/31R(1)(a)(i); "
            "special LSP triggers under s. 31R(1)(a)(ii)-(iv) / (b)-(d) such as age-65 retirement, "
            "permanent unfitness, death, and non-renewed fixed-term expiry are not modeled)."
        )
    if hk_payment_eligible and hk_sev.get("stale_weight_warning"):
        hk_sev_summary["stale_weight_warning"] = hk_sev["stale_weight_warning"]
    if hk_sev.get("verification_scope_note"):
        hk_sev_summary["verification_scope_note"] = hk_sev["verification_scope_note"]

    hk_summary: dict[str, Any] = {
        "statute": "HK Employment Ordinance (Cap. 57)",
        "currency": "HKD",
        "minor_unit": "hk_cents",
        "notice": hk_notice_summary,
        "severance_lsp": hk_sev_summary,
    }

    provenance_files = [FACT_FILE, _HK_NOTICE_FACT_FILE, HK_SP_LSP_FACT_FILE]
    if hk_by_days:
        provenance_files.append(_HK_HOLIDAY_FILE)

    if (
        dismissal_reason == "redundancy"
        and terminating_party == "employer"
        and not uk_leg["redundancy_eligible"]
        and uk_leg["statutory_notice_weeks"] > 0
        and _complete_years(comm_dt, term_end_excl + dt.timedelta(days=7 * uk_leg["statutory_notice_weeks"])) >= 2
    ):
        uk_leg["relevant_date_note"] = (
            "UK ERA 1996 s. 145(5): immediate dismissal or short notice may extend the relevant date "
            "by the statutory minimum notice period, crossing the 2-year s. 155 threshold; verify manually."
        )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER if all_tier3 else "tier1_official_vectors",
        "lean_theorems": list(LEAN_THEOREMS) if all_tier3 else [],
        "regime_applied": (
            f"corridor_hk_sg_uk_employment_termination | {hk_sev['regime_applied']} | UK {uk_leg['week_pay_cap_si_ref']}"
        ),
        "commencement_date": comm_dt.isoformat(),
        "notice_date": notice_dt.isoformat(),
        "termination_date": term_dt.isoformat(),
        "terminating_party": terminating_party,
        "dismissal_reason": dismissal_reason,
        "continuous_service_days": service_days,
        "complete_service_years": complete_years,
        "hk": hk_summary,
        "sg": sg_leg,
        "uk": uk_leg,
        "comparison": {
            "native_currencies_only": True,
            "hk_notice_length": hk_notice["required_notice_length"],
            "hk_notice_unit": hk_notice["required_notice_unit"],
            "sg_notice_days": sg_leg["required_notice_days"],
            "uk_statutory_notice_weeks": uk_leg["statutory_notice_weeks"],
            "uk_effective_notice_weeks": uk_leg["effective_notice_weeks"],
            "redundancy_eligibility": {
                "hk_redundancy_eligible": hk_redundancy_eligible,
                "hk_lsp_eligible": hk_lsp_eligible,
                "sg_eligible": sg_leg["retrenchment_eligible"],
                "uk_eligible": uk_leg["redundancy_eligible"],
            },
        },
        "fact_provenance": [fact_pin_for(f) for f in provenance_files],
    }
    if hk_by_days:
        res["holiday_coverage_complete"] = hk_holiday_cov_complete
        if hk_notice.get("holiday_coverage_years") is not None:
            res["holiday_coverage_years"] = hk_notice["holiday_coverage_years"]
        if hk_holiday_cov_warning is not None:
            res["holiday_coverage_warning"] = hk_holiday_cov_warning

    top_stale_warnings = [
        w
        for w in (
            hk_holiday_cov_warning if hk_by_days else None,
            hk_sev.get("stale_weight_warning") if hk_payment_eligible else None,
        )
        if w
    ]
    if top_stale_warnings:
        res["stale_weight_warning"] = " ".join(top_stale_warnings)

    if not all_tier3:
        scope_notes = [
            note
            for note in (
                hk_notice.get("verification_scope_note"),
                hk_holiday_cov_warning,
                hk_sev.get("verification_scope_note"),
            )
            if note
        ]
        res["verification_scope_note"] = (
            " ".join(scope_notes)
            if scope_notes
            else "Stepped down because a delegated HK Cap. 57 leg returned below tier3_lean4_proved."
        )

    res = apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=term_dt.isoformat(),
        schedule_label="UK ERA 1996 s. 227(1) statutory week's pay cap",
    )
    if res["verification_tier"] != VERIFICATION_TIER:
        res["lean_theorems"] = []
        res.pop("lean_theorem_kinds", None)
    return res


HANDLERS = {TOOL: handle_hk_corridor_employment_termination_eval}
