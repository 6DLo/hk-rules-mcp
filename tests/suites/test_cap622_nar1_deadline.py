"""Form NAR1 delivery bands in `hk_deadline_penalty_eval` (Cap. 622 s.662 / Cap. 622K, issue #143).

Python-side regression and boundary sweeps for the `cap622_nar1` calendar branch:

- maintainer decision on #143: the 3 / 6 / 9-month cutoffs are plain calendar months and are NOT rolled over
  Sundays, gazetted holidays or severe-weather days, so return date 2026-09-25 delivered on Monday 2026-12-28
  stays at HK$1,740 (band 2) although the 3-month cutoff, 2026-12-25, is Christmas Day;
- `threshold - 1 / threshold / threshold + 1` sweeps around day 42 and each month cutoff (month-end clamped);
- on time iff band 0, and band and fee monotone in the delivery date for every company category.

The same facts are proved in Lean in `HKRules/Rules/Cap622/Nar1Deadline.lean`:
`nar1_2026_09_25_month3_cutoff_not_rolled_example`, `nar1_band_cutoff_boundaries_2026_08_31_example`,
`nar1_month_cutoffs_not_rolled`, `nar1_late_band_independent_of_holidays_and_weather`,
`nar1_on_time_iff_band_zero` and `nar1_band_monotone_in_submission` / `nar1_fee_monotone_in_submission`.
These tests do not pin `verification_tier`.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import add_months_approx_calendar, execute_tool, load_holidays

FEES_CENTS: dict[str, list[int]] = {
    "private": [10_500, 87_000, 174_000, 261_000, 348_000],
    "guarantee": [10_500, 87_000, 174_000, 261_000, 348_000],
    "public": [14_000, 120_000, 240_000, 360_000, 480_000],
}


def _nar1(anchor: str, submission: str, category: str = "private", weather: list[str] | None = None) -> dict[str, Any]:
    args: dict[str, Any] = {
        "regime": "cap622_nar1",
        "anchor_date": anchor,
        "submission_date": submission,
        "company_category": category,
    }
    if weather is not None:
        args["severe_weather_dates"] = weather
    return execute_tool("hk_deadline_penalty_eval", args)


@pytest.mark.parametrize("category", ("private", "guarantee", "public"))
def test_nar1_2026_09_25_delivered_2026_12_28_stays_in_band_2(category: str) -> None:
    holidays = load_holidays()
    # Precondition: the 3-month cutoff 2026-12-25 and the next day are gazetted holidays, and 2026-12-27 is a
    # Sunday, so rolling the cutoff would move it to Monday 2026-12-28.
    assert "2026-12-25" in holidays and "2026-12-26" in holidays
    assert dt.date(2026, 12, 27).weekday() == 6

    res = _nar1("2026-09-25", "2026-12-28", category)
    assert res["raw_42d_due_date"] == "2026-11-06"
    assert res["effective_on_time_due_date"] == "2026-11-06"
    assert res["is_on_time"] is False
    assert res["delay_band_index"] == 2
    assert res["fee_cents"] == FEES_CENTS[category][2]
    if category != "public":
        assert res["fee_cents"] == 174_000
        assert res["fee_hkd"] == "HK$1740"

    # Delivery on the (unrolled) cutoff day itself is still band 1.
    on_cutoff = _nar1("2026-09-25", "2026-12-25", category)
    assert on_cutoff["delay_band_index"] == 1
    assert on_cutoff["fee_cents"] == FEES_CENTS[category][1]


@pytest.mark.parametrize("weather", ([], ["2026-12-28"], ["2026-12-24", "2026-12-28", "2026-12-29"]))
def test_nar1_late_band_ignores_severe_weather(weather: list[str]) -> None:
    # A late delivery's band depends only on the return date and the delivery date
    # (Lean: nar1_late_band_independent_of_holidays_and_weather).
    res = _nar1("2026-09-25", "2026-12-28", "private", weather)
    assert res["is_on_time"] is False
    assert res["delay_band_index"] == 2
    assert res["fee_cents"] == 174_000


def test_nar1_severe_weather_moves_day_42_but_not_the_3_month_cutoff() -> None:
    # Return date 2026-03-10: day 42 is Tuesday 2026-04-21, the 3-month cutoff is Wednesday 2026-06-10.
    plain = _nar1("2026-03-10", "2026-04-22")
    assert plain["raw_42d_due_date"] == "2026-04-21"
    assert plain["effective_on_time_due_date"] == "2026-04-21"
    assert plain["delay_band_index"] == 1

    rolled = _nar1("2026-03-10", "2026-04-22", weather=["2026-04-21"])
    assert rolled["effective_on_time_due_date"] == "2026-04-22"
    assert rolled["is_on_time"] is True
    assert rolled["delay_band_index"] == 0

    for submission, band in (("2026-06-09", 1), ("2026-06-10", 1), ("2026-06-11", 2)):
        res = _nar1("2026-03-10", submission, weather=["2026-06-10"])
        assert res["delay_band_index"] == band, submission


BOUNDARY_SWEEP_2026_08_31: tuple[tuple[str, int], ...] = (
    # day 42 = Monday 2026-10-12
    ("2026-10-11", 0),
    ("2026-10-12", 0),
    ("2026-10-13", 1),
    # 3 months = 2026-11-30 (clamped from 31)
    ("2026-11-29", 1),
    ("2026-11-30", 1),
    ("2026-12-01", 2),
    # 6 months = Sunday 2027-02-28 (clamped from 31, not rolled to Monday)
    ("2027-02-27", 2),
    ("2027-02-28", 2),
    ("2027-03-01", 3),
    # 9 months = 2027-05-31
    ("2027-05-30", 3),
    ("2027-05-31", 3),
    ("2027-06-01", 4),
)


@pytest.mark.parametrize("category", ("private", "guarantee", "public"))
def test_nar1_band_cutoff_boundaries_2026_08_31(category: str) -> None:
    # Mirrors the Lean example nar1_band_cutoff_boundaries_2026_08_31_example (private company).
    for submission, band in BOUNDARY_SWEEP_2026_08_31:
        res = _nar1("2026-08-31", submission, category)
        assert res["effective_on_time_due_date"] == "2026-10-12"
        assert res["delay_band_index"] == band, submission
        assert res["fee_cents"] == FEES_CENTS[category][band], submission
        assert res["is_on_time"] is (band == 0), submission


@pytest.mark.parametrize(
    ("anchor", "effective_due", "sweep"),
    (
        # Saturday trap: day 42 is Saturday 2026-06-13 (not a holiday) and does not extend.
        ("2026-05-02", "2026-06-13", (("2026-06-12", 0), ("2026-06-13", 0), ("2026-06-14", 1), ("2026-06-15", 1))),
        # Christmas 2026: day 42 rolls from Friday 2026-12-25 over the 26th (holiday) and the 27th (Sunday).
        ("2026-11-13", "2026-12-28", (("2026-12-25", 0), ("2026-12-27", 0), ("2026-12-28", 0), ("2026-12-29", 1))),
    ),
)
def test_nar1_day_42_boundaries(anchor: str, effective_due: str, sweep: tuple[tuple[str, int], ...]) -> None:
    for submission, band in sweep:
        res = _nar1(anchor, submission)
        assert res["effective_on_time_due_date"] == effective_due
        assert res["delay_band_index"] == band, submission
        assert res["is_on_time"] is (band == 0), submission


@pytest.mark.parametrize("category", ("private", "guarantee", "public"))
@pytest.mark.parametrize(
    "anchor", ("2025-11-30", "2026-01-31", "2026-05-02", "2026-08-31", "2026-09-25", "2026-11-13", "2027-02-28")
)
def test_nar1_band_and_fee_monotone_in_delivery_date(anchor: str, category: str) -> None:
    anchor_date = dt.date.fromisoformat(anchor)
    cutoffs = [add_months_approx_calendar(anchor_date, m) for m in (3, 6, 9)]
    prev_band, prev_fee = 0, 0
    for offset in range(0, 301):
        submission = anchor_date + dt.timedelta(days=offset)
        res = _nar1(anchor, submission.isoformat(), category)
        band, fee = res["delay_band_index"], res["fee_cents"]
        assert 0 <= band <= 4
        assert fee == FEES_CENTS[category][band]
        # On time iff band 0 (Lean: nar1_on_time_iff_band_zero).
        assert res["is_on_time"] is (band == 0)
        assert res["is_on_time"] is (submission <= dt.date.fromisoformat(res["effective_on_time_due_date"]))
        # Once late, the band comes from the unrolled calendar-month cutoffs (Lean: nar1_month_cutoffs_not_rolled).
        if not res["is_on_time"]:
            expected = 1 + sum(1 for c in cutoffs if submission > c)
            assert band == expected, submission
        # Monotone in the delivery date (Lean: nar1_band_monotone_in_submission, nar1_fee_monotone_in_submission).
        assert band >= prev_band and fee >= prev_fee, submission
        prev_band, prev_fee = band, fee
    assert prev_band == 4


@pytest.mark.parametrize("category", ("private", "guarantee", "public"))
def test_nar1_cannot_be_delivered_before_the_return_date(category: str) -> None:
    # https://www.cr.gov.hk/en/forms/filing.htm: a return is not accepted before its made-up date.
    for submission in ("2026-05-01", "2025-05-02", "1900-01-01"):
        with pytest.raises(ValueError, match="before the return date"):
            _nar1("2026-05-02", submission, category)
    for submission in ("2026-05-02", "2026-05-03"):
        assert _nar1("2026-05-02", submission, category)["delay_band_index"] == 0
    # The check is about the made-up date of a return. It does not apply to stamping.
    stamping = {"regime": "cap117_stamping_30d", "anchor_date": "2026-05-02", "submission_date": "2026-05-01"}
    assert execute_tool("hk_deadline_penalty_eval", stamping)["is_on_time"] is True


@pytest.mark.parametrize(
    ("regime", "due", "late"),
    [("cap622_nar1", "2026-06-13", "2026-06-15"), ("cap117_stamping_30d", "2026-06-01", "2026-06-02")],
)
def test_late_result_says_that_weather_was_not_checked(regime: str, due: str, late: str) -> None:
    base = {"regime": regime, "anchor_date": "2026-05-02"}
    res = execute_tool("hk_deadline_penalty_eval", {**base, "submission_date": late})
    assert res["is_on_time"] is False and due in res["severe_weather_note"]
    # The figures and tier are those for the inputs given. The caller can confirm there was no warning.
    checked = execute_tool("hk_deadline_penalty_eval", {**base, "submission_date": late, "severe_weather_dates": []})
    assert res == {**checked, "severe_weather_note": res["severe_weather_note"]}
    # A warning on the due date makes the same delivery on time (Cap. 1 s.71(1)(b)).
    warned = execute_tool("hk_deadline_penalty_eval", {**base, "submission_date": late, "severe_weather_dates": [due]})
    assert warned["is_on_time"] is True and "severe_weather_note" not in warned
    # A warning cannot make an on-time delivery late, so there is nothing to add.
    assert "severe_weather_note" not in execute_tool("hk_deadline_penalty_eval", {**base, "submission_date": due})
