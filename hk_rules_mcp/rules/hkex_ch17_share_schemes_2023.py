"""Clean-room HKEX Main Board Listing Rules Ch. 17 (eff. 2023-01-01) Share Schemes Evaluator."""

from __future__ import annotations

import datetime as dt
from calendar import monthrange
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
TOOL = "hk_hkex_ch17_share_schemes_eval"
FACT_FILE = "facts/hkex_ch17_share_schemes_2023.json"
RULE_ID = "hkex.ch17_share_schemes_2023"
VERIFICATION_TIER = "tier3_lean4_proved"

FIRST_DATE = "1990-01-01"
LAST_DATE = "2099-12-31"
MAX_SHARES = 10**15
MAX_VALUE_CENTS = 10**16
MAX_VESTING_MONTHS = 600

MODES = (
    "scheme_mandate",
    "individual_cap_12m",
    "connected_grant_17_04",
    "vesting_period",
)
INSTRUMENT_TYPES = ("share_option", "share_award")
GRANTEE_ROLES = (
    "executive_or_ned_director_or_ceo",
    "ined",
    "substantial_shareholder",
    "related_entity_participant",
    "service_provider",
)
GRANTEE_CATEGORIES = (
    "employee_participant",
    "related_entity_participant",
    "service_provider",
)
VESTING_EXCEPTIONS = (
    "none",
    "make_whole_new_joiner",
    "termination_death_disability_out_of_control",
    "performance_based_in_lieu_of_time",
    "admin_or_compliance_batch",
    "mixed_or_accelerated_even_12m",
    "total_vesting_plus_holding_gt_12m",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ch17_share_schemes_2023": "2023-01-01",
    "hkex_ch17_treasury_shares_2024": "2024-06-11",
}

MANDATE_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_treasury_denominator_le",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_proposed_monotone",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_refresh_3y_vs_pro_rata_no_indep",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_refresh_early_non_prorata_requires_indep",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.mandate_sp_sublimit_within_mandate",
)
INDIVIDUAL_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.individual_cap_1pct_exact_and_monotone",
)
CONNECTED_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_2023_removes_hk5m_exemption",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_legacy_hk5m_conjunctive",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_named_disclosure_mandatory",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.connected_ed_award_split_01pct_vs_1pct",
)
VESTING_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.vesting_12m_floor_and_non_employee_no_exception",
    "HKRules.Rules.HKEX.Ch17ShareSchemes2023.vesting_shorter_director_requires_remcom_view",
)

_COMMON_KEYS = frozenset({"mode", "grant_date", "issued_shares", "treasury_shares"})
_MANDATE_BASE_KEYS = frozenset(
    {"existing_scheme_shares_used", "proposed_grant_shares", "is_service_provider_grant", "is_refreshment"}
)
_MANDATE_SP_KEYS = frozenset({"service_provider_sublimit_shares", "service_provider_shares_used"})
_MANDATE_REFRESH_KEYS = frozenset({"last_mandate_date", "pro_rata_issue_unchanged_pct", "has_controlling_shareholder"})
_INDIVIDUAL_KEYS = frozenset({"trailing_12m_shares_granted", "proposed_grant_shares"})
_CONNECTED_BASE_KEYS = frozenset(
    {"grantee_role", "instrument_type", "trailing_12m_shares_granted", "proposed_grant_shares"}
)
_CONNECTED_AWARD_SPLIT_KEYS = frozenset({"trailing_12m_share_awards_granted"})
_CONNECTED_LEGACY_KEYS = frozenset({"aggregate_12m_value_cents"})
_VESTING_BASE_KEYS = frozenset(
    {
        "instrument_type",
        "grantee_category",
        "is_director_or_senior_management",
        "vesting_months",
        "vesting_exception",
        "scheme_document_permits_exception",
    }
)
_VESTING_REMCOM_KEYS = frozenset({"remuneration_committee_view_disclosed"})

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Clean-room HKEX Main Board Listing Rules Chapter 17 share scheme evaluator (eff. 2023-01-01; "
            "treasury share regime eff. 2024-06-11). Supports 4 discriminated modes using exact integer "
            "cross-multiplication (0 floats): scheme_mandate (10% cap, service provider sublimit, 3-year "
            "refreshment cycle, pro-rata exception), individual_cap_12m (1% rolling 12-month cap), "
            "connected_grant_17_04 (0.1% INED/substantial shareholder/director award caps, legacy pre-2023 "
            "HK$5M dual test vs post-2023 removal, and 0.1% related-entity/service-provider disclosure), "
            "and vesting_period (12-month floor, employee-only exceptions, and remuneration committee view)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "grant_date", "issued_shares", "treasury_shares"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode selector.",
                },
                "grant_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Grant or refreshment date in canonical YYYY-MM-DD format (no surrounding whitespace).",
                },
                "issued_shares": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARES,
                    "description": "Total issued shares of the relevant class inclusive of treasury shares.",
                },
                "treasury_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Treasury shares excluded from denominator on/after 2024-06-11 (must be 0 before 2024-06-11).",
                },
                "existing_scheme_shares_used": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Required in scheme_mandate: shares already used under the current scheme mandate.",
                },
                "proposed_grant_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Required in scheme_mandate, individual_cap_12m, connected_grant_17_04.",
                },
                "is_service_provider_grant": {
                    "type": "boolean",
                    "description": "Required in scheme_mandate: whether the grant is to a service provider.",
                },
                "service_provider_sublimit_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Required in scheme_mandate when is_service_provider_grant=true.",
                },
                "service_provider_shares_used": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Required in scheme_mandate when is_service_provider_grant=true.",
                },
                "is_refreshment": {
                    "type": "boolean",
                    "description": "Required in scheme_mandate: whether evaluating a mandate refreshment.",
                },
                "last_mandate_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Required in scheme_mandate when is_refreshment=true: adoption or last refreshment date.",
                },
                "pro_rata_issue_unchanged_pct": {
                    "type": "boolean",
                    "description": "Required in scheme_mandate when is_refreshment=true: MB LR 17.03C(1)(c) pro-rata exception.",
                },
                "has_controlling_shareholder": {
                    "type": "boolean",
                    "description": "Required in scheme_mandate when is_refreshment=true: determines abstaining party.",
                },
                "trailing_12m_shares_granted": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Required in individual_cap_12m and connected_grant_17_04: combined trailing 12-month "
                        "share options and share awards granted to the grantee (used for the 1% MB LR 17.03D cap "
                        "and the 0.1% MB LR 17.04(3) INED/substantial shareholder cap)."
                    ),
                },
                "trailing_12m_share_awards_granted": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": (
                        "Required in connected_grant_17_04 only for post-2023-01-01 executive_or_ned_director_or_ceo "
                        "share_award grants: trailing 12-month share awards only (excludes options) for the 0.1% "
                        "MB LR 17.04(2) cap. Must not exceed trailing_12m_shares_granted."
                    ),
                },
                "grantee_role": {
                    "type": "string",
                    "enum": list(GRANTEE_ROLES),
                    "description": "Required in connected_grant_17_04.",
                },
                "instrument_type": {
                    "type": "string",
                    "enum": list(INSTRUMENT_TYPES),
                    "description": "Required in connected_grant_17_04 and vesting_period.",
                },
                "aggregate_12m_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_VALUE_CENTS,
                    "description": "Required in connected_grant_17_04 only for pre-2023-01-01 INED/substantial shareholder option grants.",
                },
                "grantee_category": {
                    "type": "string",
                    "enum": list(GRANTEE_CATEGORIES),
                    "description": "Required in vesting_period.",
                },
                "is_director_or_senior_management": {
                    "type": "boolean",
                    "description": "Required in vesting_period.",
                },
                "vesting_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_VESTING_MONTHS,
                    "description": "Required in vesting_period: vesting duration in whole months.",
                },
                "vesting_exception": {
                    "type": "string",
                    "enum": list(VESTING_EXCEPTIONS),
                    "description": "Required in vesting_period.",
                },
                "scheme_document_permits_exception": {
                    "type": "boolean",
                    "description": "Required in vesting_period: whether the scheme document permits the shorter vesting exception.",
                },
                "remuneration_committee_view_disclosed": {
                    "type": "boolean",
                    "description": (
                        "Required in vesting_period when is_director_or_senior_management=true, vesting_months<12, "
                        "employee_participant, vesting_exception!=none, and scheme_document_permits_exception=true."
                    ),
                },
            },
        },
    }
]


def _strict_iso_date(arguments: dict[str, Any], key: str) -> dt.date:
    if key not in arguments or arguments[key] is None:
        raise ValueError(f"Missing required ISO date field: {key}")
    raw = arguments[key]
    if not isinstance(raw, str):
        raise ValueError(f"{key} must be a canonical YYYY-MM-DD string.")
    if raw != raw.strip():
        raise ValueError(f"{key} must not contain leading or trailing whitespace.")
    parsed = req_iso_date(raw, key)
    iso = parsed.isoformat()
    if iso != raw:
        raise ValueError(f"{key} must use canonical YYYY-MM-DD format.")
    if not (FIRST_DATE <= iso <= LAST_DATE):
        raise ValueError(f"{key} must be between {FIRST_DATE} and {LAST_DATE}.")
    return parsed


def _add_years(d: dt.date, years: int) -> dt.date:
    target_year = d.year + years
    last_day = monthrange(target_year, d.month)[1]
    return dt.date(target_year, d.month, min(d.day, last_day))


def _check_keys(arguments: dict[str, Any], allowed: frozenset[str], required: frozenset[str]) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = sorted(set(arguments.keys()) - allowed)
    if extra:
        raise ValueError(f"Unexpected or inactive parameter(s) for selected mode: {', '.join(extra)}")
    missing = sorted(k for k in required if k not in arguments or arguments[k] is None)
    if missing:
        raise ValueError(f"Missing required parameter(s) for selected mode: {', '.join(missing)}")


def _req_bool_explicit(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments or not isinstance(arguments[key], bool):
        raise ValueError(f"{key} must be a boolean.")
    return req_bool(arguments, key, default=False)


def _bps_floor_and_exact(numerator: int, denominator: int, bps_scale: int) -> tuple[int, bool]:
    scaled = numerator * bps_scale
    return scaled // denominator, (scaled % denominator == 0)


def eval_ch17_share_schemes(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    facts = load_fact_json(FACT_FILE)
    fact_module = str(facts["module"])
    rule_ref = str(facts["rule_ref"])
    bps_scale = int(facts["bps_scale"])
    cutoff_2023 = dt.date.fromisoformat(str(facts["effective_date_ch17_2023"]))
    cutoff_treasury = dt.date.fromisoformat(str(facts["effective_date_treasury_shares"]))

    mandate_cfg = facts["scheme_mandate"]
    mandate_limit_bps = int(mandate_cfg["limit_bps"])
    refresh_interval_years = int(mandate_cfg["refresh_interval_years"])

    indiv_cfg = facts["individual_limits"]
    general_12m_bps = int(indiv_cfg["general_12m_bps"])
    connected_12m_bps = int(indiv_cfg["connected_12m_bps"])
    legacy_hk5m_cents = int(indiv_cfg["legacy_pre_2023_hkd_cents"])

    min_vesting_months = int(facts["vesting"]["min_months"])

    mode = req_enum(arguments, "mode", MODES)
    grant_date = _strict_iso_date(arguments, "grant_date")
    issued_shares = req_int(arguments, "issued_shares", min_val=1, max_val=MAX_SHARES)
    treasury_shares = req_int(arguments, "treasury_shares", min_val=0, max_val=MAX_SHARES)

    ch17_2023_active = grant_date >= cutoff_2023
    treasury_active = grant_date >= cutoff_treasury
    if not treasury_active and treasury_shares > 0:
        raise ValueError("treasury_shares must be 0 before 2024-06-11 (treasury share regime effective date).")
    if treasury_shares >= issued_shares:
        raise ValueError("treasury_shares must be strictly less than issued_shares.")
    denominator = issued_shares - treasury_shares if treasury_active else issued_shares

    base: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "fact_module": fact_module,
        "rule_ref": rule_ref,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "grant_date": grant_date.isoformat(),
        "ch17_2023_regime_active": ch17_2023_active,
        "treasury_regime_active": treasury_active,
        "issued_shares": issued_shares,
        "treasury_shares": treasury_shares,
        "effective_denominator": denominator,
        "secondary_urls": list(facts["secondary_urls"]),
        "fact_pin": fact_pin_for(FACT_FILE),
    }

    if mode == "scheme_mandate":
        req_keys = set(_COMMON_KEYS | _MANDATE_BASE_KEYS)
        allowed_keys = set(req_keys)
        if not ("is_service_provider_grant" in arguments and "is_refreshment" in arguments):
            _check_keys(arguments, frozenset(allowed_keys), frozenset(req_keys))
        is_sp = _req_bool_explicit(arguments, "is_service_provider_grant")
        is_refresh = _req_bool_explicit(arguments, "is_refreshment")
        if is_sp:
            req_keys |= _MANDATE_SP_KEYS
            allowed_keys |= _MANDATE_SP_KEYS
        if is_refresh:
            req_keys |= _MANDATE_REFRESH_KEYS
            allowed_keys |= _MANDATE_REFRESH_KEYS
        _check_keys(arguments, frozenset(allowed_keys), frozenset(req_keys))

        if is_sp and not ch17_2023_active:
            raise ValueError("Service provider sublimit (MB LR 17.03B(2)) applies on or after 2023-01-01.")

        existing_used = req_int(arguments, "existing_scheme_shares_used", min_val=0, max_val=MAX_SHARES)
        proposed = req_int(arguments, "proposed_grant_shares", min_val=0, max_val=MAX_SHARES)
        total_used = existing_used + proposed
        mandate_cap_floor = (denominator * mandate_limit_bps) // bps_scale
        exceeds_mandate = total_used * bps_scale > mandate_limit_bps * denominator
        used_bps_floor, exact_ratio = _bps_floor_and_exact(total_used, denominator, bps_scale)

        sp_sublimit = 0
        sp_used = 0
        sp_total = 0
        sp_sublimit_exceeds_mandate = False
        exceeds_sp_sublimit = False
        if is_sp:
            sp_sublimit = req_int(arguments, "service_provider_sublimit_shares", min_val=0, max_val=MAX_SHARES)
            sp_used = req_int(arguments, "service_provider_shares_used", min_val=0, max_val=MAX_SHARES)
            if sp_used > existing_used:
                raise ValueError("service_provider_shares_used must not exceed existing_scheme_shares_used.")
            sp_total = sp_used + proposed
            sp_sublimit_exceeds_mandate = sp_sublimit * bps_scale > mandate_limit_bps * denominator
            exceeds_sp_sublimit = sp_total > sp_sublimit

        refresh_3yr_rule_active = is_refresh and ch17_2023_active
        next_ordinary_refresh_date = ""
        within_3yr_cycle = False
        pro_rata_exception = False
        refresh_requires_indep = False
        refresh_approval_path = "not_applicable"
        refresh_abstaining = "none"
        if is_refresh:
            last_mandate = _strict_iso_date(arguments, "last_mandate_date")
            if last_mandate > grant_date:
                raise ValueError("last_mandate_date must not be after grant_date.")
            raw_pro_rata = _req_bool_explicit(arguments, "pro_rata_issue_unchanged_pct")
            pro_rata_exception = raw_pro_rata if ch17_2023_active else False
            has_controlling = _req_bool_explicit(arguments, "has_controlling_shareholder")
            if ch17_2023_active:
                next_dt = _add_years(last_mandate, refresh_interval_years)
                next_ordinary_refresh_date = next_dt.isoformat()
                within_3yr_cycle = grant_date < next_dt
                if within_3yr_cycle and not pro_rata_exception:
                    refresh_requires_indep = True
                    refresh_approval_path = "independent_shareholders_approval"
                    refresh_abstaining = (
                        "controlling_shareholders_and_associates"
                        if has_controlling
                        else "directors_excl_ineds_ceo_and_associates"
                    )
                else:
                    refresh_approval_path = (
                        "ordinary_shareholders_pro_rata_exception"
                        if within_3yr_cycle
                        else "ordinary_shareholders_approval"
                    )
            else:
                refresh_approval_path = "pre_2023_ordinary_approval_30pct_cap_applies"

        base.update(
            {
                "existing_scheme_shares_used": existing_used,
                "proposed_grant_shares": proposed,
                "total_scheme_shares_after_grant": total_used,
                "mandate_limit_bps": mandate_limit_bps,
                "mandate_cap_shares_floor": mandate_cap_floor,
                "used_bps_floor": used_bps_floor,
                "exact_ratio_bps": exact_ratio,
                "exceeds_scheme_mandate": exceeds_mandate,
                "is_service_provider_grant": is_sp,
                "service_provider_sublimit_shares": sp_sublimit,
                "service_provider_shares_used": sp_used,
                "service_provider_total_after_grant": sp_total,
                "service_provider_sublimit_exceeds_mandate": sp_sublimit_exceeds_mandate,
                "exceeds_service_provider_sublimit": exceeds_sp_sublimit,
                "is_refreshment": is_refresh,
                "refresh_3yr_rule_active": refresh_3yr_rule_active,
                "next_ordinary_refresh_date": next_ordinary_refresh_date,
                "within_3yr_cycle": within_3yr_cycle,
                "pro_rata_issue_unchanged_pct": pro_rata_exception,
                "refresh_requires_independent_approval": refresh_requires_indep,
                "refresh_approval_path": refresh_approval_path,
                "refresh_abstaining_parties": refresh_abstaining,
                "grant_within_limits": (not exceeds_mandate)
                and (not sp_sublimit_exceeds_mandate)
                and (not exceeds_sp_sublimit),
                "lean_theorems": list(MANDATE_THEOREMS),
            }
        )
        return base

    if mode == "individual_cap_12m":
        req_keys = _COMMON_KEYS | _INDIVIDUAL_KEYS
        _check_keys(arguments, req_keys, req_keys)
        trailing = req_int(arguments, "trailing_12m_shares_granted", min_val=0, max_val=MAX_SHARES)
        proposed = req_int(arguments, "proposed_grant_shares", min_val=0, max_val=MAX_SHARES)
        total_12m = trailing + proposed
        cap_floor = (denominator * general_12m_bps) // bps_scale
        bps_floor, exact_ratio = _bps_floor_and_exact(total_12m, denominator, bps_scale)
        exceeds_1pct = total_12m * bps_scale > general_12m_bps * denominator
        base.update(
            {
                "trailing_12m_shares_granted": trailing,
                "proposed_grant_shares": proposed,
                "total_12m_shares": total_12m,
                "cap_bps": general_12m_bps,
                "cap_shares_floor": cap_floor,
                "individual_12m_bps_floor": bps_floor,
                "exact_ratio_bps": exact_ratio,
                "exceeds_1pct_cap": exceeds_1pct,
                "requires_shareholder_approval": exceeds_1pct,
                "abstaining_parties": "grantee_and_close_associates" if exceeds_1pct else "none",
                "lean_theorems": list(INDIVIDUAL_THEOREMS),
            }
        )
        return base

    if mode == "connected_grant_17_04":
        base_req = _COMMON_KEYS | _CONNECTED_BASE_KEYS
        if "grantee_role" not in arguments or "instrument_type" not in arguments:
            _check_keys(arguments, base_req, base_req)
        role = req_enum(arguments, "grantee_role", GRANTEE_ROLES)
        instrument = req_enum(arguments, "instrument_type", INSTRUMENT_TYPES)

        if not ch17_2023_active and instrument == "share_award":
            raise ValueError(
                "Pre-2023-01-01 Chapter 17 applied to share options only; share awards entered Ch. 17 on 2023-01-01."
            )
        needs_legacy_value = (
            (not ch17_2023_active)
            and instrument == "share_option"
            and role in ("ined", "substantial_shareholder")
        )
        needs_award_split = (
            ch17_2023_active
            and role == "executive_or_ned_director_or_ceo"
            and instrument == "share_award"
        )
        allowed = (
            base_req
            | (_CONNECTED_LEGACY_KEYS if needs_legacy_value else frozenset())
            | (_CONNECTED_AWARD_SPLIT_KEYS if needs_award_split else frozenset())
        )
        required = allowed
        _check_keys(arguments, allowed, required)

        trailing = req_int(arguments, "trailing_12m_shares_granted", min_val=0, max_val=MAX_SHARES)
        proposed = req_int(arguments, "proposed_grant_shares", min_val=0, max_val=MAX_SHARES)
        if needs_award_split:
            trailing_awards = req_int(
                arguments, "trailing_12m_share_awards_granted", min_val=0, max_val=MAX_SHARES
            )
            if trailing_awards > trailing:
                raise ValueError(
                    "trailing_12m_share_awards_granted must not exceed trailing_12m_shares_granted."
                )
        else:
            trailing_awards = 0
        total_12m = trailing + proposed
        total_12m_awards = (trailing_awards + proposed) if needs_award_split else 0
        cap_01pct_total = total_12m_awards if needs_award_split else total_12m
        bps_floor, exact_ratio = _bps_floor_and_exact(total_12m, denominator, bps_scale)
        exceeds_01pct = cap_01pct_total * bps_scale > connected_12m_bps * denominator
        exceeds_1pct = total_12m * bps_scale > general_12m_bps * denominator

        agg_value_cents = 0
        legacy_hk5m_removed = ch17_2023_active
        legacy_hk5m_exemption = False
        requires_ined = role in ("executive_or_ned_director_or_ceo", "ined", "substantial_shareholder")
        requires_named_disclosure = (
            requires_ined
            or exceeds_1pct
            or (ch17_2023_active and exceeds_01pct)
        )
        requires_sh_approval = False
        approval_trigger = "none"
        abstaining = "none"

        if ch17_2023_active:
            if role == "executive_or_ned_director_or_ceo":
                if instrument == "share_award" and exceeds_01pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_04_2"
                    abstaining = "grantee_associates_and_core_connected_persons"
                elif exceeds_1pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_03d"
                    abstaining = "grantee_and_close_associates"
            elif role in ("ined", "substantial_shareholder"):
                if exceeds_01pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_04_3"
                    abstaining = "grantee_associates_and_core_connected_persons"
            else:
                if exceeds_1pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_03d"
                    abstaining = "grantee_and_close_associates"
        else:
            if role in ("ined", "substantial_shareholder"):
                agg_value_cents = req_int(arguments, "aggregate_12m_value_cents", min_val=0, max_val=MAX_VALUE_CENTS)
                if exceeds_01pct and agg_value_cents > legacy_hk5m_cents:
                    requires_sh_approval = True
                    approval_trigger = "legacy_17_04_1_dual_test"
                    abstaining = "grantee_associates_and_core_connected_persons"
                elif exceeds_1pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_03d"
                    abstaining = "grantee_and_close_associates"
                elif exceeds_01pct:
                    legacy_hk5m_exemption = True
            else:
                if exceeds_1pct:
                    requires_sh_approval = True
                    approval_trigger = "mb_lr_17_03d"
                    abstaining = "grantee_and_close_associates"

        base.update(
            {
                "grantee_role": role,
                "instrument_type": instrument,
                "trailing_12m_shares_granted": trailing,
                "trailing_12m_share_awards_granted": trailing_awards,
                "proposed_grant_shares": proposed,
                "total_12m_shares": total_12m,
                "total_12m_awards_shares": total_12m_awards,
                "connected_cap_bps": connected_12m_bps,
                "general_cap_bps": general_12m_bps,
                "grant_12m_bps_floor": bps_floor,
                "exact_ratio_bps": exact_ratio,
                "exceeds_0_1pct_cap": exceeds_01pct,
                "exceeds_1pct_cap": exceeds_1pct,
                "aggregate_12m_value_cents": agg_value_cents,
                "legacy_hk5m_threshold_cents": legacy_hk5m_cents,
                "legacy_hk5m_threshold_removed": legacy_hk5m_removed,
                "legacy_hk5m_exemption_applied": legacy_hk5m_exemption,
                "requires_ined_approval": requires_ined,
                "requires_named_disclosure_in_announcement": requires_named_disclosure,
                "requires_shareholder_approval": requires_sh_approval,
                "approval_trigger": approval_trigger,
                "abstaining_parties": abstaining,
                "lean_theorems": list(CONNECTED_THEOREMS),
            }
        )
        return base

    # mode == "vesting_period"
    base_req = _COMMON_KEYS | _VESTING_BASE_KEYS
    for needed in (
        "instrument_type",
        "grantee_category",
        "is_director_or_senior_management",
        "vesting_months",
        "vesting_exception",
        "scheme_document_permits_exception",
    ):
        if needed not in arguments:
            _check_keys(arguments, base_req, base_req)
    instrument = req_enum(arguments, "instrument_type", INSTRUMENT_TYPES)
    grantee_cat = req_enum(arguments, "grantee_category", GRANTEE_CATEGORIES)
    is_dir_sm = _req_bool_explicit(arguments, "is_director_or_senior_management")
    vesting_months = req_int(arguments, "vesting_months", min_val=0, max_val=MAX_VESTING_MONTHS)
    vesting_exc = req_enum(arguments, "vesting_exception", VESTING_EXCEPTIONS)
    doc_permits = _req_bool_explicit(arguments, "scheme_document_permits_exception")

    needs_remcom = (
        ch17_2023_active
        and vesting_months < min_vesting_months
        and grantee_cat == "employee_participant"
        and vesting_exc != "none"
        and doc_permits
        and is_dir_sm
    )
    allowed = base_req | (_VESTING_REMCOM_KEYS if needs_remcom else frozenset())
    _check_keys(arguments, allowed, allowed)

    remcom_disclosed = _req_bool_explicit(arguments, "remuneration_committee_view_disclosed") if needs_remcom else False
    if not ch17_2023_active:
        min_req = 0
        exception_used = False
        compliant = True
        violation = "none"
    elif vesting_months >= min_vesting_months:
        min_req = min_vesting_months
        exception_used = False
        compliant = True
        violation = "none"
    elif grantee_cat != "employee_participant":
        min_req = min_vesting_months
        exception_used = False
        compliant = False
        violation = "shorter_vesting_only_for_employee_participants"
    elif vesting_exc == "none":
        min_req = min_vesting_months
        exception_used = False
        compliant = False
        violation = "missing_permitted_vesting_exception"
    elif not doc_permits:
        min_req = min_vesting_months
        exception_used = False
        compliant = False
        violation = "scheme_document_does_not_permit_exception"
    elif is_dir_sm and not remcom_disclosed:
        min_req = min_vesting_months
        exception_used = False
        compliant = False
        violation = "missing_remuneration_committee_view_disclosure"
    else:
        min_req = min_vesting_months
        exception_used = True
        compliant = True
        violation = "none"

    base.update(
        {
            "instrument_type": instrument,
            "grantee_category": grantee_cat,
            "is_director_or_senior_management": is_dir_sm,
            "vesting_months": vesting_months,
            "vesting_exception": vesting_exc,
            "scheme_document_permits_exception": doc_permits,
            "remuneration_committee_view_required": needs_remcom,
            "remuneration_committee_view_disclosed": remcom_disclosed,
            "min_vesting_rule_applicable": ch17_2023_active,
            "min_vesting_months_required": min_req,
            "exception_used": exception_used,
            "vesting_compliant": compliant,
            "violation_reason": violation,
            "lean_theorems": list(VESTING_THEOREMS),
        }
    )
    return base


HANDLERS = {
    TOOL: eval_ch17_share_schemes,
}
