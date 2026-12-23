"""Issue #143: Form NAR1 due dates and late-fee tiers, checked without using the engine's own logic.

Expected due dates come from a direct reading of Cap. 1 s.71(1) over the pinned 1823 holidays, and expected
fees from the tiers pinned in `facts/cap622_nar1_fees.json`. The comparison with Lean is in
`tests/test_lean_parity.py` and `tests/suites/test_lean_parity_tool_level.py`; worked regressions are in
`tests/suites/test_cap622_nar1_deadline.py`.
"""

from __future__ import annotations

import calendar
import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DAY = dt.timedelta(days=1)
HOLIDAYS = {
    dt.date.fromisoformat(row["date"])
    for row in json.loads((REPO_ROOT / "facts" / "hk_public_holidays.json").read_text(encoding="utf-8"))["holidays"]
}
FEES = json.loads((REPO_ROOT / "facts" / "cap622_nar1_fees.json").read_text(encoding="utf-8"))
FEE_TIERS = {
    "private": [row["fee_hkd"] * 100 for row in FEES["private_and_guarantee_tiers_hkd"]],
    "guarantee": [row["fee_hkd"] * 100 for row in FEES["private_and_guarantee_tiers_hkd"]],
    "public": [row["fee_hkd"] * 100 for row in FEES["public_company_tiers_hkd"]],
}
# Every return date whose day 42 falls in the pinned holiday years, with room to roll forward.
RETURN_DATES = [dt.date(2024, 11, 20) + n * DAY for n in range(3 * 365)]


def _nar1(returned: dt.date, delivered: dt.date, category: str = "private", weather: tuple[str, ...] = ()) -> dict[str, Any]:
    return execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_nar1",
            "anchor_date": returned.isoformat(),
            "submission_date": delivered.isoformat(),
            "company_category": category,
            "severe_weather_dates": list(weather),
        },
    )


def _first_eligible(start: dt.date, weather: frozenset[dt.date] = frozenset()) -> dt.date:
    """Cap. 1 s.71(1)(b): the next day that is not a Sunday, public holiday or severe-weather day."""
    return next(
        day
        for day in (start + n * DAY for n in range(91))
        if day.isoweekday() != 7 and day not in HOLIDAYS and day not in weather
    )


def _months_after(start: dt.date, months: int) -> dt.date:
    year, month0 = divmod(start.year * 12 + start.month - 1 + months, 12)
    return dt.date(year, month0 + 1, min(start.day, calendar.monthrange(year, month0 + 1)[1]))


@pytest.mark.parametrize(
    ("incorporated", "due"),
    (
        ("05-02", {2025: "2025-06-13", 2026: "2026-06-13", 2027: "2027-06-13"}),
        ("11-13", {2025: "2025-12-25", 2026: "2026-12-25", 2027: "2027-12-25"}),
        ("12-31", {2025: "2026-02-11", 2026: "2027-02-11", 2027: "2028-02-11"}),
        ("01-20", {2025: "2025-03-03", 2026: "2026-03-03", 2027: "2027-03-03"}),
    ),
)
def test_day_42_matches_the_companies_registry_calculator(incorporated: str, due: dict[int, str]) -> None:
    """Results of https://www.cr.gov.hk/en/compliance/annual-return/calculator.htm, read on 2026-12-19.

    The calculator shows day 42 itself and describes the Sunday / holiday / weather extension in words.
    """
    for year, expected in due.items():
        returned = dt.date.fromisoformat(f"{year}-{incorporated}")
        assert _nar1(returned, returned)["raw_42d_due_date"] == expected


def test_due_date_for_every_return_date_in_the_pinned_holiday_years() -> None:
    saturdays = rolled = 0
    for returned in RETURN_DATES:
        day42 = returned + 42 * DAY
        due = _first_eligible(day42)
        on_time, late = _nar1(returned, due), _nar1(returned, due + DAY)
        assert on_time["holiday_coverage_complete"] is True
        assert on_time["verification_tier"] == "tier3_lean4_proved"
        assert on_time["raw_42d_due_date"] == day42.isoformat()
        assert on_time["effective_on_time_due_date"] == due.isoformat(), returned
        assert (on_time["is_on_time"], on_time["fee_cents"]) == (True, 10_500), returned
        assert (late["is_on_time"], late["fee_cents"]) == (False, 87_000), returned
        # The trace names each day that was rolled over, in order.
        assert [line[:10] for line in on_time["rollover_trace"] if line.endswith("rolled forward")] == [
            (day42 + n * DAY).isoformat() for n in range((due - day42).days)
        ]
        rolled += due != day42
        if day42.isoweekday() == 6 and day42 not in HOLIDAYS:
            saturdays += 1
            assert due == day42
            assert _nar1(returned, day42 + 2 * DAY)["fee_cents"] == 87_000
    assert saturdays > 130 and rolled > 180


@pytest.mark.parametrize("category", sorted(FEE_TIERS))
def test_fee_tier_changes_the_day_after_each_limit(category: str) -> None:
    fees = FEE_TIERS[category]
    # Month ends exercise the shorter-month limits, e.g. 30 November + 3 months = 28 February.
    month_ends = [d for d in RETURN_DATES if (d + DAY).day == 1]
    for returned in [*RETURN_DATES[::11], *month_ends]:
        limits = [_first_eligible(returned + 42 * DAY), *(_months_after(returned, m) for m in (3, 6, 9))]
        for tier, limit in enumerate(limits):
            for delivered, expected in ((limit, tier), (limit + DAY, tier + 1)):
                res = _nar1(returned, delivered, category)
                assert (res["delay_band_index"], res["fee_cents"]) == (expected, fees[expected]), (returned, delivered)


def test_severe_weather_on_and_after_day_42_rolls_forward() -> None:
    for returned in RETURN_DATES[::9]:
        day42 = returned + 42 * DAY
        for length in (1, 2, 5):
            closed = [day42 + n * DAY for n in range(length)]
            due = _first_eligible(day42, frozenset(closed))
            # Order and duplicates in the request do not matter.
            weather = tuple(d.isoformat() for d in (*reversed(closed), closed[0]))
            assert _nar1(returned, due, weather=weather)["is_on_time"] is True
            res = _nar1(returned, due + DAY, weather=weather)
            assert res["effective_on_time_due_date"] == due.isoformat(), (returned, length)
            assert res["is_on_time"] is False
