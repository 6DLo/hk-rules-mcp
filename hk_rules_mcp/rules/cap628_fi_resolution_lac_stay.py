"""Clean-room HK FIRO (Cap. 628), Cap. 628B LAC Rules & Cap. 628C Banking Stay Rules evaluator (?packs=securities)."""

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

PACK = "securities"
FACT_FILE = "facts/cap628_fi_resolution_lac_stay.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
RULE_ID = "hkma.cap628.fi_resolution_lac_stay"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_regime_commencement_routing",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_gsib_tlac_floors_exact",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_internal_lac_scalar_bounds",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_required_lac_max_of_rwa_and_lre",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628b_debt_qualifying_criteria_exact",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_s90_next_business_day_strictly_after",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628c_contractual_stay_gate_exact",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_ncwol_and_rct_timeliness_exact",
    "HKRules.Rules.Cap628.FiResolutionLacStay.cap628_lac_compliance_monotonic_in_eligible",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap628_firo_commencement": "2017-07-07",
    "cap628b_lac_rules_commencement": "2018-12-14",
    "cap628b_tlac_phase1": "2019-01-01",
    "cap628c_stay_rules_commencement": "2021-08-27",
    "cap628b_tlac_phase2": "2022-01-01",
}

ENTITY_ROLES: tuple[str, ...] = ("resolution_entity", "material_subsidiary")
BPS_DENOM = 10_000
MAX_BPS = 10_000
MAX_AMOUNT_CENTS = 10**17
MAX_MONTHS = 1200
MAX_SEVERE_WEATHER_DATES = 30

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Assessment date in YYYY-MM-DD format (1900-01-01 to 2100-12-31). "
            "Cap. 628 commences 2017-07-07; Cap. 628B 2018-12-14 (TLAC phases 2019-01-01 / 2022-01-01); "
            "Cap. 628C 2021-08-27."
        ),
    },
    "entity_role": {
        "type": "string",
        "enum": list(ENTITY_ROLES),
        "description": "Cap. 628B role: resolution_entity (external LAC) or material_subsidiary (internal LAC).",
    },
    "is_gsib": {
        "type": "boolean",
        "description": "True if the entity or its group is a G-SIB subject to FSB TLAC floor calibration under Cap. 628B rr. 21(2)/22(2).",
    },
    "capital_component_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "description": "Cap. 628B r. 18 capital component ratio (risk-weighted basis) in integer basis points (100 bps = 1%).",
    },
    "resolution_component_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "description": "Cap. 628B r. 19 resolution component ratio (risk-weighted basis) in integer basis points.",
    },
    "leverage_capital_component_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "description": "Cap. 628B r. 22 leverage-ratio capital component in integer basis points.",
    },
    "leverage_resolution_component_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "description": "Cap. 628B r. 22 leverage-ratio resolution component in integer basis points.",
    },
    "eligible_lac_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Eligible external or internal LAC resources in integer HK cents (1 HKD = 100).",
    },
    "rwa_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Total risk-weighted assets (RWA) in integer HK cents.",
    },
    "leverage_exposure_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Total leverage ratio exposure measure in integer HK cents.",
    },
    "parent_in_hong_kong": {
        "type": "boolean",
        "default": False,
        "description": "For material subsidiaries, True if internal LAC is issued to a HK-incorporated entity (r. 26 max scalar 10000 bps vs 9000 bps).",
    },
    "internal_lac_scalar_bps": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_BPS,
        "description": "Cap. 628B r. 26 internal LAC scalar in bps (7500 min; max 9000 non-HK parent or 10000 HK parent). Required for material_subsidiary when Cap. 628B is in force.",
    },
    "debt_remaining_maturity_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "description": "Remaining contractual maturity of external LAC debt instrument in integer months (Sch. 1 minimum: 12). Required for resolution_entity when Cap. 628B is in force.",
    },
    "debt_denomination_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "description": "Minimum denomination of external LAC debt instrument in HK cents (Sch. 1 floor: HK$2,000,000). Required for resolution_entity when Cap. 628B is in force.",
    },
    "stay_publication_date": {
        "type": "string",
        "format": "date",
        "description": "Optional YYYY-MM-DD publication date of a Part 5 s. 90 suspension instrument (stay ends by expiry of 1st following business day).",
    },
    "severe_weather_dates": {
        "type": "array",
        "items": {"type": "string", "format": "date"},
        "maxItems": MAX_SEVERE_WEATHER_DATES,
        "description": "Optional list of gale (No. 8+) or black rainstorm warning YYYY-MM-DD dates treated as non-business days (Cap. 1 s. 71(2)); requires stay_publication_date.",
    },
    "contract_governed_by_foreign_law": {
        "type": "boolean",
        "description": "Optional boolean indicating whether the qualifying financial contract is governed by non-HK law (Cap. 628C eff. 2021-08-27). Omit to leave stay compliance not_evaluated.",
    },
    "contractual_stay_clause_included": {
        "type": "boolean",
        "description": "Whether the non-HK law financial contract contains a Cap. 628C stay recognition clause. Required when Cap. 628C is in force and contract_governed_by_foreign_law is True.",
    },
    "actual_resolution_recovery_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Actual creditor/shareholder recovery in resolution in integer HK cents (Cap. 628 ss. 102-104 NCWOL).",
    },
    "hypothetical_liquidation_recovery_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Counterfactual winding-up recovery in integer HK cents (Cap. 628 ss. 102-104 NCWOL).",
    },
    "ncwol_notice_date": {
        "type": "string",
        "format": "date",
        "description": "Optional YYYY-MM-DD date notice of independent valuer s. 104 decision is given (must not exceed assessment_date; Cap. 628 s. 107(3) 3-month RCT review window).",
    },
    "rct_review_application_date": {
        "type": "string",
        "format": "date",
        "description": "Optional YYYY-MM-DD date of s. 107(1) Resolution Compensation Tribunal review application (requires ncwol_notice_date).",
    },
    "rct_extension_granted": {
        "type": "boolean",
        "default": False,
        "description": "True if the RCT ordered an extension of the s. 107(3) 3-month period for good cause under s. 107(4).",
    },
}

_REQUIRED_KEYS: tuple[str, ...] = (
    "assessment_date",
    "entity_role",
    "is_gsib",
    "capital_component_bps",
    "resolution_component_bps",
    "leverage_capital_component_bps",
    "leverage_resolution_component_bps",
    "eligible_lac_cents",
    "rwa_cents",
    "leverage_exposure_cents",
)
_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap628_fi_resolution_eval",
        "description": (
            "Evaluates Hong Kong Financial Institutions (Resolution) Ordinance (Cap. 628, eff. 2017-07-07), "
            "Cap. 628B Loss-absorbing Capacity Rules (eff. 2018-12-14; G-SIB TLAC floors 16%/6% eff. 2019-01-01 "
            "and 18%/6.75% eff. 2022-01-01; r. 26 internal LAC scalar 75%-90%/100%; Sch. 1 12-month & HK$2M external "
            "debt gates), Cap. 628 s. 90(4)(b) temporary termination-rights stay expiry (1st following business day "
            "with HK holiday and severe-weather rollover), Cap. 628C contractual stay recognition (eff. 2021-08-27), "
            "and Part 6 NCWOL compensation with s. 107(3) 3-month (beginning on notice date) "
            "Resolution Compensation Tribunal review window. For material_subsidiary, required_lac_*_bps "
            "displays ceiling-rounded whole bps while required_lac_*_cents uses the exact unrounded "
            "product (amount * ext_bps * scalar_bps / 10^8)."
        ),
        "inputSchema": {
            "type": "object",
            "required": list(_REQUIRED_KEYS),
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return parsed


def _strict_date_val(raw: Any, key: str) -> dt.date:
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return parsed


def _req_bool_required(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required field {key!r}.")
    raw = arguments[key]
    if not isinstance(raw, bool):
        raise ValueError(f"{key} must be a boolean.")
    return raw


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    leap = (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)
    return 29 if leap else 28


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    day = min(d.day, _days_in_month(year, month))
    return dt.date(year, month, day)


def _period_beginning_with(start: dt.date, months: int) -> dt.date:
    """Last day of a period of months counting `start` as Day 1 (Cap. 628 s. 107(3))."""
    end = _add_months_clamped(start, months)
    return end - dt.timedelta(days=1) if end.day == start.day else end


def _ceil_bps_amount(amount_cents: int, bps: int) -> int:
    return (amount_cents * bps + BPS_DENOM - 1) // BPS_DENOM


def _ceil_bps_sq_amount(amount_cents: int, ext_bps: int, scalar_bps: int) -> int:
    denom = BPS_DENOM * BPS_DENOM
    return (amount_cents * ext_bps * scalar_bps + denom - 1) // denom


def _ceil_bps_product(a_bps: int, b_bps: int) -> int:
    return (a_bps * b_bps + BPS_DENOM - 1) // BPS_DENOM


def handle_hk_cap628_fi_resolution_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")
    for req_key in _REQUIRED_KEYS:
        if req_key not in arguments:
            raise ValueError(f"Missing required field {req_key!r}.")

    assessment_date = _strict_date(arguments, "assessment_date")
    assessment_iso = assessment_date.isoformat()
    entity_role = req_enum(arguments, "entity_role", ENTITY_ROLES)
    is_gsib = _req_bool_required(arguments, "is_gsib")
    cap_comp_bps = req_int(arguments, "capital_component_bps", min_val=0, max_val=MAX_BPS)
    res_comp_bps = req_int(arguments, "resolution_component_bps", min_val=0, max_val=MAX_BPS)
    lev_cap_bps = req_int(arguments, "leverage_capital_component_bps", min_val=0, max_val=MAX_BPS)
    lev_res_bps = req_int(arguments, "leverage_resolution_component_bps", min_val=0, max_val=MAX_BPS)
    eligible_lac_cents = req_int(arguments, "eligible_lac_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    rwa_cents = req_int(arguments, "rwa_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    leverage_exposure_cents = req_int(arguments, "leverage_exposure_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)

    parent_in_hk = req_bool(arguments, "parent_in_hong_kong", default=False)
    internal_scalar_bps: int | None = None
    if "internal_lac_scalar_bps" in arguments:
        internal_scalar_bps = req_int(arguments, "internal_lac_scalar_bps", min_val=0, max_val=MAX_BPS)

    debt_maturity_months: int | None = None
    if "debt_remaining_maturity_months" in arguments:
        debt_maturity_months = req_int(
            arguments, "debt_remaining_maturity_months", min_val=0, max_val=MAX_MONTHS
        )
    debt_denom_cents: int | None = None
    if "debt_denomination_cents" in arguments:
        debt_denom_cents = req_int(
            arguments, "debt_denomination_cents", min_val=0, max_val=MAX_AMOUNT_CENTS
        )

    stay_pub_date: dt.date | None = None
    if "stay_publication_date" in arguments:
        stay_pub_date = _strict_date(arguments, "stay_publication_date")

    weather_dates_list: list[str] = []
    if "severe_weather_dates" in arguments:
        raw_weather = arguments["severe_weather_dates"]
        if not isinstance(raw_weather, list):
            raise ValueError("severe_weather_dates must be a list of YYYY-MM-DD strings.")
        if len(raw_weather) > MAX_SEVERE_WEATHER_DATES:
            raise ValueError(f"severe_weather_dates cannot exceed {MAX_SEVERE_WEATHER_DATES} items.")
        seen_weather: set[str] = set()
        for idx, item in enumerate(raw_weather):
            parsed_w = _strict_date_val(item, f"severe_weather_dates[{idx}]")
            iso_w = parsed_w.isoformat()
            if iso_w not in seen_weather:
                seen_weather.add(iso_w)
                weather_dates_list.append(iso_w)
        if weather_dates_list and stay_pub_date is None:
            raise ValueError("severe_weather_dates requires stay_publication_date.")

    contract_foreign_law: bool | None = None
    if "contract_governed_by_foreign_law" in arguments:
        contract_foreign_law = _req_bool_required(arguments, "contract_governed_by_foreign_law")
    stay_clause_included: bool | None = None
    if "contractual_stay_clause_included" in arguments:
        stay_clause_included = _req_bool_required(arguments, "contractual_stay_clause_included")
    if stay_clause_included is not None and contract_foreign_law is None:
        raise ValueError("contractual_stay_clause_included requires contract_governed_by_foreign_law.")

    actual_recovery_cents = req_int(
        arguments, "actual_resolution_recovery_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    hyp_liq_recovery_cents = req_int(
        arguments, "hypothetical_liquidation_recovery_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )

    ncwol_notice_date: dt.date | None = None
    if "ncwol_notice_date" in arguments:
        ncwol_notice_date = _strict_date(arguments, "ncwol_notice_date")
        if ncwol_notice_date > assessment_date:
            raise ValueError("ncwol_notice_date cannot be later than assessment_date.")

    rct_app_date: dt.date | None = None
    if "rct_review_application_date" in arguments:
        rct_app_date = _strict_date(arguments, "rct_review_application_date")
    if rct_app_date is not None and ncwol_notice_date is None:
        raise ValueError("rct_review_application_date requires ncwol_notice_date.")
    if rct_app_date is not None and ncwol_notice_date is not None and rct_app_date < ncwol_notice_date:
        raise ValueError("rct_review_application_date cannot be earlier than ncwol_notice_date.")
    if rct_app_date is not None and rct_app_date > assessment_date:
        raise ValueError("rct_review_application_date cannot be later than assessment_date.")

    rct_extension_granted = req_bool(arguments, "rct_extension_granted", default=False)

    facts = load_fact_json(FACT_FILE)
    firo_in_force = assessment_iso >= facts["firo_commencement_date"]
    lac_rules_in_force = assessment_iso >= facts["lac_rules_commencement_date"]
    stay_rules_in_force = assessment_iso >= facts["stay_rules_commencement_date"]

    # Enforce active-regime required inputs explicitly (zero silent optimistic defaults)
    if lac_rules_in_force and entity_role == "material_subsidiary" and internal_scalar_bps is None:
        raise ValueError(
            "internal_lac_scalar_bps is required when entity_role is 'material_subsidiary' and Cap. 628B is in force."
        )
    if lac_rules_in_force and entity_role == "resolution_entity":
        if debt_maturity_months is None:
            raise ValueError(
                "debt_remaining_maturity_months is required when entity_role is 'resolution_entity' and Cap. 628B is in force."
            )
        if debt_denom_cents is None:
            raise ValueError(
                "debt_denomination_cents is required when entity_role is 'resolution_entity' and Cap. 628B is in force."
            )
    if stay_rules_in_force and contract_foreign_law is True and stay_clause_included is None:
        raise ValueError(
            "contractual_stay_clause_included is required when Cap. 628C is in force and contract_governed_by_foreign_law is true."
        )

    if assessment_iso >= facts["tlac_phase2_date"]:
        tlac_phase = "phase2_2022"
        gsib_rwa_floor_bps = facts["lac_gsib_rwa_floor_bps_phase2"]
        gsib_lre_floor_bps = facts["lac_gsib_lre_floor_bps_phase2"]
    elif assessment_iso >= facts["tlac_phase1_date"]:
        tlac_phase = "phase1_2019"
        gsib_rwa_floor_bps = facts["lac_gsib_rwa_floor_bps_phase1"]
        gsib_lre_floor_bps = facts["lac_gsib_lre_floor_bps_phase1"]
    else:
        tlac_phase = "pre_tlac"
        gsib_rwa_floor_bps = 0
        gsib_lre_floor_bps = 0

    active_gsib_rwa_floor_bps = gsib_rwa_floor_bps if is_gsib else 0
    active_gsib_lre_floor_bps = gsib_lre_floor_bps if is_gsib else 0

    base_rwa_bps = cap_comp_bps + res_comp_bps
    base_lre_bps = lev_cap_bps + lev_res_bps
    modelled_external_rwa_bps = max(base_rwa_bps, active_gsib_rwa_floor_bps)
    modelled_external_lre_bps = max(base_lre_bps, active_gsib_lre_floor_bps)

    default_scalar_bps = facts["internal_lac_scalar_default_bps"]
    max_scalar_bps = (
        facts["internal_lac_scalar_max_hk_parent_bps"]
        if parent_in_hk
        else facts["internal_lac_scalar_max_foreign_parent_bps"]
    )
    if entity_role == "resolution_entity":
        effective_scalar_bps = BPS_DENOM
        internal_scalar_valid = True
        required_lac_rwa_bps = modelled_external_rwa_bps
        required_lac_lre_bps = modelled_external_lre_bps
    elif not lac_rules_in_force:
        effective_scalar_bps = 0 if internal_scalar_bps is None else internal_scalar_bps
        internal_scalar_valid = True
        required_lac_rwa_bps = 0
        required_lac_lre_bps = 0
    else:
        assert internal_scalar_bps is not None
        effective_scalar_bps = internal_scalar_bps
        internal_scalar_valid = default_scalar_bps <= internal_scalar_bps <= max_scalar_bps
        required_lac_rwa_bps = _ceil_bps_product(modelled_external_rwa_bps, internal_scalar_bps)
        required_lac_lre_bps = _ceil_bps_product(modelled_external_lre_bps, internal_scalar_bps)

    if lac_rules_in_force:
        if entity_role == "material_subsidiary":
            assert internal_scalar_bps is not None
            required_lac_rwa_cents = _ceil_bps_sq_amount(
                rwa_cents, modelled_external_rwa_bps, internal_scalar_bps
            )
            required_lac_lre_cents = _ceil_bps_sq_amount(
                leverage_exposure_cents, modelled_external_lre_bps, internal_scalar_bps
            )
        else:
            required_lac_rwa_cents = _ceil_bps_amount(rwa_cents, modelled_external_rwa_bps)
            required_lac_lre_cents = _ceil_bps_amount(leverage_exposure_cents, modelled_external_lre_bps)
        required_lac_cents = max(required_lac_rwa_cents, required_lac_lre_cents)
        lac_binding_constraint = "rwa" if required_lac_rwa_cents >= required_lac_lre_cents else "leverage"
        lac_ratio_compliant = internal_scalar_valid and (eligible_lac_cents >= required_lac_cents)
        lac_shortfall_cents = 0 if eligible_lac_cents >= required_lac_cents else (required_lac_cents - eligible_lac_cents)
    else:
        required_lac_rwa_cents = 0
        required_lac_lre_cents = 0
        required_lac_cents = 0
        lac_binding_constraint = "not_in_force"
        lac_ratio_compliant = True
        lac_shortfall_cents = 0

    min_debt_months = facts["external_lac_debt_min_remaining_months"]
    min_debt_denom_cents = facts["external_lac_debt_min_denomination_cents"]
    if lac_rules_in_force and entity_role == "resolution_entity":
        assert debt_maturity_months is not None and debt_denom_cents is not None
        debt_maturity_compliant: bool | None = debt_maturity_months >= min_debt_months
        debt_denomination_compliant: bool | None = debt_denom_cents >= min_debt_denom_cents
        debt_instrument_qualifying: bool | None = debt_maturity_compliant and debt_denomination_compliant
        debt_gate_status = "qualifying" if debt_instrument_qualifying else "non_qualifying"
    else:
        debt_maturity_compliant = None
        debt_denomination_compliant = None
        debt_instrument_qualifying = None
        debt_gate_status = "not_applicable"

    following_bd_target = facts["s90_stay_max_following_business_days"]
    weather_set = set(weather_dates_list)
    years_checked: list[int] = []
    skipped_non_business_days: list[str] = []
    stay_pub_out: str | None = None
    stay_expiry_out: str | None = None
    stay_calendar_days_span = 0
    stay_active_eval = firo_in_force and (stay_pub_date is not None)
    if stay_active_eval:
        assert stay_pub_date is not None
        stay_pub_out = stay_pub_date.isoformat()
        holidays = mcp_server.load_holidays()
        coverage_years = mcp_server.load_holiday_coverage_years()
        years_checked.append(stay_pub_date.year)
        cur = stay_pub_date
        counted = 0
        while counted < following_bd_target:
            cur = cur + dt.timedelta(days=1)
            if cur.year not in years_checked:
                years_checked.append(cur.year)
            cur_iso = cur.isoformat()
            if cur.weekday() < 5 and cur_iso not in holidays and cur_iso not in weather_set:
                counted += 1
            else:
                skipped_non_business_days.append(cur_iso)
        stay_expiry_out = cur.isoformat()
        stay_calendar_days_span = (cur - stay_pub_date).days
    else:
        coverage_years = frozenset()

    if contract_foreign_law is None:
        contractual_stay_required: bool | None = None
        contractual_stay_compliant: bool | None = None
        contractual_stay_status = "not_evaluated"
    else:
        contractual_stay_required = stay_rules_in_force and contract_foreign_law
        if not contractual_stay_required:
            contractual_stay_compliant = True
            contractual_stay_status = "not_required"
        else:
            assert stay_clause_included is not None
            contractual_stay_compliant = stay_clause_included
            contractual_stay_status = "compliant" if stay_clause_included else "non_compliant"

    ncwol_eligible = firo_in_force and (actual_recovery_cents < hyp_liq_recovery_cents)
    ncwol_compensation_cents = (
        (hyp_liq_recovery_cents - actual_recovery_cents) if ncwol_eligible else 0
    )

    rct_review_period_months = facts["ncwol_rct_review_period_months"]
    rct_deadline_out: str | None = None
    rct_application_timely: bool | None = None
    rct_days_after_deadline = 0
    if not firo_in_force:
        decision_effect_status = "not_applicable_pre_firo"
    elif ncwol_notice_date is None:
        decision_effect_status = "no_notice_issued"
    else:
        deadline_date = _period_beginning_with(ncwol_notice_date, rct_review_period_months)
        rct_deadline_out = deadline_date.isoformat()
        if rct_app_date is not None:
            rct_application_timely = (rct_app_date <= deadline_date) or rct_extension_granted
            rct_days_after_deadline = (
                0 if rct_app_date <= deadline_date else (rct_app_date - deadline_date).days
            )
            decision_effect_status = (
                "pending_rct_review" if rct_application_timely else "effective_s106a_deadline_passed"
            )
        else:
            decision_effect_status = "review_window_open_3_months"

    overall_compliant = (
        firo_in_force
        and lac_ratio_compliant
        and internal_scalar_valid
        and (debt_instrument_qualifying is not False)
        and (contractual_stay_compliant is not False)
    )

    fact_provenance = [fact_pin_for(FACT_FILE)]
    if stay_active_eval:
        fact_provenance.append(fact_pin_for(HOLIDAY_FILE))

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_iso,
        "entity_role": entity_role,
        "is_gsib": is_gsib,
        "firo_in_force": firo_in_force,
        "lac_rules_in_force": lac_rules_in_force,
        "stay_rules_in_force": stay_rules_in_force,
        "tlac_phase": tlac_phase,
        "gsib_rwa_floor_bps": active_gsib_rwa_floor_bps,
        "gsib_lre_floor_bps": active_gsib_lre_floor_bps,
        "modelled_external_rwa_bps": modelled_external_rwa_bps,
        "modelled_external_lre_bps": modelled_external_lre_bps,
        "effective_scalar_bps": effective_scalar_bps,
        "max_internal_scalar_bps": max_scalar_bps,
        "internal_lac_scalar_valid": internal_scalar_valid,
        "required_lac_rwa_bps": required_lac_rwa_bps,
        "required_lac_lre_bps": required_lac_lre_bps,
        "required_lac_rwa_cents": required_lac_rwa_cents,
        "required_lac_lre_cents": required_lac_lre_cents,
        "required_lac_cents": required_lac_cents,
        "eligible_lac_cents": eligible_lac_cents,
        "lac_binding_constraint": lac_binding_constraint,
        "lac_ratio_compliant": lac_ratio_compliant,
        "lac_shortfall_cents": lac_shortfall_cents,
        "debt_gate_status": debt_gate_status,
        "debt_maturity_compliant": debt_maturity_compliant,
        "debt_denomination_compliant": debt_denomination_compliant,
        "debt_instrument_qualifying": debt_instrument_qualifying,
        "stay_publication_date": stay_pub_out,
        "stay_expiry_date": stay_expiry_out,
        "stay_calendar_days_span": stay_calendar_days_span,
        "skipped_non_business_days": skipped_non_business_days,
        "contractual_stay_required": contractual_stay_required,
        "contractual_stay_compliant": contractual_stay_compliant,
        "contractual_stay_status": contractual_stay_status,
        "ncwol_eligible": ncwol_eligible,
        "ncwol_compensation_cents": ncwol_compensation_cents,
        "rct_review_period_months": rct_review_period_months,
        "rct_review_deadline_date": rct_deadline_out,
        "rct_application_timely": rct_application_timely,
        "rct_application_days_after_deadline": rct_days_after_deadline,
        "decision_effect_status": decision_effect_status,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": fact_provenance,
    }
    if stay_active_eval:
        mcp_server._apply_holiday_coverage_guard(res, tuple(years_checked), coverage_years)
    return res


HANDLERS = {
    "hk_cap628_fi_resolution_eval": handle_hk_cap628_fi_resolution_eval,
}
