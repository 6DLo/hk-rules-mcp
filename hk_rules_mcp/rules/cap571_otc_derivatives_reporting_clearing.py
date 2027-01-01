"""Clean-room Cap. 571AL / Cap. 571AN / Cap. 571AO OTC Derivatives Reporting, Clearing & TR Fees Evaluator.

Clarifies subsidiary-legislation numbering under the Securities and Futures Ordinance (Cap. 571):
- Cap. 571AL: Reporting and Record Keeping Obligations Rules (Rule 3 US$30M exempt person — per
  product class under Phase 1 before 2017-07-01, aggregate across all specified product classes
  under Phase 2 from 2017-07-01 — with permanent loss and 3-month backloading grace period on any
  disqualifier (US$30M breach, prior report, or HK-conducted non-exempt trade); T+2 business-day
  reporting of new transactions and Rule 25 subsequent events; Rule 27 5-year post-maturity /
  termination record keeping; 2025-09-29 Gazette rewrite mandating UTI, UPI (ISO 4914), CDE &
  ISO 20022 XML routed by report_date).
- Cap. 571AN: Clearing and Record Keeping Obligations and Designation of Central Counterparties Rules
  (Rule 6(1) T+1 business-day mandatory clearing with a designated CCP; Rule 6 & Sch. 2 US$20B
  clearing threshold over 3-month calculation periods effective from prescribed_day; Rule 6(3)-(4)
  US$14B exit threshold across 12 consecutive month-ends + exit notice; Rule 8 affiliate notice,
  Rule 9 exempt-jurisdiction notice + 5%/10% caps, Rule 10 multilateral compression >=3 participants
  with independent operator; 5-year retention under SFO s. 101E).
- Cap. 571AO: OTC Derivative Transactions Reporting Obligation—Fees Rules (commenced 2016-05-01;
  HK$4.50 per outstanding reportable transaction per month-end; HK$1.5M per-calendar-year cap removed
  2017-07-01; multi-month billing windows ending at governing_date's month split pre-commencement,
  2016 capped, 2017 capped, and uncapped months).
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/cap571_otc_derivatives_reporting_clearing.json"
RULE_ID = "sfc.cap571.otc_derivatives_reporting_clearing"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "reporting_exemption",
    "reporting_deadline",
    "clearing_obligation",
    "hktr_reporting_fee",
)

PRODUCT_CLASSES = (
    "interest_rate",
    "fx",
    "credit",
    "equity",
    "commodity",
)

EVENT_TYPES = (
    "new_transaction",
    "subsequent_event",
    "valuation",
)

CALC_PERIOD_WINDOWS = (
    "march_may",
    "sep_nov",
)

CLEARING_EXEMPTIONS = (
    "none",
    "exempt_affiliate_r8",
    "designated_jurisdiction_r9",
    "portfolio_compression_r10",
)

MAX_AMOUNT_CENTS = 10**18
MAX_COUNT = 10**12
MAX_DAYS = 36500
MAX_MONTHS_BELOW = 1200

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap571ao_commencement": "2016-05-01",
    "cap571an_first_calc_period_start": "2016-09-01",
    "cap571ao_annual_cap_removed": "2017-07-01",
    "cap571al_phase2_aggregate_threshold": "2017-07-01",
    "cap571al_uti_upi_cde_rewrite": "2025-09-29",
    "cap571an_formulaic_cycle_start": "2027-03-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_threshold_exact_boundary",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.exempt_person_permanent_loss",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_deadline_t2_exact",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.reporting_rewrite_cutoff_routing",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_threshold_20b_and_sticky",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_exit_14b_12m_strict",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_exemption_rules_r8_r9_r10",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.clearing_deadline_t1_and_exempt_relief",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.schedule2_prescribed_day_mapping",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.hktr_fee_regimes_and_cap_monotone",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_reporting_exemption_permanent_loss",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_clearing_exit_strict",
    "HKRules.Rules.SFC.OtcDerivativesReportingClearing.evalOtc_tr_fee_capped_before_2017_07_01",
)

_COMMON_KEYS = frozenset({"mode", "governing_date"})

_MODE_REQUIRED_KEYS: dict[str, frozenset[str]] = {
    "reporting_exemption": frozenset(
        {
            "product_class",
            "aggregate_outstanding_notional_usd_cents",
            "ever_exceeded_threshold",
            "ever_previously_reported",
            "conducted_in_hk_non_exempt",
        }
    ),
    "reporting_deadline": frozenset(
        {
            "event_type",
            "event_date",
            "report_date",
            "business_days_elapsed",
            "has_uti",
            "has_upi",
            "has_cde",
            "is_iso20022_xml",
        }
    ),
    "clearing_obligation": frozenset(
        {
            "calc_period_window",
            "calc_period_year",
            "calc_period_avg_position_usd_cents",
            "clearing_already_triggered",
            "consecutive_months_below_exit_threshold",
            "position_stayed_below_exit_since_period",
            "exit_notice_submitted",
            "clearing_exemption",
            "exemption_notice_filed",
            "clearing_business_days_elapsed",
        }
    ),
    "hktr_reporting_fee": frozenset(
        {
            "month_end_outstanding_transactions",
            "months_billed",
        }
    ),
}

_MODE_OPTIONAL_KEYS: dict[str, frozenset[str]] = {
    "reporting_exemption": frozenset({"starting_date"}),
    "reporting_deadline": frozenset({"maturity_or_termination_date"}),
    "clearing_obligation": frozenset(
        {
            "maturity_or_termination_date",
            "exit_check_max_position_usd_cents",
            "r9_max_single_jurisdiction_share_bps",
            "r9_aggregate_jurisdictions_share_bps",
            "r10_compression_participants",
            "r10_independent_operator",
        }
    ),
    "hktr_reporting_fee": frozenset({"prior_ytd_fee_paid_hk_cents"}),
}

_ALL_ALLOWED_KEYS = _COMMON_KEYS | frozenset().union(*_MODE_REQUIRED_KEYS.values(), *_MODE_OPTIONAL_KEYS.values())

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap571_otc_derivatives_eval",
        "description": (
            "Evaluates Hong Kong OTC derivatives compliance under SFO (Cap. 571) subsidiary legislation: "
            "Cap. 571AL Reporting Rules (Rule 3 US$30M exempt person — per product class before 2017-07-01, "
            "aggregate across all specified product classes from 2017-07-01 — permanent loss, T+2 business-day "
            "3-month grace period on any disqualifier, Rule 27 5-year retention, 2025-09-29 "
            "UTI/UPI/CDE/ISO 20022 rewrite routed by report_date), Cap. 571AN Clearing Rules (Rule 6 & Sch. 2 "
            "US$20B threshold, 3-month calc window / 7-month lag prescribed day, US$14B 12-month exit notice, "
            "Rule 8 affiliate notice, Rule 9 exempt-jurisdiction notice + 5%/10% caps, Rule 10 multilateral "
            "compression >=3 participants with independent operator, T+1 CCP clearing, 5-year retention), and "
            "Cap. 571AO TR Fees Rules (HK$4.50/txn/month, HK$1.5M per-calendar-year cap removed 2017-07-01, "
            "exact month-by-month split across cutoffs and calendar years)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Discriminated evaluation mode; only active fields for the chosen mode are accepted.",
                },
                "governing_date": {
                    "type": "string",
                    "description": (
                        "Canonical ISO YYYY-MM-DD governing date (1900..2100). Must be >= report_date in "
                        "reporting_deadline, >= starting_date in reporting_exemption, and >= "
                        "calc_period_start_date in clearing_obligation; anchors end month of billing period "
                        "in hktr_reporting_fee."
                    ),
                },
                "product_class": {
                    "type": "string",
                    "enum": list(PRODUCT_CLASSES),
                    "description": (
                        "reporting_exemption: OTC derivative product class for Rule 3 assessment "
                        "(per-class scope under Phase 1 < 2017-07-01; echoed in receipt under Phase 2 aggregate scope >= 2017-07-01)."
                    ),
                },
                "aggregate_outstanding_notional_usd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": (
                        "reporting_exemption: Gross outstanding notional in integer US cents "
                        "(per product class for governing_date < 2017-07-01; aggregate across all specified product classes for governing_date >= 2017-07-01)."
                    ),
                },
                "ever_exceeded_threshold": {
                    "type": "boolean",
                    "description": "reporting_exemption: True if entity ever exceeded US$30M threshold (permanent loss).",
                },
                "ever_previously_reported": {
                    "type": "boolean",
                    "description": (
                        "reporting_exemption: True if entity ever submitted a prior OTC report under Cap. 571AL "
                        "(permanently terminates exempt-person status and starts 3-month backloading grace period)."
                    ),
                },
                "conducted_in_hk_non_exempt": {
                    "type": "boolean",
                    "description": (
                        "reporting_exemption: True if entity conducted a non-exempt reportable transaction in HK "
                        "(permanently terminates exempt-person status and starts 3-month backloading grace period)."
                    ),
                },
                "starting_date": {
                    "type": "string",
                    "description": (
                        "reporting_exemption (optional): ISO date exempt status ceased (<= governing_date) "
                        "for 3-month grace deadline."
                    ),
                },
                "event_type": {
                    "type": "string",
                    "enum": list(EVENT_TYPES),
                    "description": "reporting_deadline: Transaction event type (echoed in receipt).",
                },
                "event_date": {
                    "type": "string",
                    "description": "reporting_deadline: ISO trade or lifecycle event date (<= governing_date).",
                },
                "report_date": {
                    "type": "string",
                    "description": "reporting_deadline: ISO date submitted to HKTR (>= event_date).",
                },
                "business_days_elapsed": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DAYS,
                    "description": (
                        "reporting_deadline: Explicit HK business days elapsed after event_date up to report_date "
                        "(bounded by Mon-Fri weekday count; HK public holidays are left to the caller)."
                    ),
                },
                "has_uti": {
                    "type": "boolean",
                    "description": "reporting_deadline: True if report includes Unique Transaction Identifier (mandatory >= 2025-09-29).",
                },
                "has_upi": {
                    "type": "boolean",
                    "description": "reporting_deadline: True if report includes ISO 4914 Unique Product Identifier (mandatory >= 2025-09-29).",
                },
                "has_cde": {
                    "type": "boolean",
                    "description": "reporting_deadline: True if report includes Critical Data Elements (mandatory >= 2025-09-29).",
                },
                "is_iso20022_xml": {
                    "type": "boolean",
                    "description": "reporting_deadline: True if report uses ISO 20022 XML schema (mandatory >= 2025-09-29).",
                },
                "maturity_or_termination_date": {
                    "type": "string",
                    "description": (
                        "reporting_deadline / clearing_obligation (optional): ISO maturity or termination date "
                        "for 5-year retention clock (>= event_date or >= calc_period_start_date)."
                    ),
                },
                "calc_period_window": {
                    "type": "string",
                    "enum": list(CALC_PERIOD_WINDOWS),
                    "description": "clearing_obligation: Cap. 571AN Schedule 2 calculation window (march_may or sep_nov).",
                },
                "calc_period_year": {
                    "type": "integer",
                    "minimum": 2016,
                    "maximum": 2099,
                    "description": (
                        "clearing_obligation: Calendar year of the 3-month calculation window "
                        "(first window is 2016 sep_nov; max 2099 so prescribed_day <= 2100-07-01)."
                    ),
                },
                "calc_period_avg_position_usd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "clearing_obligation: Average total (or local total) position in integer US cents over calculation period.",
                },
                "clearing_already_triggered": {
                    "type": "boolean",
                    "description": "clearing_obligation: True if US$20B threshold was previously reached without a valid exit notice.",
                },
                "consecutive_months_below_exit_threshold": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONTHS_BELOW,
                    "description": "clearing_obligation: Consecutive month-ends strictly below US$14B exit threshold (requires clearing_already_triggered=true if > 0).",
                },
                "position_stayed_below_exit_since_period": {
                    "type": "boolean",
                    "description": "clearing_obligation: True if position stayed strictly below US$14B after the 12-month window (requires clearing_already_triggered=true).",
                },
                "exit_notice_submitted": {
                    "type": "boolean",
                    "description": "clearing_obligation: True if formal exit notice was submitted under Cap. 571AN Rule 6(3)-(4) (requires clearing_already_triggered=true).",
                },
                "clearing_exemption": {
                    "type": "string",
                    "enum": list(CLEARING_EXEMPTIONS),
                    "description": "clearing_obligation: Applicable Cap. 571AN exemption (Rule 8/9/10) or none.",
                },
                "exemption_notice_filed": {
                    "type": "boolean",
                    "description": (
                        "clearing_obligation: True if exemption notice was filed with HKMA/SFC "
                        "(valid for clearing_exemption='exempt_affiliate_r8' or 'designated_jurisdiction_r9')."
                    ),
                },
                "r9_max_single_jurisdiction_share_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": (
                        "clearing_obligation (designated_jurisdiction_r9): Max position share in any single "
                        "exempt jurisdiction in basis points (Cap. 571AN Rule 9(2) cap <= 500 bps = 5%)."
                    ),
                },
                "r9_aggregate_jurisdictions_share_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": (
                        "clearing_obligation (designated_jurisdiction_r9): Combined position share across all "
                        "listed exempt jurisdictions in basis points (Cap. 571AN Rule 9(2) cap <= 1000 bps = 10%; "
                        "must be >= r9_max_single_jurisdiction_share_bps)."
                    ),
                },
                "r10_compression_participants": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COUNT,
                    "description": (
                        "clearing_obligation (portfolio_compression_r10): Participant count in the portfolio "
                        "compression exercise (Cap. 571AN Rule 10(3) multilateral requires strictly > 2, i.e., >= 3; "
                        "Rule 10(1)(b)-(c) counterparty continuity and original-trade clearing status are caller-verified preconditions)."
                    ),
                },
                "r10_independent_operator": {
                    "type": "boolean",
                    "description": (
                        "clearing_obligation (portfolio_compression_r10): True if operated by an independent "
                        "third-party service provider/CCP not acting as a participant (Cap. 571AN Rule 10(3); "
                        "Rule 10(1)(b)-(c) preconditions are caller-verified)."
                    ),
                },
                "clearing_business_days_elapsed": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DAYS,
                    "description": "clearing_obligation: Business days elapsed before clearing with a designated CCP (T+1 limit).",
                },
                "exit_check_max_position_usd_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": (
                        "clearing_obligation (optional): Max month-end position in integer US cents over the "
                        "12-month Rule 6(3) exit window (defaults to calc_period_avg_position_usd_cents when "
                        "omitted; requires clearing_already_triggered=true)."
                    ),
                },
                "month_end_outstanding_transactions": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COUNT,
                    "description": "hktr_reporting_fee: Count of outstanding reportable transactions billed per month-end (Cap. 571AO).",
                },
                "months_billed": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 12,
                    "description": (
                        "hktr_reporting_fee: Billing months ending with governing_date's calendar month (1..12); "
                        "split across 2016-05-01, calendar-year boundary 2017-01-01, and 2017-07-01 cap removal. "
                        "annual_cap_hk_cents reports the statutory per-calendar-year ceiling (HK$1.5M each for 2016 and 2017)."
                    ),
                },
                "prior_ytd_fee_paid_hk_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": (
                        "hktr_reporting_fee (optional): Prior HKTR fees already paid earlier in the starting "
                        "capped calendar year (2016 or 2017) in integer HK cents (default 0; > 0 only valid when "
                        "billing window includes capped months 2016-05..2017-06)."
                    ),
                },
            },
            "required": ["mode", "governing_date"],
            "additionalProperties": False,
        },
    }
]


def _req_iso_strict(arguments: dict[str, Any], key: str) -> dt.date:
    raw = arguments.get(key)
    if not isinstance(raw, str):
        raise ValueError(f"{key} must be an ISO YYYY-MM-DD string")
    if raw != raw.strip() or len(raw) != 10:
        raise ValueError(f"{key} must be canonical YYYY-MM-DD with no leading or trailing whitespace")
    parsed = req_iso_date(raw, key)
    if parsed.year < 1900 or parsed.year > 2100:
        raise ValueError(f"{key} year must be between 1900 and 2100")
    if parsed.isoformat() != raw:
        raise ValueError(f"{key} must be canonical YYYY-MM-DD")
    return parsed


def _opt_iso_strict(arguments: dict[str, Any], key: str) -> dt.date | None:
    if key not in arguments or arguments[key] is None:
        return None
    return _req_iso_strict(arguments, key)


def _req_bool_strict(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required field {key!r}")
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"{key} must be a boolean")
    return req_bool(arguments, key, default=False)


def _add_calendar_months_clamped(d: dt.date, months: int) -> dt.date:
    month0 = (d.month - 1) + months
    year = d.year + month0 // 12
    month = month0 % 12 + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _count_weekdays_after(start_dt: dt.date, end_dt: dt.date) -> int:
    """Exact Mon-Fri weekday count in the half-open interval (start_dt, end_dt]."""
    total = (end_dt - start_dt).days
    if total <= 0:
        return 0
    full_weeks, rem = divmod(total, 7)
    count = full_weeks * 5
    for offset in range(1, rem + 1):
        if (start_dt + dt.timedelta(days=offset)).weekday() < 5:
            count += 1
    return count


def _ym_serial(year: int, month: int) -> int:
    return year * 12 + (month - 1)


def _split_billing_months_by_year(
    gov_dt: dt.date,
    months_billed: int,
    ao_start: dt.date,
    ao_cap_removed: dt.date,
) -> tuple[int, int, int, int]:
    """Split `months_billed` ending at `gov_dt`'s month into (pre, capped_2016, capped_2017, uncapped)."""
    end_ym = _ym_serial(gov_dt.year, gov_dt.month)
    start_ym = end_ym + 1 - months_billed
    ao_start_ym = _ym_serial(ao_start.year, ao_start.month)
    ym_2017_start = _ym_serial(2017, 1)
    cap_removed_ym = _ym_serial(ao_cap_removed.year, ao_cap_removed.month)
    pre_m = 0
    c16_m = 0
    c17_m = 0
    uncapped_m = 0
    for ym in range(start_ym, end_ym + 1):
        if ym < ao_start_ym:
            pre_m += 1
        elif ym < ym_2017_start:
            c16_m += 1
        elif ym < cap_removed_ym:
            c17_m += 1
        else:
            uncapped_m += 1
    return pre_m, c16_m, c17_m, uncapped_m


def _check_mode_fields(arguments: dict[str, Any], mode: str) -> None:
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unsupported field(s): {unknown}")
    required = _MODE_REQUIRED_KEYS[mode]
    missing = sorted(k for k in required if k not in arguments or arguments[k] is None)
    if missing:
        raise ValueError(f"Mode {mode!r} missing required field(s): {missing}")
    allowed_for_mode = _COMMON_KEYS | required | _MODE_OPTIONAL_KEYS[mode]
    inactive = sorted(k for k in arguments.keys() if k not in allowed_for_mode)
    if inactive:
        raise ValueError(f"Field(s) not allowed for mode {mode!r}: {inactive}")


def _base_receipt(
    *,
    mode: str,
    governing_date: str,
    regime_applied: str,
    reporting_rewrite_regime: str,
    reporting_threshold_usd_cents: int,
    reporting_deadline_business_days: int,
    clearing_threshold_usd_cents: int,
    clearing_exit_threshold_usd_cents: int,
    clearing_deadline_business_days: int,
    record_retention_years: int,
    fee_per_txn_month_hk_cents: int,
    pin: dict[str, Any],
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": regime_applied,
        "mode": mode,
        "governing_date": governing_date,
        "product_class": None,
        "event_type": None,
        "reporting_rewrite_regime": reporting_rewrite_regime,
        "reporting_threshold_scope": None,
        "reporting_threshold_usd_cents": reporting_threshold_usd_cents,
        "reporting_threshold_exceeded": None,
        "exempt_person_eligible": None,
        "exemption_permanently_lost": None,
        "grace_period_months": 0,
        "grace_period_deadline": None,
        "reporting_deadline_business_days": reporting_deadline_business_days,
        "reporting_deadline_ok": None,
        "reporting_business_days_overdue": 0,
        "rewrite_fields_required": None,
        "rewrite_fields_ok": None,
        "clearing_threshold_usd_cents": clearing_threshold_usd_cents,
        "clearing_exit_threshold_usd_cents": clearing_exit_threshold_usd_cents,
        "calc_period_start_date": None,
        "calc_period_end_date": None,
        "prescribed_day": None,
        "clearing_threshold_reached": None,
        "exit_eligible": None,
        "exited_clearing": None,
        "prescribed_person_subject_to_clearing": None,
        "exemption_applied": None,
        "clearing_required": None,
        "clearing_deadline_business_days": clearing_deadline_business_days,
        "clearing_deadline_ok": None,
        "clearing_business_days_overdue": 0,
        "record_retention_years": record_retention_years,
        "record_retention_earliest_destruction_date": None,
        "tr_fee_regime_active": None,
        "fee_per_txn_month_hk_cents": fee_per_txn_month_hk_cents,
        "pre_commencement_months": 0,
        "capped_months": 0,
        "uncapped_months": 0,
        "gross_fee_hk_cents": 0,
        "annual_cap_applies": None,
        "annual_cap_hk_cents": 0,
        "payable_fee_hk_cents": 0,
        "all_gates_passed": True,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [pin],
        "statutory_citations": {
            "reporting_rules": "Cap. 571AL (Reporting & Record Keeping Obligations Rules)",
            "clearing_rules": "Cap. 571AN (Clearing, Record Keeping & CCP Designation Rules)",
            "tr_fees_rules": "Cap. 571AO (OTC Derivative Transactions Reporting Obligation—Fees Rules)",
            "record_keeping_sfo": "Cap. 571 s. 101E",
        },
    }


def eval_cap571_otc_derivatives(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")

    unknown_early = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown_early:
        raise ValueError(f"Unsupported field(s): {unknown_early}")

    mode = req_enum(arguments, "mode", MODES)
    gov_dt = _req_iso_strict(arguments, "governing_date")
    _check_mode_fields(arguments, mode)

    facts = load_fact_json(FACT_FILE)
    pin = fact_pin_for(FACT_FILE)
    cutoffs = facts["cutoffs"]
    rep = facts["reporting"]
    clr = facts["clearing"]
    fees = facts["tr_fees"]

    ao_start = dt.date.fromisoformat(cutoffs["cap571ao_commencement"])
    an_first_start = dt.date.fromisoformat(cutoffs["cap571an_first_calc_period_start"])
    ao_cap_removed = dt.date.fromisoformat(cutoffs["cap571ao_annual_cap_removed"])
    phase2_agg_cutoff = dt.date.fromisoformat(cutoffs["cap571al_phase2_aggregate_threshold"])
    rewrite_cutoff = dt.date.fromisoformat(cutoffs["cap571al_uti_upi_cde_rewrite"])
    an_formulaic_start = dt.date.fromisoformat(cutoffs["cap571an_formulaic_cycle_start"])

    rep_thresh = int(rep["exempt_notional_threshold_usd_cents"])
    rep_deadline_bd = int(rep["deadline_business_days"])
    grace_months = int(rep["grace_period_months"])
    rep_ret_years = int(rep["record_retention_years"])

    clr_thresh = int(clr["clearing_threshold_usd_cents"])
    clr_exit_thresh = int(clr["exit_threshold_usd_cents"])
    clr_exit_months = int(clr["exit_consecutive_months"])
    clr_deadline_bd = int(clr["deadline_business_days"])
    clr_ret_years = int(clr["record_retention_years"])
    r9_single_cap = int(clr["r9_single_jurisdiction_cap_bps"])
    r9_agg_cap = int(clr["r9_aggregate_jurisdictions_cap_bps"])
    r10_min_part = int(clr["r10_min_participants"])

    fee_per_txn_cents = int(fees["fee_per_txn_month_hk_cents"])
    prior_annual_cap_cents = int(fees["prior_annual_cap_hk_cents"])

    rewrite_active = gov_dt >= rewrite_cutoff
    rewrite_regime = "iso20022_uti_upi_cde" if rewrite_active else "legacy_hktr"

    if mode == "reporting_exemption":
        product_class = req_enum(arguments, "product_class", PRODUCT_CLASSES)
        notional = req_int(
            arguments,
            "aggregate_outstanding_notional_usd_cents",
            min_val=0,
            max_val=MAX_AMOUNT_CENTS,
        )
        ever_exceeded = _req_bool_strict(arguments, "ever_exceeded_threshold")
        ever_reported = _req_bool_strict(arguments, "ever_previously_reported")
        conducted_hk = _req_bool_strict(arguments, "conducted_in_hk_non_exempt")
        starting_dt = _opt_iso_strict(arguments, "starting_date")
        if starting_dt is not None and starting_dt > gov_dt:
            raise ValueError("starting_date must be on or before governing_date")

        exceeded = notional > rep_thresh
        # Under Cap. 571AL Rule 3, breaching US$30M, prior reporting, or HK-conducted non-exempt trades
        # permanently terminates exempt-person status and starts the 3-month backloading grace period.
        perm_lost = ever_exceeded or exceeded or ever_reported or conducted_hk
        exempt_ok = not perm_lost
        applied_grace_months = grace_months if perm_lost else 0
        grace_deadline = (
            _add_calendar_months_clamped(starting_dt, applied_grace_months).isoformat()
            if (starting_dt is not None and perm_lost)
            else None
        )

        res = _base_receipt(
            mode=mode,
            governing_date=gov_dt.isoformat(),
            regime_applied=f"cap571al_{rewrite_regime}",
            reporting_rewrite_regime=rewrite_regime,
            reporting_threshold_usd_cents=rep_thresh,
            reporting_deadline_business_days=rep_deadline_bd,
            clearing_threshold_usd_cents=clr_thresh,
            clearing_exit_threshold_usd_cents=clr_exit_thresh,
            clearing_deadline_business_days=clr_deadline_bd,
            record_retention_years=rep_ret_years,
            fee_per_txn_month_hk_cents=fee_per_txn_cents,
            pin=pin,
        )
        threshold_scope = (
            "aggregate_all_product_classes"
            if gov_dt >= phase2_agg_cutoff
            else "per_product_class"
        )
        res.update(
            {
                "product_class": product_class,
                "reporting_threshold_scope": threshold_scope,
                "reporting_threshold_exceeded": exceeded,
                "exempt_person_eligible": exempt_ok,
                "exemption_permanently_lost": perm_lost,
                "grace_period_months": applied_grace_months,
                "grace_period_deadline": grace_deadline,
                "all_gates_passed": exempt_ok,
            }
        )
        return res

    if mode == "reporting_deadline":
        event_type = req_enum(arguments, "event_type", EVENT_TYPES)
        event_dt = _req_iso_strict(arguments, "event_date")
        report_dt = _req_iso_strict(arguments, "report_date")
        if gov_dt < event_dt:
            raise ValueError("governing_date must be on or after event_date")
        if report_dt < event_dt:
            raise ValueError("report_date must be on or after event_date")
        if gov_dt < report_dt:
            raise ValueError("governing_date must be on or after report_date")
        bd_elapsed = req_int(arguments, "business_days_elapsed", min_val=0, max_val=MAX_DAYS)
        max_weekdays = _count_weekdays_after(event_dt, report_dt)
        if bd_elapsed > max_weekdays:
            raise ValueError(
                f"business_days_elapsed ({bd_elapsed}) cannot exceed weekdays elapsed ({max_weekdays})"
            )
        has_uti = _req_bool_strict(arguments, "has_uti")
        has_upi = _req_bool_strict(arguments, "has_upi")
        has_cde = _req_bool_strict(arguments, "has_cde")
        is_iso_xml = _req_bool_strict(arguments, "is_iso20022_xml")
        mat_dt = _opt_iso_strict(arguments, "maturity_or_termination_date")
        if mat_dt is not None and mat_dt < event_dt:
            raise ValueError("maturity_or_termination_date must be on or after event_date")

        deadline_ok = bd_elapsed <= rep_deadline_bd
        overdue = max(0, bd_elapsed - rep_deadline_bd)
        rep_rewrite_active = report_dt >= rewrite_cutoff
        rep_rewrite_regime = "iso20022_uti_upi_cde" if rep_rewrite_active else "legacy_hktr"
        rw_ok = (has_uti and has_upi and has_cde and is_iso_xml) if rep_rewrite_active else True
        earliest_dest = (
            _add_calendar_months_clamped(mat_dt, rep_ret_years * 12).isoformat()
            if mat_dt is not None
            else None
        )

        res = _base_receipt(
            mode=mode,
            governing_date=gov_dt.isoformat(),
            regime_applied=f"cap571al_{rep_rewrite_regime}",
            reporting_rewrite_regime=rep_rewrite_regime,
            reporting_threshold_usd_cents=rep_thresh,
            reporting_deadline_business_days=rep_deadline_bd,
            clearing_threshold_usd_cents=clr_thresh,
            clearing_exit_threshold_usd_cents=clr_exit_thresh,
            clearing_deadline_business_days=clr_deadline_bd,
            record_retention_years=rep_ret_years,
            fee_per_txn_month_hk_cents=fee_per_txn_cents,
            pin=pin,
        )
        res.update(
            {
                "event_type": event_type,
                "reporting_deadline_ok": deadline_ok,
                "reporting_business_days_overdue": overdue,
                "rewrite_fields_required": rep_rewrite_active,
                "rewrite_fields_ok": rw_ok,
                "record_retention_earliest_destruction_date": earliest_dest,
                "all_gates_passed": deadline_ok and rw_ok,
            }
        )
        return res

    if mode == "clearing_obligation":
        window = req_enum(arguments, "calc_period_window", CALC_PERIOD_WINDOWS)
        cp_year = req_int(arguments, "calc_period_year", min_val=2016, max_val=2099)
        if window == "march_may":
            cp_start = dt.date(cp_year, 3, 1)
            cp_end = dt.date(cp_year, 5, 31)
            prescribed = dt.date(cp_year + 1, 1, 1)
        else:
            cp_start = dt.date(cp_year, 9, 1)
            cp_end = dt.date(cp_year, 11, 30)
            prescribed = dt.date(cp_year + 1, 7, 1)
        if cp_start < an_first_start:
            raise ValueError(
                f"First Cap. 571AN Schedule 2 calculation period started {an_first_start.isoformat()}; "
                f"got {cp_start.isoformat()}"
            )
        if gov_dt < cp_start:
            raise ValueError("governing_date must be on or after calc_period_start_date")

        avg_pos = req_int(
            arguments,
            "calc_period_avg_position_usd_cents",
            min_val=0,
            max_val=MAX_AMOUNT_CENTS,
        )
        already_triggered = _req_bool_strict(arguments, "clearing_already_triggered")
        months_below = req_int(
            arguments,
            "consecutive_months_below_exit_threshold",
            min_val=0,
            max_val=MAX_MONTHS_BELOW,
        )
        stayed_below = _req_bool_strict(arguments, "position_stayed_below_exit_since_period")
        exit_submitted = _req_bool_strict(arguments, "exit_notice_submitted")
        if "exit_check_max_position_usd_cents" in arguments:
            if arguments["exit_check_max_position_usd_cents"] is None:
                raise ValueError("exit_check_max_position_usd_cents must be an integer")
            exit_pos_opt: int | None = req_int(
                arguments,
                "exit_check_max_position_usd_cents",
                min_val=0,
                max_val=MAX_AMOUNT_CENTS,
            )
        else:
            exit_pos_opt = None
        if (not already_triggered) and (
            months_below > 0 or stayed_below or exit_submitted or exit_pos_opt is not None
        ):
            raise ValueError("Exit fields require clearing_already_triggered=true")

        exemption = req_enum(arguments, "clearing_exemption", CLEARING_EXEMPTIONS)
        ex_notice_filed = _req_bool_strict(arguments, "exemption_notice_filed")
        if exemption not in ("exempt_affiliate_r8", "designated_jurisdiction_r9") and ex_notice_filed:
            raise ValueError(
                "exemption_notice_filed=true is only valid for clearing_exemption='exempt_affiliate_r8' "
                "or 'designated_jurisdiction_r9'"
            )

        has_r9_single = "r9_max_single_jurisdiction_share_bps" in arguments
        has_r9_agg = "r9_aggregate_jurisdictions_share_bps" in arguments
        if (has_r9_single or has_r9_agg) and exemption != "designated_jurisdiction_r9":
            raise ValueError(
                "Rule 9 share fields are only valid for clearing_exemption='designated_jurisdiction_r9'"
            )
        r9_single_bps: int | None = None
        r9_agg_bps: int | None = None
        if has_r9_single:
            if arguments["r9_max_single_jurisdiction_share_bps"] is None:
                raise ValueError("r9_max_single_jurisdiction_share_bps must be an integer")
            r9_single_bps = req_int(
                arguments, "r9_max_single_jurisdiction_share_bps", min_val=0, max_val=10_000
            )
        if has_r9_agg:
            if arguments["r9_aggregate_jurisdictions_share_bps"] is None:
                raise ValueError("r9_aggregate_jurisdictions_share_bps must be an integer")
            r9_agg_bps = req_int(
                arguments, "r9_aggregate_jurisdictions_share_bps", min_val=0, max_val=10_000
            )
        if exemption == "designated_jurisdiction_r9":
            if ex_notice_filed and (r9_single_bps is None or r9_agg_bps is None):
                raise ValueError(
                    "designated_jurisdiction_r9 with exemption_notice_filed=true requires "
                    "r9_max_single_jurisdiction_share_bps and r9_aggregate_jurisdictions_share_bps"
                )
            if (r9_single_bps is None) != (r9_agg_bps is None):
                raise ValueError(
                    "r9_max_single_jurisdiction_share_bps and r9_aggregate_jurisdictions_share_bps "
                    "must be supplied together"
                )
            if r9_single_bps is not None and r9_agg_bps is not None and r9_agg_bps < r9_single_bps:
                raise ValueError(
                    "r9_aggregate_jurisdictions_share_bps must be >= r9_max_single_jurisdiction_share_bps"
                )

        has_r10_part = "r10_compression_participants" in arguments
        has_r10_indep = "r10_independent_operator" in arguments
        if (has_r10_part or has_r10_indep) and exemption != "portfolio_compression_r10":
            raise ValueError(
                "Rule 10 compression fields are only valid for clearing_exemption='portfolio_compression_r10'"
            )
        r10_participants: int | None = None
        r10_indep_op: bool | None = None
        if exemption == "portfolio_compression_r10":
            if not (has_r10_part and has_r10_indep):
                raise ValueError(
                    "portfolio_compression_r10 requires r10_compression_participants and r10_independent_operator"
                )
            if arguments["r10_compression_participants"] is None:
                raise ValueError("r10_compression_participants must be an integer")
            r10_participants = req_int(
                arguments, "r10_compression_participants", min_val=0, max_val=MAX_COUNT
            )
            r10_indep_op = _req_bool_strict(arguments, "r10_independent_operator")

        clr_bd = req_int(arguments, "clearing_business_days_elapsed", min_val=0, max_val=MAX_DAYS)
        mat_dt = _opt_iso_strict(arguments, "maturity_or_termination_date")
        if mat_dt is not None and mat_dt < cp_start:
            raise ValueError("maturity_or_termination_date must be on or after calc_period_start_date")

        thresh_reached = avg_pos >= clr_thresh
        exit_pos = exit_pos_opt if exit_pos_opt is not None else avg_pos
        exit_elig = (
            already_triggered
            and exit_pos < clr_exit_thresh
            and months_below >= clr_exit_months
            and stayed_below
        )
        exited = exit_elig and exit_submitted
        obligation_in_force = already_triggered or (thresh_reached and gov_dt >= prescribed)
        subject = obligation_in_force and (not exited)

        if exemption == "exempt_affiliate_r8":
            ex_applied = ex_notice_filed
        elif exemption == "designated_jurisdiction_r9":
            ex_applied = (
                ex_notice_filed
                and r9_single_bps is not None
                and r9_agg_bps is not None
                and r9_single_bps <= r9_single_cap
                and r9_agg_bps <= r9_agg_cap
            )
        elif exemption == "portfolio_compression_r10":
            ex_applied = (
                r10_participants is not None
                and r10_indep_op is not None
                and r10_participants >= r10_min_part
                and r10_indep_op
            )
        else:
            ex_applied = False

        clr_req = subject and (not ex_applied)
        clr_ok = (not clr_req) or (clr_bd <= clr_deadline_bd)
        clr_overdue = 0 if (not clr_req) else max(0, clr_bd - clr_deadline_bd)
        earliest_dest = (
            _add_calendar_months_clamped(mat_dt, clr_ret_years * 12).isoformat()
            if mat_dt is not None
            else None
        )
        regime = "cap571an_fixed_schedule_2" if cp_start < an_formulaic_start else "cap571an_formulaic_recurring"

        res = _base_receipt(
            mode=mode,
            governing_date=gov_dt.isoformat(),
            regime_applied=regime,
            reporting_rewrite_regime=rewrite_regime,
            reporting_threshold_usd_cents=rep_thresh,
            reporting_deadline_business_days=rep_deadline_bd,
            clearing_threshold_usd_cents=clr_thresh,
            clearing_exit_threshold_usd_cents=clr_exit_thresh,
            clearing_deadline_business_days=clr_deadline_bd,
            record_retention_years=clr_ret_years,
            fee_per_txn_month_hk_cents=fee_per_txn_cents,
            pin=pin,
        )
        res.update(
            {
                "calc_period_start_date": cp_start.isoformat(),
                "calc_period_end_date": cp_end.isoformat(),
                "prescribed_day": prescribed.isoformat(),
                "clearing_threshold_reached": thresh_reached,
                "exit_eligible": exit_elig,
                "exited_clearing": exited,
                "prescribed_person_subject_to_clearing": subject,
                "exemption_applied": ex_applied,
                "clearing_required": clr_req,
                "clearing_deadline_ok": clr_ok,
                "clearing_business_days_overdue": clr_overdue,
                "record_retention_earliest_destruction_date": earliest_dest,
                "all_gates_passed": clr_ok,
            }
        )
        return res

    # mode == "hktr_reporting_fee"
    txns = req_int(arguments, "month_end_outstanding_transactions", min_val=0, max_val=MAX_COUNT)
    months = req_int(arguments, "months_billed", min_val=1, max_val=12)
    if "prior_ytd_fee_paid_hk_cents" in arguments:
        if arguments["prior_ytd_fee_paid_hk_cents"] is None:
            raise ValueError("prior_ytd_fee_paid_hk_cents must be an integer")
        prior_ytd_paid = req_int(
            arguments,
            "prior_ytd_fee_paid_hk_cents",
            min_val=0,
            max_val=MAX_AMOUNT_CENTS,
        )
    else:
        prior_ytd_paid = 0

    pre_m, c16_m, c17_m, uncapped_m = _split_billing_months_by_year(gov_dt, months, ao_start, ao_cap_removed)
    capped_m = c16_m + c17_m
    if capped_m == 0 and prior_ytd_paid > 0:
        raise ValueError(
            "prior_ytd_fee_paid_hk_cents > 0 is only valid when the billing window includes capped months (2016-05..2017-06)"
        )
    fee_active = (capped_m + uncapped_m) > 0
    gross_2016 = txns * c16_m * fee_per_txn_cents
    gross_2017 = txns * c17_m * fee_per_txn_cents
    uncapped_gross = txns * uncapped_m * fee_per_txn_cents
    gross = gross_2016 + gross_2017 + uncapped_gross
    cap_applies = capped_m > 0
    cap_cents = prior_annual_cap_cents if cap_applies else 0
    rem_first_cap = max(0, prior_annual_cap_cents - prior_ytd_paid)
    pay_2016 = min(gross_2016, rem_first_cap) if c16_m > 0 else 0
    cap_2017 = prior_annual_cap_cents if c16_m > 0 else rem_first_cap
    pay_2017 = min(gross_2017, cap_2017) if c17_m > 0 else 0
    payable = pay_2016 + pay_2017 + uncapped_gross

    if not fee_active:
        regime = "pre_cap571ao"
    elif capped_m > 0 and uncapped_m == 0:
        regime = "cap571ao_capped_1_5m"
    elif capped_m > 0 and uncapped_m > 0:
        regime = "cap571ao_mixed_cap_transition"
    else:
        regime = "cap571ao_uncapped"

    res = _base_receipt(
        mode=mode,
        governing_date=gov_dt.isoformat(),
        regime_applied=regime,
        reporting_rewrite_regime=rewrite_regime,
        reporting_threshold_usd_cents=rep_thresh,
        reporting_deadline_business_days=rep_deadline_bd,
        clearing_threshold_usd_cents=clr_thresh,
        clearing_exit_threshold_usd_cents=clr_exit_thresh,
        clearing_deadline_business_days=clr_deadline_bd,
        record_retention_years=rep_ret_years,
        fee_per_txn_month_hk_cents=fee_per_txn_cents,
        pin=pin,
    )
    res.update(
        {
            "tr_fee_regime_active": fee_active,
            "pre_commencement_months": pre_m,
            "capped_months": capped_m,
            "uncapped_months": uncapped_m,
            "gross_fee_hk_cents": gross,
            "annual_cap_applies": cap_applies,
            "annual_cap_hk_cents": cap_cents,
            "payable_fee_hk_cents": payable,
            "all_gates_passed": True,
        }
    )
    return res


HANDLERS = {
    "hk_cap571_otc_derivatives_eval": eval_cap571_otc_derivatives,
}
