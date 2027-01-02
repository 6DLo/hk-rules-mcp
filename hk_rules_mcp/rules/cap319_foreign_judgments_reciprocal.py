"""Clean-room Cap. 319 Foreign Judgments (Reciprocal Enforcement) Ordinance evaluator.

Covers:
- Cap. 319 (Ord. No. 13 of 1960, commenced 1960-05-06) & Ord. No. 11 of 2026 adaptation
  (gazetted 2026-11-27, repealing obsolete s. 9 and Cap. 319B while preserving Cap. 319A)
- Cap. 319A exact 15 designated jurisdictions:
  - Schedule 1 (8): australia, bermuda, brunei, india, malaysia, new_zealand, singapore, sri_lanka
  - Schedule 2 (7): austria, belgium, france, germany, israel, italy, netherlands
- s. 2(2) excluded in personam matters & s. 3(2) final money judgment / tax-penalty exclusions
- s. 4(1) 6-year registration window (from judgment or last appeal judgment), Feb 29 clamping,
  provisos (wholly satisfied / not enforceable in origin), ss. 4(4)-(6) part-satisfaction,
  tax/penalty severance, foreign accrued interest, and registration costs
- s. 6(1)(a)(i)-(vi) mandatory setting-aside grounds, s. 6(2) deemed jurisdiction, s. 6(3)
  overrides (immovable outside origin, dispute-settlement agreement, immunity)
- s. 6(1)(b) discretionary res judicata ground & s. 7(1) appeal pending/intended discretionary stay
- s. 8 exclusive statutory route bar on common-law debt actions for registrable judgments
- RHC (Cap. 4A) Order 71 r. 9 default 14-day setting-aside window for service in Hong Kong
- Explicit contrast with Cap. 645 (Mainland, 2024-01-29 / legacy Cap. 597) and common-law debt
  action (Cap. 347 s. 4 6-year limitation; s. 4(4) 12-year outer limit on HK judgments)
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap319_foreign_judgment_eval"
RULE_ID = "litigation.cap319.foreign_judgments_reciprocal"
FACT_FILE = "facts/cap319_foreign_judgments_reciprocal.json"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap319_commencement": "1960-05-06",
    "cap319_ord11_2026_adaptation": "2026-11-27",
}

SCHEDULE_1_JURISDICTIONS = (
    "australia",
    "bermuda",
    "brunei",
    "india",
    "malaysia",
    "new_zealand",
    "singapore",
    "sri_lanka",
)

SCHEDULE_2_JURISDICTIONS = (
    "austria",
    "belgium",
    "france",
    "germany",
    "israel",
    "italy",
    "netherlands",
)

NON_DESIGNATED_JURISDICTIONS = (
    "mainland_china",
    "united_kingdom",
    "united_states",
    "japan",
    "canada",
    "other_non_designated",
)

ORIGIN_JURISDICTIONS = (
    *SCHEDULE_1_JURISDICTIONS,
    *SCHEDULE_2_JURISDICTIONS,
    *NON_DESIGNATED_JURISDICTIONS,
)

S6_JURISDICTION_BASES = (
    "none",
    "s6_2a_i_voluntary_appearance",
    "s6_2a_ii_plaintiff_or_counterclaim",
    "s6_2a_iii_prior_agreement",
    "s6_2a_iv_resident_or_principal_place",
    "s6_2a_v_office_transaction",
    "s6_2b_immovable_or_in_rem_situated",
    "s6_2c_other_hk_recognized",
)

S6_3_EXCEPTIONS = (
    "none",
    "s6_3a_immovable_outside_origin",
    "s6_3b_contrary_to_dispute_agreement",
    "s6_3c_sovereign_diplomatic_immunity",
)

MAX_AMOUNT_CENTS = 100_000_000_000_000
MAX_SETTING_ASIDE_DAYS = 365
FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319a_designated_count_exact",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319a_schedules_disjoint_and_partition",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_regime_routes_2026_adaptation",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_mainland_routes_to_cap645_or_cap597",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_non_designated_routes_common_law_and_not_barred_s8",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_add_six_years_feb29_clamps_to_feb28",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_time_barred_iff_after_deadline",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_days_remaining_overdue_partition",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_s6_3_overrides_s6_2_deeming",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_amount_conservation",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_enforceable_total_exact",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_must_set_aside_blocks_enforcement",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_eligible_and_can_enforce_iff",
    "HKRules.Rules.Cap319.ForeignJudgmentsReciprocal.cap319_s8_bars_common_law_when_scope_applies",
)

_ALLOWED_KEYS = frozenset(
    {
        "origin_jurisdiction",
        "judgment_date",
        "last_appeal_judgment_date",
        "application_date",
        "is_designated_superior_court",
        "is_final_and_conclusive",
        "is_civil_or_criminal_compensation",
        "is_excluded_in_personam_category",
        "is_tax_fine_or_penalty",
        "is_monetary_sum",
        "wholly_satisfied",
        "enforceable_by_execution_in_origin",
        "appeal_pending_or_intended",
        "original_amount_cents",
        "tax_or_penalty_component_cents",
        "already_satisfied_cents",
        "foreign_accrued_interest_cents",
        "registration_costs_cents",
        "s6_not_applicable_or_contravened",
        "s6_jurisdiction_basis",
        "s6_3_exception",
        "s6_no_timely_notice_did_not_appear",
        "s6_obtained_by_fraud",
        "s6_contrary_to_public_policy",
        "s6_rights_not_vested_in_applicant",
        "s6_prior_final_judgment_same_matter",
        "notice_served_date",
        "setting_aside_period_days",
        "as_of_date",
        "setting_aside_application_pending",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates Hong Kong Cap. 319 Foreign Judgments (Reciprocal Enforcement) Ordinance "
            "(incl. Ord. No. 11 of 2026 adaptation gazetted 2026-11-27), Cap. 319A 15 designated "
            "jurisdictions (Sch. 1: 8; Sch. 2: 7), s. 4(1) 6-year registration window (from judgment "
            "or last appeal judgment; Feb 29 -> Feb 28), s. 2(2)/s. 3(2) exclusions, s. 6(1)(a)(i)-(vi) "
            "mandatory & s. 6(1)(b)/s. 7(1) discretionary setting-aside grounds, s. 6(2)/(3) jurisdiction "
            "rules, s. 8 common-law bar, RHC O. 71 r. 9 14-day setting-aside stay, partial satisfaction/"
            "severance arithmetic (integer HK cents, 0 floats), and contrast with Cap. 645 (Mainland) "
            "and common-law enforcement (Cap. 347 s. 4 6-year limitation; s. 4(4) 12-year outer limit)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "origin_jurisdiction",
                "judgment_date",
                "application_date",
                "is_designated_superior_court",
                "is_final_and_conclusive",
                "is_civil_or_criminal_compensation",
                "is_excluded_in_personam_category",
                "is_tax_fine_or_penalty",
                "is_monetary_sum",
            ],
            "properties": {
                "origin_jurisdiction": {
                    "type": "string",
                    "enum": list(ORIGIN_JURISDICTIONS),
                    "description": "Originating jurisdiction tested against Cap. 319A Schs. 1-2 (15 designated) vs Mainland (Cap. 645/597) and non-designated common-law routes.",
                },
                "judgment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Canonical ISO YYYY-MM-DD date of original foreign judgment (>= 1960-05-06).",
                },
                "last_appeal_judgment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Optional date of the last judgment in appeal proceedings (re-anchors Cap. 319 s. 4(1) 6-year clock).",
                },
                "application_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Canonical ISO YYYY-MM-DD date of registration application in Hong Kong Court of First Instance.",
                },
                "is_designated_superior_court": {"type": "boolean"},
                "is_final_and_conclusive": {"type": "boolean"},
                "is_civil_or_criminal_compensation": {"type": "boolean"},
                "is_excluded_in_personam_category": {"type": "boolean"},
                "is_tax_fine_or_penalty": {"type": "boolean"},
                "is_monetary_sum": {"type": "boolean"},
                "wholly_satisfied": {"type": "boolean"},
                "enforceable_by_execution_in_origin": {"type": "boolean"},
                "appeal_pending_or_intended": {"type": "boolean"},
                "original_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                },
                "tax_or_penalty_component_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                },
                "already_satisfied_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                },
                "foreign_accrued_interest_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                },
                "registration_costs_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                },
                "s6_not_applicable_or_contravened": {"type": "boolean"},
                "s6_jurisdiction_basis": {
                    "type": "string",
                    "enum": list(S6_JURISDICTION_BASES),
                },
                "s6_3_exception": {
                    "type": "string",
                    "enum": list(S6_3_EXCEPTIONS),
                },
                "s6_no_timely_notice_did_not_appear": {"type": "boolean"},
                "s6_obtained_by_fraud": {"type": "boolean"},
                "s6_contrary_to_public_policy": {"type": "boolean"},
                "s6_rights_not_vested_in_applicant": {"type": "boolean"},
                "s6_prior_final_judgment_same_matter": {"type": "boolean"},
                "notice_served_date": {"type": "string", "format": "date"},
                "setting_aside_period_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SETTING_ASIDE_DAYS,
                },
                "as_of_date": {"type": "string", "format": "date"},
                "setting_aside_application_pending": {"type": "boolean"},
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or len(raw) != 10 or not _CANONICAL_ISO_RE.fullmatch(raw):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string without whitespace.")
    d = req_iso_date(raw, field)
    if not (FIRST_DATE <= raw <= LAST_DATE):
        raise ValueError(f"{field} must be between {FIRST_DATE} and {LAST_DATE}.")
    return d


def _req_strict_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments:
        raise ValueError(f"{field} is required.")
    return req_bool(arguments, field, default=False)


def _add_years_clamped(day: dt.date, years: int) -> dt.date:
    target_year = day.year + years
    last_day = calendar.monthrange(target_year, day.month)[1]
    return dt.date(target_year, day.month, min(day.day, last_day))


def _iso(day: dt.date | None) -> str | None:
    return day.isoformat() if day is not None else None


def handle_hk_cap319_foreign_judgment_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALLOWED_KEYS
    if extra:
        raise ValueError(f"Unknown arguments: {', '.join(sorted(extra))}.")
    if any(v is None for v in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")

    facts = load_fact_json(FACT_FILE)
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    cap319_start_iso = str(cutoffs["cap319_commencement"])
    ord11_2026_iso = str(cutoffs["cap319_ord11_2026_adaptation"])
    cap645_iso = str(cutoffs["cap645_effective_date"])

    sch1_set = frozenset(str(x) for x in facts["schedule_1_commonwealth"])
    sch2_set = frozenset(str(x) for x in facts["schedule_2_foreign"])

    reg_window_years = int(limits["registration_window_years"])
    default_sa_days = int(limits["default_setting_aside_period_days"])
    max_sa_days = int(limits["max_setting_aside_period_days"])
    max_amount = int(limits["max_amount_cents"])
    cap645_window_years = int(limits["cap645_window_years"])
    common_law_years = int(limits["common_law_limitation_years"])
    cap645_sa_days = int(limits["cap645_setting_aside_default_days"])
    hk_outer_years = int(limits["hk_judgment_outer_limit_years_cap347"])

    origin = req_enum(arguments, "origin_jurisdiction", ORIGIN_JURISDICTIONS)
    judgment_date = _parse_strict_iso(arguments.get("judgment_date"), "judgment_date")
    application_date = _parse_strict_iso(arguments.get("application_date"), "application_date")
    last_appeal_date: dt.date | None = (
        _parse_strict_iso(arguments["last_appeal_judgment_date"], "last_appeal_judgment_date")
        if "last_appeal_judgment_date" in arguments
        else None
    )

    if judgment_date.isoformat() < cap319_start_iso:
        raise ValueError(f"judgment_date {judgment_date.isoformat()} precedes Cap. 319 commencement {cap319_start_iso}.")
    if application_date < judgment_date:
        raise ValueError("application_date cannot precede judgment_date.")
    if last_appeal_date is not None:
        if last_appeal_date < judgment_date:
            raise ValueError("last_appeal_judgment_date cannot precede judgment_date.")
        if last_appeal_date > application_date:
            raise ValueError("last_appeal_judgment_date cannot follow application_date.")

    is_superior = _req_strict_bool(arguments, "is_designated_superior_court")
    is_final = _req_strict_bool(arguments, "is_final_and_conclusive")
    is_civil_or_comp = _req_strict_bool(arguments, "is_civil_or_criminal_compensation")
    is_excl_in_personam = _req_strict_bool(arguments, "is_excluded_in_personam_category")
    is_tax_penalty = _req_strict_bool(arguments, "is_tax_fine_or_penalty")
    is_monetary = _req_strict_bool(arguments, "is_monetary_sum")

    wholly_satisfied = req_bool(arguments, "wholly_satisfied", default=False)
    enforceable_in_origin = req_bool(arguments, "enforceable_by_execution_in_origin", default=True)
    appeal_pending = req_bool(arguments, "appeal_pending_or_intended", default=False)

    original_amount = req_int(arguments, "original_amount_cents", default=0, min_val=0, max_val=max_amount)
    tax_component = req_int(arguments, "tax_or_penalty_component_cents", default=0, min_val=0, max_val=max_amount)
    already_satisfied = req_int(arguments, "already_satisfied_cents", default=0, min_val=0, max_val=max_amount)
    foreign_interest = req_int(arguments, "foreign_accrued_interest_cents", default=0, min_val=0, max_val=max_amount)
    reg_costs = req_int(arguments, "registration_costs_cents", default=0, min_val=0, max_val=max_amount)

    if tax_component > original_amount:
        raise ValueError("tax_or_penalty_component_cents cannot exceed original_amount_cents.")
    if already_satisfied > original_amount:
        raise ValueError("already_satisfied_cents cannot exceed original_amount_cents.")

    s6_not_app = req_bool(arguments, "s6_not_applicable_or_contravened", default=False)
    s6_basis = req_enum(
        arguments,
        "s6_jurisdiction_basis",
        S6_JURISDICTION_BASES,
        default="s6_2a_iv_resident_or_principal_place",
    )
    s6_3_exc = req_enum(arguments, "s6_3_exception", S6_3_EXCEPTIONS, default="none")
    s6_no_notice = req_bool(arguments, "s6_no_timely_notice_did_not_appear", default=False)
    s6_fraud = req_bool(arguments, "s6_obtained_by_fraud", default=False)
    s6_public_policy = req_bool(arguments, "s6_contrary_to_public_policy", default=False)
    s6_not_vested = req_bool(arguments, "s6_rights_not_vested_in_applicant", default=False)
    s6_prior_final = req_bool(arguments, "s6_prior_final_judgment_same_matter", default=False)

    notice_served: dt.date | None = (
        _parse_strict_iso(arguments["notice_served_date"], "notice_served_date")
        if "notice_served_date" in arguments
        else None
    )
    sa_period_days = req_int(
        arguments,
        "setting_aside_period_days",
        default=default_sa_days,
        min_val=1,
        max_val=max_sa_days,
    )
    as_of_date: dt.date | None = (
        _parse_strict_iso(arguments["as_of_date"], "as_of_date")
        if "as_of_date" in arguments
        else None
    )
    sa_pending = req_bool(arguments, "setting_aside_application_pending", default=False)

    if notice_served is not None and notice_served < application_date:
        raise ValueError("notice_served_date cannot precede application_date.")
    if as_of_date is not None:
        if notice_served is None:
            raise ValueError("as_of_date requires notice_served_date.")
        if as_of_date < notice_served:
            raise ValueError("as_of_date cannot precede notice_served_date.")

    if origin in sch1_set:
        cap319a_designated = True
        cap319a_schedule = "schedule_1_commonwealth"
        enforcement_track = "cap319_statutory_registration"
        citation = "Cap. 319 ss. 2-4, 6-8; Cap. 319A Sch. 1; RHC (Cap. 4A) O. 71 r. 9"
    elif origin in sch2_set:
        cap319a_designated = True
        cap319a_schedule = "schedule_2_foreign"
        enforcement_track = "cap319_statutory_registration"
        citation = "Cap. 319 ss. 2-4, 6-8; Cap. 319A Sch. 2; RHC (Cap. 4A) O. 71 r. 9"
    elif origin == "mainland_china":
        cap319a_designated = False
        cap319a_schedule = "none"
        if judgment_date.isoformat() >= cap645_iso:
            enforcement_track = "cap645_mainland_regime"
            citation = "Cap. 645 (Mainland reciprocal enforcement; outside Cap. 319)"
        else:
            enforcement_track = "cap597_legacy_mainland_regime"
            citation = "Cap. 597 (legacy Mainland regime; outside Cap. 319)"
    else:
        cap319a_designated = False
        cap319a_schedule = "none"
        enforcement_track = "common_law_action_on_debt"
        citation = "Common law debt action; Cap. 347 s. 4 (6y) & s. 4(4) (12y outer)"

    regime_period = (
        "cap319_post_ord11_2026_adapted"
        if application_date.isoformat() >= ord11_2026_iso
        else "cap319_pre_ord11_2026"
    )

    clock_anchor = last_appeal_date if last_appeal_date is not None else judgment_date
    registration_deadline = _add_years_clamped(clock_anchor, reg_window_years)
    registration_time_barred = application_date > registration_deadline
    if registration_time_barred:
        days_remaining = 0
        days_overdue = (application_date - registration_deadline).days
    else:
        days_remaining = (registration_deadline - application_date).days
        days_overdue = 0

    effectively_all_tax = is_tax_penalty or (original_amount > 0 and tax_component == original_amount)
    cap319_scope_applies = (
        cap319a_designated
        and is_superior
        and is_final
        and is_civil_or_comp
        and (not is_excl_in_personam)
        and is_monetary
        and (not effectively_all_tax)
    )
    common_law_barred_s8 = cap319_scope_applies

    registrable_principal = 0 if is_tax_penalty else (original_amount - tax_component)
    if wholly_satisfied:
        balance_remaining = 0
    elif already_satisfied >= registrable_principal:
        balance_remaining = 0
    else:
        balance_remaining = registrable_principal - already_satisfied
    excluded_original = original_amount - balance_remaining
    effectively_wholly_satisfied = wholly_satisfied or (
        (not effectively_all_tax)
        and original_amount > 0
        and balance_remaining == 0
        and foreign_interest == 0
    )

    registration_bars: list[str] = []
    if not cap319a_designated:
        registration_bars.append("non_designated_jurisdiction_cap319a")
    if not is_superior:
        registration_bars.append("not_designated_superior_court_s3")
    if not is_final:
        registration_bars.append("not_final_and_conclusive_s3_2a")
    if not is_civil_or_comp:
        registration_bars.append("criminal_non_compensatory_order_s2")
    if is_excl_in_personam:
        registration_bars.append("excluded_in_personam_matter_s2_2")
    if not is_monetary:
        registration_bars.append("non_monetary_judgment_s3_2b")
    if is_tax_penalty:
        registration_bars.append("tax_fine_or_penalty_excluded_s3_2b")
    elif original_amount > 0 and registrable_principal == 0:
        registration_bars.append("no_registrable_monetary_balance_s3")
    if effectively_wholly_satisfied:
        registration_bars.append("wholly_satisfied_s4_1")
    if not enforceable_in_origin:
        registration_bars.append("not_enforceable_in_origin_s4_1")
    if registration_time_barred:
        registration_bars.append("registration_time_barred_s4_1")

    eligible = len(registration_bars) == 0

    s6_3b_overrides = frozenset(
        {
            "s6_2a_iv_resident_or_principal_place",
            "s6_2a_v_office_transaction",
            "s6_2b_immovable_or_in_rem_situated",
        }
    )
    s6_submission_bases = frozenset(
        {
            "s6_2a_i_voluntary_appearance",
            "s6_2a_ii_plaintiff_or_counterclaim",
            "s6_2a_iii_prior_agreement",
        }
    )
    if s6_basis == "none":
        deemed_jurisdiction = False
    elif s6_3_exc == "none":
        deemed_jurisdiction = True
    elif s6_3_exc == "s6_3a_immovable_outside_origin":
        deemed_jurisdiction = False
    elif s6_3_exc == "s6_3b_contrary_to_dispute_agreement":
        deemed_jurisdiction = s6_basis not in s6_3b_overrides
    else:  # s6_3c_sovereign_diplomatic_immunity
        deemed_jurisdiction = s6_basis in s6_submission_bases

    mandatory_sa: list[str] = []
    if s6_not_app or (cap319a_designated and not eligible):
        mandatory_sa.append("s6_1a_i_not_applicable_or_contravened")
    if not deemed_jurisdiction:
        mandatory_sa.append("s6_1a_ii_no_jurisdiction")
    if s6_no_notice:
        mandatory_sa.append("s6_1a_iii_insufficient_notice_no_appearance")
    if s6_fraud:
        mandatory_sa.append("s6_1a_iv_fraud")
    if s6_public_policy:
        mandatory_sa.append("s6_1a_v_public_policy")
    if s6_not_vested:
        mandatory_sa.append("s6_1a_vi_rights_not_vested")

    discretionary_sa: list[str] = []
    if s6_prior_final:
        discretionary_sa.append("s6_1b_prior_final_judgment_res_judicata")
    if appeal_pending:
        discretionary_sa.append("s7_1_appeal_pending_or_intended")

    must_set_aside = len(mandatory_sa) > 0
    may_set_aside_or_adjourn = len(discretionary_sa) > 0

    if eligible and not must_set_aside:
        enf_principal = balance_remaining
        enf_interest = foreign_interest
        enf_costs = reg_costs
    else:
        enf_principal = 0
        enf_interest = 0
        enf_costs = 0
    total_enforceable = enf_principal + enf_interest + enf_costs

    if notice_served is not None:
        sa_deadline: dt.date | None = notice_served + dt.timedelta(days=sa_period_days)
        sa_window_open: bool | None = (as_of_date <= sa_deadline) if as_of_date is not None else None
    else:
        sa_deadline = None
        sa_window_open = None

    if not eligible:
        stay_reason = "not_eligible_for_cap319_registration"
        stay_active = False
    elif must_set_aside:
        stay_reason = "must_set_aside_s6_1a"
        stay_active = False
    elif sa_pending:
        stay_reason = "setting_aside_application_pending"
        stay_active = True
    elif notice_served is None:
        stay_reason = "awaiting_notice_of_registration_o71"
        stay_active = True
    elif sa_window_open is None or sa_window_open:
        stay_reason = "o71_setting_aside_window_open"
        stay_active = True
    else:
        stay_reason = "stay_lifted_enforceable"
        stay_active = False

    s7_discretionary_stay_available = eligible and (not must_set_aside) and appeal_pending and sa_pending
    can_enforce = eligible and (not must_set_aside) and (not stay_active)

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "statutory_citation": citation,
        "statutory_regime_period": regime_period,
        "enforcement_track": enforcement_track,
        "origin_jurisdiction": origin,
        "cap319a_designated": cap319a_designated,
        "cap319a_schedule": cap319a_schedule,
        "judgment_date": judgment_date.isoformat(),
        "last_appeal_judgment_date": _iso(last_appeal_date),
        "clock_anchor_date": clock_anchor.isoformat(),
        "application_date": application_date.isoformat(),
        "registration_window_years": reg_window_years,
        "registration_deadline": registration_deadline.isoformat(),
        "registration_time_barred": registration_time_barred,
        "days_remaining_to_register": days_remaining,
        "days_overdue_to_register": days_overdue,
        "cap319_scope_applies": cap319_scope_applies,
        "common_law_action_barred_s8": common_law_barred_s8,
        "eligible_for_registration": eligible,
        "registration_bars": registration_bars,
        "original_court_deemed_jurisdiction_s6_2": deemed_jurisdiction,
        "s6_jurisdiction_basis": s6_basis,
        "s6_3_exception": s6_3_exc,
        "mandatory_setting_aside_grounds": mandatory_sa,
        "must_set_aside_s6_1a": must_set_aside,
        "discretionary_setting_aside_grounds": discretionary_sa,
        "may_set_aside_or_adjourn": may_set_aside_or_adjourn,
        "wholly_satisfied": wholly_satisfied,
        "enforceable_by_execution_in_origin": enforceable_in_origin,
        "appeal_pending_or_intended": appeal_pending,
        "original_amount_cents": original_amount,
        "tax_or_penalty_component_cents": tax_component,
        "already_satisfied_cents": already_satisfied,
        "registrable_principal_cents": registrable_principal,
        "balance_remaining_cents": balance_remaining,
        "excluded_original_cents": excluded_original,
        "foreign_accrued_interest_cents": foreign_interest,
        "registration_costs_cents": reg_costs,
        "enforceable_principal_cents": enf_principal,
        "enforceable_interest_cents": enf_interest,
        "enforceable_costs_cents": enf_costs,
        "total_enforceable_cents": total_enforceable,
        "notice_served_date": _iso(notice_served),
        "setting_aside_period_days": sa_period_days,
        "setting_aside_deadline": _iso(sa_deadline),
        "as_of_date": _iso(as_of_date),
        "setting_aside_window_open": sa_window_open,
        "setting_aside_application_pending": sa_pending,
        "execution_stay_active": stay_active,
        "execution_stay_reason": stay_reason,
        "s7_discretionary_stay_available": s7_discretionary_stay_available,
        "can_enforce_under_cap319": can_enforce,
        "regime_contrast": {
            "cap319_window_years": reg_window_years,
            "cap645_window_years": cap645_window_years,
            "common_law_limitation_years": common_law_years,
            "cap319_non_monetary": False,
            "cap645_non_monetary": True,
            "common_law_non_monetary": False,
            "cap319_setting_aside_default_days": default_sa_days,
            "cap645_setting_aside_default_days": cap645_sa_days,
            "cap319_exclusive_route_s8": True,
            "cap319_jurisdiction_count": len(sch1_set) + len(sch2_set),
            "cap645_requires_excl_jur_post_2024": False,
            "hk_judgment_outer_limit_years_cap347": hk_outer_years,
        },
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_cap319_foreign_judgment_eval}
