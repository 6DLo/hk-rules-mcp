"""Clean-room HKEX Listing Eligibility Evaluator: MB LR 8.05, GEM LR 11.12A & Ch. 18C (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "securities"
FACT_FILE = "facts/hkex_listing_eligibility_18c.json"
RULE_ID = "hkex.listing_eligibility_18c"
VERIFICATION_TIER = "tier2_boundary_swept"

ROUTES = (
    "mb_profit",
    "mb_market_cap_revenue_cash_flow",
    "mb_market_cap_revenue",
    "gem_cash_flow",
    "gem_rd",
    "ch18c_commercial",
    "ch18c_pre_commercial",
)

BPS_SCALE = 10_000
MAX_AMOUNT_CENTS = 10**16
MAX_SIGNED_CENTS = 10**16

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_mb_lr805_profit_test_80m": "2022-01-01",
    "hkex_ch18c_specialist_tech_regime": "2023-03-31",
    "hkex_gem_lr1112a_rd_route": "2024-01-01",
    "hkex_ch18c_temp_modification_2024": "2024-09-01",
}

_CH18C_REQUIRED_RD_KEYS = (
    "rd_year1_cents",
    "opex_year1_cents",
    "rd_year2_cents",
    "opex_year2_cents",
    "rd_year3_cents",
    "opex_year3_cents",
)

_ALLOWED_KEYS = frozenset(
    {
        "route",
        "application_date",
        "market_cap_cents",
        "recent_year_revenue_cents",
        "prior_year_revenue_cents",
        "recent_year_profit_cents",
        "prior_2y_aggregate_profit_cents",
        "aggregate_operating_cash_flow_cents",
        "rd_year1_cents",
        "opex_year1_cents",
        "rd_year2_cents",
        "opex_year2_cents",
        "rd_year3_cents",
        "opex_year3_cents",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_listing_eligibility_eval",
        "description": (
            "Evaluates clean-room HKEX numerical listing eligibility gates using exact integer HKD cents "
            "and cross-multiplied basis-point ratios (0 floats): Main Board LR 8.05 (profit test routed at "
            "2022-01-01 between HK$50M and HK$80M, market cap/revenue/cash flow, HK$4B market cap/revenue), "
            "GEM LR 11.12A (cash flow and 2024-01-01 R&D alternative route with HK$100M 2y revenue + YoY growth), "
            "and Chapter 18C Specialist Technology (routed at 2023-03-31 and 2024-09-01 temporary HK$4B/HK$8B "
            "modification through 2027-08-31, with 3-year R&D ratio tests: >=2 of 3 years AND 3y aggregate)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "route": {
                    "type": "string",
                    "enum": list(ROUTES),
                    "description": "Listing eligibility route to evaluate.",
                },
                "application_date": {
                    "type": "string",
                    "description": (
                        "Listing application date in YYYY-MM-DD format (routes 2022-01-01 MB profit test, "
                        "2023-03-31 Ch. 18C launch, 2024-01-01 GEM R&D route, and 2024-09-01 Ch. 18C modification)."
                    ),
                },
                "market_cap_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Expected market capitalisation at listing in integer HKD cents.",
                },
                "recent_year_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Most recent audited financial year revenue in integer HKD cents.",
                },
                "prior_year_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Immediately preceding financial year revenue in integer HKD cents (used by gem_rd).",
                },
                "recent_year_profit_cents": {
                    "type": "integer",
                    "minimum": -MAX_SIGNED_CENTS,
                    "maximum": MAX_SIGNED_CENTS,
                    "default": 0,
                    "description": "Most recent financial year profit (or negative loss) in integer HKD cents.",
                },
                "prior_2y_aggregate_profit_cents": {
                    "type": "integer",
                    "minimum": -MAX_SIGNED_CENTS,
                    "maximum": MAX_SIGNED_CENTS,
                    "default": 0,
                    "description": "Aggregate profit (or negative loss) of the two preceding financial years in integer HKD cents.",
                },
                "aggregate_operating_cash_flow_cents": {
                    "type": "integer",
                    "minimum": -MAX_SIGNED_CENTS,
                    "maximum": MAX_SIGNED_CENTS,
                    "default": 0,
                    "description": "Aggregate operating cash flow in integer HKD cents (3-year for Main Board, 2-year for GEM).",
                },
                "rd_year1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "R&D expenditure in the most recent financial year (Y-1) in integer HKD cents.",
                },
                "opex_year1_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Total operating expenditure in the most recent financial year (Y-1) in integer HKD cents.",
                },
                "rd_year2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "R&D expenditure in the second most recent financial year (Y-2) in integer HKD cents.",
                },
                "opex_year2_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Total operating expenditure in the second most recent financial year (Y-2) in integer HKD cents.",
                },
                "rd_year3_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "R&D expenditure in the third most recent financial year (Y-3) in integer HKD cents (required for active Ch. 18C).",
                },
                "opex_year3_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Total operating expenditure in the third most recent financial year (Y-3) in integer HKD cents (required for active Ch. 18C).",
                },
            },
            "required": [
                "route",
                "application_date",
                "market_cap_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def _ratio_bps_floor(numerator: int, denominator: int) -> int | None:
    if denominator == 0:
        return None
    return (numerator * BPS_SCALE) // denominator


def _meets_ratio_bps(numerator: int, denominator: int, min_bps: int) -> bool:
    return denominator > 0 and (numerator * BPS_SCALE) >= (denominator * min_bps)


def handle_hk_hkex_listing_eligibility_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    params = load_fact_json(FACT_FILE)
    cutoffs = params["cutoffs"]
    mb_cfg = params["main_board_lr_8_05"]
    gem_cfg = params["gem_lr_11_12a"]
    c18_cfg = params["chapter_18c"]

    route = req_enum(arguments, "route", ROUTES)
    if "application_date" not in arguments:
        raise ValueError("Field 'application_date' is required.")
    raw_app_date = arguments["application_date"]
    app_date = req_iso_date(raw_app_date, "application_date").isoformat()
    if raw_app_date != app_date:
        raise ValueError("application_date must use YYYY-MM-DD.")

    market_cap = req_int(arguments, "market_cap_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    revenue = req_int(arguments, "recent_year_revenue_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    prior_rev = req_int(arguments, "prior_year_revenue_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    recent_profit = req_int(
        arguments, "recent_year_profit_cents", default=0, min_val=-MAX_SIGNED_CENTS, max_val=MAX_SIGNED_CENTS
    )
    prior_2y_profit = req_int(
        arguments,
        "prior_2y_aggregate_profit_cents",
        default=0,
        min_val=-MAX_SIGNED_CENTS,
        max_val=MAX_SIGNED_CENTS,
    )
    agg_ocf = req_int(
        arguments,
        "aggregate_operating_cash_flow_cents",
        default=0,
        min_val=-MAX_SIGNED_CENTS,
        max_val=MAX_SIGNED_CENTS,
    )
    rd_y1 = req_int(arguments, "rd_year1_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    opex_y1 = req_int(arguments, "opex_year1_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    rd_y2 = req_int(arguments, "rd_year2_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    opex_y2 = req_int(arguments, "opex_year2_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    rd_y3 = req_int(arguments, "rd_year3_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    opex_y3 = req_int(arguments, "opex_year3_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)

    if rd_y1 > opex_y1:
        raise ValueError("rd_year1_cents cannot exceed opex_year1_cents.")
    if rd_y2 > opex_y2:
        raise ValueError("rd_year2_cents cannot exceed opex_year2_cents.")
    if rd_y3 > opex_y3:
        raise ValueError("rd_year3_cents cannot exceed opex_year3_cents.")

    warnings: list[str] = []
    checks: dict[str, bool] = {}
    thresholds: dict[str, int] = {}
    metrics: dict[str, int | None] = {}
    rd_yearly_gate: dict[str, Any] | None = None
    route_available = True
    route_mismatch = False
    apply_coverage_guard = False

    if route == "mb_profit":
        mb_cutoff = str(cutoffs["mb_profit_test_80m_effective_date"])
        if app_date >= mb_cutoff:
            regime = "mb_profit_2022_80m"
            t = mb_cfg["profit_test_from_2022_01_01"]
        else:
            regime = "mb_profit_pre_2022_50m"
            t = mb_cfg["profit_test_pre_2022_01_01"]
            warnings.append(
                f"Application date {app_date} precedes {mb_cutoff}: legacy HK$50M Main Board profit test applied."
            )
        min_3y = int(t["min_3y_aggregate_profit_cents"])
        min_recent = int(t["min_recent_year_profit_cents"])
        min_prior = int(t["min_prior_2y_aggregate_profit_cents"])
        min_mc = int(t["min_market_cap_cents"])
        total_3y = recent_profit + prior_2y_profit
        checks = {
            "meets_recent_profit": recent_profit >= min_recent,
            "meets_prior_2y_profit": prior_2y_profit >= min_prior,
            "meets_aggregate_3y_profit": total_3y >= min_3y,
            "meets_market_cap": market_cap >= min_mc,
        }
        thresholds = {
            "min_recent_year_profit_cents": min_recent,
            "min_prior_2y_aggregate_profit_cents": min_prior,
            "min_3y_aggregate_profit_cents": min_3y,
            "min_market_cap_cents": min_mc,
        }
        metrics = {
            "aggregate_3y_profit_cents": total_3y,
        }
        eligible = all(checks.values())
        rule_ref = "HKEX MB LR 8.05(1)"

    elif route == "mb_market_cap_revenue_cash_flow":
        regime = "mb_mc_rev_cf"
        t = mb_cfg["market_cap_revenue_cash_flow"]
        min_mc = int(t["min_market_cap_cents"])
        min_rev = int(t["min_recent_year_revenue_cents"])
        min_ocf = int(t["min_3y_aggregate_ocf_cents"])
        checks = {
            "meets_market_cap": market_cap >= min_mc,
            "meets_revenue": revenue >= min_rev,
            "meets_aggregate_ocf": agg_ocf >= min_ocf,
        }
        thresholds = {
            "min_market_cap_cents": min_mc,
            "min_recent_year_revenue_cents": min_rev,
            "min_3y_aggregate_ocf_cents": min_ocf,
        }
        eligible = all(checks.values())
        rule_ref = "HKEX MB LR 8.05(2)"

    elif route == "mb_market_cap_revenue":
        regime = "mb_mc_rev"
        t = mb_cfg["market_cap_revenue"]
        min_mc = int(t["min_market_cap_cents"])
        min_rev = int(t["min_recent_year_revenue_cents"])
        checks = {
            "meets_market_cap": market_cap >= min_mc,
            "meets_revenue": revenue >= min_rev,
        }
        thresholds = {
            "min_market_cap_cents": min_mc,
            "min_recent_year_revenue_cents": min_rev,
        }
        eligible = all(checks.values())
        rule_ref = "HKEX MB LR 8.05(3)"

    elif route == "gem_cash_flow":
        regime = "gem_cash_flow"
        t = gem_cfg["cash_flow_route"]
        min_ocf = int(t["min_2y_aggregate_ocf_cents"])
        min_mc = int(t["min_market_cap_cents"])
        checks = {
            "meets_aggregate_ocf": agg_ocf >= min_ocf,
            "meets_market_cap": market_cap >= min_mc,
        }
        thresholds = {
            "min_2y_aggregate_ocf_cents": min_ocf,
            "min_market_cap_cents": min_mc,
        }
        eligible = all(checks.values())
        rule_ref = "HKEX GEM LR 11.12A"

    elif route == "gem_rd":
        gem_rd_cutoff = str(cutoffs["gem_rd_route_effective_date"])
        rule_ref = "HKEX GEM LR 11.12A(4)"
        if app_date < gem_rd_cutoff:
            regime = "gem_rd_unavailable_pre_2024"
            route_available = False
            eligible = False
            warnings.append(
                f"GEM R&D alternative listing route took effect on {gem_rd_cutoff} and is unavailable on {app_date}."
            )
        else:
            regime = "gem_rd_2024"
            t = gem_cfg["rd_route_from_2024_01_01"]
            min_agg_rev = int(t["min_2y_aggregate_revenue_cents"])
            min_agg_rd = int(t["min_2y_aggregate_rd_cents"])
            min_ratio_bps = int(t["min_rd_ratio_bps_each_year"])
            min_mc = int(t["min_market_cap_cents"])
            agg_2y_rev = revenue + prior_rev
            agg_2y_rd = rd_y1 + rd_y2
            checks = {
                "meets_aggregate_2y_revenue": agg_2y_rev >= min_agg_rev,
                "meets_yoy_revenue_growth": revenue > prior_rev,
                "meets_aggregate_2y_rd": agg_2y_rd >= min_agg_rd,
                "meets_rd_ratio_year1": _meets_ratio_bps(rd_y1, opex_y1, min_ratio_bps),
                "meets_rd_ratio_year2": _meets_ratio_bps(rd_y2, opex_y2, min_ratio_bps),
                "meets_market_cap": market_cap >= min_mc,
            }
            thresholds = {
                "min_2y_aggregate_revenue_cents": min_agg_rev,
                "min_2y_aggregate_rd_cents": min_agg_rd,
                "min_rd_ratio_bps_each_year": min_ratio_bps,
                "min_market_cap_cents": min_mc,
            }
            metrics = {
                "aggregate_2y_revenue_cents": agg_2y_rev,
                "prior_year_revenue_cents": prior_rev,
                "aggregate_2y_rd_cents": agg_2y_rd,
                "rd_ratio_year1_bps_floor": _ratio_bps_floor(rd_y1, opex_y1),
                "rd_ratio_year2_bps_floor": _ratio_bps_floor(rd_y2, opex_y2),
            }
            eligible = all(checks.values())

    else:
        c18_start = str(cutoffs["ch18c_effective_date"])
        c18_mod = str(cutoffs["ch18c_temp_mod_effective_date"])
        rule_ref = "HKEX MB Ch. 18C"
        if app_date < c18_start:
            regime = "ch18c_unavailable_pre_2023_03_31"
            route_available = False
            eligible = False
            warnings.append(
                f"Chapter 18C took effect on {c18_start} and is unavailable on {app_date}."
            )
        else:
            missing_rd = [k for k in _CH18C_REQUIRED_RD_KEYS if k not in arguments]
            if missing_rd:
                raise ValueError(
                    f"Active Chapter 18C evaluation requires all 3 financial years of R&D and opex inputs; missing: {', '.join(missing_rd)}."
                )
            apply_coverage_guard = True
            if app_date < c18_mod:
                regime = "ch18c_2023_original"
                mc_cfg = c18_cfg["pre_2024_09_01"]
            else:
                regime = "ch18c_2024_temp_modification"
                mc_cfg = c18_cfg["from_2024_09_01_temp_mod"]

            min_years_req = int(c18_cfg["rd_ratio_min_years_met_out_of_3"])

            if route == "ch18c_commercial":
                min_mc = int(mc_cfg["commercial_min_market_cap_cents"])
                min_rev = int(c18_cfg["commercial_min_recent_year_revenue_cents"])
                min_ratio_bps = int(c18_cfg["commercial_min_rd_ratio_bps"])
            else:
                min_mc = int(mc_cfg["pre_commercial_min_market_cap_cents"])
                comm_cap = int(c18_cfg["pre_commercial_max_recent_year_revenue_exclusive_cents"])
                rev_cutoff = int(c18_cfg["pre_commercial_high_revenue_cutoff_cents"])
                min_rev = 0
                if revenue >= comm_cap:
                    route_mismatch = True
                    warnings.append(
                        f"Recent-year revenue meets or exceeds HK$250M ({comm_cap} cents): applicant qualifies as a "
                        "Ch. 18C Commercial Company ('ch18c_commercial'), not Pre-Commercial."
                    )
                if revenue >= rev_cutoff:
                    min_ratio_bps = int(c18_cfg["pre_commercial_rd_ratio_bps_high_revenue"])
                else:
                    min_ratio_bps = int(c18_cfg["pre_commercial_rd_ratio_bps_low_revenue"])

            y1_ok = _meets_ratio_bps(rd_y1, opex_y1, min_ratio_bps)
            y2_ok = _meets_ratio_bps(rd_y2, opex_y2, min_ratio_bps)
            y3_ok = _meets_ratio_bps(rd_y3, opex_y3, min_ratio_bps)
            years_met = int(y1_ok) + int(y2_ok) + int(y3_ok)
            agg_3y_rd = rd_y1 + rd_y2 + rd_y3
            agg_3y_opex = opex_y1 + opex_y2 + opex_y3
            meets_2_of_3 = years_met >= min_years_req
            meets_agg_3y = _meets_ratio_bps(agg_3y_rd, agg_3y_opex, min_ratio_bps)

            rd_yearly_gate = {
                "year1_met": y1_ok,
                "year2_met": y2_ok,
                "year3_met": y3_ok,
                "years_met": years_met,
                "min_years_required": min_years_req,
                "aggregate_3y_met": meets_agg_3y,
            }
            metrics = {
                "aggregate_3y_rd_cents": agg_3y_rd,
                "aggregate_3y_opex_cents": agg_3y_opex,
                "rd_ratio_year1_bps_floor": _ratio_bps_floor(rd_y1, opex_y1),
                "rd_ratio_year2_bps_floor": _ratio_bps_floor(rd_y2, opex_y2),
                "rd_ratio_year3_bps_floor": _ratio_bps_floor(rd_y3, opex_y3),
                "rd_ratio_3y_aggregate_bps_floor": _ratio_bps_floor(agg_3y_rd, agg_3y_opex),
                "rd_ratio_years_met": years_met,
            }

            if route == "ch18c_commercial":
                checks = {
                    "meets_market_cap": market_cap >= min_mc,
                    "meets_revenue": revenue >= min_rev,
                    "meets_rd_ratio_min_2_of_3_years": meets_2_of_3,
                    "meets_rd_ratio_3y_aggregate": meets_agg_3y,
                }
                thresholds = {
                    "min_market_cap_cents": min_mc,
                    "min_recent_year_revenue_cents": min_rev,
                    "required_rd_ratio_bps": min_ratio_bps,
                    "min_rd_years_met_out_of_3": min_years_req,
                }
            else:
                comm_cap = int(c18_cfg["pre_commercial_max_recent_year_revenue_exclusive_cents"])
                rev_cutoff = int(c18_cfg["pre_commercial_high_revenue_cutoff_cents"])
                checks = {
                    "meets_market_cap": market_cap >= min_mc,
                    "below_commercial_revenue_cap": not route_mismatch,
                    "meets_rd_ratio_min_2_of_3_years": meets_2_of_3,
                    "meets_rd_ratio_3y_aggregate": meets_agg_3y,
                }
                thresholds = {
                    "min_market_cap_cents": min_mc,
                    "commercial_revenue_cutoff_cents": comm_cap,
                    "high_revenue_tier_cutoff_cents": rev_cutoff,
                    "required_rd_ratio_bps": min_ratio_bps,
                    "min_rd_years_met_out_of_3": min_years_req,
                }
            eligible = all(checks.values())

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "rule_ref": rule_ref,
        "verification_tier": VERIFICATION_TIER,
        "route": route,
        "regime": regime,
        "application_date": app_date,
        "route_available": route_available,
        "eligible": eligible,
        "market_cap_cents": market_cap,
        "recent_year_revenue_cents": revenue,
        "checks": checks,
        "thresholds": thresholds,
        "metrics": metrics,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if route_mismatch:
        res["route_mismatch"] = True
    if rd_yearly_gate is not None:
        res["rd_yearly_gate"] = rd_yearly_gate
    if warnings:
        res["stale_weight_warning"] = " | ".join(warnings)
    if apply_coverage_guard:
        return apply_schedule_coverage_guard(
            res,
            fact_file=FACT_FILE,
            governing_date=app_date,
            schedule_label="HKEX Chapter 18C temporary modification parameters",
        )
    return res


HANDLERS = {"hk_hkex_listing_eligibility_eval": handle_hk_hkex_listing_eligibility_eval}
