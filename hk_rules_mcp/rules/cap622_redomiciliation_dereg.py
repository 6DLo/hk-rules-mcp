"""Cap. 622 Part 17A inward company re-domiciliation and s. 750 deregistration gates (Pure Python Tier 2)."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap622_redomiciliation_eval"
RULE_ID = "cap622.redomiciliation_dereg"
FACT_FILE = "facts/cap622_redomiciliation_dereg.json"
VERIFICATION_TIER = "tier2_boundary_swept"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_part17a_redomiciliation": "2025-05-23",
}

MODES = ("inward_redomiciliation", "s750_deregistration")

COMPANY_TYPES = (
    "private_limited_by_shares",
    "public_limited_by_shares",
    "private_unlimited_with_share_capital",
    "public_unlimited_with_share_capital",
    "limited_by_guarantee",
    "unlimited_without_share_capital",
)

MIN_DATE = "1900-01-01"
MAX_DATE = "2099-12-31"
MAX_CENTS = 10**16
MAX_HEADCOUNT = 10_000_000
MAX_SOLVENCY_MONTHS = 120
MAX_DORMANCY_MONTHS = 1200

_DAY = {"type": "string", "format": "date"}
_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}

_FIELDS: dict[str, dict[str, Any]] = {
    "inward_redomiciliation": {
        "application_date": {
            **_DAY,
            "description": "Re-domiciliation application date (YYYY-MM-DD). Part 17A commenced on 2025-05-23.",
        },
        "company_type": {
            "type": "string",
            "enum": list(COMPANY_TYPES),
            "description": "Non-HK body corporate structure mapped to Cap. 622 company types.",
        },
        "first_financial_year_completed": {
            "type": "boolean",
            "description": "True if the applicant's first financial year end since incorporation has passed.",
        },
        "solvency_horizon_months": {
            "type": "integer",
            "minimum": 0,
            "maximum": MAX_SOLVENCY_MONTHS,
            "description": "Number of months from application date covered by solvency confirmation (minimum 12).",
        },
        "director_solvency_certificate_signed": {
            "type": "boolean",
            "description": "True if the required director solvency certificate has been signed.",
        },
        "origin_law_permits_outward": {
            "type": "boolean",
            "description": "True if the original jurisdiction permits outward re-domiciliation and requirements are met (defaults to true).",
        },
        "member_approval_required": {
            "type": "boolean",
            "description": (
                "True when the 75% (7500 bps) default member resolution threshold applies because origin law "
                "or constitution does not prescribe another approval process (defaults to true)."
            ),
        },
        "member_resolution_bps": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10_000,
            "description": "Member votes in favour in basis points (7500 = 75.00%; defaults to 0).",
        },
        "not_in_liquidation_or_winding_up": {
            "type": "boolean",
            "description": "True if the company is not in liquidation, winding up, or receivership (defaults to true).",
        },
        "good_faith_no_creditor_fraud": {
            "type": "boolean",
            "description": "True if the application is made in good faith and not intended to defraud creditors (defaults to true).",
        },
        "redomiciliation_date": {
            **_DAY,
            "description": "Optional date the HK certificate of re-domiciliation was issued (>= 2025-05-23, >= application_date).",
        },
        "original_domicile_deregistered_date": {
            **_DAY,
            "description": "Optional date deregistration evidence in the original domicile was completed (>= redomiciliation_date).",
        },
        "registrar_extension_granted": {
            "type": "boolean",
            "description": "True if the Registrar granted an extension beyond 120 days for original-domicile deregistration evidence (defaults to false).",
        },
        "hk_asset_cents": {
            **_CENTS,
            "description": "Optional HK asset value in integer cents. Ignored for eligibility (HK has no economic-substance floor).",
        },
        "hk_revenue_cents": {
            **_CENTS,
            "description": "Optional HK revenue in integer cents. Ignored for eligibility (HK has no economic-substance floor).",
        },
        "hk_headcount": {
            "type": "integer",
            "minimum": 0,
            "maximum": MAX_HEADCOUNT,
            "description": "Optional HK headcount. Ignored for eligibility (HK has no economic-substance floor).",
        },
    },
    "s750_deregistration": {
        "company_type": {
            "type": "string",
            "enum": list(COMPANY_TYPES),
            "description": "HK company type applying for voluntary deregistration under Cap. 622 s. 750.",
        },
        "unanimous_member_consent": {
            "type": "boolean",
            "description": "True if all members agree to the deregistration.",
        },
        "never_commenced_business": {
            "type": "boolean",
            "description": "True if the company never commenced business or operation.",
        },
        "months_since_last_operation": {
            "type": "integer",
            "minimum": 0,
            "maximum": MAX_DORMANCY_MONTHS,
            "description": "Whole completed months without operation or business before application (minimum 3 unless never commenced).",
        },
        "no_outstanding_liabilities": {
            "type": "boolean",
            "description": "True if the company has no outstanding liabilities.",
        },
        "not_party_to_legal_proceedings": {
            "type": "boolean",
            "description": "True if the company is not a party to any legal proceedings.",
        },
        "no_hk_immovable_property": {
            "type": "boolean",
            "description": "True if the company's assets do not consist of any immovable property in Hong Kong.",
        },
        "ird_notice_of_no_objection": {
            "type": "boolean",
            "description": "True if the Commissioner of Inland Revenue has issued a Notice of No Objection.",
        },
        "is_holding_company": {
            "type": "boolean",
            "description": "True if the company is a holding company (requires no_subsidiary_hk_immovable_property).",
        },
        "no_subsidiary_hk_immovable_property": {
            "type": "boolean",
            "description": "Required when is_holding_company is true: true if no subsidiary holds HK immovable property.",
        },
        "is_s749_excluded_entity": {
            "type": "boolean",
            "description": "True if excluded under s. 749(2) (e.g. bank, insurer, SFC licensed corporation; defaults to false).",
        },
        "nno_issue_date": {
            **_DAY,
            "description": "Optional issue date of the IRD Notice of No Objection (Form NDR1 due within 3 months).",
        },
        "application_date": {
            **_DAY,
            "description": "Optional Form NDR1 delivery date to test against the 3-month NNO validity window.",
        },
    },
}

_REQUIRED: dict[str, tuple[str, ...]] = {
    "inward_redomiciliation": (
        "application_date",
        "company_type",
        "first_financial_year_completed",
        "solvency_horizon_months",
        "director_solvency_certificate_signed",
    ),
    "s750_deregistration": (
        "company_type",
        "unanimous_member_consent",
        "never_commenced_business",
        "months_since_last_operation",
        "no_outstanding_liabilities",
        "not_party_to_legal_proceedings",
        "no_hk_immovable_property",
        "ird_notice_of_no_objection",
    ),
}

_ALL_PROPERTY_SCHEMAS: dict[str, Any] = {}
for _mode_fields in _FIELDS.values():
    for _key, _schema in _mode_fields.items():
        if _key not in _ALL_PROPERTY_SCHEMAS:
            _ALL_PROPERTY_SCHEMAS[_key] = _schema
_ALL_PROPERTY_SCHEMAS["application_date"] = {
    **_DAY,
    "description": (
        "ISO date (YYYY-MM-DD). Required for inward_redomiciliation (Part 17A effective 2025-05-23); "
        "optional Form NDR1 delivery date for s750_deregistration."
    ),
}
_ALL_PROPERTY_SCHEMAS["company_type"] = {
    "type": "string",
    "enum": list(COMPANY_TYPES),
    "description": "Company type under Cap. 622 (share-capital types for Part 17A; private or guarantee for s. 750).",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) Part 17A inward company re-domiciliation "
            "(effective 2025-05-23: eligible share-capital company types, first financial year completed, "
            "12-month solvency confirmation & director certificate, 75% / 7500 bps member resolution where "
            "required, zero economic-substance floor, and exact 120-day original-domicile deregistration "
            "deadline) and Cap. 622 s. 750 voluntary deregistration gates (unanimous consent, 3-month "
            "dormancy, no liabilities/litigation/HK immovable property, IRD Notice of No Objection & 3-month "
            "Form NDR1 filing window). Pure integer arithmetic (0 floats)."
        ),
        "inputSchema": {
            "type": "object",
            # Omit "default" on mode-specific fields so clients do not send inapplicable fields.
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "inward_redomiciliation requires "
                        + ", ".join(_REQUIRED["inward_redomiciliation"])
                        + ". s750_deregistration requires "
                        + ", ".join(_REQUIRED["s750_deregistration"])
                        + ". Fields belonging only to the other mode are rejected."
                    ),
                },
                **_ALL_PROPERTY_SCHEMAS,
            },
            "required": ["mode"],
            "additionalProperties": False,
        },
    }
]


def _date(raw: Any, field: str) -> date:
    day = req_iso_date(raw, field)
    iso = day.isoformat()
    if not MIN_DATE <= iso <= MAX_DATE:
        raise ValueError(f"{field} must be between {MIN_DATE} and {MAX_DATE}.")
    return day


def _add_months(day: date, months: int) -> date:
    """Same day-of-month `months` later, clamped to the target month's last calendar day."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def _eval_inward_redomiciliation(args: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    rules = facts["part_17a_inward_redomiciliation"]
    cutoff_iso = rules["effective_date"]
    cutoff_date = date.fromisoformat(cutoff_iso)

    app_date = _date(args.get("application_date"), "application_date")
    company_type = req_enum(args, "company_type", COMPANY_TYPES)
    first_fy_done = req_bool(args, "first_financial_year_completed", default=False)
    solvency_months = req_int(args, "solvency_horizon_months", min_val=0, max_val=MAX_SOLVENCY_MONTHS)
    director_cert = req_bool(args, "director_solvency_certificate_signed", default=False)
    origin_permits = req_bool(args, "origin_law_permits_outward", default=True)
    member_req = req_bool(args, "member_approval_required", default=True)
    member_bps = req_int(args, "member_resolution_bps", default=0, min_val=0, max_val=10_000)
    not_in_liq = req_bool(args, "not_in_liquidation_or_winding_up", default=True)
    good_faith = req_bool(args, "good_faith_no_creditor_fraud", default=True)
    extension_granted = req_bool(args, "registrar_extension_granted", default=False)

    hk_asset_cents = req_int(args, "hk_asset_cents", default=0, min_val=0, max_val=MAX_CENTS)
    hk_revenue_cents = req_int(args, "hk_revenue_cents", default=0, min_val=0, max_val=MAX_CENTS)
    hk_headcount = req_int(args, "hk_headcount", default=0, min_val=0, max_val=MAX_HEADCOUNT)

    redom_date: date | None = None
    dereg_date: date | None = None
    if "redomiciliation_date" in args:
        redom_date = _date(args.get("redomiciliation_date"), "redomiciliation_date")
        if redom_date < cutoff_date:
            raise ValueError(f"redomiciliation_date cannot precede Part 17A effective date {cutoff_iso}.")
        if redom_date < app_date:
            raise ValueError("redomiciliation_date cannot precede application_date.")
    if "original_domicile_deregistered_date" in args:
        if redom_date is None:
            raise ValueError("original_domicile_deregistered_date requires redomiciliation_date.")
        dereg_date = _date(args.get("original_domicile_deregistered_date"), "original_domicile_deregistered_date")
        if dereg_date < redom_date:
            raise ValueError("original_domicile_deregistered_date cannot precede redomiciliation_date.")

    eligible_types = set(rules["eligible_company_types"])
    min_solvency_months = rules["solvency_horizon_months"]
    min_member_bps = rules["member_resolution_min_bps"]
    deadline_days = rules["deregistration_deadline_days"]

    in_force = app_date >= cutoff_date
    regime_applied = "post_2025_05_23_part_17a" if in_force else "pre_2025_05_23_unavailable"

    blockers: list[str] = []
    if not in_force:
        blockers.append("regime_not_yet_in_force")
    if company_type not in eligible_types:
        blockers.append("ineligible_company_type")
    if not first_fy_done:
        blockers.append("first_financial_year_not_completed")
    if solvency_months < min_solvency_months:
        blockers.append("solvency_horizon_below_12_months")
    if not director_cert:
        blockers.append("missing_director_solvency_certificate")
    if not origin_permits:
        blockers.append("origin_law_disallows_outward_redomiciliation")
    if member_req and member_bps < min_member_bps:
        blockers.append("member_resolution_below_7500_bps")
    if not not_in_liq:
        blockers.append("company_in_liquidation_or_winding_up")
    if not good_faith:
        blockers.append("good_faith_or_creditor_fraud_gate_failed")

    eligible = len(blockers) == 0

    deadline_date_iso: str | None = None
    days_elapsed: int | None = None
    within_deadline: bool | None = None
    days_past_deadline: int | None = None
    days_remaining_or_margin: int | None = None
    if redom_date is not None:
        deadline_dt = redom_date + timedelta(days=deadline_days)
        deadline_date_iso = deadline_dt.isoformat()
        if dereg_date is not None:
            days_elapsed = (dereg_date - redom_date).days
            within_deadline = days_elapsed <= deadline_days
            days_past_deadline = max(0, days_elapsed - deadline_days)
            days_remaining_or_margin = max(0, deadline_days - days_elapsed)
            if not within_deadline and not extension_granted:
                blockers.append("deregistration_deadline_exceeded")

    deadline_ok = within_deadline is not False
    overall_compliant = eligible and (deadline_ok or (within_deadline is False and extension_granted))

    notes: list[str] = [
        (
            "Hong Kong deliberately omitted any economic-substance asset, revenue, or headcount floor "
            "under Cap. 622 Part 17A (economic_substance_test_applies: false)."
        )
    ]
    if not in_force:
        notes.append(
            f"Part 17A inward re-domiciliation commenced on {cutoff_iso}; "
            f"no statutory inward re-domiciliation route was available on {app_date.isoformat()}."
        )
    if company_type not in eligible_types:
        notes.append(
            f"Company type '{company_type}' is ineligible; only the 4 share-capital company types "
            "(private/public limited by shares, private/public unlimited with share capital) qualify."
        )
    if not member_req:
        notes.append(
            "The default 75% (7500 bps) member resolution threshold was marked not required; "
            "confirm origin-jurisdiction and constitutional approval rules were satisfied."
        )
    if redom_date is not None and dereg_date is None:
        notes.append(
            f"Original-domicile deregistration evidence must be filed by {deadline_date_iso} "
            f"({deadline_days} days after {redom_date.isoformat()}) unless extended by the Registrar."
        )
    if within_deadline is False and extension_granted:
        notes.append(
            "Original-domicile deregistration exceeded the 120-day statutory deadline, "
            "but registrar_extension_granted is true."
        )
    if hk_asset_cents > 0 or hk_revenue_cents > 0 or hk_headcount > 0:
        notes.append(
            "Supplied HK asset/revenue/headcount figures were recorded for audit context only "
            "and did not affect eligibility."
        )

    return {
        "rule_id": RULE_ID,
        "mode": "inward_redomiciliation",
        "regime_applied": regime_applied,
        "statutory_basis": "Cap. 622 Part 17A (Companies (Amendment) (No. 2) Ordinance 2025)",
        "part_17a_effective_date": cutoff_iso,
        "regime_in_force": in_force,
        "application_date": app_date.isoformat(),
        "company_type": company_type,
        "company_type_eligible": company_type in eligible_types,
        "first_financial_year_completed": first_fy_done,
        "solvency_horizon_months": solvency_months,
        "solvency_horizon_required_months": min_solvency_months,
        "solvency_horizon_met": solvency_months >= min_solvency_months,
        "director_solvency_certificate_signed": director_cert,
        "origin_law_permits_outward": origin_permits,
        "member_approval_required": member_req,
        "member_resolution_bps": member_bps,
        "member_resolution_required_bps": min_member_bps if member_req else 0,
        "member_resolution_met": (not member_req) or (member_bps >= min_member_bps),
        "not_in_liquidation_or_winding_up": not_in_liq,
        "good_faith_no_creditor_fraud": good_faith,
        "economic_substance_test_applies": False,
        "economic_substance_asset_floor_cents": rules["economic_substance_asset_floor_cents"],
        "economic_substance_revenue_floor_cents": rules["economic_substance_revenue_floor_cents"],
        "economic_substance_headcount_floor": rules["economic_substance_headcount_floor"],
        "hk_asset_cents_supplied": hk_asset_cents,
        "hk_revenue_cents_supplied": hk_revenue_cents,
        "hk_headcount_supplied": hk_headcount,
        "redomiciliation_date": redom_date.isoformat() if redom_date else None,
        "deregistration_deadline_days": deadline_days,
        "deregistration_deadline_date": deadline_date_iso,
        "original_domicile_deregistered_date": dereg_date.isoformat() if dereg_date else None,
        "days_to_original_deregistration": days_elapsed,
        "within_120_day_statutory_deadline": within_deadline,
        "deregistration_deadline_compliant": within_deadline,
        "days_past_deadline": days_past_deadline,
        "days_margin_before_deadline": days_remaining_or_margin,
        "registrar_extension_granted": extension_granted,
        "eligible": eligible,
        "overall_compliant": overall_compliant,
        "blocking_reasons": blockers,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": [],
        "notes": notes,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_s750_deregistration(args: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    rules = facts["s750_deregistration"]
    eligible_types = set(rules["eligible_company_types"])
    min_dormancy_months = rules["min_dormancy_months"]
    nno_window_months = rules["nno_filing_window_months"]

    company_type = req_enum(args, "company_type", COMPANY_TYPES)
    unanimous_consent = req_bool(args, "unanimous_member_consent", default=False)
    never_commenced = req_bool(args, "never_commenced_business", default=False)
    dormancy_months = req_int(args, "months_since_last_operation", min_val=0, max_val=MAX_DORMANCY_MONTHS)
    no_liabilities = req_bool(args, "no_outstanding_liabilities", default=False)
    not_in_litigation = req_bool(args, "not_party_to_legal_proceedings", default=False)
    no_hk_property = req_bool(args, "no_hk_immovable_property", default=False)
    ird_nno = req_bool(args, "ird_notice_of_no_objection", default=False)
    is_holding = req_bool(args, "is_holding_company", default=False)
    is_s749_excluded = req_bool(args, "is_s749_excluded_entity", default=False)

    if is_holding and "no_subsidiary_hk_immovable_property" not in args:
        raise ValueError("no_subsidiary_hk_immovable_property is required when is_holding_company is true.")
    no_sub_hk_property = req_bool(args, "no_subsidiary_hk_immovable_property", default=True)

    nno_issue_date: date | None = None
    app_date: date | None = None
    if "nno_issue_date" in args:
        if not ird_nno:
            raise ValueError("nno_issue_date requires ird_notice_of_no_objection: true.")
        nno_issue_date = _date(args.get("nno_issue_date"), "nno_issue_date")
    if "application_date" in args:
        app_date = _date(args.get("application_date"), "application_date")
        if nno_issue_date is not None and app_date < nno_issue_date:
            raise ValueError("application_date cannot precede nno_issue_date.")

    nno_expiry_iso: str | None = None
    nno_within_window: bool | None = None
    if nno_issue_date is not None:
        expiry_dt = _add_months(nno_issue_date, nno_window_months)
        nno_expiry_iso = expiry_dt.isoformat()
        if app_date is not None:
            nno_within_window = app_date <= expiry_dt

    dormancy_met = never_commenced or (dormancy_months >= min_dormancy_months)
    sub_property_met = (not is_holding) or no_sub_hk_property

    blockers: list[str] = []
    if company_type not in eligible_types:
        blockers.append("ineligible_company_type_for_s750")
    if is_s749_excluded:
        blockers.append("s749_excluded_entity")
    if not unanimous_consent:
        blockers.append("missing_unanimous_member_consent")
    if not dormancy_met:
        blockers.append("dormancy_below_3_months")
    if not no_liabilities:
        blockers.append("outstanding_liabilities_present")
    if not not_in_litigation:
        blockers.append("party_to_legal_proceedings")
    if not no_hk_property:
        blockers.append("owns_hk_immovable_property")
    if not sub_property_met:
        blockers.append("subsidiary_owns_hk_immovable_property")
    if not ird_nno:
        blockers.append("missing_ird_notice_of_no_objection")
    if nno_within_window is False:
        blockers.append("nno_filing_window_expired")

    eligible = len(blockers) == 0

    notes: list[str] = [
        (
            "Under Cap. 622 s. 750, voluntary deregistration applies only to private companies "
            "and companies limited by guarantee (excluding s. 749(2) regulated entities)."
        )
    ]
    if nno_expiry_iso is not None and app_date is None:
        notes.append(
            f"Form NDR1 should be delivered to the Companies Registry by {nno_expiry_iso} "
            f"({nno_window_months} months from NNO issue date; Companies Registry administrative practice "
            "requires a fresh NNO after expiry, rather than a Cap. 622 s. 750 statutory bar)."
        )
    elif nno_issue_date is not None:
        notes.append(
            f"The {nno_window_months}-month NNO filing window for Form NDR1 reflects Companies Registry "
            "administrative practice (a fresh NNO is required after expiry) rather than a Cap. 622 s. 750 statutory bar."
        )

    return {
        "rule_id": RULE_ID,
        "mode": "s750_deregistration",
        "regime_applied": "cap622_s750_deregistration",
        "statutory_basis": "Cap. 622 ss. 749-750",
        "company_type": company_type,
        "company_type_eligible": company_type in eligible_types,
        "is_s749_excluded_entity": is_s749_excluded,
        "unanimous_member_consent": unanimous_consent,
        "never_commenced_business": never_commenced,
        "months_since_last_operation": dormancy_months,
        "dormancy_required_months": min_dormancy_months,
        "dormancy_gate_met": dormancy_met,
        "no_outstanding_liabilities": no_liabilities,
        "not_party_to_legal_proceedings": not_in_litigation,
        "no_hk_immovable_property": no_hk_property,
        "is_holding_company": is_holding,
        "no_subsidiary_hk_immovable_property": no_sub_hk_property if is_holding else None,
        "ird_notice_of_no_objection": ird_nno,
        "nno_issue_date": nno_issue_date.isoformat() if nno_issue_date else None,
        "nno_filing_window_months": nno_window_months,
        "nno_expiry_date": nno_expiry_iso,
        "application_date": app_date.isoformat() if app_date else None,
        "nno_filing_within_3_months": nno_within_window,
        "eligible": eligible,
        "overall_compliant": eligible,
        "blocking_reasons": blockers,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": [],
        "notes": notes,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_cap622_redomiciliation_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - {"mode", *_FIELDS[mode]}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing required fields for {mode}: {', '.join(missing)}.")
    facts = load_fact_json(FACT_FILE)
    res = (
        _eval_inward_redomiciliation(arguments, facts)
        if mode == "inward_redomiciliation"
        else _eval_s750_deregistration(arguments, facts)
    )
    return {"ok": True, **res}


HANDLERS = {TOOL: handle_hk_cap622_redomiciliation_eval}
