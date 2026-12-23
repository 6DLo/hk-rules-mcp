"""Cap. 112 Part 4AA (2025 BEPS 2.0 Pillar Two) HKAS 12 / HKMTT, CbCR Safe Harbours & SBIE Evaluator (?packs=accounting)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap112_beps_hkmtt_2025.json"
RULE_ID = "ird.cap112.part4aa_hkmtt_pillar2"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IRD.BepsHkmtt2025.eur750m_2_of_4_and_2025_commencement_scope_gate",
    "HKRules.Rules.IRD.BepsHkmtt2025.cbcr_simplified_etr_2025_16pct_to_2026_17pct_step_up",
    "HKRules.Rules.IRD.BepsHkmtt2025.sbie_transitional_ladder_antitone_2025_to_2033",
    "HKRules.Rules.IRD.BepsHkmtt2025.hkmtt_ceil_topup_zero_above_15pct_and_antitone_in_covered_taxes",
    "HKRules.Rules.IRD.BepsHkmtt2025.in_scope_portal_filing_mandatory_even_at_zero_topup",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap112_part4aa_beps_hkmtt_commencement": "2025-01-01",
}

PRECEDING_WINDOW_YEARS = 4
SIGNED_CENTS_BOUND = 10**15

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkmtt_pillar2_eval",
        "description": (
            "Calculates the 15% Hong Kong minimum top-up tax (HKMTT) under Pillar Two (Cap. 112 Part 4AA "
            "and Schedules 61-64) and the HKAS 12 current top-up tax provision. Applies to multinational "
            "groups with consolidated revenue of at least EUR 750M in at least 2 of the 4 preceding years "
            "for fiscal years starting on or after 2025-01-01. Set is_multinational_group=false for a "
            "wholly domestic group (no HKMTT or Pillar Two filings). Checks Schedule 61 Part 3 Transitional "
            "CbCR Safe Harbours (De Minimis, Simplified ETR at 16% in 2025 and 17% in 2026, Routine Profits) "
            "on election with all 4 CbCR inputs. Does not track prior elections or failures under the OECD "
            "'once out, always out' rule. Applies the 2025-2033+ Substance-Based Income Exclusion (SBIE), "
            "rounds up to HKD cents and reports in-scope IRD portal deadlines of 6 and 15 months "
            "(18 months for the transition-year return)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "fiscal_year_start_date": {
                    "type": "string",
                    "description": (
                        "Fiscal year start date in YYYY-MM-DD format (routes pre-2025-01-01 vs. 2025..2033+ "
                        "transitional year schedules)."
                    ),
                },
                "preceding_4yr_consolidated_revenues_eur_cents": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "maximum": SIGNED_CENTS_BOUND},
                    "minItems": PRECEDING_WINDOW_YEARS,
                    "maxItems": PRECEDING_WINDOW_YEARS,
                    "description": (
                        "Consolidated annual group revenues in EUR cents for the 4 immediately preceding "
                        "fiscal years (revenue test met when >= 2 years are >= 75_000_000_000 EUR cents)."
                    ),
                },
                "is_multinational_group": {
                    "type": "boolean",
                    "default": True,
                    "description": (
                        "True if the group has an entity or permanent establishment located outside the "
                        "ultimate parent entity's jurisdiction under GloBE rules (Schedule 61, Art. 1.2). "
                        "Use true for a Hong Kong group with a foreign permanent establishment even if all "
                        "entities are in Hong Kong. Use false for a wholly domestic group. Defaults to true."
                    ),
                },
                "is_transition_year": {
                    "type": "boolean",
                    "default": False,
                    "description": "True for the MNE group's Pillar Two transition year (18m vs. 15m Top-Up Tax Return due).",
                },
                "cbcr_safe_harbour_elected": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True when electing Schedule 61 Part 3 Transitional CbCR Safe Harbour (FY 2025 or 2026; "
                        "default False). Note: stateless evaluation does not track OECD 'once out, always out' "
                        "prior-year non-election or failure."
                    ),
                },
                "cbcr_revenue_eur_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Jurisdictional Qualified CbCR Total Revenue in integer EUR cents (>= 0; required when cbcr_safe_harbour_elected=True in FY 2025/2026).",
                },
                "cbcr_profit_before_tax_eur_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_CENTS_BOUND,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Jurisdictional Qualified CbCR Profit (Loss) Before Income Tax in signed EUR cents (required when cbcr_safe_harbour_elected=True in FY 2025/2026).",
                },
                "cbcr_profit_before_tax_hkd_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_CENTS_BOUND,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Jurisdictional Qualified CbCR Profit (Loss) Before Income Tax in signed HKD cents (required when cbcr_safe_harbour_elected=True in FY 2025/2026).",
                },
                "cbcr_simplified_covered_taxes_hkd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Simplified Covered Taxes from Qualified Financial Statements in integer HKD cents (>= 0; required when cbcr_safe_harbour_elected=True in FY 2025/2026).",
                },
                "net_globe_income_hkd_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_CENTS_BOUND,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Jurisdictional Net GloBE Income (or Loss) for Hong Kong entities in signed HKD cents.",
                },
                "adjusted_covered_taxes_hkd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_CENTS_BOUND,
                    "description": "Jurisdictional Adjusted Covered Taxes for Hong Kong entities in integer HKD cents (>= 0).",
                },
                "eligible_payroll_hkd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_CENTS_BOUND,
                    "default": 0,
                    "description": "Eligible payroll costs of eligible employees in Hong Kong in integer HKD cents (>= 0).",
                },
                "eligible_tangible_assets_hkd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_CENTS_BOUND,
                    "default": 0,
                    "description": "Carrying value of eligible tangible assets in Hong Kong in integer HKD cents (>= 0).",
                },
            },
            "required": [
                "fiscal_year_start_date",
                "preceding_4yr_consolidated_revenues_eur_cents",
                "net_globe_income_hkd_cents",
                "adjusted_covered_taxes_hkd_cents",
            ],
        },
    }
]


def _validate_preceding_revenues(raw: Any) -> list[int]:
    if not isinstance(raw, list) or len(raw) != PRECEDING_WINDOW_YEARS:
        raise ValueError(
            f"Field 'preceding_4yr_consolidated_revenues_eur_cents' must be a list of exactly {PRECEDING_WINDOW_YEARS} integers."
        )
    cleaned: list[int] = []
    for idx, val in enumerate(raw):
        if isinstance(val, bool) or not isinstance(val, int):
            raise ValueError(
                f"preceding_4yr_consolidated_revenues_eur_cents[{idx}] must be an integer (no booleans or floats)."
            )
        if val < 0 or val > SIGNED_CENTS_BOUND:
            raise ValueError(
                f"preceding_4yr_consolidated_revenues_eur_cents[{idx}] out of range (0..{SIGNED_CENTS_BOUND})."
            )
        cleaned.append(val)
    return cleaned


def _require_nonneg_int(val: Any, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > SIGNED_CENTS_BOUND:
        raise ValueError(f"Field {name!r} must be an integer in 0..{SIGNED_CENTS_BOUND}.")
    return val


def _require_signed_int(val: Any, name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < -SIGNED_CENTS_BOUND or val > SIGNED_CENTS_BOUND:
        raise ValueError(f"Field {name!r} must be a signed integer in -{SIGNED_CENTS_BOUND}..{SIGNED_CENTS_BOUND}.")
    return val


def eval_hkmtt_pillar2(
    *,
    fiscal_year_start_date: str,
    preceding_4yr_consolidated_revenues_eur_cents: list[int],
    is_multinational_group: bool = True,
    is_transition_year: bool = False,
    cbcr_safe_harbour_elected: bool = False,
    cbcr_revenue_eur_cents: int | None = None,
    cbcr_profit_before_tax_eur_cents: int | None = None,
    cbcr_profit_before_tax_hkd_cents: int | None = None,
    cbcr_simplified_covered_taxes_hkd_cents: int | None = None,
    net_globe_income_hkd_cents: int,
    adjusted_covered_taxes_hkd_cents: int,
    eligible_payroll_hkd_cents: int = 0,
    eligible_tangible_assets_hkd_cents: int = 0,
) -> dict[str, Any]:
    """Evaluate Cap. 112 Part 4AA HKMTT & Transitional CbCR Safe Harbours.

    Note on OECD Transitional CbCR Safe Harbour ("once out, always out"):
    each call is stateless and does not track whether the MNE group failed
    to elect or failed to qualify in an earlier transitional fiscal year.
    """
    parsed_fy_start = req_iso_date(fiscal_year_start_date, "fiscal_year_start_date")
    fy_start_iso = parsed_fy_start.isoformat()
    fiscal_year = parsed_fy_start.year

    revenues = _validate_preceding_revenues(preceding_4yr_consolidated_revenues_eur_cents)
    if not isinstance(is_multinational_group, bool):
        raise ValueError("Field 'is_multinational_group' must be a boolean.")
    if not isinstance(is_transition_year, bool):
        raise ValueError("Field 'is_transition_year' must be a boolean.")
    if not isinstance(cbcr_safe_harbour_elected, bool):
        raise ValueError("Field 'cbcr_safe_harbour_elected' must be a boolean.")

    cbcr_rev_eur = (
        _require_nonneg_int(cbcr_revenue_eur_cents, "cbcr_revenue_eur_cents")
        if cbcr_revenue_eur_cents is not None
        else None
    )
    cbcr_pbt_eur = (
        _require_signed_int(cbcr_profit_before_tax_eur_cents, "cbcr_profit_before_tax_eur_cents")
        if cbcr_profit_before_tax_eur_cents is not None
        else None
    )
    cbcr_pbt_hkd = (
        _require_signed_int(cbcr_profit_before_tax_hkd_cents, "cbcr_profit_before_tax_hkd_cents")
        if cbcr_profit_before_tax_hkd_cents is not None
        else None
    )
    cbcr_tax_hkd = (
        _require_nonneg_int(cbcr_simplified_covered_taxes_hkd_cents, "cbcr_simplified_covered_taxes_hkd_cents")
        if cbcr_simplified_covered_taxes_hkd_cents is not None
        else None
    )
    globe_income_hkd = _require_signed_int(net_globe_income_hkd_cents, "net_globe_income_hkd_cents")
    covered_taxes_hkd = _require_nonneg_int(adjusted_covered_taxes_hkd_cents, "adjusted_covered_taxes_hkd_cents")
    payroll_hkd = _require_nonneg_int(eligible_payroll_hkd_cents, "eligible_payroll_hkd_cents")
    assets_hkd = _require_nonneg_int(eligible_tangible_assets_hkd_cents, "eligible_tangible_assets_hkd_cents")

    params = load_fact_json(FACT_FILE)
    commencement_date = str(params["commencement_date"])
    scope_cfg = params["scope_gate"]
    rev_threshold_eur_cents = int(scope_cfg["consolidated_revenue_threshold_eur_cents"])
    min_qual_years = int(scope_cfg["min_qualifying_years"])

    globe_cfg = params["globe_minimum_tax"]
    min_etr_pct = int(globe_cfg["minimum_etr_pct"])
    bps_denom = int(globe_cfg["bps_denominator"])

    sh_cfg = params["transitional_cbcr_safe_harbour"]
    de_minimis_rev_lt = int(sh_cfg["de_minimis_revenue_lt_eur_cents"])
    de_minimis_pbt_lt = int(sh_cfg["de_minimis_pbt_lt_eur_cents"])
    etr_thresholds_by_year = sh_cfg["simplified_etr_threshold_bps_by_year"]

    deadlines_cfg = params["filing_deadlines"]
    notif_months = int(deadlines_cfg["notification_due_months_after_fye"])
    ret_std_months = int(deadlines_cfg["return_standard_due_months_after_fye"])
    ret_trans_months = int(deadlines_cfg["return_transition_year_due_months_after_fye"])

    sbie_table = params["sbie_transitional_bps_by_year"]
    sbie_perm = params["sbie_permanent_2033_plus_bps"]
    utpr_in_force = bool(params["utpr_in_force"])

    years_meeting_750m_eur_threshold = sum(1 for r in revenues if r >= rev_threshold_eur_cents)
    commenced = fy_start_iso >= commencement_date
    in_pillar2_scope = (
        commenced and is_multinational_group and years_meeting_750m_eur_threshold >= min_qual_years
    )

    fy_key = str(fiscal_year)
    if not commenced:
        sbie_payroll_rate_bps = 0
        sbie_tangible_asset_rate_bps = 0
    elif fy_key in sbie_table:
        sbie_row = sbie_table[fy_key]
        sbie_payroll_rate_bps = int(sbie_row["payroll_bps"])
        sbie_tangible_asset_rate_bps = int(sbie_row["tangible_asset_bps"])
    else:
        sbie_payroll_rate_bps = int(sbie_perm["payroll_bps"])
        sbie_tangible_asset_rate_bps = int(sbie_perm["tangible_asset_bps"])

    sbie_payroll_hkd_cents = (payroll_hkd * sbie_payroll_rate_bps) // bps_denom
    sbie_tangible_assets_hkd_cents = (assets_hkd * sbie_tangible_asset_rate_bps) // bps_denom
    sbie_total_hkd_cents = sbie_payroll_hkd_cents + sbie_tangible_assets_hkd_cents

    cbcr_simplified_etr_threshold_bps: int | None = (
        int(etr_thresholds_by_year[fy_key]) if (commenced and fy_key in etr_thresholds_by_year) else None
    )

    if cbcr_safe_harbour_elected and cbcr_simplified_etr_threshold_bps is not None:
        missing_cbcr_fields = [
            fname
            for fname, fval in (
                ("cbcr_revenue_eur_cents", cbcr_rev_eur),
                ("cbcr_profit_before_tax_eur_cents", cbcr_pbt_eur),
                ("cbcr_profit_before_tax_hkd_cents", cbcr_pbt_hkd),
                ("cbcr_simplified_covered_taxes_hkd_cents", cbcr_tax_hkd),
            )
            if fval is None
        ]
        if missing_cbcr_fields:
            raise ValueError(
                "Missing required CbCR Safe Harbour field(s) for active Transitional CbCR window: "
                + ", ".join(missing_cbcr_fields)
            )

    globe_etr_floor_bps: int | None = (
        (covered_taxes_hkd * bps_denom) // globe_income_hkd if globe_income_hkd > 0 else None
    )

    if not in_pillar2_scope:
        safe_harbour_qualified = False
        safe_harbour_basis = "none"
        full_globe_calculation_required = False
        excess_profit_hkd_cents = 0
        hkmtt_topup_tax_hkd_cents = 0
        hkas12_current_topup_provision_hkd_cents = 0
        portal_filing_mandatory = False
        topup_tax_notification_due_months_after_fye: int | None = None
        topup_tax_return_due_months_after_fye: int | None = None
    else:
        portal_filing_mandatory = True
        topup_tax_notification_due_months_after_fye = notif_months
        topup_tax_return_due_months_after_fye = ret_trans_months if is_transition_year else ret_std_months

        safe_harbour_qualified = False
        safe_harbour_basis = "none"
        if cbcr_safe_harbour_elected and cbcr_simplified_etr_threshold_bps is not None:
            assert (
                cbcr_rev_eur is not None
                and cbcr_pbt_eur is not None
                and cbcr_pbt_hkd is not None
                and cbcr_tax_hkd is not None
            )
            if cbcr_rev_eur < de_minimis_rev_lt and cbcr_pbt_eur < de_minimis_pbt_lt:
                safe_harbour_qualified = True
                safe_harbour_basis = "de_minimis"
            elif (
                cbcr_pbt_hkd > 0
                and (cbcr_tax_hkd * bps_denom) >= (cbcr_simplified_etr_threshold_bps * cbcr_pbt_hkd)
            ):
                safe_harbour_qualified = True
                safe_harbour_basis = "simplified_etr"
            elif cbcr_pbt_hkd <= sbie_total_hkd_cents:
                safe_harbour_qualified = True
                safe_harbour_basis = "routine_profits"

        if safe_harbour_qualified:
            full_globe_calculation_required = False
            excess_profit_hkd_cents = 0
            hkmtt_topup_tax_hkd_cents = 0
            hkas12_current_topup_provision_hkd_cents = 0
        else:
            full_globe_calculation_required = True
            excess_profit_hkd_cents = max(0, globe_income_hkd - sbie_total_hkd_cents)
            if (
                globe_income_hkd > 0
                and excess_profit_hkd_cents > 0
                and (min_etr_pct * globe_income_hkd) > (100 * covered_taxes_hkd)
            ):
                numer = (min_etr_pct * globe_income_hkd - 100 * covered_taxes_hkd) * excess_profit_hkd_cents
                denom = 100 * globe_income_hkd
                hkmtt_topup_tax_hkd_cents = (numer + denom - 1) // denom
            else:
                hkmtt_topup_tax_hkd_cents = 0
            hkas12_current_topup_provision_hkd_cents = hkmtt_topup_tax_hkd_cents

    return {
        "ok": True,
        "rule_id": RULE_ID,
        # The Lean scope model assumes an MNE group, even before commencement or below the threshold.
        "verification_tier": VERIFICATION_TIER if is_multinational_group else "tier2_boundary_swept",
        "lean_theorems": list(LEAN_THEOREMS) if is_multinational_group else [],
        "fiscal_year": fiscal_year,
        "years_meeting_750m_eur_threshold": years_meeting_750m_eur_threshold,
        "in_pillar2_scope": in_pillar2_scope,
        "sbie_payroll_rate_bps": sbie_payroll_rate_bps,
        "sbie_tangible_asset_rate_bps": sbie_tangible_asset_rate_bps,
        "sbie_payroll_hkd_cents": sbie_payroll_hkd_cents,
        "sbie_tangible_assets_hkd_cents": sbie_tangible_assets_hkd_cents,
        "sbie_total_hkd_cents": sbie_total_hkd_cents,
        "cbcr_simplified_etr_threshold_bps": cbcr_simplified_etr_threshold_bps,
        "safe_harbour_qualified": safe_harbour_qualified,
        "safe_harbour_basis": safe_harbour_basis,
        "full_globe_calculation_required": full_globe_calculation_required,
        "globe_etr_floor_bps": globe_etr_floor_bps,
        "excess_profit_hkd_cents": excess_profit_hkd_cents,
        "hkmtt_topup_tax_hkd_cents": hkmtt_topup_tax_hkd_cents,
        "hkas12_current_topup_provision_hkd_cents": hkas12_current_topup_provision_hkd_cents,
        "utpr_in_force": utpr_in_force,
        "portal_filing_mandatory": portal_filing_mandatory,
        "topup_tax_notification_due_months_after_fye": topup_tax_notification_due_months_after_fye,
        "topup_tax_return_due_months_after_fye": topup_tax_return_due_months_after_fye,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_hkmtt_pillar2_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if "fiscal_year_start_date" not in arguments or arguments["fiscal_year_start_date"] is None:
        raise ValueError("Missing required string field: fiscal_year_start_date")
    fy_start_iso = req_iso_date(arguments["fiscal_year_start_date"], "fiscal_year_start_date").isoformat()
    revenues = _validate_preceding_revenues(arguments.get("preceding_4yr_consolidated_revenues_eur_cents"))

    for field in ("is_multinational_group", "is_transition_year", "cbcr_safe_harbour_elected"):
        if field in arguments and arguments[field] is None:
            raise ValueError(f"Field {field!r} must be a boolean.")
    is_multinational_group = req_bool(arguments, "is_multinational_group", default=True)
    is_transition_year = req_bool(arguments, "is_transition_year", default=False)
    cbcr_safe_harbour_elected = req_bool(arguments, "cbcr_safe_harbour_elected", default=False)

    for opt_int_field in (
        "cbcr_revenue_eur_cents",
        "cbcr_profit_before_tax_eur_cents",
        "cbcr_profit_before_tax_hkd_cents",
        "cbcr_simplified_covered_taxes_hkd_cents",
        "eligible_payroll_hkd_cents",
        "eligible_tangible_assets_hkd_cents",
    ):
        if opt_int_field in arguments and arguments[opt_int_field] is None:
            raise ValueError(f"Field {opt_int_field!r} cannot be null.")

    cbcr_revenue_eur_cents = (
        req_int(arguments, "cbcr_revenue_eur_cents", min_val=0, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_revenue_eur_cents" in arguments
        else None
    )
    cbcr_profit_before_tax_eur_cents = (
        req_int(
            arguments,
            "cbcr_profit_before_tax_eur_cents",
            min_val=-SIGNED_CENTS_BOUND,
            max_val=SIGNED_CENTS_BOUND,
        )
        if "cbcr_profit_before_tax_eur_cents" in arguments
        else None
    )
    cbcr_profit_before_tax_hkd_cents = (
        req_int(
            arguments,
            "cbcr_profit_before_tax_hkd_cents",
            min_val=-SIGNED_CENTS_BOUND,
            max_val=SIGNED_CENTS_BOUND,
        )
        if "cbcr_profit_before_tax_hkd_cents" in arguments
        else None
    )
    cbcr_simplified_covered_taxes_hkd_cents = (
        req_int(arguments, "cbcr_simplified_covered_taxes_hkd_cents", min_val=0, max_val=SIGNED_CENTS_BOUND)
        if "cbcr_simplified_covered_taxes_hkd_cents" in arguments
        else None
    )
    net_globe_income_hkd_cents = req_int(
        arguments,
        "net_globe_income_hkd_cents",
        min_val=-SIGNED_CENTS_BOUND,
        max_val=SIGNED_CENTS_BOUND,
    )
    adjusted_covered_taxes_hkd_cents = req_int(
        arguments,
        "adjusted_covered_taxes_hkd_cents",
        min_val=0,
        max_val=SIGNED_CENTS_BOUND,
    )
    eligible_payroll_hkd_cents = req_int(
        arguments, "eligible_payroll_hkd_cents", default=0, min_val=0, max_val=SIGNED_CENTS_BOUND
    )
    eligible_tangible_assets_hkd_cents = req_int(
        arguments, "eligible_tangible_assets_hkd_cents", default=0, min_val=0, max_val=SIGNED_CENTS_BOUND
    )

    return eval_hkmtt_pillar2(
        fiscal_year_start_date=fy_start_iso,
        preceding_4yr_consolidated_revenues_eur_cents=revenues,
        is_multinational_group=is_multinational_group,
        is_transition_year=is_transition_year,
        cbcr_safe_harbour_elected=cbcr_safe_harbour_elected,
        cbcr_revenue_eur_cents=cbcr_revenue_eur_cents,
        cbcr_profit_before_tax_eur_cents=cbcr_profit_before_tax_eur_cents,
        cbcr_profit_before_tax_hkd_cents=cbcr_profit_before_tax_hkd_cents,
        cbcr_simplified_covered_taxes_hkd_cents=cbcr_simplified_covered_taxes_hkd_cents,
        net_globe_income_hkd_cents=net_globe_income_hkd_cents,
        adjusted_covered_taxes_hkd_cents=adjusted_covered_taxes_hkd_cents,
        eligible_payroll_hkd_cents=eligible_payroll_hkd_cents,
        eligible_tangible_assets_hkd_cents=eligible_tangible_assets_hkd_cents,
    )


HANDLERS = {"hk_hkmtt_pillar2_eval": handle_hk_hkmtt_pillar2_eval}
