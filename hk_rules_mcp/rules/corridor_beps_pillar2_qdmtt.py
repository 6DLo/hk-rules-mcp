"""OECD BEPS 2.0 Pillar Two QDMTT / IIR / UTPR Corridor Evaluator: HK + SG + UK + IE (?packs=accounting)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)
from hk_rules_mcp.rules.cap112_beps_hkmtt_2025 import (
    FACT_FILE as HK_FACT_FILE,
    PRECEDING_WINDOW_YEARS,
    SIGNED_CENTS_BOUND,
    handle_hk_hkmtt_pillar2_eval,
)

PACK = "accounting"
FACT_FILE = "facts/corridor_beps_pillar2_qdmtt.json"
RULE_ID = "corridor.hk_sg_uk_ie.beps_pillar2_qdmtt"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_commencement_straddle_fy2024_vs_fy2025",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_wholly_domestic_scope_exclusion",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_eur750m_2_of_4_revenue_gate",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_cbcr_simplified_etr_ladder_2023_to_2026",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_sbie_ladder_antitone_2023_to_2033",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_foreign_leg_safe_harbour_zeroes_topup",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_foreign_leg_topup_zero_above_15pct_and_antitone",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_transitional_utpr_safe_harbour_iff",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_in_scope_registration_and_return_deadlines",
    "HKRules.Rules.Corridor.BepsPillar2Qdmtt.corridor_in_scope_count_and_subsets",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "uk_ie_pillar2_qdmtt_iir_commencement": "2023-12-31",
    "uk_ie_pillar2_utpr_commencement": "2024-12-31",
    "sg_mmt_act_dtt_mtt_commencement": "2025-01-01",
}

UPE_JURISDICTIONS = ("HK", "SG", "UK", "IE", "OTHER")

_FOREIGN_LEG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "net_globe_income_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "adjusted_covered_taxes_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
        "eligible_payroll_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND, "default": 0},
        "eligible_tangible_assets_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND, "default": 0},
        "cbcr_safe_harbour_elected": {"type": "boolean", "default": False},
        "cbcr_revenue_eur_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_profit_before_tax_eur_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_profit_before_tax_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_simplified_covered_taxes_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
    },
    "required": ["net_globe_income_cents", "adjusted_covered_taxes_cents"],
}

_HK_LEG_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "net_globe_income_hkd_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "adjusted_covered_taxes_hkd_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
        "eligible_payroll_hkd_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND, "default": 0},
        "eligible_tangible_assets_hkd_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND, "default": 0},
        "cbcr_safe_harbour_elected": {"type": "boolean", "default": False},
        "cbcr_revenue_eur_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_profit_before_tax_eur_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_profit_before_tax_hkd_cents": {"type": "integer", "minimum": -SIGNED_CENTS_BOUND, "maximum": SIGNED_CENTS_BOUND},
        "cbcr_simplified_covered_taxes_hkd_cents": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
    },
    "required": ["net_globe_income_hkd_cents", "adjusted_covered_taxes_hkd_cents"],
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corridor_pillar2_qdmtt_eval",
        "description": (
            "Evaluates cross-border OECD BEPS 2.0 Pillar Two (15% GloBE QDMTT, IIR & UTPR) across "
            "Hong Kong (delegating directly to Cap. 112 Part 4AA HKMTT), Singapore (MMT Act 2024 DTT/MTT), "
            "the United Kingdom (Finance (No. 2) Act 2023 DTT/MTT/UTPR), and Ireland (TCA 1997 Part 4A "
            "QDTT/IIR/UTPR): 2023-12-31 UK/IE vs 2025-01-01 HK/SG commencement straddle, wholly-domestic "
            "large-group scope (UK/IE in-scope vs HK/SG MNE-only), 2023-2026 Transitional CbCR Safe "
            "Harbour (15% -> 15% -> 16% -> 17% Simplified ETR), 2023-2033+ SBIE carve-outs, UK/IE UTPR backstop "
            "and >=20% UPE Transitional UTPR Safe Harbour, and 6m (HK/SG/UK) vs 12m (IE) registration gates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "fiscal_year_start_date": {"type": "string", "description": "YYYY-MM-DD fiscal year start date."},
                "preceding_4yr_consolidated_revenues_eur_cents": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
                    "minItems": PRECEDING_WINDOW_YEARS,
                    "maxItems": PRECEDING_WINDOW_YEARS,
                },
                "is_multinational_group": {"type": "boolean", "default": True},
                "is_transition_year": {"type": "boolean", "default": False},
                "fiscal_year_months": {"type": "integer", "minimum": 1, "maximum": 18, "default": 12},
                "upe_jurisdiction": {"type": "string", "enum": list(UPE_JURISDICTIONS), "default": "OTHER"},
                "upe_statutory_cit_rate_bps": {"type": "integer", "minimum": 0, "maximum": 10000, "default": 0},
                "hk": _HK_LEG_SCHEMA,
                "sg": _FOREIGN_LEG_SCHEMA,
                "uk": _FOREIGN_LEG_SCHEMA,
                "ie": _FOREIGN_LEG_SCHEMA,
            },
            "required": [
                "fiscal_year_start_date",
                "preceding_4yr_consolidated_revenues_eur_cents",
                "hk",
                "sg",
                "uk",
                "ie",
            ],
        },
    }
]


def _sbie_bps_for_year(fiscal_year: int, params: dict[str, Any], context: str) -> tuple[int, int]:
    """Resolve SBIE payroll and tangible-asset rates (bps) for an active fiscal year, failing closed pre-2033."""
    sbie_table = params["sbie_transitional_bps_by_year"]
    sbie_perm = params["sbie_permanent_2033_plus_bps"]
    fy_key = str(fiscal_year)
    if fy_key in sbie_table:
        return int(sbie_table[fy_key]["payroll_bps"]), int(sbie_table[fy_key]["tangible_asset_bps"])
    if fiscal_year >= 2033:
        return int(sbie_perm["payroll_bps"]), int(sbie_perm["tangible_asset_bps"])
    raise ValueError(f"Missing SBIE transitional rate for fiscal year {fiscal_year} on {context}.")


def _eval_foreign_qdmtt_leg(
    *,
    code: str,
    leg_args: dict[str, Any],
    fy_start_iso: str,
    fiscal_year: int,
    years_meeting_750m: int,
    is_mne: bool,
    is_transition_year: bool,
    params: dict[str, Any],
) -> dict[str, Any]:
    jcfg = params["jurisdictions"][code]
    min_qual_years = int(params["scope_gate"]["min_qualifying_years"])
    globe_cfg = params["globe_minimum_tax"]
    min_etr_pct = int(globe_cfg["minimum_etr_pct"])
    bps_denom = int(globe_cfg["bps_denominator"])

    sh_cfg = params["transitional_cbcr_safe_harbour"]
    de_minimis_rev_lt = int(sh_cfg["de_minimis_revenue_lt_eur_cents"])
    de_minimis_pbt_lt = int(sh_cfg["de_minimis_pbt_lt_eur_cents"])
    etr_by_year = sh_cfg["simplified_etr_threshold_bps_by_year"]

    globe_income = req_int(
        leg_args, "net_globe_income_cents", min_val=-SIGNED_CENTS_BOUND, max_val=SIGNED_CENTS_BOUND
    )
    covered_taxes = req_int(
        leg_args, "adjusted_covered_taxes_cents", min_val=0, max_val=SIGNED_CENTS_BOUND
    )
    for opt_field in (
        "eligible_payroll_cents",
        "eligible_tangible_assets_cents",
        "cbcr_safe_harbour_elected",
        "cbcr_revenue_eur_cents",
        "cbcr_profit_before_tax_eur_cents",
        "cbcr_profit_before_tax_cents",
        "cbcr_simplified_covered_taxes_cents",
    ):
        if opt_field in leg_args and leg_args[opt_field] is None:
            raise ValueError(f"Field '{code}.{opt_field}' cannot be null.")

    payroll = req_int(leg_args, "eligible_payroll_cents", default=0, min_val=0, max_val=SIGNED_CENTS_BOUND)
    assets = req_int(leg_args, "eligible_tangible_assets_cents", default=0, min_val=0, max_val=SIGNED_CENTS_BOUND)
    cbcr_elected = req_bool(leg_args, "cbcr_safe_harbour_elected", default=False)

    cbcr_rev_eur = (
        req_int(leg_args, "cbcr_revenue_eur_cents", min_val=0, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_revenue_eur_cents" in leg_args
        else None
    )
    cbcr_pbt_eur = (
        req_int(leg_args, "cbcr_profit_before_tax_eur_cents", min_val=-SIGNED_CENTS_BOUND, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_profit_before_tax_eur_cents" in leg_args
        else None
    )
    cbcr_pbt_local = (
        req_int(leg_args, "cbcr_profit_before_tax_cents", min_val=-SIGNED_CENTS_BOUND, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_profit_before_tax_cents" in leg_args
        else None
    )
    cbcr_tax_local = (
        req_int(leg_args, "cbcr_simplified_covered_taxes_cents", min_val=0, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_simplified_covered_taxes_cents" in leg_args
        else None
    )

    commenced = fy_start_iso >= str(jcfg["qdmtt_commencement_date"])
    rev_gate_met = years_meeting_750m >= min_qual_years
    group_structure_eligible = is_mne or bool(jcfg["applies_to_wholly_domestic_groups"])
    in_scope = commenced and group_structure_eligible and rev_gate_met

    utpr_start = jcfg["utpr_commencement_date"]
    utpr_in_force = bool(utpr_start is not None and fy_start_iso >= str(utpr_start) and is_mne and rev_gate_met)
    iir_in_force = bool(
        rev_gate_met
        and fy_start_iso >= str(jcfg["iir_commencement_date"])
        and (is_mne or bool(jcfg.get("iir_applies_to_wholly_domestic_groups", False)))
    )

    fy_key = str(fiscal_year)
    if not commenced:
        sbie_pay_bps = 0
        sbie_ast_bps = 0
    else:
        sbie_pay_bps, sbie_ast_bps = _sbie_bps_for_year(fiscal_year, params, code)

    sbie_total = (payroll * sbie_pay_bps) // bps_denom + (assets * sbie_ast_bps) // bps_denom
    cbcr_etr_bps: int | None = int(etr_by_year[fy_key]) if (commenced and fy_key in etr_by_year) else None

    if cbcr_elected and cbcr_etr_bps is not None:
        missing = [
            k
            for k, v in (
                ("cbcr_revenue_eur_cents", cbcr_rev_eur),
                ("cbcr_profit_before_tax_eur_cents", cbcr_pbt_eur),
                ("cbcr_profit_before_tax_cents", cbcr_pbt_local),
                ("cbcr_simplified_covered_taxes_cents", cbcr_tax_local),
            )
            if v is None
        ]
        if missing:
            raise ValueError(f"Missing required CbCR field(s) on {code}: {', '.join(missing)}")

    globe_etr_floor_bps: int | None = (
        (covered_taxes * bps_denom) // globe_income if globe_income > 0 else None
    )

    if not in_scope:
        sh_qualified = False
        sh_basis = "none"
        full_globe_req = False
        excess_profit = 0
        qdmtt_cents = 0
        filing_mandatory = False
        reg_months: int | None = None
        ret_months: int | None = None
    else:
        filing_mandatory = True
        reg_months = int(jcfg["registration_due_months_after_fye"])
        ret_months = int(
            jcfg["return_transition_year_due_months_after_fye"]
            if is_transition_year
            else jcfg["return_standard_due_months_after_fye"]
        )
        sh_qualified = False
        sh_basis = "none"
        if cbcr_elected and cbcr_etr_bps is not None:
            assert (
                cbcr_rev_eur is not None
                and cbcr_pbt_eur is not None
                and cbcr_pbt_local is not None
                and cbcr_tax_local is not None
            )
            if cbcr_rev_eur < de_minimis_rev_lt and cbcr_pbt_eur < de_minimis_pbt_lt:
                sh_qualified = True
                sh_basis = "de_minimis"
            elif cbcr_pbt_local > 0 and (cbcr_tax_local * bps_denom) >= (cbcr_etr_bps * cbcr_pbt_local):
                sh_qualified = True
                sh_basis = "simplified_etr"
            elif cbcr_pbt_local <= sbie_total:
                sh_qualified = True
                sh_basis = "routine_profits"

        if sh_qualified:
            full_globe_req = False
            excess_profit = 0
            qdmtt_cents = 0
        else:
            full_globe_req = True
            excess_profit = max(0, globe_income - sbie_total)
            if globe_income > 0 and excess_profit > 0 and (min_etr_pct * globe_income) > (100 * covered_taxes):
                numer = (min_etr_pct * globe_income - 100 * covered_taxes) * excess_profit
                denom = 100 * globe_income
                qdmtt_cents = (numer + denom - 1) // denom
            else:
                qdmtt_cents = 0

    return {
        "jurisdiction": code,
        "tax_code": jcfg["tax_code"],
        "currency": jcfg["currency"],
        "verification_tier": VERIFICATION_TIER,
        "in_pillar2_scope": in_scope,
        "applies_to_wholly_domestic_groups": bool(jcfg["applies_to_wholly_domestic_groups"]),
        "iir_in_force": iir_in_force,
        "utpr_in_force": utpr_in_force,
        "sbie_payroll_rate_bps": sbie_pay_bps,
        "sbie_tangible_asset_rate_bps": sbie_ast_bps,
        "sbie_total_cents": sbie_total,
        "cbcr_simplified_etr_threshold_bps": cbcr_etr_bps,
        "safe_harbour_qualified": sh_qualified,
        "safe_harbour_basis": sh_basis,
        "full_globe_calculation_required": full_globe_req,
        "globe_etr_floor_bps": globe_etr_floor_bps,
        "excess_profit_cents": excess_profit,
        "qdmtt_topup_tax_cents": qdmtt_cents,
        "filing_mandatory": filing_mandatory,
        "registration_or_notification_due_months_after_fye": reg_months,
        "topup_tax_return_due_months_after_fye": ret_months,
    }


def handle_hk_corridor_pillar2_qdmtt_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if "fiscal_year_start_date" not in arguments or arguments["fiscal_year_start_date"] is None:
        raise ValueError("Missing required string field: fiscal_year_start_date")
    parsed_fy = req_iso_date(arguments["fiscal_year_start_date"], "fiscal_year_start_date")
    fy_iso = parsed_fy.isoformat()

    for opt_field in (
        "is_multinational_group",
        "is_transition_year",
        "fiscal_year_months",
        "upe_jurisdiction",
        "upe_statutory_cit_rate_bps",
    ):
        if opt_field in arguments and arguments[opt_field] is None:
            raise ValueError(f"Field '{opt_field}' cannot be null.")
    is_mne = req_bool(arguments, "is_multinational_group", default=True)
    is_trans = req_bool(arguments, "is_transition_year", default=False)
    fy_months = req_int(arguments, "fiscal_year_months", default=12, min_val=1, max_val=18)
    upe_jur = req_enum(arguments, "upe_jurisdiction", UPE_JURISDICTIONS, default="OTHER")
    upe_cit_bps = req_int(arguments, "upe_statutory_cit_rate_bps", default=0, min_val=0, max_val=10_000)

    for leg in ("hk", "sg", "uk", "ie"):
        if not isinstance(arguments.get(leg), dict):
            raise ValueError(f"Field {leg!r} must be a JSON object.")

    params = load_fact_json(FACT_FILE)
    hk_params = load_fact_json(HK_FACT_FILE)

    # Delegate HK leg directly to live cap112_beps_hkmtt_2025.handle_hk_hkmtt_pillar2_eval
    hk_merged = {
        **arguments["hk"],
        "fiscal_year_start_date": fy_iso,
        "preceding_4yr_consolidated_revenues_eur_cents": arguments.get(
            "preceding_4yr_consolidated_revenues_eur_cents"
        ),
        "is_multinational_group": is_mne,
        "is_transition_year": is_trans,
    }
    from hk_rules_mcp.mcp_server import _annotate_lean_theorem_kinds

    hk_raw = _annotate_lean_theorem_kinds(handle_hk_hkmtt_pillar2_eval(hk_merged))
    years_750m = int(hk_raw["years_meeting_750m_eur_threshold"])

    # Standalone handler now enforces Cap. 112 Part 4AA's MNE-group gate directly.
    hk_commencement = str(hk_params["commencement_date"])
    hk_min_qual_years = int(hk_params["scope_gate"]["min_qualifying_years"])
    hk_would_be_in_scope = fy_iso >= hk_commencement and years_750m >= hk_min_qual_years

    hk_leg = dict(hk_raw)
    hk_leg["wholly_domestic_mne_exclusion_applied"] = (not is_mne) and hk_would_be_in_scope
    if not is_mne:
        # Keep the corridor's HK leg receipt shape uniform across all wholly-domestic inputs.
        hk_leg["verification_tier"] = "tier2_boundary_swept"
        hk_leg.pop("lean_theorems", None)
        hk_leg.pop("lean_theorem_kinds", None)

    sg_leg = _eval_foreign_qdmtt_leg(
        code="SG",
        leg_args=arguments["sg"],
        fy_start_iso=fy_iso,
        fiscal_year=parsed_fy.year,
        years_meeting_750m=years_750m,
        is_mne=is_mne,
        is_transition_year=is_trans,
        params=params,
    )
    uk_leg = _eval_foreign_qdmtt_leg(
        code="UK",
        leg_args=arguments["uk"],
        fy_start_iso=fy_iso,
        fiscal_year=parsed_fy.year,
        years_meeting_750m=years_750m,
        is_mne=is_mne,
        is_transition_year=is_trans,
        params=params,
    )
    ie_leg = _eval_foreign_qdmtt_leg(
        code="IE",
        leg_args=arguments["ie"],
        fy_start_iso=fy_iso,
        fiscal_year=parsed_fy.year,
        years_meeting_750m=years_750m,
        is_mne=is_mne,
        is_transition_year=is_trans,
        params=params,
    )

    in_scope_jurs = [
        code
        for code, flag in (
            ("HK", bool(hk_leg["in_pillar2_scope"])),
            ("SG", bool(sg_leg["in_pillar2_scope"])),
            ("UK", bool(uk_leg["in_pillar2_scope"])),
            ("IE", bool(ie_leg["in_pillar2_scope"])),
        )
        if flag
    ]
    positive_qdmtt_jurs = [
        code
        for code, amt in (
            ("HK", int(hk_leg["hkmtt_topup_tax_hkd_cents"])),
            ("SG", int(sg_leg["qdmtt_topup_tax_cents"])),
            ("UK", int(uk_leg["qdmtt_topup_tax_cents"])),
            ("IE", int(ie_leg["qdmtt_topup_tax_cents"])),
        )
        if amt > 0
    ]
    utpr_active_jurs = [
        code for code, leg in (("SG", sg_leg), ("UK", uk_leg), ("IE", ie_leg)) if leg["utpr_in_force"]
    ]

    utpr_sh_cfg = params["transitional_utpr_safe_harbour"]
    transitional_utpr_safe_harbour_active = bool(
        len(utpr_active_jurs) > 0
        and fy_iso <= str(utpr_sh_cfg["max_fy_start_date"])
        and fy_months <= int(utpr_sh_cfg["max_fy_months"])
        and upe_cit_bps >= int(utpr_sh_cfg["min_upe_statutory_cit_rate_bps"])
    )

    # Identify pre-QDMTT low-taxed jurisdictions (<minimum_etr_bps) with positive potential excess profit
    # exposed to foreign IIR/UTPR (e.g. HK/SG in FY 2024). Transitional UTPR safe harbour blocks UTPR exposure.
    rev_gate_met = years_750m >= int(params["scope_gate"]["min_qualifying_years"])
    min_etr_bps = int(params["globe_minimum_tax"]["minimum_etr_bps"])
    bps_denom = int(params["globe_minimum_tax"]["bps_denominator"])

    iir_active_upe = (
        (upe_jur == "UK" and uk_leg["iir_in_force"])
        or (upe_jur == "IE" and ie_leg["iir_in_force"])
        or (upe_jur == "HK" and bool(hk_leg["in_pillar2_scope"]) and is_mne)
        or (upe_jur == "SG" and sg_leg["iir_in_force"])
    )
    effective_utpr_exposure = len(utpr_active_jurs) > 0 and not transitional_utpr_safe_harbour_active
    unshielded_low_tax_jurs: list[str] = []
    if is_mne and rev_gate_met and (iir_active_upe or effective_utpr_exposure):
        exposure_pay_bps, exposure_ast_bps = _sbie_bps_for_year(parsed_fy.year, params, "exposure")
        for code, in_q_scope, etr_bps, leg_dict, inc_key, pay_key, ast_key in (
            (
                "HK",
                bool(hk_leg["in_pillar2_scope"]),
                hk_leg["globe_etr_floor_bps"],
                arguments["hk"],
                "net_globe_income_hkd_cents",
                "eligible_payroll_hkd_cents",
                "eligible_tangible_assets_hkd_cents",
            ),
            (
                "SG",
                bool(sg_leg["in_pillar2_scope"]),
                sg_leg["globe_etr_floor_bps"],
                arguments["sg"],
                "net_globe_income_cents",
                "eligible_payroll_cents",
                "eligible_tangible_assets_cents",
            ),
            (
                "UK",
                bool(uk_leg["in_pillar2_scope"]),
                uk_leg["globe_etr_floor_bps"],
                arguments["uk"],
                "net_globe_income_cents",
                "eligible_payroll_cents",
                "eligible_tangible_assets_cents",
            ),
            (
                "IE",
                bool(ie_leg["in_pillar2_scope"]),
                ie_leg["globe_etr_floor_bps"],
                arguments["ie"],
                "net_globe_income_cents",
                "eligible_payroll_cents",
                "eligible_tangible_assets_cents",
            ),
        ):
            if not in_q_scope and etr_bps is not None and etr_bps < min_etr_bps:
                inc_val = req_int(leg_dict, inc_key, min_val=-SIGNED_CENTS_BOUND, max_val=SIGNED_CENTS_BOUND)
                pay_val = req_int(leg_dict, pay_key, default=0, min_val=0, max_val=SIGNED_CENTS_BOUND)
                ast_val = req_int(leg_dict, ast_key, default=0, min_val=0, max_val=SIGNED_CENTS_BOUND)
                pot_sbie = (pay_val * exposure_pay_bps) // bps_denom + (ast_val * exposure_ast_bps) // bps_denom
                if inc_val - pot_sbie > 0:
                    unshielded_low_tax_jurs.append(code)

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": "corridor_oecd_pillar2_hk_sg_uk_ie",
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "fiscal_year": parsed_fy.year,
        "is_multinational_group": is_mne,
        "years_meeting_750m_eur_threshold": years_750m,
        "in_qdmtt_scope_jurisdictions": in_scope_jurs,
        "in_qdmtt_scope_count": len(in_scope_jurs),
        "positive_qdmtt_jurisdictions": positive_qdmtt_jurs,
        "utpr_active_jurisdictions": utpr_active_jurs,
        "transitional_utpr_safe_harbour_active": transitional_utpr_safe_harbour_active,
        "unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions": unshielded_low_tax_jurs,
        "per_jurisdiction": {
            "HK": hk_leg,
            "SG": sg_leg,
            "UK": uk_leg,
            "IE": ie_leg,
        },
        "fact_provenance": [
            *hk_raw["fact_provenance"],
            fact_pin_for(FACT_FILE),
        ],
    }


HANDLERS = {"hk_corridor_pillar2_qdmtt_eval": handle_hk_corridor_pillar2_qdmtt_eval}
