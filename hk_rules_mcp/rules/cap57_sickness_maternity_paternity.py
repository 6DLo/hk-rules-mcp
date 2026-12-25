"""Cap. 57 Sickness Allowance, Maternity Leave & Paternity Leave 4/5ths ADW Evaluator plugin."""

from __future__ import annotations

import datetime as dt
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
FACT_FILE = "facts/cap57_sickness_maternity_paternity.json"
RULE_ID = "labour.cap57.sickness_maternity_paternity_pay"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_balance_capped_at_120_and_monotone",
    "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_balance_matches_every_consistent_s37_record",
    "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_four_day_gate_with_pregnancy_carve_out",
    "HKRules.Rules.Cap57.SicknessParentalLeave.four_fifths_pay_monotone_exact_and_le_full_adw",
    "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_14_week_regime_cutoff_2020_12_11",
    "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_weeks_11_to_14_capped_at_80k_and_rmlp_reimbursed",
    "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_5_day_regime_cutoff_2019_01_18",
    "HKRules.Rules.Cap57.SicknessParentalLeave.service_40_week_threshold_cliff_shared_by_all_leave_types",
    "HKRules.Rules.Cap57.SicknessParentalLeave.leave_receipt_routes_to_verified_branch_evaluators",
    "HKRules.Rules.Cap57.SicknessParentalLeave.sickness_cat2_flag_iff_paid_days_exceed_category_1_balance",
)
# Cited as well when expected_date_of_confinement is given.
EXPECTED_DATE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.SicknessParentalLeave.maternity_start_accepted_iff_s12_gives_it_for_a_s12AA_date",
    "HKRules.Rules.Cap57.SicknessParentalLeave.late_confinement_extends_leave_by_the_days_late_without_pay",
)
PATERNITY_EXPECTED_DATE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_start_accepted_iff_in_the_4_weeks_or_after_the_birth",
    "HKRules.Rules.Cap57.SicknessParentalLeave.paternity_days_in_doubt_iff_one_is_outside_the_s15E_period",
)
STATUTORY_CUTOFFS = {
    "cap57_maternity_14wk_80k_cap": "2020-12-11",
    "cap57_paternity_5_days": "2019-01-18",
}

LEAVE_TYPES = ("sickness", "maternity", "paternity")
MAX_WAGE_CENTS = 10**15
CUTOFF_MATERNITY_14WK = dt.date(2020, 12, 11)
CUTOFF_PATERNITY_5D = dt.date(2019, 1, 18)
FLOOR_PATERNITY_DATE = dt.date(2015, 2, 27)
# s.33(1): sickness allowance needs at least one completed month under a continuous contract.
MIN_SICKNESS_SERVICE_MONTHS = 1
CATEGORY_2_MAX_DAYS = 84
# Without the actual date, maternity leave starting this close before 11 December 2020 is in doubt. 98 days is a
# cautious margin, not a statutory limit.
CUTOFF_AMBIGUITY_DAYS = 98
# s.15E(3)(b) and Schedule 10 s.4: paternity leave ends 14 weeks from the birth, or 10 weeks for a birth before
# 11 December 2020. Both periods include the day of the birth.
PATERNITY_PERIOD_DAYS = 98
PATERNITY_PERIOD_DAYS_BEFORE_2020_12_11 = 70
# s.15E(3)(a): the period begins 4 weeks before the expected date of delivery.
PATERNITY_START_MAX_DAYS_BEFORE = 28
# s.12AA: basic maternity leave starts 4 weeks before the expected date of confinement, or 2 to 4 weeks by agreement.
MATERNITY_START_MIN_DAYS_BEFORE = 14
MATERNITY_START_MAX_DAYS_BEFORE = 28
# s.2: a miscarriage is before 24 weeks of pregnancy, or 28 weeks until 10 December 2020. The Ordinance does not say how
# to count them. These are the days left to an expected date at 40 weeks, the usual medical count.
MISCARRIAGE_DAYS_BEFORE_EXPECTED = 112
MISCARRIAGE_DAYS_BEFORE_EXPECTED_BEFORE_2020_12_11 = 84
# A confinement later than this is probably a mistyped date. 6 weeks is a cautious margin, not a statutory limit.
LATE_CONFINEMENT_CHECK_DAYS = 42

_ALLOWED_KEYS = frozenset(
    {
        "leave_type",
        "leave_commencement_date",
        "confinement_or_birth_date",
        "expected_date_of_confinement",
        "total_wages_12m_cents",
        "excluded_wages_12m_cents",
        "period_calendar_days",
        "excluded_days_12m",
        "has_continuous_contract",
        "continuous_employment_weeks",
        "completed_continuous_months",
        "prior_used_paid_sickness_days",
        "accumulated_paid_sickness_days_override",
        "category_1_sickness_days_override",
        "leave_days_requested",
        "has_medical_or_statutory_certificate",
        "is_pregnancy_related_sickness",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_sickness_parental_leave_eval",
        "description": (
            "Cap. 57 Parts III, IIIA & V sickness, maternity (14w HK$80k weeks 11-14 cap + RMLP vs 10w), "
            "and paternity (5d vs 3d) 4/5ths ADW leave pay evaluator. "
            + "employer_net_cost_cents assumes the employer's RMLP claim is approved. "
            "cat2_hospital_certificate_required means the employer may ask for a hospital certificate (s.33(5A)). "
            + "late_confinement_extra_unpaid_days is on top of statutory_max_days and unpaid_leave_entitlement_days "
            "(s.12(2)(b)). "
            + "No maternity leave pay is due for it (s.14(2)), but holiday pay may be (s.12(11))."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "leave_type": {
                    "type": "string",
                    "enum": list(LEAVE_TYPES),
                    "description": "Statutory leave category: sickness, maternity, or paternity.",
                },
                "leave_commencement_date": {
                    "type": "string",
                    "description": (
                        "First day of leave (YYYY-MM-DD). Basic maternity leave starts no later than the confinement. "
                        + "Paternity leave starts from 2015-02-27. If it starts before the birth, or the child was born "
                        "more than 4 weeks early, also give expected_date_of_confinement."
                    ),
                },
                "confinement_or_birth_date": {
                    "type": "string",
                    "description": (
                        "Actual confinement or birth date (YYYY-MM-DD). It decides the regime and when paternity leave "
                        "must end. If omitted, leave_commencement_date is assumed and paternity results are not certain."
                    ),
                },
                "expected_date_of_confinement": {
                    "type": "string",
                    "description": (
                        "Maternity or paternity leave: the expected date of confinement or delivery (YYYY-MM-DD). "
                        + "Maternity: use the date on the medical certificate. If given, basic leave must start 4 weeks "
                        "before it, or 2 to 4 weeks before it if the employer agrees (s.12AA). "
                        + "If the confinement came before that start date, leave starts on the confinement. Give "
                        "confinement_or_birth_date for this, and for the extra days after a late one. "
                        + "leave_commencement_date must not include earlier leave for illness (s.12(2)(c)). "
                        + "Paternity: give the expected date if the leave starts before the birth, or the child was born "
                        "more than 4 weeks early. The period for the leave begins 4 weeks before the expected date (s.15E(3)(a))."
                    ),
                },
                "total_wages_12m_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_WAGE_CENTS,
                    "description": "Total wages earned in the 12-month reference period in exact HK cents.",
                },
                "excluded_wages_12m_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_WAGE_CENTS,
                    "default": 0,
                    "description": "Wages paid for statutory excluded periods in HK cents (default 0).",
                },
                "period_calendar_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 366,
                    "default": 365,
                    "description": "Calendar days in the reference period (1..366, default 365).",
                },
                "excluded_days_12m": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 365,
                    "default": 0,
                    "description": "Days not worked or paid less than full wages (0..365, < period_calendar_days).",
                },
                "has_continuous_contract": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether employed under a Cap. 57 First Schedule continuous contract.",
                },
                "continuous_employment_weeks": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 5000,
                    "default": 52,
                    "description": (
                        "Full weeks employed before the leave. Maternity: count to the start date set under s.12AA, "
                        "not to an early confinement (s.14(2)(a)). Paternity: count to the day taken (s.15H)."
                    ),
                },
                "completed_continuous_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1200,
                    # No "default" here: omitting the months beside a recorded balance is not the same as 12 months.
                    "description": (
                        "Completed continuous months for sickness day accrual. Below 1, no sickness allowance. If omitted, "
                        "12 is assumed, but a recorded balance is used unchecked; supply both to have them checked."
                    ),
                },
                "prior_used_paid_sickness_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "default": 0,
                    "description": (
                        "Paid sickness days taken before this leave (default 0). Omit with a recorded balance. If the "
                        "employer kept no record, or lost or destroyed it (s.37(3)), use 0 and the actual months."
                    ),
                },
                "accumulated_paid_sickness_days_override": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 120,
                    "description": (
                        "Balance in the s.37 record (0..120), net of days already used. Needed for an exact result "
                        "after 36 months of service if any paid sickness days were used."
                    ),
                },
                "category_1_sickness_days_override": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 36,
                    "description": (
                        "Category 1 part of accumulated_paid_sickness_days_override in the s.37 record (0..36). "
                        "Needed for an exact category split after earlier sick leave."
                    ),
                },
                "leave_days_requested": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 120,
                    "description": (
                        "Leave days requested (defaults to 4 sickness, 98/70 maternity, 5/3 paternity). "
                        "Paternity: one run of consecutive days per call."
                    ),
                },
                "has_medical_or_statutory_certificate": {
                    "type": "boolean",
                    "default": True,
                    "description": "Whether required medical certificate or statutory declaration is produced.",
                },
                "is_pregnancy_related_sickness": {
                    "type": "boolean",
                    "default": False,
                    "description": "Cap. 57 s.33(3C) pregnancy checkup, post-confinement, or miscarriage flag.",
                },
            },
            "required": ["leave_type", "leave_commencement_date", "total_wages_12m_cents"],
            "additionalProperties": False,
        },
    }
]


def _check_bounded_int(val: Any, field: str, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {field!r} must be an integer (no booleans or decimals).")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {field!r} out of range ({min_val}..{max_val}).")
    return val


def _check_bool(val: Any, field: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"Field {field!r} must be a boolean.")
    return val


ASSUMED_DATE_NOTE = (
    "No confinement_or_birth_date was given and the actual date may fall on the other side of a change in the law. "
    "This assumes leave_commencement_date; supply the actual date."
)
ASSUMED_BIRTH_NOTE = (
    "No confinement_or_birth_date was given, so this assumes a birth on leave_commencement_date. The birth "
    "sets the number of days and when they must be taken (s.15E(2)-(3)); supply the actual date."
)
UNKNOWN_BIRTH_NOTE = (
    "No confinement_or_birth_date was given, so this assumes a birth on leave_commencement_date. The birth "
    "sets the number of days and when the period for them ends (s.15E(2)-(3)). "
    + "If the child has been born, supply the actual date. If not, check again after the birth."
)
BALANCE_NEEDS_RECORD_NOTE = (
    "Totals cannot show whether days were used after the balance reached 120. This is the highest possible balance; "
    "supply both sickness day overrides from the s.37 record."
)
SPLIT_NEEDS_RECORD_NOTE = (
    "The pay does not change, but the category 1 and 2 split depends on when earlier days were used. "
    "Supply both sickness day overrides from the s.37 record."
)
MATERNITY_TOO_LATE_ERROR = (
    "Basic maternity leave starts 4 weeks before expected_date_of_confinement, or by agreement as late as 2 weeks "
    "before it (s.12AA). A confinement after that does not move the start (s.12(2)(a)(ii))."
)
MATERNITY_TOO_EARLY_ERROR = (
    "Basic maternity leave starts at most 4 weeks before expected_date_of_confinement (s.12AA). "
    + "If the confinement came before the start date set under s.12AA, give it as confinement_or_birth_date and start "
    "on that day (s.12(2)(a)(ii))."
)
BEFORE_24_WEEKS_NOTE = (
    "By a 40-week count, this is before 24 weeks of pregnancy (28 until 10 December 2020). Unless the child was born "
    "alive, it is a miscarriage: sickness days, not maternity leave (ss.2, 33(3B))."
)
PATERNITY_BEFORE_24_WEEKS_NOTE = (
    "By a 40-week count, this birth was before 24 weeks of pregnancy (28 until 10 December 2020). Unless the "
    "child was born alive, it is a miscarriage, which gives no paternity leave (ss.2, 15E(5)(a))."
)
LATE_CONFINEMENT_NOTE = (
    "This confinement is more than 6 weeks after the expected date. The Ordinance sets no limit, but check both "
    "dates."
)
MATERNITY_SERVICE_NOTE = (
    "If this leave began with an early confinement, count the 40 weeks to the start date set under s.12AA "
    "instead (s.14(2)(a)), if not already done: 40 weeks by that date makes the leave paid."
)
PATERNITY_SERVICE_NOTE = (
    "The 40 weeks are tested for each day (s.15H). Evaluate the days from the first one with 40 full weeks "
    "before it separately, with wages and days counted up to the start of the whole run (s.15I)."
)
PATERNITY_EARLY_NOTE = (
    "This leave starts before the birth. Paternity leave counts only from 4 weeks before the expected date of "
    "delivery (s.15E(3)(a)). Supply expected_date_of_confinement."
)
PATERNITY_TOO_EARLY_ERROR = (
    "Paternity leave before the birth starts at most 4 weeks before expected_date_of_confinement (s.15E(3)(a)). "
    + "Leave out any earlier days, and count wages and service up to the new first day (ss.15H, 15I). "
    + "If the child was already born when the leave started, give the birth as confinement_or_birth_date."
)
PATERNITY_EARLY_BIRTH_NOTE = (
    "The child was already born, but this leave starts more than 4 weeks before the expected date. "
    + "By its words, the period begins 4 weeks before that date even after an early birth (s.15E(3)(a)), so days "
    "before then may not count. "
    + "If they do not, leave them out and count wages and service up to the new first day (ss.15H, 15I)."
)
PATERNITY_PERIOD_NOTE = (
    "The days after the period in s.15E(3) are in doubt. They count only if notified under s.15F(1) for "
    "a rest day, holiday or annual leave, so that s.15G(4) allows the day right after it. Check them."
)


def _check_sickness_record(
    months: int | None, gross_days: int, used: int, total: int | None, category_1: int | None
) -> None:
    """Reject figures that no s.37 record could contain (ss.33(2) and 37(1A))."""
    if total is None:
        if used > gross_days:
            raise ValueError("prior_used_paid_sickness_days exceeds the days accrued in completed_continuous_months.")
        return
    if used > 0:
        raise ValueError(
            "Supply accumulated_paid_sickness_days_override or prior_used_paid_sickness_days, not both: "
            "a recorded balance is already net of days used."
        )
    if months is None:
        return
    if total > gross_days:
        raise ValueError(
            "accumulated_paid_sickness_days_override exceeds the days accrued in completed_continuous_months."
        )
    if category_1 is not None and total - category_1 > max(0, gross_days - 36):
        raise ValueError("The sickness day overrides leave more category 2 days than could have accrued.")


def _is_before_24_weeks(confinement: dt.date, expected: dt.date) -> bool:
    """Whether a confinement was before 24 weeks of pregnancy (28 until 10 December 2020), by a 40-week count."""
    return (expected - confinement).days > (
        MISCARRIAGE_DAYS_BEFORE_EXPECTED
        if confinement >= CUTOFF_MATERNITY_14WK
        else MISCARRIAGE_DAYS_BEFORE_EXPECTED_BEFORE_2020_12_11
    )


def _assumed_date_note(leave_type: str, commencement: dt.date, expected: dt.date | None) -> str | None:
    """The note for a missing confinement or birth date, if the actual date could change the result."""
    if leave_type == "paternity":
        # The birth decides both the number of days and the period for taking them, so it always matters.
        return ASSUMED_BIRTH_NOTE if expected is None else UNKNOWN_BIRTH_NOTE
    # Leave starts no later than the confinement (s.12(2)(a)), so only leave before the cutoff is in doubt.
    if 0 < (CUTOFF_MATERNITY_14WK - commencement).days < CUTOFF_AMBIGUITY_DAYS:
        return ASSUMED_DATE_NOTE
    return None


def eval_sickness_parental_leave(
    *,
    leave_type: str,
    leave_commencement_date: str,
    confinement_or_birth_date: str | None = None,
    expected_date_of_confinement: str | None = None,
    total_wages_12m_cents: int,
    excluded_wages_12m_cents: int = 0,
    period_calendar_days: int = 365,
    excluded_days_12m: int = 0,
    has_continuous_contract: bool = True,
    continuous_employment_weeks: int = 52,
    completed_continuous_months: int | None = None,
    prior_used_paid_sickness_days: int = 0,
    accumulated_paid_sickness_days_override: int | None = None,
    category_1_sickness_days_override: int | None = None,
    leave_days_requested: int | None = None,
    has_medical_or_statutory_certificate: bool = True,
    is_pregnancy_related_sickness: bool = False,
) -> dict[str, Any]:
    """Evaluate Cap. 57 statutory sickness allowance, maternity leave pay, or paternity leave pay."""
    if not isinstance(leave_type, str) or leave_type not in LEAVE_TYPES:
        raise ValueError(f"Field 'leave_type' must be one of {LEAVE_TYPES}.")
    commencement_date = req_iso_date(leave_commencement_date, "leave_commencement_date")
    cutoff_ref_date = (
        commencement_date
        if confinement_or_birth_date is None
        else req_iso_date(confinement_or_birth_date, "confinement_or_birth_date")
    )
    expected_date = (
        None
        if expected_date_of_confinement is None
        else req_iso_date(expected_date_of_confinement, "expected_date_of_confinement")
    )

    _check_bounded_int(total_wages_12m_cents, "total_wages_12m_cents", 0, MAX_WAGE_CENTS)
    _check_bounded_int(excluded_wages_12m_cents, "excluded_wages_12m_cents", 0, MAX_WAGE_CENTS)
    _check_bounded_int(period_calendar_days, "period_calendar_days", 1, 366)
    _check_bounded_int(excluded_days_12m, "excluded_days_12m", 0, 365)
    _check_bool(has_continuous_contract, "has_continuous_contract")
    _check_bounded_int(continuous_employment_weeks, "continuous_employment_weeks", 0, 5000)
    months_supplied = completed_continuous_months
    completed_continuous_months = 12 if months_supplied is None else months_supplied
    _check_bounded_int(completed_continuous_months, "completed_continuous_months", 0, 1200)
    _check_bounded_int(prior_used_paid_sickness_days, "prior_used_paid_sickness_days", 0, 10000)
    if accumulated_paid_sickness_days_override is not None:
        _check_bounded_int(
            accumulated_paid_sickness_days_override,
            "accumulated_paid_sickness_days_override",
            0,
            120,
        )
    if category_1_sickness_days_override is not None:
        _check_bounded_int(category_1_sickness_days_override, "category_1_sickness_days_override", 0, 36)
    if leave_days_requested is not None:
        _check_bounded_int(leave_days_requested, "leave_days_requested", 0, 120)
    _check_bool(has_medical_or_statutory_certificate, "has_medical_or_statutory_certificate")
    _check_bool(is_pregnancy_related_sickness, "is_pregnancy_related_sickness")

    if excluded_wages_12m_cents > total_wages_12m_cents:
        raise ValueError("excluded_wages_12m_cents cannot exceed total_wages_12m_cents.")
    if excluded_days_12m >= period_calendar_days:
        raise ValueError("excluded_days_12m must be strictly less than period_calendar_days.")
    if category_1_sickness_days_override is not None:
        if accumulated_paid_sickness_days_override is None:
            raise ValueError("category_1_sickness_days_override needs accumulated_paid_sickness_days_override.")
        cat2_implied = accumulated_paid_sickness_days_override - category_1_sickness_days_override
        if not 0 <= cat2_implied <= 84:
            raise ValueError("The sickness day overrides must leave 0..84 category 2 days.")
    if expected_date is not None and leave_type == "sickness":
        raise ValueError("expected_date_of_confinement is only for maternity or paternity leave.")

    facts = load_fact_json(FACT_FILE)
    pay_num = int(facts["daily_pay_fraction_numerator"])
    pay_den = int(facts["daily_pay_fraction_denominator"])

    counted_wages_cents = total_wages_12m_cents - excluded_wages_12m_cents
    counted_days = period_calendar_days - excluded_days_12m
    average_daily_wage_cents = counted_wages_cents // counted_days
    daily_four_fifths_adw_cents = (counted_wages_cents * pay_num) // (counted_days * pay_den)

    def four_fifths_pay_for_days(days: int) -> int:
        return (counted_wages_cents * pay_num * days) // (counted_days * pay_den)

    gross_accrued_sickness_days = 0
    available_sickness_balance = 0
    cat1_balance_days = 0
    cat2_balance_days = 0
    remaining_sickness_balance_days = 0
    four_day_gate_satisfied = False
    service_40w_satisfied = continuous_employment_weeks >= 40
    is_14_week_regime = False
    days_w1_10 = 0
    days_w11_14 = 0
    weeks_1_to_10_pay_cents = 0
    weeks_11_to_14_uncapped_cents = 0
    weeks_11_to_14_capped_pay_cents = 0
    weeks_11_to_14_80k_cap_applied = False
    unpaid_leave_entitlement_days = 0
    rmlp_government_reimbursement_cents = 0
    days_before_expected: int | None = None
    late_confinement_days: int | None = None

    if leave_type == "sickness":
        s_facts = facts["sickness_allowance"]
        init_months = int(s_facts["accrual_initial_tier_months"])
        rate_first = int(s_facts["accrual_first_12_months_days_per_month"])
        rate_after = int(s_facts["accrual_after_12_months_days_per_month"])
        cat1_max = int(s_facts["category_1_max_days"])
        total_cap = int(s_facts["total_accumulation_cap_days"])
        min_consec = int(s_facts["min_consecutive_sickness_days"])
        preg_min = int(s_facts["pregnancy_exception_min_days"])

        schedule_regime = "cap57_part_v_sickness"
        statutory_max_days = total_cap
        days_req = min_consec if leave_days_requested is None else leave_days_requested

        gross_accrued_sickness_days = (
            min(completed_continuous_months, init_months) * rate_first
            + max(0, completed_continuous_months - init_months) * rate_after
        )
        _check_sickness_record(
            months_supplied,
            gross_accrued_sickness_days,
            prior_used_paid_sickness_days,
            accumulated_paid_sickness_days_override,
            category_1_sickness_days_override,
        )
        if accumulated_paid_sickness_days_override is not None:
            available_sickness_balance = min(total_cap, accumulated_paid_sickness_days_override)
        else:
            available_sickness_balance = min(
                total_cap,
                max(0, gross_accrued_sickness_days - prior_used_paid_sickness_days),
            )

        cat1_balance_days = (
            min(cat1_max, available_sickness_balance)
            if category_1_sickness_days_override is None
            else category_1_sickness_days_override
        )
        cat2_balance_days = available_sickness_balance - cat1_balance_days
        four_day_gate_satisfied = (days_req >= min_consec) or (
            is_pregnancy_related_sickness and days_req >= preg_min
        )
        paid_leave_eligible = (
            has_continuous_contract
            and has_medical_or_statutory_certificate
            and four_day_gate_satisfied
            and completed_continuous_months >= MIN_SICKNESS_SERVICE_MONTHS
            and available_sickness_balance > 0
        )
        paid_days = min(days_req, available_sickness_balance) if paid_leave_eligible else 0
        remaining_sickness_balance_days = available_sickness_balance - paid_days
        total_statutory_pay_cents = four_fifths_pay_for_days(paid_days)
        employer_net_cost_cents = total_statutory_pay_cents

    elif leave_type == "maternity":
        m_facts = facts["maternity_leave"]
        if confinement_or_birth_date is not None and commencement_date > cutoff_ref_date:
            raise ValueError(
                "Basic maternity leave starts no later than the confinement (s.12(2)(a)). "
                "Check leave_commencement_date and confinement_or_birth_date."
            )
        if expected_date is not None:
            days_before_expected = (expected_date - commencement_date).days
            if days_before_expected < MATERNITY_START_MIN_DAYS_BEFORE:
                raise ValueError(MATERNITY_TOO_LATE_ERROR)
            on_confinement = confinement_or_birth_date is not None and commencement_date == cutoff_ref_date
            if days_before_expected > MATERNITY_START_MAX_DAYS_BEFORE and not on_confinement:
                raise ValueError(MATERNITY_TOO_EARLY_ERROR)
            # s.12(2)(b): unknown until the confinement, unless there is no statutory leave at all (s.12(1)).
            if not has_continuous_contract:
                late_confinement_days = 0
            elif confinement_or_birth_date is not None:
                late_confinement_days = max(0, (cutoff_ref_date - expected_date).days)
        gate_weeks = int(m_facts["paid_service_gate_weeks"])
        is_14_week_regime = cutoff_ref_date >= CUTOFF_MATERNITY_14WK
        m_sched = m_facts["post_2020_12_11"] if is_14_week_regime else m_facts["pre_2020_12_11"]
        schedule_regime = "post_2020-12-11_14_weeks" if is_14_week_regime else "pre_2020-12-11_10_weeks"
        statutory_max_days = int(m_sched["total_days"])
        w1_10_limit = int(m_sched["weeks_1_to_10_days"])
        w11_14_cap = int(m_sched["weeks_11_to_14_cap_cents"])

        days_req = statutory_max_days if leave_days_requested is None else leave_days_requested
        eff_days = min(days_req, statutory_max_days)
        service_40w_satisfied = continuous_employment_weeks >= gate_weeks
        paid_leave_eligible = (
            has_continuous_contract and has_medical_or_statutory_certificate and service_40w_satisfied
        )

        if not paid_leave_eligible:
            paid_days = 0
            unpaid_leave_entitlement_days = eff_days if has_continuous_contract else 0
            total_statutory_pay_cents = 0
            employer_net_cost_cents = 0
            rmlp_government_reimbursement_cents = 0
        else:
            paid_days = eff_days
            days_w1_10 = min(paid_days, w1_10_limit)
            days_w11_14 = max(0, paid_days - w1_10_limit)
            weeks_1_to_10_pay_cents = four_fifths_pay_for_days(days_w1_10)
            weeks_11_to_14_uncapped_cents = four_fifths_pay_for_days(days_w11_14)
            weeks_11_to_14_capped_pay_cents = min(weeks_11_to_14_uncapped_cents, w11_14_cap)
            weeks_11_to_14_80k_cap_applied = weeks_11_to_14_uncapped_cents > w11_14_cap
            total_statutory_pay_cents = weeks_1_to_10_pay_cents + weeks_11_to_14_capped_pay_cents
            rmlp_government_reimbursement_cents = weeks_11_to_14_capped_pay_cents
            employer_net_cost_cents = weeks_1_to_10_pay_cents

    else:
        p_facts = facts["paternity_leave"]
        # s.15E(5)(b) excludes births before Part IIIA commenced, and no leave could be taken under it before then.
        if min(commencement_date, cutoff_ref_date) < FLOOR_PATERNITY_DATE:
            raise ValueError("Statutory paternity leave under Cap. 57 Part IIIA commenced on 2015-02-27.")
        if expected_date is not None:
            days_before_expected = (expected_date - commencement_date).days
            already_born = confinement_or_birth_date is not None and cutoff_ref_date <= commencement_date
            if days_before_expected > PATERNITY_START_MAX_DAYS_BEFORE and not already_born:
                raise ValueError(PATERNITY_TOO_EARLY_ERROR)
        gate_weeks = int(p_facts["paid_service_gate_weeks"])
        is_5d = cutoff_ref_date >= CUTOFF_PATERNITY_5D
        schedule_regime = "post_2019-01-18_5_days" if is_5d else "2015-02-27_to_2019-01-17_3_days"
        statutory_max_days = (
            int(p_facts["post_2019_01_18_days"])
            if is_5d
            else int(p_facts["2015_02_27_to_2019_01_17_days"])
        )
        days_req = statutory_max_days if leave_days_requested is None else leave_days_requested
        eff_days = min(days_req, statutory_max_days)
        service_40w_satisfied = continuous_employment_weeks >= gate_weeks
        paid_leave_eligible = (
            has_continuous_contract and has_medical_or_statutory_certificate and service_40w_satisfied
        )
        if not paid_leave_eligible:
            paid_days = 0
            unpaid_leave_entitlement_days = eff_days if has_continuous_contract else 0
        else:
            paid_days = eff_days
        total_statutory_pay_cents = four_fifths_pay_for_days(paid_days)
        employer_net_cost_cents = total_statutory_pay_cents

    tier = VERIFICATION_TIER
    notes: list[str] = []
    short_only_of_service = (
        has_continuous_contract and has_medical_or_statutory_certificate and not service_40w_satisfied
    )
    if leave_type == "sickness":
        # Every record gives the same figures if no day was used, or if all were.
        some_used = 0 < prior_used_paid_sickness_days < gross_accrued_sickness_days
        if accumulated_paid_sickness_days_override is None:
            balance_needs_record = some_used and gross_accrued_sickness_days > total_cap
            split_needs_record = some_used and gross_accrued_sickness_days > cat1_max
        else:
            # Category 1 holds at most 36 days, and at least what category 2 has no room for.
            cat2_room = (
                CATEGORY_2_MAX_DAYS
                if months_supplied is None
                else min(CATEGORY_2_MAX_DAYS, max(0, gross_accrued_sickness_days - cat1_max))
            )
            balance_needs_record = False
            split_needs_record = category_1_sickness_days_override is None and (
                max(0, available_sickness_balance - cat2_room) < min(cat1_max, available_sickness_balance)
            )
        if balance_needs_record:
            tier, notes = "tier1_official_vectors", [BALANCE_NEEDS_RECORD_NOTE]
        elif split_needs_record:
            tier, notes = "tier2_boundary_swept", [SPLIT_NEEDS_RECORD_NOTE]
    else:
        if confinement_or_birth_date is None and (
            note := _assumed_date_note(leave_type, commencement_date, expected_date)
        ):
            notes.append(note)
        if leave_type == "maternity":
            # Leave this early can only have started on the confinement, or it would have been rejected.
            if expected_date is not None and _is_before_24_weeks(commencement_date, expected_date):
                notes.append(BEFORE_24_WEEKS_NOTE)
            if expected_date is not None and (cutoff_ref_date - expected_date).days > LATE_CONFINEMENT_CHECK_DAYS:
                notes.append(LATE_CONFINEMENT_NOTE)
            # Only a start on the confinement itself, known or assumed, can be earlier than the s.12AA date. A start on
            # the last day that s.12AA allows cannot.
            if (
                short_only_of_service
                and commencement_date == cutoff_ref_date
                and days_before_expected != MATERNITY_START_MIN_DAYS_BEFORE
            ):
                notes.append(MATERNITY_SERVICE_NOTE)
        else:
            if expected_date is not None and confinement_or_birth_date is not None:
                if _is_before_24_weeks(cutoff_ref_date, expected_date):
                    notes.append(PATERNITY_BEFORE_24_WEEKS_NOTE)
                if (cutoff_ref_date - expected_date).days > LATE_CONFINEMENT_CHECK_DAYS:
                    notes.append(LATE_CONFINEMENT_NOTE)
            # At most 5 days in a run, so only the 40th week can be completed during it.
            if short_only_of_service and continuous_employment_weeks == gate_weeks - 1 and eff_days > 1:
                notes.append(PATERNITY_SERVICE_NOTE)
            if eff_days > 0:
                if days_before_expected is None:
                    if commencement_date < cutoff_ref_date:
                        notes.append(PATERNITY_EARLY_NOTE)
                elif days_before_expected > PATERNITY_START_MAX_DAYS_BEFORE:
                    # Only leave after a known birth gets here, or it would have been rejected.
                    notes.append(PATERNITY_EARLY_BIRTH_NOTE)
            period_days = (
                PATERNITY_PERIOD_DAYS
                if cutoff_ref_date >= CUTOFF_MATERNITY_14WK
                else PATERNITY_PERIOD_DAYS_BEFORE_2020_12_11
            )
            if eff_days > 0 and (commencement_date - cutoff_ref_date).days + eff_days > period_days:
                notes.append(PATERNITY_PERIOD_NOTE)
        if notes:
            tier = "tier1_official_vectors"

    date_theorems: tuple[str, ...] = ()
    if expected_date is not None:
        date_theorems = (
            EXPECTED_DATE_LEAN_THEOREMS if leave_type == "maternity" else PATERNITY_EXPECTED_DATE_LEAN_THEOREMS
        )
    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": tier,
        "lean_theorems": [] if notes else [*LEAN_THEOREMS, *date_theorems],
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        "leave_type": leave_type,
        "leave_commencement_date": commencement_date.isoformat(),
        "schedule_regime": schedule_regime,
        "counted_wages_cents": counted_wages_cents,
        "counted_days": counted_days,
        "average_daily_wage_cents": average_daily_wage_cents,
        "daily_four_fifths_adw_cents": daily_four_fifths_adw_cents,
        "statutory_max_days": statutory_max_days,
        "leave_days_requested": days_req,
        "paid_leave_eligible": paid_leave_eligible,
        "paid_days": paid_days,
        "unpaid_leave_entitlement_days": unpaid_leave_entitlement_days,
        # A balance recorded without the months of service says nothing about gross accrual.
        "gross_accrued_sickness_days": (
            None
            if leave_type == "sickness"
            and months_supplied is None
            and accumulated_paid_sickness_days_override is not None
            else gross_accrued_sickness_days
        ),
        "available_sickness_balance": available_sickness_balance,
        "cat1_balance_days": cat1_balance_days,
        "cat2_balance_days": cat2_balance_days,
        "cat2_hospital_certificate_required": (leave_type == "sickness" and paid_days > cat1_balance_days),
        "remaining_sickness_balance_days": remaining_sickness_balance_days,
        "four_day_gate_satisfied": four_day_gate_satisfied,
        "service_40w_satisfied": service_40w_satisfied,
        "is_14_week_regime": is_14_week_regime,
        "weeks_1_to_10_days": days_w1_10,
        "weeks_11_to_14_days": days_w11_14,
        "weeks_1_to_10_pay_cents": weeks_1_to_10_pay_cents,
        "weeks_11_to_14_uncapped_cents": weeks_11_to_14_uncapped_cents,
        "weeks_11_to_14_capped_pay_cents": weeks_11_to_14_capped_pay_cents,
        "weeks_11_to_14_80k_cap_applied": weeks_11_to_14_80k_cap_applied,
        "total_statutory_pay_cents": total_statutory_pay_cents,
        "employer_net_cost_cents": employer_net_cost_cents,
        "rmlp_government_reimbursement_cents": rmlp_government_reimbursement_cents,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    governing_date = commencement_date if leave_type == "sickness" else max(commencement_date, cutoff_ref_date)
    if expected_date is not None:
        res["expected_date_of_confinement"] = expected_date.isoformat()
        if leave_type == "maternity":
            res["late_confinement_extra_unpaid_days"] = late_confinement_days
        # The confinement decides which rules apply. Until it is known, the expected date is the best guide to it.
        # Paternity leave may start after that date.
        if confinement_or_birth_date is None:
            governing_date = max(commencement_date, expected_date)
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=governing_date.isoformat(),
        schedule_label="Cap. 57 sickness, maternity, and paternity leave caps and thresholds",
    )


def handle_hk_sickness_parental_leave_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    leave_type = req_enum(arguments, "leave_type", LEAVE_TYPES)
    comm_iso = req_iso_date(arguments.get("leave_commencement_date"), "leave_commencement_date").isoformat()
    confinement_iso = (
        req_iso_date(arguments.get("confinement_or_birth_date"), "confinement_or_birth_date").isoformat()
        if "confinement_or_birth_date" in arguments
        else None
    )
    expected_iso = (
        req_iso_date(arguments.get("expected_date_of_confinement"), "expected_date_of_confinement").isoformat()
        if "expected_date_of_confinement" in arguments
        else None
    )
    total_wages_12m_cents = req_int(
        arguments, "total_wages_12m_cents", min_val=0, max_val=MAX_WAGE_CENTS
    )
    excluded_wages_12m_cents = req_int(
        arguments, "excluded_wages_12m_cents", default=0, min_val=0, max_val=MAX_WAGE_CENTS
    )
    period_calendar_days = req_int(
        arguments, "period_calendar_days", default=365, min_val=1, max_val=366
    )
    excluded_days_12m = req_int(
        arguments, "excluded_days_12m", default=0, min_val=0, max_val=365
    )
    has_continuous_contract = req_bool(arguments, "has_continuous_contract", default=True)
    continuous_employment_weeks = req_int(
        arguments, "continuous_employment_weeks", default=52, min_val=0, max_val=5000
    )
    completed_continuous_months = (
        req_int(arguments, "completed_continuous_months", min_val=0, max_val=1200)
        if "completed_continuous_months" in arguments
        else None
    )
    prior_used_paid_sickness_days = req_int(
        arguments, "prior_used_paid_sickness_days", default=0, min_val=0, max_val=10000
    )

    override_raw = arguments.get("accumulated_paid_sickness_days_override")
    accum_override = (
        None
        if override_raw is None
        else req_int(
            arguments,
            "accumulated_paid_sickness_days_override",
            min_val=0,
            max_val=120,
        )
    )

    cat1_override = (
        None
        if arguments.get("category_1_sickness_days_override") is None
        else req_int(arguments, "category_1_sickness_days_override", min_val=0, max_val=36)
    )

    req_days_raw = arguments.get("leave_days_requested")
    days_requested = (
        None
        if req_days_raw is None
        else req_int(arguments, "leave_days_requested", min_val=0, max_val=120)
    )

    has_cert = req_bool(arguments, "has_medical_or_statutory_certificate", default=True)
    is_preg = req_bool(arguments, "is_pregnancy_related_sickness", default=False)

    return eval_sickness_parental_leave(
        leave_type=leave_type,
        leave_commencement_date=comm_iso,
        confinement_or_birth_date=confinement_iso,
        expected_date_of_confinement=expected_iso,
        total_wages_12m_cents=total_wages_12m_cents,
        excluded_wages_12m_cents=excluded_wages_12m_cents,
        period_calendar_days=period_calendar_days,
        excluded_days_12m=excluded_days_12m,
        has_continuous_contract=has_continuous_contract,
        continuous_employment_weeks=continuous_employment_weeks,
        completed_continuous_months=completed_continuous_months,
        prior_used_paid_sickness_days=prior_used_paid_sickness_days,
        accumulated_paid_sickness_days_override=accum_override,
        category_1_sickness_days_override=cat1_override,
        leave_days_requested=days_requested,
        has_medical_or_statutory_certificate=has_cert,
        is_pregnancy_related_sickness=is_preg,
    )


HANDLERS = {"hk_sickness_parental_leave_eval": handle_hk_sickness_parental_leave_eval}
