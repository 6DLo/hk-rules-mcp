"""Cap. 571 Part XV Disclosure of Interests plugin (?packs=securities)."""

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

PACK = "securities"
FACT_FILE = "facts/cap571_part_xv_doi.json"
RULE_ID = "sfo.cap571.part_xv_disclosure_of_interests"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.PartXvDoi.long_and_short_thresholds_iff_pct_band",
    "HKRules.Rules.SFC.PartXvDoi.long_short_netting_prohibited_invariance",
    "HKRules.Rules.SFC.PartXvDoi.intra_band_accumulation_no_filing",
    "HKRules.Rules.SFC.PartXvDoi.short_position_gated_strictly_on_substantial_long",
    "HKRules.Rules.SFC.PartXvDoi.substantial_band_crossing_triggers_long_filing",
    "HKRules.Rules.SFC.PartXvDoi.director_form3a_unrestricted_sensitivity",
    "HKRules.Rules.SFC.PartXvDoi.di_form_routing_exhaustive",
    "HKRules.Rules.SFC.PartXvDoi.doi_deadline_exact_business_day_accounting",
    "HKRules.Rules.SFC.PartXvDoi.initial_10bd_deadline_strictly_later_than_3bd",
)
STATUTORY_CUTOFFS = {"cap571_part_xv_commencement": "2003-04-01"}

COMMENCEMENT_DATE = dt.date(2003, 4, 1)
MAX_SHARE_COUNT = 10**15
HOLDER_CAPACITIES = ("substantial_shareholder", "director_or_chief_executive")
HOLDER_ENTITY_TYPES = ("corporate", "individual")

_ALLOWED_KEYS = frozenset(
    {
        "relevant_event_date",
        "holder_capacity",
        "holder_entity_type",
        "is_initial_notification",
        "issued_voting_shares",
        "pre_long_shares",
        "post_long_shares",
        "pre_short_shares",
        "post_short_shares",
        "nature_of_long_interest_changed",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571_doi_eval",
        "description": (
            "Cap. 571 Part XV Disclosure of Interests evaluator: non-netted 5% long & 1% short "
            "thresholds, truncated whole-percentage bands, Form 1/2/3A routing, and 3/10 HK "
            "business-day deadlines."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "relevant_event_date": {
                    "type": "string",
                    "description": "Relevant event date in YYYY-MM-DD format (must be >= 2003-04-01).",
                },
                "holder_capacity": {
                    "type": "string",
                    "enum": list(HOLDER_CAPACITIES),
                    "default": "substantial_shareholder",
                    "description": "Part XV holder capacity: substantial_shareholder or director_or_chief_executive.",
                },
                "holder_entity_type": {
                    "type": "string",
                    "enum": list(HOLDER_ENTITY_TYPES),
                    "default": "corporate",
                    "description": "Holder entity type: corporate (Form 2) or individual (Form 1); directors use Form 3A.",
                },
                "is_initial_notification": {
                    "type": "boolean",
                    "default": False,
                    "description": "True for 10-business-day initial notification on listing or appointment (s.325(2)/s.348(2)).",
                },
                "issued_voting_shares": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARE_COUNT,
                    "description": "Total issued voting shares of the listed corporation (1..10^15).",
                },
                "pre_long_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "description": "Voting shares in which a long interest was held immediately before the event.",
                },
                "post_long_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "description": "Voting shares in which a long interest is held immediately after the event.",
                },
                "pre_short_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "default": 0,
                    "description": "Voting shares underlying any short position immediately before the event (default 0).",
                },
                "post_short_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARE_COUNT,
                    "default": 0,
                    "description": "Voting shares underlying any short position immediately after the event (default 0).",
                },
                "nature_of_long_interest_changed": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the nature of the long interest changed under s.313(4) or s.341 (default False).",
                },
            },
            "required": [
                "relevant_event_date",
                "issued_voting_shares",
                "pre_long_shares",
                "post_long_shares",
            ],
            "additionalProperties": False,
        },
    }
]


def eval_cap571_doi(
    *,
    relevant_event_date: dt.date,
    issued_voting_shares: int,
    pre_long_shares: int,
    post_long_shares: int,
    holder_capacity: str = "substantial_shareholder",
    holder_entity_type: str = "corporate",
    is_initial_notification: bool = False,
    pre_short_shares: int = 0,
    post_short_shares: int = 0,
    nature_of_long_interest_changed: bool = False,
) -> dict[str, Any]:
    if not isinstance(relevant_event_date, dt.date) or isinstance(relevant_event_date, dt.datetime):
        raise ValueError("relevant_event_date must be a valid date.")
    if relevant_event_date < COMMENCEMENT_DATE:
        raise ValueError("relevant_event_date must be >= 2003-04-01 (Cap. 571 Part XV commencement).")
    if holder_capacity not in HOLDER_CAPACITIES:
        raise ValueError(f"Unsupported holder_capacity: {holder_capacity!r}")
    if holder_entity_type not in HOLDER_ENTITY_TYPES:
        raise ValueError(f"Unsupported holder_entity_type: {holder_entity_type!r}")
    if not isinstance(is_initial_notification, bool):
        raise ValueError("is_initial_notification must be a boolean.")
    if not isinstance(nature_of_long_interest_changed, bool):
        raise ValueError("nature_of_long_interest_changed must be a boolean.")
    if (
        isinstance(issued_voting_shares, bool)
        or not isinstance(issued_voting_shares, int)
        or issued_voting_shares < 1
        or issued_voting_shares > MAX_SHARE_COUNT
    ):
        raise ValueError(f"issued_voting_shares must be an integer in 1..{MAX_SHARE_COUNT}.")

    for field_name, share_val in (
        ("pre_long_shares", pre_long_shares),
        ("post_long_shares", post_long_shares),
        ("pre_short_shares", pre_short_shares),
        ("post_short_shares", post_short_shares),
    ):
        if (
            isinstance(share_val, bool)
            or not isinstance(share_val, int)
            or share_val < 0
            or share_val > MAX_SHARE_COUNT
        ):
            raise ValueError(f"{field_name} must be an integer in 0..{MAX_SHARE_COUNT}.")
        if share_val > issued_voting_shares:
            raise ValueError(
                f"{field_name} ({share_val}) cannot exceed issued_voting_shares ({issued_voting_shares})."
            )

    facts = load_fact_json(FACT_FILE)
    long_threshold_pct = int(facts["substantial_shareholder_long_threshold_pct"])
    short_threshold_pct = int(facts["short_position_threshold_pct"])
    pct_scale = int(facts["percentage_scale"])
    std_days = int(facts["standard_filing_business_days"])
    init_days = int(facts["initial_notification_business_days"])
    netting_prohibited = bool(facts["long_short_netting_prohibited"])

    n_shares = issued_voting_shares
    pre_long_pct_band = (pre_long_shares * pct_scale) // n_shares
    post_long_pct_band = (post_long_shares * pct_scale) // n_shares
    pre_short_pct_band = (pre_short_shares * pct_scale) // n_shares
    post_short_pct_band = (post_short_shares * pct_scale) // n_shares

    pre_is_substantial = pre_long_shares * pct_scale >= long_threshold_pct * n_shares
    post_is_substantial = post_long_shares * pct_scale >= long_threshold_pct * n_shares

    long_trigger_reasons: list[str] = []
    short_trigger_reasons: list[str] = []

    if holder_capacity == "substantial_shareholder":
        pre_has_notifiable_short = pre_is_substantial and (
            pre_short_shares * pct_scale >= short_threshold_pct * n_shares
        )
        post_has_notifiable_short = post_is_substantial and (
            post_short_shares * pct_scale >= short_threshold_pct * n_shares
        )

        if is_initial_notification:
            if post_is_substantial:
                long_trigger_reasons.append("initial_5pct_notifiable_interest")
            if post_has_notifiable_short:
                short_trigger_reasons.append("initial_1pct_short_position")
        else:
            if not pre_is_substantial and post_is_substantial:
                long_trigger_reasons.append("acquired_5pct_notifiable_interest")
            if pre_is_substantial and not post_is_substantial:
                long_trigger_reasons.append("ceased_5pct_notifiable_interest")
            if (
                pre_is_substantial
                and post_is_substantial
                and post_long_pct_band != pre_long_pct_band
            ):
                long_trigger_reasons.append("crossed_whole_pct_long_band")
            if post_is_substantial and nature_of_long_interest_changed:
                long_trigger_reasons.append("changed_nature_of_long_interest")

            if not pre_has_notifiable_short and post_has_notifiable_short:
                short_trigger_reasons.append("came_to_have_1pct_short_position")
            if pre_has_notifiable_short and not post_has_notifiable_short:
                short_trigger_reasons.append("ceased_1pct_short_position")
            if (
                pre_has_notifiable_short
                and post_has_notifiable_short
                and post_short_pct_band != pre_short_pct_band
            ):
                short_trigger_reasons.append("crossed_whole_pct_short_band")

        di_form = "Form_2" if holder_entity_type == "corporate" else "Form_1"
    else:
        pre_has_notifiable_short = pre_short_shares > 0
        post_has_notifiable_short = post_short_shares > 0

        if is_initial_notification:
            if post_long_shares > 0:
                long_trigger_reasons.append("initial_director_long_interest")
            if post_short_shares > 0:
                short_trigger_reasons.append("initial_director_short_position")
        else:
            if post_long_shares != pre_long_shares or (
                post_long_shares > 0 and nature_of_long_interest_changed
            ):
                long_trigger_reasons.append("director_long_interest_change")
            if post_short_shares != pre_short_shares:
                short_trigger_reasons.append("director_short_position_change")

        di_form = "Form_3A"

    long_disclosure_required = len(long_trigger_reasons) > 0
    short_disclosure_required = len(short_trigger_reasons) > 0
    filing_required = long_disclosure_required or short_disclosure_required

    holidays = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    business_days_window = init_days if is_initial_notification else std_days

    years_checked: list[int] = [relevant_event_date.year]
    skipped_non_business_days: list[str] = []
    counted_business_days = 0
    d = relevant_event_date
    while counted_business_days < business_days_window:
        d = d + dt.timedelta(days=1)
        if d.year not in years_checked:
            years_checked.append(d.year)
        d_iso = d.isoformat()
        if d.weekday() < 5 and d_iso not in holidays:
            counted_business_days += 1
        else:
            skipped_non_business_days.append(d_iso)
    filing_deadline_date = d.isoformat()

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "relevant_event_date": relevant_event_date.isoformat(),
        "holder_capacity": holder_capacity,
        "holder_entity_type": holder_entity_type,
        "is_initial_notification": is_initial_notification,
        "issued_voting_shares": issued_voting_shares,
        "pre_long_shares": pre_long_shares,
        "post_long_shares": post_long_shares,
        "pre_short_shares": pre_short_shares,
        "post_short_shares": post_short_shares,
        "nature_of_long_interest_changed": nature_of_long_interest_changed,
        "long_short_netting_prohibited": netting_prohibited,
        "pre_long_pct_band": pre_long_pct_band,
        "post_long_pct_band": post_long_pct_band,
        "pre_short_pct_band": pre_short_pct_band,
        "post_short_pct_band": post_short_pct_band,
        "pre_is_substantial": pre_is_substantial,
        "post_is_substantial": post_is_substantial,
        "pre_has_notifiable_short": pre_has_notifiable_short,
        "post_has_notifiable_short": post_has_notifiable_short,
        "long_trigger_reasons": long_trigger_reasons,
        "short_trigger_reasons": short_trigger_reasons,
        "long_disclosure_required": long_disclosure_required,
        "short_disclosure_required": short_disclosure_required,
        "filing_required": filing_required,
        "di_form": di_form,
        "business_days_window": business_days_window,
        "filing_deadline_date": filing_deadline_date,
        "skipped_non_business_days": skipped_non_business_days,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [
            fact_pin_for(FACT_FILE),
            fact_pin_for("facts/hk_public_holidays.json"),
        ],
    }
    mcp_server._apply_holiday_coverage_guard(res, tuple(years_checked), coverage_years)
    return res


def handle_hk_cap571_doi_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")
    relevant_event_date = req_iso_date(arguments.get("relevant_event_date"), "relevant_event_date")
    holder_capacity = req_enum(
        arguments,
        "holder_capacity",
        HOLDER_CAPACITIES,
        default="substantial_shareholder",
    )
    holder_entity_type = req_enum(
        arguments,
        "holder_entity_type",
        HOLDER_ENTITY_TYPES,
        default="corporate",
    )
    is_initial_notification = req_bool(arguments, "is_initial_notification", default=False)
    issued_voting_shares = req_int(
        arguments,
        "issued_voting_shares",
        min_val=1,
        max_val=MAX_SHARE_COUNT,
    )
    pre_long_shares = req_int(
        arguments,
        "pre_long_shares",
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    post_long_shares = req_int(
        arguments,
        "post_long_shares",
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    pre_short_shares = req_int(
        arguments,
        "pre_short_shares",
        default=0,
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    post_short_shares = req_int(
        arguments,
        "post_short_shares",
        default=0,
        min_val=0,
        max_val=MAX_SHARE_COUNT,
    )
    nature_of_long_interest_changed = req_bool(
        arguments,
        "nature_of_long_interest_changed",
        default=False,
    )
    return eval_cap571_doi(
        relevant_event_date=relevant_event_date,
        holder_capacity=holder_capacity,
        holder_entity_type=holder_entity_type,
        is_initial_notification=is_initial_notification,
        issued_voting_shares=issued_voting_shares,
        pre_long_shares=pre_long_shares,
        post_long_shares=post_long_shares,
        pre_short_shares=pre_short_shares,
        post_short_shares=post_short_shares,
        nature_of_long_interest_changed=nature_of_long_interest_changed,
    )


HANDLERS = {"hk_cap571_doi_eval": handle_hk_cap571_doi_eval}
