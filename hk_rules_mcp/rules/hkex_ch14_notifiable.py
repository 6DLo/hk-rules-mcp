"""Clean-room HKEX Main Board Chapter 14 Five-Ratio Size Tests Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
TRANSACTION_TYPES = ("acquisition", "disposal")
SIGNED_PROFIT_BOUND = 10**15

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ch14_treasury_shares_regime": "2024-06-11",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_ch14_notifiable_eval",
        "description": (
            "Evaluates HKEX Main Board Listing Rules Chapter 14 (rr. 14.06-14.07) five percentage-ratio "
            "size tests (Assets, Profits, Revenue, Consideration, Equity Capital) via exact integer "
            "cross-multiplication (0 floats), routing post-2024-06-11 treasury-share consideration, "
            "LR 14.15 fair-value disparity, loss/anomalous profit exclusions, and 5%/25%/75%/100% classifications."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "transaction_type": {
                    "type": "string",
                    "enum": list(TRANSACTION_TYPES),
                    "description": "'acquisition' (VSA >= 100%, Equity Capital Ratio eligible) or 'disposal' (VSD >= 75%).",
                },
                "transaction_date": {
                    "type": "string",
                    "description": "Transaction agreement date YYYY-MM-DD (routes 2024-06-11 treasury shares regime).",
                },
                "subject_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total assets subject to the transaction in integer HKD cents.",
                },
                "issuer_total_assets_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Listed issuer latest published audited total assets in integer HKD cents (>= 1).",
                },
                "consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregate transaction consideration in integer HKD cents.",
                },
                "issuer_market_cap_5d_avg_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Issuer total market cap based on 5-business-day average closing price in cents (>= 1).",
                },
                "subject_asset_fair_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Fair value of subject asset in cents (used with has_significant_fv_disparity under LR 14.15).",
                },
                "has_significant_fv_disparity": {
                    "type": "boolean",
                    "default": False,
                    "description": "When true, LR 14.15(1) uses max(consideration_cents, subject_asset_fair_value_cents).",
                },
                "subject_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Annual revenue attributable to subject assets in integer HKD cents.",
                },
                "issuer_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Listed issuer latest audited annual revenue in integer HKD cents (0 if pre-revenue).",
                },
                "revenue_not_applicable": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when subject is a non-revenue-generating capital asset without identifiable revenue stream.",
                },
                "subject_profits_cents": {
                    "type": "integer",
                    "description": "Optional profits (or negative loss) attributable to subject assets in cents.",
                },
                "issuer_profits_cents": {
                    "type": "integer",
                    "description": "Optional latest audited profits (or negative loss) of listed issuer in cents.",
                },
                "profits_ratio_disregarded_anomalous": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when Exchange disregard/alternative test applies to anomalous profits ratio (LR 14.20).",
                },
                "consideration_shares_issued": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "New shares issued by the listed issuer as acquisition consideration.",
                },
                "treasury_shares_transferred": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Treasury shares transferred as acquisition consideration (effective >= 2024-06-11).",
                },
                "issuer_issued_shares_excl_treasury": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Total issued shares of the issuer excluding treasury shares immediately before transaction.",
                },
                "is_ordinary_course_revenue_nature": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when transaction is of a revenue nature in the ordinary and usual course of business (LR 14.04(1)(g)).",
                },
            },
            "required": [
                "transaction_type",
                "transaction_date",
                "subject_assets_cents",
                "issuer_total_assets_cents",
                "consideration_cents",
                "issuer_market_cap_5d_avg_cents",
            ],
        },
    }
]


def _eval_ratio_entry(numerator: int, denominator: int) -> dict[str, Any]:
    return {
        "applicable": True,
        "numerator": numerator,
        "denominator": denominator,
        "ratio_bps_floor": (numerator * 10_000) // denominator,
        "exact_divisible_bps": (numerator * 10_000) % denominator == 0,
        "ge_5pct": (numerator * 100) >= (5 * denominator),
        "ge_25pct": (numerator * 100) >= (25 * denominator),
        "ge_50pct": (numerator * 100) >= (50 * denominator),
        "ge_75pct": (numerator * 100) >= (75 * denominator),
        "ge_100pct": (numerator * 100) >= (100 * denominator),
    }


def handle_hkex_ch14(arguments: dict[str, Any]) -> dict[str, Any]:
    params = load_fact_json("facts/hkex_ch14_notifiable.json")
    treasury_cutoff = str(params["treasury_shares_effective_date"])

    tx_type = req_enum(arguments, "transaction_type", TRANSACTION_TYPES)
    tx_date = req_iso_date(arguments.get("transaction_date"), "transaction_date").isoformat()

    subject_assets = req_int(arguments, "subject_assets_cents", min_val=0)
    issuer_assets = req_int(arguments, "issuer_total_assets_cents", min_val=1)
    consideration = req_int(arguments, "consideration_cents", min_val=0)
    market_cap = req_int(arguments, "issuer_market_cap_5d_avg_cents", min_val=1)

    subject_fv = req_int(arguments, "subject_asset_fair_value_cents", default=0, min_val=0)
    has_fv_disparity = req_bool(arguments, "has_significant_fv_disparity", default=False)
    effective_consideration = max(consideration, subject_fv) if has_fv_disparity else consideration

    subject_rev = req_int(arguments, "subject_revenue_cents", default=0, min_val=0)
    issuer_rev = req_int(arguments, "issuer_revenue_cents", default=0, min_val=0)
    rev_na = req_bool(arguments, "revenue_not_applicable", default=False)

    profits_anomalous = req_bool(arguments, "profits_ratio_disregarded_anomalous", default=False)
    has_subj_prof = "subject_profits_cents" in arguments and arguments["subject_profits_cents"] is not None
    has_iss_prof = "issuer_profits_cents" in arguments and arguments["issuer_profits_cents"] is not None
    if has_subj_prof != has_iss_prof:
        raise ValueError("Provide both subject_profits_cents and issuer_profits_cents together, or omit both.")
    subj_prof = (
        req_int(arguments, "subject_profits_cents", min_val=-SIGNED_PROFIT_BOUND, max_val=SIGNED_PROFIT_BOUND)
        if has_subj_prof
        else 0
    )
    iss_prof = (
        req_int(arguments, "issuer_profits_cents", min_val=-SIGNED_PROFIT_BOUND, max_val=SIGNED_PROFIT_BOUND)
        if has_iss_prof
        else 0
    )

    new_shares = req_int(arguments, "consideration_shares_issued", default=0, min_val=0)
    treasury_shares = req_int(arguments, "treasury_shares_transferred", default=0, min_val=0)
    issued_excl_treasury = req_int(arguments, "issuer_issued_shares_excl_treasury", default=0, min_val=0)
    is_ordinary_revenue = req_bool(arguments, "is_ordinary_course_revenue_nature", default=False)

    if tx_type == "disposal" and (new_shares > 0 or treasury_shares > 0):
        raise ValueError(
            "consideration_shares_issued and treasury_shares_transferred apply only to acquisitions (LR 14.06(1) / 14.07(5))."
        )
    if treasury_shares > 0 and tx_date < treasury_cutoff:
        raise ValueError(
            f"treasury_shares_transferred requires transaction_date >= {treasury_cutoff} (HKEX Treasury Shares regime)."
        )
    total_equity_consideration_shares = new_shares + treasury_shares
    if total_equity_consideration_shares > 0 and issued_excl_treasury <= 0:
        raise ValueError(
            "issuer_issued_shares_excl_treasury must be >= 1 when consideration shares or treasury shares are used."
        )

    ratios: dict[str, dict[str, Any]] = {}
    active_pairs: list[tuple[str, int, int]] = []
    exchange_consultation_note = False

    # (1) Assets ratio
    ratios["assets_ratio"] = _eval_ratio_entry(subject_assets, issuer_assets)
    active_pairs.append(("assets_ratio", subject_assets, issuer_assets))

    # (2) Profits ratio
    if profits_anomalous:
        ratios["profits_ratio"] = {"applicable": False, "reason": "disregarded_anomalous_lr14_20"}
        exchange_consultation_note = True
    elif not has_subj_prof:
        ratios["profits_ratio"] = {"applicable": False, "reason": "not_provided"}
    elif subj_prof <= 0 or iss_prof <= 0:
        ratios["profits_ratio"] = {"applicable": False, "reason": "loss_or_zero_profits_lr14_17"}
        exchange_consultation_note = True
    else:
        ratios["profits_ratio"] = _eval_ratio_entry(subj_prof, iss_prof)
        active_pairs.append(("profits_ratio", subj_prof, iss_prof))

    # (3) Revenue ratio
    if rev_na:
        ratios["revenue_ratio"] = {"applicable": False, "reason": "non_revenue_capital_asset"}
    elif issuer_rev == 0:
        ratios["revenue_ratio"] = {"applicable": False, "reason": "zero_issuer_revenue"}
        if subject_rev > 0:
            exchange_consultation_note = True
    else:
        ratios["revenue_ratio"] = _eval_ratio_entry(subject_rev, issuer_rev)
        active_pairs.append(("revenue_ratio", subject_rev, issuer_rev))

    # (4) Consideration ratio
    ratios["consideration_ratio"] = _eval_ratio_entry(effective_consideration, market_cap)
    active_pairs.append(("consideration_ratio", effective_consideration, market_cap))

    # (5) Equity capital ratio (acquisitions with share / treasury-share consideration only)
    if tx_type == "acquisition" and total_equity_consideration_shares > 0:
        ratios["equity_capital_ratio"] = _eval_ratio_entry(
            total_equity_consideration_shares, issued_excl_treasury
        )
        active_pairs.append(("equity_capital_ratio", total_equity_consideration_shares, issued_excl_treasury))
    else:
        ratios["equity_capital_ratio"] = {
            "applicable": False,
            "reason": "disposal_not_applicable" if tx_type == "disposal" else "no_share_or_treasury_consideration",
        }

    # Exact rational maximum across active ratios via cross-multiplication (num_a * den_b > num_b * den_a)
    best_name, best_num, best_den = active_pairs[0]
    for rname, rnum, rden in active_pairs[1:]:
        if rnum * best_den > best_num * rden:
            best_name, best_num, best_den = rname, rnum, rden

    highest_entry = ratios[best_name]
    any_ge_5 = any(ratios[n]["ge_5pct"] for n, _, _ in active_pairs)
    any_ge_25 = any(ratios[n]["ge_25pct"] for n, _, _ in active_pairs)
    any_ge_50 = any(ratios[n]["ge_50pct"] for n, _, _ in active_pairs)
    any_ge_75 = any(ratios[n]["ge_75pct"] for n, _, _ in active_pairs)
    any_ge_100 = any(ratios[n]["ge_100pct"] for n, _, _ in active_pairs)

    if is_ordinary_revenue:
        classification = "exempt_ordinary_course_revenue"
        announcement_req = False
        circular_req = False
        shareholders_approval_req = False
    elif tx_type == "acquisition":
        if any_ge_100:
            classification = "very_substantial_acquisition"
            announcement_req = True
            circular_req = True
            shareholders_approval_req = True
        elif any_ge_25:
            classification = "major_transaction"
            announcement_req = True
            circular_req = True
            shareholders_approval_req = True
        elif any_ge_5:
            classification = "discloseable_transaction"
            announcement_req = True
            circular_req = False
            shareholders_approval_req = False
        elif total_equity_consideration_shares > 0:
            classification = "share_transaction"
            announcement_req = True
            circular_req = False
            shareholders_approval_req = False
        else:
            classification = "de_minimis_exempt"
            announcement_req = False
            circular_req = False
            shareholders_approval_req = False
    else:
        if any_ge_75:
            classification = "very_substantial_disposal"
            announcement_req = True
            circular_req = True
            shareholders_approval_req = True
        elif any_ge_25:
            classification = "major_transaction"
            announcement_req = True
            circular_req = True
            shareholders_approval_req = True
        elif any_ge_5:
            classification = "discloseable_transaction"
            announcement_req = True
            circular_req = False
            shareholders_approval_req = False
        else:
            classification = "de_minimis_exempt"
            announcement_req = False
            circular_req = False
            shareholders_approval_req = False

    warnings: list[str] = []
    if treasury_shares > 0:
        warnings.append(
            "Effective 2024-06-11, transferring treasury shares counts toward Share Transaction (LR 14.06(1)) "
            "and Equity Capital Ratio (LR 14.07(5)) with treasury shares excluded from the issued-share denominator."
        )
    if tx_type == "disposal" and any_ge_75 and not any_ge_100:
        warnings.append(
            "Disposals trigger Very Substantial Disposal at >= 75% (LR 14.06(4)), lower than the 100% VSA threshold."
        )
    if classification == "major_transaction" and not any_ge_50:
        warnings.append(
            "Active LR 14.06(3) Major Transaction floor is 25% (HKEX Oct 2026 50% threshold proposal is a consultation draft, not yet enacted)."
        )

    out: dict[str, Any] = {
        "ok": True,
        "rule_id": "hkex.mb_ch14.notifiable_size_tests",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_ratio_threshold_monotone",
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_sub5pct_rounding_immunity",
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_vsd_75pct_asymmetry_below_vsa_100pct",
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_treasury_shares_sub5pct_triggers_share_transaction",
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_fv_disparity_consideration_monotone",
            "HKRules.Rules.HKEX.Ch14Notifiable.ch14_ordinary_course_revenue_always_exempt",
        ],
        "regime_applied": (
            "HKEX MB Ch. 14 rr. 14.06-14.07 (post-2024-06-11 treasury shares regime)"
            if tx_date >= treasury_cutoff
            else "HKEX MB Ch. 14 rr. 14.06-14.07 (pre-2024-06-11 regime)"
        ),
        "transaction_type": tx_type,
        "transaction_date": tx_date,
        "classification": classification,
        "is_notifiable": classification
        in {
            "share_transaction",
            "discloseable_transaction",
            "major_transaction",
            "very_substantial_disposal",
            "very_substantial_acquisition",
        },
        "announcement_required": announcement_req,
        "circular_required": circular_req,
        "shareholders_approval_required": shareholders_approval_req,
        "effective_consideration_cents": effective_consideration,
        "fv_disparity_override_applied": has_fv_disparity and subject_fv > consideration,
        "highest_applicable_ratio": best_name,
        "highest_ratio_bps_floor": highest_entry["ratio_bps_floor"],
        "applicable_ratio_count": len(active_pairs),
        "exchange_consultation_or_alt_test_note": exchange_consultation_note,
        "ratios": ratios,
        "fact_provenance": [fact_pin_for("facts/hkex_ch14_notifiable.json")],
    }
    if warnings:
        out["stale_weight_warning"] = " | ".join(warnings)
    return out


HANDLERS = {"hk_hkex_ch14_notifiable_eval": handle_hkex_ch14}
