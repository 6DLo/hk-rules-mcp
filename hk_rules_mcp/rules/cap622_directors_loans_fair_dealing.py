"""Clean-room Cap. 622 Part 11 Fair Dealing by Directors Evaluator (?packs=statutes).

Covers:
- Division 2 (ss. 491-515): Loans, quasi-loans & credit transactions (s. 500 universal loan
  prohibition; ss. 501-503 specified-company quasi-loan, connected-entity & credit-transaction
  prohibitions; s. 505 5% net-assets/called-up-share-capital de minimis exemption; s. 509 home loan
  and s. 510 leasing goods/land 10% total-exposure exemptions using s. 498), routed across the
  2014-03-03 Cap. 622 commencement cutoff against legacy Cap. 32 s. 157HA (which imposed an 80%
  property-value cap and 5% net-assets cap on home loans plus criminal sanctions).
- Division 3 (ss. 518, 521, 525, 527): Payments for loss of office (HK$100,000 aggregate small
  payment ceiling under s. 525; s. 527 trust and director indemnity civil consequence).
- Division 4 (ss. 532, 534, 535): Directors' long-term service contracts (>36-month guaranteed term
  requiring prescribed member approval; s. 534(4) >6-month early-renewal aggregation; s. 535 void
  excess term and implied termination on reasonable notice).
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap622_directors_loans_fair_dealing.json"
RULE_ID = "companies.cap622.directors_loans_fair_dealing"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "director_loan_de_minimis_s505",
    "home_loan_or_lease_s509_s510",
    "loss_of_office_s521_s525",
    "service_contract_s534_s535",
)
COMPANY_TYPES = ("private", "specified")
TRANSACTION_KINDS = ("loan", "quasi_loan", "credit_transaction")
RECIPIENT_KINDS = ("director", "controlled_body_corporate", "connected_entity")
EXCEPTION_TYPES = ("home_loan_s509", "leasing_s510")

MAX_AMOUNT_CENTS = 10_000_000_000_000_000
MAX_TERM_MONTHS = 1200

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_part11_fair_dealing_commencement": "2014-03-03",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.withinBpsCap_iff_le_floorBpsCap",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_within_iff_floor_cap",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_monotone_in_amount",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s505_private_non_loan_outside_scope",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_current_removes_80pct_property_cap",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_legacy_enforces_80pct_and_5pct",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s509_s510_current_cap_10pct_ge_legacy_5pct",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s525_within_iff_le_100k_hkd",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s525_monotone_in_aggregate",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s527_breach_consequence_exact",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s534_within_iff_le_36_months",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s534_early_renewal_iff_gt_6_months",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.s535_breach_consequence_exact",
    "HKRules.Rules.Cap622.DirectorsLoansFairDealing.prior_approval_always_compliant",
)

_ALLOWED_KEYS = frozenset(
    {
        "mode",
        "transaction_date",
        "company_type",
        "transaction_kind",
        "recipient_kind",
        "exception_type",
        "transaction_amount_cents",
        "existing_relevant_cents",
        "has_relevant_financial_statements",
        "net_assets_cents",
        "called_up_share_capital_cents",
        "property_value_cents",
        "guaranteed_term_months",
        "is_further_contract",
        "existing_unexpired_months",
        "months_before_expiry",
        "pursuant_to_existing_right",
        "prior_member_approval",
    }
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "director_loan_de_minimis_s505": frozenset(
        {
            "mode",
            "transaction_date",
            "company_type",
            "transaction_kind",
            "recipient_kind",
            "transaction_amount_cents",
            "existing_relevant_cents",
            "has_relevant_financial_statements",
            "net_assets_cents",
            "called_up_share_capital_cents",
            "prior_member_approval",
        }
    ),
    "home_loan_or_lease_s509_s510": frozenset(
        {
            "mode",
            "transaction_date",
            "company_type",
            "exception_type",
            "transaction_amount_cents",
            "existing_relevant_cents",
            "has_relevant_financial_statements",
            "net_assets_cents",
            "called_up_share_capital_cents",
            "property_value_cents",
            "prior_member_approval",
        }
    ),
    "loss_of_office_s521_s525": frozenset(
        {
            "mode",
            "transaction_date",
            "transaction_amount_cents",
            "existing_relevant_cents",
            "prior_member_approval",
        }
    ),
    "service_contract_s534_s535": frozenset(
        {
            "mode",
            "transaction_date",
            "guaranteed_term_months",
            "is_further_contract",
            "existing_unexpired_months",
            "months_before_expiry",
            "pursuant_to_existing_right",
            "prior_member_approval",
        }
    ),
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap622_directors_loans_fair_dealing_eval",
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) Part 11 fair dealing by directors "
            "(effective 2014-03-03) with legacy Cap. 32 s. 157HA cutoff routing: "
            "(1) director_loan_de_minimis_s505 (ss. 500-505, 5% net assets or called-up share capital); "
            "(2) home_loan_or_lease_s509_s510 (s. 509 home loan & s. 510 leasing goods/land 10% total "
            "exposure cap under Cap. 622 vs legacy Cap. 32 80% property-value cap & 5% net-assets cap); "
            "(3) loss_of_office_s521_s525 (s. 525 HK$100,000 aggregate small-payment ceiling, s. 527 civil "
            "trust & director indemnity); "
            "(4) service_contract_s534_s535 (s. 534 >36-month guaranteed term approval gate, s. 534(4) "
            ">6-month early-renewal aggregation, s. 535 void excess term & reasonable notice)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: 'director_loan_de_minimis_s505', "
                        "'home_loan_or_lease_s509_s510', 'loss_of_office_s521_s525', or "
                        "'service_contract_s534_s535'."
                    ),
                },
                "transaction_date": {
                    "type": "string",
                    "description": (
                        "Strict canonical ISO date (YYYY-MM-DD, 1900..2100, no leading/trailing "
                        "whitespace). Routes < 2014-03-03 to cap32_legacy vs >= 2014-03-03 to cap622_current."
                    ),
                },
                "company_type": {
                    "type": "string",
                    "enum": list(COMPANY_TYPES),
                    "description": (
                        "'private' (s. 500 loans only) or 'specified' (public/listed-group company; "
                        "ss. 500-503 apply). Defaults to 'specified' when omitted in loan/lease modes."
                    ),
                },
                "transaction_kind": {
                    "type": "string",
                    "enum": list(TRANSACTION_KINDS),
                    "description": "Kind of transaction for s. 505 mode: 'loan', 'quasi_loan', or 'credit_transaction'.",
                },
                "recipient_kind": {
                    "type": "string",
                    "enum": list(RECIPIENT_KINDS),
                    "description": (
                        "Recipient category for s. 505 mode: 'director', 'controlled_body_corporate', "
                        "or 'connected_entity'."
                    ),
                },
                "exception_type": {
                    "type": "string",
                    "enum": list(EXCEPTION_TYPES),
                    "description": "Exception category for s. 509/s. 510 mode: 'home_loan_s509' or 'leasing_s510'.",
                },
                "transaction_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Proposed transaction or loss-of-office payment value in integer HK cents.",
                },
                "existing_relevant_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Existing relevant aggregated exposure or same-event payments in integer HK cents.",
                },
                "has_relevant_financial_statements": {
                    "type": "boolean",
                    "description": "True to benchmark against net_assets_cents; false to use called_up_share_capital_cents.",
                },
                "net_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Net assets from relevant annual financial statements in integer HK cents.",
                },
                "called_up_share_capital_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Called-up share capital in integer HK cents (used when no relevant financial statements).",
                },
                "property_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Residential premises market value in integer HK cents (for pre-2014-03-03 Cap. 32 80% home-loan cap).",
                },
                "guaranteed_term_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_TERM_MONTHS,
                    "description": "Guaranteed employment term in integer months (non-terminable period plus required notice).",
                },
                "is_further_contract": {
                    "type": "boolean",
                    "description": "True if entering a further service contract while an existing guaranteed term runs (s. 534(4)).",
                },
                "existing_unexpired_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_TERM_MONTHS,
                    "description": "Unexpired guaranteed term months remaining on the existing contract (s. 534(4)).",
                },
                "months_before_expiry": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_TERM_MONTHS,
                    "description": "Months before expiry of the existing guaranteed term when the further contract is agreed (s. 534(4)).",
                },
                "pursuant_to_existing_right": {
                    "type": "boolean",
                    "description": "True if the further contract is pursuant to a right conferred by the existing contract (s. 534(4)).",
                },
                "prior_member_approval": {
                    "type": "boolean",
                    "description": "True if prescribed member approval (or unanimous consent) was obtained beforehand.",
                },
            },
            "required": ["mode", "transaction_date"],
            "additionalProperties": False,
        },
    }
]


def _req_strict_iso_date(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    if not isinstance(raw, str):
        raise ValueError(f"{key} must be a strict YYYY-MM-DD string.")
    if raw != raw.strip() or len(raw) != 10 or not raw.isascii():
        raise ValueError(
            f"{key} must match strict canonical ASCII YYYY-MM-DD without surrounding whitespace."
        )
    parsed = req_iso_date(raw, key)
    if parsed.year < 1900 or parsed.year > 2100 or parsed.isoformat() != raw:
        raise ValueError(f"{key} must be a valid canonical YYYY-MM-DD date between 1900 and 2100.")
    return parsed


def _req_bounded_int(arguments: dict[str, Any], key: str, *, max_val: int, default: int | None = None) -> int:
    if key not in arguments or arguments[key] is None:
        if default is not None:
            return default
        raise ValueError(f"{key} is required.")
    val = req_int(arguments, key, min_val=0, max_val=max_val)
    return val


def handle_hk_cap622_directors_loans_fair_dealing_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object.")
    unknown_global = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown_global:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown_global)}")

    mode = req_enum(arguments, "mode", MODES)
    allowed_for_mode = _ALLOWED_KEYS_BY_MODE[mode]
    disallowed = sorted(set(arguments.keys()) - allowed_for_mode)
    if disallowed:
        raise ValueError(f"Argument(s) not valid for mode {mode!r}: {', '.join(disallowed)}")

    tx_date = _req_strict_iso_date(arguments, "transaction_date")
    facts = load_fact_json(FACT_FILE)
    cutoff_iso = str(facts["cutoffs"]["cap622_part11_fair_dealing_commencement"])
    cutoff_date = dt.date.fromisoformat(cutoff_iso)
    regime = "cap32_legacy" if tx_date < cutoff_date else "cap622_current"
    is_legacy = regime == "cap32_legacy"
    if is_legacy and mode in ("loss_of_office_s521_s525", "service_contract_s534_s535"):
        raise ValueError(
            f"transaction_date must be >= {cutoff_iso} for Cap. 622 mode {mode!r}."
        )

    # Defaults for shared output fields.
    company_type = "not_applicable"
    transaction_kind = "not_applicable"
    recipient_kind = "not_applicable"
    exception_type = "not_applicable"
    statutory_section = ""
    prohibited_without_exception = True
    reference_base_cents = 0
    aggregate_amount_cents = 0
    threshold_bps = 0
    threshold_pct = 0
    max_exempt_cents = 0
    property_value_cap_applies = False
    property_value_cap_cents = 0
    within_property_value_cap = True
    early_renewal_aggregation_applied = False
    effective_guaranteed_months = 0
    max_exempt_months = 0
    within_exemption = False
    member_approval_required = False
    compliant = False
    civil_consequence = "none"
    criminal_offence = False
    warnings: list[str] = []

    if mode == "director_loan_de_minimis_s505":
        cfg = facts["director_loan_de_minimis_s505"]
        company_type = req_enum(arguments, "company_type", COMPANY_TYPES, default="specified")
        transaction_kind = req_enum(arguments, "transaction_kind", TRANSACTION_KINDS)
        recipient_kind = req_enum(arguments, "recipient_kind", RECIPIENT_KINDS)
        tx_amount = _req_bounded_int(arguments, "transaction_amount_cents", max_val=MAX_AMOUNT_CENTS)
        existing_cents = _req_bounded_int(arguments, "existing_relevant_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        has_fs = req_bool(arguments, "has_relevant_financial_statements", default=True)
        if has_fs:
            net_assets = _req_bounded_int(arguments, "net_assets_cents", max_val=MAX_AMOUNT_CENTS)
            called_up = _req_bounded_int(arguments, "called_up_share_capital_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        else:
            net_assets = _req_bounded_int(arguments, "net_assets_cents", max_val=MAX_AMOUNT_CENTS, default=0)
            called_up = _req_bounded_int(arguments, "called_up_share_capital_cents", max_val=MAX_AMOUNT_CENTS)
        prior_approval = req_bool(arguments, "prior_member_approval", default=False)

        # s. 500 covers loans to directors or controlled bodies corporate for ALL companies.
        # ss. 501-503 cover quasi-loans, credit transactions, and connected entities for specified companies only.
        if company_type == "specified":
            prohibited_without_exception = True
        else:
            prohibited_without_exception = (
                transaction_kind == "loan" and recipient_kind in ("director", "controlled_body_corporate")
            )

        reference_base_cents = net_assets if has_fs else called_up
        aggregate_amount_cents = tx_amount + existing_cents
        denom = int(cfg["denominator_bps"])
        threshold_bps = int(cfg["legacy_threshold_bps"] if is_legacy else cfg["threshold_bps"])
        threshold_pct = int(cfg["legacy_threshold_pct"] if is_legacy else cfg["threshold_pct"])
        max_exempt_cents = (reference_base_cents * threshold_bps) // denom
        within_exemption = aggregate_amount_cents * denom <= reference_base_cents * threshold_bps
        member_approval_required = prohibited_without_exception and not within_exemption
        compliant = (not member_approval_required) or prior_approval
        statutory_section = str(cfg["legacy_sections"] if is_legacy else cfg["sections"])
        if not prohibited_without_exception:
            scope_note = (
                "private company outside legacy quasi-loan/credit scope"
                if is_legacy
                else "private company outside ss. 501-503"
            )
            statutory_section = f"{statutory_section} ({scope_note})"
        if not compliant:
            civil_consequence = str(
                cfg["civil_consequence_legacy"] if is_legacy else cfg["civil_consequence_current"]
            )
            criminal_offence = bool(
                cfg["criminal_offence_legacy"] if is_legacy else cfg["criminal_offence_current"]
            )
            if is_legacy:
                warnings.append(
                    "Legacy Cap. 32 regime (< 2014-03-03): unauthorized transaction exceeding 5% "
                    "net-assets/share-capital ceiling attracts civil and criminal consequences."
                )
            else:
                warnings.append(
                    "Cap. 622 s. 505 threshold exceeded without prescribed member approval (s. 496): "
                    "transaction is voidable under s. 513 (civil consequences only; no criminal offence)."
                )

    elif mode == "home_loan_or_lease_s509_s510":
        cfg = facts["home_loan_or_lease_s509_s510"]
        company_type = req_enum(arguments, "company_type", COMPANY_TYPES, default="specified")
        exception_type = req_enum(arguments, "exception_type", EXCEPTION_TYPES)
        tx_amount = _req_bounded_int(arguments, "transaction_amount_cents", max_val=MAX_AMOUNT_CENTS)
        existing_cents = _req_bounded_int(arguments, "existing_relevant_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        has_fs = req_bool(arguments, "has_relevant_financial_statements", default=True)
        if has_fs:
            net_assets = _req_bounded_int(arguments, "net_assets_cents", max_val=MAX_AMOUNT_CENTS)
            called_up = _req_bounded_int(arguments, "called_up_share_capital_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        else:
            net_assets = _req_bounded_int(arguments, "net_assets_cents", max_val=MAX_AMOUNT_CENTS, default=0)
            called_up = _req_bounded_int(arguments, "called_up_share_capital_cents", max_val=MAX_AMOUNT_CENTS)
        if is_legacy and exception_type == "home_loan_s509":
            property_value = _req_bounded_int(arguments, "property_value_cents", max_val=MAX_AMOUNT_CENTS)
        else:
            property_value = _req_bounded_int(arguments, "property_value_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        prior_approval = req_bool(arguments, "prior_member_approval", default=False)

        reference_base_cents = net_assets if has_fs else called_up
        aggregate_amount_cents = tx_amount + existing_cents
        denom = int(cfg["denominator_bps"])

        if is_legacy:
            threshold_bps = int(cfg["legacy_net_assets_cap_bps"])
            threshold_pct = int(cfg["legacy_net_assets_cap_pct"])
            statutory_section = str(
                cfg["home_loan_section_legacy"]
                if exception_type == "home_loan_s509"
                else cfg["leasing_section_legacy"]
            )
            if exception_type == "home_loan_s509":
                prop_bps = int(cfg["legacy_home_loan_property_value_cap_bps"])
                property_value_cap_applies = True
                property_value_cap_cents = (property_value * prop_bps) // denom
                within_property_value_cap = aggregate_amount_cents * denom <= property_value * prop_bps
            else:
                property_value_cap_applies = False
                property_value_cap_cents = 0
                within_property_value_cap = True
        else:
            threshold_bps = int(cfg["current_net_assets_cap_bps"])
            threshold_pct = int(cfg["current_net_assets_cap_pct"])
            statutory_section = str(
                cfg["home_loan_section_current"]
                if exception_type == "home_loan_s509"
                else cfg["leasing_section_current"]
            )
            # Cap. 622 s. 509 removed the legacy Cap. 32 80% property-value cap.
            property_value_cap_applies = bool(cfg["current_home_loan_property_value_cap_applies"])
            property_value_cap_cents = 0
            within_property_value_cap = True

        max_exempt_cents = (reference_base_cents * threshold_bps) // denom
        within_exposure_cap = aggregate_amount_cents * denom <= reference_base_cents * threshold_bps
        within_exemption = within_exposure_cap and within_property_value_cap
        # For private companies, s. 510 leasing (a credit transaction) is outside s. 500 anyway.
        prohibited_without_exception = (company_type == "specified") or (exception_type == "home_loan_s509")
        member_approval_required = prohibited_without_exception and not within_exemption
        compliant = (not member_approval_required) or prior_approval
        if not prohibited_without_exception:
            scope_note = (
                "private company outside legacy credit scope"
                if is_legacy
                else "private company outside s. 503"
            )
            statutory_section = f"{statutory_section} ({scope_note})"
        if not compliant:
            civil_consequence = str(
                cfg["civil_consequence_legacy"] if is_legacy else cfg["civil_consequence_current"]
            )
            criminal_offence = bool(
                cfg["criminal_offence_legacy"] if is_legacy else cfg["criminal_offence_current"]
            )
            if is_legacy:
                warnings.append(
                    "Legacy Cap. 32 s. 157HA (< 2014-03-03): fails 5% net-assets cap or 80% "
                    "home-loan property-value cap without approval; civil and criminal risk."
                )
            else:
                warnings.append(
                    "Cap. 622 s. 509/s. 510: total exposure (s. 498) exceeds 10% of net assets / "
                    "called-up share capital without prescribed approval; voidable under s. 513."
                )

    elif mode == "loss_of_office_s521_s525":
        cfg = facts["loss_of_office_s521_s525"]
        tx_amount = _req_bounded_int(arguments, "transaction_amount_cents", max_val=MAX_AMOUNT_CENTS)
        existing_cents = _req_bounded_int(arguments, "existing_relevant_cents", max_val=MAX_AMOUNT_CENTS, default=0)
        prior_approval = req_bool(arguments, "prior_member_approval", default=False)

        statutory_section = str(cfg["sections"])
        aggregate_amount_cents = tx_amount + existing_cents
        max_exempt_cents = int(cfg["small_payment_exemption_cents"])
        within_exemption = aggregate_amount_cents <= max_exempt_cents
        member_approval_required = not within_exemption
        compliant = within_exemption or prior_approval
        if not compliant:
            civil_consequence = str(cfg["civil_consequence"])
            criminal_offence = bool(cfg["criminal_offence"])
            warnings.append(
                "Cap. 622 s. 521/s. 525: aggregate loss-of-office payment exceeds HK$100,000 "
                "without prescribed approval (s. 518); held on trust and directors liable to "
                "indemnify under s. 527."
            )

    else:
        cfg = facts["service_contract_s534_s535"]
        guaranteed_months = _req_bounded_int(arguments, "guaranteed_term_months", max_val=MAX_TERM_MONTHS)
        is_further = req_bool(arguments, "is_further_contract", default=False)
        pursuant_right = req_bool(arguments, "pursuant_to_existing_right", default=False)
        if is_further and not pursuant_right:
            months_before_expiry = _req_bounded_int(arguments, "months_before_expiry", max_val=MAX_TERM_MONTHS)
        else:
            months_before_expiry = _req_bounded_int(arguments, "months_before_expiry", max_val=MAX_TERM_MONTHS, default=0)
        prior_approval = req_bool(arguments, "prior_member_approval", default=False)

        statutory_section = str(cfg["sections"])
        early_threshold = int(cfg["early_renewal_threshold_months"])
        if is_further and (not pursuant_right) and (months_before_expiry > early_threshold):
            existing_unexpired = _req_bounded_int(arguments, "existing_unexpired_months", max_val=MAX_TERM_MONTHS)
        else:
            existing_unexpired = _req_bounded_int(arguments, "existing_unexpired_months", max_val=MAX_TERM_MONTHS, default=0)
        early_renewal_aggregation_applied = (
            is_further and (not pursuant_right) and (months_before_expiry > early_threshold)
        )
        effective_guaranteed_months = guaranteed_months + (
            existing_unexpired if early_renewal_aggregation_applied else 0
        )
        max_exempt_months = int(cfg["max_guaranteed_term_months"])
        within_exemption = effective_guaranteed_months <= max_exempt_months
        member_approval_required = not within_exemption
        compliant = within_exemption or prior_approval
        if not compliant:
            civil_consequence = str(cfg["civil_consequence"])
            criminal_offence = bool(cfg["criminal_offence"])
            warnings.append(
                "Cap. 622 s. 534/s. 535: effective guaranteed term exceeds 36 months without "
                "prescribed approval (s. 532); excess term is void and contract is terminable "
                "by the company on reasonable notice."
            )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "regime": regime,
        "transaction_date": tx_date.isoformat(),
        "company_type": company_type,
        "transaction_kind": transaction_kind,
        "recipient_kind": recipient_kind,
        "exception_type": exception_type,
        "statutory_section": statutory_section,
        "prohibited_without_exception": prohibited_without_exception,
        "reference_base_cents": reference_base_cents,
        "aggregate_amount_cents": aggregate_amount_cents,
        "threshold_bps": threshold_bps,
        "threshold_pct": threshold_pct,
        "max_exempt_cents": max_exempt_cents,
        "property_value_cap_applies": property_value_cap_applies,
        "property_value_cap_cents": property_value_cap_cents,
        "within_property_value_cap": within_property_value_cap,
        "early_renewal_aggregation_applied": early_renewal_aggregation_applied,
        "effective_guaranteed_months": effective_guaranteed_months,
        "max_exempt_months": max_exempt_months,
        "within_exemption": within_exemption,
        "member_approval_required": member_approval_required,
        "compliant": compliant,
        "civil_consequence": civil_consequence,
        "criminal_offence": criminal_offence,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if warnings:
        res["stale_weight_warning"] = " | ".join(warnings)
    return res


HANDLERS = {
    "hk_cap622_directors_loans_fair_dealing_eval": handle_hk_cap622_directors_loans_fair_dealing_eval
}
