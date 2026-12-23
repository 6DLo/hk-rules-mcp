"""Issue #164: the same facts entered in two supported ways must give the same receipt figures.

Each test builds one random scenario, enters it through two input forms that `execute_tool` accepts, and
compares the results. `hk_severance_lsp_eval` (commencement date vs years + days) is covered in
`test_cap57_sp_lsp_input_paths.py`.
"""

from __future__ import annotations

import calendar
import datetime as dt
import random
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

RUNS = 400
BASIC_ALLOWANCE_CENTS = {"2025/26": 13_200_000, "2026/27": 14_500_000}


def _assert_same(a: dict[str, Any], b: dict[str, Any], scenario: Any, *, echoes: tuple[str, ...] = ()) -> None:
    """Whole receipts are equal, apart from fields that only repeat the input form."""
    assert a["ok"] is True
    diff = {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if k not in echoes and a.get(k) != b.get(k)}
    assert not diff, (scenario, diff)


def _assert_fields(a: dict[str, Any], b: dict[str, Any], keys: tuple[str, ...], scenario: Any) -> None:
    for key in keys:
        assert a[key] == b[key], (scenario, key, a[key], b[key])


# --- Cap. 57 / Cap. 608 -------------------------------------------------------------------------------


def test_468_earlier_weeks_as_records_or_as_prior_hours() -> None:
    rng = random.Random(1641)
    for _ in range(RUNS):
        first = dt.date(2026, 1, 24) + dt.timedelta(weeks=rng.randint(-8, 10))
        hours = [rng.choice([0, 100, 160, 169, 170, 175, 179, 180, 200, 300]) for _ in range(rng.randint(4, 10))]
        records = [
            {"week_end_date": (first + dt.timedelta(weeks=i)).isoformat(), "hours_tenths": h}
            for i, h in enumerate(hours)
        ]
        full = execute_tool("hk_employment_eval", {"mode": "continuous_468", "weekly_records": records})
        split = execute_tool(
            "hk_employment_eval",
            {
                "mode": "continuous_468",
                "weekly_records": records[3:],
                "prior_employment_weeks": 3,
                "prior_week_hours_tenths": hours[:3],
            },
        )
        assert full["week_verdicts"][3:] == split["week_verdicts"], (first, hours)


def test_leave_smw_monthly_period_or_every_day_of_the_month() -> None:
    rng = random.Random(1642)
    for _ in range(RUNS):
        day = dt.date(2023, 5, 1) + dt.timedelta(days=rng.randrange(365 * 4))
        base = {
            "mode": "leave_smw",
            "evaluation_date": day.isoformat(),
            "duty_hours_tenths": rng.randint(0, 3_000),
            "wages_payable_for_period_cents": rng.choice(
                [rng.randint(0, 2_500_000), 1_630_000, 1_720_000, 1_759_999, 1_760_000]
            ),
        }
        days = calendar.monthrange(day.year, day.month)[1]
        _assert_same(
            execute_tool("hk_employment_eval", {**base, "is_monthly_wage_period": True}),
            execute_tool("hk_employment_eval", {**base, "is_monthly_wage_period": False, "wage_period_days": days}),
            base,
            # The notice about the May 2026 recording cap is only given for monthly wage periods.
            echoes=("is_monthly_wage_period", "wage_period_days", "stale_weight_warning"),
        )


def test_leave_smw_on_duty_meal_break_or_duty_hours() -> None:
    rng = random.Random(1643)
    for _ in range(RUNS):
        duty, meal = rng.randint(0, 3_000), rng.randint(0, 300)
        base = {
            "mode": "leave_smw",
            "evaluation_date": "2026-06-01",
            "wages_payable_for_period_cents": rng.randint(0, 2_500_000),
            "is_monthly_wage_period": True,
        }
        _assert_same(
            execute_tool(
                "hk_employment_eval",
                {
                    **base,
                    "duty_hours_tenths": duty,
                    "meal_break_hours_tenths": meal,
                    "meal_break_on_duty_or_contractual": True,
                },
            ),
            execute_tool("hk_employment_eval", {**base, "duty_hours_tenths": duty + meal}),
            (base, duty, meal),
        )


def test_leave_pay_excluded_periods_or_net_reference_period() -> None:
    rng = random.Random(1644)
    for _ in range(RUNS):
        wages, period = rng.randint(0, 100_000_000), rng.choice([365, 366, rng.randint(1, 366)])
        excluded_wages, excluded_days = rng.randint(0, wages), rng.randint(0, period - 1)
        base = {
            "leave_type": rng.choice(["sickness", "maternity", "paternity"]),
            "leave_commencement_date": "2026-05-04",
            "continuous_employment_weeks": rng.choice([39, 40, 60]),
        }
        _assert_same(
            execute_tool(
                "hk_sickness_parental_leave_eval",
                {
                    **base,
                    "total_wages_12m_cents": wages,
                    "excluded_wages_12m_cents": excluded_wages,
                    "period_calendar_days": period,
                    "excluded_days_12m": excluded_days,
                },
            ),
            execute_tool(
                "hk_sickness_parental_leave_eval",
                {
                    **base,
                    "total_wages_12m_cents": wages - excluded_wages,
                    "period_calendar_days": period - excluded_days,
                },
            ),
            (base, wages, excluded_wages, period, excluded_days),
        )


def test_sickness_balance_from_service_or_explicit() -> None:
    # Labour Department FAQ (Sick Leave, A2): 2 days a month for 12 months, then 4, at most 120.
    rng = random.Random(1645)
    for _ in range(RUNS):
        # Cap service at 36 months (12*2 + 24*4 = 120 days) so gross accrual stays within the
        # statutory 120-day accumulation ceiling and net balance is independent of leave timing.
        months = rng.randint(0, 36)
        accrued = min(months, 12) * 2 + max(0, months - 12) * 4
        used = rng.randint(0, min(60, accrued))  # More days used than accrued is rejected.
        balance = accrued - used
        base = {
            "leave_type": "sickness",
            "leave_commencement_date": "2026-05-04",
            "total_wages_12m_cents": rng.randint(0, 100_000_000),
            "leave_days_requested": rng.randint(0, 120),
        }
        _assert_same(
            execute_tool(
                "hk_sickness_parental_leave_eval",
                {**base, "completed_continuous_months": months, "prior_used_paid_sickness_days": used},
            ),
            execute_tool(
                "hk_sickness_parental_leave_eval", {**base, "accumulated_paid_sickness_days_override": balance}
            ),
            (base, months, used),
            # The category split is certain from one form more often than from the other, so the tier may differ.
            echoes=(
                "gross_accrued_sickness_days",
                "verification_tier",
                "verification_scope_note",
                "lean_theorems",
                "lean_theorem_kinds",
            ),
        )


# --- Cap. 112 -----------------------------------------------------------------------------------------


def test_salaries_tax_agrees_across_input_forms_and_tools() -> None:
    """Itemized deductions (within their limits) or one total; salaries, property and married-couple modes."""
    rng = random.Random(1646)
    tax_fields = (
        "progressive_cents",
        "standard_rate_cents",
        "tax_before_reduction_cents",
        "tax_reduction_cents",
        "tax_payable_cents",
        "allowances_cents",
    )
    for _ in range(RUNS):
        year = rng.choice(["2025/26", "2026/27"])
        basic = BASIC_ALLOWANCE_CENTS[year]
        gross1 = rng.choice([rng.randint(1, 120_000_000), rng.randint(1, 800_000_000)])
        gross2 = rng.randint(1, 120_000_000)
        mpf, other = rng.randint(0, 1_800_000), rng.randint(0, 5_000_000)
        qdap, tvc = rng.randint(0, 3_000_000), rng.randint(0, 3_000_000)
        vhis = [rng.randint(0, 800_000) for _ in range(rng.randint(0, 3))]
        study, rent = rng.randint(0, 10_000_000), rng.randint(0, 10_000_000)
        scenario = (year, gross1, gross2, mpf, other, qdap, tvc, vhis, study, rent)

        def salaries(gross: int, **extra: Any) -> dict[str, Any]:
            return execute_tool(
                "hk_tax_eval",
                {"tax_type": "salaries", "year_of_assessment": year, "gross_or_profits_cents": gross, **extra},
            )

        total = mpf + other + qdap + tvc + sum(vhis) + study + rent
        itemized = salaries(
            gross1,
            mpf_paid_cents=mpf,
            other_deductions_cents=other,
            qdap_cents=qdap,
            tvc_cents=tvc,
            vhis_per_person_cents=vhis,
            self_education_cents=study,
            domestic_rent_cents=rent,
        )
        _assert_fields(
            itemized, salaries(gross1, other_deductions_cents=total, allowances_cents=basic), tax_fields, scenario
        )

        # No rental income: property mode reduces to salaries tax, with or without Personal Assessment.
        no_rent = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "year_of_assessment": year,
                "gross_rental_income_cents": 0,
                "salaries_net_income_before_allowances_cents": max(0, gross1 - total),
            },
        )
        assert no_rent["separate_total_tax_cents"] == itemized["tax_payable_cents"], scenario
        assert no_rent["personal_assessment_total_tax_cents"] == itemized["tax_payable_cents"], scenario

        couple = execute_tool(
            "hk_salaries_joint_qdap_eval",
            {
                "year_of_assessment": year,
                "spouse1_gross_income_cents": gross1,
                "spouse1_mpf_paid_cents": mpf,
                "spouse1_qdap_cents": qdap,
                "spouse1_tvc_cents": tvc,
                "spouse1_other_deductions_cents": other,
                "spouse2_gross_income_cents": gross2,
            },
        )
        deductions = mpf + qdap + tvc + other
        separate = (
            salaries(gross1, other_deductions_cents=deductions)["tax_payable_cents"]
            + salaries(gross2)["tax_payable_cents"]
        )
        joint = salaries(gross1 + gross2, other_deductions_cents=deductions, allowances_cents=2 * basic)
        assert couple["separate_total_tax_payable_cents"] == separate, scenario
        assert couple["joint_total_tax_payable_cents"] == joint["tax_payable_cents"], scenario


def test_property_tax_rent_deductions_itemized_or_net() -> None:
    rng = random.Random(1647)
    for _ in range(RUNS):
        rent = rng.randint(0, 100_000_000)
        irrecoverable = rng.randint(0, rent)
        rates = rng.randint(0, rent - irrecoverable)
        base = {
            "tax_type": "property",
            "year_of_assessment": rng.choice(["2025/26", "2026/27"]),
            "salaries_net_income_before_allowances_cents": rng.randint(0, 100_000_000),
            "rental_mortgage_interest_cents": rng.randint(0, 10_000_000),
        }
        _assert_fields(
            execute_tool(
                "hk_tax_eval",
                {
                    **base,
                    "gross_rental_income_cents": rent,
                    "irrecoverable_rent_cents": irrecoverable,
                    "owner_paid_rates_cents": rates,
                },
            ),
            execute_tool("hk_tax_eval", {**base, "gross_rental_income_cents": rent - irrecoverable - rates}),
            (
                "net_assessable_value_cents",
                "standalone_property_tax_cents",
                "separate_total_tax_cents",
                "personal_assessment_total_tax_cents",
                "recommended_election",
                "election_savings_cents",
            ),
            (base, rent, irrecoverable, rates),
        )


# --- Other tools that accept a list or a total --------------------------------------------------------


def test_housing_income_per_earner_or_household_total() -> None:
    # Incomes are whole dollars. With odd cents the two forms can differ by 1 cent, because 5% MPF is rounded
    # once per earner in one form and once on the total in the other.
    rng = random.Random(1648)
    for _ in range(RUNS):
        incomes = [
            100 * rng.choice([rng.randint(0, 40_000), 7_099, 7_100, 7_101, 29_999, 30_000, 30_001])
            for _ in range(rng.randint(1, 4))
        ]
        base = {
            "scheme": rng.choice(["prh", "hos_white_form", "wsm_white_form"]),
            "household_size": len(incomes) + rng.randint(0, 2),
            "net_asset_cents": rng.randint(0, 200_000_000),
            "application_date": "2026-06-01",
        }
        # Cap. 485: 5% per earner, nothing below HK$7,100, at most HK$1,500.
        mpf = sum(0 if i < 710_000 else min(150_000, i * 5 // 100) for i in incomes)
        _assert_same(
            execute_tool("hk_housing_eval", {**base, "earner_monthly_gross_incomes_cents": incomes}),
            execute_tool(
                "hk_housing_eval",
                {**base, "monthly_gross_income_cents": sum(incomes), "mandatory_mpf_deduction_cents": mpf},
            ),
            (base, incomes),
            echoes=("per_earner_mandatory_mpf_cents",),
        )


def test_takeovers_concert_party_list_or_total() -> None:
    rng = random.Random(1649)
    for _ in range(RUNS):
        total = rng.randint(1_000, 1_000_000_000)
        members = [rng.randint(0, total // 12) for _ in range(rng.randint(1, 4))]
        base = {
            "transaction_date": "2026-06-01",
            "total_voting_shares": total,
            "pre_tx_acquirer_voting_shares": rng.randint(0, total // 2),
            "acquired_voting_shares": rng.randint(0, total // 25),
        }
        _assert_same(
            execute_tool("hk_sfc_takeovers_r26_eval", {**base, "concert_party_member_shares": members}),
            execute_tool("hk_sfc_takeovers_r26_eval", {**base, "pre_tx_concert_parties_voting_shares": sum(members)}),
            (base, members),
        )


def test_professional_investor_equal_split_or_written_share() -> None:
    rng = random.Random(1650)
    for _ in range(RUNS):
        holders = rng.choice([2, 4, 5, 8, 10])
        base = {
            "assessment_date": "2026-06-01",
            "investor_type": "individual",
            "own_portfolio_cents": rng.randint(0, 1_000_000_000),
            "associate_joint_account_portfolio_cents": rng.randint(0, 1_000_000_000),
        }
        _assert_same(
            execute_tool("hk_pi_private_placement_eval", {**base, "associate_joint_holder_count": holders}),
            execute_tool(
                "hk_pi_private_placement_eval",
                {
                    **base,
                    "has_associate_written_share_agreement": True,
                    "associate_written_share_bps": 10_000 // holders,
                },
            ),
            (base, holders),
        )


def test_deposit_protection_one_account_or_several() -> None:
    rng = random.Random(1651)
    for _ in range(RUNS):
        balance = rng.randint(0, 120_000_000)
        part = rng.randint(0, balance)
        base = {"evaluation_date": rng.choice(["2024-06-01", "2026-06-01"]), "is_scheme_member_bank": True}
        _assert_same(
            execute_tool("hk_deposit_protection_eval", {**base, "accounts": [{"balance_cents": balance}]}),
            execute_tool(
                "hk_deposit_protection_eval",
                {**base, "accounts": [{"balance_cents": part}, {"balance_cents": balance - part}]},
            ),
            (base, balance, part),
            echoes=("account_breakdown",),
        )


def test_right_of_abode_one_residence_period_or_two_adjacent() -> None:
    rng = random.Random(1652)
    for _ in range(RUNS):
        start = dt.date(2017, 1, 1) + dt.timedelta(days=rng.randrange(900))
        end = start + dt.timedelta(days=rng.randint(2_300, 2_900))
        split = start + dt.timedelta(days=rng.randint(1, 2_000))
        base = {
            "scheme": "pr_7yr",
            "paragraph_mode": rng.choice(["para_2b_chinese_citizen", "para_2d_non_chinese"]),
            "evaluation_date": end.isoformat(),
        }

        def span(a: dt.date, b: dt.date) -> dict[str, str]:
            return {"start_date": a.isoformat(), "end_date": b.isoformat(), "stay_category": "employment"}

        _assert_same(
            execute_tool("hk_visa_eval", {**base, "residence_periods": [span(start, end)]}),
            execute_tool(
                "hk_visa_eval",
                {**base, "residence_periods": [span(start, split), span(split + dt.timedelta(days=1), end)]},
            ),
            (base, start, split),
        )
