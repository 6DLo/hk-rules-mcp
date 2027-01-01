"""Clean-room HK Cap. 615 Part 5B & SFC VATP Guidelines evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "securities"
FACT_FILE = "facts/cap615_vatp_licensing_custody.json"
RULE_ID = "sfc.cap615_part5b.vatp_licensing_custody"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_commencement_and_transitional_window",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_financial_resources_gates",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_cold_storage_iff_hot_cap",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_cold_storage_ceil_shortfall_exact",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_compensation_ceil_iff_cross_mult",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_compensation_hot_costs_double_cold",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_token_admission_retail_vs_pi",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_penalty_ceilings_exact",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_financial_and_compensation_monotonic",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_coverage_guard_step_down",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_overall_compliant_soundness",
    "HKRules.Rules.Securities.VatpLicensingCustody.cap615_eval_ok_bounds",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap615_part5b_vatp_commencement": "2023-06-01",
    "cap615_part5b_vatp_transitional_end": "2024-05-31",
    "cap615_sch3g_deemed_licensed": "2024-06-01",
    "cap615_sfc_pi_track_record_waiver": "2025-11-03",
}

INVESTOR_CLASSES: tuple[str, ...] = ("retail", "professional_investor")
MAX_AMOUNT_CENTS = 10**15
MAX_MONTHS = 1200
MAX_COUNT = 100
MAX_DAYS = 3650
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": "Assessment date in strict YYYY-MM-DD format (1900-01-01 to 2100-12-31; Part 5B commences 2023-06-01).",
    },
    "carries_on_va_service_in_hk": {
        "type": "boolean",
        "description": "True if carrying on a business of providing a virtual asset service in Hong Kong (Cap. 615 s. 53ZRD).",
    },
    "actively_markets_to_hk": {
        "type": "boolean",
        "default": False,
        "description": "True if actively marketing a virtual asset service to the Hong Kong public (Cap. 615 s. 53ZRD(3)).",
    },
    "is_sfc_licensed_vatp": {
        "type": "boolean",
        "default": False,
        "description": "True if the operator holds an SFC VATP licence under Cap. 615 Part 5B.",
    },
    "is_pre_existing_transitional_applicant": {
        "type": "boolean",
        "default": False,
        "description": "True if the platform qualified under the 2023-06-01 to 2024-05-31 pre-existing transitional window.",
    },
    "applied_by_2024_02_29_sch3g_pending": {
        "type": "boolean",
        "default": False,
        "description": "True if a pre-existing platform filed a licence application by 2024-02-29 that remains pending under Cap. 615 Sch. 3G (deemed licensed from 2024-06-01).",
    },
    "paid_up_share_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Paid-up share capital in integer HK cents (SFC minimum: HK$5,000,000).",
    },
    "liquid_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Current liquid capital in integer HK cents (SFC floor: HK$3,000,000 or variable RLC if higher).",
    },
    "variable_required_liquid_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Variable required liquid capital in integer HK cents under Financial Resources Rules.",
    },
    "monthly_operating_expenses_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Actual monthly operating expenses in integer HK cents for the 12-month rolling HK liquid-asset test.",
    },
    "hk_liquid_assets_ex_va_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Liquid assets held in Hong Kong excluding virtual assets in integer HK cents.",
    },
    "cold_storage_client_va_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Client virtual assets held in cold storage in integer HK cents (minimum 98% of total client VA).",
    },
    "hot_storage_client_va_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Client virtual assets held in hot and other storage in integer HK cents (maximum 2% of total client VA).",
    },
    "compensation_coverage_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "SFC-approved compensation arrangement coverage in integer HK cents (50% cold + 100% hot).",
    },
    "token_investor_class": {
        "type": "string",
        "enum": list(INVESTOR_CLASSES),
        "default": "retail",
        "description": "Target client class for token admission check: retail or professional_investor.",
    },
    "token_is_security": {
        "type": "boolean",
        "default": False,
        "description": "True if the token is a security under SFO (falls outside non-security Part 5B admission).",
    },
    "token_track_record_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "default": 0,
        "description": "Post-issuance track record of the token in months (retail non-security gate: >= 12 months).",
    },
    "token_acceptable_indices_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_COUNT,
        "default": 0,
        "description": "Number of acceptable indices including the token (retail gate: >= 2).",
    },
    "token_independent_index_providers_count": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_COUNT,
        "default": 0,
        "description": "Number of separate independent index providers issuing those indices (retail gate: >= 2).",
    },
    "unauthorized_advertising": {
        "type": "boolean",
        "default": False,
        "description": "True if an advertisement promoting an unlicensed VA service is issued (Cap. 615 s. 53ZRE).",
    },
    "continuing_offence_days": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_DAYS,
        "default": 0,
        "description": "Number of continuing-offence days for Cap. 615 s. 53ZRD(5) daily fine ceilings.",
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap615_vatp_eval",
        "description": (
            "Evaluates Hong Kong Cap. 615 Part 5B (effective 2023-06-01; transitional window ended 2024-05-31; "
            "Sch. 3G deemed licensing from 2024-06-01 for applications filed by 2024-02-29) and SFC VATP Guidelines "
            "paras 6.1-6.3, 7.7-7.8, 10.6, 10.22 numeric gates in exact integer cents: HK$5M paid-up share capital, "
            "HK$3M liquid capital floor (vs variable RLC), 12-month operating-expense liquid-asset reserve, "
            ">= 98% cold storage / <= 2% hot wallet custody split, 50% cold + 100% hot compensation backing, "
            "non-security large-cap retail token admission (>= 12m track record, >= 2 acceptable indices from "
            ">= 2 independent providers), 2025-11-03 PI 12m track-record waiver, and ss. 53ZRD/53ZRE penalty ceilings."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["assessment_date", "carries_on_va_service_in_hk"],
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _strict_date_iso(arguments: dict[str, Any], key: str) -> str:
    raw = arguments.get(key)
    if not isinstance(raw, str) or raw != raw.strip():
        raise ValueError(f"{key} must use strict YYYY-MM-DD with no surrounding whitespace.")
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed.isoformat()


def handle_hk_cap615_vatp_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    investor_classes = tuple(str(x) for x in facts["investor_classes"])
    bps_denom = facts["bps_denominator"]
    min_paid_up = facts["min_paid_up_capital_cents"]
    min_liquid_floor = facts["min_liquid_capital_floor_cents"]
    opex_months = facts["operating_expense_reserve_months"]
    min_cold_bps = facts["min_cold_storage_bps"]
    max_hot_bps = facts["max_hot_storage_bps"]
    comp_cold_bps = facts["comp_cold_storage_bps"]
    comp_hot_bps = facts["comp_hot_storage_bps"]
    retail_min_track = facts["retail_min_track_record_months"]
    retail_min_indices = facts["retail_min_acceptable_indices"]
    retail_min_providers = facts["retail_min_independent_providers"]
    penalties = facts["penalties"]

    assessment_date = _strict_date_iso(arguments, "assessment_date")
    if "carries_on_va_service_in_hk" not in arguments:
        raise ValueError("Missing required boolean field 'carries_on_va_service_in_hk'.")
    carries_in_hk = req_bool(arguments, "carries_on_va_service_in_hk", default=False)
    actively_markets = req_bool(arguments, "actively_markets_to_hk", default=False)
    is_licensed = req_bool(arguments, "is_sfc_licensed_vatp", default=False)
    is_transitional_applicant = req_bool(arguments, "is_pre_existing_transitional_applicant", default=False)
    applied_sch3g_pending = req_bool(arguments, "applied_by_2024_02_29_sch3g_pending", default=False)
    paid_up_cents = req_int(arguments, "paid_up_share_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    liquid_cents = req_int(arguments, "liquid_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    variable_rlc_cents = req_int(
        arguments, "variable_required_liquid_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    monthly_opex_cents = req_int(
        arguments, "monthly_operating_expenses_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    hk_liquid_assets_cents = req_int(
        arguments, "hk_liquid_assets_ex_va_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    cold_va_cents = req_int(arguments, "cold_storage_client_va_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    hot_va_cents = req_int(arguments, "hot_storage_client_va_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    comp_coverage_cents = req_int(
        arguments, "compensation_coverage_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    token_investor_class = req_enum(arguments, "token_investor_class", investor_classes, default="retail")
    token_is_security = req_bool(arguments, "token_is_security", default=False)
    token_track_months = req_int(arguments, "token_track_record_months", default=0, min_val=0, max_val=MAX_MONTHS)
    token_indices_count = req_int(arguments, "token_acceptable_indices_count", default=0, min_val=0, max_val=MAX_COUNT)
    token_providers_count = req_int(
        arguments, "token_independent_index_providers_count", default=0, min_val=0, max_val=MAX_COUNT
    )
    if token_providers_count > token_indices_count:
        raise ValueError(
            "token_independent_index_providers_count cannot exceed token_acceptable_indices_count."
        )
    unauthorized_adv = req_bool(arguments, "unauthorized_advertising", default=False)
    continuing_days = req_int(arguments, "continuing_offence_days", default=0, min_val=0, max_val=MAX_DAYS)

    in_force = assessment_date >= facts["commencement_date"]
    in_transitional_window = in_force and (assessment_date <= facts["transitional_window_end_date"])
    sfc_licence_required = in_force and (carries_in_hk or actively_markets)
    transitional_relief_active = sfc_licence_required and in_transitional_window and is_transitional_applicant
    sch3g_deemed_licensed_active = (
        sfc_licence_required
        and (assessment_date >= facts["sch3g_deemed_licensed_date"])
        and applied_sch3g_pending
        and (not is_licensed)
    )
    is_licensed_or_deemed = is_licensed or sch3g_deemed_licensed_active
    unlicensed_operation_offence = (
        sfc_licence_required and (not is_licensed_or_deemed) and (not transitional_relief_active)
    )
    advertising_offence_exposed = in_force and unauthorized_adv and (not is_licensed_or_deemed)

    paid_up_capital_compliant = paid_up_cents >= min_paid_up
    paid_up_capital_shortfall_cents = 0 if paid_up_capital_compliant else (min_paid_up - paid_up_cents)

    required_liquid_capital_cents = min_liquid_floor if min_liquid_floor >= variable_rlc_cents else variable_rlc_cents
    liquid_capital_compliant = liquid_cents >= required_liquid_capital_cents
    liquid_capital_shortfall_cents = (
        0 if liquid_capital_compliant else (required_liquid_capital_cents - liquid_cents)
    )

    required_opex_reserve_cents = monthly_opex_cents * opex_months
    opex_reserve_compliant = hk_liquid_assets_cents >= required_opex_reserve_cents
    opex_reserve_shortfall_cents = (
        0 if opex_reserve_compliant else (required_opex_reserve_cents - hk_liquid_assets_cents)
    )

    financial_resources_compliant = (
        paid_up_capital_compliant and liquid_capital_compliant and opex_reserve_compliant
    )

    total_client_va_cents = cold_va_cents + hot_va_cents
    cold_storage_compliant = (cold_va_cents * bps_denom) >= (total_client_va_cents * min_cold_bps)
    hot_storage_within_cap = (hot_va_cents * bps_denom) <= (total_client_va_cents * max_hot_bps)
    min_cold_storage_cents = (total_client_va_cents * min_cold_bps + bps_denom - 1) // bps_denom
    cold_storage_shortfall_cents = (
        0 if cold_va_cents >= min_cold_storage_cents else (min_cold_storage_cents - cold_va_cents)
    )
    custody_compliant = cold_storage_compliant and hot_storage_within_cap

    required_comp_times_bps = cold_va_cents * comp_cold_bps + hot_va_cents * comp_hot_bps
    required_compensation_cents = (required_comp_times_bps + bps_denom - 1) // bps_denom
    compensation_compliant = comp_coverage_cents >= required_compensation_cents
    compensation_shortfall_cents = (
        0 if compensation_compliant else (required_compensation_cents - comp_coverage_cents)
    )
    custody_and_compensation_compliant = custody_compliant and compensation_compliant

    non_security_va_for_part5b = not token_is_security
    is_pi_token = token_investor_class == "professional_investor"
    pi_track_record_waived = is_pi_token and (assessment_date >= facts["pi_track_record_waiver_date"])
    track_record_compliant = pi_track_record_waived or (token_track_months >= retail_min_track)
    indices_compliant = is_pi_token or (
        token_indices_count >= retail_min_indices and token_providers_count >= retail_min_providers
    )
    token_admission_eligible = non_security_va_for_part5b and track_record_compliant and indices_compliant

    if token_is_security:
        token_admission_reason = "security_token_sfo_regime_required"
    elif is_pi_token:
        token_admission_reason = (
            "pi_non_security_eligible"
            if track_record_compliant
            else "pi_track_record_below_12m_pre_2025_11_03"
        )
    elif not track_record_compliant:
        token_admission_reason = "retail_track_record_below_12m"
    elif token_indices_count < retail_min_indices:
        token_admission_reason = "retail_insufficient_acceptable_indices"
    elif token_providers_count < retail_min_providers:
        token_admission_reason = "retail_insufficient_independent_providers"
    else:
        token_admission_reason = "retail_large_cap_eligible"

    if unlicensed_operation_offence:
        max_summary_fine_cents = penalties["summary_max_fine_cents"] + continuing_days * penalties["summary_daily_fine_cents"]
        max_summary_imprisonment_months = penalties["summary_max_imprisonment_months"]
        max_indictment_fine_cents = (
            penalties["indictment_max_fine_cents"] + continuing_days * penalties["indictment_daily_fine_cents"]
        )
        max_indictment_imprisonment_months = penalties["indictment_max_imprisonment_months"]
    else:
        max_summary_fine_cents = 0
        max_summary_imprisonment_months = 0
        max_indictment_fine_cents = 0
        max_indictment_imprisonment_months = 0

    if advertising_offence_exposed:
        max_advertising_fine_cents = penalties["advertising_max_fine_cents"]
        max_advertising_imprisonment_months = penalties["advertising_max_imprisonment_months"]
    else:
        max_advertising_fine_cents = 0
        max_advertising_imprisonment_months = 0

    overall_compliant = (not in_force) or (
        (not unlicensed_operation_offence)
        and (not advertising_offence_exposed)
        and (
            (not is_licensed_or_deemed)
            or (
                financial_resources_compliant
                and custody_and_compensation_compliant
                and token_admission_eligible
            )
        )
    )

    result: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_date,
        "in_force": in_force,
        "in_transitional_window": in_transitional_window,
        "sfc_licence_required": sfc_licence_required,
        "transitional_relief_active": transitional_relief_active,
        "sch3g_deemed_licensed_active": sch3g_deemed_licensed_active,
        "unlicensed_operation_offence": unlicensed_operation_offence,
        "advertising_offence_exposed": advertising_offence_exposed,
        "required_paid_up_capital_cents": min_paid_up,
        "paid_up_capital_compliant": paid_up_capital_compliant,
        "paid_up_capital_shortfall_cents": paid_up_capital_shortfall_cents,
        "required_liquid_capital_cents": required_liquid_capital_cents,
        "liquid_capital_compliant": liquid_capital_compliant,
        "liquid_capital_shortfall_cents": liquid_capital_shortfall_cents,
        "required_opex_reserve_cents": required_opex_reserve_cents,
        "opex_reserve_compliant": opex_reserve_compliant,
        "opex_reserve_shortfall_cents": opex_reserve_shortfall_cents,
        "financial_resources_compliant": financial_resources_compliant,
        "total_client_va_cents": total_client_va_cents,
        "min_cold_storage_cents": min_cold_storage_cents,
        "cold_storage_compliant": cold_storage_compliant,
        "hot_storage_within_cap": hot_storage_within_cap,
        "cold_storage_shortfall_cents": cold_storage_shortfall_cents,
        "custody_compliant": custody_compliant,
        "required_compensation_cents": required_compensation_cents,
        "compensation_compliant": compensation_compliant,
        "compensation_shortfall_cents": compensation_shortfall_cents,
        "custody_and_compensation_compliant": custody_and_compensation_compliant,
        "token_investor_class": token_investor_class,
        "non_security_va_for_part5b": non_security_va_for_part5b,
        "pi_track_record_waived": pi_track_record_waived,
        "track_record_compliant": track_record_compliant,
        "indices_compliant": indices_compliant,
        "token_admission_eligible": token_admission_eligible,
        "token_admission_reason": token_admission_reason,
        "max_summary_fine_cents": max_summary_fine_cents,
        "max_summary_imprisonment_months": max_summary_imprisonment_months,
        "max_indictment_fine_cents": max_indictment_fine_cents,
        "max_indictment_imprisonment_months": max_indictment_imprisonment_months,
        "max_advertising_fine_cents": max_advertising_fine_cents,
        "max_advertising_imprisonment_months": max_advertising_imprisonment_months,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return apply_schedule_coverage_guard(
        result,
        fact_file=FACT_FILE,
        governing_date=assessment_date,
        schedule_label="Cap. 615 Part 5B / SFC VATP Guidelines parameters",
    )


HANDLERS = {"hk_cap615_vatp_eval": handle_hk_cap615_vatp_eval}
