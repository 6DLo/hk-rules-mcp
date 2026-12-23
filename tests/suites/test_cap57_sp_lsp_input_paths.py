"""`hk_severance_lsp_eval`: a commencement date and the equivalent years + days give the same amount.

Incomplete service years are pro-rated by the length of that service year (365 or 366 days). The
years + days input used to pick 366 only when the remaining days themselves contained 29 February.
"""

from __future__ import annotations

import datetime as dt
import random
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

TRANSITION = dt.date(2025, 5, 1)
WAGE_CENTS = 2_250_000


def _by_date(start: dt.date, term: dt.date, payment_type: str = "sp") -> dict:
    return _eval(start, term, {"commencement_date": start.isoformat()}, payment_type=payment_type)


def _by_years_and_days(start: dt.date, term: dt.date, payment_type: str = "sp") -> dict:
    ref = _by_date(start, term, payment_type=payment_type)
    keys = ("pre_transition_years", "pre_transition_days", "post_transition_years", "post_transition_days")
    return _eval(start, term, {k: ref[k] for k in keys}, payment_type=payment_type)


def _eval(start: dt.date, term: dt.date, service: dict, payment_type: str = "sp") -> dict:
    args = {
        "payment_type": payment_type,
        "termination_date": term.isoformat(),
        "termination_monthly_wage_cents": WAGE_CENTS,
        **service,
    }
    if start < TRANSITION <= term:
        args["pre_transition_monthly_wage_cents"] = WAGE_CENTS
    return execute_tool("hk_severance_lsp_eval", args)


def test_leap_service_year_with_remaining_days_before_29_february() -> None:
    # 2 years + 191 days; the incomplete service year 2019-06-09..2020-06-08 has 366 days.
    # HK$15,000 x (2 + 191/366) = HK$37,827.87
    start, term = dt.date(2017, 6, 9), dt.date(2019, 12, 16)
    for res in (_by_date(start, term), _by_years_and_days(start, term)):
        assert (res["pre_transition_years"], res["pre_transition_days"]) == (2, 191)
        assert res["total_sp_lsp_cents"] == 3_782_787


@pytest.mark.parametrize(
    ("end_exclusive", "days", "denom"),
    [
        (dt.date(2019, 12, 17), 0, 365),
        (dt.date(2019, 12, 17), 191, 366),
        (dt.date(2020, 3, 2), 267, 366),
        (dt.date(2021, 3, 2), 266, 365),
        (dt.date(2021, 2, 28), 365, 365),  # starts on 29 Feb 2020; its anniversary is 28 Feb 2021
    ],
)
def test_incomplete_year_denominator(end_exclusive: dt.date, days: int, denom: int) -> None:
    assert engine._incomplete_year_denom(end_exclusive, days) == denom


def test_both_input_paths_agree() -> None:
    rng = random.Random(57)
    checked = 0
    while checked < 3_000:
        start = dt.date(2010, 1, 1) + dt.timedelta(days=rng.randrange(365 * 18))
        term = start + dt.timedelta(days=rng.randrange(365 * 12))
        if (start.month, start.day) == (2, 29):
            continue  # years + days cannot say that the employment started on 29 February
        by_date, by_days = _by_date(start, term), _by_years_and_days(start, term)
        for key in ("pre_transition_cents", "post_transition_cents", "total_sp_lsp_cents", "qualifying_service_met"):
            assert by_date[key] == by_days[key], (start, term, key)
        checked += 1


@pytest.mark.parametrize(
    ("payment_type", "start", "term", "expected"),
    [
        ("lsp", dt.date(2022, 5, 2), dt.date(2027, 5, 1), True),
        ("lsp", dt.date(2023, 2, 28), dt.date(2028, 2, 27), True),
        ("lsp", dt.date(2022, 5, 2), dt.date(2027, 4, 30), False),
        ("lsp", dt.date(2023, 3, 1), dt.date(2028, 2, 28), False),
        ("lsp", dt.date(2023, 3, 1), dt.date(2028, 2, 29), True),
        ("lsp", dt.date(2023, 5, 1), dt.date(2028, 4, 29), False),
        ("sp", dt.date(2024, 5, 2), dt.date(2026, 5, 1), True),
        ("sp", dt.date(2024, 5, 2), dt.date(2026, 4, 30), False),
    ],
)
def test_straddling_qualifying_service_anniversaries(
    payment_type: str, start: dt.date, term: dt.date, expected: bool
) -> None:
    by_date = _by_date(start, term, payment_type=payment_type)
    by_days = _by_years_and_days(start, term, payment_type=payment_type)
    assert by_date["qualifying_service_met"] is expected
    assert by_days["qualifying_service_met"] is expected
    assert by_date["total_sp_lsp_cents"] == by_days["total_sp_lsp_cents"]


def test_straddling_lsp_anniversary_window_agrees() -> None:
    start = dt.date(2022, 5, 1)
    end = dt.date(2023, 6, 1)
    while start <= end:
        if (start.month, start.day) != (2, 29):
            exact_term = engine._anniversary_date(start, 5) - dt.timedelta(days=1)
            for offset in (-1, 0):
                term = exact_term + dt.timedelta(days=offset)
                by_date = _by_date(start, term, payment_type="lsp")
                by_days = _by_years_and_days(start, term, payment_type="lsp")
                for key in (
                    "qualifying_service_met",
                    "pre_transition_cents",
                    "post_transition_cents",
                    "total_sp_lsp_cents",
                ):
                    assert by_date[key] == by_days[key], (start, term, offset, key)
        start += dt.timedelta(days=1)
