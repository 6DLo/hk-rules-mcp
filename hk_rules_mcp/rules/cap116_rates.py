"""Cap. 116 Progressive Domestic Rates (5% / 8% / 12%) & Quarterly Rates Concession plugin."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

FACT_FILE = "facts/cap116_rates.json"
TENEMENT_TYPES = ("domestic", "non_domestic")
DOMESTIC_EXEMPTIONS = (
    "none",
    "public_rental_housing",
    "light_or_transitional_housing",
    "qualified_shared_dormitory",
)
BAND1_UPPER_CENTS = 55_000_000
BAND2_UPPER_CENTS = 80_000_000
LEAN_THEOREMS = (
    "HKRules.Rules.Cap116.ProgressiveRates.progressive_domestic_rates_monotone",
    "HKRules.Rules.Cap116.ProgressiveRates.progressive_domestic_ge_flat_5pct",
    "HKRules.Rules.Cap116.ProgressiveRates.progressive_band_handoffs_continuous_550k_800k",
    "HKRules.Rules.Cap116.ProgressiveRates.concession_clamped_and_gov_rent_isolated",
    "HKRules.Rules.Cap116.ProgressiveRates.pre_2025_or_exempt_domestic_uses_flat_5pct",
    "HKRules.Rules.Cap116.ProgressiveRates.post_2025_nonexempt_domestic_uses_progressive",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_property_rates_eval",
        "description": (
            "Deterministic Hong Kong Cap. 116 Rating Ordinance & Rating (Amendment) Ordinance 2024 "
            "quarterly property rates evaluator. Enforces the 1 January 2025 progressive domestic "
            "scale (5% first HK$550,000 / 8% next HK$250,000 / 12% excess above HK$800,000), flat 5% "
            "non-domestic and exempted domestic tenements, RVD FY 2024/25-2026/27 quarterly rates "
            "concession ceilings, and separate non-offsettable 3% Government rent."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tenement_type": {
                    "type": "string",
                    "enum": list(TENEMENT_TYPES),
                    "description": "Rateable tenement category under Cap. 116.",
                },
                "annual_rateable_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Annual Rateable Value (RV) assessed by RVD in exact HK cents.",
                },
                "quarter_start_date": {
                    "type": "string",
                    "description": "Evaluation date within the rating quarter in YYYY-MM-DD (e.g. '2026-04-01').",
                },
                "domestic_exemption_category": {
                    "type": "string",
                    "enum": list(DOMESTIC_EXEMPTIONS),
                    "description": "Optional Cap. 116 statutory domestic exemption keeping tenement on flat 5%.",
                },
                "include_government_rent_3pct": {
                    "type": "boolean",
                    "description": "If True, includes 3% quarterly Government rent (never offset by rates concessions).",
                },
            },
            "required": ["tenement_type", "annual_rateable_value_cents", "quarter_start_date"],
        },
    }
]


def _lookup_concession_ceiling_cents(q_iso: str, schedule: dict[str, Any]) -> int:
    q_key, _ = parse_ymd_key(q_iso)
    for row in schedule["quarterly_concessions"]:
        s_key, _ = parse_ymd_key(str(row["start_date"]))
        e_key, _ = parse_ymd_key(str(row["end_date"]))
        if s_key <= q_key <= e_key:
            return int(row["ceiling_cents"])
    return 0


def eval_property_rates(
    *,
    tenement_type: str,
    annual_rateable_value_cents: int,
    quarter_start_date: str,
    domestic_exemption_category: str = "none",
    include_government_rent_3pct: bool = False,
) -> dict[str, Any]:
    if tenement_type not in TENEMENT_TYPES:
        raise ValueError(f"Unsupported tenement_type: {tenement_type!r}")
    if domestic_exemption_category not in DOMESTIC_EXEMPTIONS:
        raise ValueError(f"Unsupported domestic_exemption_category: {domestic_exemption_category!r}")
    if annual_rateable_value_cents < 0:
        raise ValueError("annual_rateable_value_cents must be non-negative.")

    q_key, q_iso = parse_ymd_key(quarter_start_date)
    if q_key < 20240401:
        raise ValueError("Pinned Cap. 116 concession schedule requires quarter_start_date >= 2024-04-01.")

    schedule = load_fact_json(FACT_FILE)
    flat_annual_cents = (annual_rateable_value_cents * 5 + 50) // 100
    use_progressive = (
        tenement_type == "domestic"
        and domestic_exemption_category == "none"
        and q_key >= 20250101
    )

    if use_progressive:
        b1_rv = min(annual_rateable_value_cents, BAND1_UPPER_CENTS)
        b2_rv = min(max(0, annual_rateable_value_cents - BAND1_UPPER_CENTS), BAND2_UPPER_CENTS - BAND1_UPPER_CENTS)
        b3_rv = max(0, annual_rateable_value_cents - BAND2_UPPER_CENTS)
        gross_annual_rates_cents = (b1_rv * 5 + b2_rv * 8 + b3_rv * 12 + 50) // 100
        regime_applied = (
            "Cap. 116 Progressive Domestic Rating Scale (5% first HK$550k / 8% next HK$250k / 12% above HK$800k, "
            "effective >= 2025-01-01)"
        )
    elif tenement_type == "domestic" and domestic_exemption_category != "none":
        gross_annual_rates_cents = flat_annual_cents
        regime_applied = (
            f"Cap. 116 Exempted Domestic Tenement ({domestic_exemption_category}: flat 5% general rates)"
        )
    elif tenement_type == "domestic":
        gross_annual_rates_cents = flat_annual_cents
        regime_applied = "Cap. 116 Pre-2025-01-01 Flat 5% Domestic Rating Scale"
    else:
        gross_annual_rates_cents = flat_annual_cents
        regime_applied = "Cap. 116 Non-Domestic Tenement Flat 5% Rating Scale"

    gross_quarterly_rates_cents = (gross_annual_rates_cents + 2) // 4
    ceiling_cents = _lookup_concession_ceiling_cents(q_iso, schedule)
    concession_applied_cents = min(gross_quarterly_rates_cents, ceiling_cents)
    net_quarterly_rates_cents = gross_quarterly_rates_cents - concession_applied_cents

    if include_government_rent_3pct:
        annual_gov_rent_cents = (annual_rateable_value_cents * 3 + 50) // 100
        quarterly_government_rent_cents = (annual_gov_rent_cents + 2) // 4
    else:
        quarterly_government_rent_cents = 0

    total_quarterly_demand_cents = net_quarterly_rates_cents + quarterly_government_rent_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap116.rates.progressive_2025",
        # Every input path (scale choice, rounding, concession lookup and clamp, Government rent)
        # is modelled by `evalRates` in HKRules/Rules/Cap116/ProgressiveRates.lean and compared
        # by tests/suites/test_cap116_rates_lean_parity.py.
        "verification_tier": "tier3_lean4_proved",
        "quarter_start_date_used": q_iso,
        "regime_applied": regime_applied,
        "tenement_type": tenement_type,
        "domestic_exemption_category": domestic_exemption_category,
        "annual_rateable_value_cents": annual_rateable_value_cents,
        "gross_annual_rates_cents": gross_annual_rates_cents,
        "gross_annual_rates_hkd": format_hkd(gross_annual_rates_cents),
        "gross_quarterly_rates_cents": gross_quarterly_rates_cents,
        "quarterly_concession_ceiling_cents": ceiling_cents,
        "concession_applied_cents": concession_applied_cents,
        "net_quarterly_rates_cents": net_quarterly_rates_cents,
        "net_quarterly_rates_hkd": format_hkd(net_quarterly_rates_cents),
        "quarterly_government_rent_cents": quarterly_government_rent_cents,
        "total_quarterly_demand_cents": total_quarterly_demand_cents,
        "total_quarterly_demand_hkd": format_hkd(total_quarterly_demand_cents),
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if use_progressive and gross_annual_rates_cents > flat_annual_cents:
        delta_annual_hkd = (gross_annual_rates_cents - flat_annual_cents) // 100
        res["stale_weight_warning"] = (
            f"1 Jan 2025 Cap. 116 progressive domestic rates (8% / 12% above HK$550k / HK$800k RV) "
            f"added HK${delta_annual_hkd:,}/year over legacy flat 5% estimates."
        )
    return res


def handle_hk_property_rates_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    t_type = req_enum(arguments, "tenement_type", TENEMENT_TYPES)
    rv_cents = req_int(arguments, "annual_rateable_value_cents", min_val=0)
    q_date = req_iso_date(arguments.get("quarter_start_date"), "quarter_start_date").isoformat()
    ex_cat = req_enum(arguments, "domestic_exemption_category", DOMESTIC_EXEMPTIONS, default="none")
    inc_gov_rent = req_bool(arguments, "include_government_rent_3pct", default=False)
    res = eval_property_rates(
        tenement_type=t_type,
        annual_rateable_value_cents=rv_cents,
        quarter_start_date=q_date,
        domestic_exemption_category=ex_cat,
        include_government_rent_3pct=inc_gov_rent,
    )
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=res["quarter_start_date_used"],
        schedule_label="RVD rates concession schedule",
        note=(
            "No concession is pinned after that date, so this receipt applies a HK$0 concession, which may not be "
            "final: a later Budget may still announce a concession for the quarter. The progressive 5% / 8% / 12% "
            "rate bands themselves have no end date."
        ),
    )


HANDLERS = {"hk_property_rates_eval": handle_hk_property_rates_eval}
