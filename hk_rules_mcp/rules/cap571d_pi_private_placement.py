"""Cap. 571D Professional Investor & Cap. 32 Seventeenth Schedule Private Placement Safe Harbours plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "funds"
FACT_FILE = "facts/cap571d_pi_private_placement.json"
RULE_ID = "sfc.cap571d.pi_and_cap32_sch17"
VERIFICATION_TIER = "tier3_lean4_proved"
STATUTORY_CUTOFFS = {"cap571d_pi_expanded_aggregation": "2018-07-13"}
CUTOFF_DATE = dt.date(2018, 7, 13)
BPS_DENOMINATOR = 10_000
INVESTOR_TYPES = ("individual", "corporation", "partnership", "trust_corporation")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_pi_private_placement_eval",
        "description": (
            "Deterministic Hong Kong Cap. 571D (Professional Investor) Rules ss.3-7 "
            "(effective 2018-07-13 under L.N. 99 of 2018) and Cap. 32 Seventeenth Schedule "
            "Part 1 ss.1-4 Private Placement Prospectus Safe Harbours evaluator. Enforces "
            "0% real-estate exclusion, s.5(2) 100% spouse/child joint-account and wholly-owned "
            "IHC aggregation, contractual bps or equal 1-over-N associate joint-account sharing, "
            "HK$8M portfolio vs HK$40M total-assets gates (trust corporations HK$40M only), "
            "and Cap. 32 Sch. 17 PI-only, <=50 offerees, >=HK$500k min, and <=HK$5M offer harbours."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "assessment_date": {
                    "type": "string",
                    "description": "Assessment date in YYYY-MM-DD format (must be >= 2018-07-13).",
                },
                "investor_type": {
                    "type": "string",
                    "enum": list(INVESTOR_TYPES),
                    "description": "Investor classification under Cap. 571D ss.4-7.",
                },
                "own_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Own liquid portfolio (cash, deposits, CDs, securities) in HK cents (default 0).",
                },
                "real_estate_net_equity_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Real estate net equity in HK cents (0% counted; recorded for audit clarity, default 0).",
                },
                "family_joint_account_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Joint account portfolio with spouse and/or children under s.5(2)(b) in HK cents (default 0).",
                },
                "associate_joint_account_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Joint account portfolio with non-family associates under s.5(2)(c) in HK cents (default 0).",
                },
                "associate_joint_holder_count": {
                    "type": "integer",
                    "minimum": 2,
                    "description": "Total joint holders on the non-family associate account (>= 2; default 2).",
                },
                "has_associate_written_share_agreement": {
                    "type": "boolean",
                    "description": "True if a written agreement specifies the individual's share of the associate joint account (default False).",
                },
                "associate_written_share_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Contractual share in basis points (0..10000) when has_associate_written_share_agreement is True (default 0).",
                },
                "wholly_owned_ihc_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Portfolio of a 100%-owned investment-holding corporation under s.5(2)(d) in HK cents (default 0).",
                },
                "entity_total_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Audited total assets (s.6 corp / s.7 partnership) or entrusted total assets (s.4 trust corp) in HK cents (default 0).",
                },
                "is_principal_investment_holding_corp": {
                    "type": "boolean",
                    "description": "True if corporation's principal business is holding investments under s.6(b) (default False).",
                },
                "wholly_owned_by_qualified_pis": {
                    "type": "boolean",
                    "description": "True if corporation is 100% owned by one or more qualified PIs under s.6(b) (default False).",
                },
                "wholly_owns_parent_or_sub_of_qualified_corp_pi": {
                    "type": "boolean",
                    "description": "True if corporation is a s.6(c) wholly-owned subsidiary/parent vehicle of a qualified s.6(a) corporate PI (default False).",
                },
                "evaluate_private_placement": {
                    "type": "boolean",
                    "description": "True to evaluate Cap. 32 Seventeenth Schedule Part 1 prospectus safe harbours (default True).",
                },
                "non_pi_offerees_12m_count": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Number of non-PI offerees across same-class offers in the preceding 12 months (default 0).",
                },
                "min_subscription_per_investor_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Minimum consideration payable by any single offeree in HK cents (default 0).",
                },
                "total_offer_consideration_12m_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Aggregated 12-month total offer consideration in HK cents (default 0).",
                },
            },
            "required": ["assessment_date", "investor_type"],
        },
    }
]


def eval_pi_private_placement(
    *,
    assessment_date: dt.date,
    investor_type: str,
    own_portfolio_cents: int = 0,
    real_estate_net_equity_cents: int = 0,
    family_joint_account_portfolio_cents: int = 0,
    associate_joint_account_portfolio_cents: int = 0,
    associate_joint_holder_count: int = 2,
    has_associate_written_share_agreement: bool = False,
    associate_written_share_bps: int = 0,
    wholly_owned_ihc_portfolio_cents: int = 0,
    entity_total_assets_cents: int = 0,
    is_principal_investment_holding_corp: bool = False,
    wholly_owned_by_qualified_pis: bool = False,
    wholly_owns_parent_or_sub_of_qualified_corp_pi: bool = False,
    evaluate_private_placement: bool = True,
    non_pi_offerees_12m_count: int = 0,
    min_subscription_per_investor_cents: int = 0,
    total_offer_consideration_12m_cents: int = 0,
) -> dict[str, Any]:
    if assessment_date < CUTOFF_DATE:
        raise ValueError(
            "assessment_date must be >= 2018-07-13 (Cap. 571D L.N. 99 of 2018 commencement)."
        )
    if investor_type not in INVESTOR_TYPES:
        raise ValueError(f"Unsupported investor_type: {investor_type!r}")
    if associate_joint_holder_count < 2:
        raise ValueError("associate_joint_holder_count must be >= 2.")
    if associate_written_share_bps < 0 or associate_written_share_bps > BPS_DENOMINATOR:
        raise ValueError("associate_written_share_bps must be in 0..10000.")
    for field_name, val in (
        ("own_portfolio_cents", own_portfolio_cents),
        ("real_estate_net_equity_cents", real_estate_net_equity_cents),
        ("family_joint_account_portfolio_cents", family_joint_account_portfolio_cents),
        ("associate_joint_account_portfolio_cents", associate_joint_account_portfolio_cents),
        ("wholly_owned_ihc_portfolio_cents", wholly_owned_ihc_portfolio_cents),
        ("entity_total_assets_cents", entity_total_assets_cents),
        ("non_pi_offerees_12m_count", non_pi_offerees_12m_count),
        ("min_subscription_per_investor_cents", min_subscription_per_investor_cents),
        ("total_offer_consideration_12m_cents", total_offer_consideration_12m_cents),
    ):
        if val < 0:
            raise ValueError(f"{field_name} must be >= 0.")

    facts = load_fact_json(FACT_FILE)
    portfolio_threshold = int(facts["portfolio_threshold_cents"])
    total_assets_threshold = int(facts["total_assets_threshold_cents"])
    sch17_max_offerees = int(facts["sch17_max_non_pi_offerees_12m"])
    sch17_min_denomination = int(facts["sch17_min_denomination_cents"])
    sch17_max_total_offer = int(facts["sch17_max_total_offer_12m_cents"])

    counted_associate_joint_cents = 0
    attributable_portfolio_cents = own_portfolio_cents
    pi_portfolio_threshold_cents: int | None
    pi_total_assets_threshold_cents: int | None
    is_professional_investor = False
    pi_qualification_limb = "none"

    if investor_type == "individual":
        if has_associate_written_share_agreement:
            counted_associate_joint_cents = (
                associate_joint_account_portfolio_cents * associate_written_share_bps
            ) // BPS_DENOMINATOR
        else:
            counted_associate_joint_cents = (
                associate_joint_account_portfolio_cents // associate_joint_holder_count
            )
        attributable_portfolio_cents = (
            own_portfolio_cents
            + family_joint_account_portfolio_cents
            + counted_associate_joint_cents
            + wholly_owned_ihc_portfolio_cents
        )
        pi_portfolio_threshold_cents = portfolio_threshold
        pi_total_assets_threshold_cents = None
        if attributable_portfolio_cents >= portfolio_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s5_individual_8m"
    elif investor_type == "trust_corporation":
        pi_portfolio_threshold_cents = None
        pi_total_assets_threshold_cents = total_assets_threshold
        if entity_total_assets_cents >= total_assets_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s4_trust_40m"
    elif investor_type == "corporation":
        pi_portfolio_threshold_cents = portfolio_threshold
        pi_total_assets_threshold_cents = total_assets_threshold
        if attributable_portfolio_cents >= portfolio_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s6_corp_8m_portfolio"
        elif entity_total_assets_cents >= total_assets_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s6_corp_40m_assets"
        elif (
            is_principal_investment_holding_corp and wholly_owned_by_qualified_pis
        ) or wholly_owns_parent_or_sub_of_qualified_corp_pi:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s6_pi_owned_ihc"
    else:  # partnership
        pi_portfolio_threshold_cents = portfolio_threshold
        pi_total_assets_threshold_cents = total_assets_threshold
        if attributable_portfolio_cents >= portfolio_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s7_partnership_8m_portfolio"
        elif entity_total_assets_cents >= total_assets_threshold:
            is_professional_investor = True
            pi_qualification_limb = "cap571d_s7_partnership_40m_assets"

    matched_sch17_safe_harbours: list[str] = []
    if evaluate_private_placement:
        if non_pi_offerees_12m_count == 0:
            matched_sch17_safe_harbours.append("pi_only")
        if non_pi_offerees_12m_count <= sch17_max_offerees:
            matched_sch17_safe_harbours.append("max_50_offerees")
        if min_subscription_per_investor_cents >= sch17_min_denomination:
            matched_sch17_safe_harbours.append("min_500k_denomination")
        if 0 < total_offer_consideration_12m_cents <= sch17_max_total_offer:
            matched_sch17_safe_harbours.append("max_5m_total_offer")
    prospectus_exempt = len(matched_sch17_safe_harbours) > 0

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": [
            "HKRules.Rules.SFC.PiPrivatePlacement.pi_real_estate_equity_strictly_excluded",
            "HKRules.Rules.SFC.PiPrivatePlacement.pi_s5_individual_aggregation_monotone_and_associate_bounded",
            "HKRules.Rules.SFC.PiPrivatePlacement.pi_s4_trust_corporation_requires_40m_assets_not_8m_portfolio",
            "HKRules.Rules.SFC.PiPrivatePlacement.pi_s6_pi_owned_ihc_qualifies_below_8m_and_40m",
            "HKRules.Rules.SFC.PiPrivatePlacement.cap32_sch17_pi_only_implies_max50_and_zero_offer_excluded",
        ],
        "assessment_date": assessment_date.isoformat(),
        "investor_type": investor_type,
        "real_estate_excluded_from_portfolio": True,
        "counted_associate_joint_cents": counted_associate_joint_cents,
        "attributable_portfolio_cents": attributable_portfolio_cents,
        "pi_portfolio_threshold_cents": pi_portfolio_threshold_cents,
        "pi_total_assets_threshold_cents": pi_total_assets_threshold_cents,
        "is_professional_investor": is_professional_investor,
        "pi_qualification_limb": pi_qualification_limb,
        "prospectus_exempt": prospectus_exempt,
        "matched_sch17_safe_harbours": matched_sch17_safe_harbours,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_pi_private_placement_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    assessment_date = req_iso_date(arguments.get("assessment_date"), "assessment_date")
    investor_type = req_enum(arguments, "investor_type", INVESTOR_TYPES)
    own_portfolio_cents = req_int(arguments, "own_portfolio_cents", default=0, min_val=0)
    real_estate_net_equity_cents = req_int(
        arguments, "real_estate_net_equity_cents", default=0, min_val=0
    )
    family_joint_account_portfolio_cents = req_int(
        arguments, "family_joint_account_portfolio_cents", default=0, min_val=0
    )
    associate_joint_account_portfolio_cents = req_int(
        arguments, "associate_joint_account_portfolio_cents", default=0, min_val=0
    )
    associate_joint_holder_count = req_int(
        arguments, "associate_joint_holder_count", default=2, min_val=2
    )
    has_associate_written_share_agreement = req_bool(
        arguments, "has_associate_written_share_agreement", default=False
    )
    associate_written_share_bps = req_int(
        arguments, "associate_written_share_bps", default=0, min_val=0, max_val=BPS_DENOMINATOR
    )
    wholly_owned_ihc_portfolio_cents = req_int(
        arguments, "wholly_owned_ihc_portfolio_cents", default=0, min_val=0
    )
    entity_total_assets_cents = req_int(
        arguments, "entity_total_assets_cents", default=0, min_val=0
    )
    is_principal_investment_holding_corp = req_bool(
        arguments, "is_principal_investment_holding_corp", default=False
    )
    wholly_owned_by_qualified_pis = req_bool(
        arguments, "wholly_owned_by_qualified_pis", default=False
    )
    wholly_owns_parent_or_sub_of_qualified_corp_pi = req_bool(
        arguments, "wholly_owns_parent_or_sub_of_qualified_corp_pi", default=False
    )
    evaluate_private_placement = req_bool(
        arguments, "evaluate_private_placement", default=True
    )
    non_pi_offerees_12m_count = req_int(
        arguments, "non_pi_offerees_12m_count", default=0, min_val=0
    )
    min_subscription_per_investor_cents = req_int(
        arguments, "min_subscription_per_investor_cents", default=0, min_val=0
    )
    total_offer_consideration_12m_cents = req_int(
        arguments, "total_offer_consideration_12m_cents", default=0, min_val=0
    )
    return eval_pi_private_placement(
        assessment_date=assessment_date,
        investor_type=investor_type,
        own_portfolio_cents=own_portfolio_cents,
        real_estate_net_equity_cents=real_estate_net_equity_cents,
        family_joint_account_portfolio_cents=family_joint_account_portfolio_cents,
        associate_joint_account_portfolio_cents=associate_joint_account_portfolio_cents,
        associate_joint_holder_count=associate_joint_holder_count,
        has_associate_written_share_agreement=has_associate_written_share_agreement,
        associate_written_share_bps=associate_written_share_bps,
        wholly_owned_ihc_portfolio_cents=wholly_owned_ihc_portfolio_cents,
        entity_total_assets_cents=entity_total_assets_cents,
        is_principal_investment_holding_corp=is_principal_investment_holding_corp,
        wholly_owned_by_qualified_pis=wholly_owned_by_qualified_pis,
        wholly_owns_parent_or_sub_of_qualified_corp_pi=wholly_owns_parent_or_sub_of_qualified_corp_pi,
        evaluate_private_placement=evaluate_private_placement,
        non_pi_offerees_12m_count=non_pi_offerees_12m_count,
        min_subscription_per_investor_cents=min_subscription_per_investor_cents,
        total_offer_consideration_12m_cents=total_offer_consideration_12m_cents,
    )


HANDLERS = {"hk_pi_private_placement_eval": handle_hk_pi_private_placement_eval}
