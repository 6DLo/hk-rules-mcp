"""Clean-room HKEX MB LR 10.06/10.07/13.36 Equity Mandates, 2024 Treasury Shares & IPO Lock-Up Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/hkex_equity_mandates_treasury_2024.json"
RULE_ID = "hkex.equity_mandates_treasury_2024"
VERIFICATION_TIER = "tier3_lean4_proved"

ACTION_TYPES = ("repurchase", "general_issue", "treasury_resale")

MAX_SHARES = 10**15
MAX_PRICE_CENTS = 10**12
MAX_DAYS = 100_000
MAX_MONTHS = 1_200
MAX_BPS = 10_000

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Securities.EquityMandatesTreasury.mandate_limit_cross_mult_iff",
    "HKRules.Rules.Securities.EquityMandatesTreasury.mandate_base_excl_treasury_monotone",
    "HKRules.Rules.Securities.EquityMandatesTreasury.pre_reform_mandatory_cancellation_and_no_treasury_resale",
    "HKRules.Rules.Securities.EquityMandatesTreasury.post_reform_treasury_regime_active",
    "HKRules.Rules.Securities.EquityMandatesTreasury.repurchase_105pct_price_strict_lt_sound",
    "HKRules.Rules.Securities.EquityMandatesTreasury.issue_or_resale_20pct_discount_strict_gt_sound",
    "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_30d_blocks_without_carveout",
    "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_10_06_3_b_ignores_auto_carveout",
    "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_day31_clears",
    "HKRules.Rules.Securities.EquityMandatesTreasury.moratorium_carveout_clears",
    "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_first_6m_bans_any_disposal",
    "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_months_6_to_11_requires_control_retention",
    "HKRules.Rules.Securities.EquityMandatesTreasury.lockup_after_12m_always_ok",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_treasury_shares_regime": "2024-06-11",
}

_ALLOWED_KEYS = frozenset(
    {
        "action_date",
        "action_type",
        "issued_shares",
        "treasury_shares",
        "action_shares",
        "prior_mandate_used_shares",
        "price_cents",
        "five_day_avg_close_cents",
        "agreement_date_close_cents",
        "days_since_last_repurchase",
        "days_since_last_treasury_resale",
        "moratorium_carveout",
        "controlling_shareholder_ipo_action",
        "months_since_listing",
        "disposal_shares",
        "post_disposal_voting_bps",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_equity_mandates_eval",
        "description": (
            "Evaluates HKEX Main Board Listing Rules 10.06, 10.07, and 13.36 plus the "
            "2024-06-11 treasury shares regime using exact integer cross-multiplication "
            "(zero floats): pre- vs. post-2024-06-11 repurchase treatment, 10% buy-back "
            "mandate, 20% general issue/treasury-resale mandate (ex-treasury base), "
            "strict < 105% 5-day average repurchase price cap (10.06(2)(a)), strict < 20% "
            "placing/resale discount cap (13.36(5)/(5A) — prior trading day close for "
            "on-market treasury resale), 30-day post-repurchase (10.06(3)(a), automatic "
            "carve-outs apply) and post-resale on-Exchange repurchase (10.06(3)(b), "
            "prior Exchange approval required) moratoriums, and controlling shareholder "
            "IPO lock-up (10.07: 6m full disposal ban + 6m >= 30% control retention)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "action_date": {
                    "type": "string",
                    "description": "Proposed action date in strict YYYY-MM-DD format (no surrounding whitespace).",
                },
                "action_type": {
                    "type": "string",
                    "enum": list(ACTION_TYPES),
                    "description": "Equity action: 'repurchase', 'general_issue', or 'treasury_resale' (>= 2024-06-11).",
                },
                "issued_shares": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARES,
                    "description": "Total issued shares at mandate resolution date inclusive of treasury shares.",
                },
                "treasury_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Treasury shares held at mandate date (excluded from base; must be 0 before 2024-06-11).",
                },
                "action_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Shares to repurchase, issue, or resell in this action.",
                },
                "prior_mandate_used_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Shares already consumed under the applicable mandate pool.",
                },
                "price_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRICE_CENTS,
                    "description": "Proposed repurchase, placing, or resale price in integer HKD cents.",
                },
                "five_day_avg_close_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_PRICE_CENTS,
                    "description": "5-trading-day average closing price in integer HKD cents.",
                },
                "agreement_date_close_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRICE_CENTS,
                    "default": 0,
                    "description": (
                        "Agreement-date closing price for general_issue (13.36(5)), or "
                        "closing price on the trading day immediately prior to resale for "
                        "on-market treasury_resale (13.36(5A)), in integer HKD cents (0 to "
                        "use 5-day average only)."
                    ),
                },
                "days_since_last_repurchase": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DAYS,
                    "default": MAX_DAYS,
                    "description": "Calendar days since last repurchase (<= 30 triggers 10.06(3)(a) moratorium).",
                },
                "days_since_last_treasury_resale": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DAYS,
                    "default": MAX_DAYS,
                    "description": "Calendar days since last on-market treasury resale (<= 30 triggers post-2024 10.06(3)(b) moratorium).",
                },
                "moratorium_carveout": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True when an automatic MB LR 10.06(3)(a) carve-out applies "
                        "(capitalisation issue, Ch. 17 share scheme, or pre-existing "
                        "warrants/options/convertibles). Does NOT clear 10.06(3)(b) "
                        "post-resale on-Exchange repurchases, which require prior Exchange approval."
                    ),
                },
                "controlling_shareholder_ipo_action": {
                    "type": "boolean",
                    "default": False,
                    "description": "True to evaluate controlling shareholder disposal under MB LR 10.07 IPO lock-up.",
                },
                "months_since_listing": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS,
                    "default": MAX_MONTHS,
                    "description": "Completed months elapsed since dealings commenced on HKEX (for MB LR 10.07).",
                },
                "disposal_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Shares proposed to be disposed of by controlling shareholder (MB LR 10.07).",
                },
                "post_disposal_voting_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_BPS,
                    "default": MAX_BPS,
                    "description": "Controlling shareholder voting power in basis points after disposal (MB LR 10.07(1)(b)).",
                },
            },
            "required": [
                "action_date",
                "action_type",
                "issued_shares",
                "action_shares",
                "price_cents",
                "five_day_avg_close_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def handle_hk_hkex_equity_mandates_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    params = load_fact_json(FACT_FILE)
    rule_ref = str(params["rule_ref"])
    treasury_cutoff = str(params["treasury_shares_effective_date"])
    bps_scale = int(params["bps_scale"])
    buyback_bps = int(params["buyback_mandate_bps"])
    issue_bps = int(params["general_issue_mandate_bps"])
    repurchase_cap_bps = int(params["repurchase_price_cap_bps"])
    discount_cap_bps = int(params["placing_discount_cap_bps"])
    moratorium_days = int(params["moratorium_days"])
    lockup_full_months = int(params["lockup_full_ban_months"])
    lockup_total_months = int(params["lockup_control_total_months"])
    ctrl_bps = int(params["controlling_shareholder_bps"])

    if "action_date" not in arguments:
        raise ValueError("Field 'action_date' is required.")
    raw_action_date = arguments["action_date"]
    if not isinstance(raw_action_date, str) or raw_action_date != raw_action_date.strip():
        raise ValueError("action_date must use YYYY-MM-DD with no surrounding whitespace.")
    action_date = req_iso_date(raw_action_date, "action_date").isoformat()
    if raw_action_date != action_date:
        raise ValueError("action_date must use YYYY-MM-DD.")

    action_type = req_enum(arguments, "action_type", ACTION_TYPES)
    issued_shares = req_int(arguments, "issued_shares", min_val=1, max_val=MAX_SHARES)
    treasury_shares = req_int(arguments, "treasury_shares", default=0, min_val=0, max_val=MAX_SHARES)
    if treasury_shares >= issued_shares:
        raise ValueError("treasury_shares must be strictly less than issued_shares.")

    action_shares = req_int(arguments, "action_shares", min_val=0, max_val=MAX_SHARES)
    prior_used = req_int(arguments, "prior_mandate_used_shares", default=0, min_val=0, max_val=MAX_SHARES)
    price_cents = req_int(arguments, "price_cents", min_val=0, max_val=MAX_PRICE_CENTS)
    five_day_avg = req_int(arguments, "five_day_avg_close_cents", min_val=1, max_val=MAX_PRICE_CENTS)
    agreement_close = req_int(arguments, "agreement_date_close_cents", default=0, min_val=0, max_val=MAX_PRICE_CENTS)
    days_since_repurchase = req_int(arguments, "days_since_last_repurchase", default=MAX_DAYS, min_val=0, max_val=MAX_DAYS)
    days_since_resale = req_int(arguments, "days_since_last_treasury_resale", default=MAX_DAYS, min_val=0, max_val=MAX_DAYS)
    moratorium_carveout = req_bool(arguments, "moratorium_carveout", default=False)
    ipo_lockup_action = req_bool(arguments, "controlling_shareholder_ipo_action", default=False)
    months_since_listing = req_int(arguments, "months_since_listing", default=MAX_MONTHS, min_val=0, max_val=MAX_MONTHS)
    disposal_shares = req_int(arguments, "disposal_shares", default=0, min_val=0, max_val=MAX_SHARES)
    post_disposal_bps = req_int(arguments, "post_disposal_voting_bps", default=bps_scale, min_val=0, max_val=bps_scale)

    treasury_regime_active = action_date >= treasury_cutoff
    if not treasury_regime_active:
        if action_type == "treasury_resale":
            raise ValueError(
                f"treasury_resale is unavailable before {treasury_cutoff} (HKEX treasury shares regime effective date)."
            )
        if treasury_shares > 0:
            raise ValueError(
                f"treasury_shares must be 0 before {treasury_cutoff} (mandatory cancellation regime)."
            )

    repurchase_treatment = (
        "treasury_or_cancel_permitted" if treasury_regime_active else "mandatory_cancellation"
    )
    mandate_base = issued_shares - treasury_shares

    if action_type == "repurchase":
        mandate_cap_bps = buyback_bps
        benchmark_price_cents = five_day_avg
        benchmark_price_basis = "5d_avg_close"
        price_cap_ok = price_cents * bps_scale < repurchase_cap_bps * benchmark_price_cents
        discount_bps_floor = 0
        raw_moratorium = treasury_regime_active and (days_since_resale <= moratorium_days)
        moratorium_rule = "mb_lr_10_06_3_b" if raw_moratorium else "none"
    else:
        mandate_cap_bps = issue_bps
        benchmark_price_cents = max(five_day_avg, agreement_close)
        benchmark_price_basis = (
            "max(5d_avg_close, prior_trading_day_close)"
            if action_type == "treasury_resale"
            else "max(5d_avg_close, agreement_date_close)"
        )
        min_price_factor_bps = bps_scale - discount_cap_bps
        price_cap_ok = price_cents * bps_scale > min_price_factor_bps * benchmark_price_cents
        if price_cents >= benchmark_price_cents:
            discount_bps_floor = 0
        else:
            discount_bps_floor = ((benchmark_price_cents - price_cents) * bps_scale) // benchmark_price_cents
        raw_moratorium = days_since_repurchase <= moratorium_days
        moratorium_rule = "mb_lr_10_06_3_a" if raw_moratorium else "none"

    mandate_limit_shares = (mandate_base * mandate_cap_bps) // bps_scale
    total_mandate_used = prior_used + action_shares
    within_mandate = total_mandate_used <= mandate_limit_shares

    # Automatic carve-outs apply solely to MB LR 10.06(3)(a), not 10.06(3)(b) post-resale on-Exchange repurchases.
    moratorium_triggered = raw_moratorium if action_type == "repurchase" else (raw_moratorium and not moratorium_carveout)

    if not ipo_lockup_action:
        lockup_phase = "not_applicable"
        lockup_ok = True
    elif months_since_listing < lockup_full_months:
        lockup_phase = "first_6m_full_ban"
        lockup_ok = disposal_shares == 0
    elif months_since_listing < lockup_total_months:
        lockup_phase = "next_6m_control_retention"
        lockup_ok = (disposal_shares == 0) or (post_disposal_bps >= ctrl_bps)
    else:
        lockup_phase = "expired"
        lockup_ok = True

    is_compliant = within_mandate and price_cap_ok and (not moratorium_triggered) and lockup_ok

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "rule_ref": rule_ref,
        "verification_tier": VERIFICATION_TIER,
        "action_date": action_date,
        "action_type": action_type,
        "treasury_shares_regime_active": treasury_regime_active,
        "repurchase_treatment": repurchase_treatment,
        "issued_shares": issued_shares,
        "treasury_shares": treasury_shares,
        "mandate_base_shares": mandate_base,
        "mandate_cap_bps": mandate_cap_bps,
        "mandate_limit_shares": mandate_limit_shares,
        "prior_mandate_used_shares": prior_used,
        "action_shares": action_shares,
        "total_mandate_used_shares": total_mandate_used,
        "within_mandate": within_mandate,
        "price_cents": price_cents,
        "benchmark_price_cents": benchmark_price_cents,
        "benchmark_price_basis": benchmark_price_basis,
        "discount_bps_floor": discount_bps_floor,
        "price_cap_ok": price_cap_ok,
        "moratorium_rule": moratorium_rule,
        "moratorium_carveout": moratorium_carveout,
        "moratorium_triggered": moratorium_triggered,
        "controlling_shareholder_ipo_action": ipo_lockup_action,
        "months_since_listing": months_since_listing,
        "disposal_shares": disposal_shares,
        "post_disposal_voting_bps": post_disposal_bps,
        "lockup_phase": lockup_phase,
        "lockup_ok": lockup_ok,
        "is_compliant": is_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_hkex_equity_mandates_eval": handle_hk_hkex_equity_mandates_eval}
