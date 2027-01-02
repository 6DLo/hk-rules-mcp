"""Clean-room Cap. 111 Estate Duty abolition cutoff & transitional legacy evaluator.

Covers:
- Cap. 111 s. 2 application window: 1916-01-01 <= date_of_death < 2006-02-11
- Estate Duty abolition cutoff: 2006-02-11 (Ord. No. 21 of 2005; L.N. 210 of 2005)
  * Post-abolition probate route: Cap. 10 Part VA (ss. 60B-60E)
- Transitional Schedule 1 Part 25 (2005-07-15..2006-02-10):
  * Exempt <= HK$7,500,000; flat nominal HK$100 above HK$7,500,000 (s. 20A; unamended s. 32 does not apply)
  * Ord. No. 21 of 2005 s. 9 added "or amount" to s. 16(1), so late affidavits double HK$100 to HK$200
- Legacy Schedule 1 whole-estate slab scales with s. 32 marginal relief:
  * Part 24 (1998-04-01..2005-07-14): 0% / 5% / 10% / 15% (HK$7.5M / HK$9.0M / HK$10.5M)
  * Part 23 (1997-04-01..1998-03-31): 0% / 6% / 12% / 18% (HK$7.0M / HK$8.5M / HK$10.0M; Ord. No. 44 of 1997)
  * Part 22 (1996-04-01..1997-03-31): 0% / 6% / 12% / 18% (HK$6.5M / HK$8.0M / HK$9.5M; Ord. No. 27 of 1996)
  * 1916-01-01..1996-03-31 dates honestly step down to tier1_official_vectors (schedule_in_scope: false,
    s32_marginal_relief_applied: null, s16_limit_months/deadline populated when affidavit date supplied,
    s16_double_duty_applied: null because duty base is out of scope)
- Cap. 111 s. 16(1) late-affidavit double-duty trigger (12m standard / 18m foreign grant;
  applies to Parts 22-25 when duty > 0, never post-abolition or pre-1916-01-01)
- Cap. 111 s. 12(6) simple interest (actual/365): 4% p.a. first 6 months, 8% p.a. thereafter
  (zero pre-1916-01-01 and post-abolition; steps down to tier1_official_vectors for 1916-01-01..1996-03-31)
- Cap. 111 s. 31 quick succession relief (leasehold property or unincorporated business only):
  50% / 40% / 30% / 20% / 10% within 1 / 2 / 3 / 4 / 5 years (denied if first death < 1916-01-01)
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap111_estate_duty_abolition_cutoff.json"
RULE_ID = "tax.cap111.estate_duty_abolition"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"

MAX_CENTS = 1_000_000_000_000_000  # 10^15 cents = HK$10 trillion

MODES = (
    "estate_duty_eval",
    "interest_check",
    "quick_succession_relief",
)

PROPERTY_KINDS = (
    "leasehold_property",
    "unincorporated_business",
    "company_shares_or_other",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "estate_duty_eval": frozenset(
        {
            "mode",
            "date_of_death",
            "principal_value_cents",
            "affidavit_delivered_date",
            "foreign_grant_obtained",
        }
    ),
    "interest_check": frozenset(
        {
            "mode",
            "date_of_death",
            "payment_date",
            "unpaid_duty_cents",
        }
    ),
    "quick_succession_relief": frozenset(
        {
            "mode",
            "first_death_date",
            "second_death_date",
            "property_kind",
            "second_death_property_duty_cents",
        }
    ),
}

_ALL_KNOWN_KEYS = frozenset().union(*_ALLOWED_KEYS_BY_MODE.values())

_DUTY_THEOREMS = [
    "HKRules.Rules.IRD.EstateDutyAbolition.pre_commencement_always_zero_duty",
    "HKRules.Rules.IRD.EstateDutyAbolition.post_abolition_always_zero_duty",
    "HKRules.Rules.IRD.EstateDutyAbolition.pre_abolition_exempt_at_or_below_floor",
    "HKRules.Rules.IRD.EstateDutyAbolition.s32_marginal_relief_never_exceeds_raw",
    "HKRules.Rules.IRD.EstateDutyAbolition.s32_marginal_relief_never_exceeds_cap",
    "HKRules.Rules.IRD.EstateDutyAbolition.part25_transitional_bounded_by_hk100",
    "HKRules.Rules.IRD.EstateDutyAbolition.part25_exact_hk100_above_floor",
    "HKRules.Rules.IRD.EstateDutyAbolition.estate_duty_monotone_within_part",
    "HKRules.Rules.IRD.EstateDutyAbolition.s16_double_duty_exact_two_times",
    "HKRules.Rules.IRD.EstateDutyAbolition.s16_doubles_part25_nominal_when_delayed",
    "HKRules.Rules.IRD.EstateDutyAbolition.s16_foreign_grant_gives_longer_window",
    "HKRules.Rules.IRD.EstateDutyAbolition.s16_abolished_never_penalizes",
]

_INTEREST_THEOREMS = [
    "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_pre_commencement_always_zero_interest",
    "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_abolished_always_zero_interest",
    "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_interest_zero_when_unpaid_zero",
    "HKRules.Rules.IRD.EstateDutyAbolition.s12_6_phase_days_partition_total",
]

_QSR_THEOREMS = [
    "HKRules.Rules.IRD.EstateDutyAbolition.s31_pre_commencement_first_death_never_relieved",
    "HKRules.Rules.IRD.EstateDutyAbolition.s31_abolished_second_death_zero_duty",
    "HKRules.Rules.IRD.EstateDutyAbolition.s31_company_shares_never_relieved",
    "HKRules.Rules.IRD.EstateDutyAbolition.s31_relief_bounded_by_50pct",
    "HKRules.Rules.IRD.EstateDutyAbolition.s31_relief_pct_antitone_in_window",
]

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap111_estate_duty_eval",
        "description": (
            "Evaluate Hong Kong Estate Duty Ordinance (Cap. 111) s. 2 commencement (1916-01-01) "
            "and abolition cutoff (2006-02-11, Ord. No. 21 of 2005; Cap. 10 Pt. VA route), "
            "transitional Part 25 flat HK$100 duty (2005-07-15..2006-02-10; s. 16(1) doubles to HK$200 "
            "under Ord. No. 21 of 2005 s. 9), legacy Schedule 1 Parts 22-24 whole-estate slab duty "
            "with s. 32 marginal relief, s. 12(6) unpaid-duty interest (4%/8% actual/365), "
            "and s. 31 quick succession relief."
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
                        "Evaluation mode: estate_duty_eval (s. 2 window, Sch. 1 Pts. 22-25, s. 32 & s. 16(1)), "
                        "interest_check (s. 12(6) 4%/8%), or quick_succession_relief (s. 31)."
                    ),
                },
                "date_of_death": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of death (1900..2100) for estate_duty_eval and interest_check.",
                },
                "principal_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Net principal value of Hong Kong property passing on death in HK cents (s. 10(b) excludes non-HK property).",
                },
                "affidavit_delivered_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD estate duty affidavit delivery date for s. 16(1) (pair with foreign_grant_obtained).",
                },
                "foreign_grant_obtained": {
                    "type": "boolean",
                    "description": "Optional flag indicating foreign grant obtained prior to affidavit delivery (18m s. 16 window vs 12m standard).",
                },
                "payment_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD duty payment date (>= date_of_death) for interest_check.",
                },
                "unpaid_duty_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Unpaid estate duty principal in HK cents for s. 12(6) interest_check.",
                },
                "first_death_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of first death for quick_succession_relief.",
                },
                "second_death_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of second death (>= first_death_date) for quick_succession_relief.",
                },
                "property_kind": {
                    "type": "string",
                    "enum": list(PROPERTY_KINDS),
                    "description": "Asset class for s. 31 quick succession relief (leasehold or unincorporated business qualify; shares do not).",
                },
                "second_death_property_duty_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Estate duty attributable to the qualifying property on the second death in HK cents.",
                },
            },
        },
    }
]


def _reject_nulls_and_unknown_keys(arguments: dict[str, Any], mode: str) -> None:
    for key, val in arguments.items():
        if key not in _ALL_KNOWN_KEYS:
            raise ValueError(f"Unknown field '{key}'.")
        if val is None:
            raise ValueError(f"Field '{key}' cannot be null.")
    allowed = _ALLOWED_KEYS_BY_MODE[mode]
    for key in arguments:
        if key not in allowed:
            raise ValueError(f"Field '{key}' is not allowed for mode='{mode}'.")


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"Field '{field}' must be a strict YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.year < 1900 or parsed.year > 2100:
        raise ValueError(f"Field '{field}' year must be between 1900 and 2100.")
    return parsed


def _req_strict_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field '{key}'.")
    raw = arguments[key]
    if not isinstance(raw, bool):
        raise ValueError(f"Field '{key}' must be a JSON boolean.")
    return req_bool(arguments, key, default=False)


def _req_strict_int_cents(arguments: dict[str, Any], key: str) -> int:
    if key not in arguments:
        raise ValueError(f"Missing required integer field '{key}'.")
    raw = arguments[key]
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"Field '{key}' must be an integer (HK cents).")
    return req_int(arguments, key, min_val=0, max_val=MAX_CENTS)


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = (d.year * 12 + (d.month - 1)) + months
    ny = total_m // 12
    nm = (total_m % 12) + 1
    nd = min(d.day, calendar.monthrange(ny, nm)[1])
    return dt.date(ny, nm, nd)


def _eval_three_band_schedule(sched: dict[str, Any], principal_cents: int) -> dict[str, Any]:
    floor_cents = int(sched["exempt_floor_cents"])
    if principal_cents <= floor_cents:
        return {
            "band_rate_pct": 0,
            "raw_schedule_duty_cents": 0,
            "marginal_cap_cents": None,
            "s32_marginal_relief_applied": False,
            "s32_saving_cents": 0,
            "duty_before_s16_cents": 0,
        }
    for band in sched["bands"]:
        upper = band["upper_cents"]
        if upper is None or principal_cents <= int(upper):
            lower = int(band["lower_cents"])
            rate_pct = int(band["rate_pct"])
            lower_max_duty = int(band["lower_max_duty_cents"])
            raw = (principal_cents * rate_pct) // 100
            cap = lower_max_duty + (principal_cents - lower)
            if cap < raw:
                return {
                    "band_rate_pct": rate_pct,
                    "raw_schedule_duty_cents": raw,
                    "marginal_cap_cents": cap,
                    "s32_marginal_relief_applied": True,
                    "s32_saving_cents": raw - cap,
                    "duty_before_s16_cents": cap,
                }
            return {
                "band_rate_pct": rate_pct,
                "raw_schedule_duty_cents": raw,
                "marginal_cap_cents": cap,
                "s32_marginal_relief_applied": False,
                "s32_saving_cents": 0,
                "duty_before_s16_cents": raw,
            }
    raise ValueError("Schedule bands missing open-ended top band.")


def _eval_part25_schedule(sched: dict[str, Any], principal_cents: int) -> dict[str, Any]:
    """Part 25 flat nominal HK$100 above HK$7.5M; unamended s. 32 does not apply."""
    floor_cents = int(sched["exempt_floor_cents"])
    if principal_cents <= floor_cents:
        return {
            "band_rate_pct": None,
            "raw_schedule_duty_cents": 0,
            "marginal_cap_cents": None,
            "s32_marginal_relief_applied": False,
            "s32_saving_cents": 0,
            "duty_before_s16_cents": 0,
        }
    nominal = int(sched["nominal_duty_cents"])
    return {
        "band_rate_pct": None,
        "raw_schedule_duty_cents": nominal,
        "marginal_cap_cents": None,
        "s32_marginal_relief_applied": False,
        "s32_saving_cents": 0,
        "duty_before_s16_cents": nominal,
    }


def _select_schedule_key(dod: dt.date, cutoffs: dict[str, str]) -> str | None:
    d_iso = dod.isoformat()
    if d_iso >= cutoffs["part25_start"]:
        return "part25_2005_2006"
    if d_iso >= cutoffs["part24_start"]:
        return "part24_1998_2005"
    if d_iso >= cutoffs["part23_start"]:
        return "part23_1997_1998"
    if d_iso >= cutoffs["part22_start"]:
        return "part22_1996_1997"
    return None


def _eval_duty_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    dod = _parse_strict_iso(arguments.get("date_of_death"), "date_of_death")
    principal_cents = _req_strict_int_cents(arguments, "principal_value_cents")
    has_aff = "affidavit_delivered_date" in arguments
    has_fg = "foreign_grant_obtained" in arguments
    if has_aff != has_fg:
        raise ValueError("affidavit_delivered_date and foreign_grant_obtained must be supplied together.")
    aff_pair: tuple[dt.date, bool] | None = None
    if has_aff:
        aff_date = _parse_strict_iso(arguments.get("affidavit_delivered_date"), "affidavit_delivered_date")
        if aff_date < dod:
            raise ValueError("affidavit_delivered_date must be >= date_of_death.")
        fg = _req_strict_bool(arguments, "foreign_grant_obtained")
        aff_pair = (aff_date, fg)

    cutoffs = {str(k): str(v) for k, v in facts["cutoffs"].items()}
    citations = {str(k): str(v) for k, v in facts["citations"].items()}
    commencement = dt.date.fromisoformat(cutoffs["commencement_date"])
    abolition = dt.date.fromisoformat(cutoffs["abolition_date"])
    s16_cfg = facts["s16_limits_months"]

    if dod < commencement:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "estate_duty_eval",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "date_of_death": dod.isoformat(),
            "principal_value_cents": principal_cents,
            "regime_applied": "pre_commencement_pre_1916_01_01",
            "estate_duty_applies": False,
            "schedule_in_scope": True,
            "cap10_probate_route": False,
            "affidavit_required": False,
            "band_rate_pct": None,
            "raw_schedule_duty_cents": 0,
            "marginal_cap_cents": None,
            "s32_marginal_relief_applied": False,
            "s32_saving_cents": 0,
            "duty_before_s16_cents": 0,
            "s16_limit_months": None,
            "s16_deadline_date": None,
            "s16_double_duty_applied": False,
            "duty_cents": 0,
            "statutory_citation": citations["pre_commencement"],
            "lean_theorems": list(_DUTY_THEOREMS),
        }

    if dod >= abolition:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "estate_duty_eval",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "date_of_death": dod.isoformat(),
            "principal_value_cents": principal_cents,
            "regime_applied": "abolished_post_2006_02_11",
            "estate_duty_applies": False,
            "schedule_in_scope": True,
            "cap10_probate_route": True,
            "affidavit_required": False,
            "band_rate_pct": None,
            "raw_schedule_duty_cents": 0,
            "marginal_cap_cents": None,
            "s32_marginal_relief_applied": False,
            "s32_saving_cents": 0,
            "duty_before_s16_cents": 0,
            "s16_limit_months": None,
            "s16_deadline_date": None,
            "s16_double_duty_applied": False,
            "duty_cents": 0,
            "statutory_citation": citations["abolished"],
            "lean_theorems": list(_DUTY_THEOREMS),
        }

    sched_key = _select_schedule_key(dod, cutoffs)
    if sched_key is None:
        lim_months: int | None = None
        ddl_str: str | None = None
        if aff_pair is not None:
            _, fg = aff_pair
            lim_months = int(s16_cfg["foreign_grant"] if fg else s16_cfg["standard"])
            ddl_str = _add_months_clamped(dod, lim_months).isoformat()
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "estate_duty_eval",
            "verification_tier": VERIFICATION_TIER_STEP_DOWN,
            "date_of_death": dod.isoformat(),
            "principal_value_cents": principal_cents,
            "regime_applied": "pre_1996_schedule_out_of_scope",
            "estate_duty_applies": True,
            "schedule_in_scope": False,
            "cap10_probate_route": False,
            "affidavit_required": True,
            "band_rate_pct": None,
            "raw_schedule_duty_cents": None,
            "marginal_cap_cents": None,
            "s32_marginal_relief_applied": None,
            "s32_saving_cents": None,
            "duty_before_s16_cents": None,
            "s16_limit_months": lim_months,
            "s16_deadline_date": ddl_str,
            "s16_double_duty_applied": None,
            "duty_cents": None,
            "statutory_citation": citations["pre_1996_out_of_scope"],
            "lean_theorems": [],
        }

    sched = facts["schedules"][sched_key]
    if sched_key == "part25_2005_2006":
        ev = _eval_part25_schedule(sched, principal_cents)
        regime = "transitional_part25_2005_2006"
    else:
        ev = _eval_three_band_schedule(sched, principal_cents)
        regime = f"legacy_{sched_key}"

    base_duty = int(ev["duty_before_s16_cents"])
    lim_months = None
    ddl_str = None
    s16_applied = False
    final_duty = base_duty
    cite = str(sched["citation"])

    if aff_pair is not None:
        aff_date, fg = aff_pair
        lim_months = int(s16_cfg["foreign_grant"] if fg else s16_cfg["standard"])
        ddl_date = _add_months_clamped(dod, lim_months)
        ddl_str = ddl_date.isoformat()
        delayed = aff_date > ddl_date
        if delayed and base_duty > 0:
            s16_applied = True
            final_duty = int(s16_cfg["multiplier"]) * base_duty
            cite = f"{cite}; {citations['s16_delay']}"

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "estate_duty_eval",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "date_of_death": dod.isoformat(),
        "principal_value_cents": principal_cents,
        "regime_applied": regime,
        "estate_duty_applies": True,
        "schedule_in_scope": True,
        "cap10_probate_route": False,
        "affidavit_required": True,
        "band_rate_pct": ev["band_rate_pct"],
        "raw_schedule_duty_cents": ev["raw_schedule_duty_cents"],
        "marginal_cap_cents": ev["marginal_cap_cents"],
        "s32_marginal_relief_applied": ev["s32_marginal_relief_applied"],
        "s32_saving_cents": ev["s32_saving_cents"],
        "duty_before_s16_cents": base_duty,
        "s16_limit_months": lim_months,
        "s16_deadline_date": ddl_str,
        "s16_double_duty_applied": s16_applied,
        "duty_cents": final_duty,
        "statutory_citation": cite,
        "lean_theorems": list(_DUTY_THEOREMS),
    }


def _eval_interest_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    dod = _parse_strict_iso(arguments.get("date_of_death"), "date_of_death")
    pay_date = _parse_strict_iso(arguments.get("payment_date"), "payment_date")
    if pay_date < dod:
        raise ValueError("payment_date must be >= date_of_death.")
    unpaid_cents = _req_strict_int_cents(arguments, "unpaid_duty_cents")

    cutoffs = {str(k): str(v) for k, v in facts["cutoffs"].items()}
    citations = {str(k): str(v) for k, v in facts["citations"].items()}
    int_cfg = facts["interest_s12_6"]
    commencement = dt.date.fromisoformat(cutoffs["commencement_date"])
    part22_start = dt.date.fromisoformat(cutoffs["part22_start"])
    abolition = dt.date.fromisoformat(cutoffs["abolition_date"])
    basis = int(int_cfg["day_count_basis_days"])

    if dod < commencement:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "interest_check",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "date_of_death": dod.isoformat(),
            "payment_date": pay_date.isoformat(),
            "unpaid_duty_cents": unpaid_cents,
            "regime_applied": "pre_commencement_pre_1916_01_01",
            "estate_duty_applies": False,
            "cap10_probate_route": False,
            "six_month_cutoff_date": None,
            "total_days": 0,
            "phase1_days_at_4pct": 0,
            "phase2_days_at_8pct": 0,
            "phase1_interest_cents": 0,
            "phase2_interest_cents": 0,
            "total_interest_cents": 0,
            "total_payable_cents": 0,
            "day_count_basis_days": basis,
            "statutory_citation": citations["pre_commencement"],
            "lean_theorems": list(_INTEREST_THEOREMS),
        }

    if dod >= abolition:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "interest_check",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "date_of_death": dod.isoformat(),
            "payment_date": pay_date.isoformat(),
            "unpaid_duty_cents": unpaid_cents,
            "regime_applied": "abolished_post_2006_02_11",
            "estate_duty_applies": False,
            "cap10_probate_route": True,
            "six_month_cutoff_date": None,
            "total_days": 0,
            "phase1_days_at_4pct": 0,
            "phase2_days_at_8pct": 0,
            "phase1_interest_cents": 0,
            "phase2_interest_cents": 0,
            "total_interest_cents": 0,
            "total_payable_cents": 0,
            "day_count_basis_days": basis,
            "statutory_citation": citations["abolished"],
            "lean_theorems": list(_INTEREST_THEOREMS),
        }

    six_m_date = _add_months_clamped(dod, int(int_cfg["phase1_months"]))
    total_days = (pay_date - dod).days
    six_m_days = (six_m_date - dod).days
    p1_days = min(total_days, six_m_days)
    p2_days = total_days - p1_days
    p1_rate = int(int_cfg["phase1_rate_pct"])
    p2_rate = int(int_cfg["phase2_rate_pct"])
    p1_int = (unpaid_cents * p1_rate * p1_days) // (100 * basis)
    p2_int = (unpaid_cents * p2_rate * p2_days) // (100 * basis)
    tot_int = p1_int + p2_int

    in_horizon = dod >= part22_start
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "interest_check",
        "verification_tier": VERIFICATION_TIER_PROVED if in_horizon else VERIFICATION_TIER_STEP_DOWN,
        "date_of_death": dod.isoformat(),
        "payment_date": pay_date.isoformat(),
        "unpaid_duty_cents": unpaid_cents,
        "regime_applied": "legacy_s12_6_interest",
        "estate_duty_applies": True,
        "cap10_probate_route": False,
        "six_month_cutoff_date": six_m_date.isoformat(),
        "total_days": total_days,
        "phase1_days_at_4pct": p1_days,
        "phase2_days_at_8pct": p2_days,
        "phase1_interest_cents": p1_int,
        "phase2_interest_cents": p2_int,
        "total_interest_cents": tot_int,
        "total_payable_cents": unpaid_cents + tot_int,
        "day_count_basis_days": basis,
        "statutory_citation": citations["s12_6_interest"] if in_horizon else citations["s12_6_pre_1996_unverified"],
        "lean_theorems": list(_INTEREST_THEOREMS) if in_horizon else [],
    }


def _eval_qsr_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    d1 = _parse_strict_iso(arguments.get("first_death_date"), "first_death_date")
    d2 = _parse_strict_iso(arguments.get("second_death_date"), "second_death_date")
    if d2 < d1:
        raise ValueError("second_death_date must be >= first_death_date.")
    property_kind = req_enum(arguments, "property_kind", PROPERTY_KINDS)
    duty_cents = _req_strict_int_cents(arguments, "second_death_property_duty_cents")

    cutoffs = {str(k): str(v) for k, v in facts["cutoffs"].items()}
    citations = {str(k): str(v) for k, v in facts["citations"].items()}
    pct_table = facts["s31_relief_pcts"]
    commencement = dt.date.fromisoformat(cutoffs["commencement_date"])
    abolition = dt.date.fromisoformat(cutoffs["abolition_date"])

    if d2 >= abolition:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "quick_succession_relief",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "first_death_date": d1.isoformat(),
            "second_death_date": d2.isoformat(),
            "property_kind": property_kind,
            "second_death_property_duty_cents": duty_cents,
            "regime_applied": "abolished_post_2006_02_11",
            "estate_duty_applies": False,
            "cap10_probate_route": True,
            "s31_eligible": False,
            "relief_pct": 0,
            "relief_cents": 0,
            "net_duty_cents": 0,
            "denial_reason": None,
            "statutory_citation": citations["abolished"],
            "lean_theorems": list(_QSR_THEOREMS),
        }

    if d1 < commencement:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "quick_succession_relief",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "first_death_date": d1.isoformat(),
            "second_death_date": d2.isoformat(),
            "property_kind": property_kind,
            "second_death_property_duty_cents": duty_cents,
            "regime_applied": "legacy_s31_quick_succession",
            "estate_duty_applies": d2 >= commencement,
            "cap10_probate_route": False,
            "s31_eligible": False,
            "relief_pct": 0,
            "relief_cents": 0,
            "net_duty_cents": duty_cents if d2 >= commencement else 0,
            "denial_reason": "first_death_pre_cap111_commencement_s2",
            "statutory_citation": citations["pre_commencement"],
            "lean_theorems": list(_QSR_THEOREMS),
        }

    if property_kind == "company_shares_or_other":
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "quick_succession_relief",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "first_death_date": d1.isoformat(),
            "second_death_date": d2.isoformat(),
            "property_kind": property_kind,
            "second_death_property_duty_cents": duty_cents,
            "regime_applied": "legacy_s31_quick_succession",
            "estate_duty_applies": True,
            "cap10_probate_route": False,
            "s31_eligible": False,
            "relief_pct": 0,
            "relief_cents": 0,
            "net_duty_cents": duty_cents,
            "denial_reason": "property_not_leasehold_or_business_s31",
            "statutory_citation": citations["s31_relief"],
            "lean_theorems": list(_QSR_THEOREMS),
        }

    relief_pct = 0
    if d2 <= _add_months_clamped(d1, 12):
        relief_pct = int(pct_table["within_1_year"])
    elif d2 <= _add_months_clamped(d1, 24):
        relief_pct = int(pct_table["within_2_years"])
    elif d2 <= _add_months_clamped(d1, 36):
        relief_pct = int(pct_table["within_3_years"])
    elif d2 <= _add_months_clamped(d1, 48):
        relief_pct = int(pct_table["within_4_years"])
    elif d2 <= _add_months_clamped(d1, 60):
        relief_pct = int(pct_table["within_5_years"])

    if relief_pct == 0:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "quick_succession_relief",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "first_death_date": d1.isoformat(),
            "second_death_date": d2.isoformat(),
            "property_kind": property_kind,
            "second_death_property_duty_cents": duty_cents,
            "regime_applied": "legacy_s31_quick_succession",
            "estate_duty_applies": True,
            "cap10_probate_route": False,
            "s31_eligible": False,
            "relief_pct": 0,
            "relief_cents": 0,
            "net_duty_cents": duty_cents,
            "denial_reason": "exceeds_5_year_window_s31",
            "statutory_citation": citations["s31_relief"],
            "lean_theorems": list(_QSR_THEOREMS),
        }

    relief_cents = (duty_cents * relief_pct) // 100
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "quick_succession_relief",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "first_death_date": d1.isoformat(),
        "second_death_date": d2.isoformat(),
        "property_kind": property_kind,
        "second_death_property_duty_cents": duty_cents,
        "regime_applied": "legacy_s31_quick_succession",
        "estate_duty_applies": True,
        "cap10_probate_route": False,
        "s31_eligible": True,
        "relief_pct": relief_pct,
        "relief_cents": relief_cents,
        "net_duty_cents": duty_cents - relief_cents,
        "denial_reason": None,
        "statutory_citation": citations["s31_relief"],
        "lean_theorems": list(_QSR_THEOREMS),
    }


def eval_cap111_estate_duty(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object.")
    if "mode" in arguments and arguments["mode"] is None:
        raise ValueError("Field 'mode' cannot be null.")
    mode = req_enum(arguments, "mode", MODES)
    _reject_nulls_and_unknown_keys(arguments, mode)
    facts = load_fact_json(FACT_FILE)
    if mode == "estate_duty_eval":
        res = _eval_duty_mode(arguments, facts)
    elif mode == "interest_check":
        res = _eval_interest_mode(arguments, facts)
    else:
        res = _eval_qsr_mode(arguments, facts)
    res["fact_provenance"] = fact_pin_for(FACT_FILE)
    return res


HANDLERS = {
    "hk_cap111_estate_duty_eval": eval_cap111_estate_duty,
}
