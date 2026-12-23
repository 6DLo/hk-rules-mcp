"""Cap. 652 Construction Industry Security of Payment Ordinance plugin (?packs=statutes)."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp import mcp_server
from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap652_cispo_payment_security.json"
RULE_ID = "hk_statutes.cap652.cispo_payment_security"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_subcontract_cascade_invariance",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_response_deadline_le_30d_and_payment_deadline",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_pay_when_paid_void_under_insolvency",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_no_response_bars_setoff",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_working_day_clock_accounting",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_working_day_extension_monotone",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_private_existing_residential_excluded_public_unaffected",
    "HKRules.Rules.Cap652.CispoPaymentSecurity.cispo_suspension_requires_dual_notice",
)
STATUTORY_CUTOFFS = {"cap652_cispo_commencement": "2025-08-28"}

COMMENCEMENT_DATE = dt.date(2025, 8, 28)
MIN_SUPPORTED_YEAR = 1900
MAX_SUPPORTED_YEAR = 2100
MAX_AMOUNT_CENTS = 10**15
MAX_CONTRACT_DAYS = 365
MAX_EXTENSION_WORKING_DAYS = 180

MAIN_CONTRACT_CATEGORIES = (
    "construction_works",
    "supply_related_goods_or_services",
)
OWNER_TYPES = (
    "public_or_sch3_specified",
    "private_sector",
)
SITE_WORK_EXCLUSIONS = (
    "none",
    "existing_residential_unit",
    "common_parts_existing_residential",
    "minor_non_residential_no_ba_approval",
)

_ALLOWED_KEYS = frozenset(
    {
        "main_contract_date",
        "main_contract_category",
        "main_contract_value_cents",
        "is_subcontract",
        "subcontract_value_cents",
        "owner_type",
        "site_work_exclusion",
        "is_employment_contract",
        "is_non_value_referenced_consideration",
        "has_conditional_payment_clause",
        "upstream_party_insolvent",
        "payment_claim_date",
        "contract_payment_days",
        "contract_response_days",
        "payment_response_served",
        "payment_response_date",
        "adjudication_notice_date",
        "agreed_extension_working_days",
        "adjudication_determination_date",
        "suspension_notice_date",
        "suspension_notice_to_paying_party",
        "suspension_notice_to_site_owner",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap652_cispo_eval",
        "description": (
            "Cap. 652 CISPO evaluator (eff. 2025-08-28): main-contract cascade, s.9 exclusions, "
            "s.17 void pay-when-paid, and payment/adjudication/suspension clocks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "main_contract_date": {
                    "type": "string",
                    "description": "Main contract entry date in YYYY-MM-DD (commencement 2025-08-28).",
                },
                "main_contract_category": {
                    "type": "string",
                    "enum": list(MAIN_CONTRACT_CATEGORIES),
                    "description": "Main contract scope: construction_works or supply_related_goods_or_services.",
                },
                "main_contract_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Total main contract value in HK cents (thresholds: HK$5M works, HK$500k supply).",
                },
                "is_subcontract": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if evaluating a subcontract at any tier beneath the main contract.",
                },
                "subcontract_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Subcontract value in HK cents (never affects Cap. 652 cascade coverage).",
                },
                "owner_type": {
                    "type": "string",
                    "enum": list(OWNER_TYPES),
                    "default": "public_or_sch3_specified",
                    "description": "Owner category: public_or_sch3_specified or private_sector.",
                },
                "site_work_exclusion": {
                    "type": "string",
                    "enum": list(SITE_WORK_EXCLUSIONS),
                    "default": "none",
                    "description": "s.9 existing-building category (applies only to private_sector owners).",
                },
                "is_employment_contract": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the contract is an employment contract (excluded under s.9).",
                },
                "is_non_value_referenced_consideration": {
                    "type": "boolean",
                    "default": False,
                    "description": "True for non-value-referenced consideration (e.g. BOT revenue concession).",
                },
                "has_conditional_payment_clause": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if contract contains a pay-when-paid or pay-if-paid clause.",
                },
                "upstream_party_insolvent": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if an upper-tier party is insolvent or bankrupt.",
                },
                "payment_claim_date": {
                    "type": "string",
                    "description": "Payment claim service date in YYYY-MM-DD format.",
                },
                "contract_payment_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_CONTRACT_DAYS,
                    "default": 60,
                    "description": "Contractual progress payment days (capped at 60 under s.19).",
                },
                "contract_response_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_CONTRACT_DAYS,
                    "default": 30,
                    "description": "Contractual payment response days (capped at min(payment, 30) under s.20).",
                },
                "payment_response_served": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if the paying party served a payment response.",
                },
                "payment_response_date": {
                    "type": "string",
                    "description": "Optional payment response service date in YYYY-MM-DD format.",
                },
                "adjudication_notice_date": {
                    "type": "string",
                    "description": "Optional adjudication notice date in YYYY-MM-DD (defaults to initiation deadline).",
                },
                "agreed_extension_working_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_EXTENSION_WORKING_DAYS,
                    "default": 0,
                    "description": "Mutually agreed s.42 extension to the 55-working-day determination period.",
                },
                "adjudication_determination_date": {
                    "type": "string",
                    "description": "Optional determination date in YYYY-MM-DD (defaults to determination deadline).",
                },
                "suspension_notice_date": {
                    "type": "string",
                    "description": "Optional suspension notice date in YYYY-MM-DD (defaults to payment deadline).",
                },
                "suspension_notice_to_paying_party": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if written suspension notice was served on the paying party.",
                },
                "suspension_notice_to_site_owner": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if written suspension notice was served on the site owner.",
                },
            },
            "required": [
                "main_contract_date",
                "main_contract_category",
                "main_contract_value_cents",
                "payment_claim_date",
            ],
            "additionalProperties": False,
        },
    }
]


def _check_date_range(d: dt.date, field_name: str) -> dt.date:
    if not isinstance(d, dt.date) or isinstance(d, dt.datetime):
        raise ValueError(f"{field_name} must be a valid date.")
    if d.year < MIN_SUPPORTED_YEAR or d.year > MAX_SUPPORTED_YEAR:
        raise ValueError(
            f"{field_name} year must be in {MIN_SUPPORTED_YEAR}..{MAX_SUPPORTED_YEAR}."
        )
    return d


def _advance_working_days(
    start: dt.date,
    working_days: int,
    holidays: frozenset[str] | set[str],
    years_checked: list[int],
) -> tuple[dt.date, list[str]]:
    if start.year not in years_checked:
        years_checked.append(start.year)
    skipped: list[str] = []
    counted = 0
    d = start
    while counted < working_days:
        d = d + dt.timedelta(days=1)
        if d.year not in years_checked:
            years_checked.append(d.year)
        d_iso = d.isoformat()
        if d.weekday() < 5 and d_iso not in holidays:
            counted += 1
        else:
            skipped.append(d_iso)
    return d, skipped


def _check_bounded_int(val: Any, field_name: str, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < min_val or val > max_val:
        raise ValueError(f"{field_name} must be an integer in {min_val}..{max_val}.")
    return val


def eval_cap652_cispo(
    *,
    main_contract_date: dt.date,
    main_contract_category: str,
    main_contract_value_cents: int,
    payment_claim_date: dt.date,
    is_subcontract: bool = False,
    subcontract_value_cents: int = 0,
    owner_type: str = "public_or_sch3_specified",
    site_work_exclusion: str = "none",
    is_employment_contract: bool = False,
    is_non_value_referenced_consideration: bool = False,
    has_conditional_payment_clause: bool = False,
    upstream_party_insolvent: bool = False,
    contract_payment_days: int = 60,
    contract_response_days: int = 30,
    payment_response_served: bool = True,
    payment_response_date: dt.date | None = None,
    adjudication_notice_date: dt.date | None = None,
    agreed_extension_working_days: int = 0,
    adjudication_determination_date: dt.date | None = None,
    suspension_notice_date: dt.date | None = None,
    suspension_notice_to_paying_party: bool = True,
    suspension_notice_to_site_owner: bool = True,
) -> dict[str, Any]:
    main_contract_date = _check_date_range(main_contract_date, "main_contract_date")
    payment_claim_date = _check_date_range(payment_claim_date, "payment_claim_date")
    if main_contract_category not in MAIN_CONTRACT_CATEGORIES:
        raise ValueError(f"Unsupported main_contract_category: {main_contract_category!r}")
    if owner_type not in OWNER_TYPES:
        raise ValueError(f"Unsupported owner_type: {owner_type!r}")
    if site_work_exclusion not in SITE_WORK_EXCLUSIONS:
        raise ValueError(f"Unsupported site_work_exclusion: {site_work_exclusion!r}")
    for bname, bval in (
        ("is_subcontract", is_subcontract),
        ("is_employment_contract", is_employment_contract),
        ("is_non_value_referenced_consideration", is_non_value_referenced_consideration),
        ("has_conditional_payment_clause", has_conditional_payment_clause),
        ("upstream_party_insolvent", upstream_party_insolvent),
        ("payment_response_served", payment_response_served),
        ("suspension_notice_to_paying_party", suspension_notice_to_paying_party),
        ("suspension_notice_to_site_owner", suspension_notice_to_site_owner),
    ):
        if not isinstance(bval, bool):
            raise ValueError(f"{bname} must be a boolean.")

    main_contract_value_cents = _check_bounded_int(
        main_contract_value_cents, "main_contract_value_cents", 0, MAX_AMOUNT_CENTS
    )
    subcontract_value_cents = _check_bounded_int(
        subcontract_value_cents, "subcontract_value_cents", 0, MAX_AMOUNT_CENTS
    )
    contract_payment_days = _check_bounded_int(
        contract_payment_days, "contract_payment_days", 1, MAX_CONTRACT_DAYS
    )
    contract_response_days = _check_bounded_int(
        contract_response_days, "contract_response_days", 1, MAX_CONTRACT_DAYS
    )
    agreed_extension_working_days = _check_bounded_int(
        agreed_extension_working_days,
        "agreed_extension_working_days",
        0,
        MAX_EXTENSION_WORKING_DAYS,
    )

    if payment_response_date is not None:
        payment_response_date = _check_date_range(payment_response_date, "payment_response_date")
        if payment_response_date < payment_claim_date:
            raise ValueError("payment_response_date cannot precede payment_claim_date.")
    if adjudication_notice_date is not None:
        adjudication_notice_date = _check_date_range(
            adjudication_notice_date, "adjudication_notice_date"
        )
    if adjudication_determination_date is not None:
        adjudication_determination_date = _check_date_range(
            adjudication_determination_date, "adjudication_determination_date"
        )
    if suspension_notice_date is not None:
        suspension_notice_date = _check_date_range(suspension_notice_date, "suspension_notice_date")

    facts = load_fact_json(FACT_FILE)
    works_threshold = int(facts["main_contract_works_threshold_cents"])
    supply_threshold = int(facts["main_contract_supply_threshold_cents"])
    max_pay_days = int(facts["progress_payment_max_calendar_days"])
    max_resp_days = int(facts["payment_response_max_calendar_days"])
    adj_init_days = int(facts["adjudication_initiation_calendar_days"])
    anb_wd = int(facts["anb_appointment_working_days"])
    base_det_wd = int(facts["adjudication_determination_working_days"])
    adj_pay_days = int(facts["adjudicated_amount_payment_calendar_days"])
    set_aside_days = int(facts["set_aside_application_calendar_days"])
    susp_wd = int(facts["suspension_notice_min_working_days"])

    threshold = (
        works_threshold if main_contract_category == "construction_works" else supply_threshold
    )
    meets_threshold = main_contract_value_cents >= threshold

    exclusion_reasons: list[str] = []
    if main_contract_date < COMMENCEMENT_DATE:
        exclusion_reasons.append("pre_commencement_main_contract")
    if not meets_threshold:
        exclusion_reasons.append("main_contract_below_threshold")
    if is_employment_contract:
        exclusion_reasons.append("employment_contract_exclusion")
    if is_non_value_referenced_consideration:
        exclusion_reasons.append("non_value_referenced_consideration_exclusion")
    if owner_type == "private_sector" and site_work_exclusion != "none":
        exclusion_reasons.append("private_sector_existing_building_exclusion")

    cap652_applies = len(exclusion_reasons) == 0
    cascade_covered = is_subcontract and cap652_applies
    cond_void = cap652_applies and has_conditional_payment_clause
    cond_enf = has_conditional_payment_clause and not cap652_applies

    payment_deadline_days = min(contract_payment_days, max_pay_days)
    payment_deadline_date = payment_claim_date + dt.timedelta(days=payment_deadline_days)
    payment_response_deadline_days = min(
        contract_response_days, payment_deadline_days, max_resp_days
    )
    payment_response_deadline_date = payment_claim_date + dt.timedelta(
        days=payment_response_deadline_days
    )

    if not payment_response_served:
        payment_response_timely = False
    elif payment_response_date is not None:
        payment_response_timely = payment_response_date <= payment_response_deadline_date
    else:
        payment_response_timely = True

    setoff_permitted = True if not cap652_applies else payment_response_timely

    adj_init_deadline = payment_deadline_date + dt.timedelta(days=adj_init_days)
    adj_anchor = adjudication_notice_date if adjudication_notice_date is not None else adj_init_deadline

    holidays = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    years_checked: list[int] = [payment_claim_date.year]

    anb_deadline, anb_skipped = _advance_working_days(adj_anchor, anb_wd, holidays, years_checked)
    det_work_days = base_det_wd + agreed_extension_working_days
    det_deadline, det_skipped = _advance_working_days(
        anb_deadline, det_work_days, holidays, years_checked
    )

    det_anchor = (
        adjudication_determination_date
        if adjudication_determination_date is not None
        else det_deadline
    )
    adj_pay_deadline = det_anchor + dt.timedelta(days=adj_pay_days)
    set_aside_deadline = det_anchor + dt.timedelta(days=set_aside_days)

    susp_anchor = (
        suspension_notice_date if suspension_notice_date is not None else payment_deadline_date
    )
    susp_notice_valid = (
        cap652_applies and suspension_notice_to_paying_party and suspension_notice_to_site_owner
    )
    susp_date, susp_skipped = _advance_working_days(susp_anchor, susp_wd, holidays, years_checked)

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "main_contract_date": main_contract_date.isoformat(),
        "main_contract_category": main_contract_category,
        "main_contract_value_cents": main_contract_value_cents,
        "is_subcontract": is_subcontract,
        "subcontract_value_cents": subcontract_value_cents,
        "owner_type": owner_type,
        "site_work_exclusion": site_work_exclusion,
        "is_employment_contract": is_employment_contract,
        "is_non_value_referenced_consideration": is_non_value_referenced_consideration,
        "has_conditional_payment_clause": has_conditional_payment_clause,
        "upstream_party_insolvent": upstream_party_insolvent,
        "payment_claim_date": payment_claim_date.isoformat(),
        "contract_payment_days": contract_payment_days,
        "contract_response_days": contract_response_days,
        "payment_response_served": payment_response_served,
        "payment_response_date": (
            payment_response_date.isoformat() if payment_response_date is not None else None
        ),
        "adjudication_notice_date": (
            adjudication_notice_date.isoformat() if adjudication_notice_date is not None else None
        ),
        "agreed_extension_working_days": agreed_extension_working_days,
        "adjudication_determination_date": (
            adjudication_determination_date.isoformat()
            if adjudication_determination_date is not None
            else None
        ),
        "suspension_notice_date": (
            suspension_notice_date.isoformat() if suspension_notice_date is not None else None
        ),
        "suspension_notice_to_paying_party": suspension_notice_to_paying_party,
        "suspension_notice_to_site_owner": suspension_notice_to_site_owner,
        "main_contract_threshold_cents": threshold,
        "meets_main_contract_threshold": meets_threshold,
        "cascade_covered": cascade_covered,
        "exclusion_reasons": exclusion_reasons,
        "cap652_applies": cap652_applies,
        "conditional_payment_clause_void": cond_void,
        "conditional_payment_clause_enforceable": cond_enf,
        "payment_deadline_days": payment_deadline_days,
        "payment_deadline_date": payment_deadline_date.isoformat(),
        "payment_response_deadline_days": payment_response_deadline_days,
        "payment_response_deadline_date": payment_response_deadline_date.isoformat(),
        "payment_response_timely": payment_response_timely,
        "setoff_permitted_in_adjudication": setoff_permitted,
        "adjudication_initiation_calendar_days": adj_init_days,
        "adjudication_initiation_deadline_date": adj_init_deadline.isoformat(),
        "adjudication_anchor_date": adj_anchor.isoformat(),
        "anb_appointment_working_days": anb_wd,
        "anb_appointment_deadline_date": anb_deadline.isoformat(),
        "anb_skipped_non_working_days": anb_skipped,
        "adjudication_determination_working_days": det_work_days,
        "adjudication_determination_deadline_date": det_deadline.isoformat(),
        "determination_skipped_non_working_days": det_skipped,
        "adjudication_determination_anchor_date": det_anchor.isoformat(),
        "adjudicated_amount_payment_calendar_days": adj_pay_days,
        "adjudicated_amount_payment_deadline_date": adj_pay_deadline.isoformat(),
        "set_aside_application_calendar_days": set_aside_days,
        "set_aside_application_deadline_date": set_aside_deadline.isoformat(),
        "suspension_notice_anchor_date": susp_anchor.isoformat(),
        "suspension_notice_min_working_days": susp_wd,
        "suspension_notice_valid": susp_notice_valid,
        "earliest_suspension_date": susp_date.isoformat(),
        "suspension_skipped_non_working_days": susp_skipped,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [
            fact_pin_for(FACT_FILE),
            fact_pin_for("facts/hk_public_holidays.json"),
        ],
    }
    mcp_server._apply_holiday_coverage_guard(res, tuple(years_checked), coverage_years)
    return res


def handle_hk_cap652_cispo_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    main_contract_date = req_iso_date(arguments.get("main_contract_date"), "main_contract_date")
    main_contract_category = req_enum(
        arguments, "main_contract_category", MAIN_CONTRACT_CATEGORIES
    )
    main_contract_value_cents = req_int(
        arguments, "main_contract_value_cents", min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    is_subcontract = req_bool(arguments, "is_subcontract", default=False)
    subcontract_value_cents = req_int(
        arguments,
        "subcontract_value_cents",
        default=0,
        min_val=0,
        max_val=MAX_AMOUNT_CENTS,
    )
    owner_type = req_enum(
        arguments, "owner_type", OWNER_TYPES, default="public_or_sch3_specified"
    )
    site_work_exclusion = req_enum(
        arguments, "site_work_exclusion", SITE_WORK_EXCLUSIONS, default="none"
    )
    is_employment_contract = req_bool(arguments, "is_employment_contract", default=False)
    is_non_value_referenced_consideration = req_bool(
        arguments, "is_non_value_referenced_consideration", default=False
    )
    has_conditional_payment_clause = req_bool(
        arguments, "has_conditional_payment_clause", default=False
    )
    upstream_party_insolvent = req_bool(arguments, "upstream_party_insolvent", default=False)
    payment_claim_date = req_iso_date(arguments.get("payment_claim_date"), "payment_claim_date")
    contract_payment_days = req_int(
        arguments,
        "contract_payment_days",
        default=60,
        min_val=1,
        max_val=MAX_CONTRACT_DAYS,
    )
    contract_response_days = req_int(
        arguments,
        "contract_response_days",
        default=30,
        min_val=1,
        max_val=MAX_CONTRACT_DAYS,
    )
    payment_response_served = req_bool(arguments, "payment_response_served", default=True)
    payment_response_date = (
        req_iso_date(arguments.get("payment_response_date"), "payment_response_date")
        if "payment_response_date" in arguments
        else None
    )
    adjudication_notice_date = (
        req_iso_date(arguments.get("adjudication_notice_date"), "adjudication_notice_date")
        if "adjudication_notice_date" in arguments
        else None
    )
    agreed_extension_working_days = req_int(
        arguments,
        "agreed_extension_working_days",
        default=0,
        min_val=0,
        max_val=MAX_EXTENSION_WORKING_DAYS,
    )
    adjudication_determination_date = (
        req_iso_date(
            arguments.get("adjudication_determination_date"), "adjudication_determination_date"
        )
        if "adjudication_determination_date" in arguments
        else None
    )
    suspension_notice_date = (
        req_iso_date(arguments.get("suspension_notice_date"), "suspension_notice_date")
        if "suspension_notice_date" in arguments
        else None
    )
    suspension_notice_to_paying_party = req_bool(
        arguments, "suspension_notice_to_paying_party", default=True
    )
    suspension_notice_to_site_owner = req_bool(
        arguments, "suspension_notice_to_site_owner", default=True
    )

    return eval_cap652_cispo(
        main_contract_date=main_contract_date,
        main_contract_category=main_contract_category,
        main_contract_value_cents=main_contract_value_cents,
        is_subcontract=is_subcontract,
        subcontract_value_cents=subcontract_value_cents,
        owner_type=owner_type,
        site_work_exclusion=site_work_exclusion,
        is_employment_contract=is_employment_contract,
        is_non_value_referenced_consideration=is_non_value_referenced_consideration,
        has_conditional_payment_clause=has_conditional_payment_clause,
        upstream_party_insolvent=upstream_party_insolvent,
        payment_claim_date=payment_claim_date,
        contract_payment_days=contract_payment_days,
        contract_response_days=contract_response_days,
        payment_response_served=payment_response_served,
        payment_response_date=payment_response_date,
        adjudication_notice_date=adjudication_notice_date,
        agreed_extension_working_days=agreed_extension_working_days,
        adjudication_determination_date=adjudication_determination_date,
        suspension_notice_date=suspension_notice_date,
        suspension_notice_to_paying_party=suspension_notice_to_paying_party,
        suspension_notice_to_site_owner=suspension_notice_to_site_owner,
    )


HANDLERS = {"hk_cap652_cispo_eval": handle_hk_cap652_cispo_eval}
