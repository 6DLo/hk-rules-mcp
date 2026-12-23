"""Standard ImmD fees for one applicant and dependants sharing the same terms (Cap. 115A)."""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/immd_specified_scheme_fees_2025.json"
RULE_ID = "immd.cap115a.specified_scheme_fees"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.specified_scheme_application_iff_made_from_commencement",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.specified_scheme_fee_is_1300_iff_the_period_is_long",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.fixed_period_is_used_as_stated_and_decides_the_fee",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.relevant_period_follows_schedule_2_part_1",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.six_month_line_matches_180_days_from_every_start_date",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.flat_fee_follows_the_payment_date",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.unsuccessful_application_pays_only_the_application_fee",
    "HKRules.Rules.ImmD.SpecifiedSchemeFees.total_is_the_same_fees_for_each_applicant",
)
STATUTORY_CUTOFFS = {
    "immd_other_visa_fee_230": "2019-03-25",
    "immd_specified_scheme_fees": "2025-02-26",
    "immd_other_visa_fee_330": "2025-09-08",
}
SCHEMES = ("ttps", "gep", "asmtp", "qmas", "iang", "assg", "new_cies", "cies", "techtas", "vpas", "other")
ENTRY_TYPES = ("ordinary_visa", "single_entry_permit")
CIES_EXCEPTIONS = ("cies_unconditional_stay", "cies_visit_visa")
TYPES = ENTRY_TYPES + ("extension", "change_conditions", "change_and_extend") + CIES_EXCEPTIONS
OUTCOMES = ("approved", "refused", "withdrawn", "cancelled")
UNITS = ("days", "weeks", "months")
MAX_INPUT = 10**15  # Match the server's integer input limit.
MAX_DEPENDANTS = 100  # Input guard, not a statutory limit. Keeps totals exact in JSON clients.
TIME_PATTERN = r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"
PERIOD_FIELDS = frozenset({"fixed_period", "fixed_unit", "last_stay_date", "original_last_stay_date"})

_PROPERTIES = {
    "scheme": {
        "type": "string", "enum": list(SCHEMES),
        "description": "Admission scheme. Use other for non-specified routes such as foreign domestic helpers.",
    },
    "application_type": {
        "type": "string", "enum": list(TYPES),
        "description": "Use extension only for a pure extension, change_conditions for an unchanged limit, "
                       "or change_and_extend for both. The two cies_ exceptions apply to either CIES.",
    },
    "submission_date": {
        "type": "string", "format": "date",
        "description": "Hong Kong submission date, YYYY-MM-DD, from 2019-03-25.",
    },
    "submission_time_hkt": {
        "type": "string", "pattern": TIME_PATTERN,
        "description": "Hong Kong local time HH:MM (24-hour clock). Required on 2025-02-26.",
    },
    "outcome": {"type": "string", "enum": list(OUTCOMES)},
    "dependants": {
        "type": "integer", "minimum": 0, "maximum": MAX_DEPENDANTS, "default": 0,
        "description": "Additional applicants with the same submission, outcome, payment date and relevant period. "
                       "Calculate different cases separately. Use zero for one applicant, including a joining dependant.",
    },
    "payment_date": {
        "type": "string", "format": "date",
        "description": "Issuance fee payment date (YYYY-MM-DD). Required for flat fees and payment-based periods. "
                       "Optional for fixed periods and pure extensions. Omit unless approved.",
    },
    "fixed_period": {
        "type": "integer", "minimum": 1, "maximum": MAX_INPUT,
        "description": "Approved specified entry only. Use with fixed_unit instead of last_stay_date.",
    },
    "fixed_unit": {"type": "string", "enum": list(UNITS)},
    "last_stay_date": {
        "type": "string", "format": "date",
        "description": "Final day of the approved stay (new expiry if extended). Required for date-based "
                       "specified fees. Omit all period fields for flat fees and unsuccessful applications.",
    },
    "original_last_stay_date": {
        "type": "string", "format": "date",
        "description": "Previous expiry. Required for extension and optional for validating change_and_extend.",
    },
}
_ALLOWED_KEYS = frozenset(_PROPERTIES)
TOOLS = [{
    "name": "hk_immd_scheme_fees_eval",
    "description": "Calculate standard Cap. 115A fees in HK cents for ordinary visas, single-entry permits, "
                   "extensions and changes of stay. For approvals, supply only payment_date as grant information "
                   "for other schemes, CIES exceptions or submissions before 2025-02-26 11:00 HKT. "
                   "Otherwise supply the relevant stay period. Excludes discretionary relief and unrelated fees.",
    "inputSchema": {
        "type": "object",
        "required": ["scheme", "application_type", "submission_date", "outcome"],
        "properties": _PROPERTIES,
        "additionalProperties": False,
    },
}]


def _date(args: dict[str, Any], key: str) -> dt.date:
    value = req_iso_date(args.get(key), key)
    if value.isoformat() != args[key]:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    return value


def _relevant_period(
    args: dict[str, Any], kind: str, submitted: dt.date, paid: dt.date | None,
) -> tuple[str, int, str]:
    """Return the Table 3 calculation basis, quantity and unit, preserving calendar months."""
    if "fixed_period" in args or "fixed_unit" in args:
        if kind not in ENTRY_TYPES or "last_stay_date" in args or "original_last_stay_date" in args:
            raise ValueError("Only an entry grant without stay dates can have a fixed period.")
        length = req_int(args, "fixed_period", min_val=1, max_val=MAX_INPUT)
        unit = req_enum(args, "fixed_unit", UNITS)
        if unit == "weeks":
            return "fixed", length * 7, "days"
        return "fixed", length, unit

    last = _date(args, "last_stay_date")
    if last < submitted or (paid is not None and paid > last):
        raise ValueError("The final stay date cannot precede submission or payment.")

    if kind == "extension" or "original_last_stay_date" in args:
        if kind not in ("extension", "change_and_extend"):
            raise ValueError("original_last_stay_date is only relevant to an extension.")
        original = _date(args, "original_last_stay_date")
        if last <= original:
            raise ValueError("An extension must move the original expiry forward.")
        if kind == "extension":
            return "original_expiry", (last - original).days, "days"

    if paid is None:
        raise ValueError("payment_date is required to count days from payment.")
    # Sch. 2 Pt. 1, para. (c) applies to payment-based periods only.
    return "payment", max(1, (last - paid).days), "days"


def handle_hk_immd_scheme_fees_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = arguments.keys() - _ALLOWED_KEYS
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(sorted(unknown))}")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit unused fields instead of passing null.")

    scheme = req_enum(arguments, "scheme", SCHEMES)
    kind = req_enum(arguments, "application_type", TYPES)
    if kind in CIES_EXCEPTIONS and scheme not in ("cies", "new_cies"):
        raise ValueError("CIES exceptions require cies or new_cies.")
    outcome = req_enum(arguments, "outcome", OUTCOMES)
    count = 1 + req_int(arguments, "dependants", default=0, min_val=0, max_val=MAX_DEPENDANTS)
    facts = load_fact_json(FACT_FILE)
    submitted = _date(arguments, "submission_date")
    day = submitted.isoformat()
    if day < facts["other_fee_start"]:
        raise ValueError(f"Submission dates before {facts['other_fee_start']} are outside this schedule.")
    time = arguments.get("submission_time_hkt")
    if day == facts["commencement_date"] or time is not None:
        if not isinstance(time, str) or not re.fullmatch(TIME_PATTERN, time):
            raise ValueError("Use HH:MM for submission_time_hkt, required on the commencement date.")
    post_cutoff = day > facts["commencement_date"] or (
        day == facts["commencement_date"] and time >= facts["commencement_time_hkt"]
    )
    specified = post_cutoff and scheme in facts["specified_schemes"] and kind not in CIES_EXCEPTIONS
    approved = outcome == "approved"
    if not approved and "payment_date" in arguments:
        raise ValueError("Only an approved application can have an issuance payment.")
    if (not approved or not specified) and PERIOD_FIELDS.intersection(arguments):
        raise ValueError("Stay periods apply only to approved specified scheme applications.")

    paid = _date(arguments, "payment_date") if "payment_date" in arguments else None
    if paid is not None and paid < submitted:
        raise ValueError("Issuance payment cannot precede submission.")

    application = facts["application_fee_cents"] if specified else 0
    issuance = 0
    band = "not_issued"
    period: dict[str, Any] = {}
    uncertain = False
    if approved and specified:
        basis, length, unit = _relevant_period(arguments, kind, submitted, paid)
        period = {"period_basis": basis, "relevant_period_" + unit: length}
        if unit == "months":
            long_stay = length >= facts["long_period_min_months"]
        else:
            long_stay = length > facts["short_period_max_days"]
        band = "long" if long_stay else "short"
        issuance = facts["long_issuance_fee_cents"] if long_stay else facts["short_issuance_fee_cents"]
    elif approved:
        if paid is None:
            raise ValueError("payment_date is required to select the flat issuance fee.")
        revision = facts["other_fee_revision"]
        revised = paid.isoformat() >= revision
        uncertain = revised and day < revision
        band = "flat"
        issuance = facts["revised_other_fee_cents"] if revised else facts["other_fee_cents"]

    receipt = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": "tier1_official_vectors" if uncertain else "tier3_lean4_proved",
        "lean_theorems": [] if uncertain else list(LEAN_THEOREMS),
        "scheme": scheme,
        "application_type": kind,
        "submission_date": day,
        "outcome": outcome,
        "specified_scheme_application": specified,
        "issuance_band": band,
        **period,
        "applicant_count": count,
        "application_fee_per_person_cents": application,
        "issuance_fee_per_person_cents": issuance,
        "total_application_fee_cents": count * application,
        "total_issuance_fee_cents": count * issuance,
        "total_fee_cents": count * (application + issuance),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if time is not None:
        receipt["submission_time_hkt"] = time
    if paid is not None:
        receipt["payment_date"] = paid.isoformat()
    if uncertain:
        receipt["stale_weight_warning"] = (
            "ImmD has not clarified which flat fee applies to earlier applications paid from "
            f"{revision}. This estimate uses the payment date. Confirm the amount with ImmD."
        )
    return receipt


HANDLERS = {"hk_immd_scheme_fees_eval": handle_hk_immd_scheme_fees_eval}
