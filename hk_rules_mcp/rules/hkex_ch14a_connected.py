"""Clean-room HKEX Main Board Chapter 14A Connected Transactions De Minimis & Partial-Exemption Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/hkex_ch14a_connected.json"
RULE_ID = "hkex.mb_ch14a.connected_de_minimis"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch14AConnected.lr14a_76_profits_ratio_strictly_excluded_invariance",
    "HKRules.Rules.HKEX.Ch14AConnected.strict_lt_cross_mult_sound_no_bps_floor_false_pass",
    "HKRules.Rules.HKEX.Ch14AConnected.post_2024_06_11_treasury_and_new_issue_carveout_blocks_14a76",
    "HKRules.Rules.HKEX.Ch14AConnected.lr14a_76_1_c_3m_and_2_b_10m_consideration_cliffs",
    "HKRules.Rules.HKEX.Ch14AConnected.lr14a_101_subsidiary_relief_waives_shareholders_and_circular",
)

CONNECTED_LEVELS = ("issuer_level", "subsidiary_only")
SIGNED_PROFIT_BOUND = 10**15
BPS_SCALE = 10_000

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ch14a_treasury_shares_carveout": "2024-06-11",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_ch14a_connected_eval",
        "description": (
            "Evaluates HKEX Main Board Listing Rules Chapter 14A (rr. 14A.07, 14A.24(6), 14A.73, "
            "14A.76(1)-(2), 14A.101) connected transaction de minimis and partial-exemption gates "
            "using exact integer cross-multiplication (0 floats). Excludes the profits ratio under "
            "LR 14A.76, enforces strict '<' percentage (0.1%, 1%, 5%, 25%) and HK$3M / HK$10M "
            "consideration cliffs, routes post-2024-06-11 treasury-share carve-outs, and checks "
            "LR 14A.101 subsidiary-level board/INED relief."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "transaction_date": {
                    "type": "string",
                    "description": "Transaction agreement date YYYY-MM-DD (routes 2024-06-11 treasury-share carve-out).",
                },
                "connected_level": {
                    "type": "string",
                    "enum": list(CONNECTED_LEVELS),
                    "description": "Connected person relationship level: 'issuer_level' or 'subsidiary_only'.",
                },
                "is_normal_commercial_terms_or_better": {
                    "type": "boolean",
                    "description": "True when transaction is conducted on normal commercial terms or better.",
                },
                "is_continuing": {
                    "type": "boolean",
                    "default": False,
                    "description": "True for continuing connected transactions (gates annual review requirement when non-fully-exempt).",
                },
                "consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregate transaction consideration or highest annual cap in integer HKD cents (>= 0).",
                },
                "issuer_market_cap_5d_avg_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Issuer total market cap based on 5-business-day average closing price in integer HKD cents (>= 1).",
                },
                "subject_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total assets subject to the connected transaction in integer HKD cents (>= 0).",
                },
                "issuer_total_assets_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Listed issuer latest published total assets in integer HKD cents (>= 1).",
                },
                "subject_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Annual revenue attributable to subject assets in integer HKD cents (>= 0).",
                },
                "issuer_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Listed issuer latest audited annual revenue in integer HKD cents (>= 0).",
                },
                "revenue_not_applicable": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when subject is a non-revenue-generating capital asset without identifiable revenue stream.",
                },
                "subject_profits_cents": {
                    "type": "integer",
                    "description": "Optional signed profits attributable to subject assets in cents (excluded under LR 14A.76).",
                },
                "issuer_profits_cents": {
                    "type": "integer",
                    "description": "Optional signed latest audited profits of listed issuer in cents (excluded under LR 14A.76).",
                },
                "involves_issuer_new_securities_issue": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when transaction involves an issue of new securities by the listed issuer (carved out of LR 14A.76).",
                },
                "treasury_shares_transferred": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Treasury shares sold or transferred by the listed issuer (effective >= 2024-06-11; carved out of LR 14A.76).",
                },
                "consideration_shares_acquired_or_referenced": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Consideration shares referenced for the Equity Capital Ratio numerator (>= 0).",
                },
                "issuer_issued_shares_excl_treasury": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Total issued shares of the listed issuer excluding treasury shares immediately before the transaction.",
                },
                "board_and_ined_fairness_confirmed": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when board approved and INEDs confirmed fairness/normal commercial terms for LR 14A.101 subsidiary relief.",
                },
            },
            "required": [
                "transaction_date",
                "connected_level",
                "is_normal_commercial_terms_or_better",
                "consideration_cents",
                "issuer_market_cap_5d_avg_cents",
                "subject_assets_cents",
                "issuer_total_assets_cents",
            ],
        },
    }
]


def _eval_ratio_entry(
    numerator: int,
    denominator: int,
    gates: dict[str, dict[str, int]],
) -> dict[str, Any]:
    g01 = gates["sub_0_1pct"]
    g1 = gates["sub_1pct"]
    g5 = gates["sub_5pct"]
    g25 = gates["sub_25pct"]
    return {
        "applicable": True,
        "numerator": numerator,
        "denominator": denominator,
        "ratio_bps_floor": (numerator * BPS_SCALE) // denominator,
        "exact_divisible_bps": (numerator * BPS_SCALE) % denominator == 0,
        "lt_0_1pct": (numerator * int(g01["num_multiplier"])) < (int(g01["den_multiplier"]) * denominator),
        "lt_1pct": (numerator * int(g1["num_multiplier"])) < (int(g1["den_multiplier"]) * denominator),
        "lt_5pct": (numerator * int(g5["num_multiplier"])) < (int(g5["den_multiplier"]) * denominator),
        "lt_25pct": (numerator * int(g25["num_multiplier"])) < (int(g25["den_multiplier"]) * denominator),
    }


def handle_hk_hkex_ch14a_connected_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    params = load_fact_json(FACT_FILE)
    treasury_cutoff = str(params["treasury_shares_effective_date"])
    caps = params["consideration_caps_cents"]
    cap_3m_cents = int(caps["lr_14a_76_1_c_full_exempt_lt_cents"])
    cap_10m_cents = int(caps["lr_14a_76_2_b_partial_exempt_lt_cents"])
    gates = params["strict_lt_ratio_gates"]

    tx_date = req_iso_date(arguments.get("transaction_date"), "transaction_date").isoformat()
    connected_level = req_enum(arguments, "connected_level", CONNECTED_LEVELS)

    if (
        "is_normal_commercial_terms_or_better" not in arguments
        or arguments["is_normal_commercial_terms_or_better"] is None
    ):
        raise ValueError("Missing required boolean field: is_normal_commercial_terms_or_better")
    is_normal_terms = req_bool(arguments, "is_normal_commercial_terms_or_better", default=False)
    is_continuing = req_bool(arguments, "is_continuing", default=False)

    consideration_cents = req_int(arguments, "consideration_cents", min_val=0)
    market_cap_cents = req_int(arguments, "issuer_market_cap_5d_avg_cents", min_val=1)
    subject_assets_cents = req_int(arguments, "subject_assets_cents", min_val=0)
    issuer_assets_cents = req_int(arguments, "issuer_total_assets_cents", min_val=1)

    subject_rev_cents = req_int(arguments, "subject_revenue_cents", default=0, min_val=0)
    issuer_rev_cents = req_int(arguments, "issuer_revenue_cents", default=0, min_val=0)
    rev_na = req_bool(arguments, "revenue_not_applicable", default=False)

    has_subj_prof = "subject_profits_cents" in arguments and arguments["subject_profits_cents"] is not None
    has_iss_prof = "issuer_profits_cents" in arguments and arguments["issuer_profits_cents"] is not None
    subj_prof = (
        req_int(arguments, "subject_profits_cents", min_val=-SIGNED_PROFIT_BOUND, max_val=SIGNED_PROFIT_BOUND)
        if has_subj_prof
        else None
    )
    iss_prof = (
        req_int(arguments, "issuer_profits_cents", min_val=-SIGNED_PROFIT_BOUND, max_val=SIGNED_PROFIT_BOUND)
        if has_iss_prof
        else None
    )

    involves_new_issue = req_bool(arguments, "involves_issuer_new_securities_issue", default=False)
    treasury_shares = req_int(arguments, "treasury_shares_transferred", default=0, min_val=0)
    consideration_shares = req_int(arguments, "consideration_shares_acquired_or_referenced", default=0, min_val=0)
    issued_excl_treasury = req_int(arguments, "issuer_issued_shares_excl_treasury", default=0, min_val=0)
    board_and_ined_confirmed = req_bool(arguments, "board_and_ined_fairness_confirmed", default=False)

    if tx_date < treasury_cutoff and treasury_shares > 0:
        raise ValueError(
            f"treasury_shares_transferred requires transaction_date >= {treasury_cutoff} (HKEX Treasury Shares regime)."
        )

    if not rev_na and subject_rev_cents > 0 and issuer_rev_cents == 0:
        raise ValueError(
            "issuer_revenue_cents must be >= 1 when subject_revenue_cents > 0 and revenue_not_applicable is False."
        )

    total_equity_shares = consideration_shares + treasury_shares
    if total_equity_shares > 0 and issued_excl_treasury <= 0:
        raise ValueError(
            "issuer_issued_shares_excl_treasury must be >= 1 when consideration_shares_acquired_or_referenced or treasury_shares_transferred > 0."
        )

    regime_applied = "2024-06-11_treasury_shares" if tx_date >= treasury_cutoff else "pre_2024-06-11"

    ratios: dict[str, dict[str, Any]] = {}
    active_pairs: list[tuple[str, int, int]] = []

    # (1) Assets ratio
    ratios["assets_ratio"] = _eval_ratio_entry(subject_assets_cents, issuer_assets_cents, gates)
    active_pairs.append(("assets_ratio", subject_assets_cents, issuer_assets_cents))

    # (2) Profits ratio — explicitly excluded under LR 14A.76
    profits_entry: dict[str, Any] = {
        "applicable": False,
        "excluded_under_lr_14a_76": True,
        "reason": "excluded_under_lr_14a_76",
    }
    if subj_prof is not None:
        profits_entry["subject_profits_cents"] = subj_prof
    if iss_prof is not None:
        profits_entry["issuer_profits_cents"] = iss_prof
    ratios["profits_ratio"] = profits_entry

    # (3) Revenue ratio
    if rev_na:
        ratios["revenue_ratio"] = {"applicable": False, "reason": "non_revenue_capital_asset"}
    elif issuer_rev_cents == 0:
        ratios["revenue_ratio"] = {"applicable": False, "reason": "not_provided_or_zero_revenue"}
    else:
        ratios["revenue_ratio"] = _eval_ratio_entry(subject_rev_cents, issuer_rev_cents, gates)
        active_pairs.append(("revenue_ratio", subject_rev_cents, issuer_rev_cents))

    # (4) Consideration ratio
    ratios["consideration_ratio"] = _eval_ratio_entry(consideration_cents, market_cap_cents, gates)
    active_pairs.append(("consideration_ratio", consideration_cents, market_cap_cents))

    # (5) Equity capital ratio
    if total_equity_shares > 0:
        ratios["equity_capital_ratio"] = _eval_ratio_entry(total_equity_shares, issued_excl_treasury, gates)
        active_pairs.append(("equity_capital_ratio", total_equity_shares, issued_excl_treasury))
    else:
        ratios["equity_capital_ratio"] = {"applicable": False, "reason": "no_equity_capital_component"}

    # Exact rational maximum across active non-profit ratios via cross-multiplication
    best_name, best_num, best_den = active_pairs[0]
    for rname, rnum, rden in active_pairs[1:]:
        if rnum * best_den > best_num * rden:
            best_name, best_num, best_den = rname, rnum, rden

    highest_entry = ratios[best_name]
    all_lt_0_1pct = all(ratios[n]["lt_0_1pct"] for n, _, _ in active_pairs)
    all_lt_1pct = all(ratios[n]["lt_1pct"] for n, _, _ in active_pairs)
    all_lt_5pct = all(ratios[n]["lt_5pct"] for n, _, _ in active_pairs)
    all_lt_25pct = all(ratios[n]["lt_25pct"] for n, _, _ in active_pairs)

    # LR 14A.76 eligibility & carve-outs
    if not is_normal_terms:
        lr14a_76_eligible = False
        ineligibility_reason: str | None = "not_normal_commercial_terms_or_better"
    elif involves_new_issue or consideration_shares > 0:
        lr14a_76_eligible = False
        ineligibility_reason = "issuer_new_securities_issue"
    elif tx_date >= treasury_cutoff and treasury_shares > 0:
        lr14a_76_eligible = False
        ineligibility_reason = "post_2024_06_11_treasury_share_transfer"
    else:
        lr14a_76_eligible = True
        ineligibility_reason = None

    # Exemption routing: LR 14A.76(1) full -> LR 14A.76(2) / LR 14A.101 partial -> non_exempt
    if lr14a_76_eligible and all_lt_0_1pct:
        exemption_status = "fully_exempt"
        exemption_limb = "lr_14a_76_1_a"
    elif lr14a_76_eligible and connected_level == "subsidiary_only" and all_lt_1pct:
        exemption_status = "fully_exempt"
        exemption_limb = "lr_14a_76_1_b"
    elif lr14a_76_eligible and all_lt_5pct and consideration_cents < cap_3m_cents:
        exemption_status = "fully_exempt"
        exemption_limb = "lr_14a_76_1_c"
    elif lr14a_76_eligible and all_lt_5pct:
        exemption_status = "partially_exempt"
        exemption_limb = "lr_14a_76_2_a"
    elif lr14a_76_eligible and all_lt_25pct and consideration_cents < cap_10m_cents:
        exemption_status = "partially_exempt"
        exemption_limb = "lr_14a_76_2_b"
    elif connected_level == "subsidiary_only" and is_normal_terms and board_and_ined_confirmed:
        exemption_status = "partially_exempt"
        exemption_limb = "lr_14a_101"
    else:
        exemption_status = "non_exempt"
        exemption_limb = "none"

    if exemption_status == "fully_exempt":
        reporting_and_announcement_required = False
        annual_review_required = False
        circular_and_ifa_required = False
        independent_shareholders_approval_required = False
    elif exemption_status == "partially_exempt":
        reporting_and_announcement_required = True
        annual_review_required = is_continuing
        circular_and_ifa_required = False
        independent_shareholders_approval_required = False
    else:
        reporting_and_announcement_required = True
        annual_review_required = is_continuing
        circular_and_ifa_required = True
        independent_shareholders_approval_required = True

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "transaction_date": tx_date,
        "connected_level": connected_level,
        "is_continuing": is_continuing,
        "regime_applied": regime_applied,
        "lr14a_76_de_minimis_eligible": lr14a_76_eligible,
        "ineligibility_reason": ineligibility_reason,
        "profits_ratio_excluded_under_14a76": True,
        "exemption_status": exemption_status,
        "exemption_limb": exemption_limb,
        "reporting_and_announcement_required": reporting_and_announcement_required,
        "annual_review_required": annual_review_required,
        "circular_and_ifa_required": circular_and_ifa_required,
        "independent_shareholders_approval_required": independent_shareholders_approval_required,
        "highest_applicable_ratio": best_name,
        "highest_ratio_bps_floor": highest_entry["ratio_bps_floor"],
        "applicable_ratio_count": len(active_pairs),
        "ratios": ratios,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_hkex_ch14a_connected_eval": handle_hk_hkex_ch14a_connected_eval}
