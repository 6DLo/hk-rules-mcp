"""Cap. 338 Small Claims Tribunal HK$75,000 Jurisdiction Gate & Cap. 338B 4-Tier Filing Fee plugin."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

FACT_FILE = "facts/cap338_sct.json"
PERMITTED_CAUSES = (
    "debt",
    "service_charge",
    "property_damage",
    "goods_sold",
    "consumer_claim",
)
EXCLUDED_CAUSES = (
    "labour_dispute",
    "land_possession",
    "maintenance_alimony",
    "defamation",
)
ALL_CAUSES = PERMITTED_CAUSES + EXCLUDED_CAUSES
SCT_CEILING_CENTS = 7_500_000
WITNESS_SUMMONS_FEE_CENTS = 3_300

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_small_claims_eval",
        "description": (
            "Deterministic Hong Kong Cap. 338 Small Claims Tribunal (SCT) HK$75,000 jurisdiction "
            "gate (s.8 anti-splitting ban, s.9 excess abandonment, excluded labour/land/alimony/defamation "
            "causes, and s.19 legal representation bar) plus Cap. 338B 4-tier filing fees "
            "(<=HK$5k: HK$20; >HK$5k..25k: HK$40; >HK$25k..50k: HK$70; >HK$50k..75k: HK$120) and "
            "HK$33 witness summons fees."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "claim_amount_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Principal claim amount in exact HK cents (> 0).",
                },
                "cause_of_action": {
                    "type": "string",
                    "enum": list(ALL_CAUSES),
                    "description": "Subject-matter category under Cap. 338 Schedule.",
                },
                "abandon_excess_to_75k": {
                    "type": "boolean",
                    "description": "True if claimant explicitly abandons excess above HK$75,000 under Cap. 338 s.9.",
                },
                "is_split_from_larger_cause": {
                    "type": "boolean",
                    "description": "True if claim was split/divided from a single >HK$75,000 cause of action (prohibited by Cap. 338 s.8).",
                },
                "witness_summons_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100,
                    "description": "Optional count of witness summonses issued (+HK$33 = 3,300 cents each under Cap. 338B).",
                },
            },
            "required": ["claim_amount_cents", "cause_of_action"],
        },
    }
]


def _filing_fee_for_cents(effective_cents: int, tiers: list[dict[str, Any]]) -> int:
    for row in tiers:
        if effective_cents <= int(row["max_claim_cents"]):
            return int(row["filing_fee_cents"])
    return int(tiers[-1]["filing_fee_cents"])


def eval_small_claims(
    *,
    claim_amount_cents: int,
    cause_of_action: str,
    abandon_excess_to_75k: bool = False,
    is_split_from_larger_cause: bool = False,
    witness_summons_count: int = 0,
) -> dict[str, Any]:
    if cause_of_action not in ALL_CAUSES:
        raise ValueError(f"Unsupported cause_of_action: {cause_of_action!r}")
    if claim_amount_cents <= 0:
        raise ValueError("claim_amount_cents must be a positive integer.")
    if witness_summons_count < 0 or witness_summons_count > 100:
        raise ValueError("witness_summons_count must be in 0..100.")

    schedule = load_fact_json(FACT_FILE)
    ceiling = int(schedule["monetary_ceiling_cents"])

    within_jurisdiction = True
    disqualification_reason: str | None = None
    if cause_of_action in EXCLUDED_CAUSES:
        within_jurisdiction = False
        disqualification_reason = f"excluded_cause_of_action:{cause_of_action}"
    elif is_split_from_larger_cause:
        within_jurisdiction = False
        disqualification_reason = "prohibited_claim_splitting_s8"
    elif claim_amount_cents > ceiling and not abandon_excess_to_75k:
        within_jurisdiction = False
        disqualification_reason = "exceeds_75k_ceiling_without_s9_abandonment"

    if within_jurisdiction:
        effective_claim_cents = min(claim_amount_cents, ceiling)
        abandoned_excess_cents = max(0, claim_amount_cents - ceiling)
        filing_fee_cents = _filing_fee_for_cents(effective_claim_cents, schedule["filing_fee_tiers"])
        witness_summons_fee_cents = witness_summons_count * int(schedule["witness_summons_fee_cents"])
        total_initial_fee_cents = filing_fee_cents + witness_summons_fee_cents
    else:
        effective_claim_cents = 0
        abandoned_excess_cents = 0
        filing_fee_cents = 0
        witness_summons_fee_cents = 0
        total_initial_fee_cents = 0

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap338.sct.jurisdiction_and_fees",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap338.SmallClaims.sct_claim_conservation_and_75k_ceiling",
            "HKRules.Rules.Cap338.SmallClaims.s8_anti_splitting_overrides_s9_abandonment",
            "HKRules.Rules.Cap338.SmallClaims.cap338b_filing_fee_monotone_and_bounded",
            "HKRules.Rules.Cap338.SmallClaims.s9_abandonment_rescues_over_75k_at_max_tier",
            "HKRules.Rules.Cap338.SmallClaims.s19_legal_representation_unconditionally_false",
        ],
        "regime_applied": (
            "Cap. 338 Small Claims Tribunal HK$75,000 Jurisdiction & Cap. 338B 4-Tier Filing Fees "
            "(5k / 25k / 50k / 75k -> HK$20 / HK$40 / HK$70 / HK$120)"
        ),
        "within_jurisdiction": within_jurisdiction,
        "disqualification_reason": disqualification_reason,
        "claim_amount_cents": claim_amount_cents,
        "effective_claim_cents": effective_claim_cents,
        "abandoned_excess_cents": abandoned_excess_cents,
        "filing_fee_cents": filing_fee_cents,
        "filing_fee_hkd": format_hkd(filing_fee_cents),
        "witness_summons_fee_cents": witness_summons_fee_cents,
        "total_initial_fee_cents": total_initial_fee_cents,
        "total_initial_fee_hkd": format_hkd(total_initial_fee_cents),
        "legal_representation_permitted": False,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if within_jurisdiction and (
        (300_000 < effective_claim_cents <= 500_000)
        or (1_700_000 < effective_claim_cents <= 2_500_000)
        or (3_300_000 < effective_claim_cents <= 5_000_000)
        or effective_claim_cents > 5_000_000
    ):
        res["stale_weight_warning"] = (
            "Current Cap. 338 / Cap. 338B brackets are HK$5,000 / HK$25,000 / HK$50,000 / HK$75,000 "
            "(HK$20 / HK$40 / HK$70 / HK$120), replacing repealed pre-2018 3k/17k/33k/50k cutoffs."
        )
    return res


def handle_hk_small_claims_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    claim_cents = req_int(arguments, "claim_amount_cents", min_val=1)
    cause = req_enum(arguments, "cause_of_action", ALL_CAUSES)
    abandon = req_bool(arguments, "abandon_excess_to_75k", default=False)
    split = req_bool(arguments, "is_split_from_larger_cause", default=False)
    witnesses = req_int(arguments, "witness_summons_count", default=0, min_val=0, max_val=100)
    return eval_small_claims(
        claim_amount_cents=claim_cents,
        cause_of_action=cause,
        abandon_excess_to_75k=abandon,
        is_split_from_larger_cause=split,
        witness_summons_count=witnesses,
    )


HANDLERS = {"hk_small_claims_eval": handle_hk_small_claims_eval}
