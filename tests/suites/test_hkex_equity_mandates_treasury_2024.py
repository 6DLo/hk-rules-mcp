"""Unit, boundary-sweep, clean-room, and HTTP 422 tests for HKEX MB LR 10.06/10.07/13.36 & 2024 Treasury Shares (#380)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_equity_mandates_treasury_2024 import (
    MAX_DAYS,
    MAX_MONTHS,
    MAX_PRICE_CENTS,
    MAX_SHARES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FACT_FILE = REPO_ROOT / "facts" / "hkex_equity_mandates_treasury_2024.json"
PIN_FILE = REPO_ROOT / "facts" / "pins" / "hkex_equity_mandates_treasury_2024.json"
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_equity_mandates_treasury_2024.json"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "action_date": "2025-06-01",
        "action_type": "repurchase",
        "issued_shares": 1_000_000,
        "treasury_shares": 0,
        "action_shares": 50_000,
        "prior_mandate_used_shares": 0,
        "price_cents": 1000,
        "five_day_avg_close_cents": 1000,
    }
    payload.update(overrides)
    return payload


def test_clean_room_pin_and_string_limits() -> None:
    pin = json.loads(PIN_FILE.read_text(encoding="utf-8"))
    assert pin["authority_class"] == "hk_regulator_nonstatutory"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://en-rules.hkex.com.hk/")
    raw = FACT_FILE.read_bytes()
    assert len(raw) <= 16_384
    assert pin["bytes"] == len(raw)
    data = json.loads(raw.decode("utf-8"))
    for k, v in data.items():
        if isinstance(v, str):
            assert len(v) <= 200, f"String field {k!r} exceeds 200 chars"


def test_all_vectors_match_python_evaluator() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 10
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == "hk_hkex_equity_mandates_eval"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key!r}: got {res[key]!r}, expected {expected!r}"


def test_effective_date_2024_06_11_routing_and_rejections() -> None:
    pre = execute_tool("hk_hkex_equity_mandates_eval", _base(action_date="2024-06-10"))
    assert pre["treasury_shares_regime_active"] is False
    assert pre["repurchase_treatment"] == "mandatory_cancellation"

    post = execute_tool("hk_hkex_equity_mandates_eval", _base(action_date="2024-06-11"))
    assert post["treasury_shares_regime_active"] is True
    assert post["repurchase_treatment"] == "treasury_or_cancel_permitted"

    # Pre-reform treasury_resale and positive treasury_shares must raise ValueError
    with pytest.raises(ValueError, match="treasury_resale"):
        execute_tool("hk_hkex_equity_mandates_eval", _base(action_date="2024-06-10", action_type="treasury_resale"))
    with pytest.raises(ValueError, match="treasury_shares"):
        execute_tool("hk_hkex_equity_mandates_eval", _base(action_date="2024-06-10", treasury_shares=1))


def test_mandate_caps_and_ex_treasury_base_sweeps() -> None:
    # 10% repurchase cap on 900,000 ex-treasury base = 90,000
    for act_shares, ok in ((89_999, True), (90_000, True), (90_001, False)):
        res = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(issued_shares=1_000_000, treasury_shares=100_000, action_shares=act_shares),
        )
        assert res["mandate_base_shares"] == 900_000
        assert res["mandate_limit_shares"] == 90_000
        assert res["within_mandate"] is ok
        assert res["is_compliant"] is ok

    # 20% general issue / treasury resale cap with prior usage
    for act_shares, ok in ((109_999, True), (110_000, True), (110_001, False)):
        res = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(
                action_type="general_issue",
                issued_shares=1_000_000,
                treasury_shares=200_000,
                prior_mandate_used_shares=50_000,
                action_shares=act_shares,
            ),
        )
        assert res["mandate_limit_shares"] == 160_000
        assert res["within_mandate"] is ok
        assert res["is_compliant"] is ok

    # Non-exact division rounding check: 10% of 109 = 10 shares
    res_floor = execute_tool("hk_hkex_equity_mandates_eval", _base(issued_shares=109, action_shares=10))
    res_over = execute_tool("hk_hkex_equity_mandates_eval", _base(issued_shares=109, action_shares=11))
    assert res_floor["mandate_limit_shares"] == 10 and res_floor["within_mandate"] is True
    assert res_over["within_mandate"] is False


def test_price_and_discount_strict_cross_multiplication_sweeps() -> None:
    # Repurchase < 105% of 1000 = 1050 (1049 ok, 1050 fail, 1051 fail)
    for price, ok in ((1049, True), (1050, False), (1051, False)):
        res = execute_tool("hk_hkex_equity_mandates_eval", _base(price_cents=price, five_day_avg_close_cents=1000))
        assert res["price_cap_ok"] is ok
        assert res["is_compliant"] is ok

    # Fractional 105% cliff: 105% of 101 = 106.05 -> 106 passes, 107 fails
    assert execute_tool("hk_hkex_equity_mandates_eval", _base(price_cents=106, five_day_avg_close_cents=101))["price_cap_ok"] is True
    assert execute_tool("hk_hkex_equity_mandates_eval", _base(price_cents=107, five_day_avg_close_cents=101))["price_cap_ok"] is False

    # Issue/resale discount < 20% (price > 80% of benchmark)
    for action_type in ("general_issue", "treasury_resale"):
        for price, ok in ((799, False), (800, False), (801, True)):
            res = execute_tool(
                "hk_hkex_equity_mandates_eval",
                _base(
                    action_type=action_type,
                    price_cents=price,
                    five_day_avg_close_cents=1000,
                    agreement_date_close_cents=900,
                ),
            )
            assert res["price_cap_ok"] is ok
            assert res["is_compliant"] is ok

        # Agreement-date close higher than 5-day avg dominates benchmark
        res_hi = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(
                action_type=action_type,
                price_cents=960,
                five_day_avg_close_cents=1000,
                agreement_date_close_cents=1200,
            ),
        )
        assert res_hi["benchmark_price_cents"] == 1200
        assert res_hi["benchmark_price_basis"] == (
            "max(5d_avg_close, prior_trading_day_close)"
            if action_type == "treasury_resale"
            else "max(5d_avg_close, agreement_date_close)"
        )
        assert res_hi["discount_bps_floor"] == 2000
        assert res_hi["price_cap_ok"] is False


def test_moratorium_30_day_boundaries_and_carveout() -> None:
    # Post-repurchase moratorium on general_issue & treasury_resale (29/30 blocked, 31 clear)
    for action_type in ("general_issue", "treasury_resale"):
        for days, blocked in ((29, True), (30, True), (31, False)):
            res = execute_tool(
                "hk_hkex_equity_mandates_eval",
                _base(action_type=action_type, days_since_last_repurchase=days),
            )
            assert res["moratorium_triggered"] is blocked
            assert res["is_compliant"] is (not blocked)
        # Carve-out clears moratorium on day 0
        res_c = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(action_type=action_type, days_since_last_repurchase=0, moratorium_carveout=True),
        )
        assert res_c["moratorium_triggered"] is False
        assert res_c["is_compliant"] is True

    # Post-resale moratorium on repurchase (active post-2024-06-11, inactive pre-2024-06-11)
    for days, blocked in ((29, True), (30, True), (31, False)):
        res = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(action_type="repurchase", days_since_last_treasury_resale=days),
        )
        assert res["moratorium_triggered"] is blocked
    # 10.06(3)(a) automatic carve-out does NOT clear 10.06(3)(b) post-resale on-Exchange repurchase
    res_b_carve = execute_tool(
        "hk_hkex_equity_mandates_eval",
        _base(action_type="repurchase", days_since_last_treasury_resale=15, moratorium_carveout=True),
    )
    assert res_b_carve["moratorium_rule"] == "mb_lr_10_06_3_b"
    assert res_b_carve["moratorium_triggered"] is True
    assert res_b_carve["is_compliant"] is False
    res_pre = execute_tool(
        "hk_hkex_equity_mandates_eval",
        _base(action_date="2024-06-10", action_type="repurchase", days_since_last_treasury_resale=5),
    )
    assert res_pre["moratorium_triggered"] is False


def test_ipo_lockup_10_07_boundaries() -> None:
    # Months 0..5: full ban
    for m in (0, 5):
        r_zero = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(controlling_shareholder_ipo_action=True, months_since_listing=m, disposal_shares=0),
        )
        r_one = execute_tool(
            "hk_hkex_equity_mandates_eval",
            _base(controlling_shareholder_ipo_action=True, months_since_listing=m, disposal_shares=1, post_disposal_voting_bps=7000),
        )
        assert r_zero["lockup_phase"] == "first_6m_full_ban" and r_zero["lockup_ok"] is True
        assert r_one["lockup_phase"] == "first_6m_full_ban" and r_one["lockup_ok"] is False

    # Months 6..11: must keep >= 3000 bps voting power on positive disposal
    for m in (6, 11):
        for bps, ok in ((2999, False), (3000, True), (3001, True)):
            res = execute_tool(
                "hk_hkex_equity_mandates_eval",
                _base(
                    controlling_shareholder_ipo_action=True,
                    months_since_listing=m,
                    disposal_shares=100,
                    post_disposal_voting_bps=bps,
                ),
            )
            assert res["lockup_phase"] == "next_6m_control_retention"
            assert res["lockup_ok"] is ok

    # Month 12+: expired
    r_exp = execute_tool(
        "hk_hkex_equity_mandates_eval",
        _base(
            controlling_shareholder_ipo_action=True,
            months_since_listing=12,
            disposal_shares=500_000,
            post_disposal_voting_bps=0,
        ),
    )
    assert r_exp["lockup_phase"] == "expired" and r_exp["lockup_ok"] is True


@pytest.mark.parametrize(
    "bad_payload",
    [
        _base(action_date=" 2025-06-01"),
        _base(action_date="2025-06-01 "),
        _base(action_date="2025-02-30"),
        _base(action_date="2025-6-1"),
        _base(action_type="invalid"),
        _base(issued_shares=0),
        _base(issued_shares=MAX_SHARES + 1),
        _base(treasury_shares=1_000_000),
        _base(five_day_avg_close_cents=0),
        _base(price_cents=MAX_PRICE_CENTS + 1),
        _base(days_since_last_repurchase=MAX_DAYS + 1),
        _base(months_since_listing=MAX_MONTHS + 1),
        _base(post_disposal_voting_bps=10_001),
        _base(action_date="2024-06-10", action_type="treasury_resale"),
        _base(action_date="2024-06-10", treasury_shares=10),
        _base(extra_field=1),
        _base(treasury_shares=None),
    ],
)
def test_http_422_on_invalid_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        resp = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "hk_hkex_equity_mandates_eval", "arguments": bad_payload},
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["result"]["isError"] is True
        rest = client.post("/v1/eval/hk_hkex_equity_mandates_eval", json=bad_payload)
        assert rest.status_code == 422, f"Expected 422 for {bad_payload!r}, got {rest.status_code}: {rest.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
