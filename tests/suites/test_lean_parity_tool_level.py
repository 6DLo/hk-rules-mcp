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


# --- Issue #168: Remaining Tier 3 subcommands end-to-end through `execute_tool` --------------------


def _load_suite_vectors(name: str) -> list[dict[str, Any]]:
    doc = json.loads((REPO_ROOT / "vectors" / "suites" / f"{name}.json").read_text(encoding="utf-8"))
    return list(doc["vectors"])


def _assert_common_fields(py: dict[str, Any], ln: dict[str, Any], ctx: object, *, min_keys: int = 4) -> None:
    common = sorted(
        k
        for k in py
        if k in ln and k not in ("fact_provenance", "lean_theorem_kinds", "schedule_coverage_warning", "schedule_covered_until", "schedule_covered_from", "schedule_coverage_complete")
    )
    assert len(common) >= min_keys, f"{ctx}: too few shared fields {common}"
    _assert_same(py, ln, tuple(common), ctx)
    if py.get("verification_tier") == TIER3:
        assert ln.get("verification_tier") == TIER3 or "verification_tier" not in ln, ctx
        if "lean_theorems" in ln:
            assert py["lean_theorems"] == ln["lean_theorems"], ctx
            assert set(py.get("lean_theorem_kinds", {})) == set(ln["lean_theorems"]), ctx


def test_remaining_core_and_plugin_tier3_subcommands_via_execute_tool(lean: Any) -> None:
    # 1. tax-joint -> hk_salaries_joint_qdap_eval
    for vec in _load_suite_vectors("cap112_salaries_joint_qdap"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ya = inp.get("year_of_assessment", "2026/27")
        s1 = ":".join(
            str(inp.get(k, 0))
            for k in (
                "spouse1_gross_income_cents",
                "spouse1_mpf_paid_cents",
                "spouse1_qdap_cents",
                "spouse1_tvc_cents",
                "spouse1_other_deductions_cents",
                "spouse1_extra_allowances_cents",
            )
        )
        s2 = ":".join(
            str(inp.get(k, 0))
            for k in (
                "spouse2_gross_income_cents",
                "spouse2_mpf_paid_cents",
                "spouse2_qdap_cents",
                "spouse2_tvc_cents",
                "spouse2_other_deductions_cents",
                "spouse2_extra_allowances_cents",
            )
        )
        pa = "1" if inp.get("spouse_separate_personal_assessment", False) else "0"
        ln = lean(["tax-joint", ya, s1, s2, pa])
        _assert_common_fields(py, ln, ("tax-joint", vec["id"]))

    # 2. hkex-ch14 -> hk_hkex_ch14_notifiable_eval
    for vec in _load_suite_vectors("hkex_ch14_notifiable"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        sp = inp.get("subject_profits_cents")
        ip = inp.get("issuer_profits_cents")
        if inp.get("profits_ratio_disregarded_anomalous", False) or sp is None or ip is None:
            p_mode, sp_n, ip_n = 0, 0, 0
        elif sp <= 0 or ip <= 0:
            p_mode, sp_n, ip_n = 1, 0, 0
        else:
            p_mode, sp_n, ip_n = 2, sp, ip
        fmask = (
            (1 if inp.get("has_significant_fv_disparity", False) else 0)
            | (2 if inp.get("revenue_not_applicable", False) else 0)
            | (4 if inp.get("profits_ratio_disregarded_anomalous", False) else 0)
            | (8 if inp.get("is_ordinary_course_revenue_nature", False) else 0)
        )
        ln = lean(
            [
                "hkex-ch14",
                inp["transaction_type"],
                inp["transaction_date"],
                str(inp["subject_assets_cents"]),
                str(inp["issuer_total_assets_cents"]),
                str(inp["consideration_cents"]),
                str(inp["issuer_market_cap_5d_avg_cents"]),
                str(inp.get("subject_asset_fair_value_cents", 0)),
                str(inp.get("subject_revenue_cents", 0)),
                str(inp.get("issuer_revenue_cents", 0)),
                str(p_mode),
                str(sp_n),
                str(ip_n),
                str(inp.get("consideration_shares_issued", 0)),
                str(inp.get("treasury_shares_transferred", 0)),
                str(inp.get("issuer_issued_shares_excl_treasury", 0)),
                str(fmask),
            ]
        )
        _assert_common_fields(py, ln, ("hkex-ch14", vec["id"]))

    # 3. cap622-sch3 -> hk_cap622_sch3_reporting_eval
    for vec in _load_suite_vectors("cap622_sch3_reporting_exemption"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        fmask = (
            (1 if inp.get("is_group", False) else 0)
            | (2 if inp.get("is_member_of_corporate_group", False) else 0)
            | (4 if inp.get("is_ineligible_regulated_entity", False) else 0)
            | (8 if inp.get("any_member_voted_against_or_objected", False) else 0)
            | (16 if inp.get("unanimous_written_member_agreement", False) else 0)
            | (32 if inp.get("is_first_financial_year", True) else 0)
            | (128 if inp.get("prior_year_size_met_small", False) else 0)
            | (256 if inp.get("prior_year_size_met_eligible", False) else 0)
        )
        ln = lean(
            [
                "cap622-sch3",
                inp["entity_type"],
                inp.get("prior_year_qualification_route", "none"),
                str(inp["annual_revenue_cents"]),
                str(inp.get("total_assets_cents", 0)),
                str(inp.get("average_employees", 0)),
                str(inp.get("accounting_period_months", 12)),
                str(inp.get("member_approval_voting_bps", 0)),
                str(fmask),
            ]
        )
        _assert_common_fields(py, ln, ("cap622-sch3", vec["id"]))

    # 4. br -> hk_business_reg_eval
    for vec in _load_suite_vectors("cap310_br"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "br",
                inp["certificate_scope"],
                str(inp["validity_years"]),
                inp.get("application_mode", "renewal_or_non_cr_new"),
                inp["commencement_date"],
                inp.get("cr_submission_date") or "none",
            ]
        )
        _assert_common_fields(py, ln, ("br", vec["id"]))

    # 5. sdu -> hk_sdu_tenancy_eval
    for vec in _load_suite_vectors("cap7_tenancy"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "sdu",
                str(inp["first_term_monthly_rent_cents"]),
                str(inp["rvd_rent_index_change_bps"]),
                str(inp["proposed_second_term_rent_cents"]),
                str(inp.get("official_utility_bill_cents", 0)),
                str(inp.get("sum_apportioned_tenant_utility_cents", 0)),
                str(inp.get("non_permitted_charges_cents", 0)),
                inp.get("tenancy_commencement_date") or "none",
            ]
        )
        _assert_common_fields(py, ln, ("sdu", vec["id"]))

    # 6. sct -> hk_small_claims_eval
    for vec in _load_suite_vectors("cap338_sct"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        fmask = (1 if inp.get("abandon_excess_to_75k", False) else 0) | (
            2 if inp.get("is_split_from_larger_cause", False) else 0
        )
        ln = lean(
            [
                "sct",
                str(inp["claim_amount_cents"]),
                inp["cause_of_action"],
                str(fmask),
                str(inp.get("witness_summons_count", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("sct", vec["id"]))

    # 7. mpf -> hk_mpf_eval
    for vec in _load_suite_vectors("cap485_mpf"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "mpf",
                str(inp["monthly_relevant_income_cents"]),
                inp["contribution_period_start_date"],
                inp.get("employment_start_date") or "none",
            ]
        )
        _assert_common_fields(py, ln, ("mpf", vec["id"]))

    # 8. fund-transition-2026 -> hk_fund_2526_transition_eval
    for vec in _load_suite_vectors("cap112_fund_transition_2026"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        fmask = (1 if inp.get("return_filed", False) else 0) | (2 if inp.get("assessment_issued", False) else 0)
        ln = lean(
            [
                "fund-transition-2026",
                inp["regime"],
                inp["year_of_assessment"],
                inp["accrual_date"],
                str(fmask),
                inp.get("assessment_notice_date") or "none",
                inp["evaluation_date"],
                str(inp.get("hk_qualified_employees", 0)),
                str(inp.get("hk_annual_opex_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("fund-transition-2026", vec["id"]))

    # 9. depreciation -> hk_depreciation_eval
    for vec in _load_suite_vectors("cap112_depreciation"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "depreciation",
                inp["asset_treatment"],
                "1" if inp.get("is_leased_out", False) else "0",
                str(inp.get("fallback_pool_rate_pct", 20)),
                str(inp.get("opening_wdv_cents", 0)),
                str(inp.get("qualifying_additions_cents", 0)),
                str(inp.get("disposal_proceeds_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("depreciation", vec["id"]))

    # 10. fihv2026 -> hk_fihv_family_office_eval
    for vec in _load_suite_vectors("cap112_fihv_2026"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "fihv2026",
                str(inp["family_ownership_bps"]),
                str(inp.get("s88_charity_ownership_bps", 0)),
                str(inp.get("fihv_count_under_sfo", 1)),
                str(inp["current_nav_cents"]),
                str(inp.get("prior_yr1_nav_cents", 0)),
                str(inp.get("prior_yr2_nav_cents", 0)),
                str(inp["sfo_hk_qualified_employees"]),
                str(inp["sfo_hk_opex_cents"]),
                str(inp.get("hk_managed_sch16c_non_bullion_profit_cents", 0)),
                str(inp.get("hk_managed_precious_metals_profit_cents", 0)),
                str(inp.get("overseas_managed_sleeve_profit_cents", 0)),
                str(inp.get("hk_bullion_dealer_interest_bps", 0)),
                "1" if inp.get("hk_bullion_dealer_is_associate_or_controller", False) else "0",
            ]
        )
        _assert_common_fields(py, ln, ("fihv2026", vec["id"]))

    # 11. ufe2026 -> hk_ufe_fund_eval
    for vec in _load_suite_vectors("cap112_ufe_2026"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        fmask = (
            (1 if inp.get("investors_have_day_to_day_control", False) else 0)
            | (2 if inp.get("managed_by_sfo_specified_person", False) else 0)
            | (4 if inp.get("spe_coinvestors_have_day_to_day_control", False) else 0)
        )
        ln = lean(
            [
                "ufe2026",
                inp["vehicle_type"],
                str(fmask),
                inp["year_of_assessment"],
                str(inp.get("direct_sch16c_nav_cents", 0)),
                str(inp.get("spe_sch16c_nav_cents", 0)),
                str(inp.get("fund_spe_ownership_bps", 10_000)),
                str(inp.get("prior_2yr_max_savr_nav_cents", 0)),
                str(inp.get("perpetual_24m_investor_count", 0)),
                str(inp.get("perpetual_24m_external_commitment_bps", 0)),
                str(inp.get("originator_net_proceeds_bps", 0)),
                str(inp.get("hk_qualified_employees", 0)),
                str(inp.get("hk_annual_opex_cents", 0)),
                str(inp.get("hk_managed_core_sch16c_profit_cents", 0)),
                str(inp.get("physical_commodity_profit_cents", 0)),
                str(inp.get("physical_commodity_volume_cents", 0)),
                str(inp.get("total_commodity_and_deriv_volume_cents", 0)),
                str(inp.get("hk_property_trading_profit_cents", 0)),
                str(inp.get("overseas_managed_sleeve_profit_cents", 0)),
                str(inp.get("spe_hk_sch16c_profit_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("ufe2026", vec["id"]))

    # 12. agm -> hk_deadline_penalty_eval (cap622_agm)
    for vec in _load_suite_vectors("cap622_agm"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp.get("is_subsidiary_of_public_company", False) else 0)
            | (2 if inp.get("is_first_accounting_period", False) else 0)
            | (4 if inp.get("is_single_member", False) else 0)
            | (8 if inp.get("has_s613_dispensation_resolution", False) else 0)
            | (16 if inp.get("is_dormant", False) else 0)
        )
        arp = inp.get("accounting_reference_end_date", inp.get("anchor_date"))
        prop = inp.get("proposed_agm_or_circulation_date", inp.get("submission_date"))
        ln = lean(["agm", inp.get("company_category", "private"), arp, prop, inp.get("incorporation_date") or "none", str(flags)])
        _assert_common_fields(py, ln, ("agm", vec["id"]))

    # 13. housing -> hk_housing_eval
    official = json.loads((REPO_ROOT / "vectors" / "official_test_vectors.json").read_text(encoding="utf-8"))["vectors"]
    for vec in official:
        if vec.get("tool") != "hk_housing_eval":
            continue
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp.get("all_elderly_60_plus", False) else 0)
            | (2 if inp.get("is_non_related_elderly", False) else 0)
            | (4 if inp.get("owns_hk_domestic_property", False) else 0)
            | (8 if inp.get("has_valid_green_form_or_prh_tenancy", False) else 0)
        )
        earners = inp.get("earner_monthly_gross_incomes_cents")
        ln = lean(
            [
                "housing",
                inp["scheme"],
                str(inp["household_size"]),
                str(inp.get("unborn_children_16w_plus", 0)),
                "none" if inp.get("monthly_gross_income_cents") is None else str(inp["monthly_gross_income_cents"]),
                "none" if inp.get("mandatory_mpf_deduction_cents") is None else str(inp["mandatory_mpf_deduction_cents"]),
                "none" if earners is None else ",".join(str(x) for x in earners),
                "none" if inp.get("net_asset_cents") is None else str(inp["net_asset_cents"]),
                inp.get("application_date", "2026-04-01"),
                str(flags),
            ]
        )
        _assert_common_fields(py, ln, ("housing", vec["id"]))

    # 14. splsp -> hk_severance_lsp_eval
    for vec in _load_suite_vectors("cap57_sp_lsp_mpf_offset"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        comm = inp.get("commencement_date")
        if (
            inp.get("pre_transition_years") is None
            and inp.get("pre_transition_days") is None
            and inp.get("post_transition_years") is None
            and inp.get("post_transition_days") is None
            and comm is not None
        ):
            split_spec = "auto"
        else:
            split_spec = (
                f"{inp.get('pre_transition_years') or 0}:{inp.get('pre_transition_days') or 0}"
                f":{inp.get('post_transition_years') or 0}:{inp.get('post_transition_days') or 0}"
            )
        ln = lean(
            [
                "splsp",
                inp.get("payment_type", "sp"),
                inp["termination_date"],
                comm or "none",
                "none" if inp.get("pre_transition_monthly_wage_cents") is None else str(inp["pre_transition_monthly_wage_cents"]),
                str(inp["termination_monthly_wage_cents"]),
                split_spec,
                str(inp.get("employer_mandatory_mpf_cents", 0)),
                str(inp.get("employer_voluntary_mpf_or_gratuity_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("splsp", vec["id"]))

    # 15. leave-smw -> hk_employment_eval (leave_smw)
    for vec in _load_suite_vectors("cap57_leave_smw"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "leave-smw",
                inp["evaluation_date"],
                str(inp.get("completed_years_of_service", 0)),
                str(inp["duty_hours_tenths"]),
                str(inp.get("meal_break_hours_tenths", 0)),
                "1" if inp.get("meal_break_on_duty_or_contractual", False) else "0",
                str(inp["wages_payable_for_period_cents"]),
                "1" if inp.get("is_monthly_wage_period", True) else "0",
                "0" if inp.get("wage_period_days") is None else str(inp["wage_period_days"]),
                inp.get("exemption_type", "none"),
            ]
        )
        _assert_common_fields(py, ln, ("leave-smw", vec["id"]))

    # 16. sfc-frr -> hk_sfc_frr_capital_eval
    for vec in _load_suite_vectors("cap571n_sfc_frr"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "sfc-frr",
                ",".join(str(x) for x in inp["regulated_activities"]),
                "1" if inp["holds_client_assets"] else "0",
                inp.get("type1_mode", "standard"),
                str(inp["paid_up_share_capital_cents"]),
                str(inp["liquid_capital_cents"]),
                str(inp["adjusted_liabilities_cents"]),
                inp.get("evaluation_date", "2026-12-14"),
            ]
        )
        _assert_common_fields(py, ln, ("sfc-frr", vec["id"]))

    # 17. ec-caps -> hk_employees_comp_eval
    for vec in _load_suite_vectors("cap282_ec_caps"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "ec-caps",
                inp["accident_date"],
                inp["claim_type"],
                str(inp["age_at_accident"]),
                str(inp["monthly_earnings_cents"]),
                str(inp.get("funeral_expenses_claimed_cents", 0)),
                str(inp.get("constant_attention_claimed_cents", 0)),
                str(inp.get("loss_of_earning_capacity_bps", 0)),
                str(inp.get("post_accident_earning_power_cents", 0)),
                str(inp.get("sick_leave_days", 0)),
                str(inp.get("employee_headcount", 1)),
            ]
        )
        _assert_common_fields(py, ln, ("ec-caps", vec["id"]))

    # 18. pi-placement -> hk_pi_private_placement_eval
    for vec in _load_suite_vectors("cap571d_pi_private_placement"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp.get("has_associate_written_share_agreement", False) else 0)
            | (2 if inp.get("is_principal_investment_holding_corp", False) else 0)
            | (4 if inp.get("wholly_owned_by_qualified_pis", False) else 0)
            | (8 if inp.get("wholly_owns_parent_or_sub_of_qualified_corp_pi", False) else 0)
            | (16 if inp.get("evaluate_private_placement", True) else 0)
        )
        ln = lean(
            [
                "pi-placement",
                inp["assessment_date"],
                inp["investor_type"],
                str(inp.get("own_portfolio_cents", 0)),
                str(inp.get("real_estate_net_equity_cents", 0)),
                str(inp.get("family_joint_account_portfolio_cents", 0)),
                str(inp.get("associate_joint_account_portfolio_cents", 0)),
                str(inp.get("associate_joint_holder_count", 2)),
                str(inp.get("associate_written_share_bps", 0)),
                str(inp.get("wholly_owned_ihc_portfolio_cents", 0)),
                str(inp.get("entity_total_assets_cents", 0)),
                str(flags),
                str(inp.get("non_pi_offerees_12m_count", 0)),
                str(inp.get("min_subscription_per_investor_cents", 0)),
                str(inp.get("total_offer_consideration_12m_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("pi-placement", vec["id"]))

    # 19. pr7yr -> hk_visa_eval (pr_7yr)
    for vec in _load_suite_vectors("immd_pr_7yr"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        res_csv = ",".join(f"{p['start_date']}:{p['end_date']}:{p['stay_category']}" for p in inp["residence_periods"])
        abs_list = inp.get("absence_periods") or []
        abs_csv = ",".join(f"{a['departure_date']}:{a['return_date']}" for a in abs_list) if abs_list else "none"
        ln = lean(
            [
                "pr7yr",
                inp.get("paragraph_mode", "para_2d_non_chinese"),
                inp["evaluation_date"],
                res_csv,
                abs_csv,
                inp.get("current_limit_of_stay_expiry") or "none",
            ]
        )
        _assert_common_fields(py, ln, ("pr7yr", vec["id"]))

    # 20. tax-deductions -> hk_tax_eval (salaries with concessionary deductions)
    for vec in _load_suite_vectors("cap112_deductions"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        vhis = inp.get("vhis_per_person_cents") or []
        ln = lean(
            [
                "tax-deductions",
                str(inp["gross_or_profits_cents"]),
                str(inp.get("mpf_paid_cents", 0)),
                str(inp.get("other_deductions_cents", 0)),
                str(inp.get("allowances_cents", 13_200_000)),
                str(inp.get("qdap_cents", 0)),
                str(inp.get("tvc_cents", 0)),
                ",".join(str(v) for v in vhis) if vhis else "none",
                str(inp.get("self_education_cents", 0)),
                str(inp.get("domestic_rent_cents", 0)),
                "1" if inp.get("domestic_rent_newborn", False) else "0",
                str(inp.get("domestic_rent_cotenants", 1)),
                inp.get("year_of_assessment", "2026/27"),
            ]
        )
        _assert_common_fields(py, ln, ("tax-deductions", vec["id"]))

    # 21. property-tax -> hk_tax_eval (property)
    for vec in _load_suite_vectors("cap112_property_tax"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        allow = inp.get("personal_allowances_cents")
        ln = lean(
            [
                "property-tax",
                inp.get("year_of_assessment", "2026/27"),
                str(inp["gross_rental_income_cents"]),
                str(inp.get("irrecoverable_rent_cents", 0)),
                str(inp.get("owner_paid_rates_cents", 0)),
                str(inp.get("rental_mortgage_interest_cents", 0)),
                str(inp.get("salaries_net_income_before_allowances_cents", 0)),
                "default" if allow is None else str(allow),
            ]
        )
        _assert_common_fields(py, ln, ("property-tax", vec["id"]))

    # 22. hkex-ch14a -> hk_hkex_ch14a_connected_eval
    for vec in _load_suite_vectors("hkex_ch14a_connected"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp["is_normal_commercial_terms_or_better"] else 0)
            | (2 if inp.get("is_continuing", False) else 0)
            | (4 if inp.get("revenue_not_applicable", False) else 0)
            | (8 if inp.get("involves_issuer_new_securities_issue", False) else 0)
            | (16 if inp.get("board_and_ined_fairness_confirmed", False) else 0)
        )
        sp = inp.get("subject_profits_cents")
        ip = inp.get("issuer_profits_cents")
        ln = lean(
            [
                "hkex-ch14a",
                inp["transaction_date"],
                inp["connected_level"],
                str(flags),
                str(inp["consideration_cents"]),
                str(inp["issuer_market_cap_5d_avg_cents"]),
                str(inp["subject_assets_cents"]),
                str(inp["issuer_total_assets_cents"]),
                str(inp.get("subject_revenue_cents", 0)),
                str(inp.get("issuer_revenue_cents", 0)),
                "none" if sp is None else str(sp),
                "none" if ip is None else str(ip),
                str(inp.get("treasury_shares_transferred", 0)),
                str(inp.get("consideration_shares_acquired_or_referenced", 0)),
                str(inp.get("issuer_issued_shares_excl_treasury", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("hkex-ch14a", vec["id"]))

    # 23. cap622-accounting -> hk_cap622_accounting_gates_eval
    for vec in _load_suite_vectors("cap622_consolidation_distributable"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp["is_listed_company"] else 0)
            | (2 if inp.get("post_distribution_solvency_confirmed", True) else 0)
            | (4 if inp.get("has_subsidiaries", False) else 0)
            | (8 if inp.get("parent_is_body_corporate", False) else 0)
            | (16 if inp.get("is_wholly_owned_subsidiary", False) else 0)
            | (32 if inp.get("written_notice_at_least_6m_before_fye", False) else 0)
            | (64 if inp.get("all_members_agreed_in_writing_on_or_before_fye", False) else 0)
            | (128 if inp.get("dormant_special_resolution_delivered_to_cr", False) else 0)
            | (256 if inp.get("is_s5_7_excluded_institution", False) else 0)
            | (512 if inp.get("is_private_company_limited_by_shares", True) else 0)
        )
        ln = lean(
            [
                "cap622-accounting",
                inp["financial_year_end_date"],
                str(flags),
                str(inp["accumulated_realized_profits_cents"]),
                str(inp["accumulated_realized_losses_cents"]),
                str(inp.get("accumulated_unrealized_profits_cents", 0)),
                str(inp.get("accumulated_unrealized_losses_cents", 0)),
                str(inp["called_up_share_capital_cents"]),
                str(inp.get("other_statutory_undistributable_reserves_cents", 0)),
                str(inp["net_assets_cents"]),
                str(inp.get("proposed_dividend_cents", 0)),
                str(inp.get("member_consolidation_requests_at_3m_before_fye", 0)),
                str(inp.get("non_exempt_accounting_transactions_count", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("cap622-accounting", vec["id"]))

    # 24. hkmtt-pillar2 -> hk_hkmtt_pillar2_eval
    for vec in _load_suite_vectors("cap112_beps_hkmtt_2025"):
        inp = vec["input"]
        if inp.get("is_multinational_group") is False:
            continue
        py = execute_tool(vec["tool"], inp)
        rev4_csv = ",".join(str(x) for x in inp["preceding_4yr_consolidated_revenues_eur_cents"])
        flags = (1 if inp.get("is_transition_year", False) else 0) | (
            2 if inp.get("cbcr_safe_harbour_elected", False) else 0
        )
        ln = lean(
            [
                "hkmtt-pillar2",
                inp["fiscal_year_start_date"],
                rev4_csv,
                str(flags),
                "none" if inp.get("cbcr_revenue_eur_cents") is None else str(inp["cbcr_revenue_eur_cents"]),
                "none" if inp.get("cbcr_profit_before_tax_eur_cents") is None else str(inp["cbcr_profit_before_tax_eur_cents"]),
                "none" if inp.get("cbcr_profit_before_tax_hkd_cents") is None else str(inp["cbcr_profit_before_tax_hkd_cents"]),
                "none" if inp.get("cbcr_simplified_covered_taxes_hkd_cents") is None else str(inp["cbcr_simplified_covered_taxes_hkd_cents"]),
                str(inp["net_globe_income_hkd_cents"]),
                str(inp["adjusted_covered_taxes_hkd_cents"]),
                str(inp.get("eligible_payroll_hkd_cents", 0)),
                str(inp.get("eligible_tangible_assets_hkd_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("hkmtt-pillar2", vec["id"]))

    # 25. pwif -> hk_pwif_insolvency_eval
    for vec in _load_suite_vectors("cap380_pwif_exgratia"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "pwif",
                inp["last_day_of_service"],
                inp.get("termination_date") or "none",
                inp["application_date"],
                str(inp["one_month_wages_cents"]),
                str(inp.get("arrears_within_4m_prior_last_day_cents", 0)),
                str(inp.get("arrears_older_than_4m_cents", 0)),
                str(inp.get("wilon_owed_cents", 0)),
                inp.get("termination_entitlement_type", "none"),
                str(inp.get("termination_entitlement_owed_cents", 0)),
                str(inp.get("eligible_untaken_annual_leave_cents", 0)),
                str(inp.get("untaken_statutory_holidays_within_4m_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("pwif", vec["id"]))

    # 26. mortgage-ltv -> hk_mortgage_ltv_dsr_eval
    for vec in _load_suite_vectors("hkma_mortgage_ltv_dsr"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        flags = (
            (1 if inp["is_self_occupied"] else 0)
            | (2 if inp.get("is_mip_requested", False) else 0)
            | (4 if inp.get("is_first_time_hk_owner", False) else 0)
            | (8 if inp.get("has_regular_salaried_income", False) else 0)
        )
        ln = lean(
            [
                "mortgage-ltv",
                inp["application_date"],
                inp["property_type"],
                inp.get("assessment_basis", "income_dsr"),
                str(flags),
                str(inp["property_value_cents"]),
                str(inp["requested_loan_cents"]),
                str(inp.get("requested_tenor_months", 360)),
                str(inp.get("existing_or_guaranteed_mortgages_count", 0)),
                str(inp.get("gross_monthly_income_cents", 0)),
                str(inp.get("new_mortgage_monthly_payment_cents", 0)),
                str(inp.get("other_monthly_debt_service_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("mortgage-ltv", vec["id"]))

    # 27. new-cies -> hk_new_cies_eval
    for vec in _load_suite_vectors("new_cies_2026"):
        inp = vec["input"]
        py = execute_tool(vec["tool"], inp)
        ln = lean(
            [
                "new-cies",
                inp["application_date"],
                inp.get("holding_mode", "personal"),
                "1" if inp.get("fihv_wholly_owned_by_applicant", True) else "0",
                str(inp["own_net_assets_cents"]),
                str(inp.get("family_joint_personal_share_net_assets_cents", 0)),
                str(inp["net_assets_holding_months"]),
                str(inp["permissible_financial_assets_excl_cies_portfolio_cents"]),
                str(inp["cies_portfolio_cents"]),
                str(inp.get("residential_property_price_cents", 0)),
                str(inp.get("residential_mortgage_debt_cents", 0)),
                str(inp.get("non_residential_net_equity_cents", 0)),
                str(inp.get("fihv_incorporation_months", 0)),
                str(inp.get("fihv_hk_full_time_employees", 0)),
                str(inp.get("fihv_annual_hk_opex_cents", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("new-cies", vec["id"]))

    # 28. cap615-amlo -> hk_cap615_amlo_eval (plugin CLI command)
    for vec in _load_suite_vectors("cap615_amlo_cdd_gates"):
        inp = vec["input"]
        if inp.get("regulatory_overlay", "enacted_only") != "enacted_only":
            continue
        py = execute_tool(vec["tool"], inp)
        holders = inp.get("equity_holders_bps") or []
        pep_high_raw = inp.get("pep_residual_risk_high")
        pep_high_cli = "none" if pep_high_raw is None else ("1" if pep_high_raw else "0")
        tx_kind = inp.get("transaction_kind", "account_relationship")
        is_occ = inp.get("is_occasional_transaction", tx_kind == "standard_occasional")
        ln = lean(
            [
                "cap615-amlo",
                inp["assessment_date"],
                inp.get("institution_type", "hkma_ai"),
                inp.get("customer_type", "individual"),
                ",".join(str(x) for x in holders) if holders else "none",
                str(inp.get("controlling_natural_person_count", 0)),
                "1" if inp.get("beneficial_owners_verified", False) else "0",
                "1" if inp.get("has_senior_managing_official_verified", False) else "0",
                inp.get("pep_category", "none"),
                pep_high_cli,
                inp.get("onboarding_channel", "in_person"),
                tx_kind,
                str(inp.get("transaction_amount_cents", 0)),
                "1" if is_occ else "0",
                inp.get("va_service_activity", "none"),
                str(inp.get("authority_written_retention_years", 0)),
            ]
        )
        _assert_common_fields(py, ln, ("cap615-amlo", vec["id"]))


def test_meta_tools_claim_audit_scenario_compare_and_demand_index_via_execute_tool(lean: Any) -> None:
    from hk_rules_mcp import mcp_server
    from hk_rules_mcp.rules import demand_index

    # 29. claim-audit -> hk_rules_audit_draft
    audit_py = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "stamp_4m",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 400_000_000,
                        "execution_date": "2026-03-01",
                    },
                    "asserted_field": "duty_cents",
                    "claimed_value": 10_000,
                }
            ]
        },
    )
    actual_duty = audit_py["findings"][0]["actual_value"]
    audit_ln = lean(
        [
            "claim-audit",
            f"stamp_4m|1|int|10000|int|{actual_duty}|0|1|tier3_lean4_proved",
        ]
    )
    _assert_same(
        audit_py,
        audit_ln,
        ("ok", "rule_id", "verification_tier", "claims_checked", "passed_count", "failed_count", "total_abs_drift_cents"),
        "claim-audit",
    )

    # 30. scenario-compare -> hk_rules_compare
    cmp_py = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {
                    "label": "pre_2026",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 11_000_000_000,
                        "execution_date": "2026-02-25",
                    },
                },
                {
                    "label": "post_2026",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 11_000_000_000,
                        "execution_date": "2026-02-26",
                    },
                },
            ]
        },
    )
    d_pre = cmp_py["scenarios"][0]["receipt"]["duty_cents"]
    d_post = cmp_py["scenarios"][1]["receipt"]["duty_cents"]
    cmp_ln = lean(
        [
            "scenario-compare",
            "tier3_lean4_proved,tier3_lean4_proved",
            f"duty_cents=pre_2026:{d_pre},post_2026:{d_post}",
        ]
    )
    assert cmp_py["verification_tier"] == cmp_ln["verification_tier"] == TIER3
    assert cmp_py["comparison_summary"]["duty_cents"] == cmp_ln["comparison_summary"]["duty_cents"]

    # 31. demand-index -> hk_rules_demand_index
    roadmap_modules = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))["modules"]
    records = []
    for mod in roadmap_modules:
        raw_slugs = mod.get("candidate_slugs")
        slugs = raw_slugs if isinstance(raw_slugs, list) else demand_index.CANDIDATE_SLUGS_BY_CHAPTER.get(mod["id"], ())
        records.append(
            f"{mod['id']}|{mod.get('pillar', '')}|{mod.get('cap', '')}|{mod.get('title_en', '')}"
            f"|{mod.get('status', 'unclaimed')}|{','.join(slugs) or 'none'}"
        )
    telem = mcp_server.TELEMETRY.summary()
    live_map = telem.get("calls_by_tool", {})
    unk_map = mcp_server.TELEMETRY.unknown_tool_counts_snapshot()
    dem_py = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 5, "include_live": False})
    dem_ln = lean(
        [
            "demand-index",
            "all",
            "5",
            "0",
            str(int(telem.get("total_calls", 0))),
            str(int(telem.get("stale_weight_warnings_fired", 0))),
            str(int(telem.get("unmapped_unknown_calls", 0))),
            ",".join(f"{k}:{v}" for k, v in live_map.items()) if live_map else "none",
            ",".join(f"{k}:{v}" for k, v in unk_map.items()) if unk_map else "none",
            "\n".join(records),
            ",".join(sorted(mcp_server.KNOWN_TOOL_NAMES)),
        ]
    )
    assert dem_py["verification_tier"] == dem_ln["verification_tier"] == TIER3
    assert dem_py["roadmap_demand_ranking"] == dem_ln["roadmap_demand_ranking"]

    # 32. version utility subcommand smoke parity
    ver_ln = lean(["version"])
    assert ver_ln == {"name": "hk-rules-mcp", "version": "0.1.0", "lean": "4.36.0"}
