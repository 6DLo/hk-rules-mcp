"""Clean-room Cap. 4A O. 62 / O. 62A taxation of costs, review windows & court scales evaluator.

Covers:
- Cap. 4A O. 62 rr. 21, 21A, 21B, 21C, 21D, 22 & 9D taxation & payment deadlines (post-2009-04-02 CJR):
  - NOCT service (7d, r. 21(2)), 3-month bill commencement window (r. 22(1); delay risk only, no bar),
    2-year outer bar (r. 22(7); bars commencement without leave)
  - Setting-down service (7d, r. 21A(2)), provisional taxation order nisi (14d, r. 21B(3))
  - Oral hearing notice (7d, r. 21C(2)), withdrawal fee concession (7d, r. 21D)
  - Summary assessment standard payment window (14d, r. 9D)
  - Cap. 4A O. 3 r. 2(5) (periods <= 7d exclude Sundays & general holidays) and O. 3 r. 4
    (court-office filing deadlines expiring on Saturday, Sunday, or general holiday roll to next open Registry day)
- Cap. 4A O. 62A costs offers & sanctioned payments in taxation proceedings (post-2009-04-02):
  - 14-day acceptance-without-leave window (distinct from substantive O. 22 28-day window)
  - Consequence triggers (r. 18 paying-party payment: allowed <= offered;
    r. 19(1) receiving-party offer: STRICT allowed > offered, matching HK O. 22 r. 24(1))
  - Enhanced interest uplift ceiling of 10% (1000 bps) above judgment rate (exact integer floor)
- Cap. 4A O. 62 rr. 33, 34 & 35 review clocks (14 days each, with mandatory prerequisites):
  - r. 33(2): Master review within 14d (barred after certificate signed)
  - r. 34(4): Request written reasons within 14d of review
  - r. 35(1)-(2): Judge review within 14d of signed certificate (requires r. 34(4) written reasons)
- Scales & thresholds (Cap. 4A O. 62 rr. 13(1A), 28A, Sch. 2 Pt. II; Cap. 336 s. 32(1); Cap. 336H O. 62 r. 32(1A)):
  - Chief Judicial Clerk provisional taxation ceiling HK$200,000 (pre-2009-04-02 historical HK$100,000)
  - High Court vs District Court costs-scale penalty (HK$1M pre-2018-12-03, HK$3M post-2018-12-03 L.N. 131/2018; 2/3 cap)
  - Litigant in person costs (r. 28A: 2/3 solicitor cap with loss; min(HK$200/hr, 2/3 solicitor equiv) without loss; Sch. 2 excluded)
  - Default judgment fixed costs for legally represented plaintiff (Sch. 2 Pt. II HK$10,000; ordinary-service O. 13/O. 19 scope)
- Separate non-statutory Hong Kong Judiciary Practice Direction 14.3 reference pin (`hk_regulator_nonstatutory`):
  - 28-day call-over return guide, 3 clear days List of Objections, Appendix A Statement of Costs format
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from collections.abc import Collection
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap4a_rhc_taxation_costs_scale.json"
PD_FACT_FILE = "facts/cap4a_pd14_3_costs_practice.json"
HOLIDAY_FACT_FILE = "facts/hk_public_holidays.json"
RULE_ID = "litigation.cap4a.rhc_taxation_costs_scale"
VERIFICATION_TIER = "tier3_lean4_proved"
TIER1 = "tier1_official_vectors"

MODES = (
    "taxation_deadlines",
    "costs_offer_o62a",
    "review_clocks",
    "court_scale_and_thresholds",
)

DEADLINE_ACTIONS = (
    "noct_service",
    "noct_commencement_3m",
    "noct_outer_bar_2y",
    "set_down_service",
    "provisional_order_nisi",
    "oral_hearing_notice",
    "withdrawal_fee_refund",
    "summary_assessment_payment",
)

COURT_OFFICE_FILING_ACTIONS = frozenset(
    {
        "noct_commencement_3m",
        "noct_outer_bar_2y",
        "provisional_order_nisi",
        "withdrawal_fee_refund",
    }
)

O62A_OFFERORS = (
    "paying_party_payment",
    "receiving_party_offer",
)

REVIEW_STAGES = (
    "r33_master_review",
    "r34_written_reasons",
    "r35_judge_review",
)

SCALE_CHECKS = (
    "chief_judicial_clerk_200k",
    "hc_vs_dc_costs_penalty",
    "litigant_in_person_r28a",
    "default_judgment_sch2_fixed",
)

COURTS = (
    "high_court",
    "district_court",
)

MAX_CENTS = 10**14
MAX_DAYS = 36500
MAX_RATE_BPS = 5000
MAX_HOUR_TENTHS = 100000
SATURDAY, SUNDAY = 5, 6

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cjr_o62_o62a_commencement": "2009-04-02",
    "cap336_dc_limit_3m_commencement": "2018-12-03",
}

DEADLINE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.add_months_day_within_month",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.deadline_within_time_iff_le",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.outer_bar_leave_overrides_deadline",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r22_3m_delay_does_not_bar_commencement",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls",
)

O62A_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_paying_trigger_iff_le",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_receiving_trigger_iff_gt",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_untriggered_zero_enhanced_interest",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o62a_enhanced_interest_monotone_amount",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls",
)

REVIEW_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.deadline_within_time_iff_le",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r33_signed_certificate_blocks_review",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.r35_missing_reasons_blocks_judge_review",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.o3_r4_non_filing_never_rolls",
)

SCALE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.cjc_200k_threshold_boundary",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.dc_limit_date_routing",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.dc_two_thirds_le_hc_costs",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.lip_loss_cap_and_sch2_exclusion",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.lip_no_loss_bounds",
    "HKRules.Rules.Cap4A.RhcTaxationCostsScale.sch2_default_fixed_costs_rule",
)

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "taxation_deadlines": frozenset(
        {
            "mode",
            "governing_date",
            "deadline_action",
            "event_date",
            "filing_date",
            "court_leave_granted",
        }
    ),
    "costs_offer_o62a": frozenset(
        {
            "mode",
            "governing_date",
            "offeror",
            "offer_date",
            "acceptance_date",
            "court_leave_granted",
            "other_party_agreed_costs",
            "offered_amount_cents",
            "taxed_allowed_cents",
            "judgment_rate_bps",
            "days_post_deadline",
        }
    ),
    "review_clocks": frozenset(
        {
            "mode",
            "governing_date",
            "review_stage",
            "trigger_date",
            "filing_date",
            "certificate_signed",
            "written_reasons_requested",
        }
    ),
    "court_scale_and_thresholds": frozenset(
        {
            "mode",
            "governing_date",
            "scale_check",
            "bill_amount_cents",
            "commenced_in_court",
            "judgment_amount_cents",
            "sufficient_reason_for_hc",
            "hc_equivalent_costs_cents",
            "pecuniary_loss_proved",
            "actual_loss_cents",
            "solicitor_equivalent_cents",
            "hours_tenths",
            "disbursements_cents",
            "legally_represented",
            "court_fees_cents",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap4a_taxation_costs_eval",
        "description": (
            "Evaluates Hong Kong RHC Cap. 4A O. 62 taxation deadlines (7d NOCT service with O. 3 r. 2(5), "
            "3m commencement window, 2y outer bar, 14d order nisi & O. 3 r. 4 Registry rollover, 14d "
            "summary assessment), O. 62A costs offers (14d acceptance window, r. 19(1) strict > trigger, "
            "10% enhanced interest uplift), O. 62 rr. 33-35 14d review clocks & prerequisites, HK$200k "
            "Chief Judicial Clerk cap (O. 62 r. 13(1A)), HC-vs-DC costs penalty (Cap. 336 s. 32 "
            "HK$1M/HK$3M & 2/3 cap), r. 28A LIP costs (incl. 2/3 cap on no-loss claims), Sch. 2 Pt. II "
            "HK$10k fixed default costs, and separate non-statutory Judiciary PD 14.3 references "
            "(exact integer math, 0 floats)."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "governing_date"],
            "properties": {
                "mode": {"type": "string", "enum": list(MODES)},
                "governing_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD (>= 2009-04-02 CJR commencement).",
                },
                "deadline_action": {"type": "string", "enum": list(DEADLINE_ACTIONS)},
                "event_date": {"type": "string"},
                "filing_date": {"type": "string"},
                "court_leave_granted": {"type": "boolean"},
                "offeror": {"type": "string", "enum": list(O62A_OFFERORS)},
                "offer_date": {"type": "string"},
                "acceptance_date": {"type": "string"},
                "other_party_agreed_costs": {"type": "boolean"},
                "offered_amount_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "taxed_allowed_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "judgment_rate_bps": {"type": "integer", "minimum": 0, "maximum": MAX_RATE_BPS},
                "days_post_deadline": {"type": "integer", "minimum": 0, "maximum": MAX_DAYS},
                "review_stage": {"type": "string", "enum": list(REVIEW_STAGES)},
                "trigger_date": {"type": "string"},
                "certificate_signed": {"type": "boolean"},
                "written_reasons_requested": {"type": "boolean"},
                "scale_check": {"type": "string", "enum": list(SCALE_CHECKS)},
                "bill_amount_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "commenced_in_court": {"type": "string", "enum": list(COURTS)},
                "judgment_amount_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "sufficient_reason_for_hc": {"type": "boolean"},
                "hc_equivalent_costs_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "pecuniary_loss_proved": {"type": "boolean"},
                "actual_loss_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "solicitor_equivalent_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "hours_tenths": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_HOUR_TENTHS,
                    "description": "Hours spent expressed in tenths (e.g. 17.5 hours = 175).",
                },
                "disbursements_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
                "legally_represented": {"type": "boolean"},
                "court_fees_cents": {"type": "integer", "minimum": 0, "maximum": MAX_CENTS},
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str, *, min_date: dt.date | None = None) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string")
    if len(raw) != 10 or not _CANONICAL_ISO_RE.fullmatch(raw):
        raise ValueError(f"{field} must match canonical YYYY-MM-DD without whitespace")
    d = req_iso_date(raw, field)
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    if not (1900 <= d.year <= 2100):
        raise ValueError(f"{field} year must be within 1900..2100")
    if min_date is not None and d < min_date:
        raise ValueError(f"{field} {d.isoformat()} precedes CJR commencement {min_date.isoformat()}")
    return d


def _parse_optional_iso(
    arguments: dict[str, Any], field: str, *, min_date: dt.date | None = None
) -> dt.date | None:
    if field not in arguments:
        return None
    return _parse_strict_iso(arguments[field], field, min_date=min_date)


def _req_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int:
    val = req_int(arguments, field)
    if val < lo or val > hi:
        raise ValueError(f"{field} must be between {lo} and {hi}")
    return val


def _opt_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int) -> int | None:
    if field not in arguments:
        return None
    return _req_bounded_int(arguments, field, lo, hi)


def _req_strict_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments:
        raise ValueError(f"{field} is required")
    return req_bool(arguments, field, default=False)


def _opt_strict_bool(arguments: dict[str, Any], field: str) -> bool | None:
    if field not in arguments:
        return None
    return req_bool(arguments, field, default=False)


def _add_months_clamped(d: dt.date, delta_months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + delta_months
    target_year = total // 12
    target_month = (total % 12) + 1
    last_day = calendar.monthrange(target_year, target_month)[1]
    return dt.date(target_year, target_month, min(d.day, last_day))


def _add_short_days_o3_r2_5(d: dt.date, count: int, holidays: Collection[str]) -> dt.date:
    """Cap. 4A O. 3 r. 2(5): for periods <= 7 days, exclude Sundays and general holidays."""
    cur = d
    remaining = count
    while remaining > 0:
        cur += dt.timedelta(days=1)
        if cur.weekday() == SUNDAY or cur.isoformat() in holidays:
            continue
        remaining -= 1
    return cur


def _roll_court_day_o3_r4(
    raw_day: dt.date, is_court_filing: bool, holidays: Collection[str]
) -> tuple[dt.date, int]:
    """Cap. 4A O. 3 r. 4: Registry filing deadlines roll past Sat, Sun & general holidays."""
    if not is_court_filing:
        return raw_day, 0
    cur = raw_day
    steps = 0
    while cur.weekday() in (SATURDAY, SUNDAY) or cur.isoformat() in holidays:
        cur += dt.timedelta(days=1)
        steps += 1
    return cur, steps


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Omit optional field {k!r} instead of passing null")
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    cross_mode = sorted(set(arguments.keys()) - _ALLOWED_BY_MODE[mode])
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _check_disallowed_fields(arguments: dict[str, Any], disallowed: tuple[str, ...], ctx: str) -> None:
    bad = sorted(k for k in disallowed if k in arguments)
    if bad:
        raise ValueError(f"Field(s) not allowed for {ctx}: {', '.join(bad)}")


def _base_result(
    *,
    mode: str,
    regime_applied: str,
    governing_date: dt.date,
    statutory_citation: str,
    theorems: tuple[str, ...],
    include_pd_pin: bool = False,
    include_holiday_pin: bool = False,
    verification_tier: str = VERIFICATION_TIER,
) -> dict[str, Any]:
    prov = [fact_pin_for(FACT_FILE)]
    if include_pd_pin:
        prov.append(fact_pin_for(PD_FACT_FILE))
    if include_holiday_pin:
        prov.append(fact_pin_for(HOLIDAY_FACT_FILE))
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": verification_tier,
        "regime_applied": regime_applied,
        "mode": mode,
        "governing_date": governing_date.isoformat(),
        "statutory_citation": statutory_citation,
        "deadline_action": None,
        "deadline_limit_value": None,
        "deadline_limit_unit": None,
        "short_period_o3_r2_5": None,
        "court_office_filing": None,
        "event_date": None,
        "raw_deadline_date": None,
        "deadline_date": None,
        "rollover_days": None,
        "filing_date": None,
        "within_time": None,
        "days_overdue": None,
        "delay_penalty_risk": None,
        "court_leave_granted": None,
        "application_may_proceed": None,
        "offeror": None,
        "acceptance_window_days": None,
        "acceptance_deadline_date": None,
        "accepted_within_window": None,
        "leave_required_for_acceptance": None,
        "other_party_agreed_costs": None,
        "acceptance_effective": None,
        "offered_amount_cents": None,
        "taxed_allowed_cents": None,
        "offer_consequences_triggered": None,
        "indemnity_costs_triggered": None,
        "enhanced_interest_uplift_bps": None,
        "max_enhanced_rate_bps": None,
        "days_post_deadline": None,
        "enhanced_interest_cents": None,
        "review_stage": None,
        "prerequisite_satisfied": None,
        "certificate_signed": None,
        "written_reasons_requested": None,
        "scale_check": None,
        "bill_amount_cents": None,
        "cjc_limit_cents": None,
        "pre_cjr_cjc_limit_cents": None,
        "cjc_provisional_taxation_eligible": None,
        "requires_taxing_master": None,
        "commenced_in_court": None,
        "dc_jurisdiction_limit_cents": None,
        "judgment_amount_cents": None,
        "sufficient_reason_for_hc": None,
        "dc_scale_penalty_triggered": None,
        "applicable_scale": None,
        "hc_equivalent_costs_cents": None,
        "max_allowed_costs_cents": None,
        "pecuniary_loss_proved": None,
        "time_cap_cents": None,
        "time_allowed_cents": None,
        "disbursements_cents": None,
        "total_allowed_cents": None,
        "sch2_fixed_costs_applicable": None,
        "legally_represented": None,
        "fixed_profit_costs_cents": None,
        "court_fees_cents": None,
        "total_fixed_costs_cents": None,
        "scope_note": None,
        "pd14_3_call_over_return_days": None,
        "pd14_3_list_of_objections_clear_days": None,
        "pd14_3_summary_assessment_appendix": None,
        "pd14_3_reference_note": None,
        "lean_theorems": list(theorems),
        "fact_provenance": prov,
    }


def _eval_taxation_deadlines(
    arguments: dict[str, Any],
    governing_date: dt.date,
    commencement: dt.date,
    facts: dict[str, Any],
    pd_facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp.mcp_server import _apply_holiday_coverage_guard, load_holiday_coverage_years, load_holidays

    td = facts["taxation_deadlines"]
    action = req_enum(arguments, "deadline_action", DEADLINE_ACTIONS)
    event_date = _parse_optional_iso(arguments, "event_date", min_date=commencement)
    filing_date = _parse_optional_iso(arguments, "filing_date", min_date=commencement)
    leave_opt = _opt_strict_bool(arguments, "court_leave_granted")

    if leave_opt is not None and action != "noct_outer_bar_2y":
        raise ValueError("court_leave_granted is only allowed for deadline_action='noct_outer_bar_2y'")
    if filing_date is not None and event_date is None:
        raise ValueError("filing_date requires event_date")
    if event_date is not None and filing_date is not None and filing_date < event_date:
        raise ValueError("filing_date cannot precede event_date")

    action_spec: dict[str, tuple[int, str, str]] = {
        "noct_service": (int(td["noct_service_days"]), "days", "Cap. 4A O. 62 r. 21(2)"),
        "noct_commencement_3m": (int(td["noct_commencement_months"]), "months", "Cap. 4A O. 62 r. 22(1)"),
        "noct_outer_bar_2y": (int(td["noct_outer_bar_years"]), "years", "Cap. 4A O. 62 r. 22(7)"),
        "set_down_service": (int(td["set_down_service_days"]), "days", "Cap. 4A O. 62 r. 21A(2)"),
        "provisional_order_nisi": (int(td["provisional_order_nisi_days"]), "days", "Cap. 4A O. 62 r. 21B(3)"),
        "oral_hearing_notice": (int(td["oral_hearing_notice_days"]), "days", "Cap. 4A O. 62 r. 21C(2)"),
        "withdrawal_fee_refund": (int(td["withdrawal_fee_refund_days"]), "days", "Cap. 4A O. 62 r. 21D"),
        "summary_assessment_payment": (
            int(td["summary_assessment_payment_days"]),
            "days",
            "Cap. 4A O. 62 r. 9D",
        ),
    }
    limit_val, limit_unit, citation = action_spec[action]
    short_period = (limit_unit == "days") and (limit_val <= 7)
    court_filing = action in COURT_OFFICE_FILING_ACTIONS
    include_pd = action == "summary_assessment_payment"
    uses_holidays = event_date is not None and (short_period or court_filing)

    res = _base_result(
        mode="taxation_deadlines",
        regime_applied="cap4a_o62_cjr_post_2009",
        governing_date=governing_date,
        statutory_citation=citation,
        theorems=DEADLINE_LEAN_THEOREMS,
        include_pd_pin=include_pd,
        include_holiday_pin=uses_holidays,
    )
    res["deadline_action"] = action
    res["deadline_limit_value"] = limit_val
    res["deadline_limit_unit"] = limit_unit
    res["short_period_o3_r2_5"] = short_period
    res["court_office_filing"] = court_filing

    if include_pd:
        res["pd14_3_summary_assessment_appendix"] = str(pd_facts["summary_assessment_appendix"])
        res["pd14_3_reference_note"] = str(pd_facts["note"])

    if event_date is not None:
        holidays = load_holidays() if uses_holidays else frozenset()
        if limit_unit == "days":
            raw_deadline = (
                _add_short_days_o3_r2_5(event_date, limit_val, holidays)
                if short_period
                else event_date + dt.timedelta(days=limit_val)
            )
        elif limit_unit == "months":
            raw_deadline = _add_months_clamped(event_date, limit_val)
        else:
            raw_deadline = _add_months_clamped(event_date, limit_val * 12)

        deadline, rollover_days = _roll_court_day_o3_r4(raw_deadline, court_filing, holidays)
        res["event_date"] = event_date.isoformat()
        res["raw_deadline_date"] = raw_deadline.isoformat()
        res["deadline_date"] = deadline.isoformat()
        res["rollover_days"] = rollover_days

        if uses_holidays:
            years_checked = tuple(range(event_date.year, deadline.year + 1)) if short_period else (
                raw_deadline.year,
                deadline.year,
            )
            _apply_holiday_coverage_guard(res, years_checked, load_holiday_coverage_years())

        if filing_date is not None:
            within = filing_date <= deadline
            overdue = 0 if within else (filing_date - deadline).days
            res["filing_date"] = filing_date.isoformat()
            res["within_time"] = within
            res["days_overdue"] = overdue
            if action == "noct_outer_bar_2y":
                leave = False if leave_opt is None else leave_opt
                res["delay_penalty_risk"] = not within
                res["court_leave_granted"] = leave
                res["application_may_proceed"] = within or leave
            elif action == "noct_commencement_3m":
                # Cap. 4A O. 62 r. 22(1): missing 3m exposes party to delay/interest orders; does NOT bar filing.
                res["delay_penalty_risk"] = not within
                res["application_may_proceed"] = True
            else:
                res["application_may_proceed"] = within
        elif leave_opt is not None:
            raise ValueError("court_leave_granted requires filing_date")
    elif leave_opt is not None:
        raise ValueError("court_leave_granted requires event_date and filing_date")
    return res


def _eval_costs_offer_o62a(
    arguments: dict[str, Any],
    governing_date: dt.date,
    commencement: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp.mcp_server import _apply_holiday_coverage_guard, load_holiday_coverage_years, load_holidays

    cfg = facts["costs_offer_o62a"]
    window_days = int(cfg["acceptance_window_days"])
    uplift_bps = int(cfg["enhanced_interest_uplift_bps"])
    days_per_year = int(cfg["basis_days_per_year"])
    bps_denom = int(cfg["bps_denominator"])

    offeror = req_enum(arguments, "offeror", O62A_OFFERORS)
    offer_date = _parse_strict_iso(arguments.get("offer_date"), "offer_date", min_date=commencement)
    acceptance_date = _parse_optional_iso(arguments, "acceptance_date", min_date=commencement)
    leave_opt = _opt_strict_bool(arguments, "court_leave_granted")
    agreed_opt = _opt_strict_bool(arguments, "other_party_agreed_costs")
    offered_cents = _opt_bounded_int(arguments, "offered_amount_cents", 0, MAX_CENTS)
    allowed_cents = _opt_bounded_int(arguments, "taxed_allowed_cents", 0, MAX_CENTS)
    jrate_bps = _opt_bounded_int(arguments, "judgment_rate_bps", 0, MAX_RATE_BPS)
    days_post = _opt_bounded_int(arguments, "days_post_deadline", 0, MAX_DAYS)

    if acceptance_date is None and (leave_opt is not None or agreed_opt is not None):
        raise ValueError("court_leave_granted and other_party_agreed_costs require acceptance_date")
    if acceptance_date is not None and acceptance_date < offer_date:
        raise ValueError("acceptance_date cannot precede offer_date")
    if (offered_cents is None) != (allowed_cents is None):
        raise ValueError("offered_amount_cents and taxed_allowed_cents must be supplied together")
    if offered_cents is None and (jrate_bps is not None or days_post is not None):
        raise ValueError("judgment_rate_bps and days_post_deadline require offered_amount_cents and taxed_allowed_cents")
    if (jrate_bps is None) != (days_post is None):
        raise ValueError("judgment_rate_bps and days_post_deadline must be supplied together")

    holidays = load_holidays()
    raw_deadline = offer_date + dt.timedelta(days=window_days)
    deadline, rollover_days = _roll_court_day_o3_r4(raw_deadline, True, holidays)
    citation = (
        "Cap. 4A O. 62A rr. 8, 10 & 18"
        if offeror == "paying_party_payment"
        else "Cap. 4A O. 62A rr. 9 & 19-20"
    )
    res = _base_result(
        mode="costs_offer_o62a",
        regime_applied="cap4a_o62a_cjr_post_2009",
        governing_date=governing_date,
        statutory_citation=citation,
        theorems=O62A_LEAN_THEOREMS,
        include_holiday_pin=True,
    )
    res["offeror"] = offeror
    res["short_period_o3_r2_5"] = False
    res["court_office_filing"] = True
    res["event_date"] = offer_date.isoformat()
    res["raw_deadline_date"] = raw_deadline.isoformat()
    res["deadline_date"] = deadline.isoformat()
    res["rollover_days"] = rollover_days
    res["acceptance_window_days"] = window_days
    res["acceptance_deadline_date"] = deadline.isoformat()
    res["enhanced_interest_uplift_bps"] = uplift_bps

    _apply_holiday_coverage_guard(res, (raw_deadline.year, deadline.year), load_holiday_coverage_years())

    if acceptance_date is not None:
        within = acceptance_date <= deadline
        leave = False if leave_opt is None else leave_opt
        agreed = False if agreed_opt is None else agreed_opt
        res["filing_date"] = acceptance_date.isoformat()
        res["accepted_within_window"] = within
        res["leave_required_for_acceptance"] = not within
        res["court_leave_granted"] = leave
        res["other_party_agreed_costs"] = agreed
        res["acceptance_effective"] = within or leave or agreed

    if offered_cents is not None and allowed_cents is not None:
        if offeror == "paying_party_payment":
            # HK O. 62A r. 18(1): receiving party fails to do better iff allowed <= payment.
            triggered = allowed_cents <= offered_cents
        else:
            # HK O. 62A r. 19(1): strict ">" (receiving party beats own offer; matching HK O. 22 r. 24(1)).
            triggered = allowed_cents > offered_cents
        res["offered_amount_cents"] = offered_cents
        res["taxed_allowed_cents"] = allowed_cents
        res["offer_consequences_triggered"] = triggered
        res["indemnity_costs_triggered"] = triggered
        if jrate_bps is not None and days_post is not None:
            res["days_post_deadline"] = days_post
            if triggered and offeror == "receiving_party_offer":
                eff_rate = jrate_bps + uplift_bps
                interest = (allowed_cents * eff_rate * days_post) // (bps_denom * days_per_year)
                res["max_enhanced_rate_bps"] = eff_rate
                res["enhanced_interest_cents"] = interest
            elif triggered and offeror == "paying_party_payment":
                # Under O. 62A r. 18, receiving party loses post-judgment interest on allowed costs;
                # enhanced interest applies only to paying party's taxation costs (separate bill).
                res["max_enhanced_rate_bps"] = jrate_bps + uplift_bps
                res["enhanced_interest_cents"] = 0
            else:
                res["max_enhanced_rate_bps"] = 0
                res["enhanced_interest_cents"] = 0
    return res


def _eval_review_clocks(
    arguments: dict[str, Any],
    governing_date: dt.date,
    commencement: dt.date,
    facts: dict[str, Any],
) -> dict[str, Any]:
    from hk_rules_mcp.mcp_server import _apply_holiday_coverage_guard, load_holiday_coverage_years, load_holidays

    rc = facts["review_clocks"]
    stage = req_enum(arguments, "review_stage", REVIEW_STAGES)
    trigger_date = _parse_strict_iso(arguments.get("trigger_date"), "trigger_date", min_date=commencement)
    filing_date = _parse_optional_iso(arguments, "filing_date", min_date=commencement)
    cert_signed = _opt_strict_bool(arguments, "certificate_signed")
    reasons_req = _opt_strict_bool(arguments, "written_reasons_requested")

    if stage == "r33_master_review":
        if reasons_req is not None:
            raise ValueError("written_reasons_requested is only allowed for review_stage='r35_judge_review'")
        days = int(rc["r33_master_review_days"])
        citation = "Cap. 4A O. 62 r. 33(2)"
        cert_val = False if cert_signed is None else cert_signed
        prereq_ok = not cert_val
        reasons_val: bool | None = None
    elif stage == "r34_written_reasons":
        if cert_signed is not None or reasons_req is not None:
            raise ValueError("certificate_signed and written_reasons_requested are not allowed for r34_written_reasons")
        days = int(rc["r34_written_reasons_days"])
        citation = "Cap. 4A O. 62 r. 34(4)"
        cert_val = None
        reasons_val = None
        prereq_ok = True
    else:
        if cert_signed is not None:
            raise ValueError("certificate_signed is only allowed for review_stage='r33_master_review'")
        days = int(rc["r35_judge_review_days"])
        citation = "Cap. 4A O. 62 r. 35(1)-(2)"
        cert_val = None
        reasons_val = False if reasons_req is None else reasons_req
        prereq_ok = reasons_val

    if filing_date is not None and filing_date < trigger_date:
        raise ValueError("filing_date cannot precede trigger_date")

    holidays = load_holidays()
    raw_deadline = trigger_date + dt.timedelta(days=days)
    deadline, rollover_days = _roll_court_day_o3_r4(raw_deadline, True, holidays)

    res = _base_result(
        mode="review_clocks",
        regime_applied="cap4a_o62_cjr_post_2009",
        governing_date=governing_date,
        statutory_citation=citation,
        theorems=REVIEW_LEAN_THEOREMS,
        include_holiday_pin=True,
    )
    res["review_stage"] = stage
    res["deadline_limit_value"] = days
    res["deadline_limit_unit"] = "days"
    res["short_period_o3_r2_5"] = False
    res["court_office_filing"] = True
    res["event_date"] = trigger_date.isoformat()
    res["raw_deadline_date"] = raw_deadline.isoformat()
    res["deadline_date"] = deadline.isoformat()
    res["rollover_days"] = rollover_days
    res["certificate_signed"] = cert_val
    res["written_reasons_requested"] = reasons_val
    res["prerequisite_satisfied"] = prereq_ok

    _apply_holiday_coverage_guard(res, (raw_deadline.year, deadline.year), load_holiday_coverage_years())

    if filing_date is not None:
        within = filing_date <= deadline
        overdue = 0 if within else (filing_date - deadline).days
        res["filing_date"] = filing_date.isoformat()
        res["within_time"] = within
        res["days_overdue"] = overdue
        res["application_may_proceed"] = within and prereq_ok
    return res


def _eval_court_scale_and_thresholds(
    arguments: dict[str, Any],
    governing_date: dt.date,
    facts: dict[str, Any],
    pd_facts: dict[str, Any],
) -> dict[str, Any]:
    sc = facts["scales_and_thresholds"]
    dc_cutoff = dt.date.fromisoformat(str(facts["cutoffs"]["cap336_dc_limit_3m_commencement"]))
    scale_check = req_enum(arguments, "scale_check", SCALE_CHECKS)

    if scale_check == "chief_judicial_clerk_200k":
        _check_disallowed_fields(
            arguments,
            (
                "commenced_in_court",
                "judgment_amount_cents",
                "sufficient_reason_for_hc",
                "hc_equivalent_costs_cents",
                "pecuniary_loss_proved",
                "actual_loss_cents",
                "solicitor_equivalent_cents",
                "hours_tenths",
                "disbursements_cents",
                "legally_represented",
                "court_fees_cents",
            ),
            "scale_check='chief_judicial_clerk_200k'",
        )
        bill_cents = _req_bounded_int(arguments, "bill_amount_cents", 0, MAX_CENTS)
        cjc_limit = int(sc["chief_judicial_clerk_limit_post_2009_cents"])
        pre_limit = int(sc["chief_judicial_clerk_limit_pre_2009_cents"])
        eligible = bill_cents <= cjc_limit
        res = _base_result(
            mode="court_scale_and_thresholds",
            regime_applied="cap4a_o62_cjr_post_2009",
            governing_date=governing_date,
            statutory_citation="Cap. 4A O. 62 r. 13(1A)",
            theorems=SCALE_LEAN_THEOREMS,
            include_pd_pin=True,
        )
        res["scale_check"] = scale_check
        res["bill_amount_cents"] = bill_cents
        res["cjc_limit_cents"] = cjc_limit
        res["pre_cjr_cjc_limit_cents"] = pre_limit
        res["cjc_provisional_taxation_eligible"] = eligible
        res["requires_taxing_master"] = not eligible
        res["pd14_3_call_over_return_days"] = int(pd_facts["call_over_return_days"])
        res["pd14_3_list_of_objections_clear_days"] = int(pd_facts["list_of_objections_clear_days"])
        res["pd14_3_summary_assessment_appendix"] = str(pd_facts["summary_assessment_appendix"])
        res["pd14_3_reference_note"] = str(pd_facts["note"])
        return res

    if scale_check == "hc_vs_dc_costs_penalty":
        _check_disallowed_fields(
            arguments,
            (
                "bill_amount_cents",
                "pecuniary_loss_proved",
                "actual_loss_cents",
                "solicitor_equivalent_cents",
                "hours_tenths",
                "disbursements_cents",
                "legally_represented",
                "court_fees_cents",
            ),
            "scale_check='hc_vs_dc_costs_penalty'",
        )
        court = req_enum(arguments, "commenced_in_court", COURTS)
        judgment_cents = _req_bounded_int(arguments, "judgment_amount_cents", 0, MAX_CENTS)
        suff_opt = _opt_strict_bool(arguments, "sufficient_reason_for_hc")
        hc_costs = _opt_bounded_int(arguments, "hc_equivalent_costs_cents", 0, MAX_CENTS)

        if governing_date < dc_cutoff:
            dc_limit = int(sc["dc_limit_pre_2018_cents"])
            regime = "cap336_dc_limit_1m_pre_2018_12_03"
            citation = "Cap. 336 s. 32(1) (pre-2018); Cap. 336H O. 62 r. 32(1A)"
        else:
            dc_limit = int(sc["dc_limit_post_2018_cents"])
            regime = "cap336_dc_limit_3m_post_2018_12_03"
            citation = "Cap. 336 s. 32(1) (L.N. 131/2018); Cap. 336H O. 62 r. 32(1A)"

        num = int(sc["dc_scale_numerator"])
        den = int(sc["dc_scale_denominator"])
        if court == "district_court":
            if suff_opt is not None:
                raise ValueError("sufficient_reason_for_hc is only allowed when commenced_in_court='high_court'")
            suff_val: bool | None = None
            penalty = False
            scale = "district_court_two_thirds"
        else:
            suff_val = False if suff_opt is None else suff_opt
            penalty = (judgment_cents <= dc_limit) and (not suff_val)
            scale = "district_court_two_thirds" if penalty else "high_court_full"

        res = _base_result(
            mode="court_scale_and_thresholds",
            regime_applied=regime,
            governing_date=governing_date,
            statutory_citation=citation,
            theorems=SCALE_LEAN_THEOREMS,
        )
        res["scale_check"] = scale_check
        res["commenced_in_court"] = court
        res["dc_jurisdiction_limit_cents"] = dc_limit
        res["judgment_amount_cents"] = judgment_cents
        res["sufficient_reason_for_hc"] = suff_val
        res["dc_scale_penalty_triggered"] = penalty
        res["applicable_scale"] = scale
        if hc_costs is not None:
            res["hc_equivalent_costs_cents"] = hc_costs
            res["max_allowed_costs_cents"] = (
                (num * hc_costs) // den if scale == "district_court_two_thirds" else hc_costs
            )
        return res

    if scale_check == "litigant_in_person_r28a":
        _check_disallowed_fields(
            arguments,
            (
                "bill_amount_cents",
                "commenced_in_court",
                "judgment_amount_cents",
                "sufficient_reason_for_hc",
                "hc_equivalent_costs_cents",
                "legally_represented",
                "court_fees_cents",
            ),
            "scale_check='litigant_in_person_r28a'",
        )
        loss_proved = _req_strict_bool(arguments, "pecuniary_loss_proved")
        disb = _opt_bounded_int(arguments, "disbursements_cents", 0, MAX_CENTS)
        disb_val = 0 if disb is None else disb
        num = int(sc["lip_pecuniary_loss_numerator"])
        den = int(sc["lip_pecuniary_loss_denominator"])
        tier = VERIFICATION_TIER
        scope_note: str | None = None
        if loss_proved:
            if "hours_tenths" in arguments:
                raise ValueError("hours_tenths is only allowed when pecuniary_loss_proved=false")
            actual_loss = _req_bounded_int(arguments, "actual_loss_cents", 0, MAX_CENTS)
            sol_equiv = _req_bounded_int(arguments, "solicitor_equivalent_cents", 0, MAX_CENTS)
            time_cap = (num * sol_equiv) // den
            time_allowed = min(actual_loss, time_cap)
        else:
            if "actual_loss_cents" in arguments:
                raise ValueError("actual_loss_cents requires pecuniary_loss_proved=true")
            hours_tenths = _req_bounded_int(arguments, "hours_tenths", 0, MAX_HOUR_TENTHS)
            hourly_cap = int(sc["lip_no_loss_hourly_cap_cents"])
            hours_cap = (hourly_cap * hours_tenths) // 10
            sol_equiv_opt = _opt_bounded_int(arguments, "solicitor_equivalent_cents", 0, MAX_CENTS)
            if sol_equiv_opt is not None:
                two_thirds_cap = (num * sol_equiv_opt) // den
                time_cap = min(hours_cap, two_thirds_cap)
            else:
                time_cap = hours_cap
                tier = TIER1
                scope_note = (
                    "O. 62 r. 28A(2) 2/3 solicitor-equivalent cap was not verified because "
                    "solicitor_equivalent_cents was omitted."
                )
            time_allowed = time_cap

        res = _base_result(
            mode="court_scale_and_thresholds",
            regime_applied="cap4a_o62_r28a_lip",
            governing_date=governing_date,
            statutory_citation="Cap. 4A O. 62 r. 28A(1)-(5)",
            theorems=SCALE_LEAN_THEOREMS,
            verification_tier=tier,
        )
        res["scale_check"] = scale_check
        res["pecuniary_loss_proved"] = loss_proved
        res["time_cap_cents"] = time_cap
        res["time_allowed_cents"] = time_allowed
        res["disbursements_cents"] = disb_val
        res["total_allowed_cents"] = time_allowed + disb_val
        res["sch2_fixed_costs_applicable"] = False
        res["scope_note"] = scope_note
        return res

    # default_judgment_sch2_fixed
    _check_disallowed_fields(
        arguments,
        (
            "bill_amount_cents",
            "commenced_in_court",
            "sufficient_reason_for_hc",
            "hc_equivalent_costs_cents",
            "pecuniary_loss_proved",
            "actual_loss_cents",
            "solicitor_equivalent_cents",
            "hours_tenths",
            "disbursements_cents",
        ),
        "scale_check='default_judgment_sch2_fixed'",
    )
    legally_rep = _req_strict_bool(arguments, "legally_represented")
    court_fees = _opt_bounded_int(arguments, "court_fees_cents", 0, MAX_CENTS)
    fees_val = 0 if court_fees is None else court_fees
    judgment_opt = _opt_bounded_int(arguments, "judgment_amount_cents", 0, MAX_CENTS)
    dc_limit = int(sc["dc_limit_pre_2018_cents"]) if governing_date < dc_cutoff else int(sc["dc_limit_post_2018_cents"])

    fixed_profit = int(sc["sch2_default_judgment_represented_cents"]) if legally_rep else 0
    tier = VERIFICATION_TIER
    scope_note = (
        "Single-defendant ordinary-service O. 13/O. 19 High Court default judgment scope."
        if legally_rep
        else "Cap. 4A O. 62 r. 28A(5) excludes Sch. 2 fixed costs for litigants in person."
    )
    if legally_rep:
        if judgment_opt is None:
            tier = TIER1
            scope_note = (
                "Single-defendant ordinary-service O. 13/O. 19 HC scope; judgment_amount_cents omitted "
                "so District Court threshold eligibility is unverified."
            )
        elif judgment_opt <= dc_limit:
            tier = TIER1
            scope_note = (
                "Single-defendant ordinary-service O. 13/O. 19 HC scope; judgment_amount_cents is within "
                "the District Court limit so reduced/DC-scale fixed costs may apply."
            )

    citation = (
        "Cap. 4A O. 62 r. 32 & Sch. 2 Pt. II"
        if legally_rep
        else "Cap. 4A O. 62 r. 28A(5) (Sch. 2 excluded for LIP)"
    )
    res = _base_result(
        mode="court_scale_and_thresholds",
        regime_applied="cap4a_o62_sch2_post_2009",
        governing_date=governing_date,
        statutory_citation=citation,
        theorems=SCALE_LEAN_THEOREMS,
        verification_tier=tier,
    )
    res["scale_check"] = scale_check
    res["dc_jurisdiction_limit_cents"] = dc_limit
    res["judgment_amount_cents"] = judgment_opt
    res["legally_represented"] = legally_rep
    res["sch2_fixed_costs_applicable"] = legally_rep
    res["fixed_profit_costs_cents"] = fixed_profit
    res["court_fees_cents"] = fees_val
    res["total_fixed_costs_cents"] = fixed_profit + fees_val
    res["scope_note"] = scope_note
    return res


def eval_cap4a_taxation_costs(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    facts = load_fact_json(FACT_FILE)
    pd_facts = load_fact_json(PD_FACT_FILE)
    commencement = dt.date.fromisoformat(str(facts["cutoffs"]["cjr_o62_o62a_commencement"]))
    governing_date = _parse_strict_iso(arguments.get("governing_date"), "governing_date", min_date=commencement)

    if mode == "taxation_deadlines":
        return _eval_taxation_deadlines(arguments, governing_date, commencement, facts, pd_facts)
    if mode == "costs_offer_o62a":
        return _eval_costs_offer_o62a(arguments, governing_date, commencement, facts)
    if mode == "review_clocks":
        return _eval_review_clocks(arguments, governing_date, commencement, facts)
    return _eval_court_scale_and_thresholds(arguments, governing_date, facts, pd_facts)


HANDLERS = {
    "hk_cap4a_taxation_costs_eval": eval_cap4a_taxation_costs,
}
