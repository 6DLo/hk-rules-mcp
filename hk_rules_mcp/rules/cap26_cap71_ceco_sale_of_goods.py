"""Clean-room Cap. 71 Control of Exemption Clauses & Cap. 26 Sale of Goods evaluator.

Covers:
- Cap. 71 Control of Exemption Clauses Ordinance (commenced 1990-12-01, Ord. No. 59 of 1989):
  - s. 3 & Sch. 2: requirement of reasonableness (5 statutory guidelines)
  - s. 4: dealing as consumer (s. 4(1)(c) private-use test applies to goods contracts only;
    s. 4(2) bars auction and competitive tender)
  - s. 7(1): business liability for death or personal injury from negligence cannot be excluded
  - s. 7(2): other business-liability negligence loss subject to reasonableness
  - s. 8: contract breach / standard written terms (contract term only) subject to reasonableness
  - s. 9: consumer indemnity contract term subject to reasonableness
  - s. 11(1)-(4): Cap. 26 s. 14 title unexcludable; ss. 15-17 void vs consumer, reasonableness B2B
  - s. 12(2)-(3): miscellaneous contracts passing possession/ownership of goods
  - s. 15(1) & Cap. 609 s. 20(3) (from 2011-06-01; predecessor Cap. 341 earlier): consumer
    future-dispute arbitration unenforceable absent post-dispute consent or election
  - s. 16(1)-(4): exempted/international supply contracts (contract terms only; literal text covers
    contractual liability under the contract, with independent tortious negligence caveat flagged)
  - s. 17(1): HK proper law only by choice excludes ss. 7-12 (decoupled from s. 15)
  - s. 17(2): foreign law overridden if evasive or HK-resident consumer with essential steps in HK
  - Sch. 1: para. 1(a)-(e) excludes ss. 7, 8, 9, 12 (not s. 11); paras. 2-3 maritime retains s. 7(1)
    and consumer protection; para. 4 employment retains ss. 7(1)-(2) in favour of the employee
- Cap. 26 Sale of Goods Ordinance:
  - s. 2(5): merchantable quality (Ord. No. 85 of 1994)
  - ss. 13(3), 14(1), 15, 16(2)-(3), 17, 56: implied conditions, s. 16(2)(b) actual pre-contract
    examination requirement, and s. 14(1) total failure of consideration non-downgrade
  - ss. 36, 37(1)-(2), (4)-(6), 38, 55, 57(1): s. 37(2) exam gate on s. 37(1) only, delivery gate,
    sub-sale carve-out, s. 38 no-return rule (unless otherwise agreed), and Cap. 71 interlock
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap26_cap71_ceco_sale_of_goods.json"
RULE_ID = "contract.cap26_cap71.ceco_sale_of_goods"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "exemption_clause_control",
    "consumer_arbitration_gate",
    "sogo_implied_terms_acceptance",
)

CLAIM_KINDS = (
    "death_personal_injury_negligence",
    "other_negligence_loss",
    "contract_breach_term",
    "consumer_indemnity",
    "sogo_s14_title",
    "sogo_s15_17_quality_desc_sample",
    "misc_goods_pass",
)

MECHANISMS = (
    "contract_term",
    "notice",
)

CONTRACT_CATEGORIES = (
    "standard_goods_or_services",
    "insurance",
    "land_interest",
    "intellectual_property",
    "company_formation_constitution",
    "securities_transfer",
    "marine_salvage_towage",
    "charterparty",
    "carriage_of_goods_by_ship_or_hovercraft",
    "employment_contract",
)

SOGO_BREACH_KINDS = (
    "none",
    "s14_title",
    "s15_description",
    "s16_2_merchantable_quality",
    "s16_3_fitness_for_purpose",
    "s17_sample",
)

MAX_AMOUNT_CENTS = 10**14
MAX_RETENTION_DAYS = 36500

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap71_ceco_commencement": "1990-12-01",
    "cap609_arbitration_commencement": "2011-06-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s4_auction_or_tender_bars_consumer",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s4_consumer_iff_conditions",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s7_1_death_pi_business_always_void",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s11_1_title_always_void_on_contract_term",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s11_2_consumer_cannot_exclude_s15_17",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s16_requires_contract_term_not_notice",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s17_1_excludes_ss7_12_decoupled_from_s15",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s15_consumer_arbitration_gate_iff",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.loss_conservation_when_decided",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s37_no_acceptance_without_exam_opportunity",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.s37_subsale_alone_blocks_inconsistent_act",
    "HKRules.Rules.Cap71.CecoSaleOfGoods.sogo_no_breach_always_no_remedy",
)

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "exemption_clause_control": frozenset(
        {
            "mode",
            "governing_date",
            "claim_kind",
            "mechanism",
            "contract_category",
            "buyer_is_business",
            "seller_is_business",
            "goods_ordinarily_private_use",
            "sale_by_auction_or_tender",
            "written_standard_terms",
            "claimant_is_employee",
            "international_supply_qualifies",
            "hk_law_only_by_choice",
            "foreign_choice_of_law",
            "foreign_choice_evades_ceco",
            "hk_consumer_essential_steps_in_hk",
            "claimed_loss_cents",
            "liability_cap_cents",
            "sch2_factors_met_count",
            "reasonableness_satisfied",
            "is_goods_contract",
            "is_independent_tort_negligence",
        }
    ),
    "consumer_arbitration_gate": frozenset(
        {
            "mode",
            "governing_date",
            "buyer_is_business",
            "seller_is_business",
            "goods_ordinarily_private_use",
            "sale_by_auction_or_tender",
            "foreign_choice_of_law",
            "foreign_choice_evades_ceco",
            "hk_consumer_essential_steps_in_hk",
            "post_dispute_written_consent",
            "consumer_invoked_arbitration",
            "is_goods_contract",
        }
    ),
    "sogo_implied_terms_acceptance": frozenset(
        {
            "mode",
            "governing_date",
            "sogo_breach_kind",
            "seller_is_business",
            "defect_drawn_to_attention_pre_contract",
            "pre_contract_exam_would_reveal",
            "purpose_made_known_and_relied",
            "bulk_corresponds_with_sample",
            "latent_unmerchantable_sample_defect",
            "goods_delivered",
            "buyer_previously_examined",
            "reasonable_exam_opportunity_given",
            "express_intimation_of_acceptance",
            "act_inconsistent_with_ownership",
            "sub_sale_or_disposition_only",
            "days_retained_without_rejection",
            "reasonable_time_days",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

_SS7_8_9_12_CLAIMS = frozenset(
    {
        "death_personal_injury_negligence",
        "other_negligence_loss",
        "contract_breach_term",
        "consumer_indemnity",
        "misc_goods_pass",
    }
)

_GOODS_CLAIMS = frozenset(
    {
        "sogo_s14_title",
        "sogo_s15_17_quality_desc_sample",
        "misc_goods_pass",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap26_cap71_ceco_sogo_eval",
        "description": (
            "Evaluates Hong Kong Cap. 71 Control of Exemption Clauses Ordinance (s. 7(1) absolute bar "
            "for business death/personal injury negligence, s. 4 dealing as consumer, ss. 7(2)/8/9/11/12 "
            "consumer vs B2B reasonableness gates, s. 15 consumer arbitration gate & Cap. 609 s. 20(3) / "
            "predecessor Cap. 341, s. 16 international supply contract terms, s. 17 choice-of-law routing, "
            "and Sch. 1 exclusions) and Cap. 26 Sale of Goods Ordinance implied terms & acceptance rules "
            "(ss. 2(5), 13(3), 14-17, 36-38, 55-57) using exact integer arithmetic (0 floats)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "governing_date"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: exemption_clause_control, consumer_arbitration_gate, or sogo_implied_terms_acceptance.",
                },
                "governing_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD (Cap. 71 commenced 1990-12-01; Cap. 609 commenced 2011-06-01).",
                },
                "claim_kind": {
                    "type": "string",
                    "enum": list(CLAIM_KINDS),
                    "description": "Liability head controlled under Cap. 71 ss. 7-12.",
                },
                "mechanism": {
                    "type": "string",
                    "enum": list(MECHANISMS),
                    "description": "Whether liability is excluded/restricted by contract_term or unilateral notice.",
                },
                "contract_category": {
                    "type": "string",
                    "enum": list(CONTRACT_CATEGORIES),
                    "description": "Contract category checked against Cap. 71 Sch. 1 paras. 1-4.",
                },
                "buyer_is_business": {
                    "type": "boolean",
                    "description": "True if buyer contracts in the course of a business or holds self out as doing so (Cap. 71 s. 4(1)(a)).",
                },
                "seller_is_business": {
                    "type": "boolean",
                    "description": "True if seller/relying party acts in the course of a business (Cap. 71 ss. 2(2), 4(1)(b); Cap. 26 s. 16).",
                },
                "goods_ordinarily_private_use": {
                    "type": "boolean",
                    "description": "True if goods are of a type ordinarily supplied for private use or consumption (Cap. 71 s. 4(1)(c), goods contracts only).",
                },
                "sale_by_auction_or_tender": {
                    "type": "boolean",
                    "description": "True for sale by auction or competitive tender, which bars consumer status (Cap. 71 s. 4(2)).",
                },
                "written_standard_terms": {
                    "type": "boolean",
                    "description": "True if party deals on the other's written standard terms of business (Cap. 71 s. 8(1)).",
                },
                "claimant_is_employee": {
                    "type": "boolean",
                    "description": "Required for employment_contract: true if claimant is the employee (Cap. 71 Sch. 1 para. 4).",
                },
                "international_supply_qualifies": {
                    "type": "boolean",
                    "description": "True if contract meets Cap. 71 s. 16(3)-(4) exempted/international supply criteria.",
                },
                "hk_law_only_by_choice": {
                    "type": "boolean",
                    "description": "True if Hong Kong law is proper law only by choice of parties (Cap. 71 s. 17(1), ss. 7-12 only).",
                },
                "foreign_choice_of_law": {
                    "type": "boolean",
                    "description": "True if contract applies or purports to apply non-Hong Kong law (Cap. 71 s. 17(2)).",
                },
                "foreign_choice_evades_ceco": {
                    "type": "boolean",
                    "description": "True if foreign law term was imposed wholly or mainly to evade Cap. 71 (s. 17(2)(a)). Requires foreign_choice_of_law=true.",
                },
                "hk_consumer_essential_steps_in_hk": {
                    "type": "boolean",
                    "description": "True if HK-resident consumer took essential contract steps in HK (s. 17(2)(b)). Requires foreign_choice_of_law=true.",
                },
                "claimed_loss_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Total claimed loss in exact integer HK cents.",
                },
                "liability_cap_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Optional contractual liability cap in integer HK cents; omit for total exclusion.",
                },
                "sch2_factors_met_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 5,
                    "description": "Optional count (0-5) of Cap. 71 Sch. 2 reasonableness guidelines satisfied.",
                },
                "reasonableness_satisfied": {
                    "type": "boolean",
                    "description": "Optional judicial/assessed determination of Cap. 71 s. 3 reasonableness; omit for subject_to_reasonableness.",
                },
                "is_goods_contract": {
                    "type": "boolean",
                    "description": "Optional (default true): true for sale/hire-purchase/s. 12 goods contracts; false for pure service contracts where Cap. 71 s. 4(1)(c) does not apply.",
                },
                "is_independent_tort_negligence": {
                    "type": "boolean",
                    "description": "Optional (default false, negligence claims only): true for independent tortious negligence outside s. 16(1) contractual liability.",
                },
                "post_dispute_written_consent": {
                    "type": "boolean",
                    "description": "True if consumer gave written consent after dispute arose (Cap. 71 s. 15(1)(a)).",
                },
                "consumer_invoked_arbitration": {
                    "type": "boolean",
                    "description": "True if consumer had recourse to arbitration personally (Cap. 71 s. 15(1)(b)).",
                },
                "sogo_breach_kind": {
                    "type": "string",
                    "enum": list(SOGO_BREACH_KINDS),
                    "description": "Cap. 26 implied condition allegedly breached (none, s14_title, s15_description, s16_2_merchantable_quality, s16_3_fitness_for_purpose, s17_sample).",
                },
                "defect_drawn_to_attention_pre_contract": {
                    "type": "boolean",
                    "description": "True if defect was specifically drawn to buyer's attention before contract (Cap. 26 s. 16(2)(a)).",
                },
                "pre_contract_exam_would_reveal": {
                    "type": "boolean",
                    "description": "True if pre-contract examination ought to reveal the defect; excuses s. 16(2)(b) only when buyer_previously_examined is also true.",
                },
                "purpose_made_known_and_relied": {
                    "type": "boolean",
                    "description": "True if buyer made known particular purpose and reasonably relied on seller's skill/judgment (Cap. 26 s. 16(3)).",
                },
                "bulk_corresponds_with_sample": {
                    "type": "boolean",
                    "description": "True if bulk corresponds with sample in quality (Cap. 26 s. 17(2)(a)).",
                },
                "latent_unmerchantable_sample_defect": {
                    "type": "boolean",
                    "description": "True if defect renders goods unmerchantable and is not apparent on reasonable sample examination (Cap. 26 s. 17(2)(c)).",
                },
                "goods_delivered": {
                    "type": "boolean",
                    "description": "True if goods have been delivered to the buyer (required for Cap. 26 s. 37 deemed acceptance and s. 38 return assessment).",
                },
                "buyer_previously_examined": {
                    "type": "boolean",
                    "description": "True if buyer examined the goods before contract (Cap. 26 ss. 16(2)(b), 37(2)).",
                },
                "reasonable_exam_opportunity_given": {
                    "type": "boolean",
                    "description": "True if buyer received a reasonable opportunity to examine goods on delivery (Cap. 26 ss. 36, 37(2)).",
                },
                "express_intimation_of_acceptance": {
                    "type": "boolean",
                    "description": "True if buyer intimated acceptance to the seller (Cap. 26 s. 37(1)(a)).",
                },
                "act_inconsistent_with_ownership": {
                    "type": "boolean",
                    "description": "True if buyer performed an act inconsistent with seller's ownership (Cap. 26 s. 37(1)(b)).",
                },
                "sub_sale_or_disposition_only": {
                    "type": "boolean",
                    "description": "True if inconsistent act consists only of delivery under sub-sale/disposition (Cap. 26 s. 37(6)).",
                },
                "days_retained_without_rejection": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_RETENTION_DAYS,
                    "description": "Days buyer retained delivered goods without intimating rejection (Cap. 26 s. 37(4)).",
                },
                "reasonable_time_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_RETENTION_DAYS,
                    "description": "Caller-supplied reasonable time benchmark in days taking s. 37(5) exam opportunity into account (question of fact, s. 58).",
                },
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string")
    if len(raw) != 10 or not _CANONICAL_ISO_RE.fullmatch(raw):
        raise ValueError(f"{field} must match canonical YYYY-MM-DD without whitespace")
    d = req_iso_date(raw, field)
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    if not (1900 <= d.year <= 2100):
        raise ValueError(f"{field} year must be within 1900..2100")
    return d


def _req_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int:
    val = req_int(arguments, field)
    if val < lo or val > hi:
        raise ValueError(f"{field} must be between {lo} and {hi}")
    return val


def _opt_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int | None:
    if field not in arguments:
        return None
    return _req_bounded_int(arguments, field, lo, hi)


def _req_strict_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments:
        raise ValueError(f"{field} is required")
    return req_bool(arguments, field, default=False)


def _opt_strict_bool(arguments: dict[str, Any], field: str) -> bool | None:
    if field not in arguments:
        return None
    return req_bool(arguments, field, default=False)


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"{k} cannot be null")
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    cross_mode = sorted(set(arguments.keys()) - _ALLOWED_BY_MODE[mode])
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _base_result(
    *,
    mode: str,
    regime_applied: str,
    governing_date: dt.date,
    cap71_in_force: bool,
    statutory_citation: str,
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": regime_applied,
        "mode": mode,
        "governing_date": governing_date.isoformat(),
        "cap71_in_force": cap71_in_force,
        "statutory_citation": statutory_citation,
        "deals_as_consumer": None,
        "clause_outcome": None,
        "clause_effective": None,
        "reasonableness_gate_required": None,
        "reasonableness_satisfied": None,
        "schedule2_guideline_count": None,
        "sch2_factors_met_count": None,
        "s16_death_pi_caveat": None,
        "claimed_loss_cents": None,
        "liability_cap_cents": None,
        "enforceable_cap_cents": None,
        "recoverable_loss_cents": None,
        "effective_exclusion_cents": None,
        "arbitration_clause_enforceable": None,
        "sogo_breach_kind": None,
        "implied_term_breached": None,
        "exam_gate_met": None,
        "goods_accepted": None,
        "buyer_may_reject": None,
        "buyer_bound_to_return": None,
        "available_remedy": None,
        "cap71_s57_interlock": None,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _deals_as_consumer(
    *,
    buyer_is_business: bool,
    seller_is_business: bool,
    goods_ordinarily_private_use: bool,
    is_goods_contract: bool,
    sale_by_auction_or_tender: bool,
) -> bool:
    return (
        (not buyer_is_business)
        and seller_is_business
        and ((not is_goods_contract) or goods_ordinarily_private_use)
        and (not sale_by_auction_or_tender)
    )


def _compute_loss_split(claimed_loss_cents: int, liability_cap_cents: int | None) -> tuple[int, int]:
    if liability_cap_cents is None:
        return 0, claimed_loss_cents
    capped = min(claimed_loss_cents, liability_cap_cents)
    return capped, claimed_loss_cents - capped


def _eval_exemption_clause_control(
    arguments: dict[str, Any],
    governing_date: dt.date,
    cap71_in_force: bool,
    facts: dict[str, Any],
) -> dict[str, Any]:
    params = facts["ceco_parameters"]
    sch2_total = int(params["schedule2_guideline_count"])
    sch1_excluded = frozenset(params["sch1_ss7_8_9_12_excluded"])
    sch1_maritime = frozenset(params["sch1_maritime_consumer_retained"])
    sch1_employment = frozenset(params["sch1_employment_employee_protected"])

    claim_kind = req_enum(arguments, "claim_kind", CLAIM_KINDS)
    mechanism = req_enum(arguments, "mechanism", MECHANISMS)
    category = req_enum(arguments, "contract_category", CONTRACT_CATEGORIES)
    buyer_biz = _req_strict_bool(arguments, "buyer_is_business")
    seller_biz = _req_strict_bool(arguments, "seller_is_business")
    private_use = _req_strict_bool(arguments, "goods_ordinarily_private_use")
    auction_tender = _req_strict_bool(arguments, "sale_by_auction_or_tender")
    written_std = _req_strict_bool(arguments, "written_standard_terms")
    claimant_emp_opt = _opt_strict_bool(arguments, "claimant_is_employee")
    intl_qual = _req_strict_bool(arguments, "international_supply_qualifies")
    hk_choice_only = _req_strict_bool(arguments, "hk_law_only_by_choice")
    foreign_law = _req_strict_bool(arguments, "foreign_choice_of_law")
    evades_opt = _opt_strict_bool(arguments, "foreign_choice_evades_ceco")
    hk_steps_opt = _opt_strict_bool(arguments, "hk_consumer_essential_steps_in_hk")
    claimed_loss = _req_bounded_int(arguments, "claimed_loss_cents", 0, MAX_AMOUNT_CENTS)
    cap_opt = _opt_bounded_int(arguments, "liability_cap_cents", 0, MAX_AMOUNT_CENTS)
    sch2_met = _opt_bounded_int(arguments, "sch2_factors_met_count", 0, sch2_total)
    reas_sat_opt = _opt_strict_bool(arguments, "reasonableness_satisfied")
    is_goods_opt = _opt_strict_bool(arguments, "is_goods_contract")
    indep_tort_opt = _opt_strict_bool(arguments, "is_independent_tort_negligence")

    if hk_choice_only and foreign_law:
        raise ValueError("hk_law_only_by_choice and foreign_choice_of_law cannot both be true")
    if not foreign_law and (evades_opt is not None or hk_steps_opt is not None):
        raise ValueError(
            "foreign_choice_evades_ceco and hk_consumer_essential_steps_in_hk require foreign_choice_of_law=true"
        )
    if category in sch1_employment:
        if claimant_emp_opt is None:
            raise ValueError("claimant_is_employee is required for contract_category='employment_contract'")
        claimant_is_emp = claimant_emp_opt
    else:
        if claimant_emp_opt is not None:
            raise ValueError("claimant_is_employee is only valid for contract_category='employment_contract'")
        claimant_is_emp = False

    if claim_kind in _GOODS_CLAIMS and is_goods_opt is False:
        raise ValueError("is_goods_contract cannot be false for sale or supply of goods claims")
    is_goods = True if is_goods_opt is None else is_goods_opt

    if claim_kind not in ("death_personal_injury_negligence", "other_negligence_loss"):
        if indep_tort_opt is not None:
            raise ValueError("is_independent_tort_negligence is only valid for negligence claim kinds")
        is_indep_tort = False
    else:
        is_indep_tort = False if indep_tort_opt is None else indep_tort_opt

    evades = False if evades_opt is None else evades_opt
    hk_steps = False if hk_steps_opt is None else hk_steps_opt

    consumer = _deals_as_consumer(
        buyer_is_business=buyer_biz,
        seller_is_business=seller_biz,
        goods_ordinarily_private_use=private_use,
        is_goods_contract=is_goods,
        sale_by_auction_or_tender=auction_tender,
    )

    s16_caveat = False
    reas_req = False
    outcome = ""
    effective: bool | None = None
    citation = ""

    if not cap71_in_force:
        outcome = "not_controlled_pre_cap71"
        effective = True
        citation = "Pre-Cap. 71 common law (before 1990-12-01)"
    elif foreign_law and not (evades or (consumer and hk_steps)):
        outcome = "permitted_outside_ceco_scope"
        effective = True
        citation = "Cap. 71 s. 17(2) (foreign law governs; no evasion or HK consumer steps)"
    elif hk_choice_only:
        outcome = "permitted_s17_1_hk_by_choice"
        effective = True
        citation = "Cap. 71 s. 17(1) (ss. 7-12 excluded where HK law applies only by choice)"
    elif (category in sch1_excluded) and (claim_kind in _SS7_8_9_12_CLAIMS):
        outcome = "permitted_excluded_by_sch1"
        effective = True
        citation = "Cap. 71 Sch. 1 para. 1 (ss. 7, 8, 9 and 12 excluded)"
    elif (
        (category in sch1_maritime)
        and (claim_kind in _SS7_8_9_12_CLAIMS)
        and (claim_kind != "death_personal_injury_negligence")
        and (not consumer)
    ):
        outcome = "permitted_excluded_by_sch1"
        effective = True
        citation = "Cap. 71 Sch. 1 paras. 2-3 (maritime non-consumer excluded except s. 7(1))"
    elif (
        (category in sch1_employment)
        and (claim_kind in ("death_personal_injury_negligence", "other_negligence_loss"))
        and (not claimant_is_emp)
    ):
        outcome = "permitted_excluded_by_sch1"
        effective = True
        citation = "Cap. 71 Sch. 1 para. 4 (ss. 7(1)-(2) operate only in favour of employee)"
    elif intl_qual and mechanism == "contract_term" and not is_indep_tort:
        outcome = "permitted_s16_international_supply"
        effective = True
        s16_caveat = claim_kind == "death_personal_injury_negligence"
        citation = "Cap. 71 s. 16(1)-(2) (exempted/international supply contract term)"
    elif claim_kind == "death_personal_injury_negligence":
        if not seller_biz:
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 ss. 2(2), 7(1) (non-business liability outside s. 7)"
        else:
            outcome = "void_absolute_bar"
            effective = False
            s16_caveat = intl_qual and mechanism == "contract_term" and is_indep_tort
            citation = (
                "Cap. 71 s. 7(1) (independent tortious negligence outside s. 16(1) contract liability)"
                if s16_caveat
                else "Cap. 71 s. 7(1)"
            )
    elif claim_kind == "other_negligence_loss":
        if not seller_biz:
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 ss. 2(2), 7(2) (non-business liability outside s. 7)"
        else:
            reas_req = True
            citation = "Cap. 71 s. 7(2)"
    elif claim_kind == "contract_breach_term":
        if mechanism != "contract_term":
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 s. 8(2) (contract term only)"
        elif consumer or (seller_biz and written_std):
            reas_req = True
            citation = "Cap. 71 s. 8(1)-(2)"
        else:
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 s. 8(1) (neither consumer nor written standard terms)"
    elif claim_kind == "consumer_indemnity":
        if consumer and mechanism == "contract_term":
            reas_req = True
            citation = "Cap. 71 s. 9(1)"
        else:
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 s. 9(1) (consumer contract term only)"
    elif claim_kind == "sogo_s14_title":
        if mechanism == "contract_term":
            outcome = "void_absolute_bar"
            effective = False
            citation = "Cap. 71 s. 11(1), (4) & Cap. 26 s. 14"
        else:
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 s. 11(1) (contract term only)"
    elif claim_kind == "sogo_s15_17_quality_desc_sample":
        if mechanism != "contract_term":
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 s. 11(2)-(3) (contract term only)"
        elif consumer:
            outcome = "void_consumer_protection"
            effective = False
            citation = "Cap. 71 s. 11(2), (4) & Cap. 26 ss. 15-17"
        else:
            reas_req = True
            citation = "Cap. 71 s. 11(3)-(4) & Cap. 26 ss. 15-17"
    else:  # misc_goods_pass
        if (not seller_biz) or mechanism != "contract_term":
            outcome = "permitted_outside_ceco_scope"
            effective = True
            citation = "Cap. 71 ss. 2(2), 12 (business contract term only)"
        elif consumer:
            outcome = "void_consumer_protection"
            effective = False
            citation = "Cap. 71 s. 12(2)"
        else:
            reas_req = True
            citation = "Cap. 71 s. 12(3)"

    if reas_req:
        if reas_sat_opt is None:
            outcome = "subject_to_reasonableness"
            effective = None
        elif reas_sat_opt:
            outcome = "effective_reasonable"
            effective = True
        else:
            outcome = "void_unreasonable"
            effective = False

    if effective is None:
        enf_cap: int | None = None
        rec_loss: int | None = None
        eff_excl: int | None = None
    elif effective:
        rec, excl = _compute_loss_split(claimed_loss, cap_opt)
        enf_cap = cap_opt
        rec_loss = rec
        eff_excl = excl
    else:
        enf_cap = None
        rec_loss = claimed_loss
        eff_excl = 0

    regime = "cap71_ceco_post_1990" if cap71_in_force else "pre_cap71_common_law"
    res = _base_result(
        mode="exemption_clause_control",
        regime_applied=regime,
        governing_date=governing_date,
        cap71_in_force=cap71_in_force,
        statutory_citation=citation,
    )
    res["deals_as_consumer"] = consumer
    res["clause_outcome"] = outcome
    res["clause_effective"] = effective
    res["reasonableness_gate_required"] = reas_req
    res["reasonableness_satisfied"] = reas_sat_opt if reas_req else None
    res["schedule2_guideline_count"] = sch2_total
    res["sch2_factors_met_count"] = sch2_met
    res["s16_death_pi_caveat"] = s16_caveat
    res["claimed_loss_cents"] = claimed_loss
    res["liability_cap_cents"] = cap_opt
    res["enforceable_cap_cents"] = enf_cap
    res["recoverable_loss_cents"] = rec_loss
    res["effective_exclusion_cents"] = eff_excl
    return res


def _eval_consumer_arbitration_gate(
    arguments: dict[str, Any],
    governing_date: dt.date,
    cap71_in_force: bool,
    cap609_in_force: bool,
) -> dict[str, Any]:
    buyer_biz = _req_strict_bool(arguments, "buyer_is_business")
    seller_biz = _req_strict_bool(arguments, "seller_is_business")
    private_use = _req_strict_bool(arguments, "goods_ordinarily_private_use")
    auction_tender = _req_strict_bool(arguments, "sale_by_auction_or_tender")
    foreign_law = _req_strict_bool(arguments, "foreign_choice_of_law")
    evades_opt = _opt_strict_bool(arguments, "foreign_choice_evades_ceco")
    hk_steps_opt = _opt_strict_bool(arguments, "hk_consumer_essential_steps_in_hk")
    post_consent = _req_strict_bool(arguments, "post_dispute_written_consent")
    consumer_invoked = _req_strict_bool(arguments, "consumer_invoked_arbitration")
    is_goods_opt = _opt_strict_bool(arguments, "is_goods_contract")

    if not foreign_law and (evades_opt is not None or hk_steps_opt is not None):
        raise ValueError(
            "foreign_choice_evades_ceco and hk_consumer_essential_steps_in_hk require foreign_choice_of_law=true"
        )
    evades = False if evades_opt is None else evades_opt
    hk_steps = False if hk_steps_opt is None else hk_steps_opt
    is_goods = True if is_goods_opt is None else is_goods_opt

    consumer = _deals_as_consumer(
        buyer_is_business=buyer_biz,
        seller_is_business=seller_biz,
        goods_ordinarily_private_use=private_use,
        is_goods_contract=is_goods,
        sale_by_auction_or_tender=auction_tender,
    )

    arb_statute = "Cap. 609 s. 20(3)" if cap609_in_force else "predecessor Cap. 341"

    if not cap71_in_force:
        enforceable = True
        outcome = "not_controlled_pre_cap71"
        citation = "Pre-Cap. 71 common law (before 1990-12-01); Cap. 341 arbitration"
    elif foreign_law and not (evades or (consumer and hk_steps)):
        enforceable = True
        outcome = "permitted_outside_ceco_scope"
        citation = "Cap. 71 s. 17(2) (foreign law governs; no evasion or HK consumer steps)"
    elif not consumer:
        enforceable = True
        outcome = "enforceable_non_consumer"
        citation = f"Cap. 71 s. 15(1) & {arb_statute}"
    elif post_consent or consumer_invoked:
        enforceable = True
        outcome = "enforceable_consumer_consent_or_election"
        citation = f"Cap. 71 s. 15(1)(a)-(b) & {arb_statute}"
    else:
        enforceable = False
        outcome = "unenforceable_against_consumer"
        citation = f"Cap. 71 s. 15(1) & {arb_statute}"

    regime = "cap71_ceco_post_1990" if cap71_in_force else "pre_cap71_common_law"
    res = _base_result(
        mode="consumer_arbitration_gate",
        regime_applied=regime,
        governing_date=governing_date,
        cap71_in_force=cap71_in_force,
        statutory_citation=citation,
    )
    res["deals_as_consumer"] = consumer
    res["clause_outcome"] = outcome
    res["clause_effective"] = enforceable
    res["arbitration_clause_enforceable"] = enforceable
    return res


def _eval_sogo_implied_terms_acceptance(
    arguments: dict[str, Any],
    governing_date: dt.date,
    cap71_in_force: bool,
) -> dict[str, Any]:
    breach_kind = req_enum(arguments, "sogo_breach_kind", SOGO_BREACH_KINDS)
    seller_biz = _req_strict_bool(arguments, "seller_is_business")
    defect_disclosed = _req_strict_bool(arguments, "defect_drawn_to_attention_pre_contract")
    exam_reveals = _req_strict_bool(arguments, "pre_contract_exam_would_reveal")
    purpose_relied = _req_strict_bool(arguments, "purpose_made_known_and_relied")
    bulk_matches = _req_strict_bool(arguments, "bulk_corresponds_with_sample")
    latent_defect = _req_strict_bool(arguments, "latent_unmerchantable_sample_defect")
    delivered = _req_strict_bool(arguments, "goods_delivered")
    prev_exam = _req_strict_bool(arguments, "buyer_previously_examined")
    exam_opp = _req_strict_bool(arguments, "reasonable_exam_opportunity_given")
    express_acc = _req_strict_bool(arguments, "express_intimation_of_acceptance")
    inconsistent_act = _req_strict_bool(arguments, "act_inconsistent_with_ownership")
    sub_sale_only = _req_strict_bool(arguments, "sub_sale_or_disposition_only")
    days_retained = _req_bounded_int(arguments, "days_retained_without_rejection", 0, MAX_RETENTION_DAYS)
    reasonable_days = _req_bounded_int(arguments, "reasonable_time_days", 1, MAX_RETENTION_DAYS)

    if breach_kind == "none":
        breached = False
    elif breach_kind == "s14_title":
        breached = True
    elif breach_kind == "s15_description":
        breached = True
    elif breach_kind == "s16_2_merchantable_quality":
        breached = seller_biz and (not defect_disclosed) and not (prev_exam and exam_reveals)
    elif breach_kind == "s16_3_fitness_for_purpose":
        breached = seller_biz and purpose_relied
    else:  # s17_sample
        breached = (not bulk_matches) or latent_defect

    exam_gate_met = prev_exam or exam_opp
    inconsistent_triggers = delivered and inconsistent_act and (not sub_sale_only) and exam_gate_met
    express_triggers = delivered and express_acc and exam_gate_met
    lapse_triggers = delivered and (days_retained > reasonable_days)
    accepted = express_triggers or inconsistent_triggers or lapse_triggers

    if not breached:
        remedy = "no_breach"
        may_reject = False
    elif breach_kind == "s14_title":
        remedy = "rescission_total_failure"
        may_reject = True
    elif accepted:
        remedy = "damages_only_warranty_s13_3"
        may_reject = False
    else:
        remedy = "reject_and_damages"
        may_reject = True

    bound_to_return: bool | None = False if (delivered and may_reject) else None

    s57_ref = "57(1)" if cap71_in_force else "57(1) (pre-Cap. 71)"
    if breach_kind == "s14_title":
        citation = f"Cap. 26 ss. 14(1), 36-38, 56, {s57_ref} (total failure of consideration)"
    elif breach_kind == "s15_description":
        citation = f"Cap. 26 ss. 13(3), 15, 36-38, 55, {s57_ref}"
    elif breach_kind == "s16_2_merchantable_quality":
        citation = f"Cap. 26 ss. 2(5), 13(3), 16(2), 36-38, 55, {s57_ref}"
    elif breach_kind == "s16_3_fitness_for_purpose":
        citation = f"Cap. 26 ss. 13(3), 16(3), 36-38, 55, {s57_ref}"
    elif breach_kind == "s17_sample":
        citation = f"Cap. 26 ss. 13(3), 17, 36-38, 55, {s57_ref}"
    else:
        citation = f"Cap. 26 ss. 36-38, {s57_ref}"

    regime = "cap26_with_cap71_interlock" if cap71_in_force else "cap26_pre_cap71"
    res = _base_result(
        mode="sogo_implied_terms_acceptance",
        regime_applied=regime,
        governing_date=governing_date,
        cap71_in_force=cap71_in_force,
        statutory_citation=citation,
    )
    res["sogo_breach_kind"] = breach_kind
    res["implied_term_breached"] = breached
    res["exam_gate_met"] = exam_gate_met
    res["goods_accepted"] = accepted
    res["buyer_may_reject"] = may_reject
    res["buyer_bound_to_return"] = bound_to_return
    res["available_remedy"] = remedy
    res["cap71_s57_interlock"] = cap71_in_force
    return res


def eval_cap26_cap71_ceco_sogo(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    governing_date = _parse_strict_iso(arguments.get("governing_date"), "governing_date")
    facts = load_fact_json(FACT_FILE)
    cap71_cutoff = dt.date.fromisoformat(str(facts["cutoffs"]["cap71_commencement"]))
    cap609_cutoff = dt.date.fromisoformat(str(facts["cutoffs"]["cap609_commencement"]))
    cap71_in_force = governing_date >= cap71_cutoff
    cap609_in_force = governing_date >= cap609_cutoff

    if mode == "exemption_clause_control":
        return _eval_exemption_clause_control(arguments, governing_date, cap71_in_force, facts)
    if mode == "consumer_arbitration_gate":
        return _eval_consumer_arbitration_gate(arguments, governing_date, cap71_in_force, cap609_in_force)
    return _eval_sogo_implied_terms_acceptance(arguments, governing_date, cap71_in_force)


HANDLERS = {
    "hk_cap26_cap71_ceco_sogo_eval": eval_cap26_cap71_ceco_sogo,
}
