"""Cap. 645 Mainland Judgments in Civil and Commercial Matters (Reciprocal Enforcement) Ordinance."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap645_mainland_judgment_eval"
RULE_ID = "cap645.mainland_judgments_enforcement"
FACT_FILE = "facts/cap645_mainland_judgments_enforcement.json"
STATUTORY_CUTOFFS = {
    "cap645_reciprocal_enforcement_2024": "2024-01-29",
}

CUTOFF_2024_01_29 = "2024-01-29"
FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
MAX_AMOUNT_CENTS = 100_000_000_000_000
DEFAULT_SETTING_ASIDE_DAYS = 14
MAX_SETTING_ASIDE_DAYS = 365
REGISTRATION_WINDOW_YEARS = 2
TIER3 = "tier3_lean4_proved"

ELIGIBLE_MATTER_CATEGORIES = (
    "general_civil_commercial",
    "ip_tort_or_contract_damages",
)
EXCLUDED_MATTER_CATEGORIES = (
    "matrimonial_family",
    "insolvency_bankruptcy",
    "succession_estate",
    "excluded_ip_validity",
    "excluded_ip_patent_invention_or_utility_model",
    "marine_pollution_maritime_limitation",
    "arbitration_validity_or_setting_aside",
    "mental_incapacity_guardianship",
    "administrative_tax_criminal",
)
MATTER_CATEGORIES = (*ELIGIBLE_MATTER_CATEGORIES, *EXCLUDED_MATTER_CATEGORIES)
RELIEF_TYPES = ("monetary", "non_monetary", "both")

CAP645_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_regime_routes_by_effective_date",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_s5_1j_transitional_routes_to_legacy",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_matrimonial_routes_to_cap639",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_patent_invention_utility_model_excluded",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_ip_tort_damages_not_excluded",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_2024_eligible_without_excl_jur_and_non_monetary",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_legacy_requires_exclusive_jurisdiction_and_monetary",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_add_two_years_feb29_clamps_to_feb28",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_time_barred_iff_after_deadline",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_days_remaining_overdue_exact_and_partition",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_punitive_excluded_unless_eligible_cap645_ip_tort",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_punitive_conservation",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_enforceable_total_exact",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_s21_setting_aside_deadline_eq_add_days",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_s27_stay_blocks_enforcement_when_pending_or_open",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_s27_stay_lifts_after_deadline_when_not_pending",
    "HKRules.Rules.Litigation.MainlandJudgments.cap645_eligible_and_can_enforce_iff",
)

_DAY = {"type": "string", "format": "date"}
_ALLOWED_KEYS = frozenset({
    "judgment_date",
    "default_or_effective_date",
    "application_date",
    "matter_category",
    "relief_type",
    "exclusive_jurisdiction_agreement",
    "exclusive_agreement_date",
    "compensatory_amount_cents",
    "punitive_amount_cents",
    "is_ip_tort_statutory_punitive",
    "notice_served_date",
    "setting_aside_period_days",
    "as_of_date",
    "setting_aside_application_pending",
})

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Cap. 645 Mainland Judgments in Civil and Commercial Matters (Reciprocal Enforcement) "
            "Ordinance evaluator (legacy Cap. 597 pre-2024-01-29 and s. 5(1)(j) pre-2024-01-29 exclusive "
            "choice-of-court agreements). Checks s. 5(1) & s. 7 exclusions (routing matrimonial/family to "
            "Cap. 639; excluding invention/utility-model patent tortious infringement and IP validity; "
            "preserving other specified IP tort/contract damages), s. 10 two-year registration window "
            "(Feb 29 -> Feb 28), s. 18(3) punitive/exemplary damages exception for eligible statutory IP "
            "tort claims, ss. 13/21 setting-aside window (default 14 days), and s. 27 automatic execution "
            "stay. Amounts are in integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "judgment_date": {
                    **_DAY,
                    "description": "Date the Mainland judgment was given (YYYY-MM-DD). >= 2024-01-29 routes to Cap. 645 unless s. 5(1)(j) pre-2024 exclusive agreement applies.",
                },
                "default_or_effective_date": {
                    **_DAY,
                    "description": "Date of default in performance (or effective date if no performance period) starting the s. 10 two-year registration clock.",
                },
                "application_date": {
                    **_DAY,
                    "description": "Date the registration application is filed in Hong Kong Court of First Instance.",
                },
                "matter_category": {
                    "type": "string",
                    "enum": list(MATTER_CATEGORIES),
                    "description": "Subject-matter category tested under Cap. 645 ss. 5(1) & 7. matrimonial_family routes to Cap. 639; excluded_ip_patent_invention_or_utility_model covers s. 5(1)(c)/s. 7 excluded patent tortious infringement; ip_tort_or_contract_damages covers eligible specified IP tort/contract damages.",
                },
                "relief_type": {
                    "type": "string",
                    "enum": list(RELIEF_TYPES),
                    "description": "Relief sought: monetary, non_monetary, or both. Legacy Cap. 597 covers monetary relief only.",
                },
                "exclusive_jurisdiction_agreement": {
                    "type": "boolean",
                    "description": "True if an exclusive Mainland choice-of-court agreement applies (required under legacy Cap. 597).",
                },
                "exclusive_agreement_date": {
                    **_DAY,
                    "description": "Optional date of the exclusive choice-of-court agreement (requires exclusive_jurisdiction_agreement: true). Under Cap. 645 s. 5(1)(j), agreements made before 2024-01-29 route back to legacy Cap. 597 even for post-2024-01-29 judgments.",
                },
                "compensatory_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Compensatory damages / judgment debt in integer HK cents (default 0).",
                },
                "punitive_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Punitive or exemplary damages in integer HK cents (default 0).",
                },
                "is_ip_tort_statutory_punitive": {
                    "type": "boolean",
                    "description": "True if punitive/exemplary damages are statutory IP tort, Art. 6 unfair competition, or trade secret punitive damages eligible under Cap. 645 s. 18(3) (requires eligible ip_tort_or_contract_damages under Cap. 645).",
                },
                "notice_served_date": {
                    **_DAY,
                    "description": "Optional date notice of registration was served on the debtor (ss. 13/21).",
                },
                "setting_aside_period_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SETTING_ASIDE_DAYS,
                    "description": "Optional court-ordered setting-aside window in days (default 14 under s. 21).",
                },
                "as_of_date": {
                    **_DAY,
                    "description": "Optional date on which to check whether the setting-aside window and s. 27 stay remain active (requires notice_served_date).",
                },
                "setting_aside_application_pending": {
                    "type": "boolean",
                    "description": "True if a setting-aside application is currently pending determination (keeps s. 27 stay active).",
                },
            },
            "required": [
                "judgment_date",
                "default_or_effective_date",
                "application_date",
                "matter_category",
                "relief_type",
            ],
            "additionalProperties": False,
        },
    }
]


def _req_bounded_date(raw: Any, field: str) -> date:
    if not isinstance(raw, str) or raw != raw.strip():
        raise ValueError(f"{field} must be a strict YYYY-MM-DD string without surrounding whitespace.")
    day = req_iso_date(raw, field)
    if not (FIRST_DATE <= raw <= LAST_DATE):
        raise ValueError(f"{field} must be between {FIRST_DATE} and {LAST_DATE}.")
    return day


def _add_years(day: date, years: int) -> date:
    target_year = day.year + years
    return date(target_year, day.month, min(day.day, monthrange(target_year, day.month)[1]))


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day is not None else None


def handle_hk_cap645_mainland_judgment_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALLOWED_KEYS
    if extra:
        raise ValueError(f"Unknown arguments: {', '.join(sorted(extra))}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    cutoff_iso = str(facts["effective_date"])
    reg_years = int(facts["registration_window_years"])
    max_amount = int(facts["max_amount_cents"])
    max_sa_days = int(facts["max_setting_aside_period_days"])
    default_sa_days = int(facts["default_setting_aside_period_days"])
    excluded_set = frozenset(str(x) for x in facts["excluded_matter_categories"])

    judgment_date = _req_bounded_date(arguments.get("judgment_date"), "judgment_date")
    default_date = _req_bounded_date(arguments.get("default_or_effective_date"), "default_or_effective_date")
    application_date = _req_bounded_date(arguments.get("application_date"), "application_date")
    matter_category = req_enum(arguments, "matter_category", MATTER_CATEGORIES)
    relief_type = req_enum(arguments, "relief_type", RELIEF_TYPES)
    exclusive_jurisdiction = req_bool(arguments, "exclusive_jurisdiction_agreement", default=False)
    compensatory_cents = req_int(arguments, "compensatory_amount_cents", default=0, min_val=0, max_val=max_amount)
    punitive_cents = req_int(arguments, "punitive_amount_cents", default=0, min_val=0, max_val=max_amount)
    is_ip_tort_punitive = req_bool(arguments, "is_ip_tort_statutory_punitive", default=False)
    sa_period_days = req_int(arguments, "setting_aside_period_days", default=default_sa_days, min_val=1, max_val=max_sa_days)
    sa_pending = req_bool(arguments, "setting_aside_application_pending", default=False)

    exclusive_agreement_date: date | None = (
        _req_bounded_date(arguments["exclusive_agreement_date"], "exclusive_agreement_date")
        if "exclusive_agreement_date" in arguments
        else None
    )
    notice_served_date: date | None = (
        _req_bounded_date(arguments["notice_served_date"], "notice_served_date")
        if "notice_served_date" in arguments
        else None
    )
    as_of_date: date | None = (
        _req_bounded_date(arguments["as_of_date"], "as_of_date")
        if "as_of_date" in arguments
        else None
    )

    if exclusive_agreement_date is not None:
        if not exclusive_jurisdiction:
            raise ValueError("exclusive_agreement_date requires exclusive_jurisdiction_agreement: true.")
        if exclusive_agreement_date > judgment_date:
            raise ValueError("exclusive_agreement_date cannot be after judgment_date.")
    if default_date < judgment_date:
        raise ValueError("default_or_effective_date cannot precede judgment_date.")
    if application_date < default_date:
        raise ValueError("application_date cannot precede default_or_effective_date.")
    if notice_served_date is not None and notice_served_date < application_date:
        raise ValueError("notice_served_date cannot precede application_date.")
    if as_of_date is not None:
        if notice_served_date is None:
            raise ValueError("as_of_date requires notice_served_date.")
        if as_of_date < notice_served_date:
            raise ValueError("as_of_date cannot precede notice_served_date.")

    s5_1j_transitional = (
        judgment_date.isoformat() >= cutoff_iso
        and exclusive_jurisdiction
        and exclusive_agreement_date is not None
        and exclusive_agreement_date.isoformat() < cutoff_iso
    )
    is_cap645 = judgment_date.isoformat() >= cutoff_iso and not s5_1j_transitional
    regime_applied = "cap645_2024_regime" if is_cap645 else "cap597_legacy_regime"
    alternative_ordinance = str(facts["matrimonial_alternative_ordinance"]) if matter_category == "matrimonial_family" else None

    is_excluded_matter = matter_category in excluded_set
    exclusive_jurisdiction_required = not is_cap645
    exclusive_jurisdiction_satisfied = is_cap645 or exclusive_jurisdiction
    relief_type_eligible = is_cap645 or relief_type == "monetary"

    registration_deadline = _add_years(default_date, reg_years)
    registration_time_barred = application_date > registration_deadline
    if registration_time_barred:
        days_remaining = 0
        days_overdue = (application_date - registration_deadline).days
    else:
        days_remaining = (registration_deadline - application_date).days
        days_overdue = 0

    ineligibility_reasons: list[str] = []
    if is_excluded_matter:
        ineligibility_reasons.append("excluded_matter_s5")
    if exclusive_jurisdiction_required and not exclusive_jurisdiction:
        ineligibility_reasons.append("legacy_cap597_missing_exclusive_jurisdiction")
    if not relief_type_eligible:
        ineligibility_reasons.append("legacy_cap597_non_monetary_relief")
    if registration_time_barred:
        ineligibility_reasons.append("registration_time_barred_s10")

    eligible_for_registration = len(ineligibility_reasons) == 0

    punitive_allowed_s18 = (
        eligible_for_registration
        and is_cap645
        and matter_category == "ip_tort_or_contract_damages"
        and is_ip_tort_punitive
    )
    if eligible_for_registration:
        enforceable_compensatory = compensatory_cents
        enforceable_punitive = punitive_cents if punitive_allowed_s18 else 0
        excluded_punitive = 0 if punitive_allowed_s18 else punitive_cents
    else:
        enforceable_compensatory = 0
        enforceable_punitive = 0
        excluded_punitive = punitive_cents
    enforceable_total = enforceable_compensatory + enforceable_punitive

    if notice_served_date is not None:
        sa_deadline: date | None = notice_served_date + timedelta(days=sa_period_days)
        if as_of_date is not None:
            sa_window_open: bool | None = as_of_date <= sa_deadline
        else:
            sa_window_open = None
    else:
        sa_deadline = None
        sa_window_open = None

    if not eligible_for_registration:
        s27_stay_reason = "not_eligible_for_registration"
        s27_stay_active = False
    elif sa_pending:
        s27_stay_reason = "setting_aside_application_pending"
        s27_stay_active = True
    elif notice_served_date is None:
        s27_stay_reason = "awaiting_notice_of_registration"
        s27_stay_active = True
    elif sa_window_open is None or sa_window_open:
        s27_stay_reason = "setting_aside_window_open"
        s27_stay_active = True
    else:
        s27_stay_reason = "stay_lifted_enforceable"
        s27_stay_active = False

    can_enforce_now = eligible_for_registration and not s27_stay_active

    notes: list[str] = []
    if matter_category == "matrimonial_family":
        notes.append(
            "Matrimonial and family judgments are excluded from Cap. 645 s. 5(1)(a); "
            "assess reciprocal recognition and enforcement under Cap. 639 instead."
        )
    if matter_category == "excluded_ip_patent_invention_or_utility_model":
        notes.append(
            "Tortious infringement disputes over invention or utility model patents are excluded "
            "under Cap. 645 s. 5(1)(c) and s. 7."
        )
    if matter_category == "ip_tort_or_contract_damages":
        notes.append(
            "Specified IP tort or contract damages claims are eligible civil/commercial matters under "
            "Cap. 645 (distinguished from excluded IP validity and invention/utility-model patent tort "
            "disputes under s. 5(1)(c) and s. 7)."
        )
    if s5_1j_transitional:
        notes.append(
            f"Under Cap. 645 s. 5(1)(j), a judgment given pursuant to an exclusive choice-of-court "
            f"agreement made before {CUTOFF_2024_01_29} is excluded from Cap. 645 and routed back to "
            "legacy Cap. 597 (monetary relief only)."
        )
    elif not is_cap645:
        notes.append(
            f"judgment_date precedes {CUTOFF_2024_01_29}; routed to legacy Cap. 597 requiring an exclusive "
            "choice-of-court agreement and monetary relief only."
        )
    if punitive_cents > 0 and not punitive_allowed_s18:
        notes.append(
            "Punitive or exemplary damages are excluded unless awarded on an eligible Cap. 645 "
            "ip_tort_or_contract_damages claim with statutory IP tort/unfair competition/trade secret "
            "punitive damages (s. 18(3))."
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": regime_applied,
        "s5_1j_transitional_fallback": s5_1j_transitional,
        "alternative_ordinance": alternative_ordinance,
        "matter_category": matter_category,
        "relief_type": relief_type,
        "judgment_date": judgment_date.isoformat(),
        "default_or_effective_date": default_date.isoformat(),
        "application_date": application_date.isoformat(),
        "exclusive_agreement_date": _iso(exclusive_agreement_date),
        "registration_deadline": registration_deadline.isoformat(),
        "registration_time_barred": registration_time_barred,
        "days_remaining_to_register": days_remaining,
        "days_overdue_to_register": days_overdue,
        "is_excluded_matter": is_excluded_matter,
        "exclusive_jurisdiction_required": exclusive_jurisdiction_required,
        "exclusive_jurisdiction_satisfied": exclusive_jurisdiction_satisfied,
        "relief_type_eligible": relief_type_eligible,
        "eligible_for_registration": eligible_for_registration,
        "ineligibility_reasons": ineligibility_reasons,
        "compensatory_amount_cents": compensatory_cents,
        "punitive_amount_cents": punitive_cents,
        "is_ip_tort_statutory_punitive": is_ip_tort_punitive,
        "punitive_damages_allowed_s18": punitive_allowed_s18,
        "enforceable_compensatory_cents": enforceable_compensatory,
        "enforceable_punitive_cents": enforceable_punitive,
        "excluded_punitive_cents": excluded_punitive,
        "enforceable_total_cents": enforceable_total,
        "notice_served_date": _iso(notice_served_date),
        "setting_aside_period_days": sa_period_days,
        "setting_aside_deadline": _iso(sa_deadline),
        "as_of_date": _iso(as_of_date),
        "setting_aside_window_open": sa_window_open,
        "setting_aside_application_pending": sa_pending,
        "s27_enforcement_stay_active": s27_stay_active,
        "s27_stay_reason": s27_stay_reason,
        "can_enforce_now": can_enforce_now,
        "scope_note": (
            "Clean-room evaluation of Cap. 645 (legacy Cap. 597 incl. s. 5(1)(j) transitional rule), "
            "ss. 5(1) & 7 exclusions, s. 10 two-year window, s. 18(3) punitive damages rule, ss. 13/21 "
            "setting-aside window, and s. 27 execution stay. Does not assess factual defenses such as "
            "fraud, due process, or public policy."
        ),
        "notes": notes,
        "verification_tier": TIER3,
        "lean_theorems": list(CAP645_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_cap645_mainland_judgment_eval}
