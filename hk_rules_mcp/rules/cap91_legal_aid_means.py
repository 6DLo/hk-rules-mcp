"""Cap. 91 & Cap. 91B Legal Aid Financial Eligibility Evaluator (?packs=statutes)."""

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
FACT_FILE = "facts/cap91_legal_aid_means.json"
RULE_ID = "lad.cap91_91b.means_eligibility"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap91.LegalAidMeans.olas_limit_nested_in_slas_ceiling_and_schemes_exclusive",
    "HKRules.Rules.Cap91.LegalAidMeans.assessed_resources_monotone_in_income_and_capital",
    "HKRules.Rules.Cap91.LegalAidMeans.elder_capital_disregard_never_increases_countable_resources",
    "HKRules.Rules.Cap91.LegalAidMeans.excluded_dwelling_residency_and_carved_out_spouse_never_change_result",
    "HKRules.Rules.Cap91.LegalAidMeans.limit_increase_2026_12_04_only_expands_eligibility",
    "HKRules.Rules.Cap91.LegalAidMeans.olas_contribution_monotone_and_zero_exactly_in_nil_band",
    "HKRules.Rules.Cap91.LegalAidMeans.slas_interim_contributions_monotone_and_never_below_olas_maximum",
)
STATUTORY_CUTOFFS = {"cap91_legal_aid_means_2026_12_04_upgrade": "2026-12-04"}

FORUMS = (
    "court_of_first_instance",
    "court_of_appeal",
    "court_of_final_appeal",
    "district_court",
    "family_court",
    "lands_tribunal",
    "labour_tribunal_appeal_cfi",
    "small_claims_tribunal",
    "labour_tribunal",
)
EXCLUDED_FORUMS = ("small_claims_tribunal", "labour_tribunal")
MIN_SUPPORTED_DATE = dt.date(2026, 3, 27)
UPGRADE_DATE = dt.date(2026, 12, 4)
MAX_AGE = 150
ELDER_DISREGARD_MIN_AGE = 60
ANNUAL_INCOME_MONTHS = 12
ZERO_CONTRIB_CROSS_MULTIPLIER = 8
BPS_DENOMINATOR = 10_000
CENTS_PER_HKD = 100
SIGNED_INCOME_BOUND = 10**15
MAX_CAPITAL_BOUND = 10**15

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_legal_aid_means_eval",
        "description": (
            "Deterministic Hong Kong Cap. 91 (ss.5, 5A, Sch. 2-3) & Cap. 91B (regs. 2A, 7, Sch. 1-3) "
            "Legal Aid Financial Eligibility Evaluator. Routes application_date across the 2026-12-04 "
            "revised limits (OLAS HK$461,370, SLAS HK$2,306,830, age-60+ HK$461,370 capital disregard, "
            "<= 12.5% HK$57,671.25 nil-contribution cliff) and 2026-03-27..2026-12-03 limits (OLAS "
            "HK$452,320, SLAS HK$2,261,600), excludes self-occupied primary home equity and contrary-"
            "interest or separated spouses, enforces zero HK residency bar, and flags excluded Small "
            "Claims Tribunal and original Labour Tribunal forums. Also returns the contribution in whole "
            "dollars: the OLAS maximum (0%-25% of financial resources), or the SLAS interim contribution for "
            "Type I (personal injury or death, employees' compensation, Labour Tribunal appeals) and Type II "
            "(professional negligence, insurance, first-hand property and derivatives claims) proceedings. "
            "Contribution fields are null when the scheme does not apply."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "application_date": {
                    "type": "string",
                    "description": "Legal aid application date in YYYY-MM-DD format (supported from 2026-03-27 onward).",
                },
                "applicant_age": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AGE,
                    "description": "Applicant age in completed years (0..150; age >= 60 triggers OLAS-pegged capital disregard).",
                },
                "forum": {
                    "type": "string",
                    "enum": list(FORUMS),
                    "description": "Court or tribunal forum for the civil proceedings under Cap. 91 Schedule 2.",
                },
                "is_slas_covered_proceeding": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the proceeding falls within Cap. 91 Schedule 3 SLAS scope; False otherwise.",
                },
                "is_hk_resident": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether the applicant is a Hong Kong resident (Cap. 91 s.5(1) imposes zero residency bar).",
                },
                "primary_dwelling_equity_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CAPITAL_BOUND,
                    "default": 0,
                    "description": "Owner-occupied primary dwelling equity in HK cents (100% disregarded under Cap. 91B Sch. 2 r.8(1)).",
                },
                "applicant_monthly_disposable_income_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_INCOME_BOUND,
                    "maximum": SIGNED_INCOME_BOUND,
                    "description": "Applicant monthly disposable income in signed HK cents (negative values floored at 0).",
                },
                "applicant_disposable_capital_excl_primary_home_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CAPITAL_BOUND,
                    "description": "Applicant disposable capital excluding primary dwelling equity in HK cents (>= 0).",
                },
                "has_spouse": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the applicant has a spouse.",
                },
                "spouse_has_contrary_interest": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the spouse has a contrary interest in the proceedings (Cap. 91B reg. 7 carve-out).",
                },
                "living_separate_and_apart": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the applicant and spouse are living separate and apart (Cap. 91B reg. 7 carve-out).",
                },
                "spouse_monthly_disposable_income_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_INCOME_BOUND,
                    "maximum": SIGNED_INCOME_BOUND,
                    "default": 0,
                    "description": "Spouse monthly disposable income in signed HK cents (negative values floored at 0).",
                },
                "spouse_disposable_capital_excl_primary_home_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CAPITAL_BOUND,
                    "default": 0,
                    "description": "Spouse disposable capital excluding primary dwelling equity in HK cents (>= 0).",
                },
            },
            "required": [
                "application_date",
                "applicant_age",
                "forum",
                "applicant_monthly_disposable_income_cents",
                "applicant_disposable_capital_excl_primary_home_cents",
            ],
        },
    }
]


def _check_strict_int(val: Any, name: str, *, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {name!r} must be an integer (no booleans or floats).")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {name!r} out of range ({min_val}..{max_val}).")
    return val


def _check_strict_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"Field {name!r} must be a boolean.")
    return val


def _contribution_cents(resources_cents: int, rate_bps: int) -> int:
    """Percentage of all financial resources, rounded half up to a whole dollar.

    Cap. 91B Sch. 3 gives only the percentage; the rounding is the one in LAD's published tables.
    """
    step = BPS_DENOMINATOR * CENTS_PER_HKD
    return (resources_cents * rate_bps + step // 2) // step * CENTS_PER_HKD


def _olas_contribution_rate_bps(
    resources_cents: int, olas_limit_cents: int, bands: list[dict[str, int]]
) -> int:
    """Cap. 91B Sch. 3 Pt 1 Table 1 rate. Bands are eighths (12.5%) of the OLAS limit."""
    for band in bands:
        if 8 * resources_cents <= int(band["max_eighths_of_olas_limit"]) * olas_limit_cents:
            return int(band["rate_bps"])
    raise ValueError("Financial resources exceed the OLAS limit.")


def eval_legal_aid_means(
    *,
    application_date: str,
    applicant_age: int,
    forum: str,
    applicant_monthly_disposable_income_cents: int,
    applicant_disposable_capital_excl_primary_home_cents: int,
    is_slas_covered_proceeding: bool = False,
    is_hk_resident: bool = True,
    primary_dwelling_equity_cents: int = 0,
    has_spouse: bool = False,
    spouse_has_contrary_interest: bool = False,
    living_separate_and_apart: bool = False,
    spouse_monthly_disposable_income_cents: int = 0,
    spouse_disposable_capital_excl_primary_home_cents: int = 0,
) -> dict[str, Any]:
    """Evaluate Cap. 91 & Cap. 91B OLAS and SLAS financial eligibility and contributions in HKD cents.

    Only `applicant_age` triggers the age-60 capital disregard, even when spouses' resources are combined.
    """
    app_date = req_iso_date(application_date, "application_date")
    if app_date < MIN_SUPPORTED_DATE:
        raise ValueError(
            f"Unsupported application_date {app_date.isoformat()}: must be on or after {MIN_SUPPORTED_DATE.isoformat()}."
        )
    _check_strict_int(applicant_age, "applicant_age", min_val=0, max_val=MAX_AGE)
    if not isinstance(forum, str) or forum not in FORUMS:
        raise ValueError(f"Unsupported forum: {forum!r}; expected one of {FORUMS}.")
    _check_strict_bool(is_slas_covered_proceeding, "is_slas_covered_proceeding")
    _check_strict_bool(is_hk_resident, "is_hk_resident")
    _check_strict_int(
        primary_dwelling_equity_cents,
        "primary_dwelling_equity_cents",
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )
    _check_strict_int(
        applicant_monthly_disposable_income_cents,
        "applicant_monthly_disposable_income_cents",
        min_val=-SIGNED_INCOME_BOUND,
        max_val=SIGNED_INCOME_BOUND,
    )
    _check_strict_int(
        applicant_disposable_capital_excl_primary_home_cents,
        "applicant_disposable_capital_excl_primary_home_cents",
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )
    _check_strict_bool(has_spouse, "has_spouse")
    _check_strict_bool(spouse_has_contrary_interest, "spouse_has_contrary_interest")
    _check_strict_bool(living_separate_and_apart, "living_separate_and_apart")
    _check_strict_int(
        spouse_monthly_disposable_income_cents,
        "spouse_monthly_disposable_income_cents",
        min_val=-SIGNED_INCOME_BOUND,
        max_val=SIGNED_INCOME_BOUND,
    )
    _check_strict_int(
        spouse_disposable_capital_excl_primary_home_cents,
        "spouse_disposable_capital_excl_primary_home_cents",
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )

    fact_data = load_fact_json(FACT_FILE)
    upgrade_date = dt.date.fromisoformat(str(fact_data["upgrade_effective_date"]))
    schedule_regime = "2026-12-04_current" if app_date >= upgrade_date else "2026-03-27_to_2026-12-03"
    sched = fact_data["schedules"][schedule_regime]

    olas_limit_cents = int(sched["olas_limit_cents"])
    slas_limit_cents = int(sched["slas_limit_cents"])
    elder_min_age = int(fact_data["elder_disregard_min_age"])
    annual_months = int(fact_data["annual_income_months_multiplier"])
    zero_contrib_mult = int(fact_data["olas_zero_contrib_cross_multiplier"])
    excluded_forums = tuple(fact_data["excluded_forums"])

    residency_gate_applied = bool(fact_data["residency_prerequisite_applies"])
    forum_eligible = forum not in excluded_forums
    primary_dwelling_excluded = bool(fact_data["primary_dwelling_equity_excluded"])
    spouse_resources_aggregated = (
        has_spouse and (not spouse_has_contrary_interest) and (not living_separate_and_apart)
    )
    elder_capital_disregard_cents = int(sched["elder_capital_disregard_cents"]) if applicant_age >= elder_min_age else 0

    app_inc = max(0, applicant_monthly_disposable_income_cents)
    sp_inc = max(0, spouse_monthly_disposable_income_cents) if spouse_resources_aggregated else 0
    counted_monthly_disposable_income_cents = app_inc + sp_inc

    gross_capital = applicant_disposable_capital_excl_primary_home_cents + (
        spouse_disposable_capital_excl_primary_home_cents if spouse_resources_aggregated else 0
    )
    counted_disposable_capital_cents = max(0, gross_capital - elder_capital_disregard_cents)
    assessed_financial_resources_cents = (
        annual_months * counted_monthly_disposable_income_cents + counted_disposable_capital_cents
    )

    olas_means_pass = assessed_financial_resources_cents <= olas_limit_cents
    slas_means_pass = (assessed_financial_resources_cents > olas_limit_cents) and (
        assessed_financial_resources_cents <= slas_limit_cents
    )
    olas_eligible = forum_eligible and olas_means_pass
    slas_eligible = forum_eligible and is_slas_covered_proceeding and slas_means_pass
    eligible_scheme = "olas" if olas_eligible else ("slas" if slas_eligible else "ineligible")
    olas_zero_contribution_band = olas_eligible and (
        zero_contrib_mult * assessed_financial_resources_cents <= olas_limit_cents
    )

    bands = fact_data["olas_contribution_bands"]
    olas_rate_bps: int | None = None
    olas_max_contribution_cents: int | None = None
    if olas_eligible:
        olas_rate_bps = _olas_contribution_rate_bps(assessed_financial_resources_cents, olas_limit_cents, bands)
        olas_max_contribution_cents = _contribution_cents(assessed_financial_resources_cents, olas_rate_bps)

    # Cap. 91B reg. 14(1)(a): the OLAS maximum for resources equal to the OLAS limit.
    # Reg. 14(2)(a): 10% of the applicant's own resources if that is higher.
    slas_type_1_cents: int | None = None
    slas_type_2_cents: int | None = None
    if slas_eligible:
        slas_type_1_cents = _contribution_cents(
            olas_limit_cents, _olas_contribution_rate_bps(olas_limit_cents, olas_limit_cents, bands)
        )
        slas_type_2_cents = max(
            slas_type_1_cents,
            _contribution_cents(
                assessed_financial_resources_cents, int(fact_data["slas_type_2_interim_contribution_rate_bps"])
            ),
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "schedule_regime": schedule_regime,
        "residency_gate_applied": residency_gate_applied,
        "forum_eligible": forum_eligible,
        "primary_dwelling_excluded": primary_dwelling_excluded,
        "spouse_resources_aggregated": spouse_resources_aggregated,
        "olas_limit_cents": olas_limit_cents,
        "slas_limit_cents": slas_limit_cents,
        "elder_capital_disregard_cents": elder_capital_disregard_cents,
        "counted_monthly_disposable_income_cents": counted_monthly_disposable_income_cents,
        "counted_disposable_capital_cents": counted_disposable_capital_cents,
        "assessed_financial_resources_cents": assessed_financial_resources_cents,
        "olas_means_pass": olas_means_pass,
        "slas_means_pass": slas_means_pass,
        "olas_eligible": olas_eligible,
        "slas_eligible": slas_eligible,
        "eligible_scheme": eligible_scheme,
        "olas_zero_contribution_band": olas_zero_contribution_band,
        "olas_contribution_rate_bps": olas_rate_bps,
        "olas_max_contribution_cents": olas_max_contribution_cents,
        "slas_type_1_interim_contribution_cents": slas_type_1_cents,
        "slas_type_2_interim_contribution_cents": slas_type_2_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_legal_aid_means_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    app_date = req_iso_date(arguments.get("application_date"), "application_date")
    applicant_age = req_int(arguments, "applicant_age", min_val=0, max_val=MAX_AGE)
    forum = req_enum(arguments, "forum", FORUMS)
    is_slas_covered_proceeding = req_bool(arguments, "is_slas_covered_proceeding", default=False)
    is_hk_resident = req_bool(arguments, "is_hk_resident", default=True)
    primary_dwelling_equity_cents = req_int(
        arguments,
        "primary_dwelling_equity_cents",
        default=0,
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )
    applicant_monthly_disposable_income_cents = req_int(
        arguments,
        "applicant_monthly_disposable_income_cents",
        min_val=-SIGNED_INCOME_BOUND,
        max_val=SIGNED_INCOME_BOUND,
    )
    applicant_disposable_capital_excl_primary_home_cents = req_int(
        arguments,
        "applicant_disposable_capital_excl_primary_home_cents",
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )
    has_spouse = req_bool(arguments, "has_spouse", default=False)
    spouse_has_contrary_interest = req_bool(arguments, "spouse_has_contrary_interest", default=False)
    living_separate_and_apart = req_bool(arguments, "living_separate_and_apart", default=False)
    spouse_monthly_disposable_income_cents = req_int(
        arguments,
        "spouse_monthly_disposable_income_cents",
        default=0,
        min_val=-SIGNED_INCOME_BOUND,
        max_val=SIGNED_INCOME_BOUND,
    )
    spouse_disposable_capital_excl_primary_home_cents = req_int(
        arguments,
        "spouse_disposable_capital_excl_primary_home_cents",
        default=0,
        min_val=0,
        max_val=MAX_CAPITAL_BOUND,
    )
    res = eval_legal_aid_means(
        application_date=app_date.isoformat(),
        applicant_age=applicant_age,
        forum=forum,
        is_slas_covered_proceeding=is_slas_covered_proceeding,
        is_hk_resident=is_hk_resident,
        primary_dwelling_equity_cents=primary_dwelling_equity_cents,
        applicant_monthly_disposable_income_cents=applicant_monthly_disposable_income_cents,
        applicant_disposable_capital_excl_primary_home_cents=applicant_disposable_capital_excl_primary_home_cents,
        has_spouse=has_spouse,
        spouse_has_contrary_interest=spouse_has_contrary_interest,
        living_separate_and_apart=living_separate_and_apart,
        spouse_monthly_disposable_income_cents=spouse_monthly_disposable_income_cents,
        spouse_disposable_capital_excl_primary_home_cents=spouse_disposable_capital_excl_primary_home_cents,
    )
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=app_date.isoformat(),
        schedule_label="Cap. 91/91B legal aid financial eligibility limits",
    )


HANDLERS = {"hk_legal_aid_means_eval": handle_hk_legal_aid_means_eval}
