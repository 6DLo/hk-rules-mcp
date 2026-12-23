"""Issue #167: Cross-tool shared-concept agreement & 1-cent perturbation invariant suite (zero floats).

Deterministic seeded property-based checks covering:
1. Exact single-earner / zero-rent agreement across `hk_tax_eval` (salaries),
   `hk_salaries_joint_qdap_eval`, and `hk_tax_eval` (property / Personal Assessment)
   across YA 2025/26 and 2026/27, including progressive brackets, the standard-rate
   crossover zone, the HK$5M two-tier standard-rate boundary, shared HK$60k QDAP+TVC cap,
   and the YA 2025/26 one-off HK$3,000 tax reduction.
2. +/- 1 cent perturbation continuity across HKMC MIP HK$9M / HK$12M loan-cap notches
   (`hk_mortgage_ltv_dsr_eval`) and Cap. 91 OLAS zero-contribution cutoffs
   (`hk_legal_aid_means_eval`).
3. Identical 1823 gazetted public-holiday (and Sunday / severe-weather / non-holiday Saturday)
   blocked-day predicates between `cap117_stamping_30d` and `cap622_nar1`.
4. Python differential property sweep for the Lean 4.36.0 piecewise Lipschitz bounds
   in `HKRules.Invariants.Continuity`.
"""

from __future__ import annotations

import datetime as dt
import random

import pytest

from hk_rules_mcp import engine
from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES, execute_tool, load_holidays
from hk_rules_mcp.rules import load_fact_json

IRD_FACT = load_fact_json("facts/ird_salaries_deductions_2026.json")
YEARS: tuple[str, ...] = ("2025/26", "2026/27")


def _single_earner_cases() -> list[tuple[int, int, int, int, int]]:
    """Return `(gross, mpf, qdap, tvc, other_ded)` tuples covering all regimes."""
    # Exact boundary / regime anchors (HK cents).
    anchors = [
        (0, 0, 0, 0, 0),
        (10_000_000, 0, 0, 0, 0),
        (13_200_000, 0, 0, 0, 0),
        (13_200_001, 0, 0, 0, 0),
        (14_500_000, 0, 0, 0, 0),
        (14_500_001, 0, 0, 0, 0),
        (26_400_000, 0, 0, 0, 0),
        (29_000_000, 0, 0, 0, 0),
        # Progressive bracket edges (with and without deductions).
        (35_000_000, 1_800_000, 3_000_000, 3_000_000, 500_000),
        (45_000_000, 2_500_000, 4_000_000, 4_000_000, 0),
        # Standard-rate crossover zone (approx HK$2.0M - HK$2.3M net income for basic / HK$3.1M - HK$3.6M married).
        (202_200_000, 0, 0, 0, 0),
        (202_200_001, 0, 0, 0, 0),
        (219_600_000, 1_800_000, 0, 0, 0),
        (220_000_000, 0, 0, 0, 0),
        (312_000_000, 0, 0, 0, 0),
        (340_000_000, 1_800_000, 5_000_000, 3_000_000, 0),
        # Two-tier standard-rate boundary (HK$5,000,000 net income).
        (499_999_999, 0, 0, 0, 0),
        (500_000_000, 0, 0, 0, 0),
        (500_000_001, 0, 0, 0, 0),
        (507_800_000, 1_800_000, 3_500_000, 4_500_000, 0),
        (800_000_000, 3_000_000, 6_000_000, 6_000_000, 1_000_000),
    ]
    rng = random.Random(167)
    for _ in range(120):
        band = rng.randrange(5)
        if band == 0:
            gross = rng.randint(0, 35_000_000)
        elif band == 1:
            gross = rng.randint(35_000_001, 180_000_000)
        elif band == 2:
            # Concentrated in the standard-rate crossover zone.
            gross = rng.randint(195_000_000, 370_000_000)
        elif band == 3:
            # Concentrated around the HK$5M two-tier standard-rate cutoff.
            gross = rng.randint(495_000_000, 515_000_000)
        else:
            gross = rng.randint(515_000_001, 1_500_000_000)
        mpf = rng.randint(0, 3_000_000)
        qdap = rng.randint(0, 8_000_000)
        tvc = rng.randint(0, 8_000_000)
        other = rng.randint(0, 5_000_000)
        anchors.append((gross, mpf, qdap, tvc, other))
    return anchors


def test_salaries_deductions_tool_status_matches_manifest() -> None:
    """Confirm `hk_salaries_deductions_eval` is folded into `hk_tax_eval` (not a separate tool)."""
    assert "hk_tax_eval" in KNOWN_TOOL_NAMES
    assert "hk_salaries_joint_qdap_eval" in KNOWN_TOOL_NAMES
    assert "hk_salaries_deductions_eval" not in KNOWN_TOOL_NAMES


@pytest.mark.parametrize("year_of_assessment", YEARS)
def test_single_earner_zero_rent_exact_agreement_across_tax_tools(year_of_assessment: str) -> None:
    """Exact cent-for-cent agreement across hk_tax_eval, hk_salaries_joint_qdap_eval, and Property/PA."""
    ya_cfg = IRD_FACT["allowances_by_year_of_assessment"][year_of_assessment]
    basic_allow = int(ya_cfg["basic_allowance_cents"])
    married_allow = int(ya_cfg["married_persons_allowance_cents"])

    for gross, mpf, qdap, tvc, other in _single_earner_cases():
        capped_mpf = min(mpf, 1_800_000)
        capped_qt = min(qdap + tvc, 6_000_000)
        net_inc = max(0, gross - (capped_mpf + capped_qt + other))

        # --- Path A: Basic-allowance single taxpayer (spouse elects PA separately) ---
        sal_basic = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "salaries",
                "year_of_assessment": year_of_assessment,
                "gross_or_profits_cents": gross,
                "mpf_paid_cents": mpf,
                "qdap_cents": qdap,
                "tvc_cents": tvc,
                "other_deductions_cents": other,
            },
        )
        joint_basic_sep = execute_tool(
            "hk_salaries_joint_qdap_eval",
            {
                "year_of_assessment": year_of_assessment,
                "spouse1_gross_income_cents": gross,
                "spouse1_mpf_paid_cents": mpf,
                "spouse1_qdap_cents": qdap,
                "spouse1_tvc_cents": tvc,
                "spouse1_other_deductions_cents": other,
                "spouse2_gross_income_cents": 0,
                "spouse_separate_personal_assessment": True,
            },
        )
        pa_basic = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "year_of_assessment": year_of_assessment,
                "gross_rental_income_cents": 0,
                "salaries_net_income_before_allowances_cents": net_inc,
            },
        )

        assert sal_basic["allowances_cents"] == basic_allow
        assert joint_basic_sep["spouse1_separate_allowance_cents"] == basic_allow
        assert pa_basic["personal_allowances_cents"] == basic_allow

        # Assessed tax before one-off reduction agrees identically across all 3 paths.
        assert sal_basic["capped_qdap_tvc_cents"] == capped_qt
        assert joint_basic_sep["spouse1_capped_qdap_tvc_cents"] == capped_qt
        assert joint_basic_sep["spouse1_separate_tax_cents"] == sal_basic["tax_before_reduction_cents"]
        assert joint_basic_sep["spouse2_separate_tax_cents"] == 0
        assert joint_basic_sep["separate_total_tax_cents"] == sal_basic["tax_before_reduction_cents"]
        assert pa_basic["standalone_property_tax_cents"] == 0
        assert pa_basic["net_assessable_value_cents"] == 0
        assert pa_basic["standalone_salaries_tax_before_reduction_cents"] == sal_basic["tax_before_reduction_cents"]
        assert pa_basic["pa_tax_before_reduction_cents"] == sal_basic["tax_before_reduction_cents"]

        # One-off reduction and final payable tax agree identically across all 3 paths.
        assert joint_basic_sep["spouse1_tax_reduction_cents"] == sal_basic["tax_reduction_cents"]
        assert joint_basic_sep["spouse2_tax_reduction_cents"] == 0
        assert joint_basic_sep["separate_total_tax_payable_cents"] == sal_basic["tax_payable_cents"]
        assert pa_basic["standalone_salaries_tax_reduction_cents"] == sal_basic["tax_reduction_cents"]
        assert pa_basic["standalone_salaries_tax_payable_cents"] == sal_basic["tax_payable_cents"]
        assert pa_basic["separate_total_tax_payable_cents"] == sal_basic["tax_payable_cents"]
        assert pa_basic["pa_tax_reduction_cents"] == sal_basic["tax_reduction_cents"]
        assert pa_basic["pa_tax_payable_cents"] == sal_basic["tax_payable_cents"]
        assert pa_basic["election_savings_cents"] == 0

        # --- Path B: Married-allowance single-earner (joint and s.29(1)(b) separate) ---
        sal_married = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "salaries",
                "year_of_assessment": year_of_assessment,
                "gross_or_profits_cents": gross,
                "mpf_paid_cents": mpf,
                "qdap_cents": qdap,
                "tvc_cents": tvc,
                "other_deductions_cents": other,
                "allowances_cents": married_allow,
            },
        )
        joint_married = execute_tool(
            "hk_salaries_joint_qdap_eval",
            {
                "year_of_assessment": year_of_assessment,
                "spouse1_gross_income_cents": gross,
                "spouse1_mpf_paid_cents": mpf,
                "spouse1_qdap_cents": qdap,
                "spouse1_tvc_cents": tvc,
                "spouse1_other_deductions_cents": other,
                "spouse2_gross_income_cents": 0,
                "spouse_separate_personal_assessment": False,
            },
        )
        pa_married = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "property",
                "year_of_assessment": year_of_assessment,
                "gross_rental_income_cents": 0,
                "salaries_net_income_before_allowances_cents": net_inc,
                "personal_allowances_cents": married_allow,
            },
        )

        # Separate (when gross > 0) and Joint always match married allowance single earner.
        if gross > 0:
            assert joint_married["spouse1_separate_allowance_cents"] == married_allow
        assert joint_married["joint_net_income_cents"] == net_inc
        assert joint_married["spouse1_separate_tax_cents"] == sal_married["tax_before_reduction_cents"]
        assert joint_married["joint_total_tax_cents"] == sal_married["tax_before_reduction_cents"]
        assert joint_married["joint_progressive_tax_cents"] == sal_married["progressive_cents"]
        assert joint_married["joint_standard_tax_cents"] == sal_married["standard_rate_cents"]
        assert joint_married["joint_tax_reduction_cents"] == sal_married["tax_reduction_cents"]
        assert joint_married["joint_total_tax_payable_cents"] == sal_married["tax_payable_cents"]
        assert joint_married["separate_total_tax_payable_cents"] == sal_married["tax_payable_cents"]
        assert joint_married["optimal_tax_cents"] == sal_married["tax_payable_cents"]
        assert joint_married["election_savings_cents"] == 0
        assert pa_married["standalone_salaries_tax_before_reduction_cents"] == sal_married["tax_before_reduction_cents"]
        assert pa_married["pa_tax_before_reduction_cents"] == sal_married["tax_before_reduction_cents"]
        assert pa_married["pa_tax_payable_cents"] == sal_married["tax_payable_cents"]
        assert pa_married["separate_total_tax_payable_cents"] == sal_married["tax_payable_cents"]
        assert pa_married["election_savings_cents"] == 0


def test_hkmc_mip_9m_and_12m_notch_one_cent_continuity() -> None:
    """+/- 1 cent perturbations across HKMC MIP HK$9M and HK$12M notches never jump by more than 1 cent."""

    def max_loan(val_cents: int, *, first_time: bool, salaried: bool, app_date: str) -> dict[str, object]:
        return execute_tool(
            "hk_mortgage_ltv_dsr_eval",
            {
                "application_date": app_date,
                "property_type": "residential_completed",
                "property_value_cents": val_cents,
                "requested_loan_cents": 0,
                "is_self_occupied": True,
                "assessment_basis": "income_dsr",
                "is_mip_requested": True,
                "is_first_time_hk_owner": first_time,
                "has_regular_salaried_income": salaried,
                "gross_monthly_income_cents": 50_000_000,
                "new_mortgage_monthly_payment_cents": 0,
            },
        )

    rng = random.Random(167)
    for app_date in ("2024-10-15", "2024-10-16", "2026-06-01"):
        # 1) First-time salaried: 90% up to HK$10M -> HK$9M notch up to HK$11.25M -> 80% up to HK$15M
        #    -> HK$12M notch up to HK$17.15M -> 70% bank baseline above HK$17.15M.
        ft_cutoffs = (
            1_000_000_000,  # HK$10M: 90% -> HK$9M notch
            1_125_000_000,  # HK$11.25M: HK$9M notch -> 80%
            1_500_000_000,  # HK$15M: 80% -> HK$12M notch
            1_714_285_714,  # HK$17,142,857.14: 70% crosses HK$12M
            1_715_000_000,  # HK$17.15M: HK$12M notch -> bank baseline
        )
        for c in ft_cutoffs:
            prev_loan = int(max_loan(c - 2, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"])
            for v in range(c - 1, c + 3):
                res = max_loan(v, first_time=True, salaried=True, app_date=app_date)
                cur_loan = int(res["max_loan_cents"])
                assert prev_loan <= cur_loan <= prev_loan + 1, (
                    f"MIP FT discontinuity at {v} ({app_date}): {prev_loan} -> {cur_loan}"
                )
                prev_loan = cur_loan

        # Verify exact notch plateaus for HK$9M and HK$12M.
        assert max_loan(1_000_000_000, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"] == 900_000_000
        assert max_loan(1_000_000_001, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"] == 900_000_000
        assert max_loan(1_000_000_001, first_time=True, salaried=True, app_date=app_date)["mip_tier_applied"] == "mip_9m_notch"
        assert max_loan(1_125_000_000, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"] == 900_000_000
        assert max_loan(1_125_000_001, first_time=True, salaried=True, app_date=app_date)["mip_tier_applied"] == "mip_80pct"

        assert max_loan(1_500_000_000, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"] == 1_200_000_000
        assert max_loan(1_500_000_001, first_time=True, salaried=True, app_date=app_date)["max_loan_cents"] == 1_200_000_000
        assert max_loan(1_500_000_001, first_time=True, salaried=True, app_date=app_date)["mip_tier_applied"] == "mip_12m_notch"

        # 2) General (non-FT) applicant: 80% up to HK$15M -> HK$12M notch up to HK$17.15M.
        for v in (1_500_000_000, 1_714_285_714, 1_715_000_000):
            lo = int(max_loan(v - 1, first_time=False, salaried=False, app_date=app_date)["max_loan_cents"])
            mid = int(max_loan(v, first_time=False, salaried=False, app_date=app_date)["max_loan_cents"])
            hi = int(max_loan(v + 1, first_time=False, salaried=False, app_date=app_date)["max_loan_cents"])
            assert lo <= mid <= lo + 1
            assert mid <= hi <= mid + 1

        # 3) Seeded +/- 1 cent perturbations across the entire MIP range.
        for _ in range(40):
            base = rng.randint(500_000_000, 1_800_000_000)
            ft = rng.choice((True, False))
            sal = rng.choice((True, False))
            r0 = int(max_loan(base, first_time=ft, salaried=sal, app_date=app_date)["max_loan_cents"])
            r1 = int(max_loan(base + 1, first_time=ft, salaried=sal, app_date=app_date)["max_loan_cents"])
            assert r0 <= r1 <= r0 + 1, f"Seeded MIP jump at {base} ({app_date}, ft={ft}, sal={sal}): {r0} -> {r1}"


def test_cap91_olas_zero_contribution_cutoff_one_cent_perturbations() -> None:
    """Exact +/- 1 cent toggle and continuous resources across Cap. 91 OLAS zero-contribution cutoffs."""
    regimes = (
        ("2026-12-03", 45_232_000, 5_654_000),
        ("2026-12-04", 46_137_000, 5_767_125),
    )
    for app_date, olas_limit, zero_max in regimes:
        # Verify exact 1/8 relationship in facts & evaluator.
        assert 8 * zero_max == olas_limit

        results = []
        for cap in (zero_max - 1, zero_max, zero_max + 1):
            res = execute_tool(
                "hk_legal_aid_means_eval",
                {
                    "application_date": app_date,
                    "applicant_age": 35,
                    "forum": "court_of_first_instance",
                    "applicant_monthly_disposable_income_cents": 0,
                    "applicant_disposable_capital_excl_primary_home_cents": cap,
                },
            )
            results.append(res)

        lo, at, hi = results
        assert lo["assessed_financial_resources_cents"] == zero_max - 1
        assert at["assessed_financial_resources_cents"] == zero_max
        assert hi["assessed_financial_resources_cents"] == zero_max + 1

        # Zero-contribution band flips cleanly between cutoff and cutoff + 1 cent.
        assert lo["olas_zero_contribution_band"] is True
        assert at["olas_zero_contribution_band"] is True
        assert hi["olas_zero_contribution_band"] is False

        assert lo["olas_contribution_rate_bps"] == 0
        assert at["olas_contribution_rate_bps"] == 0
        assert hi["olas_contribution_rate_bps"] == 200

        assert lo["olas_max_contribution_cents"] == 0
        assert at["olas_max_contribution_cents"] == 0
        expected_hi_contrib = ((zero_max + 1) * 200 + 500_000) // 1_000_000 * 100
        assert hi["olas_max_contribution_cents"] == expected_hi_contrib
        assert hi["olas_max_contribution_cents"] % 100 == 0

        # OLAS eligibility cutoff itself toggles cleanly at +/- 1 cent.
        elig_at = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": app_date,
                "applicant_age": 35,
                "forum": "court_of_first_instance",
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": olas_limit,
            },
        )
        elig_over = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": app_date,
                "applicant_age": 35,
                "forum": "court_of_first_instance",
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": olas_limit + 1,
            },
        )
        assert elig_at["olas_eligible"] is True
        assert elig_over["olas_eligible"] is False
        assert elig_over["olas_max_contribution_cents"] is None


def test_cap117_and_cap622_nar1_share_identical_blocked_day_predicate() -> None:
    """cap117_stamping_30d and cap622_nar1 agree on every single day 2025-2027 plus severe weather."""
    holidays = load_holidays()
    assert len(holidays) > 0

    start = dt.date(2025, 1, 1)
    end = dt.date(2027, 12, 31)
    cur = start
    checked = 0
    while cur <= end:
        anchor_stamp = (cur - dt.timedelta(days=30)).isoformat()
        anchor_nar1 = (cur - dt.timedelta(days=42)).isoformat()
        sub = cur.isoformat()

        r_stamp = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap117_stamping_30d",
                "anchor_date": anchor_stamp,
                "submission_date": sub,
            },
        )
        r_nar1 = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_nar1",
                "anchor_date": anchor_nar1,
                "submission_date": sub,
            },
        )

        assert r_stamp["raw_30d_due_date"] == sub
        assert r_nar1["raw_42d_due_date"] == sub
        assert r_stamp["effective_due_date"] == r_nar1["effective_on_time_due_date"], (
            f"Blocked-day mismatch for raw due {sub}: stamp={r_stamp['effective_due_date']} "
            f"nar1={r_nar1['effective_on_time_due_date']}"
        )
        # Verify exact predicate: blocked iff Sunday, gazetted 1823 holiday, (and non-holiday Saturday NOT blocked).
        is_blocked = cur.weekday() == 6 or sub in holidays
        assert (r_stamp["rollover_days"] > 0) == is_blocked
        if cur.weekday() == 5 and sub not in holidays:
            assert r_stamp["effective_due_date"] == sub
            assert r_nar1["effective_on_time_due_date"] == sub

        cur += dt.timedelta(days=1)
        checked += 1

    assert checked == 1095

    # Seeded severe-weather overlays across holidays, Saturdays, and weekdays.
    rng = random.Random(167)
    for _ in range(50):
        offset = rng.randint(0, 1000)
        target = start + dt.timedelta(days=offset)
        weather_span = rng.randint(1, 5)
        weather_dates = [(target + dt.timedelta(days=d)).isoformat() for d in range(weather_span)]
        r_stamp = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap117_stamping_30d",
                "anchor_date": (target - dt.timedelta(days=30)).isoformat(),
                "submission_date": target.isoformat(),
                "severe_weather_dates": weather_dates,
            },
        )
        r_nar1 = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_nar1",
                "anchor_date": (target - dt.timedelta(days=42)).isoformat(),
                "submission_date": target.isoformat(),
                "severe_weather_dates": weather_dates,
            },
        )
        assert r_stamp["effective_due_date"] == r_nar1["effective_on_time_due_date"]


def test_stamp_duty_piecewise_lipschitz_matches_lean_bounds() -> None:
    """Seeded Python property check mirroring HKRules.Invariants.Continuity Lipschitz theorems."""
    specs = (
        (
            engine.eval_scale2_post2026,
            3,
            10,
            (
                engine.B_4M,
                engine.B_4_32378M,
                engine.B_4_5M,
                engine.B_4_93548M,
                engine.B_6M,
                engine.B_6_64286M,
                engine.B_9M,
                engine.B_10_08M,
                engine.B_20M,
                engine.B_21_73912M,
                engine.B_100M,
                engine.B_109_57447M,
            ),
            False,
        ),
        (
            engine.eval_scale3_post2026,
            2,
            10,
            (
                engine.B_4M,
                engine.B_4_32378M,
                engine.B_4_5M,
                engine.B_4_93548M,
                engine.B_6M,
                engine.B_6_64286M,
                engine.B_9M,
                engine.B_10_08M,
                engine.B_20M,
                engine.B_21_73912M,
            ),
            False,
        ),
        (
            engine.eval_scale1_part2,
            2,
            10,
            (
                engine.S1P2_2M,
                engine.S1P2_2_17647M,
                engine.S1P2_3M,
                engine.S1P2_3_29033M,
                engine.S1P2_4M,
                engine.S1P2_4_42858M,
                engine.S1P2_6M,
                engine.S1P2_6_72M,
                engine.S1P2_20M,
                engine.S1P2_21_73913M,
            ),
            True,
        ),
    )
    rng = random.Random(167)
    for fn, slope_n, slope_d, cutoffs, allow_1hkd_drop in specs:
        pts: list[int] = [0]
        for b in cutoffs:
            pts.extend((b - 1, b, b + 1, b + 1000))
        for _ in range(80):
            pts.append(rng.randint(0, 15_000_000_000))
        pts.sort()
        for i in range(len(pts)):
            p1 = pts[i]
            v1 = fn(p1)
            assert fn(p1 + 1) - v1 <= 100
            if allow_1hkd_drop:
                assert v1 - fn(p1 + 1) <= 100
            else:
                assert v1 <= fn(p1 + 1)
            for p2 in pts[i : i + 12]:
                v2 = fn(p2)
                assert slope_d * (v2 - v1) <= slope_n * (p2 - p1) + 100 * slope_d
                if allow_1hkd_drop:
                    assert v1 - v2 <= 100
                else:
                    assert v1 <= v2
