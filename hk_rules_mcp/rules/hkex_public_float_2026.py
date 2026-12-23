"""Clean-room HKEX 1 Jan 2026 Ongoing Public Float Gates Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/hkex_public_float_2026.json"
RULE_ID = "hkex.ongoing_public_float_2026"
VERIFICATION_TIER = "tier3_lean4_proved"

BOARDS = ("main_board", "gem")
ISSUER_CATEGORIES = ("standard", "ah_prc")

MAX_SHARES = 10**15
MAX_MARKET_VALUE_CENTS = 10**16
MAX_TRADING_DAYS = 100_000
BPS_SCALE = 10_000

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_public_float_treasury_denominator_monotone",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_alt_threshold_precludes_significant_shortfall",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_ah_disjunctive_vs_standard_conjunctive",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_gem_cure_window_lt_main_board",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_no_auto_suspension_or_marker_2026",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_standard_safe_harbour_precludes_significant_shortfall",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_bespoke_prescribed_half_threshold_exact",
    "HKRules.Rules.HKEX.PublicFloat2026.hkex_ah_ordinary_vs_significant_shortfall_partition",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ongoing_public_float_regime": "2026-01-01",
}

_ALLOWED_KEYS = frozenset(
    {
        "evaluation_date",
        "board",
        "issuer_category",
        "issued_shares",
        "treasury_shares",
        "public_shares",
        "public_float_market_value_cents",
        "prescribed_bps",
        "trading_days_since_listing",
        "takeovers_offeror_undertaking",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_public_float_eval",
        "description": (
            "Evaluates HKEX 1 Jan 2026 ongoing public float requirements (MB LR 8.08(1), 13.32B-13.32G, "
            "19A.28B-19A.28G; GEM LR 11.23, 17.37B-17.37G, 25.21B-25.21G) using exact integer "
            "cross-multiplication (0 floats). Excludes treasury shares from the denominator, tests "
            "standard initial prescribed (25% or bespoke 15%-25%) vs >=125-trading-day HK$1B AND 10% "
            "Alternative Threshold, A+H >=125-trading-day HK$1B OR 5% disjunctive threshold, "
            ">=125-trading-day HK$500M + 5% safe harbour against Significant Public Float Shortfall, "
            "18m Main Board / 12m GEM delisting cure clocks, abolition of automatic trading suspension, "
            "and -PF special stock marker on significant shortfall."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "evaluation_date": {
                    "type": "string",
                    "description": "Evaluation date in YYYY-MM-DD format (must be on or after 2026-01-01).",
                },
                "board": {
                    "type": "string",
                    "enum": list(BOARDS),
                    "description": "Listing board: 'main_board' (18-month cure) or 'gem' (12-month cure).",
                },
                "issuer_category": {
                    "type": "string",
                    "enum": list(ISSUER_CATEGORIES),
                    "description": (
                        "'standard' (MB 13.32B / GEM 17.37B) or 'ah_prc' "
                        "(PRC / A+H issuers with other listed shares, MB 19A.28B / GEM 25.21B)."
                    ),
                },
                "issued_shares": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Total issued shares in the relevant class inclusive of treasury shares "
                        "(for 'ah_prc', combined H + A shares in the same class)."
                    ),
                },
                "treasury_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Treasury shares excluded from the denominator (must be < issued_shares).",
                },
                "public_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Shares held in public hands (for 'ah_prc', H shares in public hands; "
                        "must be <= issued_shares - treasury_shares)."
                    ),
                },
                "public_float_market_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MARKET_VALUE_CENTS,
                    "description": (
                        "Market value of public float shares in integer HKD cents "
                        "(for 'ah_prc', H-share public float market value)."
                    ),
                },
                "prescribed_bps": {
                    "type": "integer",
                    "minimum": 1500,
                    "maximum": 2500,
                    "default": 2500,
                    "description": (
                        "Initial prescribed public float percentage in basis points (1500..2500; default 2500). "
                        "Bespoke 15%-25% applies when expected market cap exceeded HK$10B at IPO."
                    ),
                },
                "trading_days_since_listing": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_TRADING_DAYS,
                    "default": 0,
                    "description": (
                        "Trading days elapsed since listing (default 0; >= 125 required for the "
                        "125-trading-day VWAP HK$1B market-value limbs under MB 13.32B/19A.28B and "
                        "the HK$500M + 5% standard Significant Shortfall safe harbour)."
                    ),
                },
                "takeovers_offeror_undertaking": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when a Takeovers Code offeror holds a public-float restoration undertaking.",
                },
            },
            "required": [
                "evaluation_date",
                "board",
                "issuer_category",
                "issued_shares",
                "public_shares",
                "public_float_market_value_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def handle_hk_hkex_public_float_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    params = load_fact_json(FACT_FILE)
    effective_date = str(params["effective_date"])
    std_cfg = params["standard_issuer"]
    ah_cfg = params["ah_prc_issuer"]
    rem_cfg = params["remediation"]

    if "evaluation_date" not in arguments:
        raise ValueError("Field 'evaluation_date' is required.")
    raw_eval_date = arguments["evaluation_date"]
    eval_date = req_iso_date(raw_eval_date, "evaluation_date").isoformat()
    if raw_eval_date != eval_date:
        raise ValueError("evaluation_date must use YYYY-MM-DD.")
    if eval_date < effective_date:
        raise ValueError(
            f"evaluation_date must be on or after {effective_date} (HKEX ongoing public float regime effective date)."
        )

    board = req_enum(arguments, "board", BOARDS)
    issuer_category = req_enum(arguments, "issuer_category", ISSUER_CATEGORIES)
    issued_shares = req_int(arguments, "issued_shares", min_val=1, max_val=MAX_SHARES)
    treasury_shares = req_int(arguments, "treasury_shares", default=0, min_val=0, max_val=MAX_SHARES)
    if treasury_shares >= issued_shares:
        raise ValueError("treasury_shares must be strictly less than issued_shares.")
    denominator = issued_shares - treasury_shares

    public_shares = req_int(arguments, "public_shares", min_val=0, max_val=MAX_SHARES)
    if public_shares > denominator:
        raise ValueError("public_shares cannot exceed issued_shares - treasury_shares.")

    mv_cents = req_int(
        arguments,
        "public_float_market_value_cents",
        min_val=0,
        max_val=MAX_MARKET_VALUE_CENTS,
    )
    prescribed_bps = req_int(
        arguments,
        "prescribed_bps",
        default=int(std_cfg["default_prescribed_bps"]),
        min_val=int(std_cfg["min_bespoke_prescribed_bps"]),
        max_val=int(std_cfg["max_bespoke_prescribed_bps"]),
    )
    trading_days = req_int(
        arguments,
        "trading_days_since_listing",
        default=0,
        min_val=0,
        max_val=MAX_TRADING_DAYS,
    )
    takeovers_undertaking = req_bool(arguments, "takeovers_offeror_undertaking", default=False)

    public_float_bps_floor = (public_shares * BPS_SCALE) // denominator
    exact_ratio_bps = (public_shares * BPS_SCALE) % denominator == 0

    alt_min_days = int(std_cfg["alt_min_trading_days"])
    alt_mv_min = int(std_cfg["alt_min_market_value_cents"])
    alt_bps_min = int(std_cfg["alt_min_share_bps"])
    sig_default_lt_bps = int(std_cfg["sig_shortfall_default_lt_bps"])
    bespoke_denom = int(std_cfg["sig_shortfall_bespoke_fraction_denom"])
    safe_min_days = int(std_cfg["sig_shortfall_safe_harbour_min_trading_days"])
    safe_min_mv = int(std_cfg["sig_shortfall_safe_harbour_min_mv_cents"])
    safe_min_bps = int(std_cfg["sig_shortfall_safe_harbour_min_bps"])

    ah_min_days = int(ah_cfg["alt_min_trading_days"])
    ah_mv_min = int(ah_cfg["alt_min_market_value_cents"])
    ah_bps_min = int(ah_cfg["min_class_share_bps"])
    ah_sig_mv_lt = int(ah_cfg["sig_shortfall_mv_lt_cents"])
    ah_sig_bps_lt = int(ah_cfg["sig_shortfall_class_bps_lt"])

    cure_window_for_board = (
        int(rem_cfg["delisting_cure_months_main_board"])
        if board == "main_board"
        else int(rem_cfg["delisting_cure_months_gem"])
    )

    if issuer_category == "standard":
        meets_initial_prescribed = public_shares * BPS_SCALE >= prescribed_bps * denominator
        meets_alt_threshold = (
            (trading_days >= alt_min_days)
            and (mv_cents >= alt_mv_min)
            and (public_shares * BPS_SCALE >= alt_bps_min * denominator)
        )
        meets_ah_mv = False
        meets_ah_pct = False
        is_compliant = meets_initial_prescribed or meets_alt_threshold

        if meets_initial_prescribed and meets_alt_threshold:
            compliance_path = "initial_prescribed_and_alternative"
        elif meets_initial_prescribed:
            compliance_path = "initial_prescribed"
        elif meets_alt_threshold:
            compliance_path = "alternative_threshold"
        else:
            compliance_path = "none"

        if is_compliant:
            sig_raw_trigger = False
            safe_harbour_eligible = False
            safe_harbour_applied = False
            significant_shortfall = False
            status = "compliant"
        else:
            if prescribed_bps < int(std_cfg["default_prescribed_bps"]):
                sig_raw_trigger = public_shares * BPS_SCALE * bespoke_denom < prescribed_bps * denominator
            else:
                sig_raw_trigger = public_shares * BPS_SCALE < sig_default_lt_bps * denominator
            safe_harbour_eligible = (
                trading_days >= safe_min_days
                and mv_cents >= safe_min_mv
                and public_shares * BPS_SCALE >= safe_min_bps * denominator
            )
            safe_harbour_applied = sig_raw_trigger and safe_harbour_eligible
            significant_shortfall = sig_raw_trigger and not safe_harbour_eligible
            status = "significant_shortfall" if significant_shortfall else "ordinary_shortfall"
    else:
        meets_initial_prescribed = False
        meets_alt_threshold = False
        meets_ah_mv = (trading_days >= ah_min_days) and (mv_cents >= ah_mv_min)
        meets_ah_pct = public_shares * BPS_SCALE >= ah_bps_min * denominator
        is_compliant = meets_ah_mv or meets_ah_pct

        if meets_ah_mv and meets_ah_pct:
            compliance_path = "ah_both"
        elif meets_ah_mv:
            compliance_path = "ah_market_value"
        elif meets_ah_pct:
            compliance_path = "ah_class_ratio"
        else:
            compliance_path = "none"

        if is_compliant:
            sig_raw_trigger = False
            safe_harbour_eligible = False
            safe_harbour_applied = False
            significant_shortfall = False
            status = "compliant"
        else:
            sig_raw_trigger = (mv_cents < ah_sig_mv_lt) and (public_shares * BPS_SCALE < ah_sig_bps_lt * denominator)
            safe_harbour_eligible = False
            safe_harbour_applied = False
            significant_shortfall = sig_raw_trigger
            status = "significant_shortfall" if significant_shortfall else "ordinary_shortfall"

    announcement_req = status != "compliant"
    monthly_return_req = status != "compliant"
    special_stock_marker = status == "significant_shortfall"
    delisting_cure_months = cure_window_for_board if status == "significant_shortfall" else 0

    warnings: list[str] = []
    if status == "ordinary_shortfall":
        warnings.append(
            "Effective 2026-01-01, ordinary public float shortfall triggers neither automatic trading suspension nor the -PF special stock marker."
        )
    elif status == "significant_shortfall":
        warnings.append(
            "Effective 2026-01-01, significant public float shortfall triggers no automatic trading suspension, "
            "but appends the -PF special stock marker (MB LR 13.32F/13.32G)."
        )
    if (
        issuer_category == "standard"
        and not is_compliant
        and trading_days < alt_min_days
        and mv_cents >= alt_mv_min
        and public_shares * BPS_SCALE >= alt_bps_min * denominator
    ):
        warnings.append(
            "The HK$1B + 10% Alternative Threshold uses a 125-trading-day VWAP and requires at least 125 trading days since listing."
        )
    if (
        issuer_category == "ah_prc"
        and not is_compliant
        and trading_days < ah_min_days
        and mv_cents >= ah_mv_min
    ):
        warnings.append(
            "The A+H HK$1B market-value limb uses a 125-trading-day VWAP and requires at least 125 trading days since listing."
        )
    if (
        issuer_category == "standard"
        and sig_raw_trigger
        and not safe_harbour_applied
        and trading_days < safe_min_days
        and mv_cents >= safe_min_mv
        and public_shares * BPS_SCALE >= safe_min_bps * denominator
    ):
        warnings.append(
            "The HK$500M + 5% Significant Shortfall safe harbour requires at least 125 trading days since listing."
        )
    if safe_harbour_applied:
        warnings.append(
            "Significant Public Float Shortfall averted by the >=125-trading-day, >=HK$500M and >=5% safe harbour."
        )
    if status != "compliant" and takeovers_undertaking:
        warnings.append(
            "Takeovers Code offeror restoration undertaking flagged: coordinate restoration announcement and timeline."
        )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "evaluation_date": eval_date,
        "board": board,
        "issuer_category": issuer_category,
        "issued_shares": issued_shares,
        "treasury_shares": treasury_shares,
        "denominator_excl_treasury": denominator,
        "public_shares": public_shares,
        "public_float_market_value_cents": mv_cents,
        "public_float_bps_floor": public_float_bps_floor,
        "exact_ratio_bps": exact_ratio_bps,
        "prescribed_bps": prescribed_bps,
        "trading_days_since_listing": trading_days,
        "meets_initial_prescribed": meets_initial_prescribed,
        "meets_alt_threshold": meets_alt_threshold,
        "meets_ah_market_value": meets_ah_mv,
        "meets_ah_class_ratio": meets_ah_pct,
        "compliance_path": compliance_path,
        "status": status,
        "is_compliant": is_compliant,
        "significant_shortfall_raw_trigger": sig_raw_trigger,
        "safe_harbour_applied": safe_harbour_applied,
        "significant_shortfall": significant_shortfall,
        "announcement_within_1_business_day": announcement_req,
        "monthly_return_required": monthly_return_req,
        "automatic_trading_suspension": False,
        "special_stock_marker": special_stock_marker,
        "delisting_cure_months": delisting_cure_months,
        "takeovers_offeror_undertaking": takeovers_undertaking,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if warnings:
        res["stale_weight_warning"] = " | ".join(warnings)
    return res


HANDLERS = {"hk_hkex_public_float_eval": handle_hk_hkex_public_float_eval}
