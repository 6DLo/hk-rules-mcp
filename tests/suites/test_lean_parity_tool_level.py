"""Issue #110: tool-level Python-vs-Lean parity through `execute_tool`, plus the modes the
kernel-level sweeps in `tests/test_lean_parity.py` never compared.

The kernel-level tests call `engine.*` directly. These tests instead compare what an agent actually
receives from `execute_tool` (amounts, verdicts, `regime_applied`, band text, `verification_tier`
and warnings) with the compiled Lean CLI, and add:

- residential / non-residential stamp duty date sweeps across the 2025-02-26 and 2026-02-26 cutoffs;
- every lease-duty band and the stock-duty NAV-above-consideration path;
- Profits Tax with and without the two-tiered election;
- TTPS Categories A / B / C / ineligible and QMAS (tier 3, previously untested);
- NAR1 fees for the delivery band `execute_tool` selects, and whole NAR1 calendar receipts (42-day due date,
  rollovers, 3 / 6 / 9-month band and fee) against `nar1-deadline` (issue #143);
- 468, 30-day stamping and Deposit Protection receipts routed through `execute_tool`.

Dates stay on or after 2025-02-26 and 468 week-end dates are Saturdays, so the assertions hold on
`main` and with the open fail-closed / Saturday-validation changes. NAR1 calendar, stock and lease
receipts are compared with their tier and theorem names (Tier 3 since issues #143 and #144).

Skips without the Lean binary (`--fast`), and fails if `HK_RULES_REQUIRE_LEAN=1` (full `check.sh`).
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holidays

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TIER3 = "tier3_lean4_proved"


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


@pytest.fixture(scope="module")
def lean() -> Any:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")

    def _run(args: list[str]) -> dict[str, Any]:
        proc = subprocess.run([str(binary), *args], check=True, text=True, capture_output=True, timeout=10)
        return json.loads(proc.stdout)

    RATE_LIMITER.configure(limit_rpm=None)
    return _run


def _assert_same(py: dict[str, Any], ln: dict[str, Any], keys: tuple[str, ...], ctx: object) -> None:
    for k in keys:
        assert k in py, f"{ctx}: Python receipt lacks {k!r}"
        assert k in ln, f"{ctx}: Lean receipt lacks {k!r}"
        assert py[k] == ln[k], f"{ctx}: {k} py={py[k]!r} lean={ln[k]!r}"


# --- Cap. 117 ad valorem stamp duty: date sweeps across both cutoffs ------------------------------

STAMP_DATES = (
    "2025-02-26",
    "2025-02-27",
    "2025-12-31",
    "2026-02-25",
    "2026-02-26",
    "2026-02-27",
    "2026-12-13",
    "2027-06-30",
)
STAMP_PRICES = (
    0,
    100,
    400_000_000,
    400_000_001,
    432_378_000,
    432_378_001,
    450_000_000,
    600_000_000,
    1_008_000_000,
    2_000_000_000,
    2_173_912_000,
    2_173_913_000,
    10_000_000_000,
    10_957_447_000,
    11_000_000_000,
)


@pytest.mark.parametrize("date", STAMP_DATES)
def test_residential_stamp_duty_receipts_match_lean_across_cutoffs(lean: Any, date: str) -> None:
    for cents in STAMP_PRICES:
        py = execute_tool(
            "hk_stamp_duty_eval",
            {"instrument_type": "residential", "consideration_cents": cents, "execution_date": date},
        )
        ln = lean(["stamp", "residential", str(cents), date, "0"])
        ctx = ("residential", cents, date)
        _assert_same(
            py,
            ln,
            (
                "ok",
                "rule_id",
                "effective_date_used",
                "regime_applied",
                "consideration_cents",
                "duty_cents",
                "duty_hkd",
                "pre_20260226_duty_cents",
                "band_explanation",
                "lean_theorems",
            ),
            ctx,
        )
        assert py["verification_tier"] == TIER3, ctx
        # The tool-layer warning must fire exactly when Lean's post- and pre-2026 duties differ.
        assert ("stale_weight_warning" in py) == (ln["duty_cents"] != ln["pre_20260226_duty_cents"]), ctx


@pytest.mark.parametrize("date", STAMP_DATES)
def test_non_residential_stamp_duty_receipts_match_lean(lean: Any, date: str) -> None:
    for cents in STAMP_PRICES:
        py = execute_tool(
            "hk_stamp_duty_eval",
            {"instrument_type": "non_residential", "consideration_cents": cents, "execution_date": date},
        )
        ln = lean(["stamp", "non_residential", str(cents), date, "0"])
        _assert_same(
            py,
            ln,
            ("ok", "rule_id", "effective_date_used", "regime_applied", "duty_cents", "duty_hkd", "lean_theorems"),
            ("non_residential", cents, date),
        )
        assert py["verification_tier"] == TIER3


# --- Cap. 117 lease and stock duty ------------------------------------------------------------------


@pytest.mark.parametrize("band", (0, 1, 2, 3, 4, 9))
def test_lease_duty_every_band_matches_lean(lean: Any, band: int) -> None:
    for rent in (0, 1, 99, 100, 39_999, 40_000, 40_001, 12_345_678, 100_000_000, 3_600_000_000):
        py = execute_tool(
            "hk_stamp_duty_eval",
            {
                "instrument_type": "lease",
                "consideration_cents": rent,
                "execution_date": "2026-03-01",
                "secondary_cents_or_band": band,
            },
        )
        ln = lean(["stamp", "lease", str(rent), "2026-03-01", str(band)])
        _assert_same(
            py,
            ln,
            (
                "ok",
                "rule_id",
                "verification_tier",
                "effective_date_used",
                "regime_applied",
                "rent_basis_cents",
                "duty_cents",
                "duty_hkd",
                "lean_theorems",
            ),
            ("lease", rent, band),
        )
        assert py["verification_tier"] == TIER3


def test_stock_duty_including_nav_above_consideration_matches_lean(lean: Any) -> None:
    for consideration, nav in (
        (0, 0),
        (0, 100_000_000),
        (1, 0),
        (99_999, 0),
        (100_000, 0),
        (100_001, 0),
        (100_000_000, 0),
        (100_000_000, 200_000_000),  # net-asset value above consideration becomes the tax base
        (200_000_000, 100_000_000),
        (123_456_789, 123_456_790),
        (5_000_000_000, 4_999_999_999),
    ):
        py = execute_tool(
            "hk_stamp_duty_eval",
            {
                "instrument_type": "stock",
                "consideration_cents": consideration,
                "execution_date": "2026-03-01",
                "secondary_cents_or_band": nav,
            },
        )
        ln = lean(["stamp", "stock", str(consideration), "2026-03-01", str(nav)])
        _assert_same(
            py,
            ln,
            (
                "ok",
                "rule_id",
                "verification_tier",
                "effective_date_used",
                "regime_applied",
                "tax_base_cents",
                "buyer_note_cents",
                "seller_note_cents",
                "instrument_cents",
                "duty_cents",
                "duty_hkd",
                "lean_theorems",
            ),
            ("stock", consideration, nav),
        )
        assert py["verification_tier"] == TIER3


@pytest.mark.parametrize("date", STAMP_DATES)
def test_stock_and_lease_receipts_match_lean_across_cutoffs(lean: Any, date: str) -> None:
    # Issue #144: Head 2 and Head 1(2) do not change at 2026-02-26, and both engines agree on every date.
    cases = (
        ("stock", 100_000_001, 0),
        ("stock", 100_000_000, 250_000_001),
        ("lease", 20_001, 1),
        ("lease", 12_345_678, 2),
        ("lease", 3_600_000_001, 3),
    )
    for kind, cents, extra in cases:
        py = execute_tool(
            "hk_stamp_duty_eval",
            {
                "instrument_type": kind,
                "consideration_cents": cents,
                "execution_date": date,
                "secondary_cents_or_band": extra,
            },
        )
        ln = lean(["stamp", kind, str(cents), date, str(extra)])
        _assert_same(
            py,
            ln,
            ("ok", "rule_id", "verification_tier", "effective_date_used", "duty_cents", "duty_hkd", "lean_theorems"),
            (kind, cents, extra, date),
        )
        assert py["verification_tier"] == TIER3
        assert py["lean_theorem_kinds"] == {name: "general_property" for name in ln["lean_theorems"]}


# --- IRD Salaries Tax and Profits Tax ---------------------------------------------------------------


@pytest.mark.parametrize("ya", ("2025/26", "2026/27"))
def test_salaries_tax_receipts_match_lean(lean: Any, ya: str) -> None:
    for gross in (0, 13_200_000, 20_000_000, 60_000_000, 150_000_000, 202_200_000, 213_250_000, 800_000_000):
        for mpf in (0, 1_800_000, 2_500_000):
            for ded in (0, 3_000_000):
                for allow in (0, 13_200_000, 14_500_000, 29_000_000):
                    py = execute_tool(
                        "hk_tax_eval",
                        {
                            "tax_type": "salaries",
                            "gross_or_profits_cents": gross,
                            "mpf_paid_cents": mpf,
                            "other_deductions_cents": ded,
                            "allowances_cents": allow,
                            "year_of_assessment": ya,
                        },
                    )
                    ln = lean(["tax", "salaries", str(gross), str(mpf), str(ded), str(allow), "1", ya])
                    _assert_same(
                        py,
                        ln,
                        (
                            "ok",
                            "rule_id",
                            "regime_applied",
                            "year_of_assessment",
                            "tax_before_reduction_cents",
                            "tax_reduction_maximum_per_case_cents",
                            "tax_reduction_cents",
                            "tax_payable_cents",
                            "tax_payable_hkd",
                            "progressive_cents",
                            "standard_rate_cents",
                            "standard_rate_capped",
                            "lean_theorems",
                        ),
                        ("salaries", gross, mpf, ded, allow, ya),
                    )
                    assert py["verification_tier"] == TIER3


@pytest.mark.parametrize("ya", ("2025/26", "2026/27"))
@pytest.mark.parametrize("two_tier", (True, False))
def test_profits_tax_with_and_without_two_tier_election_matches_lean(
    lean: Any, two_tier: bool, ya: str
) -> None:
    for profits in (0, 1, 1_818_181, 1_818_182, 3_636_363, 3_636_364, 3_636_376, 100_000_000, 199_999_999, 200_000_000, 200_000_001, 300_000_000, 10_000_000_000):
        py = execute_tool(
            "hk_tax_eval",
            {
                "tax_type": "profits_corp",
                "gross_or_profits_cents": profits,
                "two_tier_elected": two_tier,
                "year_of_assessment": ya,
            },
        )
        ln = lean(["tax", "profits", str(profits), "0", "0", "0", "1" if two_tier else "0", ya])
        _assert_same(
            py,
            ln,
            (
                "ok",
                "rule_id",
                "regime_applied",
                "assessable_profits_cents",
                "two_tier_elected",
                "year_of_assessment",
                "tax_before_reduction_cents",
                "tax_reduction_maximum_per_case_cents",
                "tax_reduction_cents",
                "tax_payable_cents",
                "tax_payable_hkd",
                "two_tier_savings_cents",
                "lean_theorems",
            ),
            ("profits", profits, two_tier, ya),
        )
        assert py["verification_tier"] == TIER3


# --- ImmD TTPS and QMAS -----------------------------------------------------------------------------


def test_ttps_all_categories_match_lean(lean: Any) -> None:
    seen: set[str] = set()
    for income in (0, 249_999_999, 250_000_000, 900_000_000):
        for uni in (False, True):
            for grad5 in (False, True):
                for exp in (0, 2, 3, 10):
                    py = execute_tool(
                        "hk_visa_eval",
                        {
                            "scheme": "ttps",
                            "annual_income_cents": income,
                            "has_eligible_uni_bachelor": uni,
                            "graduated_within_5_years": grad5,
                            "work_experience_years": exp,
                        },
                    )
                    ln = lean(["visa", "ttps", str(income), "1" if uni else "0", "1" if grad5 else "0", str(exp)])
                    _assert_same(
                        py,
                        ln,
                        ("ok", "rule_id", "regime_applied", "eligible", "category", "initial_stay_months", "lean_theorems"),
                        ("ttps", income, uni, grad5, exp),
                    )
                    assert py["verification_tier"] == TIER3
                    seen.add(py["category"])
    assert seen == {"Category A", "Category B", "Category C (annual quota applies)", "Ineligible"}


def _qmas_masks() -> list[int]:
    masks: set[int] = {0, (1 << 12) - 1}
    for k in range(13):
        masks.add((1 << k) - 1)  # lowest k criteria
        masks.add(((1 << k) - 1) << (12 - k))  # highest k criteria
    masks |= {0b101010101010, 0b010101010101, 0b111000111000, 0b000111000111, 0b100000011111, 0b011111100000}
    return sorted(masks)


def test_qmas_general_points_test_matches_lean(lean: Any) -> None:
    for prereqs_met in (True, False):
        for mask in _qmas_masks():
            flags = [bool((mask >> i) & 1) for i in range(12)]
            py = execute_tool(
                "hk_visa_eval",
                {"scheme": "qmas", "qmas_prerequisites_all_met": prereqs_met, "qmas_criteria_flags": flags},
            )
            # Lean takes the four prerequisites as bits 0..3; Python takes a single all-met flag.
            ln = lean(["visa", "qmas", "15" if prereqs_met else "7", str(mask), "0", "0"])
            _assert_same(
                py,
                ln,
                ("ok", "rule_id", "regime_applied", "eligible", "criteria_met", "criteria_required", "lean_theorems"),
                ("qmas", prereqs_met, bin(mask)),
            )
            assert py["verification_tier"] == TIER3


def test_visa_receipts_with_university_lookup_match_lean_tier3(lean: Any) -> None:
    # Issue #77 embeds the full 206-institution ImmD Aggregate List + delisting/branch exclusions in Lean 4.36.0.
    py = execute_tool(
        "hk_visa_eval",
        {
            "scheme": "ttps",
            "annual_income_cents": 0,
            "university_name": "University of Oxford",
            "graduated_within_5_years": True,
            "application_date": "2026-12-13",
        },
    )
    assert py["verification_tier"] == TIER3
    ln = lean(["visa-uni", "ttps", "University of Oxford", "none", "0", "2026-12-13", "0", "0", "1", "0"])
    _assert_same(
        py,
        ln,
        (
            "eligible",
            "category",
            "initial_stay_months",
            "university_verified",
            "ttps_bachelor_institution_eligible",
            "qmas_postgrad_institution_eligible",
            "matched_university_en",
            "matched_university_zh",
            "university_exclusion_reason",
            "lean_theorems",
        ),
        "ttps+university",
    )


# --- Cap. 622 NAR1 through the deadline tool ----------------------------------------------------------


def test_nar1_fee_for_the_band_execute_tool_selects_matches_lean(lean: Any) -> None:
    bands_seen: set[int] = set()
    for category in ("private", "guarantee", "public"):
        for anchor, submission in (
            ("2026-05-02", "2026-06-13"),  # day 42 is a Saturday: on time only if filed that day
            ("2026-05-02", "2026-06-15"),  # Saturday day 42 does not extend -> band 1
            ("2026-03-01", "2026-04-12"),
            ("2026-03-01", "2026-06-01"),
            ("2026-03-01", "2026-06-02"),
            ("2026-03-01", "2026-09-01"),
            ("2026-03-01", "2026-12-01"),
            ("2026-03-01", "2027-01-15"),
            ("2026-11-13", "2026-12-28"),  # Christmas holidays roll the deadline
        ):
            py = execute_tool(
                "hk_deadline_penalty_eval",
                {
                    "regime": "cap622_nar1",
                    "anchor_date": anchor,
                    "submission_date": submission,
                    "company_category": category,
                },
            )
            band = py["delay_band_index"]
            bands_seen.add(band)
            ln = lean(["nar1", category, str(band)])
            _assert_same(
                py,
                ln,
                ("ok", "rule_id", "regime_applied", "fee_cents", "fee_hkd", "saturday_deadline_extends"),
                ("nar1", category, anchor, submission, band),
            )
    assert bands_seen == {0, 1, 2, 3, 4}


NAR1_DEADLINE_CASES = (
    ("2026-05-02", "2026-06-13", ()),  # day 42 is a non-holiday Saturday: on time only that day
    ("2026-05-02", "2026-06-15", ()),  # ... a Monday delivery is late (band 1)
    ("2026-05-02", "2026-06-15", ("2026-06-13",)),  # a severe-weather Saturday does roll (to Monday)
    ("2026-11-13", "2026-12-28", ()),  # Christmas 2026 rolls day 42 to Monday 2026-12-28
    ("2026-09-25", "2026-12-28", ()),  # the 3-month cutoff (Christmas Day) is not rolled: band 2
    ("2026-11-20", "2027-01-02", ()),  # 2027-01-01 rolls onto a non-holiday Saturday and stops
    ("2026-12-28", "2027-02-11", ()),  # Lunar New Year 2027 rolls day 42 to 2027-02-10
    ("2026-03-10", "2026-06-11", ("2026-04-21", "2026-06-10")),  # weather moves day 42, not the 3-month cutoff
    ("2026-08-31", "2027-02-28", ()),  # month-end clamped 6-month cutoff on a Sunday, not rolled
    ("2026-08-31", "2027-03-01", ()),
    ("2025-11-30", "2026-08-31", ()),  # 9-month cutoff 2026-08-30 (Sunday), so 2026-08-31 is band 4
)


def test_nar1_deadline_receipts_through_execute_tool_match_lean(lean: Any) -> None:
    # Issue #143: the whole Form NAR1 calendar receipt against `hk-rules nar1-deadline`, with the pinned
    # 1823 holidays. `rollover_trace` (holiday names) and `fact_provenance` are Python-only.
    holidays_csv = ",".join(sorted(load_holidays().keys()))
    bands_seen: set[int] = set()
    for category in ("private", "guarantee", "public"):
        for anchor, submission, weather in NAR1_DEADLINE_CASES:
            args: dict[str, Any] = {
                "regime": "cap622_nar1",
                "anchor_date": anchor,
                "submission_date": submission,
                "company_category": category,
            }
            if weather:
                args["severe_weather_dates"] = list(weather)
            py = execute_tool("hk_deadline_penalty_eval", args)
            ln = lean(["nar1-deadline", category, anchor, submission, holidays_csv, ",".join(weather)])
            _assert_same(
                py,
                ln,
                (
                    "ok",
                    "rule_id",
                    "verification_tier",
                    "regime_applied",
                    "anchor_date",
                    "submission_date",
                    "raw_42d_due_date",
                    "effective_on_time_due_date",
                    "is_on_time",
                    "delay_band_index",
                    "fee_cents",
                    "fee_hkd",
                    "saturday_deadline_extends",
                    "lean_theorems",
                ),
                ("nar1-deadline", category, anchor, submission, weather),
            )
            assert py["holiday_coverage_complete"] is True
            assert py["verification_tier"] == TIER3
            assert set(py["lean_theorem_kinds"]) == set(ln["lean_theorems"])
            bands_seen.add(py["delay_band_index"])
    assert bands_seen == {0, 1, 2, 3, 4}


# --- Cap. 57 "468" through the employment tool --------------------------------------------------------


def test_468_receipts_through_execute_tool_match_lean(lean: Any) -> None:
    saturdays = ["2026-01-10", "2026-01-17", "2026-01-24", "2026-01-31", "2026-02-07", "2026-02-14", "2026-02-21"]
    schedules = (
        ([200, 200, 180, 100], 0, 3),
        ([100, 100, 500, 200], 0, 3),
        ([170, 170, 170, 170], 0, 3),
        ([175, 175, 175, 175], 0, 1),  # straddles the 2026-01-18 cutoff
        ([180, 180, 180, 180, 179], 0, 0),
        ([200, 200, 200, 100, 100, 200, 200], 10, 0),
        ([169, 169, 169, 169], 0, 3),
    )
    keys = (
        "ok",
        "rule_id",
        "regime_applied",
        "weeks_evaluated",
        "prior_employment_weeks",
        "week_verdicts",
        "longest_consecutive_streak",
        "current_consecutive_streak",
        "is_continuous_contract",
        "legacy_418_would_qualify",
    )
    for hours, prior, start in schedules:
        dates = saturdays[start : start + len(hours)]
        assert len(dates) == len(hours)
        py = execute_tool(
            "hk_employment_eval",
            {
                "mode": "continuous_468",
                "weekly_records": [{"week_end_date": d, "hours_tenths": h} for d, h in zip(dates, hours)],
                "prior_employment_weeks": prior,
            },
        )
        ln = lean(["emp468", ",".join(f"{d}:{h}" for d, h in zip(dates, hours)), str(prior)])
        _assert_same(py, ln, keys, ("468", hours, prior, dates[0]))
        assert py["verification_tier"] == TIER3


# --- Cap. 117 30-day stamping and Cap. 581 Deposit Protection through execute_tool -------------------


def test_stamping_30d_receipts_through_execute_tool_match_lean(lean: Any) -> None:
    holidays_csv = ",".join(sorted(load_holidays().keys()))
    for anchor, submission, weather in (
        ("2026-05-07", "2026-06-06", []),
        ("2026-11-26", "2026-12-28", []),
        ("2026-12-01", "2026-12-31", []),
        ("2026-05-06", "2026-06-08", ["2026-06-05"]),
        ("2027-01-20", "2027-02-22", ["2027-02-19", "2027-02-20"]),
    ):
        args: dict[str, Any] = {"regime": "cap117_stamping_30d", "anchor_date": anchor, "submission_date": submission}
        if weather:
            args["severe_weather_dates"] = weather
        py = execute_tool("hk_deadline_penalty_eval", args)
        ln = lean(["stamping30d", anchor, submission, holidays_csv, ",".join(weather)])
        _assert_same(
            py,
            ln,
            (
                "ok",
                "rule_id",
                "verification_tier",
                "regime_applied",
                "anchor_date",
                "submission_date",
                "raw_30d_due_date",
                "effective_due_date",
                "rollover_days",
                "is_on_time",
                "lean_theorems",
            ),
            ("stamping30d", anchor, submission, weather),
        )
        assert py["holiday_coverage_complete"] is True


def test_deposit_protection_receipts_through_execute_tool_match_lean(lean: Any) -> None:
    cases = (
        (True, "2026-03-01", [("savings", 90_000_000, 0, 1)]),
        (True, "2024-09-30", [("savings", 90_000_000, 0, 1)]),
        (True, "2026-03-01", [("time_deposit", 50_000_000, 60, 1), ("time_deposit", 50_000_000, 61, 1)]),
        (True, "2026-03-01", [("current", 100_000_001, 0, 3), ("structured_deposit", 30_000_000, 0, 1)]),
        (False, "2026-03-01", [("savings", 10_000_000, 0, 1)]),
    )
    for is_member, eval_date, accounts in cases:
        acc_objs = [
            {"balance_cents": bal, "account_kind": kind, "term_months": term, "joint_holders": holders}
            for kind, bal, term, holders in accounts
        ]
        py = execute_tool(
            "hk_deposit_protection_eval",
            {"accounts": acc_objs, "evaluation_date": eval_date, "is_scheme_member_bank": is_member},
        )
        spec = ",".join(f"{bal}:{kind}:{term}:{holders}" for kind, bal, term, holders in accounts)
        ln = lean(["dps", "1" if is_member else "0", eval_date, spec])
        common = sorted(
            k for k in py if k in ln and k not in ("fact_provenance", "lean_theorem_kinds", "stale_weight_warning")
        )
        assert {"protected_payout_cents", "statutory_limit_cents", "uninsured_excess_cents"} <= set(common), common
        _assert_same(py, ln, tuple(common), ("dps", is_member, eval_date, accounts))
