"""Cap. 7 Part IV domestic tenancy Form CR109 (s. 119L), Part IVA Form AR2 routing, s. 117(3) forfeiture/relief, and forum router."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.engine import _add_calendar_months_clamped
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_tenancy_cr109_eval"
RULE_ID = "cap7.tenancy_cr109_forfeiture"
FACT_FILE = "facts/cap7_tenancy_cr109_forfeiture.json"

STATUTORY_CUTOFFS = {
    "cap7_s117_3_forfeiture_and_7d_relief": "2002-12-27",
    "cap7_part_iva_sdu_ar2": "2022-01-22",
    "cap338_sct_75k_cap336_dc_3m_limits": "2018-12-03",
}

REGIMES = ("part_iv_domestic", "part_iva_sdu")
MAX_CLAIM_CENTS = 1_000_000_000_000
MAX_OVERDUE_DAYS = 36_500

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.addOneCalendarMonth_valid",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.addOneCalendarMonth_strictly_later",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.form_routing_part_iv_vs_part_iva",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.cr109_binary_fee_gating",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.unendorsed_notice_bars_rent_action_never_voids_lease",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.part_iva_ar2_criminal_offence_gating",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.s117_3_implied_forfeiture_and_15day_threshold",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forfeiture_relief_period_cutoff_7_vs_28",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forfeiture_triggered_monotone_in_overdue_days",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.forum_routing_exhaustive_and_disjoint",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.possession_always_routes_to_lands_tribunal",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.monetary_only_forum_monotone_in_claim",
    "HKRules.Rules.Cap7.TenancyCr109Forfeiture.notice_overdue_days_zero_iff_not_overdue",
)

_DATE = {"type": "string", "format": "date"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Landlord and Tenant (Consolidation) Ordinance (Cap. 7) Part IV domestic tenancy "
            "Form CR109 notice evaluator (s. 119L 1-calendar-month free window from agreement date vs "
            "HK$310 late fee and rent-action bar without voiding the lease), Part IVA subdivided unit "
            "Form AR2 routing (s. 120AAZT 60 days from term commencement, criminal fine risk), "
            "s. 117(3) implied 15-day rent-default forfeiture covenant with post-27 Dec 2002 7-day vs "
            "pre-2002 28-day minimum relief period, and Lands Tribunal / SCT (HK$75,000) / District Court "
            "(HK$3,000,000) / CFI forum router."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tenancy_regime": {
                    "type": "string",
                    "enum": list(REGIMES),
                    "description": "part_iv_domestic (general domestic tenancy, Form CR109) or part_iva_sdu (regulated subdivided unit, Form AR2).",
                },
                "agreement_date": {
                    **_DATE,
                    "description": "Date the tenancy agreement was entered into or renewed (YYYY-MM-DD, 1900-01-01 to 2100-12-31). Anchors CR109 and s. 117(3)/relief cutoffs.",
                },
                "term_commencement_date": {
                    **_DATE,
                    "description": "Date the tenancy term commenced (YYYY-MM-DD, 1900-01-01 to 2100-12-31; >= 2022-01-22 for part_iva_sdu). Anchors Part IVA Form AR2.",
                },
                "claim_amount_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CLAIM_CENTS,
                    "description": "Monetary rent/arrears claim amount in exact HK cents (1 HKD = 100).",
                },
                "notice_lodgement_date": {
                    **_DATE,
                    "description": "Date Form CR109 or Form AR2 was lodged with RVD (YYYY-MM-DD). Omit if not yet lodged.",
                },
                "evaluation_date": {
                    **_DATE,
                    "description": "Optional reference date (YYYY-MM-DD) used to assess whether an unlodged notice is still within the deadline window.",
                },
                "notice_endorsed": {
                    "type": "boolean",
                    "description": "True if RVD has endorsed the submitted Form CR109 or Form AR2 (default false).",
                },
                "rent_overdue_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_OVERDUE_DAYS,
                    "description": "Whole calendar days rent has remained unpaid after its due date (default 0).",
                },
                "has_express_forfeiture_clause": {
                    "type": "boolean",
                    "description": "True if the written tenancy agreement includes an express forfeiture/re-entry clause (default false).",
                },
                "seeks_possession_or_forfeiture": {
                    "type": "boolean",
                    "description": "True if the landlord seeks recovery of possession or forfeiture rather than a monetary debt claim alone (default false).",
                },
                "first_forfeiture_relief_claimed": {
                    "type": "boolean",
                    "description": "True if the tenant has already been granted relief against forfeiture once during the lease term (default false).",
                },
                "has_reasonable_excuse_for_late_ar2": {
                    "type": "boolean",
                    "description": "True if a reasonable excuse applies under Cap. 7 s. 120AAZT(3) for a late or unlodged Part IVA Form AR2 (default false).",
                },
            },
            "required": [
                "tenancy_regime",
                "agreement_date",
                "term_commencement_date",
                "claim_amount_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def _strict_date(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    day = req_iso_date(raw, key)
    if day.isoformat() != raw:
        raise ValueError(f"{key} must use YYYY-MM-DD.")
    if not (1900 <= day.year <= 2100):
        raise ValueError(f"{key} must be between 1900-01-01 and 2100-12-31.")
    return day


def _opt_date(arguments: dict[str, Any], key: str) -> dt.date | None:
    if key not in arguments or arguments[key] is None:
        return None
    return _strict_date(arguments, key)


def eval_tenancy_cr109(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object.")
    allowed_keys = set(TOOLS[0]["inputSchema"]["properties"].keys())
    unknown = sorted(set(arguments.keys()) - allowed_keys)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}.")
    facts = load_fact_json(FACT_FILE)

    regime = req_enum(arguments, "tenancy_regime", REGIMES)
    agreement_date = _strict_date(arguments, "agreement_date")
    term_commencement_date = _strict_date(arguments, "term_commencement_date")
    claim_amount_cents = req_int(arguments, "claim_amount_cents", min_val=0, max_val=MAX_CLAIM_CENTS)

    notice_lodgement_date = _opt_date(arguments, "notice_lodgement_date")
    evaluation_date = _opt_date(arguments, "evaluation_date")
    notice_endorsed = req_bool(arguments, "notice_endorsed", default=False)
    rent_overdue_days = req_int(arguments, "rent_overdue_days", default=0, min_val=0, max_val=MAX_OVERDUE_DAYS)
    has_express_forfeiture = req_bool(arguments, "has_express_forfeiture_clause", default=False)
    seeks_possession = req_bool(arguments, "seeks_possession_or_forfeiture", default=False)
    first_relief_claimed = req_bool(arguments, "first_forfeiture_relief_claimed", default=False)
    reasonable_excuse_ar2 = req_bool(arguments, "has_reasonable_excuse_for_late_ar2", default=False)

    part_iva_eff = dt.date.fromisoformat(facts["part_iva_effective_date"])
    s117_3_eff = dt.date.fromisoformat(facts["s117_3_effective_date"])

    if regime == "part_iva_sdu" and term_commencement_date < part_iva_eff:
        raise ValueError("Cap. 7 Part IVA regulated SDU tenancies commenced on 2022-01-22.")
    if notice_endorsed and notice_lodgement_date is None:
        raise ValueError("notice_endorsed requires notice_lodgement_date.")
    if notice_lodgement_date is not None:
        if regime == "part_iv_domestic" and notice_lodgement_date < agreement_date:
            raise ValueError("notice_lodgement_date cannot precede agreement_date for Part IV Form CR109.")
        if regime == "part_iva_sdu" and notice_lodgement_date < term_commencement_date:
            raise ValueError("notice_lodgement_date cannot precede term_commencement_date for Part IVA Form AR2.")
    if evaluation_date is not None:
        if regime == "part_iv_domestic" and evaluation_date < agreement_date:
            raise ValueError("evaluation_date cannot precede agreement_date for Part IV Form CR109.")
        if regime == "part_iva_sdu" and evaluation_date < term_commencement_date:
            raise ValueError("evaluation_date cannot precede term_commencement_date for Part IVA Form AR2.")

    if regime == "part_iv_domestic":
        required_form = "CR109"
        notice_statutory_basis = "Cap. 7 s. 119L"
        deadline_anchor = "agreement_date"
        free_deadline = _add_calendar_months_clamped(agreement_date, int(facts["cr109_free_window_months"]))
        curable_late_fee_cents = int(facts["cr109_late_fee_cents"])
    else:
        required_form = "AR2"
        notice_statutory_basis = "Cap. 7 s. 120AAZT"
        deadline_anchor = "term_commencement_date"
        free_deadline = term_commencement_date + dt.timedelta(days=int(facts["ar2_deadline_days"]))
        curable_late_fee_cents = 0

    if notice_lodgement_date is not None:
        if notice_lodgement_date <= free_deadline:
            notice_status = "on_time"
            notice_overdue_days = 0
        else:
            notice_status = "late"
            notice_overdue_days = (notice_lodgement_date - free_deadline).days
    elif evaluation_date is not None:
        if evaluation_date <= free_deadline:
            notice_status = "pending_within_window"
            notice_overdue_days = 0
        else:
            notice_status = "overdue_unlodged"
            notice_overdue_days = (evaluation_date - free_deadline).days
    else:
        notice_status = "not_lodged"
        notice_overdue_days = 0

    is_overdue = notice_status in ("late", "overdue_unlodged")
    if regime == "part_iv_domestic":
        notice_fee_cents = int(facts["cr109_late_fee_cents"]) if is_overdue else 0
        criminal_offence_risk = False
        max_criminal_fine_cents = 0
        continuing_daily_fine_cents = 0
    else:
        notice_fee_cents = 0
        criminal_offence_risk = is_overdue and (not reasonable_excuse_ar2)
        max_criminal_fine_cents = int(facts["ar2_level3_max_fine_cents"]) if criminal_offence_risk else 0
        continuing_daily_fine_cents = int(facts["ar2_continuing_daily_fine_cents"]) if criminal_offence_risk else 0

    can_maintain_rent_action = notice_endorsed
    rent_action_bar_applies = not notice_endorsed
    lease_void_for_unendorsed_notice = False

    is_post_2002 = agreement_date >= s117_3_eff
    s117_3_regime = "post_2002_12_27" if is_post_2002 else "pre_2002_12_27"
    implied_forfeiture_applies = is_post_2002
    forfeiture_covenant_active = has_express_forfeiture or implied_forfeiture_applies
    forfeiture_threshold = int(facts["implied_forfeiture_days"])
    forfeiture_right_triggered = forfeiture_covenant_active and (rent_overdue_days >= forfeiture_threshold)
    relief_min_period_days = (
        int(facts["relief_period_days_post_2002"]) if is_post_2002 else int(facts["relief_period_days_pre_2002"])
    )
    relief_statutory_basis = "Cap. 4 s. 21F(3) / Cap. 336 s. 69(3)"
    relief_once_only_warning = first_relief_claimed

    sct_max = int(facts["sct_max_claim_cents"])
    dc_max = int(facts["dc_max_claim_cents"])
    if seeks_possession:
        forum = "lands_tribunal"
        forum_basis = "Cap. 17 s. 8"
    elif claim_amount_cents <= sct_max:
        forum = "small_claims_tribunal"
        forum_basis = "Cap. 338 Schedule (eff. 2018-12-03)"
    elif claim_amount_cents <= dc_max:
        forum = "district_court"
        forum_basis = "Cap. 336 s. 32 (eff. 2018-12-03)"
    else:
        forum = "court_of_first_instance"
        forum_basis = "Cap. 4"

    notes: list[str] = []
    if regime == "part_iv_domestic":
        notes.append(
            "Form CR109 runs 1 calendar month from agreement_date (free on time, HK$310 late fee), distinct from "
            "Cap. 117 30-day stamping and Part IVA Form AR2's 60-day term-commencement window."
        )
    else:
        notes.append(
            "Part IVA regulated SDU tenancies require Form AR2 within 60 days after term_commencement_date; "
            "late submission without reasonable excuse is an offence (Level 3 HK$10,000 fine plus HK$200/day)."
        )
    if rent_action_bar_applies:
        notes.append(
            f"An unendorsed {required_form} does not void the lease; it bars maintaining an action to recover rent "
            "until lodged and endorsed by RVD."
        )
    if is_post_2002 and not has_express_forfeiture:
        notes.append(
            "Under Cap. 7 s. 117(3), domestic tenancies entered into on or after 2002-12-27 imply a 15-day "
            "rent-default forfeiture covenant even without an express clause."
        )
    if seeks_possession and claim_amount_cents <= sct_max:
        notes.append(
            "Small Claims Tribunal has no jurisdiction over land possession or forfeiture claims; route to Lands Tribunal."
        )
    if first_relief_claimed:
        notes.append(
            "Relief against forfeiture for non-payment of rent is generally restricted to once per lease term unless good cause is shown."
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": list(LEAN_THEOREMS),
        "tenancy_regime": regime,
        "agreement_date": agreement_date.isoformat(),
        "term_commencement_date": term_commencement_date.isoformat(),
        "required_form": required_form,
        "notice_statutory_basis": notice_statutory_basis,
        "deadline_anchor": deadline_anchor,
        "free_deadline_date": free_deadline.isoformat(),
        "notice_status": notice_status,
        "notice_overdue_days": notice_overdue_days,
        "notice_fee_cents": notice_fee_cents,
        "curable_late_fee_cents": curable_late_fee_cents,
        "criminal_offence_risk": criminal_offence_risk,
        "max_criminal_fine_cents": max_criminal_fine_cents,
        "continuing_daily_fine_cents": continuing_daily_fine_cents,
        "notice_endorsed": notice_endorsed,
        "can_maintain_rent_action": can_maintain_rent_action,
        "rent_action_bar_applies": rent_action_bar_applies,
        "lease_void_for_unendorsed_notice": lease_void_for_unendorsed_notice,
        "s117_3_regime": s117_3_regime,
        "implied_forfeiture_applies": implied_forfeiture_applies,
        "forfeiture_covenant_active": forfeiture_covenant_active,
        "rent_overdue_days": rent_overdue_days,
        "forfeiture_threshold_days": forfeiture_threshold,
        "forfeiture_right_triggered": forfeiture_right_triggered,
        "relief_min_period_days": relief_min_period_days,
        "relief_statutory_basis": relief_statutory_basis,
        "relief_once_only_warning": relief_once_only_warning,
        "seeks_possession_or_forfeiture": seeks_possession,
        "claim_amount_cents": claim_amount_cents,
        "forum": forum,
        "forum_statutory_basis": forum_basis,
        "sct_bars_possession_claim": True,
        "notes": notes,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: eval_tenancy_cr109}
