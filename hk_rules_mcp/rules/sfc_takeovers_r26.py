"""Clean-room HK SFC Code on Takeovers and Mergers Rule 26.1 Mandatory General Offer Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_int,
    req_iso_date,
)

PACK = "securities"
FACT_FILE = "facts/sfc_takeovers_r26.json"
RULE_ID = "sfc.takeovers_code.rule_26_1_mgo"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.TakeoversR26.regime_routing_cutoff_2001_10_19",
    "HKRules.Rules.SFC.TakeoversR26.below_threshold_mgo_iff_crosses_trigger",
    "HKRules.Rules.SFC.TakeoversR26.creeper_band_includes_exact_50pct_and_checks_trailing_low",
    "HKRules.Rules.SFC.TakeoversR26.over_50pct_unconditional_control_never_triggers",
    "HKRules.Rules.SFC.TakeoversR26.note_11_disposal_reset_soundness_and_clamping",
    "HKRules.Rules.SFC.TakeoversR26.note_11_lower_trailing_low_monotonic_trigger",
    "HKRules.Rules.SFC.TakeoversR26.whitewash_waiver_invariance_on_raw_mgo",
    "HKRules.Rules.SFC.TakeoversR26.max_additional_shares_exact_without_mgo",
    "HKRules.Rules.SFC.TakeoversR26.zero_acquisition_never_triggers_mgo",
    "HKRules.Rules.SFC.TakeoversR26.concert_party_dual_input_equivalence",
    "HKRules.Rules.SFC.TakeoversR26.bps_and_headroom_bounds",
)

MAX_SHARES = 10**15
MAX_CONCERT_PARTY_MEMBERS = 50
BPS_SCALE = 10_000
PCT_SCALE = 100

_ALLOWED_KEYS = frozenset(
    {
        "transaction_date",
        "total_voting_shares",
        "pre_tx_acquirer_voting_shares",
        "pre_tx_concert_parties_voting_shares",
        "concert_party_member_shares",
        "acquired_voting_shares",
        "acquirer_acquired_voting_shares",
        "trailing_12m_lowest_collective_voting_shares",
        "whitewash_waiver_granted",
    }
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "sfc_takeovers_r26_30pct_2pct_creeper": "2001-10-19",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_sfc_takeovers_r26_eval",
        "description": (
            "Evaluates Hong Kong SFC Code on Takeovers and Mergers Rule 26.1 mandatory general offer "
            "(MGO) triggers using exact integer cross-multiplication: 30% threshold crossing (rr. 26.1(a)-(b)), "
            "2% trailing 12-month creeper within the [30%, 50%] band (rr. 26.1(c)-(d)), > 50% unconditional "
            "voting control freedom, Note 11 trailing-low disposal resets, concert-party aggregation, Note 1 "
            "whitewash waiver dispensation, and pre-2001-10-19 35%/5% historical cutoff routing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "transaction_date": {
                    "type": "string",
                    "default": "2026-12-18",
                    "description": (
                        "Acquisition date in YYYY-MM-DD format (default '2026-12-18'; routes >= 2001-10-19 "
                        "30%/2% regime vs < 2001-10-19 35%/5% historical regime)."
                    ),
                },
                "total_voting_shares": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARES,
                    "description": "Total issued voting shares of the offeree company (>= 1).",
                },
                "pre_tx_acquirer_voting_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Pre-transaction voting shares held individually by the acquirer (>= 0).",
                },
                "pre_tx_concert_parties_voting_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Aggregate pre-transaction voting shares of other persons acting in concert (>= 0).",
                },
                "concert_party_member_shares": {
                    "type": "array",
                    "minItems": 0,
                    "maxItems": MAX_CONCERT_PARTY_MEMBERS,
                    "items": {
                        "type": "integer",
                        "minimum": 0,
                        "maximum": MAX_SHARES,
                    },
                    "default": [],
                    "description": "Optional list (0..50 items) of individual concert-party member voting shares summed with pre_tx_concert_parties_voting_shares.",
                },
                "acquired_voting_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Additional voting shares acquired in the transaction by the acquirer or concert group (>= 0).",
                },
                "acquirer_acquired_voting_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Optional subset of acquired_voting_shares purchased individually by the acquirer "
                        "(defaults to acquired_voting_shares); note Rule 26.1 Note 6 individual crossings "
                        "inside an existing 30%-50% or >50% concert group may still require SFC Executive guidance."
                    ),
                },
                "trailing_12m_lowest_collective_voting_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Optional lowest collective concert-group voting shares held in the trailing 12 months "
                        "prior to this acquisition (defaults to pre_collective_voting_shares; must be <= pre_collective_voting_shares)."
                    ),
                },
                "whitewash_waiver_granted": {
                    "type": "boolean",
                    "default": False,
                    "description": "True when an SFC Executive whitewash dispensation (Rule 26 Waiver Note 1) approved by independent shareholders applies.",
                },
            },
            "required": [
                "total_voting_shares",
                "pre_tx_acquirer_voting_shares",
                "acquired_voting_shares",
            ],
            "additionalProperties": False,
        },
    }
]


def _parse_concert_party_members(arguments: dict[str, Any], max_members: int) -> list[int]:
    if "concert_party_member_shares" not in arguments or arguments["concert_party_member_shares"] is None:
        return []
    raw_members = arguments["concert_party_member_shares"]
    if not isinstance(raw_members, list):
        raise ValueError("Field 'concert_party_member_shares' must be a list of non-boolean integers.")
    if len(raw_members) > max_members:
        raise ValueError(f"Field 'concert_party_member_shares' exceeds maxItems ({max_members}).")
    validated: list[int] = []
    for idx, val in enumerate(raw_members):
        if isinstance(val, bool) or not isinstance(val, int):
            raise ValueError(
                f"Field 'concert_party_member_shares[{idx}]' must be an integer (no booleans or non-integers)."
            )
        if val < 0 or val > MAX_SHARES:
            raise ValueError(f"Field 'concert_party_member_shares[{idx}]' out of range (0..{MAX_SHARES}).")
        validated.append(val)
    return validated


def handle_hk_sfc_takeovers_r26_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    params = load_fact_json(FACT_FILE)
    cutoff_date = str(params["effective_cutoff_date"])
    default_tx_date = str(params["default_transaction_date"])
    max_members = int(params["max_concert_party_members"])

    if "transaction_date" not in arguments or arguments["transaction_date"] is None:
        tx_date = default_tx_date
    else:
        tx_date = req_iso_date(arguments["transaction_date"], "transaction_date").isoformat()

    total_shares = req_int(arguments, "total_voting_shares", min_val=1, max_val=MAX_SHARES)
    pre_acquirer = req_int(arguments, "pre_tx_acquirer_voting_shares", min_val=0, max_val=MAX_SHARES)
    pre_concert_agg = req_int(
        arguments,
        "pre_tx_concert_parties_voting_shares",
        default=0,
        min_val=0,
        max_val=MAX_SHARES,
    )
    member_shares = _parse_concert_party_members(arguments, max_members)
    acquired_shares = req_int(arguments, "acquired_voting_shares", min_val=0, max_val=MAX_SHARES)
    if "acquirer_acquired_voting_shares" in arguments:
        acquirer_acquired_shares = req_int(
            arguments,
            "acquirer_acquired_voting_shares",
            min_val=0,
            max_val=acquired_shares,
        )
    else:
        acquirer_acquired_shares = acquired_shares
    whitewash_waiver_granted = req_bool(arguments, "whitewash_waiver_granted", default=False)

    concert_extra = pre_concert_agg + sum(member_shares)
    pre_collective = pre_acquirer + concert_extra
    post_collective = pre_collective + acquired_shares

    if pre_collective > total_shares:
        raise ValueError("pre_collective_voting_shares cannot exceed total_voting_shares.")
    if post_collective > total_shares:
        raise ValueError("post_collective_voting_shares cannot exceed total_voting_shares.")

    if (
        "trailing_12m_lowest_collective_voting_shares" in arguments
        and arguments["trailing_12m_lowest_collective_voting_shares"] is not None
    ):
        low12 = req_int(
            arguments,
            "trailing_12m_lowest_collective_voting_shares",
            min_val=0,
            max_val=MAX_SHARES,
        )
    else:
        low12 = pre_collective

    if low12 > pre_collective:
        raise ValueError(
            "trailing_12m_lowest_collective_voting_shares cannot exceed pre_collective_voting_shares."
        )

    schedule_regime = "2001-10-19_current" if tx_date >= cutoff_date else "pre_2001-10-19"
    regime_cfg = params["regimes"][schedule_regime]
    trig = int(regime_cfg["trigger_pct"])
    creep = int(regime_cfg["creeper_pct"])
    ctrl = int(regime_cfg["unconditional_control_gt_pct"])

    if pre_collective * PCT_SCALE < trig * total_shares:
        pre_band = "below_trigger_threshold"
        raw_mgo_triggered = (acquired_shares > 0) and (post_collective * PCT_SCALE >= trig * total_shares)
        trigger_limb = "rule_26_1_ab_threshold_crossing" if raw_mgo_triggered else "none_below_threshold"
        effective_creeper_base_shares = low12
        note_11_disposal_reset_active = low12 < pre_collective
        max_additional_shares_without_mgo = max(
            0,
            ((trig * total_shares - 1) // PCT_SCALE) - pre_collective,
        )
    elif pre_collective * PCT_SCALE <= ctrl * total_shares:
        pre_band = (
            "creeper_band_30_to_50pct"
            if schedule_regime == "2001-10-19_current"
            else "creeper_band_35_to_50pct"
        )
        min_band_shares = (trig * total_shares + (PCT_SCALE - 1)) // PCT_SCALE
        effective_creeper_base_shares = max(low12, min_band_shares)
        note_11_disposal_reset_active = effective_creeper_base_shares < pre_collective
        raw_mgo_triggered = (acquired_shares > 0) and (
            (post_collective - effective_creeper_base_shares) * PCT_SCALE > creep * total_shares
        )
        creeper_limb = (
            "rule_26_1_cd_2pct_12m_creeper"
            if schedule_regime == "2001-10-19_current"
            else "rule_26_1_cd_5pct_12m_creeper"
        )
        trigger_limb = creeper_limb if raw_mgo_triggered else "none_within_creeper_allowance"
        max_post_without_mgo = min(
            total_shares,
            effective_creeper_base_shares + (creep * total_shares) // PCT_SCALE,
        )
        max_additional_shares_without_mgo = max(0, max_post_without_mgo - pre_collective)
    else:
        pre_band = "over_50pct_unconditional_control"
        raw_mgo_triggered = False
        trigger_limb = "none_over_50pct_control"
        effective_creeper_base_shares = low12
        note_11_disposal_reset_active = False
        max_additional_shares_without_mgo = total_shares - pre_collective

    acquirer_individually_crossed_trigger = (
        pre_acquirer * PCT_SCALE < trig * total_shares
    ) and ((pre_acquirer + acquirer_acquired_shares) * PCT_SCALE >= trig * total_shares)

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "transaction_date": tx_date,
        "schedule_regime": schedule_regime,
        "pre_band": pre_band,
        "total_voting_shares": total_shares,
        "pre_collective_voting_shares": pre_collective,
        "post_collective_voting_shares": post_collective,
        "pre_collective_bps": (pre_collective * BPS_SCALE) // total_shares,
        "post_collective_bps": (post_collective * BPS_SCALE) // total_shares,
        "effective_creeper_base_shares": effective_creeper_base_shares,
        "creeper_increase_shares": max(0, post_collective - effective_creeper_base_shares),
        "note_11_disposal_reset_active": note_11_disposal_reset_active,
        "raw_mgo_triggered": raw_mgo_triggered,
        "whitewash_waiver_granted": whitewash_waiver_granted,
        "mandatory_offer_required": raw_mgo_triggered and not whitewash_waiver_granted,
        "trigger_limb": trigger_limb,
        "post_tx_over_50pct_unconditional": post_collective * PCT_SCALE > ctrl * total_shares,
        "acquirer_individually_crossed_trigger": acquirer_individually_crossed_trigger,
        "max_additional_shares_without_mgo": max_additional_shares_without_mgo,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=tx_date,
        schedule_label="SFC Takeovers Code Rule 26 parameters",
    )


HANDLERS = {"hk_sfc_takeovers_r26_eval": handle_hk_sfc_takeovers_r26_eval}
