"""Cap. 619 Competition Ordinance Sch. 1 ss.5-6 conduct safe harbours and s.93 penalty cap plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap619_competition_sme_gates.json"
RULE_ID = "compcomm.cap619.conduct_safe_harbours_and_s93_cap"
# Every input path is modelled by `evalCompetition` in HKRules/Rules/Cap619/CompetitionSmeGates.lean and compared by
# tests/suites/test_cap619_lean_parity.py.
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.Cap619.CompetitionSmeGates.fcr_excluded_iff_within_200m_and_not_serious",
    "HKRules.Rules.Cap619.CompetitionSmeGates.scr_excluded_iff_own_turnover_within_40m",
    "HKRules.Rules.Cap619.CompetitionSmeGates.serious_conduct_never_fcr_excluded_and_ceiling_applies",
    "HKRules.Rules.Cap619.CompetitionSmeGates.fcr_exclusion_antitone_in_combined_turnover",
    "HKRules.Rules.Cap619.CompetitionSmeGates.s93_ceiling_invariant_under_year_order",
    "HKRules.Rules.Cap619.CompetitionSmeGates.s93_ceiling_dominates_any_three_years",
    "HKRules.Rules.Cap619.CompetitionSmeGates.s93_max_penalty_at_most_30pct_of_peak_year",
    "HKRules.Rules.Cap619.CompetitionSmeGates.s93_rounding_below_statutory_10pct_by_under_3_cents",
)
STATUTORY_CUTOFFS = {"cap619_conduct_rules_commencement": "2015-12-14"}

COMMENCEMENT_DATE = dt.date(2015, 12, 14)
DEFAULT_CONDUCT_DATE = "2026-12-18"
MAX_TURNOVER_CENTS = 10**16
MAX_UNDERTAKINGS = 50
MAX_HK_TURNOVER_YEARS = 15

CONDUCT_RULES = ("first_conduct_rule", "second_conduct_rule", "both")
SACC_TYPES = (
    "none",
    "price_fixing",
    "market_sharing",
    "output_restriction",
    "bid_rigging",
)

_ALLOWED_KEYS = frozenset(
    {
        "conduct_date",
        "conduct_rule",
        "undertaking_global_turnovers_cents",
        "serious_anti_competitive_conduct",
        "hk_local_annual_turnovers_cents",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap619_competition_eval",
        "description": (
            "Cap. 619 Competition Ordinance Sch. 1 ss.5-6 safe harbours "
            "(HK$200M First Conduct Rule, HK$40M Second Conduct Rule, s.2(1) SACC exclusion) "
            "and s.93(3) 10% x 3-year HK turnover penalty cap."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "conduct_date": {
                    "type": "string",
                    "description": (
                        "Conduct date in YYYY-MM-DD format "
                        "(default 2026-12-18; conduct rules commenced 2015-12-14)."
                    ),
                },
                "conduct_rule": {
                    "type": "string",
                    "enum": list(CONDUCT_RULES),
                    "description": "Evaluated Cap. 619 conduct rule (default 'both').",
                },
                "undertaking_global_turnovers_cents": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_UNDERTAKINGS,
                    "items": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": MAX_TURNOVER_CENTS,
                    },
                    "description": (
                        "Annual global group turnover in HKD cents per undertaking "
                        "(index 0 = subject undertaking; all summed for Sch. 1 s.5)."
                    ),
                },
                "serious_anti_competitive_conduct": {
                    "type": "string",
                    "enum": list(SACC_TYPES),
                    "description": "Cap. 619 s.2(1) SACC category (default 'none').",
                },
                "hk_local_annual_turnovers_cents": {
                    "type": "array",
                    "minItems": 0,
                    "maxItems": MAX_HK_TURNOVER_YEARS,
                    "items": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": MAX_TURNOVER_CENTS,
                    },
                    "description": (
                        "Subject undertaking HK local turnover in HKD cents per "
                        "infringement financial year under Cap. 619 s.93(3)-(4)."
                    ),
                },
            },
            "required": ["undertaking_global_turnovers_cents"],
            "additionalProperties": False,
        },
    }
]


def _req_cents_list(
    arguments: dict[str, Any],
    key: str,
    *,
    min_items: int,
    max_items: int,
    required: bool,
) -> list[int]:
    if key not in arguments or arguments[key] is None:
        if required:
            raise ValueError(f"Missing required array field: {key}")
        return []
    raw = arguments[key]
    if not isinstance(raw, list):
        raise ValueError(f"Field {key!r} must be a JSON array of integers.")
    if len(raw) < min_items or len(raw) > max_items:
        raise ValueError(f"Field {key!r} length must be in {min_items}..{max_items}.")
    validated: list[int] = []
    for idx, elem in enumerate(raw):
        item_key = f"{key}[{idx}]"
        validated.append(
            req_int(
                {item_key: elem},
                item_key,
                min_val=0,
                max_val=MAX_TURNOVER_CENTS,
            )
        )
    return validated


def eval_cap619_competition(
    *,
    undertaking_global_turnovers_cents: list[int],
    conduct_date: str = DEFAULT_CONDUCT_DATE,
    conduct_rule: str = "both",
    serious_anti_competitive_conduct: str = "none",
    hk_local_annual_turnovers_cents: list[int] | None = None,
) -> dict[str, Any]:
    """Evaluate Cap. 619 Sch. 1 ss.5-6 conduct safe harbours and s.93(3) penalty cap."""
    d = req_iso_date(conduct_date, "conduct_date")
    checked_rule = req_enum(
        {"conduct_rule": conduct_rule},
        "conduct_rule",
        CONDUCT_RULES,
    )
    checked_sacc = req_enum(
        {"serious_anti_competitive_conduct": serious_anti_competitive_conduct},
        "serious_anti_competitive_conduct",
        SACC_TYPES,
    )
    global_turnovers = _req_cents_list(
        {"undertaking_global_turnovers_cents": undertaking_global_turnovers_cents},
        "undertaking_global_turnovers_cents",
        min_items=1,
        max_items=MAX_UNDERTAKINGS,
        required=True,
    )
    hk_turnovers = _req_cents_list(
        {"hk_local_annual_turnovers_cents": hk_local_annual_turnovers_cents},
        "hk_local_annual_turnovers_cents",
        min_items=0,
        max_items=MAX_HK_TURNOVER_YEARS,
        required=False,
    )

    facts = load_fact_json(FACT_FILE)
    fcr_ceiling_cents = int(facts["sch1_s5_fcr_combined_global_turnover_ceiling_cents"])
    scr_ceiling_cents = int(facts["sch1_s6_scr_global_turnover_ceiling_cents"])
    s93_rate_num = int(facts["s93_annual_hk_local_turnover_rate_numerator"])
    s93_rate_den = int(facts["s93_annual_hk_local_turnover_rate_denominator"])
    s93_max_years = int(facts["s93_max_infringement_financial_years"])

    in_force = d >= COMMENCEMENT_DATE
    combined_global_turnover_cents = sum(global_turnovers)
    subject_global_turnover_cents = global_turnovers[0]
    is_sacc = checked_sacc != "none"

    fcr_turnover_within_200m = combined_global_turnover_cents <= fcr_ceiling_cents
    fcr_sacc_disqualified = is_sacc
    fcr_excluded_by_sch1_s5 = in_force and fcr_turnover_within_200m and (not is_sacc)

    scr_turnover_within_40m = subject_global_turnover_cents <= scr_ceiling_cents
    scr_excluded_by_sch1_s6 = in_force and scr_turnover_within_40m

    infringement_years_count = len(hk_turnovers)
    if infringement_years_count <= s93_max_years:
        s93_selected_hk_turnovers_cents = list(hk_turnovers)
    else:
        s93_selected_hk_turnovers_cents = sorted(hk_turnovers, reverse=True)[:s93_max_years]

    s93_max_penalty_per_selected_year_cents = [
        (yr * s93_rate_num) // s93_rate_den for yr in s93_selected_hk_turnovers_cents
    ]
    s93_raw_10pct_3yr_ceiling_cents = sum(s93_max_penalty_per_selected_year_cents)

    if not in_force:
        s93_max_pecuniary_penalty_cents = 0
    elif checked_rule == "first_conduct_rule" and fcr_excluded_by_sch1_s5:
        s93_max_pecuniary_penalty_cents = 0
    elif checked_rule == "second_conduct_rule" and scr_excluded_by_sch1_s6:
        s93_max_pecuniary_penalty_cents = 0
    elif checked_rule == "both" and fcr_excluded_by_sch1_s5 and scr_excluded_by_sch1_s6:
        s93_max_pecuniary_penalty_cents = 0
    else:
        s93_max_pecuniary_penalty_cents = s93_raw_10pct_3yr_ceiling_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "conduct_date": d.isoformat(),
        "in_force": in_force,
        "conduct_rules_in_force": in_force,
        "conduct_rule": checked_rule,
        "serious_anti_competitive_conduct": checked_sacc,
        "is_serious_anti_competitive_conduct": is_sacc,
        "undertaking_count": len(global_turnovers),
        "combined_global_turnover_cents": combined_global_turnover_cents,
        "subject_global_turnover_cents": subject_global_turnover_cents,
        "sch1_s5_fcr_ceiling_cents": fcr_ceiling_cents,
        "sch1_s6_scr_ceiling_cents": scr_ceiling_cents,
        "fcr_turnover_within_200m": fcr_turnover_within_200m,
        "fcr_sacc_disqualified": fcr_sacc_disqualified,
        "fcr_excluded_by_sch1_s5": fcr_excluded_by_sch1_s5,
        "scr_turnover_within_40m": scr_turnover_within_40m,
        "scr_excluded_by_sch1_s6": scr_excluded_by_sch1_s6,
        "infringement_years_count": infringement_years_count,
        "s93_selected_hk_turnovers_cents": s93_selected_hk_turnovers_cents,
        "s93_max_penalty_per_selected_year_cents": s93_max_penalty_per_selected_year_cents,
        "s93_raw_10pct_3yr_ceiling_cents": s93_raw_10pct_3yr_ceiling_cents,
        "s93_max_pecuniary_penalty_cents": s93_max_pecuniary_penalty_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=d.isoformat(),
        schedule_label="Cap. 619 Competition Ordinance turnover thresholds",
    )


def handle_hk_cap619_competition_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    raw_date = arguments.get("conduct_date")
    conduct_iso = (
        DEFAULT_CONDUCT_DATE
        if raw_date is None
        else req_iso_date(raw_date, "conduct_date").isoformat()
    )
    conduct_rule = req_enum(arguments, "conduct_rule", CONDUCT_RULES, default="both")
    sacc = req_enum(
        arguments,
        "serious_anti_competitive_conduct",
        SACC_TYPES,
        default="none",
    )
    global_turnovers = _req_cents_list(
        arguments,
        "undertaking_global_turnovers_cents",
        min_items=1,
        max_items=MAX_UNDERTAKINGS,
        required=True,
    )
    hk_turnovers = _req_cents_list(
        arguments,
        "hk_local_annual_turnovers_cents",
        min_items=0,
        max_items=MAX_HK_TURNOVER_YEARS,
        required=False,
    )
    return eval_cap619_competition(
        undertaking_global_turnovers_cents=global_turnovers,
        conduct_date=conduct_iso,
        conduct_rule=conduct_rule,
        serious_anti_competitive_conduct=sacc,
        hk_local_annual_turnovers_cents=hk_turnovers,
    )


HANDLERS = {"hk_cap619_competition_eval": handle_hk_cap619_competition_eval}
