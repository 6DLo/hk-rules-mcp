"""Issue #107: 468 week_end_date validation and prior-week 68-hour lookback."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402


def _recs(pairs: list[tuple[str, int]]) -> list[dict]:
    return [{"week_end_date": d, "hours_tenths": t} for d, t in pairs]


def _eval(pairs: list[tuple[str, int]], prior: int = 0, prior_hours: list[int] | None = None) -> dict:
    args: dict = {"mode": "continuous_468", "weekly_records": _recs(pairs), "prior_employment_weeks": prior}
    if prior_hours is not None:
        args["prior_week_hours_tenths"] = prior_hours
    return execute_tool("hk_employment_eval", args)


@pytest.mark.parametrize(
    ("pairs", "message"),
    (
        ([("2026-02-01", 200)], "must be a Saturday"),  # Sunday
        ([("2026-01-31", 200), ("2026-01-31", 200)], "exactly 7 days after"),  # duplicate
        ([("2026-02-07", 200), ("2026-01-31", 200)], "exactly 7 days after"),  # out of order
        ([("2026-01-31", 200), ("2026-02-14", 200)], "exactly 7 days after"),  # gap
        # Issue #107 repro: four 20h weeks months apart previously returned is_continuous_contract=true
        ([("2026-02-07", 200), ("2026-05-02", 200), ("2026-09-05", 200), ("2026-12-12", 200)], "exactly 7 days after"),
    ),
)
def test_week_end_dates_must_be_consecutive_saturdays(pairs: list[tuple[str, int]], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _eval(pairs)


def test_issue_107_repro_prior_weeks_without_hours_is_undetermined() -> None:
    # Employed 52 weeks already; first record under 17h needs the 3 preceding weeks' hours.
    res = _eval([("2026-01-31", 100), ("2026-02-07", 200), ("2026-02-14", 200), ("2026-02-21", 200)], prior=52)
    assert res["week_verdicts"] == [False, True, True, True]
    assert res["undetermined_week_indices"] == [0]
    assert res["evaluation_status"] == "undetermined"
    assert res["is_continuous_contract"] is False
    assert "prior_week_hours_tenths" in res["undetermined_warning"]


@pytest.mark.parametrize(("prior_hours", "expected"), (([200, 200, 180], True), ([200, 200, 170], False)))
def test_prior_week_hours_resolve_the_68h_window(prior_hours: list[int], expected: bool) -> None:
    res = _eval(
        [("2026-01-31", 100), ("2026-02-07", 200), ("2026-02-14", 200), ("2026-02-21", 200)],
        prior=52,
        prior_hours=prior_hours,
    )
    assert res["week_verdicts"][0] is expected
    assert res["is_continuous_contract"] is expected
    assert res["evaluation_status"] == "determined"
    assert res["undetermined_week_indices"] == []
    assert "undetermined_warning" not in res


def test_undetermined_weeks_that_cannot_change_the_outcome_are_determined() -> None:
    # Weeks 1-4 already qualify, so the undetermined first week cannot change the verdict.
    res = _eval(
        [("2026-01-31", 100), ("2026-02-07", 200), ("2026-02-14", 200), ("2026-02-21", 200), ("2026-02-28", 200)],
        prior=52,
    )
    assert res["undetermined_week_indices"] == [0]
    assert res["is_continuous_contract"] is True
    assert res["evaluation_status"] == "determined"


def test_note1_new_hire_exclusion_is_unchanged() -> None:
    res = _eval([("2026-01-31", 100), ("2026-02-07", 100), ("2026-02-14", 500), ("2026-02-21", 200)], prior=0)
    assert res["week_verdicts"] == [False, False, True, True]
    assert res["is_continuous_contract"] is False
    assert res["evaluation_status"] == "determined"


def test_prior_week_hours_validation() -> None:
    pairs = [("2026-01-31", 100)]
    with pytest.raises(ValueError, match="at most 3"):
        _eval(pairs, prior=52, prior_hours=[1, 2, 3, 4])
    with pytest.raises(ValueError, match="more weeks than prior_employment_weeks"):
        engine.eval_emp468(_recs(pairs), 1, [100, 100])
    with pytest.raises(ValueError, match="0..1680"):
        _eval(pairs, prior=52, prior_hours=[2000])
