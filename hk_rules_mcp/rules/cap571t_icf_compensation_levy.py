"""Clean-room HK Cap. 571T / Cap. 571AC / Cap. 571AB Investor Compensation Fund evaluator (?packs=securities)."""

from __future__ import annotations

import calendar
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
FACT_FILE = "facts/cap571t_icf_compensation_levy.json"
RULE_ID = "sfc.cap571t.icf_compensation_levy"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.IcfCompensationLevy.compensation_cap_cutoff_2020_01_01",
    "HKRules.Rules.SFC.IcfCompensationLevy.stock_connect_northbound_coverage_cutoff",
    "HKRules.Rules.SFC.IcfCompensationLevy.excluded_claimant_receives_zero",
    "HKRules.Rules.SFC.IcfCompensationLevy.payable_bounded_by_cap_and_loss",
    "HKRules.Rules.SFC.IcfCompensationLevy.loss_conservation_exact",
    "HKRules.Rules.SFC.IcfCompensationLevy.dual_asset_class_doubles_single_cap",
    "HKRules.Rules.SFC.IcfCompensationLevy.payable_monotone_in_loss",
    "HKRules.Rules.SFC.IcfCompensationLevy.levy_trigger_cutoff_and_hysteresis",
    "HKRules.Rules.SFC.IcfCompensationLevy.levy_suspension_threshold_strictly_exceeds_reinstatement",
    "HKRules.Rules.SFC.IcfCompensationLevy.levy_exemption_2005_cutoff_and_payable_zero",
    "HKRules.Rules.SFC.IcfCompensationLevy.securities_levy_rounding_and_monotonic",
    "HKRules.Rules.SFC.IcfCompensationLevy.claim_window_notice_vs_no_notice_exact",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "sfo_commencement": "2003-04-01",
    "cap571ab_levy_exemption_2005": "2005-12-19",
    "cap571t_ac_ab_2019_amendments": "2020-01-01",
}

PRODUCT_CHANNELS: tuple[str, ...] = (
    "hk_sehk_securities",
    "hk_hkfe_futures",
    "hk_securities_and_futures",
    "stock_connect_northbound_securities",
    "stock_connect_southbound_securities",
    "otc_non_exchange_product",
)

CLAIMANT_STATUSES: tuple[str, ...] = (
    "qualifying_retail_client",
    "excluded_licensed_or_afi",
)

MAX_AMOUNT_CENTS = 10**15
MAX_CONTRACTS = 10**9
MIN_YEAR = 1900
MAX_YEAR = 2100

_PROPERTIES: dict[str, Any] = {
    "default_date": {
        "type": "string",
        "format": "date",
        "description": (
            "Intermediary default date in YYYY-MM-DD format (>= 2003-04-01 SFO commencement, up to 2100-12-31). "
            "2020-01-01 activates L.N. 130/132 of 2019 compensation limits and Northbound coverage."
        ),
    },
    "levy_assessment_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": (
            "Optional Cap. 571AB levy/NAV assessment date (YYYY-MM-DD, >= 2003-04-01). "
            "Defaults to default_date when omitted or null. 2005-12-19 activates G.N. 5808 exemption; "
            "2020-01-01 activates L.N. 131 of 2019 NAV trigger thresholds and Northbound levy."
        ),
    },
    "product_channel": {
        "type": "string",
        "enum": list(PRODUCT_CHANNELS),
        "description": (
            "Product market channel under Cap. 571T s. 2: hk_sehk_securities, hk_hkfe_futures, "
            "hk_securities_and_futures, stock_connect_northbound_securities (from 2020-01-01), "
            "stock_connect_southbound_securities (not covered), or otc_non_exchange_product (not covered)."
        ),
    },
    "claimant_status": {
        "type": "string",
        "enum": list(CLAIMANT_STATUSES),
        "default": "qualifying_retail_client",
        "description": (
            "Cap. 571T s. 2 qualifying-client status: qualifying_retail_client or "
            "excluded_licensed_or_afi (LCs, AFIs, exchanges, clearing houses, ATS, insurers, CIS, govts)."
        ),
    },
    "securities_loss_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Claimed pecuniary loss on securities in integer HK cents.",
    },
    "futures_loss_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Claimed pecuniary loss on futures contracts in integer HK cents.",
    },
    "notice_published": {
        "type": "boolean",
        "default": False,
        "description": "True if a Cap. 571T s. 3(1) notice inviting claims was published.",
    },
    "notice_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": "Publication date (YYYY-MM-DD) of the Cap. 571T s. 3(1) notice inviting claims.",
    },
    "notice_closing_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": (
            "Closing date (YYYY-MM-DD) specified in the notice inviting claims (must be >= notice_date; "
            "periods shorter than 3 months are flagged non-compliant with effective_deadline_date=null and "
            "claim_timeliness_checked=false. When omitted, effective_deadline_date=null; claims lodged "
            "<= notice_date + 3m are guaranteed timely while later dates remain unchecked)."
        ),
    },
    "awareness_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": "Date (YYYY-MM-DD) claimant first became aware of default (Cap. 571T s. 4(3)(b) 6-month clock).",
    },
    "claim_lodged_date": {
        "type": ["string", "null"],
        "format": "date",
        "default": None,
        "description": "Actual or proposed claim lodging date (YYYY-MM-DD) to test Cap. 571T s. 4(4) timeliness.",
    },
    "icf_nav_cents": {
        "type": ["integer", "null"],
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": None,
        "description": (
            "Optional Investor Compensation Fund net asset value in integer HK cents for Cap. 571AB ss. 25-26 "
            "triggers. When omitted/null, returns levy_nav_checked=false and levy_trigger_action='not_evaluated'."
        ),
    },
    "exemption_notice_active": {
        "type": "boolean",
        "default": True,
        "description": "True if a Cap. 571AB s. 25 exemption notice (incl. s. 27 continuing G.N. 5808 of 2005) is in effect.",
    },
    "securities_consideration_cents": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_AMOUNT_CENTS,
        "default": 0,
        "description": "Transaction consideration for securities in integer HK cents (Cap. 571AB s. 4 0.002% per side).",
    },
    "standard_futures_contracts": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CONTRACTS,
        "default": 0,
        "description": "Number of standard futures contracts (Cap. 571AB s. 9 HK$0.50 per side).",
    },
    "mini_futures_contracts": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CONTRACTS,
        "default": 0,
        "description": "Number of mini-HSI/HCEI futures or mini-HSI option contracts (Cap. 571AB s. 10 HK$0.10 per side).",
    },
    "stock_futures_contracts": {
        "type": "integer",
        "minimum": 0,
        "maximum": MAX_CONTRACTS,
        "default": 0,
        "description": "Number of stock futures contracts or options thereon (Cap. 571AB s. 11 HK$0.10 per side).",
    },
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571t_icf_eval",
        "description": (
            "Evaluates Hong Kong Investor Compensation Fund rules under Cap. 571T (Claims), "
            "Cap. 571AC (Compensation Limits: HK$150k pre-2020 vs HK$500k from 2020-01-01 per asset class), "
            "Stock Connect Northbound coverage, 3-month notice / 6-month awareness claim windows, "
            "and Cap. 571AB (Levy rates & ss. 25-27 suspension/reinstatement NAV triggers)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": _PROPERTIES,
            "required": ["default_date", "product_channel"],
            "additionalProperties": False,
        },
    }
]


def _req_bounded_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or raw != raw.strip():
        raise ValueError(f"Field '{field}' must be an ISO YYYY-MM-DD date string.")
    parsed = req_iso_date(raw, field)
    if parsed.isoformat() != raw:
        raise ValueError(f"Field '{field}' must use canonical YYYY-MM-DD format.")
    if not (MIN_YEAR <= parsed.year <= MAX_YEAR):
        raise ValueError(f"Field '{field}' year must be between {MIN_YEAR} and {MAX_YEAR}.")
    return parsed


def _opt_bounded_iso_date(arguments: dict[str, Any], field: str) -> dt.date | None:
    if field not in arguments or arguments[field] is None:
        return None
    return _req_bounded_iso_date(arguments[field], field)


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    year = total // 12
    month = (total % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return dt.date(year, month, day)


def _eval_cap571t_icf(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown_keys = sorted(set(arguments.keys()) - set(_PROPERTIES.keys()))
    if unknown_keys:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown_keys)}.")
    for fname, spec in _PROPERTIES.items():
        schema_type = spec.get("type")
        allows_null = isinstance(schema_type, list) and "null" in schema_type
        if not allows_null and fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field '{fname}' cannot be null.")

    facts = load_fact_json(FACT_FILE)
    sfo_commencement = _req_bounded_iso_date(facts["sfo_commencement_date"], "sfo_commencement_date")
    exemption_2005_cutoff = _req_bounded_iso_date(facts["levy_exemption_2005_cutoff_date"], "levy_exemption_2005_cutoff_date")
    amend_2019_cutoff = _req_bounded_iso_date(facts["amendments_2019_cutoff_date"], "amendments_2019_cutoff_date")

    limits = facts["compensation_limits"]
    windows = facts["claim_windows"]
    triggers = facts["levy_triggers"]
    rates = facts["levy_rates"]

    pre_2020_cap = int(limits["pre_2020_per_asset_cap_cents"])
    post_2020_cap = int(limits["post_2020_per_asset_cap_cents"])
    notice_min_months = int(windows["notice_min_months"])
    no_notice_months = int(windows["no_notice_awareness_months"])
    pre_2020_susp_nav = int(triggers["pre_2020_suspension_nav_cents"])
    pre_2020_rein_nav = int(triggers["pre_2020_reinstatement_nav_cents"])
    post_2020_susp_nav = int(triggers["post_2020_suspension_nav_cents"])
    post_2020_rein_nav = int(triggers["post_2020_reinstatement_nav_cents"])
    s25_lead_months = int(triggers["s25_exemption_min_lead_months"])
    s26_lead_months = int(triggers["s26_termination_min_lead_months"])
    sec_rate_num = int(rates["securities_rate_numerator"])
    sec_rate_den = int(rates["securities_rate_denominator"])
    std_fut_cents = int(rates["standard_futures_per_side_cents"])
    mini_fut_cents = int(rates["mini_futures_per_side_cents"])
    stock_fut_cents = int(rates["stock_futures_per_side_cents"])

    default_date = _req_bounded_iso_date(arguments.get("default_date"), "default_date")
    levy_assessment_date_opt = _opt_bounded_iso_date(arguments, "levy_assessment_date")
    levy_assessment_date = levy_assessment_date_opt if levy_assessment_date_opt is not None else default_date
    product_channel = req_enum(arguments, "product_channel", PRODUCT_CHANNELS)
    claimant_status = req_enum(arguments, "claimant_status", CLAIMANT_STATUSES, default="qualifying_retail_client")
    securities_loss_cents = req_int(arguments, "securities_loss_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    futures_loss_cents = req_int(arguments, "futures_loss_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    notice_published = req_bool(arguments, "notice_published", default=False)
    notice_date = _opt_bounded_iso_date(arguments, "notice_date")
    notice_closing_date = _opt_bounded_iso_date(arguments, "notice_closing_date")
    awareness_date = _opt_bounded_iso_date(arguments, "awareness_date")
    claim_lodged_date = _opt_bounded_iso_date(arguments, "claim_lodged_date")
    if "icf_nav_cents" not in arguments or arguments["icf_nav_cents"] is None:
        icf_nav_cents: int | None = None
    else:
        icf_nav_cents = req_int(arguments, "icf_nav_cents", min_val=0, max_val=MAX_AMOUNT_CENTS)
    exemption_notice_active = req_bool(arguments, "exemption_notice_active", default=True)
    securities_consideration_cents = req_int(
        arguments, "securities_consideration_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS
    )
    standard_futures_contracts = req_int(
        arguments, "standard_futures_contracts", default=0, min_val=0, max_val=MAX_CONTRACTS
    )
    mini_futures_contracts = req_int(
        arguments, "mini_futures_contracts", default=0, min_val=0, max_val=MAX_CONTRACTS
    )
    stock_futures_contracts = req_int(
        arguments, "stock_futures_contracts", default=0, min_val=0, max_val=MAX_CONTRACTS
    )

    if default_date < sfo_commencement:
        raise ValueError("Field 'default_date' must be on or after '2003-04-01' (SFO commencement).")
    if levy_assessment_date < sfo_commencement:
        raise ValueError("Field 'levy_assessment_date' must be on or after '2003-04-01' (SFO commencement).")
    if notice_published and notice_date is None:
        raise ValueError("Field 'notice_date' is required when 'notice_published' is true.")
    if notice_published and awareness_date is not None:
        raise ValueError("Field 'awareness_date' cannot be provided when 'notice_published' is true.")
    if not notice_published and notice_date is not None:
        raise ValueError("Field 'notice_date' cannot be provided when 'notice_published' is false.")
    if not notice_published and notice_closing_date is not None:
        raise ValueError("Field 'notice_closing_date' cannot be provided when 'notice_published' is false.")
    if notice_date is not None and notice_date < default_date:
        raise ValueError("Field 'notice_date' must be on or after 'default_date'.")
    if awareness_date is not None and awareness_date < default_date:
        raise ValueError("Field 'awareness_date' must be on or after 'default_date'.")
    if notice_date is not None and notice_closing_date is not None and notice_closing_date < notice_date:
        raise ValueError("Field 'notice_closing_date' must be on or after 'notice_date'.")
    if claim_lodged_date is not None and claim_lodged_date < default_date:
        raise ValueError("Field 'claim_lodged_date' must be on or after 'default_date'.")
    if claim_lodged_date is not None and (not notice_published) and awareness_date is not None and claim_lodged_date < awareness_date:
        raise ValueError("Field 'claim_lodged_date' must be on or after 'awareness_date'.")

    post_2020 = default_date >= amend_2019_cutoff
    compensation_regime = "post_2020_500k" if post_2020 else "pre_2020_150k"
    per_asset_cap_cents = post_2020_cap if post_2020 else pre_2020_cap
    combined_max_cap_cents = per_asset_cap_cents * 2

    if product_channel == "hk_sehk_securities":
        securities_covered, futures_covered = True, False
    elif product_channel == "hk_hkfe_futures":
        securities_covered, futures_covered = False, True
    elif product_channel == "hk_securities_and_futures":
        securities_covered, futures_covered = True, True
    elif product_channel == "stock_connect_northbound_securities":
        securities_covered, futures_covered = post_2020, False
    else:
        securities_covered, futures_covered = False, False

    claim_eligible = (claimant_status == "qualifying_retail_client") and (securities_covered or futures_covered)
    securities_payable_cents = (
        min(securities_loss_cents, per_asset_cap_cents) if (claim_eligible and securities_covered) else 0
    )
    futures_payable_cents = (
        min(futures_loss_cents, per_asset_cap_cents) if (claim_eligible and futures_covered) else 0
    )
    total_payable_cents = securities_payable_cents + futures_payable_cents
    securities_excess_loss_cents = securities_loss_cents - securities_payable_cents
    futures_excess_loss_cents = futures_loss_cents - futures_payable_cents
    total_excess_loss_cents = securities_excess_loss_cents + futures_excess_loss_cents

    statutory_min_deadline: dt.date | None = None
    effective_deadline: dt.date | None = None
    notice_period_compliant: bool | None = None
    if notice_published and notice_date is not None:
        deadline_basis = "cap571t_s3_2_notice_3m_min"
        statutory_min_deadline = _add_months_clamped(notice_date, notice_min_months)
        if notice_closing_date is not None:
            notice_period_compliant = notice_closing_date >= statutory_min_deadline
            effective_deadline = notice_closing_date if notice_period_compliant else None
        else:
            notice_period_compliant = None
            effective_deadline = None
    elif awareness_date is not None:
        deadline_basis = "cap571t_s4_3_b_no_notice_6m"
        statutory_min_deadline = _add_months_clamped(awareness_date, no_notice_months)
        effective_deadline = statutory_min_deadline
    else:
        deadline_basis = "unspecified_dates"

    if claim_lodged_date is not None and effective_deadline is not None:
        claim_timeliness_checked = True
        claim_lodged_on_time: bool | None = claim_lodged_date <= effective_deadline
        claim_barred_absent_sfc_discretion: bool | None = not claim_lodged_on_time
    elif (
        claim_lodged_date is not None
        and deadline_basis == "cap571t_s3_2_notice_3m_min"
        and notice_period_compliant is None
        and statutory_min_deadline is not None
        and claim_lodged_date <= statutory_min_deadline
    ):
        claim_timeliness_checked = True
        claim_lodged_on_time = True
        claim_barred_absent_sfc_discretion = False
    else:
        claim_timeliness_checked = False
        claim_lodged_on_time = None
        claim_barred_absent_sfc_discretion = None

    levy_post_2020 = levy_assessment_date >= amend_2019_cutoff
    levy_regime = "post_2020_3000m_2000m" if levy_post_2020 else "pre_2020_1400m_1000m"
    levy_suspension_threshold_cents = post_2020_susp_nav if levy_post_2020 else pre_2020_susp_nav
    levy_reinstatement_threshold_cents = post_2020_rein_nav if levy_post_2020 else pre_2020_rein_nav

    levy_exemption_2005_in_force = levy_assessment_date >= exemption_2005_cutoff
    effective_levy_suspended = levy_exemption_2005_in_force and exemption_notice_active

    if icf_nav_cents is None:
        levy_nav_checked = False
        levy_trigger_action = "not_evaluated"
    else:
        levy_nav_checked = True
        if icf_nav_cents > levy_suspension_threshold_cents:
            levy_trigger_action = "hold_current_status" if effective_levy_suspended else "suspend_levy_s25_notice_allowed"
        elif icf_nav_cents < levy_reinstatement_threshold_cents:
            levy_trigger_action = "reinstate_levy_s26_termination_required" if effective_levy_suspended else "hold_current_status"
        else:
            levy_trigger_action = "hold_current_status"

    if product_channel in ("hk_sehk_securities", "hk_securities_and_futures"):
        levy_sec_covered = True
    elif product_channel == "stock_connect_northbound_securities":
        levy_sec_covered = levy_post_2020
    else:
        levy_sec_covered = False

    statutory_sec_levy = (
        (securities_consideration_cents * sec_rate_num + (sec_rate_den // 2)) // sec_rate_den
        if levy_sec_covered
        else 0
    )
    statutory_fut_levy = (
        (
            standard_futures_contracts * std_fut_cents
            + mini_futures_contracts * mini_fut_cents
            + stock_futures_contracts * stock_fut_cents
        )
        if futures_covered
        else 0
    )
    statutory_total_levy = statutory_sec_levy + statutory_fut_levy
    payable_total_levy = 0 if effective_levy_suspended else statutory_total_levy

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "default_date": default_date.isoformat(),
        "levy_assessment_date": levy_assessment_date.isoformat(),
        "compensation_regime": compensation_regime,
        "product_channel": product_channel,
        "claimant_status": claimant_status,
        "securities_covered": securities_covered,
        "futures_covered": futures_covered,
        "claim_eligible": claim_eligible,
        "per_asset_cap_cents": per_asset_cap_cents,
        "combined_max_cap_cents": combined_max_cap_cents,
        "securities_payable_cents": securities_payable_cents,
        "futures_payable_cents": futures_payable_cents,
        "total_payable_cents": total_payable_cents,
        "securities_excess_loss_cents": securities_excess_loss_cents,
        "futures_excess_loss_cents": futures_excess_loss_cents,
        "total_excess_loss_cents": total_excess_loss_cents,
        "deadline_basis": deadline_basis,
        "statutory_min_deadline_date": statutory_min_deadline.isoformat() if statutory_min_deadline else None,
        "effective_deadline_date": effective_deadline.isoformat() if effective_deadline else None,
        "notice_period_compliant": notice_period_compliant,
        "claim_timeliness_checked": claim_timeliness_checked,
        "claim_lodged_on_time": claim_lodged_on_time,
        "claim_barred_absent_sfc_discretion": claim_barred_absent_sfc_discretion,
        "levy_regime": levy_regime,
        "levy_suspension_threshold_cents": levy_suspension_threshold_cents,
        "levy_reinstatement_threshold_cents": levy_reinstatement_threshold_cents,
        "s25_exemption_min_lead_months": s25_lead_months,
        "s26_termination_min_lead_months": s26_lead_months,
        "levy_nav_checked": levy_nav_checked,
        "levy_trigger_action": levy_trigger_action,
        "levy_exemption_2005_in_force": levy_exemption_2005_in_force,
        "effective_levy_suspended": effective_levy_suspended,
        "statutory_securities_levy_per_side_cents": statutory_sec_levy,
        "statutory_futures_levy_per_side_cents": statutory_fut_levy,
        "statutory_total_levy_per_side_cents": statutory_total_levy,
        "payable_total_levy_per_side_cents": payable_total_levy,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {
    "hk_cap571t_icf_eval": _eval_cap571t_icf,
}
