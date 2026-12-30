"""Cap. 117 s. 45 Intra-Group Stamp Duty Relief & Proposed REIT Listing Waiver (2026-27 Budget)."""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap117_s45_reit_relief_2026.json"
HOLIDAYS_FACT_FILE = "facts/hk_public_holidays.json"
RULE_ID = "cap117.s45_reit_relief_2026"
VERIFICATION_TIER = "tier3_lean4_proved"
SCHEDULE_LABEL = "Cap. 117 s. 45 / REIT 2026-27 legislative schedule"

STATUTORY_SCOPE_NOTE = (
    "Cap. 117 s. 45 post-2026-02-25 reflects Stamp Duty (Amendment) (No. 3) Bill 2026 "
    "(pending enactment; retrospective effective date 2026-02-25). REIT waiver reflects "
    "LC Paper CB(1)1365/2026(06) (legislative proposal, bill targeted H1 2027, not yet enacted). "
    "30-day adjudication/notification deadlines apply Cap. 1 s. 71(1)(b) Sunday and pinned "
    "gazetted public-holiday rollover (use hk_deadline_penalty_eval with regime='cap117_stamping_30d' "
    "for T8+/Black Rainstorm severe-weather rollover). "
    "Cap. 112 UFE funds-of-one, digital assets, precious metals and commodities are covered by "
    "hk_ufe_fund_eval."
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap117_s45_bill3_2026_retrospective": "2026-02-25",
    "cap117_reit_proposal_cb1_1365_2026": "2026-11-06",
}

S45_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_threshold_is_9000",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_threshold_is_7500",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_relaxes_threshold_monotone",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_requires_separate_legal_personality",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_requires_share_capital",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_legacy_90pct_cliff",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_third_party_arrangement_blocks_relief",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_bill3_admits_non_share_capital_at_75pct",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_clawback_triggers_before_anniversary",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_no_clawback_on_or_after_anniversary",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_enacted_clawback_triggers_notification",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_rollover_lands_on_unblocked_day",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_duty_conservation",
    "HKRules.Rules.Cap117.S45ReitRelief2026.s45_enacted_and_projected_duty_conservation",
)

REIT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_pre_briefing_always_excluded",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_residential_always_excluded",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_already_listed_always_excluded",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_spv_95pct_cliff",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_enacted_duty_always_full",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_duty_conservation",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_projected_duty_conservation",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_omitted_listing_date_zero_projected_relief",
    "HKRules.Rules.Cap117.S45ReitRelief2026.reit_holding_end_anchored_to_execution_date",
)

LEAN_THEOREMS: tuple[str, ...] = S45_LEAN_THEOREMS + REIT_LEAN_THEOREMS

MODES: tuple[str, ...] = ("s45_intra_group", "reit_listing_waiver")
REIT_ASSET_KINDS: tuple[str, ...] = (
    "direct_non_residential_property",
    "spv_shares",
    "residential_property",
)
MAX_CENTS_BOUND = 10**15
MIN_YEAR = 1900
MAX_YEAR = 2100

_STRICT_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

_S45_KEYS: frozenset[str] = frozenset(
    {
        "has_issued_share_capital",
        "has_separate_legal_personality",
        "issued_share_capital_bps",
        "beneficial_interest_bps",
        "voting_rights_bps",
        "no_third_party_arrangement",
        "cessation_date",
        "notification_date",
    }
)
_REIT_KEYS: frozenset[str] = frozenset(
    {
        "is_prospective_sehk_listing_reit",
        "asset_kind",
        "spv_non_residential_asset_bps",
        "listing_date",
        "remains_listed_2yr",
        "holds_assets_2yr",
    }
)
_SHARED_KEYS: frozenset[str] = frozenset(
    {
        "mode",
        "execution_date",
        "stamp_duty_payable_cents",
    }
)
_ALLOWED_KEYS: frozenset[str] = _SHARED_KEYS | _S45_KEYS | _REIT_KEYS

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap117_s45_reit_relief_eval",
        "description": (
            "Evaluates Hong Kong Stamp Duty Ordinance (Cap. 117) 2026-27 Budget extensions: "
            "(1) s. 45 intra-group relief routing pre-2026-02-25 enacted 90% issued-share-capital "
            "law against the Stamp Duty (Amendment) (No. 3) Bill 2026 retrospective 75% "
            "associating-interest regime (separate legal personality, beneficial interest or voting "
            "rights, 2-year clawback, 30-day adjudication & cessation notification windows with "
            "Cap. 1 s. 71(1)(b) Sunday rollover, s. 45(7) Level 2 HK$5,000 fine), separating "
            "enacted statutory_duty_*_cents from Bill 3 projected_duty_*_cents; and (2) the proposed "
            "REIT non-residential stamp duty waiver per LC Paper CB(1)1365/2026(06) (not yet enacted; "
            "bill targeted H1 2027), covering briefing-date gating (>=2026-11-06), prospective SEHK "
            "listings, >=95% SPV non-residential share, residential exclusion, 6-month listing "
            "deadline, and 2-year holding/listing clawback, reporting enacted duty in full and "
            "proposal relief in projected_duty_*_cents. "
            "Note: Cap. 112 UFE funds-of-one, digital assets, precious metals and commodities are "
            "evaluated by hk_ufe_fund_eval."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "execution_date"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: 's45_intra_group' or 'reit_listing_waiver'.",
                },
                "execution_date": {
                    "type": "string",
                    "description": "Instrument execution / transfer date in strict YYYY-MM-DD format (1900..2100).",
                },
                "stamp_duty_payable_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "default": 0,
                    "description": "Baseline ad valorem stamp duty otherwise payable in integer HK cents.",
                },
                "has_issued_share_capital": {
                    "type": ["boolean", "null"],
                    "description": "s45 mode (required): True if transferor and transferee have issued share capital.",
                },
                "has_separate_legal_personality": {
                    "type": ["boolean", "null"],
                    "description": "s45 mode (required): True if bodies corporate have separate legal personality.",
                },
                "issued_share_capital_bps": {
                    "type": ["integer", "null"],
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "s45 mode: required when has_issued_share_capital=true; direct/indirect issued share capital held in bps (0..10000).",
                },
                "beneficial_interest_bps": {
                    "type": ["integer", "null"],
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "s45 mode: direct/indirect beneficial interest in bps (0..10000). At least one of beneficial_interest_bps or voting_rights_bps is required post-2026-02-25.",
                },
                "voting_rights_bps": {
                    "type": ["integer", "null"],
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "s45 mode: direct/indirect voting rights controlled in bps (0..10000). At least one of beneficial_interest_bps or voting_rights_bps is required post-2026-02-25.",
                },
                "no_third_party_arrangement": {
                    "type": ["boolean", "null"],
                    "description": "s45 mode (required): True if free of disqualifying s. 45(4) third-party arrangements.",
                },
                "cessation_date": {
                    "type": ["string", "null"],
                    "description": "s45 mode (optional): date association ceased in strict YYYY-MM-DD format.",
                },
                "notification_date": {
                    "type": ["string", "null"],
                    "description": "s45 mode (optional): date Collector notified of cessation (requires cessation_date).",
                },
                "is_prospective_sehk_listing_reit": {
                    "type": ["boolean", "null"],
                    "description": "reit mode (required): True if new REIT seeking SEHK listing (incl. dual/secondary).",
                },
                "asset_kind": {
                    "type": ["string", "null"],
                    "enum": [*REIT_ASSET_KINDS, None],
                    "description": "reit mode (required): 'direct_non_residential_property', 'spv_shares', or 'residential_property'.",
                },
                "spv_non_residential_asset_bps": {
                    "type": ["integer", "null"],
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "reit mode: required iff asset_kind='spv_shares'; non-residential asset share in bps.",
                },
                "listing_date": {
                    "type": ["string", "null"],
                    "description": "reit mode (optional): SEHK listing date in strict YYYY-MM-DD format; projected waiver remains 0 until confirmed within 6 months.",
                },
                "remains_listed_2yr": {
                    "type": ["boolean", "null"],
                    "description": "reit mode (required): True if REIT remains listed on SEHK for at least 2 years.",
                },
                "holds_assets_2yr": {
                    "type": ["boolean", "null"],
                    "description": "reit mode (required): True if transferred properties/SPV shares are held for at least 2 years.",
                },
            },
        },
    }
]


def _parse_strict_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or len(raw) != 10 or not _STRICT_ISO_RE.match(raw):
        raise ValueError(f"Field {field!r} must be an exact 10-character YYYY-MM-DD date.")
    parsed = req_iso_date(raw, field)
    if parsed.year < MIN_YEAR or parsed.year > MAX_YEAR:
        raise ValueError(f"Field {field!r} year must be between {MIN_YEAR} and {MAX_YEAR}.")
    return parsed


def _add_days_cap1_rollover(d: dt.date, days: int, holiday_dates: frozenset[dt.date]) -> dt.date:
    raw = d + dt.timedelta(days=days)
    cur = raw
    for _ in range(366):
        if cur.weekday() == 6 or cur in holiday_dates:
            cur += dt.timedelta(days=1)
        else:
            return cur
    return raw


def _add_years_clamp(d: dt.date, years: int) -> dt.date:
    y = d.year + years
    max_d = calendar.monthrange(y, d.month)[1]
    return dt.date(y, d.month, min(d.day, max_d))


def _add_months_clamp(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    y = total // 12
    m = (total % 12) + 1
    max_d = calendar.monthrange(y, m)[1]
    return dt.date(y, m, min(d.day, max_d))


def _require_bool_no_default(arguments: dict[str, Any], key: str, mode: str) -> bool:
    val = arguments.get(key)
    if not isinstance(val, bool):
        raise ValueError(f"Field {key!r} is required and must be a boolean in {mode!r} mode.")
    return val


def _parse_opt_int_bps(arguments: dict[str, Any], key: str, denom_bps: int) -> int | None:
    val = arguments.get(key)
    if val is None:
        return None
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {key!r} must be an integer between 0 and {denom_bps}.")
    if val < 0 or val > denom_bps:
        raise ValueError(f"Field {key!r} must be between 0 and {denom_bps}.")
    return val


def _check_no_extra_keys(arguments: dict[str, Any]) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if extra:
        raise ValueError(f"Unknown input field(s): {', '.join(extra)}.")


def eval_cap117_s45_reit_relief(arguments: dict[str, Any]) -> dict[str, Any]:
    _check_no_extra_keys(arguments)
    mode = req_enum(arguments, "mode", MODES)
    exec_dt = _parse_strict_iso_date(arguments.get("execution_date"), "execution_date")
    duty_cents = req_int(arguments, "stamp_duty_payable_cents", default=0, min_val=0, max_val=MAX_CENTS_BOUND)

    params = load_fact_json(FACT_FILE)
    from hk_rules_mcp import mcp_server

    holidays_map = mcp_server.load_holidays()
    coverage_years = mcp_server.load_holiday_coverage_years()
    holiday_dates = frozenset(dt.date.fromisoformat(k) for k in holidays_map.keys())
    denom_bps = int(params["rates_denominator_bps"])
    eff_dates = params["effective_dates"]
    s45_bill3_cutoff = _parse_strict_iso_date(eff_dates["s45_bill3_2026_retrospective"], "s45_bill3_2026_retrospective")
    reit_prop_cutoff = _parse_strict_iso_date(eff_dates["reit_proposal_panel_briefing"], "reit_proposal_panel_briefing")

    s45_cfg = params["s45_intra_group"]
    legacy_thr = int(s45_cfg["legacy_association_threshold_bps"])
    bill3_thr = int(s45_cfg["bill3_2026_association_threshold_bps"])
    adj_days = int(s45_cfg["adjudication_window_days"])
    claw_years = int(s45_cfg["clawback_years"])
    notif_days = int(s45_cfg["cessation_notification_days"])
    level2_fine_cents = int(s45_cfg["failure_to_notify_level2_max_fine_cents"])

    reit_cfg = params["reit_listing_waiver_proposal"]
    spv_min_bps = int(reit_cfg["spv_min_non_residential_asset_bps"])
    list_months = int(reit_cfg["listing_deadline_months"])
    hold_years = int(reit_cfg["property_holding_years_from_transfer"])
    list_hold_years = int(reit_cfg["post_listing_maintenance_years"])

    if mode == "s45_intra_group":
        for k in sorted(_REIT_KEYS):
            if arguments.get(k) is not None:
                raise ValueError(f"REIT field {k!r} must be omitted/null in 's45_intra_group' mode.")
        has_cap = _require_bool_no_default(arguments, "has_issued_share_capital", mode)
        has_sep = _require_bool_no_default(arguments, "has_separate_legal_personality", mode)
        no_third = _require_bool_no_default(arguments, "no_third_party_arrangement", mode)
        cap_bps_opt = _parse_opt_int_bps(arguments, "issued_share_capital_bps", denom_bps)
        ben_bps_opt = _parse_opt_int_bps(arguments, "beneficial_interest_bps", denom_bps)
        vote_bps_opt = _parse_opt_int_bps(arguments, "voting_rights_bps", denom_bps)

        if has_cap and cap_bps_opt is None:
            raise ValueError("Field 'issued_share_capital_bps' is required when 'has_issued_share_capital' is true.")
        if not has_cap and cap_bps_opt is not None and cap_bps_opt > 0:
            raise ValueError(
                "Contradictory inputs: 'issued_share_capital_bps' cannot be positive "
                "when 'has_issued_share_capital' is false."
            )

        is_legacy = exec_dt < s45_bill3_cutoff
        if not is_legacy and ben_bps_opt is None and vote_bps_opt is None:
            raise ValueError(
                "At least one of 'beneficial_interest_bps' or 'voting_rights_bps' is required "
                "for post-2026-02-25 Bill 3 evaluation."
            )

        cap_bps = cap_bps_opt if cap_bps_opt is not None else 0
        ben_bps = ben_bps_opt if ben_bps_opt is not None else 0
        vote_bps = vote_bps_opt if vote_bps_opt is not None else 0

        raw_cess = arguments.get("cessation_date")
        raw_notif = arguments.get("notification_date")
        cess_dt = _parse_strict_iso_date(raw_cess, "cessation_date") if raw_cess is not None else None
        notif_dt = _parse_strict_iso_date(raw_notif, "notification_date") if raw_notif is not None else None

        if cess_dt is not None and cess_dt < exec_dt:
            raise ValueError("Chronological error: 'cessation_date' must be on or after 'execution_date'.")
        if cess_dt is None and notif_dt is not None:
            raise ValueError("Field 'notification_date' requires 'cessation_date' to be provided.")
        if cess_dt is not None and notif_dt is not None and notif_dt < cess_dt:
            raise ValueError("Chronological error: 'notification_date' must be on or after 'cessation_date'.")

        threshold_bps = legacy_thr if is_legacy else bill3_thr
        regime_label = "cap117_s45_legacy_90pct" if is_legacy else "cap117_s45_bill3_2026_75pct"
        leg_status = "enacted" if is_legacy else "bill_pending_enactment_retrospective_20260225"

        raw_adj_due = exec_dt + dt.timedelta(days=adj_days)
        adj_due = _add_days_cap1_rollover(exec_dt, adj_days, holiday_dates)
        years_checked = [raw_adj_due.year, adj_due.year]
        claw_end = _add_years_clamp(exec_dt, claw_years)

        enacted_eligible = no_third and has_sep and has_cap and (cap_bps >= legacy_thr)
        enacted_clawback = enacted_eligible and (cess_dt is not None) and (cess_dt < claw_end)
        enacted_relieved = duty_cents if (enacted_eligible and not enacted_clawback) else 0
        enacted_due = duty_cents - enacted_relieved

        if is_legacy:
            eligible = enacted_eligible
            clawback = enacted_clawback
            projected_relieved = enacted_relieved
            projected_due = enacted_due
        else:
            eligible = no_third and has_sep and ((ben_bps >= bill3_thr) or (vote_bps >= bill3_thr))
            clawback = eligible and (cess_dt is not None) and (cess_dt < claw_end)
            projected_relieved = duty_cents if (eligible and not clawback) else 0
            projected_due = duty_cents - projected_relieved

        any_clawback = enacted_clawback or clawback
        if any_clawback and cess_dt is not None:
            raw_notif_due = cess_dt + dt.timedelta(days=notif_days)
            notif_due: dt.date | None = _add_days_cap1_rollover(cess_dt, notif_days, holiday_dates)
            years_checked.extend([raw_notif_due.year, notif_due.year])
        else:
            notif_due = None
        notif_on_time: bool | None = (notif_dt <= notif_due) if (notif_due is not None and notif_dt is not None) else None
        level2_exposed = notif_on_time is False
        max_fine = level2_fine_cents if level2_exposed else 0
        enacted_level2_exposed = enacted_clawback and (notif_on_time is False)
        enacted_max_fine = level2_fine_cents if enacted_level2_exposed else 0

        reason: str | None
        if not no_third:
            reason = "s45_third_party_arrangement_disqualified"
        elif is_legacy:
            if not has_sep:
                reason = "s45_no_separate_legal_personality"
            elif not has_cap:
                reason = "s45_legacy_requires_issued_share_capital"
            elif cap_bps < legacy_thr:
                reason = "s45_below_90pct_share_capital_threshold"
            elif clawback:
                reason = "s45_ceased_association_within_2_years_clawback"
            else:
                reason = None
        else:
            if not has_sep:
                reason = "s45_no_separate_legal_personality"
            elif any_clawback:
                reason = "s45_ceased_association_within_2_years_clawback"
            elif ben_bps < bill3_thr and vote_bps < bill3_thr:
                reason = "s45_below_75pct_associating_interest_threshold"
            else:
                reason = None

        res: dict[str, Any] = {
            "ok": True,
            "rule_id": RULE_ID,
            "verification_tier": VERIFICATION_TIER,
            "mode": mode,
            "execution_date": exec_dt.isoformat(),
            "regime_label": regime_label,
            "legislative_status": leg_status,
            "stamp_duty_payable_cents": duty_cents,
            "statutory_duty_relieved_cents": enacted_relieved,
            "statutory_duty_due_cents": enacted_due,
            "projected_duty_relieved_cents": projected_relieved,
            "projected_duty_due_cents": projected_due,
            "primary_disqualification_reason": reason,
            "s45_association_threshold_bps": threshold_bps,
            "s45_requires_issued_share_capital": is_legacy,
            "s45_eligible_at_execution": eligible,
            "s45_enacted_eligible_at_execution": enacted_eligible,
            "s45_adjudication_deadline_date": adj_due.isoformat(),
            "s45_clawback_end_date": claw_end.isoformat(),
            "s45_clawback_triggered": any_clawback,
            "s45_enacted_clawback_triggered": enacted_clawback,
            "s45_cessation_date": cess_dt.isoformat() if cess_dt is not None else None,
            "s45_notification_due_date": notif_due.isoformat() if notif_due is not None else None,
            "s45_notification_date": notif_dt.isoformat() if notif_dt is not None else None,
            "s45_notification_on_time": notif_on_time,
            "s45_level2_fine_exposed": level2_exposed,
            "s45_failure_to_notify_max_fine_cents": max_fine,
            "s45_enacted_level2_fine_exposed": enacted_level2_exposed,
            "s45_enacted_failure_to_notify_max_fine_cents": enacted_max_fine,
            "reit_proposal_published_on_or_after": None,
            "reit_spv_min_non_residential_bps": None,
            "reit_waiver_eligible_at_transfer": None,
            "reit_listing_deadline_date": None,
            "reit_listing_date": None,
            "reit_listing_within_6m": None,
            "reit_holding_period_ends_date": None,
            "reit_listing_period_ends_date": None,
            "reit_clawback_triggered": None,
            "statutory_scope_note": STATUTORY_SCOPE_NOTE,
            "lean_theorems": list(S45_LEAN_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAYS_FACT_FILE)],
        }
        guarded = apply_schedule_coverage_guard(
            res,
            fact_file=FACT_FILE,
            governing_date=exec_dt.isoformat(),
            schedule_label=SCHEDULE_LABEL,
        )
        mcp_server._apply_holiday_coverage_guard(guarded, tuple(sorted(set(years_checked))), coverage_years)
        if not guarded["schedule_coverage_complete"] or not guarded["holiday_coverage_complete"]:
            guarded["lean_theorems"] = []
        return guarded

    # mode == "reit_listing_waiver"
    for k in sorted(_S45_KEYS):
        if arguments.get(k) is not None:
            raise ValueError(f"s. 45 field {k!r} must be omitted/null in 'reit_listing_waiver' mode.")
    is_prosp = _require_bool_no_default(arguments, "is_prospective_sehk_listing_reit", mode)
    asset_kind = req_enum(arguments, "asset_kind", REIT_ASSET_KINDS)
    rem_listed = _require_bool_no_default(arguments, "remains_listed_2yr", mode)
    holds_2yr = _require_bool_no_default(arguments, "holds_assets_2yr", mode)

    raw_spv_bps = arguments.get("spv_non_residential_asset_bps")
    if asset_kind == "spv_shares":
        if raw_spv_bps is None:
            raise ValueError(
                "Field 'spv_non_residential_asset_bps' is required as an integer when 'asset_kind' is 'spv_shares'."
            )
        spv_bps = req_int(arguments, "spv_non_residential_asset_bps", min_val=0, max_val=denom_bps)
    else:
        if raw_spv_bps is not None:
            raise ValueError(
                "Field 'spv_non_residential_asset_bps' must be omitted/null unless 'asset_kind' is 'spv_shares'."
            )
        spv_bps = 0

    raw_list_dt = arguments.get("listing_date")
    list_dt = _parse_strict_iso_date(raw_list_dt, "listing_date") if raw_list_dt is not None else None
    if list_dt is not None and list_dt < exec_dt:
        raise ValueError("Chronological error: 'listing_date' must be on or after 'execution_date'.")

    published = exec_dt >= reit_prop_cutoff
    if not published or not is_prosp:
        eligible = False
    elif asset_kind == "direct_non_residential_property":
        eligible = True
    elif asset_kind == "spv_shares":
        eligible = spv_bps >= spv_min_bps
    else:
        eligible = False

    list_due = _add_months_clamp(exec_dt, list_months)
    within_6m: bool | None = (list_dt <= list_due) if list_dt is not None else None
    missed_6m = within_6m is False
    clawback = eligible and (missed_6m or ((within_6m is True) and ((not rem_listed) or (not holds_2yr))))
    hold_end = _add_years_clamp(exec_dt, hold_years) if (eligible and (within_6m is True) and not clawback) else None
    list_hold_end = (
        _add_years_clamp(list_dt, list_hold_years)
        if (eligible and (within_6m is True) and not clawback and list_dt is not None)
        else None
    )
    enacted_relieved = 0
    enacted_due = duty_cents
    projected_relieved = duty_cents if (eligible and (within_6m is True) and not clawback) else 0
    projected_due = duty_cents - projected_relieved

    if not published:
        reason = "reit_transfer_precedes_proposal_briefing_date"
    elif not is_prosp:
        reason = "reit_not_prospective_sehk_listing"
    elif asset_kind == "residential_property":
        reason = "reit_residential_property_excluded"
    elif asset_kind == "spv_shares" and spv_bps < spv_min_bps:
        reason = "reit_spv_below_95pct_non_residential"
    elif list_dt is None:
        reason = "reit_listing_date_pending_6_month_confirmation"
    elif missed_6m:
        reason = "reit_listing_missed_6_month_deadline"
    elif not rem_listed:
        reason = "reit_delisted_within_2_years_clawback"
    elif not holds_2yr:
        reason = "reit_asset_disposed_within_2_years_clawback"
    else:
        reason = None

    res = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "execution_date": exec_dt.isoformat(),
        "regime_label": "cap117_reit_waiver_proposal_cb1_1365_2026",
        "legislative_status": "legislative_proposal_not_yet_enacted",
        "stamp_duty_payable_cents": duty_cents,
        "statutory_duty_relieved_cents": enacted_relieved,
        "statutory_duty_due_cents": enacted_due,
        "projected_duty_relieved_cents": projected_relieved,
        "projected_duty_due_cents": projected_due,
        "primary_disqualification_reason": reason,
        "s45_association_threshold_bps": None,
        "s45_requires_issued_share_capital": None,
        "s45_eligible_at_execution": None,
        "s45_enacted_eligible_at_execution": None,
        "s45_adjudication_deadline_date": None,
        "s45_clawback_end_date": None,
        "s45_clawback_triggered": None,
        "s45_enacted_clawback_triggered": None,
        "s45_cessation_date": None,
        "s45_notification_due_date": None,
        "s45_notification_date": None,
        "s45_notification_on_time": None,
        "s45_level2_fine_exposed": None,
        "s45_failure_to_notify_max_fine_cents": None,
        "s45_enacted_level2_fine_exposed": None,
        "s45_enacted_failure_to_notify_max_fine_cents": None,
        "reit_proposal_published_on_or_after": published,
        "reit_spv_min_non_residential_bps": spv_min_bps,
        "reit_waiver_eligible_at_transfer": eligible,
        "reit_listing_deadline_date": list_due.isoformat(),
        "reit_listing_date": list_dt.isoformat() if list_dt is not None else None,
        "reit_listing_within_6m": within_6m,
        "reit_holding_period_ends_date": hold_end.isoformat() if hold_end is not None else None,
        "reit_listing_period_ends_date": list_hold_end.isoformat() if list_hold_end is not None else None,
        "reit_clawback_triggered": clawback,
        "statutory_scope_note": STATUTORY_SCOPE_NOTE,
        "lean_theorems": list(REIT_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    guarded = apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=exec_dt.isoformat(),
        schedule_label=SCHEDULE_LABEL,
    )
    if not guarded["schedule_coverage_complete"]:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {
    "hk_cap117_s45_reit_relief_eval": eval_cap117_s45_reit_relief,
}
