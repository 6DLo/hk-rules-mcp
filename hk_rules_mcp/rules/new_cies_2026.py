"""New Capital Investment Entrant Scheme (New CIES) 2024-2026 Portfolio & FIHV Gates (?packs=statutes)."""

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

PACK = "statutes"
FACT_FILE = "facts/new_cies_2026.json"
RULE_ID = "investhk.new_cies.portfolio_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.ImmD.NewCies2026.five_regime_date_partition_and_2025_03_01_net_asset_relaxation",
    "HKRules.Rules.ImmD.NewCies2026.mandatory_3m_cies_portfolio_lock_strictly_required",
    "HKRules.Rules.ImmD.NewCies2026.real_estate_residential_10m_subcap_and_10m_15m_aggregate_ceiling",
    "HKRules.Rules.ImmD.NewCies2026.residential_price_floor_50m_to_30m_relaxation_monotone",
    "HKRules.Rules.ImmD.NewCies2026.fihv_2026_03_01_zero_age_relaxation_preserves_2fte_2m_opex_substance",
)
STATUTORY_CUTOFFS: dict[str, str] = {
    "new_cies_launch": "2024-03-01",
    "new_cies_res_50m": "2024-10-16",
    "new_cies_6m_fihv": "2025-03-01",
    "new_cies_res_30m_re_15m": "2025-09-17",
    "new_cies_fihv_zero_age": "2026-03-01",
}

LAUNCH_DATE = dt.date(2024, 3, 1)
HOLDING_MODES = ("personal", "fihv_holding_company")
MAX_SAFE_INT = 10**18

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_new_cies_eval",
        "description": (
            "Deterministic Hong Kong New Capital Investment Entrant Scheme (New CIES) evaluator "
            "routing all five effective-date regimes from 2024-03-01 through 2026-03-01+. Enforces "
            "24-month vs 6-month HK$30M net-asset holding gates, family jointly-owned personal share "
            "admission (from 2025-03-01), mandatory HK$3M CIES Investment Portfolio lock, single "
            "residential property price floors (excluded -> HK$50M -> HK$30M) with net-equity "
            "(price minus mortgage) HK$10M sub-cap inside HK$10M or HK$15M aggregate real-estate caps, "
            "and Cap. 112 Sch. 16E FIHV holding-company substance and 6-month vs 0-month age gates "
            "(fihv_holding_company verification mode relies on explicit caller-supplied qualifying-holding inputs)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "application_date": {
                    "type": "string",
                    "description": "Application date in YYYY-MM-DD format (must be >= 2024-03-01).",
                },
                "own_net_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Applicant's own net assets held over net_assets_holding_months in HKD cents.",
                },
                "family_joint_personal_share_net_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": (
                        "Applicant's personal share of net assets jointly owned with family members "
                        "in HKD cents (counted from 2025-03-01 onward; default 0)."
                    ),
                },
                "net_assets_holding_months": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Continuous months preceding assessment during which net assets were held (>= 0).",
                },
                "permissible_financial_assets_excl_cies_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": (
                        "Permissible financial assets excluding the dedicated CIES Investment Portfolio "
                        "(equities, debt, CDs, subordinated debt, OFC/LPF/SFC funds) in HKD cents."
                    ),
                },
                "cies_portfolio_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Dedicated CIES Investment Portfolio allocation in HKD cents (>= HK$3M required).",
                },
                "residential_property_price_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Single HK residential property transaction price in HKD cents (default 0).",
                },
                "residential_mortgage_debt_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Outstanding mortgage debt on the residential property in HKD cents (default 0).",
                },
                "non_residential_net_equity_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Net equity in HK commercial or industrial non-residential real estate in HKD cents (default 0).",
                },
                "holding_mode": {
                    "type": "string",
                    "enum": list(HOLDING_MODES),
                    "default": "personal",
                    "description": "Investment holding mode: 'personal' or 'fihv_holding_company' (default 'personal').",
                },
                "fihv_wholly_owned_by_applicant": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if the FIHV private holding company is 100% wholly owned by the applicant (default True).",
                },
                "fihv_incorporation_months": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Completed months since incorporation of the FIHV holding company (default 0).",
                },
                "fihv_hk_full_time_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Number of qualifying full-time employees in Hong Kong for the SFO/FIHV (default 0).",
                },
                "fihv_annual_hk_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "default": 0,
                    "description": "Annual operating expenditure incurred in Hong Kong for the SFO/FIHV in HKD cents (default 0).",
                },
            },
            "required": [
                "application_date",
                "own_net_assets_cents",
                "net_assets_holding_months",
                "permissible_financial_assets_excl_cies_portfolio_cents",
                "cies_portfolio_cents",
            ],
        },
    }
]


def _check_non_neg_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Field {name!r} must be an integer (no booleans or floats).")
    if value < 0 or value > MAX_SAFE_INT:
        raise ValueError(f"Field {name!r} out of range (0..{MAX_SAFE_INT}).")
    return value


def _select_regime(app_date: dt.date, regimes: list[dict[str, Any]]) -> dict[str, Any]:
    iso = app_date.isoformat()
    for row in regimes:
        start_iso = str(row["start_date"])
        end_raw = row["end_date"]
        if iso >= start_iso and (end_raw is None or iso <= str(end_raw)):
            return row
    raise ValueError(f"No New CIES regime configured for application_date {iso!r}.")


def eval_new_cies(
    *,
    application_date: dt.date | str,
    own_net_assets_cents: int,
    family_joint_personal_share_net_assets_cents: int = 0,
    net_assets_holding_months: int,
    permissible_financial_assets_excl_cies_portfolio_cents: int,
    cies_portfolio_cents: int,
    residential_property_price_cents: int = 0,
    residential_mortgage_debt_cents: int = 0,
    non_residential_net_equity_cents: int = 0,
    holding_mode: str = "personal",
    fihv_wholly_owned_by_applicant: bool = True,
    fihv_incorporation_months: int = 0,
    fihv_hk_full_time_employees: int = 0,
    fihv_annual_hk_opex_cents: int = 0,
) -> dict[str, Any]:
    """Evaluate New CIES net-asset, investment, real-estate, and FIHV gates.

    Scope note: `holding_mode='fihv_holding_company'` relies on explicit
    caller-supplied qualifying-holding and Cap. 112 Sch. 16E substance inputs.
    """
    if isinstance(application_date, str):
        app_date = req_iso_date(application_date, "application_date")
    elif isinstance(application_date, dt.date) and not isinstance(application_date, dt.datetime):
        app_date = application_date
    else:
        raise ValueError("Field 'application_date' must be a YYYY-MM-DD date string or datetime.date.")

    if app_date < LAUNCH_DATE:
        raise ValueError(
            "application_date must be >= 2024-03-01 (New CIES launched on 1 March 2024)."
        )

    own_net = _check_non_neg_int("own_net_assets_cents", own_net_assets_cents)
    family_joint_net = _check_non_neg_int(
        "family_joint_personal_share_net_assets_cents",
        family_joint_personal_share_net_assets_cents,
    )
    holding_months = _check_non_neg_int("net_assets_holding_months", net_assets_holding_months)
    fin_excl_cies = _check_non_neg_int(
        "permissible_financial_assets_excl_cies_portfolio_cents",
        permissible_financial_assets_excl_cies_portfolio_cents,
    )
    cies_port = _check_non_neg_int("cies_portfolio_cents", cies_portfolio_cents)
    res_price = _check_non_neg_int("residential_property_price_cents", residential_property_price_cents)
    res_mortgage = _check_non_neg_int("residential_mortgage_debt_cents", residential_mortgage_debt_cents)
    non_res_equity = _check_non_neg_int("non_residential_net_equity_cents", non_residential_net_equity_cents)
    fihv_months = _check_non_neg_int("fihv_incorporation_months", fihv_incorporation_months)
    fihv_ftes = _check_non_neg_int("fihv_hk_full_time_employees", fihv_hk_full_time_employees)
    fihv_opex = _check_non_neg_int("fihv_annual_hk_opex_cents", fihv_annual_hk_opex_cents)

    if not isinstance(holding_mode, str) or holding_mode not in HOLDING_MODES:
        raise ValueError(f"Field 'holding_mode' must be one of {HOLDING_MODES}.")
    if not isinstance(fihv_wholly_owned_by_applicant, bool):
        raise ValueError("Field 'fihv_wholly_owned_by_applicant' must be a boolean.")

    facts = load_fact_json(FACT_FILE)
    net_assets_floor_cents = int(facts["net_assets_floor_cents"])
    investment_floor_cents = int(facts["permissible_investment_floor_cents"])
    cies_lock_floor_cents = int(facts["cies_portfolio_lock_floor_cents"])
    fihv_reqs = facts["fihv_requirements"]
    min_hk_ftes = int(fihv_reqs["min_hk_full_time_employees"])
    min_hk_opex_cents = int(fihv_reqs["min_annual_hk_opex_cents"])

    regime = _select_regime(app_date, facts["regimes"])
    regime_applied = str(regime["regime_id"])
    required_net_asset_months = int(regime["required_net_asset_months"])
    admit_family_joint = bool(regime["admit_family_joint_personal_share"])
    raw_res_floor = regime["residential_price_floor_cents"]
    residential_price_floor_cents: int | None = int(raw_res_floor) if raw_res_floor is not None else None
    res_subcap = int(regime["residential_equity_subcap_cents"])
    agg_re_cap = int(regime["aggregate_real_estate_cap_cents"])
    fihv_allowed = bool(regime["fihv_allowed"])
    raw_min_fihv_months = regime["min_fihv_incorporation_months"]
    min_fihv_months: int | None = int(raw_min_fihv_months) if raw_min_fihv_months is not None else None

    counted_net_assets_cents = own_net + (family_joint_net if admit_family_joint else 0)
    net_asset_gate_pass = (
        holding_months >= required_net_asset_months
        and counted_net_assets_cents >= net_assets_floor_cents
    )

    if residential_price_floor_cents is not None and res_price >= residential_price_floor_cents:
        raw_res_equity = max(0, res_price - res_mortgage)
        counted_residential_equity_cents = min(raw_res_equity, res_subcap)
    else:
        counted_residential_equity_cents = 0

    remaining_re_room = max(0, agg_re_cap - counted_residential_equity_cents)
    counted_non_residential_equity_cents = min(non_res_equity, remaining_re_room)
    counted_total_real_estate_cents = (
        counted_residential_equity_cents + counted_non_residential_equity_cents
    )

    total_counted_investment_cents = (
        fin_excl_cies + cies_port + counted_total_real_estate_cents
    )
    cies_portfolio_3m_lock_pass = cies_port >= cies_lock_floor_cents
    investment_30m_gate_pass = total_counted_investment_cents >= investment_floor_cents

    holding_vehicle_pass: bool
    holding_vehicle_failure_reason: str | None
    if holding_mode == "personal":
        holding_vehicle_pass = True
        holding_vehicle_failure_reason = None
    else:
        if not fihv_allowed:
            holding_vehicle_pass = False
            holding_vehicle_failure_reason = "fihv_not_permitted_before_2025_03_01"
        elif not fihv_wholly_owned_by_applicant:
            holding_vehicle_pass = False
            holding_vehicle_failure_reason = "fihv_not_wholly_owned"
        elif min_fihv_months is not None and min_fihv_months > 0 and fihv_months < min_fihv_months:
            holding_vehicle_pass = False
            holding_vehicle_failure_reason = "fihv_incorporation_under_6_months"
        elif fihv_ftes < min_hk_ftes:
            holding_vehicle_pass = False
            holding_vehicle_failure_reason = "fihv_insufficient_hk_full_time_employees"
        elif fihv_opex < min_hk_opex_cents:
            holding_vehicle_pass = False
            holding_vehicle_failure_reason = "fihv_insufficient_annual_hk_opex"
        else:
            holding_vehicle_pass = True
            holding_vehicle_failure_reason = None

    eligible = (
        net_asset_gate_pass
        and cies_portfolio_3m_lock_pass
        and investment_30m_gate_pass
        and holding_vehicle_pass
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "application_date": app_date.isoformat(),
        "holding_mode": holding_mode,
        "regime_applied": regime_applied,
        "required_net_asset_months": required_net_asset_months,
        "counted_net_assets_cents": counted_net_assets_cents,
        "net_asset_gate_pass": net_asset_gate_pass,
        "residential_price_floor_cents": residential_price_floor_cents,
        "counted_residential_equity_cents": counted_residential_equity_cents,
        "counted_non_residential_equity_cents": counted_non_residential_equity_cents,
        "counted_total_real_estate_cents": counted_total_real_estate_cents,
        "total_counted_investment_cents": total_counted_investment_cents,
        "cies_portfolio_3m_lock_pass": cies_portfolio_3m_lock_pass,
        "investment_30m_gate_pass": investment_30m_gate_pass,
        "holding_vehicle_pass": holding_vehicle_pass,
        "holding_vehicle_failure_reason": holding_vehicle_failure_reason,
        "eligible": eligible,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_new_cies_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    application_date = req_iso_date(arguments.get("application_date"), "application_date")
    own_net_assets_cents = req_int(arguments, "own_net_assets_cents", min_val=0)
    family_joint_personal_share_net_assets_cents = req_int(
        arguments, "family_joint_personal_share_net_assets_cents", default=0, min_val=0
    )
    net_assets_holding_months = req_int(arguments, "net_assets_holding_months", min_val=0)
    permissible_financial_assets_excl_cies_portfolio_cents = req_int(
        arguments, "permissible_financial_assets_excl_cies_portfolio_cents", min_val=0
    )
    cies_portfolio_cents = req_int(arguments, "cies_portfolio_cents", min_val=0)
    residential_property_price_cents = req_int(
        arguments, "residential_property_price_cents", default=0, min_val=0
    )
    residential_mortgage_debt_cents = req_int(
        arguments, "residential_mortgage_debt_cents", default=0, min_val=0
    )
    non_residential_net_equity_cents = req_int(
        arguments, "non_residential_net_equity_cents", default=0, min_val=0
    )
    holding_mode = req_enum(arguments, "holding_mode", HOLDING_MODES, default="personal")
    fihv_wholly_owned_by_applicant = req_bool(
        arguments, "fihv_wholly_owned_by_applicant", default=True
    )
    fihv_incorporation_months = req_int(
        arguments, "fihv_incorporation_months", default=0, min_val=0
    )
    fihv_hk_full_time_employees = req_int(
        arguments, "fihv_hk_full_time_employees", default=0, min_val=0
    )
    fihv_annual_hk_opex_cents = req_int(
        arguments, "fihv_annual_hk_opex_cents", default=0, min_val=0
    )

    return eval_new_cies(
        application_date=application_date,
        own_net_assets_cents=own_net_assets_cents,
        family_joint_personal_share_net_assets_cents=family_joint_personal_share_net_assets_cents,
        net_assets_holding_months=net_assets_holding_months,
        permissible_financial_assets_excl_cies_portfolio_cents=permissible_financial_assets_excl_cies_portfolio_cents,
        cies_portfolio_cents=cies_portfolio_cents,
        residential_property_price_cents=residential_property_price_cents,
        residential_mortgage_debt_cents=residential_mortgage_debt_cents,
        non_residential_net_equity_cents=non_residential_net_equity_cents,
        holding_mode=holding_mode,
        fihv_wholly_owned_by_applicant=fihv_wholly_owned_by_applicant,
        fihv_incorporation_months=fihv_incorporation_months,
        fihv_hk_full_time_employees=fihv_hk_full_time_employees,
        fihv_annual_hk_opex_cents=fihv_annual_hk_opex_cents,
    )


HANDLERS = {"hk_new_cies_eval": handle_hk_new_cies_eval}
