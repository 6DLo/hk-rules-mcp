"""Cap. 571N SFC Financial Resources Rules (FRR) Capital Floors Evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/cap571n_sfc_frr.json"
RULE_ID = "sfc.cap571n.frr_capital_floors"
VERIFICATION_TIER = "tier3_lean4_proved"

SUPPORTED_RAS = (1, 4, 9)
MAX_RA_ITEMS = 9
TYPE1_MODES = (
    "standard",
    "introducing_agent_or_trader_no_client_assets",
    "margin_financing_or_private_ofc_custodian",
)
SIGNED_LIQUID_CAPITAL_BOUND = 10**15

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_sfc_frr_capital_eval",
        "description": (
            "Evaluates Cap. 571N Securities and Futures (Financial Resources) Rules (ss.2, 4, 5, 6, 55 & "
            "Schedule 1) paid-up share capital floors, Required Liquid Capital (max across held Regulated "
            "Activities Types 1, 4, 9 vs. ceil(5% * adjusted_liabilities)), and Cap. 571 s.146 / Cap. 571N "
            "s.55 120% early-warning notification buffer using exact integer HKD cents."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regulated_activities": {
                    "type": "array",
                    "items": {"type": "integer", "enum": list(SUPPORTED_RAS)},
                    "minItems": 1,
                    "maxItems": MAX_RA_ITEMS,
                    "description": "Non-empty list of held SFC Regulated Activity codes (subset of [1, 4, 9]).",
                },
                "holds_client_assets": {
                    "type": "boolean",
                    "description": "False when subject to the no-client-assets licensing condition; True otherwise.",
                },
                "type1_mode": {
                    "type": "string",
                    "enum": list(TYPE1_MODES),
                    "default": "standard",
                    "description": (
                        "Type 1 sub-regime when Type 1 is held: 'standard', "
                        "'introducing_agent_or_trader_no_client_assets', or "
                        "'margin_financing_or_private_ofc_custodian'."
                    ),
                },
                "paid_up_share_capital_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Firm paid-up share capital in integer HKD cents (>= 0).",
                },
                "liquid_capital_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_LIQUID_CAPITAL_BOUND,
                    "maximum": SIGNED_LIQUID_CAPITAL_BOUND,
                    "description": "Firm liquid capital in signed integer HKD cents (may be negative in deficit).",
                },
                "adjusted_liabilities_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Adjusted liabilities in integer HKD cents for the 5% variable RLC test (>= 0).",
                },
                "evaluation_date": {
                    "type": "string",
                    "default": "2026-12-14",
                    "description": "Evaluation date in YYYY-MM-DD format (defaults to 2026-12-14).",
                },
            },
            "required": [
                "regulated_activities",
                "holds_client_assets",
                "paid_up_share_capital_cents",
                "liquid_capital_cents",
                "adjusted_liabilities_cents",
            ],
        },
    }
]


def _normalize_regulated_activities(raw: Any) -> list[int]:
    if not isinstance(raw, list) or not (1 <= len(raw) <= MAX_RA_ITEMS):
        raise ValueError(f"Field 'regulated_activities' must be a list of 1..{MAX_RA_ITEMS} integers.")
    unique_ras: set[int] = set()
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, int) or item not in SUPPORTED_RAS:
            raise ValueError(f"Unsupported regulated_activities element {item!r}; expected one of {SUPPORTED_RAS}.")
        unique_ras.add(item)
    return sorted(unique_ras)


def _floor_for_ra(
    ra: int,
    *,
    holds_client_assets: bool,
    type1_mode: str,
    floors: dict[str, Any],
) -> dict[str, int]:
    if ra == 1:
        row = floors["type_1"][type1_mode]
    elif ra in (4, 9):
        tier_key = "holds_client_assets" if holds_client_assets else "no_client_assets"
        row = floors[f"type_{ra}"][tier_key]
    else:
        raise ValueError(f"Unsupported Regulated Activity: {ra!r}")
    return {
        "paid_up_capital_cents": int(row["paid_up_capital_cents"]),
        "fixed_liquid_capital_floor_cents": int(row["fixed_liquid_capital_floor_cents"]),
    }


def eval_sfc_frr_capital(
    *,
    regulated_activities: list[int],
    holds_client_assets: bool,
    type1_mode: str = "standard",
    paid_up_share_capital_cents: int,
    liquid_capital_cents: int,
    adjusted_liabilities_cents: int,
    evaluation_date: str = "2026-12-14",
) -> dict[str, Any]:
    normalized_ras = _normalize_regulated_activities(regulated_activities)
    if not isinstance(holds_client_assets, bool):
        raise ValueError("Field 'holds_client_assets' must be a boolean.")
    if type1_mode not in TYPE1_MODES:
        raise ValueError(f"Field 'type1_mode' must be one of {TYPE1_MODES}.")
    if type1_mode == "introducing_agent_or_trader_no_client_assets" and holds_client_assets is True:
        raise ValueError(
            "type1_mode 'introducing_agent_or_trader_no_client_assets' cannot be combined with holds_client_assets=True."
        )
    if isinstance(paid_up_share_capital_cents, bool) or not isinstance(paid_up_share_capital_cents, int) or paid_up_share_capital_cents < 0:
        raise ValueError("paid_up_share_capital_cents must be a non-negative integer.")
    if (
        isinstance(liquid_capital_cents, bool)
        or not isinstance(liquid_capital_cents, int)
        or liquid_capital_cents < -SIGNED_LIQUID_CAPITAL_BOUND
        or liquid_capital_cents > SIGNED_LIQUID_CAPITAL_BOUND
    ):
        raise ValueError("liquid_capital_cents out of signed integer bounds.")
    if isinstance(adjusted_liabilities_cents, bool) or not isinstance(adjusted_liabilities_cents, int) or adjusted_liabilities_cents < 0:
        raise ValueError("adjusted_liabilities_cents must be a non-negative integer.")

    schedule = load_fact_json(FACT_FILE)
    floors = schedule["floors"]

    per_ra_floors: dict[str, dict[str, int]] = {}
    for ra in normalized_ras:
        per_ra_floors[str(ra)] = _floor_for_ra(
            ra,
            holds_client_assets=holds_client_assets,
            type1_mode=type1_mode,
            floors=floors,
        )

    required_paid_up_capital_cents = max(entry["paid_up_capital_cents"] for entry in per_ra_floors.values())
    fixed_liquid_capital_floor_cents = max(
        entry["fixed_liquid_capital_floor_cents"] for entry in per_ra_floors.values()
    )
    variable_required_liquid_capital_cents = (5 * adjusted_liabilities_cents + 99) // 100
    required_liquid_capital_cents = max(
        fixed_liquid_capital_floor_cents,
        variable_required_liquid_capital_cents,
    )
    governing_liquid_capital_basis = (
        "variable_5pct_adjusted_liabilities"
        if variable_required_liquid_capital_cents > fixed_liquid_capital_floor_cents
        else "fixed_schedule1_floor"
    )
    notification_threshold_120pct_cents = (6 * required_liquid_capital_cents + 4) // 5
    excess_liquid_capital_cents = liquid_capital_cents - required_liquid_capital_cents

    paid_up_capital_compliant = paid_up_share_capital_cents >= required_paid_up_capital_cents
    liquid_capital_compliant = liquid_capital_cents >= required_liquid_capital_cents
    overall_frr_compliant = paid_up_capital_compliant and liquid_capital_compliant
    sfc_120pct_notification_triggered = (5 * liquid_capital_cents) < (6 * required_liquid_capital_cents)
    sfc_breach_cessation_or_notice_required = not overall_frr_compliant

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": [
            "HKRules.Rules.SFC.FrrCapital.frr_multi_ra_floors_monotone_under_superset",
            "HKRules.Rules.SFC.FrrCapital.frr_variable_5pct_rlc_monotone_and_dominates_fixed_floor",
            "HKRules.Rules.SFC.FrrCapital.frr_no_client_assets_lowers_ra4_ra9_fixed_floor_to_100k",
            "HKRules.Rules.SFC.FrrCapital.frr_s55_120pct_early_warning_buffer_strictly_between_breach_and_safe",
            "HKRules.Rules.SFC.FrrCapital.frr_excess_liquid_capital_sign_characterizes_compliance",
        ],
        "evaluation_date": evaluation_date,
        "regulated_activities": normalized_ras,
        "holds_client_assets": holds_client_assets,
        "type1_mode": type1_mode,
        "per_ra_floors": per_ra_floors,
        "required_paid_up_capital_cents": required_paid_up_capital_cents,
        "fixed_liquid_capital_floor_cents": fixed_liquid_capital_floor_cents,
        "variable_required_liquid_capital_cents": variable_required_liquid_capital_cents,
        "required_liquid_capital_cents": required_liquid_capital_cents,
        "governing_liquid_capital_basis": governing_liquid_capital_basis,
        "notification_threshold_120pct_cents": notification_threshold_120pct_cents,
        "excess_liquid_capital_cents": excess_liquid_capital_cents,
        "paid_up_capital_compliant": paid_up_capital_compliant,
        "liquid_capital_compliant": liquid_capital_compliant,
        "overall_frr_compliant": overall_frr_compliant,
        "sfc_120pct_notification_triggered": sfc_120pct_notification_triggered,
        "sfc_breach_cessation_or_notice_required": sfc_breach_cessation_or_notice_required,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_sfc_frr_capital_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    regulated_activities = _normalize_regulated_activities(arguments.get("regulated_activities"))
    if "holds_client_assets" not in arguments or arguments["holds_client_assets"] is None:
        raise ValueError("Missing required boolean field: holds_client_assets")
    holds_client_assets = req_bool(arguments, "holds_client_assets", default=False)
    type1_mode = req_enum(arguments, "type1_mode", TYPE1_MODES, default="standard")
    if type1_mode == "introducing_agent_or_trader_no_client_assets" and holds_client_assets is True:
        raise ValueError(
            "type1_mode 'introducing_agent_or_trader_no_client_assets' cannot be combined with holds_client_assets=True."
        )
    paid_up_share_capital_cents = req_int(arguments, "paid_up_share_capital_cents", min_val=0)
    liquid_capital_cents = req_int(
        arguments,
        "liquid_capital_cents",
        min_val=-SIGNED_LIQUID_CAPITAL_BOUND,
        max_val=SIGNED_LIQUID_CAPITAL_BOUND,
    )
    adjusted_liabilities_cents = req_int(arguments, "adjusted_liabilities_cents", min_val=0)
    eval_date = req_iso_date(arguments.get("evaluation_date", "2026-12-14"), "evaluation_date").isoformat()

    return eval_sfc_frr_capital(
        regulated_activities=regulated_activities,
        holds_client_assets=holds_client_assets,
        type1_mode=type1_mode,
        paid_up_share_capital_cents=paid_up_share_capital_cents,
        liquid_capital_cents=liquid_capital_cents,
        adjusted_liabilities_cents=adjusted_liabilities_cents,
        evaluation_date=eval_date,
    )


HANDLERS = {"hk_sfc_frr_capital_eval": handle_hk_sfc_frr_capital_eval}
