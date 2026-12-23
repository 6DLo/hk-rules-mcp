"""Cap. 112 s.20AX & 2026 Loan / Precious-Metal Anti-Round-Tripping Evaluator (Tier 3 Lean 4.36.0 Verified)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

FACT_FILE = "facts/cap112_funds_2026.json"
PACK = "funds"
INVESTOR_CATEGORIES = (
    "hk_natural_person",
    "exempt_fund_or_spe",
    "non_resident",
    "hk_resident_corp_or_trust",
)
STATUTORY_CUTOFFS = {"cap112_s20ax_roundtrip_reform_2026": "2025-04-01"}

LEAN_THEOREMS = [
    "HKRules.Rules.IRD.FundRoundTrip2026.natural_person_fund_of_one_zero_general_deeming",
    "HKRules.Rules.IRD.FundRoundTrip2026.specific_loan_20pct_isolates_non_loan_sleeves",
    "HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_investor_deemed_le_share",
    "HKRules.Rules.IRD.FundRoundTrip2026.roundtrip_single_taxation_upper_bound",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_fund_roundtrip_eval",
        "description": (
            "Proof-carrying Hong Kong Cap. 112 ss.20AX-20AY anti-round-tripping evaluator under the "
            "9 Dec 2026 Amendment Ordinance (retroactive from YoA 2025/26; Tier 3 Lean 4.36.0 verified). "
            "Models the resident natural-person & exempt-fund carve-outs from general 30% / associate "
            "s.20AX deeming, the lower 20% / associate specific overlays for HK FI/insurer/moneylender "
            "loan sleeves and HK bullion-dealer precious-metal sleeves, and the single-taxation sleeve "
            "union rule preventing double taxation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "investor_category": {
                    "type": "string",
                    "enum": list(INVESTOR_CATEGORIES),
                    "description": "Investor classification under amended Cap. 112 s.20AX.",
                },
                "beneficial_interest_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Investor's direct or indirect beneficial interest in the UFR-exempt fund in basis points (0..10000).",
                },
                "is_associate_or_controller": {
                    "type": "boolean",
                    "description": "True if the investor is an associate of the fund/manager or exercises control/significant influence.",
                },
                "carries_on_hk_fi_insurer_or_moneylender_biz": {
                    "type": "boolean",
                    "description": "True if the investor carries on a financial institution, insurance, or money-lending business in Hong Kong (default False).",
                },
                "carries_on_hk_bullion_trading_biz": {
                    "type": "boolean",
                    "description": "True if the investor carries on a regular precious-metals acquisition/sale business in Hong Kong (default False).",
                },
                "fund_loan_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Fund's UFR-exempt loan and private-credit facility profits in exact HK cents (default 0).",
                },
                "fund_precious_metal_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Fund's UFR-exempt precious-metal profits in exact HK cents (default 0).",
                },
                "fund_other_sch16c_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Fund's other UFR-exempt Schedule 16C profits (equities, FX, digital assets, bonds) in exact HK cents (default 0).",
                },
            },
            "required": [
                "investor_category",
                "beneficial_interest_bps",
                "is_associate_or_controller",
            ],
        },
    }
]


def eval_fund_roundtrip_2026(
    *,
    investor_category: str,
    beneficial_interest_bps: int,
    is_associate_or_controller: bool,
    carries_on_hk_fi_insurer_or_moneylender_biz: bool = False,
    carries_on_hk_bullion_trading_biz: bool = False,
    fund_loan_profit_cents: int = 0,
    fund_precious_metal_profit_cents: int = 0,
    fund_other_sch16c_profit_cents: int = 0,
) -> dict[str, Any]:
    if investor_category not in INVESTOR_CATEGORIES:
        raise ValueError(f"Unsupported investor_category: {investor_category!r}")
    if not (0 <= beneficial_interest_bps <= 10_000):
        raise ValueError("beneficial_interest_bps must be in 0..10000.")
    if fund_loan_profit_cents < 0 or fund_precious_metal_profit_cents < 0 or fund_other_sch16c_profit_cents < 0:
        raise ValueError("Fund sleeve profits must be non-negative integers.")

    schedule = load_fact_json(FACT_FILE)
    gen_thresh = int(schedule["roundtrip_general_s20ax_threshold_bps"])
    loan_thresh = int(schedule["roundtrip_specific_loan_threshold_bps"])
    bullion_thresh = int(schedule["roundtrip_specific_precious_metals_threshold_bps"])

    excluded_from_general_s20ax = investor_category in (
        "hk_natural_person",
        "exempt_fund_or_spe",
        "non_resident",
    )
    general_s20ax_triggered = (not excluded_from_general_s20ax) and (
        is_associate_or_controller or beneficial_interest_bps >= gen_thresh
    )

    spec_subject = investor_category in ("hk_natural_person", "hk_resident_corp_or_trust")
    specific_loan_triggered = (
        spec_subject
        and carries_on_hk_fi_insurer_or_moneylender_biz
        and (is_associate_or_controller or beneficial_interest_bps >= loan_thresh)
    )
    specific_bullion_triggered = (
        spec_subject
        and carries_on_hk_bullion_trading_biz
        and (is_associate_or_controller or beneficial_interest_bps >= bullion_thresh)
    )

    deemed_loan_profit_cents = (
        (fund_loan_profit_cents * beneficial_interest_bps) // 10_000
        if (general_s20ax_triggered or specific_loan_triggered)
        else 0
    )
    deemed_bullion_profit_cents = (
        (fund_precious_metal_profit_cents * beneficial_interest_bps) // 10_000
        if (general_s20ax_triggered or specific_bullion_triggered)
        else 0
    )
    deemed_other_profit_cents = (
        (fund_other_sch16c_profit_cents * beneficial_interest_bps) // 10_000
        if general_s20ax_triggered
        else 0
    )

    total_deemed_assessable_cents = (
        deemed_loan_profit_cents + deemed_bullion_profit_cents + deemed_other_profit_cents
    )
    total_fund_profit_cents = (
        fund_loan_profit_cents + fund_precious_metal_profit_cents + fund_other_sch16c_profit_cents
    )
    investor_total_share_cents = (total_fund_profit_cents * beneficial_interest_bps) // 10_000
    investor_exempt_share_cents = investor_total_share_cents - total_deemed_assessable_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.cap112.fund_roundtrip_2026",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": (
            "Cap. 112 ss.20AX-20AY Anti-Round-Tripping (9 Dec 2026 Amendment Ordinance: "
            "natural-person s.20AX carve-out, 20% FI/moneylender loan & HK bullion overlays, "
            "and single-taxation sleeve union)"
        ),
        "investor_category": investor_category,
        "beneficial_interest_bps": beneficial_interest_bps,
        "excluded_from_general_s20ax": excluded_from_general_s20ax,
        "general_s20ax_triggered": general_s20ax_triggered,
        "specific_loan_triggered": specific_loan_triggered,
        "specific_bullion_triggered": specific_bullion_triggered,
        "deemed_loan_profit_cents": deemed_loan_profit_cents,
        "deemed_bullion_profit_cents": deemed_bullion_profit_cents,
        "deemed_other_profit_cents": deemed_other_profit_cents,
        "total_deemed_assessable_cents": total_deemed_assessable_cents,
        "total_deemed_assessable_hkd": format_hkd(total_deemed_assessable_cents),
        "investor_total_share_cents": investor_total_share_cents,
        "investor_exempt_share_cents": investor_exempt_share_cents,
        "investor_exempt_share_hkd": format_hkd(investor_exempt_share_cents),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
        "lean_theorems": list(LEAN_THEOREMS),
    }

    if (
        investor_category == "hk_natural_person"
        and total_deemed_assessable_cents == 0
        and (is_associate_or_controller or beneficial_interest_bps >= gen_thresh)
    ):
        res["stale_weight_warning"] = (
            "2026 Cap. 112 s.20AX amendments carve out Hong Kong resident natural persons from "
            "general 30% / associate anti-round-tripping so resident individuals are not deemed taxable "
            "on HK$240M SAVR funds-of-one (unless carrying on an HK lending or bullion business)."
        )
    elif general_s20ax_triggered and (specific_loan_triggered or specific_bullion_triggered):
        res["stale_weight_warning"] = (
            "Single-taxation sleeve union prevents double-counting overlapping general s.20AX and "
            "specific 20% loan/bullion round-tripping attributions on the same sleeve."
        )
    elif not general_s20ax_triggered and (specific_loan_triggered or specific_bullion_triggered):
        res["stale_weight_warning"] = (
            "Specific 2026 anti-round-tripping triggers at 20% (2000 bps) or associate status on "
            "loan/bullion sleeves without tainting the investor's non-loan, non-bullion Schedule 16C share."
        )
    return res


def handle_hk_fund_roundtrip_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if arguments.get("is_associate_or_controller") is None:
        raise ValueError("Missing required boolean field: 'is_associate_or_controller'.")
    return eval_fund_roundtrip_2026(
        investor_category=req_enum(arguments, "investor_category", INVESTOR_CATEGORIES),
        beneficial_interest_bps=req_int(arguments, "beneficial_interest_bps", min_val=0, max_val=10_000),
        is_associate_or_controller=req_bool(arguments, "is_associate_or_controller", default=False),
        carries_on_hk_fi_insurer_or_moneylender_biz=req_bool(
            arguments, "carries_on_hk_fi_insurer_or_moneylender_biz", default=False
        ),
        carries_on_hk_bullion_trading_biz=req_bool(arguments, "carries_on_hk_bullion_trading_biz", default=False),
        fund_loan_profit_cents=req_int(arguments, "fund_loan_profit_cents", default=0, min_val=0),
        fund_precious_metal_profit_cents=req_int(
            arguments, "fund_precious_metal_profit_cents", default=0, min_val=0
        ),
        fund_other_sch16c_profit_cents=req_int(
            arguments, "fund_other_sch16c_profit_cents", default=0, min_val=0
        ),
    )


HANDLERS = {"hk_fund_roundtrip_eval": handle_hk_fund_roundtrip_eval}
