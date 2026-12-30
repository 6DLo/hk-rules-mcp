"""Cap. 571 s. 103 public-offer prohibition & Cap. 32 Seventeenth Schedule prospectus exemptions plugin."""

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

PACK = "securities"
FACT_FILE = "facts/cap571_s103_offers_investments_prospectus.json"
RULE_ID = "securities.cap571_s103_cap32_sch17"
VERIFICATION_TIER = "tier3_lean4_proved"
STATUTORY_CUTOFFS = {
    "cap571_s103_commencement": "2003-04-01",
    "cap32_sch17_safe_harbours_commencement": "2004-12-03",
    "cap571_structured_products_commencement": "2011-05-13",
}

EVALUATION_MODES = (
    "s103_authorization_check",
    "sch17_safe_harbour_check",
    "penalty_ceiling_calc",
)
PRODUCT_TYPES = (
    "shares_or_debentures",
    "collective_investment_scheme",
    "structured_product",
    "regulated_investment_agreement",
)
EXEMPTION_BASES = (
    "none",
    "sfc_authorized_s105",
    "pi_only_s103_3_k",
    "outside_hk_only_s103_3_j",
    "licensed_intermediary_s103_2_a",
)
CONVICTION_TRACKS = ("indictment", "summary")

MODE_REQUIRED_KEYS: dict[str, frozenset[str]] = {
    "s103_authorization_check": frozenset(
        {
            "evaluation_mode",
            "assessment_date",
            "product_type",
            "exemption_basis",
            "intended_public_in_hk",
            "continuing_offence_days",
        }
    ),
    "sch17_safe_harbour_check": frozenset(
        {
            "evaluation_mode",
            "assessment_date",
            "offer_date",
            "product_type",
            "prior_12m_same_class_offerees",
            "current_non_pi_offerees",
            "all_offerees_are_pi",
            "min_denomination_cents",
            "prior_12m_same_class_consideration_cents",
            "current_offer_consideration_cents",
            "has_eighteenth_sch_part3_warning",
            "continuing_offence_days",
        }
    ),
    "penalty_ceiling_calc": frozenset(
        {
            "evaluation_mode",
            "assessment_date",
            "conviction_track",
            "continuing_offence_days",
        }
    ),
}

LEAN_THEOREMS = [
    "HKRules.Rules.SFC.Cap571S103Prospectus.s103_outside_hk_public_scope_no_offence",
    "HKRules.Rules.SFC.Cap571S103Prospectus.s103_unauthorized_public_offer_is_offence",
    "HKRules.Rules.SFC.Cap571S103Prospectus.s103_sfc_authorized_always_exempt",
    "HKRules.Rules.SFC.Cap571S103Prospectus.s103_pi_and_outside_hk_cover_all_products",
    "HKRules.Rules.SFC.Cap571S103Prospectus.s103_intermediary_only_shares_or_debentures",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_before_cutoff_has_no_harbours",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_non_corporate_products_excluded",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_pi_only_does_not_require_warning",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_capped_harbours_require_18th_sch_warning",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_50_offeree_and_5m_aggregation_exact",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_bridge_and_offence_iff",
    "HKRules.Rules.SFC.Cap571S103Prospectus.sch17_threshold_cliffs",
    "HKRules.Rules.SFC.Cap571S103Prospectus.penalty_ceiling_exact_and_monotone",
    "HKRules.Rules.SFC.Cap571S103Prospectus.penalty_indictment_strictly_dominates_summary",
    "HKRules.Rules.SFC.Cap571S103Prospectus.offence_iff_positive_exposure",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571_s103_offers_prospectus_eval",
        "description": (
            "Deterministic Hong Kong Cap. 571 s.103 unauthorized investment-offer prohibition, "
            "Cap. 571 s.103(2)/(3) exemptions (SFC s.105 authorization, s.103(3)(k) PI-only, "
            "s.103(3)(j) outside-HK-only, s.103(2)(a) Type 1/4/6 intermediary for securities only), "
            "Cap. 571 s.103(4) criminal penalty ceilings (indictment HK$500k + HK$20k/day + 36m; "
            "summary Level 6 HK$100k + HK$10k/day + 6m), and Cap. 32 Seventeenth Schedule Pt. 1 ss.1-4 "
            "prospectus safe harbours (commenced 2004-12-03; bridged via s.103(2)(ga): PI-only s.1, "
            "<=50 offerees s.2 with 12m aggregation, <=HK$5M consideration s.3 with 12m aggregation, "
            ">=HK$500k min denomination s.4, and Eighteenth Schedule Pt. 3 warning gate). "
            "product_type='structured_product' requires assessment_date/offer_date >= 2011-05-13 "
            "(Structured Products Amendment Ordinance 2011 commencement). "
            "Uses three strictly discriminated evaluation modes with zero silent defaults."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["evaluation_mode", "assessment_date", "continuing_offence_days"],
            "properties": {
                "evaluation_mode": {
                    "type": "string",
                    "enum": list(EVALUATION_MODES),
                    "description": "Strict mode selector: s103_authorization_check, sch17_safe_harbour_check, or penalty_ceiling_calc.",
                },
                "assessment_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD date with no whitespace (>= 2003-04-01).",
                },
                "offer_date": {
                    "type": "string",
                    "description": "Exact YYYY-MM-DD offer date (sch17_safe_harbour_check only; >= 2003-04-01 and <= assessment_date).",
                },
                "product_type": {
                    "type": "string",
                    "enum": list(PRODUCT_TYPES),
                    "description": (
                        "Investment product class (s103_authorization_check and sch17_safe_harbour_check only; "
                        "'structured_product' requires date >= 2011-05-13)."
                    ),
                },
                "exemption_basis": {
                    "type": "string",
                    "enum": list(EXEMPTION_BASES),
                    "description": "Claimed Cap. 571 s.103 exemption basis (s103_authorization_check only).",
                },
                "intended_public_in_hk": {
                    "type": "boolean",
                    "description": "True if the advertisement/invitation targets or reaches the HK public (s103_authorization_check only).",
                },
                "prior_12m_same_class_offerees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Prior non-PI offerees of same-class offers open in preceding 12 months (sch17_safe_harbour_check only).",
                },
                "current_non_pi_offerees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "New non-PI offerees in the current offer (sch17_safe_harbour_check only).",
                },
                "all_offerees_are_pi": {
                    "type": "boolean",
                    "description": "True only if every offeree is a professional investor (sch17_safe_harbour_check only).",
                },
                "min_denomination_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Minimum denomination or minimum consideration per offeree in HK cents (sch17_safe_harbour_check only).",
                },
                "prior_12m_same_class_consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Prior same-class offer consideration open in preceding 12 months in HK cents (sch17_safe_harbour_check only).",
                },
                "current_offer_consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total consideration of the current offer in HK cents (sch17_safe_harbour_check only).",
                },
                "has_eighteenth_sch_part3_warning": {
                    "type": "boolean",
                    "description": "True if offering document prominently displays the Cap. 32 Eighteenth Schedule Pt. 3 warning (sch17_safe_harbour_check only).",
                },
                "conviction_track": {
                    "type": "string",
                    "enum": list(CONVICTION_TRACKS),
                    "description": "Criminal prosecution track: indictment or summary (penalty_ceiling_calc only).",
                },
                "continuing_offence_days": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Number of continuing-offence days for Cap. 571 s.103(4) daily default fine calculation (required in all modes).",
                },
            },
        },
    }
]


def _req_strict_iso_date(arguments: dict[str, Any], field: str) -> dt.date:
    if field not in arguments or arguments[field] is None:
        raise ValueError(f"Missing required date field: {field}")
    raw = arguments[field]
    if isinstance(raw, str) and (raw != raw.strip() or any(ch.isspace() for ch in raw)):
        raise ValueError(f"{field} must not contain whitespace.")
    return req_iso_date(raw, field)


def _req_explicit_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments:
        raise ValueError(f"Missing required boolean field: {field}")
    raw = arguments[field]
    if not isinstance(raw, bool):
        raise ValueError(f"{field} must be a boolean.")
    return req_bool(arguments, field, default=False)


def _validate_mode_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    all_known: set[str] = set()
    for keys in MODE_REQUIRED_KEYS.values():
        all_known.update(keys)
    unknown = sorted(set(arguments.keys()) - all_known)
    if unknown:
        raise ValueError(f"Unexpected additional properties not allowed: {', '.join(unknown)}")
    allowed = MODE_REQUIRED_KEYS[mode]
    extra = sorted(set(arguments.keys()) - allowed)
    if extra:
        raise ValueError(
            f"Fields not permitted in evaluation_mode={mode!r}: {', '.join(extra)}"
        )
    missing = sorted(allowed - set(arguments.keys()))
    if missing:
        raise ValueError(
            f"Missing required fields for evaluation_mode={mode!r}: {', '.join(missing)}"
        )


def _penalty_figures(
    facts: dict[str, Any],
    *,
    continuing_offence_days: int,
    active: bool,
) -> dict[str, int]:
    if not active:
        return {
            "indictment_base_fine_cents": 0,
            "indictment_daily_fine_cents": 0,
            "indictment_max_fine_cents": 0,
            "indictment_max_imprisonment_months": 0,
            "summary_base_fine_cents": 0,
            "summary_daily_fine_cents": 0,
            "summary_max_fine_cents": 0,
            "summary_max_imprisonment_months": 0,
        }
    ind_base = int(facts["indictment_base_fine_cents"])
    ind_daily = int(facts["indictment_daily_fine_cents"])
    ind_imp = int(facts["indictment_max_imprisonment_months"])
    sum_base = int(facts["summary_base_fine_cents"])
    sum_daily = int(facts["summary_daily_fine_cents"])
    sum_imp = int(facts["summary_max_imprisonment_months"])
    return {
        "indictment_base_fine_cents": ind_base,
        "indictment_daily_fine_cents": ind_daily,
        "indictment_max_fine_cents": ind_base + continuing_offence_days * ind_daily,
        "indictment_max_imprisonment_months": ind_imp,
        "summary_base_fine_cents": sum_base,
        "summary_daily_fine_cents": sum_daily,
        "summary_max_fine_cents": sum_base + continuing_offence_days * sum_daily,
        "summary_max_imprisonment_months": sum_imp,
    }


def eval_cap571_s103_offers_prospectus(
    *,
    evaluation_mode: str,
    assessment_date: dt.date,
    continuing_offence_days: int,
    offer_date: dt.date | None = None,
    product_type: str | None = None,
    exemption_basis: str | None = None,
    intended_public_in_hk: bool | None = None,
    prior_12m_same_class_offerees: int | None = None,
    current_non_pi_offerees: int | None = None,
    all_offerees_are_pi: bool | None = None,
    min_denomination_cents: int | None = None,
    prior_12m_same_class_consideration_cents: int | None = None,
    current_offer_consideration_cents: int | None = None,
    has_eighteenth_sch_part3_warning: bool | None = None,
    conviction_track: str | None = None,
) -> dict[str, Any]:
    facts = load_fact_json(FACT_FILE)
    s103_commencement = dt.date.fromisoformat(str(facts["s103_commencement_date"]))
    sch17_commencement = dt.date.fromisoformat(str(facts["sch17_commencement_date"]))
    sp_commencement = dt.date.fromisoformat(str(facts["structured_products_commencement_date"]))
    max_offerees = int(facts["sch17_max_non_pi_offerees_12m"])
    min_denom_threshold = int(facts["sch17_min_denomination_cents"])
    max_total_consideration = int(facts["sch17_max_total_consideration_12m_cents"])
    summary_fine_level = int(facts["summary_fine_level"])

    if evaluation_mode not in EVALUATION_MODES:
        raise ValueError(f"Unsupported evaluation_mode: {evaluation_mode!r}")
    if assessment_date < s103_commencement:
        raise ValueError(
            f"assessment_date {assessment_date.isoformat()} predates Cap. 571 s.103 commencement ({s103_commencement.isoformat()})."
        )
    if continuing_offence_days < 0:
        raise ValueError("continuing_offence_days must be non-negative.")

    out_offer_date: str | None = None
    out_product_type: str | None = None
    out_exemption_basis: str | None = None
    out_conviction_track: str | None = None
    sch17_regime_active: bool | None = None
    s103_triggered = False
    s103_exempt_or_authorized = False
    s103_2_ga_bridge_applies = False
    prospectus_exempt = False
    matched_sch17_harbours: list[str] = []
    agg_offerees: int | None = None
    agg_consideration: int | None = None
    warning_satisfied: bool | None = None
    offence_committed = False
    outcome_code = ""
    selected_max_fine_cents: int | None = None
    selected_max_imprisonment_months: int | None = None
    statutory_refs: list[str] = []
    scope_note = ""

    if evaluation_mode == "s103_authorization_check":
        scope_note = (
            "Evaluates Cap. 571 s.103(1) public-offer marketing scope and selected s.103(2)/(3)/s.105 "
            "authorization or exemption basis (Cap. 571 s.103(4) ceilings apply if unauthorized)."
        )
        if product_type not in PRODUCT_TYPES:
            raise ValueError(f"Unsupported product_type: {product_type!r}")
        if product_type == "structured_product" and assessment_date < sp_commencement:
            raise ValueError(
                "product_type='structured_product' requires assessment_date >= 2011-05-13 "
                "(Structured Products Amendment Ordinance 2011 commencement)."
            )
        if exemption_basis not in EXEMPTION_BASES:
            raise ValueError(f"Unsupported exemption_basis: {exemption_basis!r}")
        if intended_public_in_hk is None:
            raise ValueError("intended_public_in_hk is required for s103_authorization_check.")
        out_product_type = product_type
        out_exemption_basis = exemption_basis
        statutory_refs.append("Cap. 571 s.103(1)")

        if not intended_public_in_hk:
            s103_triggered = False
            s103_exempt_or_authorized = False
            offence_committed = False
            outcome_code = "outside_s103_public_scope"
        else:
            s103_triggered = True
            if exemption_basis == "sfc_authorized_s105":
                s103_exempt_or_authorized = True
                outcome_code = "exempt_sfc_authorized_s105"
                statutory_refs.append("Cap. 571 s.105")
            elif exemption_basis == "pi_only_s103_3_k":
                s103_exempt_or_authorized = True
                outcome_code = "exempt_pi_only_s103_3_k"
                statutory_refs.append("Cap. 571 s.103(3)(k)")
            elif exemption_basis == "outside_hk_only_s103_3_j":
                s103_exempt_or_authorized = True
                outcome_code = "exempt_outside_hk_only_s103_3_j"
                statutory_refs.append("Cap. 571 s.103(3)(j)")
            elif (
                exemption_basis == "licensed_intermediary_s103_2_a"
                and product_type == "shares_or_debentures"
            ):
                s103_exempt_or_authorized = True
                outcome_code = "exempt_intermediary_s103_2_a"
                statutory_refs.append("Cap. 571 s.103(2)(a)")
            else:
                s103_exempt_or_authorized = False
                offence_committed = True
                outcome_code = "unauthorized_public_offer"
                statutory_refs.extend(
                    [
                        "Cap. 571 s.103(4)(a)",
                        "Cap. 571 s.103(4)(b)",
                        f"Cap. 221 Sch. 8 Level {summary_fine_level}",
                    ]
                )
        penalties = _penalty_figures(
            facts,
            continuing_offence_days=continuing_offence_days,
            active=offence_committed,
        )

    elif evaluation_mode == "sch17_safe_harbour_check":
        if offer_date is None:
            raise ValueError("offer_date is required for sch17_safe_harbour_check.")
        if offer_date < s103_commencement:
            raise ValueError(
                f"offer_date {offer_date.isoformat()} predates Cap. 571 s.103 commencement ({s103_commencement.isoformat()})."
            )
        if offer_date > assessment_date:
            raise ValueError(
                f"offer_date {offer_date.isoformat()} must not be later than assessment_date {assessment_date.isoformat()}."
            )
        if product_type not in PRODUCT_TYPES:
            raise ValueError(f"Unsupported product_type: {product_type!r}")
        if product_type == "structured_product" and offer_date < sp_commencement:
            raise ValueError(
                "product_type='structured_product' requires offer_date >= 2011-05-13 "
                "(Structured Products Amendment Ordinance 2011 commencement)."
            )
        if (
            prior_12m_same_class_offerees is None
            or current_non_pi_offerees is None
            or all_offerees_are_pi is None
            or min_denomination_cents is None
            or prior_12m_same_class_consideration_cents is None
            or current_offer_consideration_cents is None
            or has_eighteenth_sch_part3_warning is None
        ):
            raise ValueError("All sch17_safe_harbour_check fields are required.")
        if (
            prior_12m_same_class_offerees < 0
            or current_non_pi_offerees < 0
            or min_denomination_cents < 0
            or prior_12m_same_class_consideration_cents < 0
            or current_offer_consideration_cents < 0
        ):
            raise ValueError("All sch17_safe_harbour_check counts and amounts must be non-negative.")
        if all_offerees_are_pi and current_non_pi_offerees > 0:
            raise ValueError(
                "Contradictory inputs: all_offerees_are_pi=True requires current_non_pi_offerees=0."
            )

        out_offer_date = offer_date.isoformat()
        out_product_type = product_type
        sch17_regime_active = offer_date >= sch17_commencement
        s103_triggered = True
        agg_offerees = prior_12m_same_class_offerees + current_non_pi_offerees
        agg_consideration = (
            prior_12m_same_class_consideration_cents + current_offer_consideration_cents
        )
        warning_satisfied = has_eighteenth_sch_part3_warning
        scope_note = (
            "Evaluates whether Cap. 32 Sch. 17 bridges Cap. 571 s.103(2)(ga), assuming no separate "
            "s.105 or s.103(3)(j)/(k) exemption applies. Before 2004-12-03 or for non-share/debenture "
            "products, Sch. 17 is inapplicable (offence_committed=false here; check s.105 or "
            "s.103(3)(j)/(k) via s103_authorization_check). Differs from hk_pi_private_placement_eval "
            "(which covers post-2018-07-13 Cap. 571D PI attribution with simplified Sch. 17 checks "
            "without 12m prior aggregation or the 18th Sch. Pt. 3 warning gate)."
        )

        if not sch17_regime_active:
            offence_committed = False
            outcome_code = "sch17_before_2004_12_03"
            statutory_refs.append("Cap. 571 s.103(1)")
        elif product_type != "shares_or_debentures":
            offence_committed = False
            outcome_code = "sch17_ineligible_product_type"
            statutory_refs.extend(["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)"])
        else:
            statutory_refs.extend(
                ["Cap. 571 s.103(1)", "Cap. 571 s.103(2)(ga)", "Cap. 32 Sch. 17 Pt. 1 ss.1-4"]
            )
            raw_pi_only = all_offerees_are_pi and current_non_pi_offerees == 0
            raw_max_50 = (
                (not all_offerees_are_pi)
                and (current_non_pi_offerees > 0)
                and (agg_offerees <= max_offerees)
            )
            raw_max_5m = (
                (not all_offerees_are_pi)
                and (current_offer_consideration_cents > 0)
                and (agg_consideration <= max_total_consideration)
            )
            raw_min_500k = (not all_offerees_are_pi) and (min_denomination_cents >= min_denom_threshold)

            if raw_pi_only:
                matched_sch17_harbours.append("pi_only_s1")
            if has_eighteenth_sch_part3_warning and raw_max_50:
                matched_sch17_harbours.append("max_50_offerees_s2")
            if has_eighteenth_sch_part3_warning and raw_max_5m:
                matched_sch17_harbours.append("max_5m_consideration_s3")
            if has_eighteenth_sch_part3_warning and raw_min_500k:
                matched_sch17_harbours.append("min_500k_denomination_s4")

            if matched_sch17_harbours:
                prospectus_exempt = True
                s103_2_ga_bridge_applies = True
                s103_exempt_or_authorized = True
                offence_committed = False
                outcome_code = "sch17_safe_harbour_exempt"
                if any(h != "pi_only_s1" for h in matched_sch17_harbours):
                    statutory_refs.append("Cap. 32 Sch. 18 Pt. 3")
            elif (raw_max_50 or raw_max_5m or raw_min_500k) and not has_eighteenth_sch_part3_warning:
                offence_committed = True
                outcome_code = "sch17_warning_statement_missing"
                statutory_refs.extend(
                    [
                        "Cap. 32 Sch. 18 Pt. 3",
                        "Cap. 571 s.103(4)(a)",
                        "Cap. 571 s.103(4)(b)",
                        f"Cap. 221 Sch. 8 Level {summary_fine_level}",
                    ]
                )
            else:
                offence_committed = True
                outcome_code = "sch17_no_harbour_matched"
                statutory_refs.extend(
                    [
                        "Cap. 571 s.103(4)(a)",
                        "Cap. 571 s.103(4)(b)",
                        f"Cap. 221 Sch. 8 Level {summary_fine_level}",
                    ]
                )

        penalties = _penalty_figures(
            facts,
            continuing_offence_days=continuing_offence_days,
            active=offence_committed,
        )

    else:  # penalty_ceiling_calc
        if conviction_track not in CONVICTION_TRACKS:
            raise ValueError(f"Unsupported conviction_track: {conviction_track!r}")
        out_conviction_track = conviction_track
        s103_triggered = True
        offence_committed = True
        scope_note = (
            "Computes statutory maximum fine and imprisonment ceilings under Cap. 571 s.103(4) "
            "assuming a proven offence on the selected conviction track."
        )
        penalties = _penalty_figures(
            facts,
            continuing_offence_days=continuing_offence_days,
            active=True,
        )
        if conviction_track == "indictment":
            outcome_code = "penalty_indictment_s103_4_a"
            selected_max_fine_cents = penalties["indictment_max_fine_cents"]
            selected_max_imprisonment_months = penalties["indictment_max_imprisonment_months"]
            statutory_refs.extend(["Cap. 571 s.103(4)(a)"])
        else:
            outcome_code = "penalty_summary_s103_4_b"
            selected_max_fine_cents = penalties["summary_max_fine_cents"]
            selected_max_imprisonment_months = penalties["summary_max_imprisonment_months"]
            statutory_refs.extend(
                [
                    "Cap. 571 s.103(4)(b)",
                    f"Cap. 221 Sch. 8 Level {summary_fine_level}",
                ]
            )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "evaluation_mode": evaluation_mode,
        "assessment_date": assessment_date.isoformat(),
        "offer_date": out_offer_date,
        "product_type": out_product_type,
        "exemption_basis": out_exemption_basis,
        "conviction_track": out_conviction_track,
        "sch17_regime_active": sch17_regime_active,
        "s103_triggered": s103_triggered,
        "s103_exempt_or_authorized": s103_exempt_or_authorized,
        "s103_2_ga_bridge_applies": s103_2_ga_bridge_applies,
        "prospectus_exempt": prospectus_exempt,
        "matched_sch17_harbours": matched_sch17_harbours,
        "aggregated_non_pi_offerees_12m": agg_offerees,
        "aggregated_consideration_12m_cents": agg_consideration,
        "eighteenth_sch_warning_satisfied": warning_satisfied,
        "offence_committed": offence_committed,
        "outcome_code": outcome_code,
        "continuing_offence_days": continuing_offence_days,
        **penalties,
        "selected_max_fine_cents": selected_max_fine_cents,
        "selected_max_imprisonment_months": selected_max_imprisonment_months,
        "statutory_refs": statutory_refs,
        "scope_note": scope_note,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def handle_hk_cap571_s103_offers_prospectus_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    evaluation_mode = req_enum(arguments, "evaluation_mode", EVALUATION_MODES)
    _validate_mode_keys(arguments, evaluation_mode)
    assessment_date = _req_strict_iso_date(arguments, "assessment_date")
    continuing_offence_days = req_int(arguments, "continuing_offence_days", min_val=0)

    if evaluation_mode == "s103_authorization_check":
        product_type = req_enum(arguments, "product_type", PRODUCT_TYPES)
        exemption_basis = req_enum(arguments, "exemption_basis", EXEMPTION_BASES)
        intended_public_in_hk = _req_explicit_bool(arguments, "intended_public_in_hk")
        return eval_cap571_s103_offers_prospectus(
            evaluation_mode=evaluation_mode,
            assessment_date=assessment_date,
            continuing_offence_days=continuing_offence_days,
            product_type=product_type,
            exemption_basis=exemption_basis,
            intended_public_in_hk=intended_public_in_hk,
        )

    if evaluation_mode == "sch17_safe_harbour_check":
        offer_date = _req_strict_iso_date(arguments, "offer_date")
        product_type = req_enum(arguments, "product_type", PRODUCT_TYPES)
        prior_12m_same_class_offerees = req_int(
            arguments, "prior_12m_same_class_offerees", min_val=0
        )
        current_non_pi_offerees = req_int(arguments, "current_non_pi_offerees", min_val=0)
        all_offerees_are_pi = _req_explicit_bool(arguments, "all_offerees_are_pi")
        min_denomination_cents = req_int(arguments, "min_denomination_cents", min_val=0)
        prior_12m_same_class_consideration_cents = req_int(
            arguments, "prior_12m_same_class_consideration_cents", min_val=0
        )
        current_offer_consideration_cents = req_int(
            arguments, "current_offer_consideration_cents", min_val=0
        )
        has_eighteenth_sch_part3_warning = _req_explicit_bool(
            arguments, "has_eighteenth_sch_part3_warning"
        )
        return eval_cap571_s103_offers_prospectus(
            evaluation_mode=evaluation_mode,
            assessment_date=assessment_date,
            offer_date=offer_date,
            continuing_offence_days=continuing_offence_days,
            product_type=product_type,
            prior_12m_same_class_offerees=prior_12m_same_class_offerees,
            current_non_pi_offerees=current_non_pi_offerees,
            all_offerees_are_pi=all_offerees_are_pi,
            min_denomination_cents=min_denomination_cents,
            prior_12m_same_class_consideration_cents=prior_12m_same_class_consideration_cents,
            current_offer_consideration_cents=current_offer_consideration_cents,
            has_eighteenth_sch_part3_warning=has_eighteenth_sch_part3_warning,
        )

    conviction_track = req_enum(arguments, "conviction_track", CONVICTION_TRACKS)
    return eval_cap571_s103_offers_prospectus(
        evaluation_mode=evaluation_mode,
        assessment_date=assessment_date,
        continuing_offence_days=continuing_offence_days,
        conviction_track=conviction_track,
    )


HANDLERS = {
    "hk_cap571_s103_offers_prospectus_eval": handle_hk_cap571_s103_offers_prospectus_eval
}
