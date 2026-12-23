"""Issue #112: `hk_stamp_duty_eval` fails closed for instruments executed before 2025-02-26."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402

CUTOFF_KINDS = ("residential", "non_residential", "stock", "lease")


def _stamp(kind: str, cents: int, date: str, extra: int = 0) -> dict:
    return execute_tool(
        "hk_stamp_duty_eval",
        {
            "instrument_type": kind,
            "consideration_cents": cents,
            "execution_date": date,
            "secondary_cents_or_band": extra,
        },
    )


@pytest.mark.parametrize("kind", CUTOFF_KINDS)
@pytest.mark.parametrize("date", ("2022-06-01", "2024-06-01", "2025-02-25"))
def test_pre_cutoff_dates_are_rejected(kind: str, date: str) -> None:
    with pytest.raises(ValueError, match="on or after 2025-02-26") as exc_info:
        _stamp(kind, 350_000_000, date, 2)
    assert date in str(exc_info.value)


@pytest.mark.parametrize("kind", CUTOFF_KINDS)
def test_cutoff_day_itself_is_accepted(kind: str) -> None:
    res = _stamp(kind, 350_000_000, "2025-02-26", 2)
    assert res["ok"] is True
    assert res["effective_date_used"] == "2025-02-26"


def test_issue_112_repro_no_longer_returns_hk100() -> None:
    # Previously returned HK$100 (2025-02-26 HK$4M band) instead of the HK$50,100 in force on 2024-06-01.
    with pytest.raises(ValueError):
        _stamp("residential", 350_000_000, "2024-06-01")
    with pytest.raises(ValueError):
        _stamp("residential", 500_000_000, "2022-06-01")


@pytest.mark.parametrize(
    ("date", "post_2026"),
    (("2025-02-26", False), ("2026-02-25", False), ("2026-02-26", True), ("2026-12-13", True)),
)
def test_residential_regime_boundaries(date: str, post_2026: bool) -> None:
    for cents in (350_000_000, 400_000_000, 400_000_001, 2_000_000_000, 11_000_000_000):
        res = _stamp("residential", cents, date)
        expected = engine.eval_scale2_post2026(cents) if post_2026 else engine.eval_scale3_post2026(cents)
        assert res["duty_cents"] == expected, (date, cents)
    # HK$3.5M sits inside the HK$100 band from 2025-02-26 onward.
    assert _stamp("residential", 350_000_000, date)["duty_cents"] == 10_000


def test_scale1_part2_historical_schedule_still_accepts_old_dates() -> None:
    res = _stamp("scale1_part2", 200_000_000, "2019-06-01")
    assert res["ok"] is True
    assert res["rule_id"] == "cap117.avd.scale1_part2"
    assert "stale_weight_warning" not in res


def test_rest_and_mcp_surface_the_rejection() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            json={"instrument_type": "residential", "consideration_cents": 350_000_000, "execution_date": "2024-06-01"},
        )
        assert rest.status_code == 422
        assert "2025-02-26" in rest.text

        mcp = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {
                    "name": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 350_000_000,
                        "execution_date": "2024-06-01",
                    },
                },
            },
        )
        assert mcp.status_code == 200
        body = mcp.json()
        assert "2025-02-26" in str(body)
        assert "duty_cents" not in str(body.get("result", {}).get("structuredContent", {}))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
