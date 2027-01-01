"""Clean-room HK Banking Ordinance (Cap. 155 Part IVA ss. 21A-21J; Ord. No. 12 of 2026 Part 5) two-tier reform evaluator (?packs=securities)."""

from __future__ import annotations

import re
from datetime import date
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
FACT_FILE = "facts/cap155_two_tier_banking_reform.json"
RULE_ID = "hkma.cap155.two_tier_banking_reform"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Banking.TwoTierReform.cap155_two_tier_effective_date_routing",
    "HKRules.Rules.Banking.TwoTierReform.cap155_s21j_dtc_auto_revocation_post_sunset",
    "HKRules.Rules.Banking.TwoTierReform.cap155_s21b_dtc_conversion_eligibility_exact",
    "HKRules.Rules.Banking.TwoTierReform.cap155_sch7_capital_floor_and_shortfall_exact",
    "HKRules.Rules.Banking.TwoTierReform.cap155_deposit_tier_and_grandfathering_gates",
    "HKRules.Rules.Banking.TwoTierReform.cap155_renewal_past_sunset_always_barred",
    "HKRules.Rules.Banking.TwoTierReform.cap155_suspense_account_preserves_compliance",
    "HKRules.Rules.Banking.TwoTierReform.cap155_rlb_500k_always_standard_floor",
    "HKRules.Rules.Banking.TwoTierReform.cap155_paid_up_capital_monotonic",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap155_ord12_2026_passed": "2026-11-18",
    "cap155_ord12_2026_gazetted": "2026-11-27",
    "cap155_two_tier_commencement": "2027-01-01",
    "cap155_dtc_sunset_revocation": "2032-01-01",
}

INSTITUTION_TIERS: tuple[str, ...] = (
    "licensed_bank",
    "restricted_licence_bank",
    "deposit_taking_company",
)

MAX_AMOUNT_CENTS = 10**15
MAX_MONTHS = 1200
MIN_YEAR = 1900
MAX_YEAR = 2100

_STRICT_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

_NULLABLE_DATE_KEYS: frozenset[str] = frozenset(
    {
        "transition_notice_date",
        "transition_effective_date",
        "deposit_maturity_date",
    }
)

_PROPERTIES: dict[str, Any] = {
    "assessment_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Assessment date in strict YYYY-MM-DD format (1900-01-01 to 2100-12-31). "
            "Pre-2027-01-01: legacy 3-tier system; 2027-01-01 to 2031-12-31: 5-year "
            "transitional window under Ord. No. 12 of 2026 Part 5 / Cap. 155 Part IVA; "
            "2032-01-01 onward: 2-tier system with DTC tier abolished."
        ),
    },
    "institution_tier": {
        "type": "string",
        "enum": list(INSTITUTION_TIERS),
        "description": (
            "Authorized institution tier under Cap. 155: licensed_bank, "
            "restricted_licence_bank, or deposit_taking_company."
        ),
    },
    "is_authorization_suspended": {
        "type": "boolean",
        "description": (
            "Required. True if the institution's Cap. 155 authorization is suspended "
            "(disqualifies a DTC from streamlined s. 21B transition to RLB)."
        ),
    },
    "paid_up_capital_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": (
            "Paid-up share capital (incl. share premium net of debit balance) in integer "
            "HK cents (Cap. 155 Sch. 7 para. 6 / Part IVA s. 21B)."
        ),
    },
    "is_existing_pre_2027_dtc": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if the entity held an existing DTC authorization qualifying for the "
            "Part IVA streamlined conversion pathway (DTC or converted RLB only)."
        ),
    },
    "is_converted_rlb": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if the institution is an RLB that transitioned from a DTC under "
            "Cap. 155 Part IVA s. 21B."
        ),
    },
    "has_given_transition_notice": {
        "type": "boolean",
        "default": False,
        "description": "True if written notice under Cap. 155 s. 21B has been submitted to HKMA.",
    },
    "transition_notice_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": (
            "Date written s. 21B transition notice was given (strict YYYY-MM-DD), or null "
            "when has_given_transition_notice is false."
        ),
    },
    "transition_effective_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": (
            "Effective date the DTC-to-RLB transition took effect (strict YYYY-MM-DD, "
            "2027-01-01 to 2031-12-31), or null when is_converted_rlb is false."
        ),
    },
    "deposit_amount_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Deposit principal amount in integer HK cents.",
    },
    "deposit_maturity_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_MONTHS,
        "default": 0,
        "description": "Original deposit term to maturity in integer months.",
    },
    "is_legacy_pre_transition_deposit": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if the deposit was lawfully taken by a converted RLB before its "
            "Part IVA transition date (ss. 21D-21E grandfathering scope)."
        ),
    },
    "is_renewal_or_rollover": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if renewing or rolling over an existing legacy pre-transition deposit "
            "under ss. 21D-21E (requires deposit_maturity_date before 2032-01-01)."
        ),
    },
    "deposit_maturity_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": (
            "Contractual maturity date of the deposit or renewal (strict YYYY-MM-DD), "
            "or null when not applicable."
        ),
    },
    "is_designated_suspense_account": {
        "type": "boolean",
        "default": False,
        "description": (
            "True if a non-renewable or uncontacted legacy pre-transition deposit is held "
            "in a designated suspense account under Part IVA s. 21G (supplementary rules in s. 21F)."
        ),
    },
}

_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap155_two_tier_banking_eval",
        "description": (
            "Evaluates Hong Kong Banking Legislation (Miscellaneous Amendments) Ordinance 2026 "
            "(Ord. No. 12 of 2026 Part 5, inserting Cap. 155 Part IVA ss. 21A-21J) two-tier banking "
            "reform gates: effective-date routing across pre-2027-01-01 legacy 3-tier, "
            "2027-01-01 to 2031-12-31 transitional window, and post-2032-01-01 2-tier regimes; "
            "s. 21B streamlined DTC-to-RLB conversion eligibility (HK$100M capital, timely notice, "
            "non-suspended); s. 21J automatic revocation of unconverted DTCs on 2032-01-01; and "
            "deposit size/maturity gates including ss. 21D-21E legacy pre-transition deposit "
            "grandfathering (>=HK$100k, >=3m, renewal maturing before 2032-01-01; s. 21F supplementary), "
            "and s. 21G designated suspense account handling. Companion to hk_cap155s_banking_exposure_eval "
            "(Cap. 155S concentration/connected-party limits; non-overlapping scope)."
        ),
        "inputSchema": {
            "type": "object",
            "required": [
                "assessment_date",
                "institution_tier",
                "is_authorization_suspended",
            ],
            "properties": _PROPERTIES,
            "additionalProperties": False,
        },
    }
]


def _parse_strict_date(raw: Any, key: str) -> date:
    if not isinstance(raw, str) or len(raw) != 10 or not _STRICT_ISO_RE.match(raw):
        raise ValueError(f"{key} must use strict YYYY-MM-DD format.")
    parsed = req_iso_date(raw, key)
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must use strict YYYY-MM-DD format.")
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed


def _parse_optional_strict_date(arguments: dict[str, Any], key: str) -> date | None:
    if key not in arguments or arguments[key] is None:
        return None
    return _parse_strict_date(arguments[key], key)


def _req_strict_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field '{key}'.")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"Field '{key}' must be a boolean.")
    return val


def handle_hk_cap155_two_tier_banking_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    for key, val in arguments.items():
        if val is None and key not in _NULLABLE_DATE_KEYS:
            raise ValueError(f"Field '{key}' cannot be null.")

    if "assessment_date" not in arguments:
        raise ValueError("Missing required string field 'assessment_date'.")
    assessment_dt = _parse_strict_date(arguments["assessment_date"], "assessment_date")
    assessment_date = assessment_dt.isoformat()

    if "institution_tier" not in arguments:
        raise ValueError("Missing required string field 'institution_tier'.")
    institution_tier = req_enum(arguments, "institution_tier", INSTITUTION_TIERS)
    is_suspended = _req_strict_bool(arguments, "is_authorization_suspended")

    paid_up_cents = req_int(
        arguments, "paid_up_capital_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    is_existing_pre_2027_dtc = req_bool(arguments, "is_existing_pre_2027_dtc", default=False)
    is_converted_rlb = req_bool(arguments, "is_converted_rlb", default=False)
    has_given_transition_notice = req_bool(arguments, "has_given_transition_notice", default=False)
    notice_dt = _parse_optional_strict_date(arguments, "transition_notice_date")
    effective_dt = _parse_optional_strict_date(arguments, "transition_effective_date")

    deposit_cents = req_int(
        arguments, "deposit_amount_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    deposit_months = req_int(
        arguments, "deposit_maturity_months", default=0, min_val=0, max_val=MAX_MONTHS
    )
    is_legacy_deposit = req_bool(arguments, "is_legacy_pre_transition_deposit", default=False)
    is_renewal = req_bool(arguments, "is_renewal_or_rollover", default=False)
    maturity_dt = _parse_optional_strict_date(arguments, "deposit_maturity_date")
    is_suspense = req_bool(arguments, "is_designated_suspense_account", default=False)

    facts = load_fact_json(FACT_FILE)
    commence_str = facts["reform_commencement_date"]
    sunset_str = facts["dtc_sunset_date"]
    commence_dt = date.fromisoformat(commence_str)
    sunset_dt = date.fromisoformat(sunset_str)

    # Cross-field & chronological consistency checks
    if is_existing_pre_2027_dtc and institution_tier == "licensed_bank":
        raise ValueError("is_existing_pre_2027_dtc cannot be true for institution_tier 'licensed_bank'.")
    if is_existing_pre_2027_dtc and institution_tier == "restricted_licence_bank" and not is_converted_rlb:
        raise ValueError(
            "is_existing_pre_2027_dtc requires is_converted_rlb=true when institution_tier is 'restricted_licence_bank'."
        )

    if has_given_transition_notice and notice_dt is None:
        raise ValueError("transition_notice_date is required when has_given_transition_notice is true.")
    if not has_given_transition_notice and notice_dt is not None:
        raise ValueError("transition_notice_date must be null when has_given_transition_notice is false.")
    if notice_dt is not None and notice_dt > assessment_dt:
        raise ValueError("transition_notice_date cannot be after assessment_date.")

    if is_converted_rlb:
        if institution_tier != "restricted_licence_bank":
            raise ValueError("is_converted_rlb requires institution_tier to be 'restricted_licence_bank'.")
        if effective_dt is None:
            raise ValueError("transition_effective_date is required when is_converted_rlb is true.")
        if effective_dt < commence_dt or effective_dt >= sunset_dt:
            raise ValueError(
                f"transition_effective_date must be within {commence_str} to 2031-12-31."
            )
        if effective_dt > assessment_dt:
            raise ValueError("transition_effective_date cannot be after assessment_date.")
        if notice_dt is not None:
            if notice_dt < commence_dt:
                raise ValueError(
                    f"transition_notice_date must be on or after {commence_str} when is_converted_rlb is true."
                )
            if notice_dt > effective_dt:
                raise ValueError("transition_notice_date cannot be after transition_effective_date.")
    else:
        if effective_dt is not None:
            raise ValueError("transition_effective_date must be null when is_converted_rlb is false.")

    if is_legacy_deposit and not is_converted_rlb:
        raise ValueError("is_legacy_pre_transition_deposit requires is_converted_rlb to be true.")
    if not is_legacy_deposit:
        if is_renewal:
            raise ValueError("is_renewal_or_rollover requires is_legacy_pre_transition_deposit to be true.")
        if is_suspense:
            raise ValueError(
                "is_designated_suspense_account requires is_legacy_pre_transition_deposit to be true."
            )
    if is_renewal and is_suspense:
        raise ValueError("is_renewal_or_rollover and is_designated_suspense_account cannot both be true.")
    if is_renewal:
        if maturity_dt is None:
            raise ValueError("deposit_maturity_date is required when is_renewal_or_rollover is true.")
        if maturity_dt < assessment_dt:
            raise ValueError("deposit_maturity_date cannot be before assessment_date for a renewal or rollover.")
    else:
        if maturity_dt is not None:
            raise ValueError("deposit_maturity_date must be null when is_renewal_or_rollover is false.")

    # Effective-date regime routing
    reform_commenced = assessment_dt >= commence_dt
    dtc_tier_abolished = assessment_dt >= sunset_dt
    in_transition_window = reform_commenced and not dtc_tier_abolished
    if not reform_commenced:
        banking_regime = "legacy_three_tier"
        active_tier_count = facts["legacy_tier_count"]
    elif in_transition_window:
        banking_regime = "transitional_two_tier_window"
        active_tier_count = facts["legacy_tier_count"]
    else:
        banking_regime = "two_tier_post_sunset"
        active_tier_count = facts["two_tier_count"]

    days_until_dtc_sunset = 0 if dtc_tier_abolished else (sunset_dt - assessment_dt).days

    # Tier status & s. 21J automatic sunset revocation
    s21j_auto_revocation_triggered = (
        institution_tier == "deposit_taking_company" and dtc_tier_abolished
    )
    tier_exists_in_regime = not s21j_auto_revocation_triggered
    authorization_active = tier_exists_in_regime and (not is_suspended)

    # Capital floor (Sch. 7 para. 6 & Part IVA s. 21B)
    tiers_cfg = facts["institution_tiers"]
    tier_cfg = tiers_cfg[institution_tier]
    rlb_cfg = tiers_cfg["restricted_licence_bank"]
    dtc_cfg = tiers_cfg["deposit_taking_company"]

    req_capital_floor_cents = tier_cfg["min_paid_up_capital_cents"]
    capital_compliant = paid_up_cents >= req_capital_floor_cents
    capital_shortfall_cents = 0 if capital_compliant else (req_capital_floor_cents - paid_up_cents)

    # Part IVA s. 21B streamlined DTC-to-RLB conversion gate
    rlb_conversion_capital_required_cents = rlb_cfg["min_paid_up_capital_cents"]
    rlb_conversion_capital_met = paid_up_cents >= rlb_conversion_capital_required_cents
    rlb_conversion_capital_shortfall_cents = (
        0
        if rlb_conversion_capital_met
        else (rlb_conversion_capital_required_cents - paid_up_cents)
    )
    transition_notice_timely = (
        has_given_transition_notice
        and notice_dt is not None
        and commence_dt <= notice_dt < sunset_dt
    )
    dtc_conversion_eligible = (
        institution_tier == "deposit_taking_company"
        and is_existing_pre_2027_dtc
        and in_transition_window
        and (not is_suspended)
        and rlb_conversion_capital_met
        and transition_notice_timely
    )

    if institution_tier == "licensed_bank":
        dtc_conversion_status = "not_applicable_licensed_bank"
    elif institution_tier == "restricted_licence_bank":
        dtc_conversion_status = "converted_rlb" if is_converted_rlb else "not_applicable_rlb"
    elif not reform_commenced:
        dtc_conversion_status = "window_not_open"
    elif dtc_tier_abolished:
        dtc_conversion_status = "revoked_s21j_sunset"
    elif is_suspended:
        dtc_conversion_status = "ineligible_suspended"
    elif not is_existing_pre_2027_dtc:
        dtc_conversion_status = "ineligible_not_existing_dtc"
    elif not has_given_transition_notice:
        dtc_conversion_status = "awaiting_s21b_notice"
    elif not transition_notice_timely:
        dtc_conversion_status = "ineligible_notice_outside_window"
    elif not rlb_conversion_capital_met:
        dtc_conversion_status = "ineligible_capital_shortfall"
    else:
        dtc_conversion_status = "eligible_streamlined_conversion"

    # Deposit size, maturity & Part IVA ss. 21D-21G grandfathering gate
    legacy_grandfathering_applied = False
    legacy_repayment_or_suspense_required = False
    if institution_tier == "licensed_bank":
        deposit_handling_regime = "lb_unrestricted"
        eff_min_deposit_cents = tier_cfg["min_deposit_cents"]
        eff_min_maturity_months = tier_cfg["min_maturity_months"]
        deposit_size_compliant = True
        deposit_maturity_compliant = True
        deposit_gate_compliant = True
    elif institution_tier == "deposit_taking_company":
        eff_min_deposit_cents = dtc_cfg["min_deposit_cents"]
        eff_min_maturity_months = dtc_cfg["min_maturity_months"]
        deposit_size_compliant = deposit_cents >= eff_min_deposit_cents
        deposit_maturity_compliant = deposit_months >= eff_min_maturity_months
        if dtc_tier_abolished:
            deposit_handling_regime = "dtc_revoked_post_sunset"
            deposit_gate_compliant = False
        else:
            deposit_handling_regime = "dtc_legacy_floor"
            deposit_gate_compliant = deposit_size_compliant and deposit_maturity_compliant
    elif is_converted_rlb and is_legacy_deposit:
        if is_suspense:
            deposit_handling_regime = "suspense_account_ss21fg"
            eff_min_deposit_cents = 0
            eff_min_maturity_months = 0
            deposit_size_compliant = True
            deposit_maturity_compliant = True
            deposit_gate_compliant = True
        elif deposit_cents >= rlb_cfg["min_deposit_cents"]:
            deposit_handling_regime = "rlb_standard_floor"
            eff_min_deposit_cents = rlb_cfg["min_deposit_cents"]
            eff_min_maturity_months = rlb_cfg["min_maturity_months"]
            deposit_size_compliant = True
            deposit_maturity_compliant = True
            deposit_gate_compliant = True
        elif dtc_tier_abolished:
            deposit_handling_regime = "grandfathering_expired_repay_or_suspense"
            eff_min_deposit_cents = rlb_cfg["min_deposit_cents"]
            eff_min_maturity_months = rlb_cfg["min_maturity_months"]
            deposit_size_compliant = False
            deposit_maturity_compliant = True
            deposit_gate_compliant = False
            legacy_repayment_or_suspense_required = True
        elif is_renewal and maturity_dt is not None and maturity_dt >= sunset_dt:
            deposit_handling_regime = "renewal_past_sunset_barred"
            eff_min_deposit_cents = rlb_cfg["min_deposit_cents"]
            eff_min_maturity_months = rlb_cfg["min_maturity_months"]
            deposit_size_compliant = False
            deposit_maturity_compliant = True
            deposit_gate_compliant = False
            legacy_repayment_or_suspense_required = True
        else:
            deposit_handling_regime = "grandfathered_dtc_floor_ss21de"
            legacy_grandfathering_applied = True
            eff_min_deposit_cents = dtc_cfg["min_deposit_cents"]
            eff_min_maturity_months = dtc_cfg["min_maturity_months"]
            deposit_size_compliant = deposit_cents >= eff_min_deposit_cents
            deposit_maturity_compliant = deposit_months >= eff_min_maturity_months
            deposit_gate_compliant = deposit_size_compliant and deposit_maturity_compliant
    else:
        deposit_handling_regime = "rlb_standard_floor"
        eff_min_deposit_cents = rlb_cfg["min_deposit_cents"]
        eff_min_maturity_months = rlb_cfg["min_maturity_months"]
        deposit_size_compliant = deposit_cents >= eff_min_deposit_cents
        deposit_maturity_compliant = True
        deposit_gate_compliant = deposit_size_compliant

    deposit_amount_shortfall_cents = (
        0 if deposit_cents >= eff_min_deposit_cents else (eff_min_deposit_cents - deposit_cents)
    )
    deposit_maturity_shortfall_months = (
        0 if deposit_months >= eff_min_maturity_months else (eff_min_maturity_months - deposit_months)
    )

    overall_compliant = authorization_active and capital_compliant and deposit_gate_compliant

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "assessment_date": assessment_date,
        "institution_tier": institution_tier,
        "passed_date": facts["passed_date"],
        "gazetted_date": facts["gazetted_date"],
        "reform_commencement_date": commence_str,
        "dtc_sunset_date": sunset_str,
        "banking_regime": banking_regime,
        "active_tier_count": active_tier_count,
        "reform_commenced": reform_commenced,
        "in_transition_window": in_transition_window,
        "dtc_tier_abolished": dtc_tier_abolished,
        "days_until_dtc_sunset": days_until_dtc_sunset,
        "tier_exists_in_regime": tier_exists_in_regime,
        "s21j_auto_revocation_triggered": s21j_auto_revocation_triggered,
        "authorization_active": authorization_active,
        "required_capital_floor_cents": req_capital_floor_cents,
        "capital_compliant": capital_compliant,
        "capital_shortfall_cents": capital_shortfall_cents,
        "rlb_conversion_capital_required_cents": rlb_conversion_capital_required_cents,
        "rlb_conversion_capital_met": rlb_conversion_capital_met,
        "rlb_conversion_capital_shortfall_cents": rlb_conversion_capital_shortfall_cents,
        "transition_notice_timely": transition_notice_timely,
        "dtc_conversion_eligible": dtc_conversion_eligible,
        "dtc_conversion_status": dtc_conversion_status,
        "deposit_handling_regime": deposit_handling_regime,
        "legacy_grandfathering_applied": legacy_grandfathering_applied,
        "effective_min_deposit_cents": eff_min_deposit_cents,
        "effective_min_maturity_months": eff_min_maturity_months,
        "deposit_size_compliant": deposit_size_compliant,
        "deposit_maturity_compliant": deposit_maturity_compliant,
        "deposit_amount_shortfall_cents": deposit_amount_shortfall_cents,
        "deposit_maturity_shortfall_months": deposit_maturity_shortfall_months,
        "deposit_gate_compliant": deposit_gate_compliant,
        "legacy_repayment_or_suspense_required": legacy_repayment_or_suspense_required,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS: dict[str, Any] = {
    "hk_cap155_two_tier_banking_eval": handle_hk_cap155_two_tier_banking_eval,
}
