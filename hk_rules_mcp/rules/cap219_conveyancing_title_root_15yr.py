"""Clean-room HK Conveyancing and Property Ordinance (Cap. 219) title root, deed formalities & execution presumptions evaluator."""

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
FACT_FILE = "facts/cap219_conveyancing_title_root_15yr.json"
RULE_ID = "cap219.conveyancing_title_root_15yr"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_regime_routing",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_young_gov_lease_requires_lease_root",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s13_good_root_requires_unbroken_chain",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s3_writing_and_part_performance",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s4_short_lease_carveout_exact",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s4_deed_monotone",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s23a_2_conclusive_overrides_contrary_proof",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_s23_rebuttable_fails_on_contrary_proof",
    "HKRules.Rules.Cap219.ConveyancingTitleRoot15yr.cap219_overall_compliant_decomposition",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap219_commencement": "1984-11-01",
    "cap219_s13_15yr_amendment": "1988-06-03",
    "cap219_s23a_commencement": "2003-05-09",
}

ROOT_DOC_TYPES: tuple[str, ...] = (
    "government_lease",
    "assignment",
    "mortgage_by_assignment",
    "legal_charge",
    "confirmatory_assignment",
    "assent",
    "other",
)

DISPOSITION_KINDS: tuple[str, ...] = (
    "assignment_legal_estate",
    "lease",
    "assent_pr",
    "insolvency_disclaimer",
    "surrender_operation_of_law",
    "receipt_no_seal",
    "vesting_order",
    "operation_of_law",
)

_INTERMEDIATE_ROOT_TYPES = frozenset(("government_lease", "assignment", "mortgage_by_assignment", "legal_charge"))
_OTHER_S4_2_EXEMPT_KINDS = frozenset(
    (
        "assent_pr",
        "insolvency_disclaimer",
        "surrender_operation_of_law",
        "receipt_no_seal",
        "vesting_order",
        "operation_of_law",
    )
)

MAX_LEASE_MONTHS = 12_000
MAX_PREMIUM_CENTS = 10**15
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "contract_date": {
        "type": "string",
        "format": "date",
        "description": "Contract date in YYYY-MM-DD (on or after Cap. 219 commencement 1984-11-01 up to 2100-12-31).",
    },
    "government_lease_date": {
        "type": "string",
        "format": "date",
        "description": "Government lease (Crown lease) or Conditions of Grant date in YYYY-MM-DD (<= contract_date).",
    },
    "root_doc_date": {
        "type": "string",
        "format": "date",
        "description": "Proposed root-of-title instrument date in YYYY-MM-DD (between government_lease_date and contract_date).",
    },
    "root_doc_type": {
        "type": "string",
        "enum": list(ROOT_DOC_TYPES),
        "description": "Type of proposed root instrument under Cap. 219 s. 13(1).",
    },
    "root_deals_with_whole_estate": {
        "type": "boolean",
        "description": "True if the proposed root instrument deals with the whole estate and interest in the land.",
    },
    "chain_unbroken": {
        "type": "boolean",
        "description": "True if title chain from root instrument to contract_date is unbroken.",
    },
    "contract_in_writing": {
        "type": "boolean",
        "description": "True if the contract or a memorandum/note is in writing (Cap. 219 s. 3(1)).",
    },
    "contract_signed_by_party_charged": {
        "type": "boolean",
        "description": "True if signed by the party to be charged or a lawfully authorized person (s. 3(1)).",
    },
    "part_performance_or_court_sale": {
        "type": "boolean",
        "description": "True if equitable part performance or sale by the court applies (s. 3(2)).",
    },
    "disposition_kind": {
        "type": "string",
        "enum": list(DISPOSITION_KINDS),
        "description": (
            "Category of legal estate disposition under Cap. 219 s. 4(1)-(2). 'lease' models creation/grant "
            "of a lease taking effect in possession under s. 4(2)(d)/s. 6(2); s. 23A presumptions apply only "
            "to 'assignment_legal_estate' pursuant to a sale contract."
        ),
    },
    "instrument_executed_by_deed": {
        "type": "boolean",
        "description": "True if the disposition instrument is executed as a deed (s. 4(1), ss. 19-22).",
    },
    "lease_term_months": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_LEASE_MONTHS,
        "description": "Lease term in integer months (>= 1 for lease; 0 for non-lease dispositions).",
    },
    "lease_in_possession": {
        "type": "boolean",
        "description": "True if the lease takes effect in possession (s. 4(2)(d)).",
    },
    "lease_at_best_rent": {
        "type": "boolean",
        "description": "True if the lease is at the best rent reasonably obtainable (s. 4(2)(d)).",
    },
    "lease_premium_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_PREMIUM_CENTS,
        "description": "Upfront lease premium in integer HK cents (0 = without a premium, required for s. 4(2)(d)).",
    },
    "execution_doc_date": {
        "type": "string",
        "format": "date",
        "description": "Execution date of the deed inspected under Cap. 219 ss. 23/23A in YYYY-MM-DD (<= contract_date).",
    },
    "executed_by_corporation": {
        "type": "boolean",
        "description": "True if the deed was executed by a corporation aggregate (triggers s. 23A).",
    },
    "appears_duly_executed": {
        "type": "boolean",
        "description": "True if the instrument appears on its face to be duly executed (s. 23).",
    },
    "attested_by_potential_officers": {
        "type": "boolean",
        "description": "True if attested by signatories who could be authorized under articles (s. 23A(1)).",
    },
    "contrary_proof_exists": {
        "type": "boolean",
        "description": "True if affirmative evidence rebutting due execution exists (rebuts s. 23/23A(1), not s. 23A(2)).",
    },
}

_REQUIRED_KEYS: tuple[str, ...] = tuple(_PROPERTIES.keys())
_ALLOWED_KEYS = frozenset(_PROPERTIES)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap219_title_root_eval",
        "description": (
            "Evaluates Hong Kong Conveyancing and Property Ordinance (Cap. 219) s. 13 proof of title "
            "(25-year regime from 1984-11-01; 15-year good root of title from 1988-06-03), "
            "s. 3 written land-contract enforceability, s. 3(2) part-performance saving, "
            "s. 6(2) parol short-lease saving, non-contract s. 4(2) dispositions not requiring s. 3(1) writing, "
            "s. 4(1) deed requirement vs s. 4(2)(d) <=36-month lease and other s. 4(2) carve-outs, "
            "and ss. 23/23A (eff. 2003-05-09; s. 23A(3) sale-contract scope, assignment_legal_estate only) "
            "rebuttable and 15-year conclusive execution presumptions."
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
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"{key} must be between {MIN_YEAR}-01-01 and {MAX_YEAR}-12-31.")
    return parsed


def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    if month == 2:
        return 29 if _is_leap_year(year) else 28
    raise ValueError(f"Invalid month: {month}")


def _subtract_years(d: dt.date, years: int) -> dt.date:
    target_year = d.year - years
    target_day = min(d.day, _days_in_month(target_year, d.month))
    return dt.date(target_year, d.month, target_day)


def _to_day_num(d: dt.date) -> int:
    y = d.year - (1 if d.month <= 2 else 0)
    era = y // 400
    yoe = y - era * 400
    mp = d.month + (9 if d.month <= 2 else -3)
    doy = (153 * mp + 2) // 5 + d.day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146_097 + doe


def handle_hk_cap219_title_root_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Input must be a JSON object.")
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")
    missing = [k for k in _REQUIRED_KEYS if k not in arguments]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")

    contract_date = _strict_date(arguments, "contract_date")
    gov_lease_date = _strict_date(arguments, "government_lease_date")
    root_doc_date = _strict_date(arguments, "root_doc_date")
    exec_doc_date = _strict_date(arguments, "execution_doc_date")

    root_doc_type = req_enum(arguments, "root_doc_type", ROOT_DOC_TYPES)
    root_deals_whole = req_bool(arguments, "root_deals_with_whole_estate", default=False)
    chain_unbroken = req_bool(arguments, "chain_unbroken", default=False)

    contract_in_writing = req_bool(arguments, "contract_in_writing", default=False)
    contract_signed = req_bool(arguments, "contract_signed_by_party_charged", default=False)
    part_perf_or_court = req_bool(arguments, "part_performance_or_court_sale", default=False)

    disposition_kind = req_enum(arguments, "disposition_kind", DISPOSITION_KINDS)
    executed_by_deed = req_bool(arguments, "instrument_executed_by_deed", default=False)
    lease_term_months = req_int(arguments, "lease_term_months", min_val=0, max_val=MAX_LEASE_MONTHS)
    lease_in_possession = req_bool(arguments, "lease_in_possession", default=False)
    lease_at_best_rent = req_bool(arguments, "lease_at_best_rent", default=False)
    lease_premium_cents = req_int(arguments, "lease_premium_cents", min_val=0, max_val=MAX_PREMIUM_CENTS)

    executed_by_corp = req_bool(arguments, "executed_by_corporation", default=False)
    appears_duly_executed = req_bool(arguments, "appears_duly_executed", default=False)
    attested_by_officers = req_bool(arguments, "attested_by_potential_officers", default=False)
    contrary_proof = req_bool(arguments, "contrary_proof_exists", default=False)

    facts = load_fact_json(FACT_FILE)
    cpo_start = dt.date.fromisoformat(facts["cpo_commencement_date"])
    s13_15yr_date = dt.date.fromisoformat(facts["s13_15yr_amendment_date"])
    s23a_start = dt.date.fromisoformat(facts["s23a_commencement_date"])

    if contract_date < cpo_start:
        raise ValueError(f"contract_date must be on or after Cap. 219 commencement ({cpo_start.isoformat()}).")
    if gov_lease_date > contract_date:
        raise ValueError("government_lease_date cannot be after contract_date.")
    if root_doc_date < gov_lease_date:
        raise ValueError("root_doc_date cannot be before government_lease_date.")
    if root_doc_date > contract_date:
        raise ValueError("root_doc_date cannot be after contract_date.")
    if exec_doc_date < gov_lease_date:
        raise ValueError("execution_doc_date cannot be before government_lease_date.")
    if exec_doc_date > contract_date:
        raise ValueError("execution_doc_date cannot be after contract_date.")
    if root_doc_type == "government_lease" and root_doc_date != gov_lease_date:
        raise ValueError("root_doc_date must equal government_lease_date when root_doc_type is government_lease.")
    if disposition_kind == "lease" and lease_term_months < 1:
        raise ValueError("lease_term_months must be >= 1 when disposition_kind is lease.")
    if disposition_kind != "lease" and (
        lease_term_months != 0 or lease_in_possession or lease_at_best_rent or lease_premium_cents != 0
    ):
        raise ValueError(
            "Lease-specific fields must be 0/false for non-lease dispositions."
        )

    # Section 13 proof of title & good root of title
    if contract_date >= s13_15yr_date:
        s13_required_years = facts["s13_current_proof_years"]
        s13_regime = "cap219_s13_15yr"
    else:
        s13_required_years = facts["s13_initial_proof_years"]
        s13_regime = "cap219_s13_25yr"

    s13_cutoff_date = _subtract_years(contract_date, s13_required_years)
    gov_lease_younger = gov_lease_date > s13_cutoff_date

    if gov_lease_younger:
        root_type_valid = root_doc_type == "government_lease"
        root_meets_age = (root_doc_type == "government_lease") and (root_doc_date == gov_lease_date)
        days_short_s13 = 0
    else:
        root_type_valid = root_doc_type in _INTERMEDIATE_ROOT_TYPES
        root_meets_age = root_doc_date <= s13_cutoff_date
        days_short_s13 = 0 if root_meets_age else (_to_day_num(root_doc_date) - _to_day_num(s13_cutoff_date))

    root_whole_satisfied = True if root_doc_type == "government_lease" else root_deals_whole
    s13_satisfied = root_meets_age and root_type_valid and root_whole_satisfied and chain_unbroken

    # Section 4 deed requirement vs s. 4(2)(d) short-lease & other s. 4(2) carve-outs
    max_short_lease_months = facts["s4_2d_short_lease_max_months"]
    max_premium_cents = facts["s4_2d_max_premium_cents"]
    s4_2d_lease_exempt = (
        disposition_kind == "lease"
        and lease_term_months <= max_short_lease_months
        and lease_in_possession
        and lease_at_best_rent
        and lease_premium_cents <= max_premium_cents
    )
    s4_other_exempt = disposition_kind in _OTHER_S4_2_EXEMPT_KINDS
    s4_deed_exempt = s4_2d_lease_exempt or s4_other_exempt
    s4_deed_required = not s4_deed_exempt
    s4_satisfied = s4_deed_exempt or executed_by_deed
    if s4_2d_lease_exempt:
        s4_basis = "s4_2d_short_lease_exempt"
    elif s4_other_exempt:
        s4_basis = "s4_2_statutory_exempt"
    elif executed_by_deed:
        s4_basis = "s4_1_deed_executed"
    else:
        s4_basis = "s4_1_deed_missing"

    # Section 3 written contract requirement, s. 3(2) saving, s. 6(2) parol short lease & non-contract s. 4(2) dispositions
    s3_writing_satisfied = contract_in_writing and contract_signed
    s3_enforceable = s3_writing_satisfied or part_perf_or_court or s4_2d_lease_exempt or s4_other_exempt
    if s3_writing_satisfied:
        s3_basis = "s3_1_signed_writing"
    elif part_perf_or_court:
        s3_basis = "s3_2_part_performance_or_court_sale"
    elif s4_2d_lease_exempt:
        s3_basis = "s6_2_parol_short_lease"
    elif s4_other_exempt:
        s3_basis = "s3_1_not_applicable_non_contract_disposition"
    else:
        s3_basis = "unenforceable_no_writing"

    # Sections 23 & 23A execution and capacity presumptions (s. 23A(3) limits s. 23A(1)-(2) to deeds produced pursuant to a contract for the sale of land)
    s23a_in_force = contract_date >= s23a_start
    s23a_eligible_disposition = disposition_kind == "assignment_legal_estate"
    s23a_years = facts["s23a_2_conclusive_years"]
    s23a_cutoff_date = _subtract_years(contract_date, s23a_years)
    exec_meets_15yr = exec_doc_date <= s23a_cutoff_date
    exec_pre_2003 = exec_doc_date < s23a_start

    s23a_2_conclusive = s23a_in_force and s23a_eligible_disposition and executed_by_corp and exec_meets_15yr
    s23a_1_rebuttable = (
        s23a_in_force
        and s23a_eligible_disposition
        and executed_by_corp
        and exec_pre_2003
        and attested_by_officers
        and (not contrary_proof)
    )
    s23_general = appears_duly_executed and (not contrary_proof)
    execution_presumed_valid = s23a_2_conclusive or s23a_1_rebuttable or s23_general

    if s23a_2_conclusive:
        exec_basis = "s23a_2_conclusive_15yr_corporate"
    elif s23a_1_rebuttable:
        exec_basis = "s23a_1_rebuttable_pre_2003_corporate"
    elif s23_general:
        exec_basis = "s23_general_rebuttable"
    elif contrary_proof and (
        appears_duly_executed
        or (
            s23a_in_force
            and s23a_eligible_disposition
            and executed_by_corp
            and exec_pre_2003
            and attested_by_officers
        )
    ):
        exec_basis = "rebutted_by_contrary_proof"
    else:
        exec_basis = "no_statutory_presumption"

    overall_compliant = s13_satisfied and s3_enforceable and s4_satisfied and execution_presumed_valid

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "contract_date": contract_date.isoformat(),
        "s13_regime": s13_regime,
        "s13_required_years": s13_required_years,
        "s13_cutoff_date": s13_cutoff_date.isoformat(),
        "gov_lease_younger_than_period": gov_lease_younger,
        "root_type_valid": root_type_valid,
        "root_meets_age_requirement": root_meets_age,
        "root_whole_estate_satisfied": root_whole_satisfied,
        "days_short_of_s13_cutoff": days_short_s13,
        "s13_good_root_satisfied": s13_satisfied,
        "s3_writing_satisfied": s3_writing_satisfied,
        "s3_enforceable": s3_enforceable,
        "s3_basis": s3_basis,
        "s4_2d_lease_exempt": s4_2d_lease_exempt,
        "s4_other_exempt": s4_other_exempt,
        "s4_deed_exempt": s4_deed_exempt,
        "s4_deed_required": s4_deed_required,
        "s4_formalities_satisfied": s4_satisfied,
        "s4_basis": s4_basis,
        "s23a_in_force": s23a_in_force,
        "s23a_cutoff_date": s23a_cutoff_date.isoformat(),
        "exec_doc_meets_15yr_age": exec_meets_15yr,
        "s23a_2_conclusive_presumption": s23a_2_conclusive,
        "s23a_1_rebuttable_presumption": s23a_1_rebuttable,
        "s23_general_presumption": s23_general,
        "execution_presumed_valid": execution_presumed_valid,
        "execution_presumption_basis": exec_basis,
        "overall_compliant": overall_compliant,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {"hk_cap219_title_root_eval": handle_hk_cap219_title_root_eval}
