"""Cap. 112 Part 8AA (s. 50AAF), Part 9A (ss. 58C, 58E, 58F, 58H) & Sch. 17I Transfer Pricing Documentation & CbCR Evaluator (?packs=accounting)."""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap112_transfer_pricing_docs.json"
RULE_ID = "ird.cap112.tp_docs_cbcr"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.IRD.TransferPricingDocs.master_local_requires_commencement",
    "HKRules.Rules.IRD.TransferPricingDocs.size_exemption_iff_two_of_three",
    "HKRules.Rules.IRD.TransferPricingDocs.all_tx_exempt_exempts_both_files",
    "HKRules.Rules.IRD.TransferPricingDocs.master_iff_local_and_nonempty_categories",
    "HKRules.Rules.IRD.TransferPricingDocs.local_file_categories_monotone_in_tx",
    "HKRules.Rules.IRD.TransferPricingDocs.size_exemption_antitone_in_size",
    "HKRules.Rules.IRD.TransferPricingDocs.cbcr_requires_commencement_and_revenue_gate",
    "HKRules.Rules.IRD.TransferPricingDocs.cbcr_deadlines_present_iff_in_scope",
    "HKRules.Rules.IRD.TransferPricingDocs.arms_length_always_applies",
    "HKRules.Rules.IRD.TransferPricingDocs.addMonthsClamped_day_bounded",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap112_s58c_master_local_file_commencement": "2018-04-01",
    "cap112_s58e_cbcr_commencement": "2018-01-01",
}

MIN_YEAR = 1900
MAX_YEAR = 2100
MAX_CENTS_BOUND = 10**15
MAX_EMPLOYEES_BOUND = 10_000_000

TX_CATEGORY_ORDER: tuple[str, ...] = (
    "property_transfers",
    "financial_assets",
    "intangibles",
    "other_transactions",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap112_tp_docs_eval",
        "description": (
            "Evaluates Hong Kong Inland Revenue Ordinance (Cap. 112) transfer pricing documentation "
            "and Country-by-Country Reporting (CbCR) obligations: Part 8AA s. 50AAF arm's length "
            "principle, Part 9A s. 58C Master File and Local File (accounting periods beginning on or "
            "after 2018-04-01), Schedule 17I business-size (2-of-3: HK$400M revenue, HK$300M assets, "
            "100 employees) and controlled transaction exemptions (HK$220M property transfers, HK$110M "
            "financial assets, HK$110M intangibles, HK$44M other), Part 9A ss. 58E/58F/58H CbCR "
            "(accounting periods beginning on or after 2018-01-01; HK$6.8B HK UPE or EUR 750M non-HK "
            "UPE preceding-year consolidated revenue), and month-end-clamped deadlines from period end "
            "(9m Master/Local File, 3m CbCR notification, 12m CbCR filing; 7-year retention)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "period_start_date": {
                    "type": "string",
                    "description": "Accounting period start date in YYYY-MM-DD format (1900..2100).",
                },
                "period_end_date": {
                    "type": "string",
                    "description": "Accounting period end date in YYYY-MM-DD format (1900..2100, >= period_start_date).",
                },
                "total_revenue_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Entity total annual revenue in integer HK cents (Sch. 17I threshold: 40_000_000_000).",
                },
                "total_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Entity total assets at period end in integer HK cents (Sch. 17I threshold: 30_000_000_000).",
                },
                "average_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_EMPLOYEES_BOUND,
                    "default": 0,
                    "description": "Average number of employees during the period (Sch. 17I threshold: 100).",
                },
                "property_transfers_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Controlled transfers of properties (excl. financial assets/intangibles) in HK cents (threshold: 22_000_000_000).",
                },
                "financial_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Controlled transactions in financial assets in HK cents (threshold: 11_000_000_000).",
                },
                "intangibles_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Controlled transfers of intangibles in HK cents (threshold: 11_000_000_000).",
                },
                "other_transactions_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Other controlled transactions (e.g. services/royalties) in HK cents (threshold: 4_400_000_000).",
                },
                "is_hk_upe": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if the Ultimate Parent Entity (UPE) is resident in Hong Kong (uses HK$6.8B threshold); False uses EUR 750M.",
                },
                "prev_yr_consolidated_rev_hkd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Preceding-year consolidated MNE group revenue in integer HK cents (checked when is_hk_upe=True).",
                },
                "prev_yr_consolidated_rev_eur_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Preceding-year consolidated MNE group revenue in integer EUR cents (checked when is_hk_upe=False).",
                },
            },
            "required": [
                "period_start_date",
                "period_end_date",
            ],
        },
    }
]


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _check_date_range(d: dt.date, field: str) -> None:
    if not (MIN_YEAR <= d.year <= MAX_YEAR):
        raise ValueError(f"Field {field!r} year must be in {MIN_YEAR}..{MAX_YEAR}.")


def _require_nonneg_int(val: Any, name: str, upper: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > upper:
        raise ValueError(f"Field {name!r} must be an integer in 0..{upper}.")
    return val


def eval_cap112_tp_docs(
    *,
    period_start_date: str,
    period_end_date: str,
    total_revenue_cents: int = 0,
    total_assets_cents: int = 0,
    average_employees: int = 0,
    property_transfers_cents: int = 0,
    financial_assets_cents: int = 0,
    intangibles_cents: int = 0,
    other_transactions_cents: int = 0,
    is_hk_upe: bool = True,
    prev_yr_consolidated_rev_hkd_cents: int = 0,
    prev_yr_consolidated_rev_eur_cents: int = 0,
) -> dict[str, Any]:
    """Evaluate Cap. 112 Part 8AA / Part 9A / Sch. 17I TP documentation & CbCR obligations."""
    start_dt = req_iso_date(period_start_date, "period_start_date")
    end_dt = req_iso_date(period_end_date, "period_end_date")
    _check_date_range(start_dt, "period_start_date")
    _check_date_range(end_dt, "period_end_date")
    if end_dt < start_dt:
        raise ValueError("Field 'period_end_date' must be on or after 'period_start_date'.")

    rev_cents = _require_nonneg_int(total_revenue_cents, "total_revenue_cents", MAX_CENTS_BOUND)
    assets_cents = _require_nonneg_int(total_assets_cents, "total_assets_cents", MAX_CENTS_BOUND)
    employees = _require_nonneg_int(average_employees, "average_employees", MAX_EMPLOYEES_BOUND)
    prop_cents = _require_nonneg_int(property_transfers_cents, "property_transfers_cents", MAX_CENTS_BOUND)
    fin_cents = _require_nonneg_int(financial_assets_cents, "financial_assets_cents", MAX_CENTS_BOUND)
    intang_cents = _require_nonneg_int(intangibles_cents, "intangibles_cents", MAX_CENTS_BOUND)
    other_cents = _require_nonneg_int(other_transactions_cents, "other_transactions_cents", MAX_CENTS_BOUND)
    if not isinstance(is_hk_upe, bool):
        raise ValueError("Field 'is_hk_upe' must be a boolean.")
    prev_hkd = _require_nonneg_int(
        prev_yr_consolidated_rev_hkd_cents, "prev_yr_consolidated_rev_hkd_cents", MAX_CENTS_BOUND
    )
    prev_eur = _require_nonneg_int(
        prev_yr_consolidated_rev_eur_cents, "prev_yr_consolidated_rev_eur_cents", MAX_CENTS_BOUND
    )

    params = load_fact_json(FACT_FILE)
    cutoffs = params["commencement_dates"]
    ml_cutoff = req_iso_date(cutoffs["master_local_file"], "commencement_dates.master_local_file")
    cbcr_cutoff = req_iso_date(cutoffs["cbcr"], "commencement_dates.cbcr")

    size_cfg = params["size_exemption_sch17i"]
    min_size_criteria = int(size_cfg["min_criteria_met"])
    max_rev_cents = int(size_cfg["max_total_revenue_cents"])
    max_assets_cents = int(size_cfg["max_total_assets_cents"])
    max_employees = int(size_cfg["max_average_employees"])

    tx_cfg = params["transaction_exemptions_sch17i_cents"]
    max_prop_cents = int(tx_cfg["property_transfers"])
    max_fin_cents = int(tx_cfg["financial_assets"])
    max_intang_cents = int(tx_cfg["intangibles"])
    max_other_cents = int(tx_cfg["other_transactions"])

    cbcr_cfg = params["cbcr_thresholds_s58e"]
    cbcr_hk_threshold = int(cbcr_cfg["hk_upe_revenue_hkd_cents"])
    cbcr_eur_threshold = int(cbcr_cfg["non_hk_upe_revenue_eur_cents"])

    deadlines_cfg = params["deadlines_months_after_period_end"]
    ml_due_months = int(deadlines_cfg["master_local_file_prep"])
    cbcr_notif_months = int(deadlines_cfg["cbcr_notification"])
    cbcr_filing_months = int(deadlines_cfg["cbcr_filing"])
    retention_years = int(params["retention_years"]["master_local_file"])

    master_local_in_force = start_dt >= ml_cutoff
    cbcr_in_force = start_dt >= cbcr_cutoff

    size_revenue_met = rev_cents <= max_rev_cents
    size_assets_met = assets_cents <= max_assets_cents
    size_employees_met = employees <= max_employees
    size_criteria_met_count = (
        int(size_revenue_met) + int(size_assets_met) + int(size_employees_met)
    )
    size_exemption_applied = size_criteria_met_count >= min_size_criteria

    tx_property_exceeds = prop_cents > max_prop_cents
    tx_financial_assets_exceeds = fin_cents > max_fin_cents
    tx_intangibles_exceeds = intang_cents > max_intang_cents
    tx_other_exceeds = other_cents > max_other_cents
    all_tx_categories_exempt = not (
        tx_property_exceeds
        or tx_financial_assets_exceeds
        or tx_intangibles_exceeds
        or tx_other_exceeds
    )

    files_required = master_local_in_force and (not size_exemption_applied) and (not all_tx_categories_exempt)
    local_file_categories_required: list[str] = []
    if files_required:
        if tx_property_exceeds:
            local_file_categories_required.append("property_transfers")
        if tx_financial_assets_exceeds:
            local_file_categories_required.append("financial_assets")
        if tx_intangibles_exceeds:
            local_file_categories_required.append("intangibles")
        if tx_other_exceeds:
            local_file_categories_required.append("other_transactions")

    ml_due_date = _add_months_clamped(end_dt, ml_due_months).isoformat() if files_required else None
    ml_retention = retention_years if files_required else None

    cbcr_threshold_currency = "HKD" if is_hk_upe else "EUR"
    cbcr_threshold_cents = cbcr_hk_threshold if is_hk_upe else cbcr_eur_threshold
    cbcr_revenue_checked_cents = prev_hkd if is_hk_upe else prev_eur
    cbcr_in_scope = cbcr_in_force and (cbcr_revenue_checked_cents >= cbcr_threshold_cents)

    cbcr_notif_due = _add_months_clamped(end_dt, cbcr_notif_months).isoformat() if cbcr_in_scope else None
    cbcr_filing_due = _add_months_clamped(end_dt, cbcr_filing_months).isoformat() if cbcr_in_scope else None

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "period_start_date": start_dt.isoformat(),
        "period_end_date": end_dt.isoformat(),
        "master_local_regime_in_force": master_local_in_force,
        "cbcr_regime_in_force": cbcr_in_force,
        "size_revenue_met": size_revenue_met,
        "size_assets_met": size_assets_met,
        "size_employees_met": size_employees_met,
        "size_criteria_met_count": size_criteria_met_count,
        "size_exemption_applied": size_exemption_applied,
        "tx_property_exceeds": tx_property_exceeds,
        "tx_financial_assets_exceeds": tx_financial_assets_exceeds,
        "tx_intangibles_exceeds": tx_intangibles_exceeds,
        "tx_other_exceeds": tx_other_exceeds,
        "all_tx_categories_exempt": all_tx_categories_exempt,
        "master_file_required": files_required,
        "local_file_required": files_required,
        "local_file_categories_required": local_file_categories_required,
        "master_local_file_due_date": ml_due_date,
        "master_local_file_retention_years": ml_retention,
        "is_hk_upe": is_hk_upe,
        "cbcr_threshold_currency": cbcr_threshold_currency,
        "cbcr_threshold_cents": cbcr_threshold_cents,
        "cbcr_revenue_checked_cents": cbcr_revenue_checked_cents,
        "cbcr_in_scope": cbcr_in_scope,
        "cbcr_notification_required": cbcr_in_scope,
        "cbcr_hk_upe_filing_required": cbcr_in_scope and is_hk_upe,
        "cbcr_secondary_filing_check_required": cbcr_in_scope and (not is_hk_upe),
        "cbcr_notification_due_date": cbcr_notif_due,
        "cbcr_filing_due_date": cbcr_filing_due,
        "arms_length_principle_still_applies": True,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _handle_cap112_tp_docs(arguments: dict[str, Any]) -> dict[str, Any]:
    start_dt = req_iso_date(arguments.get("period_start_date"), "period_start_date")
    end_dt = req_iso_date(arguments.get("period_end_date"), "period_end_date")
    return eval_cap112_tp_docs(
        period_start_date=start_dt.isoformat(),
        period_end_date=end_dt.isoformat(),
        total_revenue_cents=req_int(arguments, "total_revenue_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND),
        total_assets_cents=req_int(arguments, "total_assets_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND),
        average_employees=req_int(arguments, "average_employees", default=0, min_val=0, max_val=MAX_EMPLOYEES_BOUND),
        property_transfers_cents=req_int(
            arguments, "property_transfers_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
        ),
        financial_assets_cents=req_int(
            arguments, "financial_assets_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
        ),
        intangibles_cents=req_int(arguments, "intangibles_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND),
        other_transactions_cents=req_int(
            arguments, "other_transactions_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
        ),
        is_hk_upe=req_bool(arguments, "is_hk_upe", default=True),
        prev_yr_consolidated_rev_hkd_cents=req_int(
            arguments, "prev_yr_consolidated_rev_hkd_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
        ),
        prev_yr_consolidated_rev_eur_cents=req_int(
            arguments, "prev_yr_consolidated_rev_eur_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND
        ),
    )


HANDLERS = {
    "hk_cap112_tp_docs_eval": _handle_cap112_tp_docs,
}
