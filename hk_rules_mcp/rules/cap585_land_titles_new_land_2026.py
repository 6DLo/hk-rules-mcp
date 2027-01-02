"""Clean-room Cap. 585 Land Titles Ordinance ("new land first" regime) evaluator.

Covers:
- Registration of Titles and Land (Miscellaneous Amendments) Ordinance 2025 (Ord. No. 40 of 2025,
  gazetted 2025-10-03) and subsidiary legislation L.N. 130-137 of 2026 (gazetted 2026-10-16).
- Commencement honesty: Cap. 585 (as amended) commences on a day appointed by the Secretary for
  Development by Gazette notice (target H1 2027); omitting `gazetted_commencement_date` honestly
  reports `pending_gazette_commencement` under Cap. 128 deeds registration. Dated evaluations apply
  the Issue #142 schedule coverage guard (`covered_until: "2027-06-30"`).
- Mode `regime_routing`: "new land first" qualification under Cap. 585 ss. 2(1) & 21 vs Cap. 128
  deeds system (excluding pre-commencement grants, short-term tenancies <= 7 years, and existing
  lease modifications/extensions without surrender & re-grant), plus disapplication of Cap. 347
  12-year adverse possession on registered new land (Cap. 585 Sch. 3 ss. 117E-117J amending
  Cap. 347 ss. 2(1), 7, 17).
- Mode `indefeasibility_rectification`: immediate indefeasibility under amended Cap. 585 s. 82(2)
  (old s. 82(3) mandatory rectification repealed) for bona fide purchasers for valuable
  consideration in possession, 12-year court rectification time bar under s. 83(1), and Part 12
  indemnity routing (`s. 84A` fraud / `s. 84B` mistake or omission) both for innocent dispossessed
  former owners barred by s. 82(2) and for innocent non-possessing bona fide purchasers for value
  displaced by a s. 82(1) court rectification order (former owner lack of proper care bars Part 12
  indemnity, not s. 82(1) rectification against a mala fide, volunteer, or non-possessing holder).
- Mode `indemnity_claim`: Part 12 Land Titles Indemnity Fund payout calculation (HK$50,000,000
  fraud cap under s. 85C(1) & L.N. 133 of 2026 vs uncapped Land Registry mistake/omission under
  s. 84B reimbursed by LRTF), s. 86 & s. 86A application deadlines (1-year baseline + 6-year
  absolute extension ceiling for s. 82 court orders; 6-year window for s. 81 / general M&O; old
  s. 87 repealed by Ord. No. 40 of 2025 s. 83), and s. 86D provisional payment availability
  (gated on `eligible and timely and payable_indemnity_cents > 0`).
- Mode `indemnity_levy`: 0.014% (14 / 100,000) flat indemnity levy capped at HK$7,000 (reached at
  HK$50,000,000; monetary consideration requires >= 1 HK cent so nil/zero consideration cannot
  bypass L.N. 134 of 2026 s. 9), s. 9 default HK$7,000 cap for no/nominal/unascertainable
  consideration, and s. 10 Registrar valuation adjustment under L.N. 134 of 2026.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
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

PACK = "statutes"
TOOL_NAME = "hk_cap585_land_titles_eval"
FACT_FILE = "facts/cap585_land_titles_new_land_2026.json"
RULE_ID = "property.cap585.land_titles_new_land_2026"
VERIFICATION_TIER = "tier3_lean4_proved"
SCHEDULE_LABEL = "Cap. 585 Land Titles 2025-26 legislative & indemnity schedule"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap585_ord40_2025_gazetted": "2025-10-03",
    "cap585_ln130_137_2026_gazetted": "2026-10-16",
}

MAX_CENTS = 1_000_000_000_000_000  # 10^15 cents = HK$10 trillion

MODES: tuple[str, ...] = (
    "regime_routing",
    "indefeasibility_rectification",
    "indemnity_claim",
    "indemnity_levy",
)

GRANT_KINDS: tuple[str, ...] = (
    "new_government_lease_sale",
    "private_treaty_grant",
    "land_exchange_surrender_regrant",
    "lease_modification_or_extension_no_regrant",
)

DEFECT_CAUSES: tuple[str, ...] = (
    "third_party_fraud",
    "land_registry_mistake_or_omission",
)

CLAIM_CAUSES: tuple[str, ...] = (
    "fraud_s84a",
    "mistake_or_omission_s84b",
)

PROCEDURAL_TRIGGERS: tuple[str, ...] = (
    "court_rectification_order_s82",
    "registrar_rectification_s81_or_general_mo",
)

CONSIDERATION_KINDS: tuple[str, ...] = (
    "monetary_consideration",
    "no_nominal_or_unascertainable_consideration",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "regime_routing": frozenset(
        {
            "mode",
            "lease_grant_date",
            "grant_kind",
            "lease_term_years",
            "gazetted_commencement_date",
        }
    ),
    "indefeasibility_rectification": frozenset(
        {
            "mode",
            "entry_date",
            "application_date",
            "defect_cause",
            "current_owner_bona_fide",
            "valuable_consideration_given",
            "current_owner_in_possession",
            "claimant_innocent",
        }
    ),
    "indemnity_claim": frozenset(
        {
            "mode",
            "claim_cause",
            "procedural_trigger",
            "trigger_date",
            "application_date",
            "verified_loss_cents",
            "other_recovery_cents",
            "claimant_fraud_or_lack_of_proper_care",
            "registrar_extension_granted",
        }
    ),
    "indemnity_levy": frozenset(
        {
            "mode",
            "consideration_kind",
            "consideration_cents",
            "registrar_determined_value_cents",
        }
    ),
}

_ROUTING_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.pending_commencement_routes_to_cap128",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.pre_commencement_grant_routes_to_cap128",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.short_term_tenancy_le_7y_excluded",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.lease_modification_never_new_land",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.new_land_disapplies_cap347_and_cap128",
)

_RECTIFICATION_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.bona_fide_purchaser_in_possession_bars_rectification",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.s83_expired_12y_bars_rectification_and_indemnity_route",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.innocent_claimant_displaced_by_bfp_gets_indemnity_route",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.culpable_former_owner_no_indemnity_against_possessing_bfp",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.culpable_former_owner_still_rectifies_unprotected_holder",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.displaced_non_possessing_bfp_gets_rectification_indemnity",
)

_INDEMNITY_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.fraud_indemnity_never_exceeds_50m_cap",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.mo_indemnity_uncapped_when_eligible",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.extension_cannot_override_6y_ceiling",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.indemnity_payable_and_excess_partition_net_loss",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.indemnity_deadlines_ordered_1y_le_6y_le_12y",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.zero_payable_never_provisional_payment",
)

_LEVY_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_never_exceeds_7000_cap",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_monotone_in_monetary_consideration",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_hits_exact_cap_at_or_above_50m",
    "HKRules.Rules.Cap585.LandTitlesNewLand2026.levy_s10_valuation_matches_monetary_formula",
)

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluate Hong Kong Land Titles Ordinance (Cap. 585) as amended by Registration of Titles "
            "and Land (Miscellaneous Amendments) Ordinance 2025 (Ord. No. 40 of 2025) and L.N. 130-137 "
            "of 2026: (1) regime_routing for 'new land first' vs Cap. 128 deeds system, 7-year "
            "short-term tenancy exclusion, Cap. 585 Sch. 3 ss. 117E-117J adverse possession "
            "disapplication (amending Cap. 347 ss. 2(1), 7, 17), and honest Gazette commencement "
            "handling; (2) indefeasibility_rectification for s. 82(2) immediate indefeasibility "
            "(mandatory rectification repealed), s. 83(1) 12-year rectification time bar, and Part 12 "
            "indemnity triggers for both dispossessed innocent former owners and displaced "
            "non-possessing bona fide purchasers for value; (3) indemnity_claim for Part 12 HK$50M "
            "fraud cap (s. 85C(1), L.N. 133 of 2026) vs uncapped Land Registry mistake/omission "
            "(s. 84B), s. 86/86A claim deadlines (old s. 87 repealed), and s. 86D provisional payment "
            "gating; (4) indemnity_levy for the 0.014% levy capped at HK$7,000 and s. 9/10 nominal "
            "consideration rules (L.N. 134 of 2026). All monetary amounts are in integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: regime_routing, indefeasibility_rectification, "
                        "indemnity_claim, or indemnity_levy. Fields belonging to other modes are rejected."
                    ),
                },
                "lease_grant_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of Government lease grant (regime_routing).",
                },
                "grant_kind": {
                    "type": "string",
                    "enum": list(GRANT_KINDS),
                    "description": "Type of Government lease grant or modification (regime_routing).",
                },
                "lease_term_years": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 999,
                    "description": "Initial contractual lease term in years excluding extensions/renewals; <=7 is excluded as short-term tenancy under s. 2(1) (regime_routing).",
                },
                "gazetted_commencement_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD commencement date appointed by SDEV Gazette notice (>= 2026-10-16). Omit if no Gazette commencement notice has taken effect (regime_routing).",
                },
                "entry_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date the impugned Title Register entry was obtained, made, or omitted (indefeasibility_rectification).",
                },
                "application_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of court rectification application (indefeasibility_rectification) or indemnity claim lodgement (indemnity_claim).",
                },
                "defect_cause": {
                    "type": "string",
                    "enum": list(DEFECT_CAUSES),
                    "description": "Cause of impugned Title Register entry (indefeasibility_rectification).",
                },
                "current_owner_bona_fide": {
                    "type": "boolean",
                    "description": "Whether the current registered owner acquired in good faith without fraud/knowledge (indefeasibility_rectification).",
                },
                "valuable_consideration_given": {
                    "type": "boolean",
                    "description": "Whether the current registered owner gave valuable consideration rather than taking as a volunteer/donee (indefeasibility_rectification).",
                },
                "current_owner_in_possession": {
                    "type": "boolean",
                    "description": "Whether the current registered owner is in possession of the land (indefeasibility_rectification).",
                },
                "claimant_innocent": {
                    "type": "boolean",
                    "description": "Optional (default true): whether the former owner/claimant was not party to fraud and did not substantially contribute by act or lack of proper care; governs Part 12 indemnity eligibility when s. 82(2) bars rectification (indefeasibility_rectification).",
                },
                "claim_cause": {
                    "type": "string",
                    "enum": list(CLAIM_CAUSES),
                    "description": "Part 12 indemnity head: fraud_s84a (HK$50M cap) or mistake_or_omission_s84b (uncapped, LRTF reimbursed) (indemnity_claim).",
                },
                "procedural_trigger": {
                    "type": "string",
                    "enum": list(PROCEDURAL_TRIGGERS),
                    "description": "Triggering statutory event for s. 86 / s. 86A deadlines (indemnity_claim).",
                },
                "trigger_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of s. 82 rectification order / conclusion or s. 81 rectification / mistake (indemnity_claim).",
                },
                "verified_loss_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Assessed loss of indemnifiable interest in HK cents (indemnity_claim).",
                },
                "other_recovery_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Optional (default 0): amounts recovered/recoverable from other sources deducted under s. 85 in HK cents (indemnity_claim).",
                },
                "claimant_fraud_or_lack_of_proper_care": {
                    "type": "boolean",
                    "description": "Optional (default false): true if claimant was party to fraud or substantially contributed by act or lack of proper care (indemnity_claim).",
                },
                "registrar_extension_granted": {
                    "type": "boolean",
                    "description": "Optional (default false): true if Land Registrar granted written time extension under s. 86/86A (cannot exceed 6-year outer ceiling) (indemnity_claim).",
                },
                "consideration_kind": {
                    "type": "string",
                    "enum": list(CONSIDERATION_KINDS),
                    "description": "Transfer consideration category under L.N. 134 of 2026 (indemnity_levy).",
                },
                "consideration_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_CENTS,
                    "description": "Stated positive monetary consideration in HK cents (>= 1); required iff consideration_kind='monetary_consideration'. For nil/zero or nominal consideration, use consideration_kind='no_nominal_or_unascertainable_consideration' under L.N. 134 of 2026 s. 9 (indemnity_levy).",
                },
                "registrar_determined_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Optional Land Registrar market valuation under L.N. 134 of 2026 s. 10 in HK cents; allowed only when consideration_kind='no_nominal_or_unascertainable_consideration' (indemnity_levy).",
                },
            },
        },
    }
]


def _reject_explicit_nulls(arguments: dict[str, Any]) -> None:
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Omit optional field {k!r} instead of passing null.")


def _reject_unexpected_mode_keys(mode: str, arguments: dict[str, Any]) -> None:
    allowed = _ALLOWED_KEYS_BY_MODE[mode]
    extra = sorted(set(arguments.keys()) - allowed)
    if extra:
        raise ValueError(f"Field(s) {extra!r} are not permitted for mode={mode!r}.")


def _req_canonical_iso_date(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"{field} must be a canonical ASCII YYYY-MM-DD date string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"{field} year {parsed.year} must be between {min_year} and {max_year}.")
    return parsed


def _req_bool_required(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field {key!r}.")
    return req_bool(arguments, key, default=False)


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = (d.year * 12 + (d.month - 1)) + months
    y = total_m // 12
    m = (total_m % 12) + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return dt.date(y, m, day)


def _inclusive_years_end(d: dt.date, years: int) -> dt.date:
    """Last inclusive day of a period of `years` beginning on `d` (e.g. 2027-06-01 + 1y -> 2028-05-31)."""
    target_year = d.year + years
    if d.month == 2 and d.day == 29 and not calendar.isleap(target_year):
        return dt.date(target_year, 2, 28)
    return dt.date(target_year, d.month, d.day) - dt.timedelta(days=1)


def _apply_dated_coverage_guard(res: dict[str, Any], governing_date: dt.date) -> dict[str, Any]:
    guarded = apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=governing_date.isoformat(),
        schedule_label=SCHEDULE_LABEL,
    )
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


def _eval_regime_routing(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    limits = facts["limits"]
    milestones = facts["milestones"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    min_term = limits["min_lease_term_years"]
    max_term = limits["max_lease_term_years"]
    stt_max_years = limits["short_term_tenancy_max_years"]
    cap347_years = limits["cap347_private_adverse_possession_years"]
    ord40_gazette = milestones["ord40_2025_gazette_date"]
    sub_leg_gazette_str = milestones["subsidiary_legislation_gazette_date"]
    sub_leg_gazette = dt.date.fromisoformat(sub_leg_gazette_str)

    lease_grant_date = _req_canonical_iso_date(arguments.get("lease_grant_date"), "lease_grant_date", min_year, max_year)
    grant_kind = req_enum(arguments, "grant_kind", GRANT_KINDS)
    lease_term_years = req_int(arguments, "lease_term_years", min_val=min_term, max_val=max_term)

    comm_date: dt.date | None = None
    if "gazetted_commencement_date" in arguments:
        comm_date = _req_canonical_iso_date(
            arguments.get("gazetted_commencement_date"),
            "gazetted_commencement_date",
            min_year,
            max_year,
        )
        if comm_date < sub_leg_gazette:
            raise ValueError(
                f"gazetted_commencement_date {comm_date.isoformat()} cannot precede subsidiary "
                f"legislation gazettal date {sub_leg_gazette_str}."
            )

    is_stt = lease_term_years <= stt_max_years
    if comm_date is None:
        qualifies = False
        comm_status = "pending_gazette_commencement"
        exclusion_reason: str | None = "cap585_commencement_pending_gazette"
        cite = citations["pending_commencement_cap128"]
    elif lease_grant_date < comm_date:
        qualifies = False
        comm_status = "commenced_gazette_date_supplied"
        exclusion_reason = "granted_before_commencement_existing_land"
        cite = citations["existing_land_cap128"]
    elif grant_kind == "lease_modification_or_extension_no_regrant":
        qualifies = False
        comm_status = "commenced_gazette_date_supplied"
        exclusion_reason = "lease_modification_or_extension_excluded"
        cite = citations["modification_extension_cap128"]
    elif is_stt:
        qualifies = False
        comm_status = "commenced_gazette_date_supplied"
        exclusion_reason = "short_term_tenancy_not_exceeding_7_years"
        cite = citations["short_term_tenancy_cap128"]
    else:
        qualifies = True
        comm_status = "commenced_gazette_date_supplied"
        exclusion_reason = None
        cite = citations["new_land_cap585"]

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "regime_routing",
        "verification_tier": VERIFICATION_TIER,
        "lease_grant_date": lease_grant_date.isoformat(),
        "grant_kind": grant_kind,
        "lease_term_years": lease_term_years,
        "gazetted_commencement_date": comm_date.isoformat() if comm_date is not None else None,
        "commencement_status": comm_status,
        "ord40_2025_gazette_date": ord40_gazette,
        "subsidiary_legislation_gazette_date": sub_leg_gazette_str,
        "is_short_term_tenancy_s2": is_stt,
        "qualifies_as_new_land": qualifies,
        "governing_system": "cap585_title_registration" if qualifies else "cap128_deeds_registration",
        "cap585_title_register_applies": qualifies,
        "cap128_deeds_system_applies": not qualifies,
        "adverse_possession_cap347_applies": not qualifies,
        "cap347_private_adverse_possession_years": None if qualifies else cap347_years,
        "first_registration_applicant": "director_of_lands_s21" if qualifies else None,
        "exclusion_reason": exclusion_reason,
        "statutory_citation": cite,
        "lean_theorems": list(_ROUTING_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return _apply_dated_coverage_guard(res, lease_grant_date)


def _eval_indefeasibility_rectification(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    limits = facts["limits"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    rect_years = limits["rectification_limitation_years"]

    entry_date = _req_canonical_iso_date(arguments.get("entry_date"), "entry_date", min_year, max_year)
    application_date = _req_canonical_iso_date(arguments.get("application_date"), "application_date", min_year, max_year)
    if application_date < entry_date:
        raise ValueError(
            f"application_date {application_date.isoformat()} cannot precede entry_date {entry_date.isoformat()}."
        )

    defect_cause = req_enum(arguments, "defect_cause", DEFECT_CAUSES)
    bona_fide = _req_bool_required(arguments, "current_owner_bona_fide")
    valuable_consideration = _req_bool_required(arguments, "valuable_consideration_given")
    in_possession = _req_bool_required(arguments, "current_owner_in_possession")
    claimant_innocent = req_bool(arguments, "claimant_innocent", default=True)

    deadline = _add_months_clamped(entry_date, rect_years * 12)
    within_12y = application_date <= deadline
    owner_protected = bona_fide and valuable_consideration and in_possession
    displaced_non_possessing_bfp = bona_fide and valuable_consideration and (not in_possession)
    defect_indemnity_section = "Cap. 585 s. 84A" if defect_cause == "third_party_fraud" else "Cap. 585 s. 84B"

    if not within_12y:
        rect_permitted = False
        bar_reason: str | None = "s83_1_twelve_year_limitation_expired"
        indemnity_triggered = False
        indemnity_section: str | None = None
        indemnity_claimant_role: str | None = None
    elif owner_protected:
        rect_permitted = False
        bar_reason = "s82_2_indefeasible_bona_fide_purchaser_in_possession"
        indemnity_triggered = claimant_innocent
        indemnity_section = defect_indemnity_section if claimant_innocent else None
        indemnity_claimant_role = "dispossessed_former_owner" if claimant_innocent else None
    else:
        # s. 82(1) court rectification against fraudster/volunteer/non-possessing holder is NOT
        # barred by former owner's lack of proper care; if rectification displaces an innocent
        # non-possessing BFP for value, Part 12 indemnity (s. 84A(1)/s. 84B(1)) is triggered for them.
        rect_permitted = True
        bar_reason = None
        if displaced_non_possessing_bfp:
            indemnity_triggered = True
            indemnity_section = defect_indemnity_section
            indemnity_claimant_role = "displaced_non_possessing_bfp"
        else:
            indemnity_triggered = False
            indemnity_section = None
            indemnity_claimant_role = None

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "indefeasibility_rectification",
        "verification_tier": VERIFICATION_TIER,
        "entry_date": entry_date.isoformat(),
        "application_date": application_date.isoformat(),
        "defect_cause": defect_cause,
        "current_owner_bona_fide": bona_fide,
        "valuable_consideration_given": valuable_consideration,
        "current_owner_in_possession": in_possession,
        "claimant_innocent": claimant_innocent,
        "rectification_limit_years": rect_years,
        "rectification_deadline_date": deadline.isoformat(),
        "rectification_within_12y_s83": within_12y,
        "mandatory_rectification_repealed": True,
        "current_owner_title_indefeasible": owner_protected,
        "rectification_permitted": rect_permitted,
        "rectification_bar_reason": bar_reason,
        "indemnity_fund_route_triggered": indemnity_triggered,
        "indemnity_section": indemnity_section,
        "indemnity_claimant_role": indemnity_claimant_role,
        "statutory_citation": citations["rectification_s82_s83"],
        "lean_theorems": list(_RECTIFICATION_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return _apply_dated_coverage_guard(res, application_date)


def _eval_indemnity_claim(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    limits = facts["limits"]
    fund = facts["indemnity_fund"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    max_amount = limits["max_amount_cents"]
    baseline_court_years = limits["indemnity_baseline_court_order_years"]
    ext_outer_years = limits["indemnity_extension_outer_cap_years"]
    general_mo_years = limits["indemnity_general_mo_years"]
    decision_months = limits["registrar_decision_window_months"]
    fraud_cap_cents = fund["fraud_cap_cents"]
    old_2004_cap_cents = fund["superseded_2004_fraud_cap_cents"]

    claim_cause = req_enum(arguments, "claim_cause", CLAIM_CAUSES)
    procedural_trigger = req_enum(arguments, "procedural_trigger", PROCEDURAL_TRIGGERS)
    if claim_cause == "fraud_s84a" and procedural_trigger == "registrar_rectification_s81_or_general_mo":
        raise ValueError(
            "procedural_trigger='registrar_rectification_s81_or_general_mo' applies only to "
            "claim_cause='mistake_or_omission_s84b' (Cap. 585 s. 86A); fraud claims under s. 86 "
            "require procedural_trigger='court_rectification_order_s82'."
        )

    trigger_date = _req_canonical_iso_date(arguments.get("trigger_date"), "trigger_date", min_year, max_year)
    application_date = _req_canonical_iso_date(arguments.get("application_date"), "application_date", min_year, max_year)
    if application_date < trigger_date:
        raise ValueError(
            f"application_date {application_date.isoformat()} cannot precede trigger_date {trigger_date.isoformat()}."
        )

    verified_loss_cents = req_int(arguments, "verified_loss_cents", min_val=0, max_val=max_amount)
    other_recovery_cents = req_int(arguments, "other_recovery_cents", default=0, min_val=0, max_val=max_amount)
    claimant_culpable = req_bool(arguments, "claimant_fraud_or_lack_of_proper_care", default=False)
    extension_granted = req_bool(arguments, "registrar_extension_granted", default=False)

    net_loss_cents = verified_loss_cents - other_recovery_cents if verified_loss_cents >= other_recovery_cents else 0

    if procedural_trigger == "court_rectification_order_s82":
        baseline_years = baseline_court_years
        baseline_deadline = _inclusive_years_end(trigger_date, baseline_court_years)
        outer_cap_date = _add_months_clamped(trigger_date, ext_outer_years * 12)
        within_baseline = application_date <= baseline_deadline
        within_outer_cap = application_date <= outer_cap_date
        if within_baseline:
            timely = True
            timeliness_status = "timely_within_1y_baseline"
        elif within_outer_cap:
            if extension_granted:
                timely = True
                timeliness_status = "timely_under_registrar_extension_within_6y_cap"
            else:
                timely = False
                timeliness_status = "late_past_1y_requires_registrar_extension"
        else:
            timely = False
            timeliness_status = "extinguished_past_6y_absolute_cap"
    else:
        baseline_years = general_mo_years
        baseline_deadline = _inclusive_years_end(trigger_date, general_mo_years)
        outer_cap_date = baseline_deadline
        within_baseline = application_date <= baseline_deadline
        within_outer_cap = within_baseline
        timely = within_baseline
        timeliness_status = "timely_within_6y_s86a_window" if within_baseline else "extinguished_past_6y_s86a_window"

    eligible = timely and (not claimant_culpable)
    is_fraud = claim_cause == "fraud_s84a"
    indemnity_cap: int | None = fraud_cap_cents if is_fraud else None

    if not eligible:
        cap_applied = False
        payable_cents = 0
        excess_cents = net_loss_cents
        ineligible_reason: str | None = (
            "claimant_fraud_or_lack_of_proper_care" if claimant_culpable else timeliness_status
        )
    elif is_fraud:
        cap_applied = net_loss_cents > fraud_cap_cents
        payable_cents = fraud_cap_cents if cap_applied else net_loss_cents
        excess_cents = net_loss_cents - payable_cents
        ineligible_reason = None
    else:
        cap_applied = False
        payable_cents = net_loss_cents
        excess_cents = 0
        ineligible_reason = None

    provisional_available = eligible and timely and (payable_cents > 0)

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "indemnity_claim",
        "verification_tier": VERIFICATION_TIER,
        "claim_cause": claim_cause,
        "procedural_trigger": procedural_trigger,
        "trigger_date": trigger_date.isoformat(),
        "application_date": application_date.isoformat(),
        "verified_loss_cents": verified_loss_cents,
        "other_recovery_cents": other_recovery_cents,
        "net_loss_cents": net_loss_cents,
        "claimant_fraud_or_lack_of_proper_care": claimant_culpable,
        "registrar_extension_granted": extension_granted,
        "baseline_window_years": baseline_years,
        "baseline_deadline_date": baseline_deadline.isoformat(),
        "extension_outer_cap_date": outer_cap_date.isoformat(),
        "within_baseline_window": within_baseline,
        "within_extension_outer_cap": within_outer_cap,
        "claim_timely": timely,
        "timeliness_status": timeliness_status,
        "registrar_decision_window_months": decision_months,
        "old_s87_repealed_by_ord40_2025": True,
        "eligible": eligible,
        "ineligible_reason": ineligible_reason,
        "indemnity_cap_cents": indemnity_cap,
        "old_2004_fraud_cap_cents": old_2004_cap_cents,
        "cap_applied": cap_applied,
        "payable_indemnity_cents": payable_cents,
        "uncompensated_excess_cents": excess_cents,
        "provisional_payment_available_s86d": provisional_available,
        "funding_source": (
            "land_titles_indemnity_fund_s90" if is_fraud else "land_registry_trading_fund_reimbursed_s84b"
        ),
        "statutory_citation": citations["indemnity_fraud_s84a"] if is_fraud else citations["indemnity_mo_s84b"],
        "lean_theorems": list(_INDEMNITY_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return _apply_dated_coverage_guard(res, application_date)


def _eval_indemnity_levy(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    limits = facts["limits"]
    fund = facts["indemnity_fund"]
    citations = facts["citations"]

    min_monetary = limits["min_monetary_consideration_cents"]
    max_amount = limits["max_amount_cents"]
    rate_num = fund["levy_rate_numerator"]
    rate_den = fund["levy_rate_denominator"]
    old_2004_rate_num = fund["superseded_2004_levy_rate_numerator"]
    levy_cap_cents = fund["levy_cap_cents"]
    cap_threshold_cents = fund["levy_cap_threshold_cents"]

    consideration_kind = req_enum(arguments, "consideration_kind", CONSIDERATION_KINDS)

    if consideration_kind == "monetary_consideration":
        if "registrar_determined_value_cents" in arguments:
            raise ValueError(
                "registrar_determined_value_cents is not permitted when consideration_kind='monetary_consideration'."
            )
        assessed_val: int | None = req_int(arguments, "consideration_cents", min_val=min_monetary, max_val=max_amount)
        s9_default = False
        s10_valuation = False
        cite = citations["levy_monetary"]
    else:
        if "consideration_cents" in arguments:
            raise ValueError(
                "consideration_cents is not permitted when "
                "consideration_kind='no_nominal_or_unascertainable_consideration'; "
                "omit it for the s. 9 HK$7,000 default cap or pass registrar_determined_value_cents for s. 10."
            )
        if "registrar_determined_value_cents" in arguments:
            assessed_val = req_int(arguments, "registrar_determined_value_cents", min_val=0, max_val=max_amount)
            s9_default = False
            s10_valuation = True
            cite = citations["levy_s10_valuation"]
        else:
            assessed_val = None
            s9_default = True
            s10_valuation = False
            cite = citations["levy_s9_default"]

    if assessed_val is None:
        raw_levy_floor = levy_cap_cents
        sub_cent_rem = 0
        cap_applied = True
        levy_cents = levy_cap_cents
        cap_saving_cents = 0
    else:
        raw_numerator = assessed_val * rate_num
        raw_levy_floor = raw_numerator // rate_den
        sub_cent_rem = raw_numerator % rate_den
        cap_applied = raw_numerator > (levy_cap_cents * rate_den)
        levy_cents = levy_cap_cents if cap_applied else raw_levy_floor
        cap_saving_cents = (raw_levy_floor - levy_cap_cents) if raw_levy_floor > levy_cap_cents else 0

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "indemnity_levy",
        "verification_tier": VERIFICATION_TIER,
        "consideration_kind": consideration_kind,
        "assessed_value_cents": assessed_val,
        "levy_rate_numerator": rate_num,
        "levy_rate_denominator": rate_den,
        "old_2004_proposed_rate_numerator": old_2004_rate_num,
        "levy_cap_cents": levy_cap_cents,
        "levy_cap_threshold_cents": cap_threshold_cents,
        "s9_default_max_levy_applied": s9_default,
        "s10_registrar_valuation_applied": s10_valuation,
        "refund_review_available_s10": s9_default,
        "raw_levy_floor_cents": raw_levy_floor,
        "sub_cent_remainder_per_100k": sub_cent_rem,
        "cap_applied": cap_applied,
        "levy_cents": levy_cents,
        "cap_saving_cents": cap_saving_cents,
        "statutory_citation": cite,
        "lean_theorems": list(_LEVY_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _handle(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    _reject_explicit_nulls(arguments)
    facts = load_fact_json(FACT_FILE)
    mode = req_enum(arguments, "mode", MODES)
    _reject_unexpected_mode_keys(mode, arguments)

    if mode == "regime_routing":
        return _eval_regime_routing(arguments, facts)
    if mode == "indefeasibility_rectification":
        return _eval_indefeasibility_rectification(arguments, facts)
    if mode == "indemnity_claim":
        return _eval_indemnity_claim(arguments, facts)
    return _eval_indemnity_levy(arguments, facts)


HANDLERS = {TOOL_NAME: _handle}
