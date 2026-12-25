"""Cap. 112 Part 4 Div. 3A ss. 15H-15T FSIE Regime & Participation Exemption (?packs=statutes).

Delegates HK profits tax calculation on the chargeable portion to `engine.eval_tax("profits", ...)`,
which defaults to 2026/27 (zero one-off reduction).
"""

from __future__ import annotations

from typing import Any

from hk_rules_mcp import engine
from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
TOOL_NAME = "hk_cap112_fsie_eval"
FACT_FILE = "facts/cap112_fsie_participation.json"
RULE_ID = "ird.cap112.ss15h_15t_fsie_participation"
VERIFICATION_TIER = "tier2_boundary_swept"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap112_fsie_initial_commencement": "2023-01-01",
    "cap112_fsie_expanded_disposal_gains": "2024-01-01",
}

INCOME_TYPES: tuple[str, ...] = (
    "interest",
    "dividend",
    "ip_income",
    "equity_disposal_gain",
    "ip_disposal_gain",
    "non_ip_disposal_gain",
)
IP_ASSET_TYPES: tuple[str, ...] = (
    "patent",
    "copyrighted_software",
    "plant_variety_right",
    "trademark",
    "other_ineligible_ip",
)

MAX_CENTS_BOUND = 10**16
MAX_MONTHS_BOUND = 1200

_ALLOWED_KEYS: frozenset[str] = frozenset(
    {
        "receipt_date",
        "disposal_date",
        "income_type",
        "gross_income_cents",
        "is_mne_entity",
        "received_in_hk",
        "is_hk_resident_or_hk_pe",
        "is_pure_equity_holding_entity",
        "meets_full_economic_substance",
        "meets_reduced_economic_substance",
        "equity_holding_bps",
        "holding_months_prior",
        "foreign_headline_cit_bps",
        "subject_to_tax",
        "passes_anti_abuse_main_purpose",
        "has_hybrid_dividend_deduction",
        "ip_asset_type",
        "is_marketing_or_trademark_ip",
        "nexus_qualifying_expenditure_cents",
        "nexus_non_qualifying_expenditure_cents",
        "is_intra_group_transfer",
        "transfer_association_bps",
        "both_entities_chargeable_to_hk_tax",
        "post_transfer_holding_months",
        "foreign_tax_paid_cents",
        "two_tier_elected",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluates Hong Kong Cap. 112 Part 4 Div. 3A ss. 15H-15T Foreign-sourced Income Exemption (FSIE) regime "
            "in exact integer HK cents/bps/months: MNE entity scope, dual accrued-and-received pre/post-2024-01-01 "
            "expansion to IP and non-IP disposal gains, pure equity-holding vs non-pure economic substance (s. 15K), "
            "OECD IP nexus fraction with 30% uplift capped at 100% and marketing/trademark IP exclusion (s. 15L / "
            "Sch. 17FC), intra-group transfer relief (s. 15OA) with 75% association and 24-month clawback (s. 15OB), "
            "participation exemption (s. 15M: 5% equity / 12m) with s. 15N subject-to-tax/15%/anti-abuse/anti-hybrid "
            "switches, and Cap. 112 profits tax (2026/27 baseline, zero one-off reduction) with FTC cap."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "receipt_date": {
                    "type": "string",
                    "description": (
                        "YYYY-MM-DD date specified foreign-sourced income is received in HK "
                        "(used with optional disposal_date for dual accrued-and-received transitional routing)."
                    ),
                },
                "disposal_date": {
                    "type": "string",
                    "description": (
                        "Optional YYYY-MM-DD accrual/disposal date (must be <= receipt_date). "
                        "Under IRD transitional rules, a disposal gain enters the 2023/2024 FSIE regime only when "
                        "both disposal_date and receipt_date meet the commencement cutoff."
                    ),
                },
                "income_type": {
                    "type": "string",
                    "enum": list(INCOME_TYPES),
                    "description": "Specified foreign-sourced income class.",
                },
                "gross_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "description": "Gross specified foreign-sourced income or disposal gain in exact HK cents.",
                },
                "is_mne_entity": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if taxpayer is a constituent entity of an MNE group (False excludes standalone non-MNE).",
                },
                "received_in_hk": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if income is remitted to, transmitted to, or brought into HK (s. 15H(5)).",
                },
                "is_hk_resident_or_hk_pe": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if HK resident person or non-HK resident with a PE in HK (s. 15M gate).",
                },
                "is_pure_equity_holding_entity": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True if entity is a pure equity-holding entity eligible for reduced substance "
                        "(dividends and equity disposal gains only; non-equity classes require full substance)."
                    ),
                },
                "meets_full_economic_substance": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if entity meets full HK economic substance (qualified employees & opex).",
                },
                "meets_reduced_economic_substance": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if pure equity-holding entity meets reduced HK economic substance (filings & HR/premises).",
                },
                "equity_holding_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "default": 0,
                    "description": "Equity interest held in investee in basis points (500 = 5% cliff, s. 15M).",
                },
                "holding_months_prior": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS_BOUND,
                    "default": 0,
                    "description": "Continuous holding period in months immediately prior to accrual/receipt (12m cliff, s. 15M).",
                },
                "foreign_headline_cit_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "default": 0,
                    "description": "Foreign headline corporate tax rate in basis points (1500 = 15% cliff, s. 15N).",
                },
                "subject_to_tax": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if foreign income or underlying profits are subject to tax outside HK (s. 15N).",
                },
                "passes_anti_abuse_main_purpose": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if arrangement passes s. 15N main purpose anti-abuse test.",
                },
                "has_hybrid_dividend_deduction": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if dividend payment is deductible for foreign payer tax (s. 15N anti-hybrid switch).",
                },
                "ip_asset_type": {
                    "type": "string",
                    "enum": list(IP_ASSET_TYPES),
                    "default": "patent",
                    "description": "IP asset classification for s. 15L / Sch. 17FC nexus exception.",
                },
                "is_marketing_or_trademark_ip": {
                    "type": "boolean",
                    "default": False,
                    "description": "True to explicitly mark IP as marketing/trademark IP excluded from nexus relief.",
                },
                "nexus_qualifying_expenditure_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Qualifying R&D expenditure (EE) in HK cents for OECD IP nexus fraction.",
                },
                "nexus_non_qualifying_expenditure_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Non-qualifying expenditure (NE) in HK cents for OECD IP nexus fraction.",
                },
                "is_intra_group_transfer": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if disposal gain arises from an intra-group transfer under s. 15OA (from 2024-01-01).",
                },
                "transfer_association_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "default": 0,
                    "description": "Association percentage between transferor and transferee in bps (7500 = 75% cliff, s. 15OA).",
                },
                "both_entities_chargeable_to_hk_tax": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if both transferor and transferee remain chargeable to HK profits tax (s. 15OA).",
                },
                "post_transfer_holding_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS_BOUND,
                    "description": (
                        "Post-transfer association/chargeability holding period in months (24m clawback cliff, s. 15OB). "
                        "Required when is_intra_group_transfer is true."
                    ),
                },
                "foreign_tax_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Foreign tax paid in HK cents eligible for foreign tax credit against HK profits tax.",
                },
                "two_tier_elected": {
                    "type": "boolean",
                    "default": False,
                    "description": "True to compute HK profits tax on taxable portion using Cap. 112 two-tiered rates.",
                },
            },
            "required": ["receipt_date", "income_type", "gross_income_cents"],
            "additionalProperties": False,
        },
    }
]


def _eval_nexus(
    *,
    gross_cents: int,
    ip_asset_type: str,
    is_marketing_ip: bool,
    ee_cents: int,
    ne_cents: int,
    params: dict[str, Any],
) -> dict[str, Any]:
    bps_denom = int(params["bps_denominator"])
    nexus_cfg = params["ip_nexus"]
    qualifying_types = tuple(nexus_cfg["qualifying_ip_asset_types"])
    uplift_num = int(nexus_cfg["uplift_numerator"])
    uplift_den = int(nexus_cfg["uplift_denominator"])

    asset_qualifies = (ip_asset_type in qualifying_types) and (not is_marketing_ip)
    te_cents = ee_cents + ne_cents

    if not asset_qualifies:
        return {
            "ip_asset_qualifies": False,
            "marketing_or_ineligible_ip_excluded": True,
            "nexus_qualifying_expenditure_cents": ee_cents,
            "nexus_non_qualifying_expenditure_cents": ne_cents,
            "nexus_total_expenditure_cents": te_cents,
            "nexus_uplift_capped_at_100pct": False,
            "nexus_ratio_bps": 0,
            "exempt_cents": 0,
            "taxable_cents": gross_cents,
        }

    if te_cents == 0:
        return {
            "ip_asset_qualifies": True,
            "marketing_or_ineligible_ip_excluded": False,
            "nexus_qualifying_expenditure_cents": ee_cents,
            "nexus_non_qualifying_expenditure_cents": ne_cents,
            "nexus_total_expenditure_cents": 0,
            "nexus_uplift_capped_at_100pct": False,
            "nexus_ratio_bps": 0,
            "exempt_cents": 0,
            "taxable_cents": gross_cents,
        }

    uplifted_num = min(te_cents * uplift_den, ee_cents * uplift_num)
    nexus_den = te_cents * uplift_den
    capped = ee_cents * uplift_num >= te_cents * uplift_den
    ratio_bps = (uplifted_num * bps_denom) // nexus_den
    exempt_cents = (gross_cents * uplifted_num) // nexus_den
    taxable_cents = gross_cents - exempt_cents

    return {
        "ip_asset_qualifies": True,
        "marketing_or_ineligible_ip_excluded": False,
        "nexus_qualifying_expenditure_cents": ee_cents,
        "nexus_non_qualifying_expenditure_cents": ne_cents,
        "nexus_total_expenditure_cents": te_cents,
        "nexus_uplift_capped_at_100pct": capped,
        "nexus_ratio_bps": ratio_bps,
        "exempt_cents": exempt_cents,
        "taxable_cents": taxable_cents,
    }


def _evaluate_participation(
    *,
    income_type: str,
    is_hk_resident_or_pe: bool,
    equity_holding_bps: int,
    holding_months_prior: int,
    foreign_headline_cit_bps: int,
    subject_to_tax: bool,
    passes_main_purpose: bool,
    has_hybrid_deduction: bool,
    params: dict[str, Any],
) -> dict[str, Any]:
    pe_cfg = params["participation_exemption"]
    eligible_classes = tuple(pe_cfg["eligible_income_classes"])
    min_equity_bps = int(pe_cfg["min_equity_holding_bps"])
    min_months = int(pe_cfg["min_continuous_holding_months"])
    min_headline_bps = int(pe_cfg["min_foreign_headline_cit_bps"])

    class_eligible = income_type in eligible_classes
    equity_ok = equity_holding_bps >= min_equity_bps
    holding_ok = holding_months_prior >= min_months
    threshold_ok = class_eligible and is_hk_resident_or_pe and equity_ok and holding_ok

    headline_ok = foreign_headline_cit_bps >= min_headline_bps
    hybrid_ok = not (income_type == "dividend" and has_hybrid_deduction)
    anti_abuse_ok = headline_ok and subject_to_tax and passes_main_purpose and hybrid_ok
    qualified = threshold_ok and anti_abuse_ok

    failure_basis: str | None = None
    if not class_eligible:
        failure_basis = "participation_class_not_eligible"
    elif not is_hk_resident_or_pe:
        failure_basis = "fsie_taxable_not_hk_resident_or_pe"
    elif not equity_ok or not holding_ok:
        failure_basis = "fsie_taxable_participation_threshold_failed"
    elif not headline_ok:
        failure_basis = "fsie_s15n_low_headline_rate_switchover"
    elif not subject_to_tax:
        failure_basis = "fsie_s15n_subject_to_tax_failed"
    elif not passes_main_purpose:
        failure_basis = "fsie_s15n_anti_abuse_main_purpose_failed"
    elif not hybrid_ok:
        failure_basis = "fsie_s15n_hybrid_mismatch_failed"

    return {
        "class_eligible": class_eligible,
        "is_hk_resident_or_hk_pe": is_hk_resident_or_pe,
        "equity_holding_ok": equity_ok,
        "holding_months_ok": holding_ok,
        "headline_rate_ok": headline_ok,
        "subject_to_tax_ok": subject_to_tax,
        "anti_abuse_main_purpose_ok": passes_main_purpose,
        "anti_hybrid_ok": hybrid_ok,
        "qualified": qualified,
        "failure_basis": failure_basis,
    }


def handle_hk_cap112_fsie_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown = set(arguments.keys()) - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown field(s): {sorted(unknown)}")
    for k in _ALLOWED_KEYS:
        if k in arguments and arguments[k] is None:
            raise ValueError(f"Field {k!r} cannot be null.")

    if "receipt_date" not in arguments:
        raise ValueError("Missing required string field: receipt_date")
    receipt_dt = req_iso_date(arguments.get("receipt_date"), "receipt_date")
    receipt_iso = receipt_dt.isoformat()

    disposal_iso: str | None = None
    if "disposal_date" in arguments:
        disposal_dt = req_iso_date(arguments.get("disposal_date"), "disposal_date")
        disposal_iso = disposal_dt.isoformat()
        if disposal_dt > receipt_dt:
            raise ValueError("disposal_date cannot be after receipt_date.")

    # IRD dual accrued-and-received transitional rule: when disposal_date is supplied,
    # both disposal_date and receipt_date must be >= the regime cutoff.
    effective_date_iso = disposal_iso if disposal_iso is not None else receipt_iso

    income_type = req_enum(arguments, "income_type", INCOME_TYPES)
    gross_cents = req_int(arguments, "gross_income_cents", min_val=0, max_val=MAX_CENTS_BOUND)

    is_mne_entity = req_bool(arguments, "is_mne_entity", default=True)
    received_in_hk = req_bool(arguments, "received_in_hk", default=True)
    is_hk_resident_or_pe = req_bool(arguments, "is_hk_resident_or_hk_pe", default=True)

    is_pure_equity_holding = req_bool(arguments, "is_pure_equity_holding_entity", default=False)
    meets_full_substance = req_bool(arguments, "meets_full_economic_substance", default=False)
    meets_reduced_substance = req_bool(arguments, "meets_reduced_economic_substance", default=False)

    equity_holding_bps = req_int(arguments, "equity_holding_bps", default=0, min_val=0, max_val=10_000)
    holding_months_prior = req_int(arguments, "holding_months_prior", default=0, min_val=0, max_val=MAX_MONTHS_BOUND)
    foreign_headline_cit_bps = req_int(arguments, "foreign_headline_cit_bps", default=0, min_val=0, max_val=10_000)
    subject_to_tax = req_bool(arguments, "subject_to_tax", default=False)
    passes_main_purpose = req_bool(arguments, "passes_anti_abuse_main_purpose", default=True)
    has_hybrid_deduction = req_bool(arguments, "has_hybrid_dividend_deduction", default=False)

    ip_asset_type = req_enum(arguments, "ip_asset_type", IP_ASSET_TYPES, default="patent")
    is_marketing_ip = req_bool(arguments, "is_marketing_or_trademark_ip", default=False)
    nexus_ee_cents = req_int(arguments, "nexus_qualifying_expenditure_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)
    nexus_ne_cents = req_int(arguments, "nexus_non_qualifying_expenditure_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)

    is_intra_group_transfer = req_bool(arguments, "is_intra_group_transfer", default=False)
    transfer_association_bps = req_int(arguments, "transfer_association_bps", default=0, min_val=0, max_val=10_000)
    both_hk_taxable = req_bool(arguments, "both_entities_chargeable_to_hk_tax", default=True)
    if is_intra_group_transfer and "post_transfer_holding_months" not in arguments:
        raise ValueError("post_transfer_holding_months is required when is_intra_group_transfer is true.")
    post_transfer_months = (
        req_int(arguments, "post_transfer_holding_months", min_val=0, max_val=MAX_MONTHS_BOUND)
        if "post_transfer_holding_months" in arguments
        else 0
    )

    foreign_tax_paid_cents = req_int(arguments, "foreign_tax_paid_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)
    two_tier_elected = req_bool(arguments, "two_tier_elected", default=False)

    params = load_fact_json(FACT_FILE)
    cutoffs = params["cutoffs"]
    fsie_2023_date = str(cutoffs["fsie_initial_commencement_date"])
    fsie_2024_date = str(cutoffs["fsie_expanded_disposal_gains_date"])
    ig_relief_date = str(cutoffs["intra_group_transfer_relief_date"])

    ig_cfg = params["intra_group_transfer_relief"]
    ig_eligible_classes = tuple(ig_cfg["eligible_income_classes"])
    ig_min_assoc_bps = int(ig_cfg["min_association_bps"])
    ig_min_months = int(ig_cfg["min_post_transfer_holding_months"])

    pure_reduced_classes = tuple(params["economic_substance"]["pure_equity_holding_reduced_classes"])
    ip_nexus_classes = tuple(params["ip_nexus"]["eligible_income_classes"])
    expanded_2024_classes = ("ip_disposal_gain", "non_ip_disposal_gain")

    if effective_date_iso < fsie_2023_date:
        regime_applied = "cap112_pre_2023_territorial"
    elif effective_date_iso < fsie_2024_date:
        regime_applied = "cap112_fsie_2023_regime"
    else:
        regime_applied = "cap112_fsie_2024_expanded_regime"

    in_fsie_scope = False
    exemption_basis = ""
    statutory_basis = "Cap. 112 Part 4 Div. 3A s. 15H"
    exempt_cents = gross_cents
    taxable_cents = 0
    economic_substance_test = "not_applicable"
    economic_substance_satisfied = False
    intra_group_relief_applied = False
    intra_group_relief_clawed_back = False
    intra_group_eligible_initial = False
    nexus_detail: dict[str, Any] | None = None
    participation_detail: dict[str, Any] | None = None
    stale_weight_warning: str | None = None

    # 1. Dual accrued-and-received effective-date routing & MNE / receipt scope gates
    if effective_date_iso < fsie_2023_date:
        exemption_basis = "pre_2023_territorial_offshore"
        statutory_basis = "Cap. 112 s. 14 (pre-2023 territorial baseline)"
    elif effective_date_iso < fsie_2024_date and income_type in expanded_2024_classes:
        exemption_basis = (
            "pre_2024_disposal_gain_excluded_by_transitional_rule"
            if disposal_iso is not None and receipt_iso >= fsie_2024_date
            else "pre_2024_non_equity_disposal_gain_excluded"
        )
        statutory_basis = "Cap. 112 Part 4 Div. 3A s. 15H (2023 FSIE excludes non-equity disposal gains)"
    elif not is_mne_entity:
        exemption_basis = "non_mne_excluded_from_fsie"
        statutory_basis = "Cap. 112 Part 4 Div. 3A s. 15H (standalone non-MNE excluded)"
    elif not received_in_hk:
        exemption_basis = "not_received_in_hk"
        statutory_basis = "Cap. 112 Part 4 Div. 3A s. 15H(5) / s. 15I"
    else:
        in_fsie_scope = True
        if effective_date_iso >= fsie_2024_date and income_type in expanded_2024_classes:
            stale_weight_warning = (
                "From 2024-01-01, Cap. 112 Part 4 Div. 3A FSIE covers foreign-sourced IP and non-IP disposal gains "
                "accrued and received in HK by MNE entities unless an exception or intra-group relief applies."
            )

        # 2. Intra-group transfer relief (Exception 4, s. 15OA; clawback s. 15OB, effective 2024-01-01)
        if (
            is_intra_group_transfer
            and effective_date_iso >= ig_relief_date
            and income_type in ig_eligible_classes
        ):
            intra_group_eligible_initial = (
                transfer_association_bps >= ig_min_assoc_bps and both_hk_taxable
            )
            if intra_group_eligible_initial:
                if post_transfer_months >= ig_min_months:
                    intra_group_relief_applied = True
                    exempt_cents = gross_cents
                    taxable_cents = 0
                    exemption_basis = "fsie_s15oa_intra_group_transfer_relief"
                    statutory_basis = "Cap. 112 s. 15OA"
                else:
                    # Under s. 15OB, relief ceases; still evaluate Exceptions 1-3 below before deeming taxable.
                    intra_group_relief_clawed_back = True

        # 3. IP Income / IP Disposal Gain -> OECD Nexus Exception (Exception 2, s. 15L / Sch. 17FC)
        if not intra_group_relief_applied and income_type in ip_nexus_classes:
            nexus_detail = _eval_nexus(
                gross_cents=gross_cents,
                ip_asset_type=ip_asset_type,
                is_marketing_ip=is_marketing_ip,
                ee_cents=nexus_ee_cents,
                ne_cents=nexus_ne_cents,
                params=params,
            )
            exempt_cents = nexus_detail["exempt_cents"]
            taxable_cents = nexus_detail["taxable_cents"]
            if nexus_detail["marketing_or_ineligible_ip_excluded"]:
                exemption_basis = "fsie_marketing_or_ineligible_ip_excluded"
                statutory_basis = "Cap. 112 s. 15L / Sch. 17FC (non-qualifying IP excluded)"
            elif nexus_detail["nexus_total_expenditure_cents"] == 0:
                exemption_basis = "fsie_ip_nexus_zero_expenditure"
                statutory_basis = "Cap. 112 s. 15L / Sch. 17FC"
            elif taxable_cents == 0:
                exemption_basis = "fsie_s15l_ip_nexus_full_exemption"
                statutory_basis = "Cap. 112 s. 15L / Sch. 17FC"
            else:
                exemption_basis = "fsie_s15l_ip_nexus_partial_exemption"
                statutory_basis = "Cap. 112 s. 15L / Sch. 17FC"
            if intra_group_relief_clawed_back and exempt_cents == 0 and taxable_cents > 0:
                exemption_basis = "fsie_s15ob_intra_group_relief_clawback"
                statutory_basis = "Cap. 112 s. 15OB (24-month clawback)"

        # 4. Non-IP Income -> Economic Substance (Exception 1, s. 15K) then Participation Exemption (Exception 3, ss. 15M-15O)
        elif not intra_group_relief_applied:
            if is_pure_equity_holding:
                if income_type in pure_reduced_classes:
                    economic_substance_test = "reduced_pure_equity_holding"
                    economic_substance_satisfied = meets_reduced_substance
                else:
                    economic_substance_test = "full_required_for_non_equity_class"
                    economic_substance_satisfied = meets_full_substance
            else:
                economic_substance_test = "full_non_pure_entity"
                economic_substance_satisfied = meets_full_substance

            if economic_substance_satisfied:
                exempt_cents = gross_cents
                taxable_cents = 0
                exemption_basis = (
                    "fsie_s15k_reduced_economic_substance"
                    if is_pure_equity_holding and income_type in pure_reduced_classes
                    else "fsie_s15k_full_economic_substance"
                )
                statutory_basis = "Cap. 112 s. 15K"
            else:
                if income_type in tuple(params["participation_exemption"]["eligible_income_classes"]):
                    participation_detail = _evaluate_participation(
                        income_type=income_type,
                        is_hk_resident_or_pe=is_hk_resident_or_pe,
                        equity_holding_bps=equity_holding_bps,
                        holding_months_prior=holding_months_prior,
                        foreign_headline_cit_bps=foreign_headline_cit_bps,
                        subject_to_tax=subject_to_tax,
                        passes_main_purpose=passes_main_purpose,
                        has_hybrid_deduction=has_hybrid_deduction,
                        params=params,
                    )
                    if participation_detail["qualified"]:
                        exempt_cents = gross_cents
                        taxable_cents = 0
                        exemption_basis = "fsie_s15m_participation_exemption"
                        statutory_basis = "Cap. 112 ss. 15M-15O"
                    else:
                        exempt_cents = 0
                        taxable_cents = gross_cents
                        exemption_basis = (
                            "fsie_s15ob_intra_group_relief_clawback"
                            if intra_group_relief_clawed_back
                            else str(participation_detail["failure_basis"])
                        )
                        statutory_basis = (
                            "Cap. 112 s. 15OB (24-month clawback)"
                            if intra_group_relief_clawed_back
                            else "Cap. 112 ss. 15M-15N"
                        )
                else:
                    exempt_cents = 0
                    taxable_cents = gross_cents
                    if intra_group_relief_clawed_back:
                        exemption_basis = "fsie_s15ob_intra_group_relief_clawback"
                        statutory_basis = "Cap. 112 s. 15OB (24-month clawback)"
                    else:
                        exemption_basis = "fsie_taxable_no_exception_met"
                        statutory_basis = "Cap. 112 Part 4 Div. 3A s. 15I / s. 15K"

    # 5. Compute HK profits tax and FTC cap via Tier 3 engine (defaults to 2026/27, zero one-off reduction)
    hk_engine_receipt = engine.eval_tax("profits", taxable_cents, two_tier=two_tier_elected)
    hk_gross_tax_cents = int(hk_engine_receipt["tax_payable_cents"]) if taxable_cents > 0 else 0
    if taxable_cents > 0 and gross_cents > 0:
        ftc_eligible_cents = (foreign_tax_paid_cents * taxable_cents) // gross_cents
        ftc_credited_cents = min(hk_gross_tax_cents, ftc_eligible_cents)
    else:
        ftc_eligible_cents = 0
        ftc_credited_cents = 0
    net_hk_tax_cents = hk_gross_tax_cents - ftc_credited_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": regime_applied,
        "statutory_basis": statutory_basis,
        "verification_tier": VERIFICATION_TIER,
        "receipt_date": receipt_iso,
        "disposal_date": disposal_iso,
        "effective_date_applied": effective_date_iso,
        "income_type": income_type,
        "gross_income_cents": gross_cents,
        "is_mne_entity": is_mne_entity,
        "received_in_hk": received_in_hk,
        "in_fsie_scope": in_fsie_scope,
        "fsie_exempt": taxable_cents == 0,
        "exemption_basis": exemption_basis,
        "exempt_cents": exempt_cents,
        "taxable_cents": taxable_cents,
        "economic_substance_test": economic_substance_test,
        "economic_substance_satisfied": economic_substance_satisfied,
        "intra_group_transfer_eligible_initial": intra_group_eligible_initial,
        "intra_group_relief_applied": intra_group_relief_applied,
        "intra_group_relief_clawed_back": intra_group_relief_clawed_back,
        "nexus_detail": nexus_detail,
        "participation_detail": participation_detail,
        "two_tier_elected": two_tier_elected,
        "hk_gross_profits_tax_cents": hk_gross_tax_cents,
        "ftc_eligible_cents": ftc_eligible_cents,
        "ftc_credited_cents": ftc_credited_cents,
        "net_hk_tax_payable_cents": net_hk_tax_cents,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if stale_weight_warning is not None:
        res["stale_weight_warning"] = stale_weight_warning
    return res


HANDLERS = {TOOL_NAME: handle_hk_cap112_fsie_eval}
