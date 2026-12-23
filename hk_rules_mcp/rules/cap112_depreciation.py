"""Cap. 112 Part 6 Plant & Machinery Pooling (60% IA + 10%/20%/30% AA) & s.16G Write-Off plugin."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

FACT_FILE = "facts/cap112_depreciation.json"
ASSET_TREATMENTS = (
    "pool_10pct",
    "pool_20pct",
    "pool_30pct",
    "s16g_prescribed_fixed_asset",
    "s16i_environmental",
)
ALLOWED_POOL_RATES = (10, 20, 30)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_depreciation_eval",
        "description": (
            "Deterministic Hong Kong Cap. 112 Part 6 (s.39B-s.39D) & Cap. 112A Rule 2 Profits Tax "
            "Plant & Machinery Pooling calculator (60% Initial Allowance + 10%/20%/30% Annual Allowance "
            "on reduced balance, giving 64%/68%/72% Year-1 total rather than 70%/80%/90%), s.16G "
            "prescribed fixed assets & s.16H(1)/s.16I environmental protection machinery / environment-friendly "
            "vehicles (Sch. 17 Pt 1 & Pt 3, excluding Sch. 17 Pt 2 building installations) 100% immediate "
            "write-offs (enforcing the leased-out exclusion), and disposal balancing charges."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "asset_treatment": {
                    "type": "string",
                    "enum": list(ASSET_TREATMENTS),
                    "description": (
                        "Cap. 112 depreciation pool, s.16G prescribed fixed asset, or s.16H(1)/s.16I "
                        "environmental protection machinery / environment-friendly vehicle (Sch. 17 Pt 1 & Pt 3)."
                    ),
                },
                "is_leased_out": {
                    "type": "boolean",
                    "description": "True if the asset is leased out (disqualifies s.16G / s.16H(1) & s.16I immediate write-off and routes to Part 6 pooling).",
                },
                "fallback_pool_rate_pct": {
                    "type": "integer",
                    "enum": [10, 20, 30],
                    "description": "Fallback Cap. 112A Rule 2 AA pool rate (10, 20, or 30; default 30) when a leased-out asset is excluded from s.16G / s.16H(1) & s.16I.",
                },
                "opening_wdv_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Pool tax Written Down Value (WDV) brought forward in HK cents (default 0).",
                },
                "qualifying_additions_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Qualifying capital expenditure additions in the basis period in HK cents.",
                },
                "disposal_proceeds_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Disposal proceeds (already capped at original acquisition cost per s.39D) in HK cents (default 0).",
                },
            },
            "required": ["asset_treatment", "qualifying_additions_cents"],
        },
    }
]


def eval_depreciation(
    *,
    asset_treatment: str,
    qualifying_additions_cents: int,
    is_leased_out: bool = False,
    fallback_pool_rate_pct: int = 30,
    opening_wdv_cents: int = 0,
    disposal_proceeds_cents: int = 0,
) -> dict[str, Any]:
    if asset_treatment not in ASSET_TREATMENTS:
        raise ValueError(f"Unsupported asset_treatment: {asset_treatment!r}")
    if fallback_pool_rate_pct not in ALLOWED_POOL_RATES:
        raise ValueError(f"fallback_pool_rate_pct must be one of {ALLOWED_POOL_RATES}.")
    if opening_wdv_cents < 0 or qualifying_additions_cents < 0 or disposal_proceeds_cents < 0:
        raise ValueError("WDV, additions, and disposal proceeds must be non-negative.")
    if (
        asset_treatment in ("s16g_prescribed_fixed_asset", "s16i_environmental")
        and not is_leased_out
        and opening_wdv_cents > 0
    ):
        raise ValueError(
            "Immediate 100% write-off assets under s.16G / s.16I carry no Part 6 pool opening_wdv_cents "
            "(set opening_wdv_cents=0 or is_leased_out=True for Part 6 fallback)."
        )

    schedule = load_fact_json(FACT_FILE)
    ia_pct = int(schedule["initial_allowance_rate_pct"])

    leased_fallback_triggered = False
    if asset_treatment in ("s16g_prescribed_fixed_asset", "s16i_environmental") and not is_leased_out:
        immediate_writeoff_cents = qualifying_additions_cents
        initial_allowance_cents = 0
        annual_allowance_cents = 0
        if disposal_proceeds_cents > opening_wdv_cents:
            balancing_charge_cents = disposal_proceeds_cents - opening_wdv_cents
            closing_wdv_cents = 0
        else:
            balancing_charge_cents = 0
            closing_wdv_cents = opening_wdv_cents - disposal_proceeds_cents
        pool_rate_used: int | None = None
        regime_applied = (
            "Cap. 112 s.16G 100% Immediate Write-Off for Prescribed Fixed Assets"
            if asset_treatment == "s16g_prescribed_fixed_asset"
            else (
                "Cap. 112 s.16H(1) / s.16I 100% Immediate Deduction for Environmental Protection Machinery "
                "& Environment-Friendly Vehicles (Sch. 17 Pt 1 & Pt 3)"
            )
        )
    else:
        if asset_treatment == "pool_10pct":
            pool_rate_used = 10
        elif asset_treatment == "pool_20pct":
            pool_rate_used = 20
        elif asset_treatment == "pool_30pct":
            pool_rate_used = 30
        else:
            pool_rate_used = fallback_pool_rate_pct
            leased_fallback_triggered = True

        immediate_writeoff_cents = 0
        initial_allowance_cents = (qualifying_additions_cents * ia_pct) // 100
        pool_after_ia = opening_wdv_cents + (qualifying_additions_cents - initial_allowance_cents)
        if disposal_proceeds_cents > pool_after_ia:
            balancing_charge_cents = disposal_proceeds_cents - pool_after_ia
            annual_allowance_cents = 0
            closing_wdv_cents = 0
        else:
            balancing_charge_cents = 0
            reduced_pool = pool_after_ia - disposal_proceeds_cents
            annual_allowance_cents = (reduced_pool * pool_rate_used) // 100
            closing_wdv_cents = reduced_pool - annual_allowance_cents
        if not leased_fallback_triggered:
            regime_applied = (
                f"Cap. 112 Part 6 s.39B Pooling System (60% IA + {pool_rate_used}% AA on reduced balance)"
            )
        elif asset_treatment == "s16g_prescribed_fixed_asset":
            regime_applied = (
                f"Cap. 112 s.16G Leased-Out Exclusion -> Part 6 s.39B {pool_rate_used}% Pool "
                f"(60% IA + {pool_rate_used}% AA)"
            )
        else:
            regime_applied = (
                f"Cap. 112 s.16H(1) / s.16I Leased-Out Exclusion -> Part 6 s.39B {pool_rate_used}% Pool "
                f"(60% IA + {pool_rate_used}% AA)"
            )

    total_deductible_allowance_cents = (
        immediate_writeoff_cents + initial_allowance_cents + annual_allowance_cents
    )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap112.part6.machinery_depreciation",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.IRD.MachineryDepreciation.depreciation_pool_basis_conservation",
            "HKRules.Rules.IRD.MachineryDepreciation.year1_reducing_balance_64_68_72_never_additive",
            "HKRules.Rules.IRD.MachineryDepreciation.balancing_charge_and_closing_wdv_complementary",
            "HKRules.Rules.IRD.MachineryDepreciation.s16g_s16i_leased_out_routes_to_part6_pool",
        ],
        "regime_applied": regime_applied,
        "asset_treatment": asset_treatment,
        "is_leased_out": is_leased_out,
        "pool_rate_applied_pct": pool_rate_used,
        "immediate_writeoff_cents": immediate_writeoff_cents,
        "initial_allowance_cents": initial_allowance_cents,
        "annual_allowance_cents": annual_allowance_cents,
        "total_deductible_allowance_cents": total_deductible_allowance_cents,
        "total_deductible_allowance_hkd": format_hkd(total_deductible_allowance_cents),
        "balancing_charge_cents": balancing_charge_cents,
        "closing_wdv_cents": closing_wdv_cents,
        "closing_wdv_hkd": format_hkd(closing_wdv_cents),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if leased_fallback_triggered:
        section_ref = "s.16G" if asset_treatment == "s16g_prescribed_fixed_asset" else "s.16H(1) / s.16I"
        res["stale_weight_warning"] = (
            f"Leased-out machinery/hardware/vehicles are excluded from Cap. 112 {section_ref} 100% immediate write-off "
            f"and routed to Part 6 pooling (60% IA + {pool_rate_used}% AA on reduced pool)."
        )
    elif pool_rate_used is not None and qualifying_additions_cents > 0 and opening_wdv_cents == 0 and disposal_proceeds_cents == 0:
        eff_y1_pct = 60 + (40 * pool_rate_used) // 100
        res["stale_weight_warning"] = (
            f"Cap. 112 s.39B applies {pool_rate_used}% AA to the reduced pool after 60% IA "
            f"({eff_y1_pct}% Year-1 allowance, not {60 + pool_rate_used}%)."
        )
    return res


def handle_hk_depreciation_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    treatment = req_enum(arguments, "asset_treatment", ASSET_TREATMENTS)
    leased = req_bool(arguments, "is_leased_out", default=False)
    fb_rate = req_int(arguments, "fallback_pool_rate_pct", default=30, min_val=10, max_val=30)
    if fb_rate not in ALLOWED_POOL_RATES:
        raise ValueError("fallback_pool_rate_pct must be 10, 20, or 30.")
    open_wdv = req_int(arguments, "opening_wdv_cents", default=0, min_val=0)
    additions = req_int(arguments, "qualifying_additions_cents", min_val=0)
    disposals = req_int(arguments, "disposal_proceeds_cents", default=0, min_val=0)
    return eval_depreciation(
        asset_treatment=treatment,
        is_leased_out=leased,
        fallback_pool_rate_pct=fb_rate,
        opening_wdv_cents=open_wdv,
        qualifying_additions_cents=additions,
        disposal_proceeds_cents=disposals,
    )


HANDLERS = {"hk_depreciation_eval": handle_hk_depreciation_eval}
