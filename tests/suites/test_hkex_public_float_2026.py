"""Tests for HKEX 1 Jan 2026 Ongoing Public Float Gates (Issue #201)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_public_float_2026 import (
    MAX_MARKET_VALUE_CENTS,
    MAX_SHARES,
    MAX_TRADING_DAYS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_public_float_2026.json"


def _base_std(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "evaluation_date": "2026-06-01",
        "board": "main_board",
        "issuer_category": "standard",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "public_shares": 250_000_000,
        "public_float_market_value_cents": 100_000_000_000,
        "prescribed_bps": 2500,
        "trading_days_since_listing": 125,
        "takeovers_offeror_undertaking": False,
    }
    payload.update(overrides)
    return payload


def _base_ah(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "evaluation_date": "2026-06-01",
        "board": "main_board",
        "issuer_category": "ah_prc",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "public_shares": 60_000_000,
        "public_float_market_value_cents": 100_000_000_000,
        "trading_days_since_listing": 125,
        "takeovers_offeror_undertaking": False,
    }
    payload.update(overrides)
    return payload


def test_all_vectors_match_python_evaluator() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key!r}: got {res[key]!r}, expected {expected!r}"


def test_standard_initial_prescribed_25pct_boundary_sweep() -> None:
    # 250,000,000 / 1,000,000,000 = exact 25%; MV below HK$1B so only initial prescribed applies
    for pub, expect_comp in (
        (249_999_999, False),
        (250_000_000, True),
        (250_000_001, True),
    ):
        res = execute_tool(
            "hk_hkex_public_float_eval",
            _base_std(public_shares=pub, public_float_market_value_cents=50_000_000_000),
        )
        assert res["is_compliant"] is expect_comp
        assert res["meets_initial_prescribed"] is expect_comp
        assert res["automatic_trading_suspension"] is False
        assert res["special_stock_marker"] is False


def test_standard_alt_threshold_conjunctive_boundaries() -> None:
    # MV cliff around HK$1B (100_000_000_000 cents) at exact 10%
    mv_lo = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=99_999_999_999))
    mv_eq = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=100_000_000_000))
    mv_hi = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=100_000_000_001))
    assert mv_lo["is_compliant"] is False and mv_lo["status"] == "ordinary_shortfall"
    assert mv_eq["is_compliant"] is True and mv_eq["meets_alt_threshold"] is True
    assert mv_hi["is_compliant"] is True and mv_hi["meets_alt_threshold"] is True

    # Share ratio cliff around 10% (100,000,000 shares) at exact HK$1B MV
    sh_lo = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=99_999_999, public_float_market_value_cents=100_000_000_000))
    sh_eq = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=100_000_000_000))
    sh_hi = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_001, public_float_market_value_cents=100_000_000_000))
    assert sh_lo["is_compliant"] is False and sh_lo["meets_alt_threshold"] is False
    assert sh_eq["is_compliant"] is True and sh_eq["meets_alt_threshold"] is True
    assert sh_hi["is_compliant"] is True and sh_hi["meets_alt_threshold"] is True

    # 125-trading-day VWAP gate on Standard Alternative Threshold (MB 13.32B)
    d124 = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=100_000_000_000, trading_days_since_listing=124))
    d125 = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=100_000_000, public_float_market_value_cents=100_000_000_000, trading_days_since_listing=125))
    assert d124["is_compliant"] is False and d124["meets_alt_threshold"] is False
    assert d124["status"] == "significant_shortfall" and d124["special_stock_marker"] is True
    assert d125["is_compliant"] is True and d125["meets_alt_threshold"] is True
    assert d125["special_stock_marker"] is False


def test_standard_significant_shortfall_15pct_and_safe_harbour_boundaries() -> None:
    # Default 25% prescribed -> raw sig shortfall < 15% (150,000,000 / 1B), MV < HK$500M so no safe harbour
    lo = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=149_999_999, public_float_market_value_cents=49_999_999_999))
    eq = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=150_000_000, public_float_market_value_cents=49_999_999_999))
    assert lo["status"] == "significant_shortfall" and lo["delisting_cure_months"] == 18 and lo["special_stock_marker"] is True
    assert eq["status"] == "ordinary_shortfall" and eq["delisting_cure_months"] == 0 and eq["special_stock_marker"] is False

    # Safe harbour requires ALL THREE: >= 125 trading days, >= HK$500M MV, >= 5% shares
    assert execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=50_000_000, public_float_market_value_cents=50_000_000_000, trading_days_since_listing=124))["status"] == "significant_shortfall"
    sh_ok = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=50_000_000, public_float_market_value_cents=50_000_000_000, trading_days_since_listing=125))
    assert sh_ok["status"] == "ordinary_shortfall" and sh_ok["safe_harbour_applied"] is True
    assert execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=49_999_999, public_float_market_value_cents=50_000_000_000, trading_days_since_listing=125))["status"] == "significant_shortfall"
    assert execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=50_000_000, public_float_market_value_cents=49_999_999_999, trading_days_since_listing=125))["status"] == "significant_shortfall"


def test_bespoke_prescribed_exact_half_threshold_no_floor_truncation() -> None:
    # prescribed_bps = 1501 (15.01%), exact half = 7.505% -> on 200,000 shares, exact boundary is 15,010
    lo = execute_tool(
        "hk_hkex_public_float_eval",
        _base_std(
            board="gem",
            issued_shares=200_000,
            public_shares=15_009,
            public_float_market_value_cents=10_000_000_000,
            prescribed_bps=1501,
        ),
    )
    eq = execute_tool(
        "hk_hkex_public_float_eval",
        _base_std(
            board="gem",
            issued_shares=200_000,
            public_shares=15_010,
            public_float_market_value_cents=10_000_000_000,
            prescribed_bps=1501,
        ),
    )
    assert lo["status"] == "significant_shortfall" and lo["delisting_cure_months"] == 12
    assert eq["status"] == "ordinary_shortfall" and eq["delisting_cure_months"] == 0


def test_ah_disjunctive_vs_standard_conjunctive_and_shortfall_partition() -> None:
    # At HK$1B MV and 6% ratio: A+H complies, standard 25% does not
    ah = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=60_000_000, public_float_market_value_cents=100_000_000_000))
    std = execute_tool("hk_hkex_public_float_eval", _base_std(public_shares=60_000_000, public_float_market_value_cents=100_000_000_000))
    assert ah["is_compliant"] is True and ah["compliance_path"] == "ah_both"
    assert std["is_compliant"] is False

    # A+H complies via MV alone even with 1% shares (requires >= 125 trading days)
    ah_mv_124 = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=10_000_000, public_float_market_value_cents=100_000_000_000, trading_days_since_listing=124))
    ah_mv_125 = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=10_000_000, public_float_market_value_cents=100_000_000_000, trading_days_since_listing=125))
    assert ah_mv_124["is_compliant"] is False and ah_mv_124["meets_ah_market_value"] is False
    assert ah_mv_124["status"] == "ordinary_shortfall" and ah_mv_124["special_stock_marker"] is False
    assert ah_mv_125["is_compliant"] is True and ah_mv_125["compliance_path"] == "ah_market_value"
    assert ah_mv_125["special_stock_marker"] is False

    # A+H complies via 5% ratio alone even with HK$100M MV and < 125 trading days
    ah_pct = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=50_000_000, public_float_market_value_cents=10_000_000_000, trading_days_since_listing=10))
    assert ah_pct["is_compliant"] is True and ah_pct["compliance_path"] == "ah_class_ratio"

    # A+H below 5% (49,999,999): HK$499,999,999.99 -> significant shortfall (-PF marker); HK$500,000,000.00 -> ordinary shortfall (no marker)
    ah_sig = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=49_999_999, public_float_market_value_cents=49_999_999_999))
    ah_ord = execute_tool("hk_hkex_public_float_eval", _base_ah(public_shares=49_999_999, public_float_market_value_cents=50_000_000_000))
    assert ah_sig["status"] == "significant_shortfall" and ah_sig["delisting_cure_months"] == 18 and ah_sig["special_stock_marker"] is True
    assert ah_ord["status"] == "ordinary_shortfall" and ah_ord["delisting_cure_months"] == 0 and ah_ord["special_stock_marker"] is False


def test_treasury_denominator_monotonicity_and_board_cure_windows() -> None:
    bps_values = []
    for tr in (0, 50_000_000, 100_000_000, 200_000_000, 400_000_000):
        res = execute_tool(
            "hk_hkex_public_float_eval",
            _base_std(issued_shares=1_000_000_000, treasury_shares=tr, public_shares=150_000_000, public_float_market_value_cents=40_000_000_000),
        )
        bps_values.append(res["public_float_bps_floor"])
    assert bps_values == sorted(bps_values)
    assert bps_values[-1] == 2500

    mb = execute_tool("hk_hkex_public_float_eval", _base_std(board="main_board", public_shares=10_000_000, public_float_market_value_cents=10_000_000_000))
    gem = execute_tool("hk_hkex_public_float_eval", _base_std(board="gem", public_shares=10_000_000, public_float_market_value_cents=10_000_000_000))
    assert mb["delisting_cure_months"] == 18
    assert gem["delisting_cure_months"] == 12
    assert gem["delisting_cure_months"] < mb["delisting_cure_months"]


def test_default_trading_days_is_conservative_zero() -> None:
    payload = _base_std(public_shares=60_000_000, public_float_market_value_cents=60_000_000_000)
    del payload["trading_days_since_listing"]
    res = execute_tool("hk_hkex_public_float_eval", payload)
    assert res["trading_days_since_listing"] == 0
    assert res["status"] == "significant_shortfall"
    assert res["safe_harbour_applied"] is False


def test_http_422_rejects_bad_inputs_nulls_floats_bools_and_unknown_keys() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    client = TestClient(app)
    try:
        # Valid baseline returns 200
        ok_resp = client.post("/v1/eval/hk_hkex_public_float_eval", json=_base_std())
        assert ok_resp.status_code == 200

        bad_cases: list[dict[str, Any]] = [
            {**_base_std(), "unexpected_key": 1},
            {**_base_std(), "evaluation_date": "2025-12-31"},
            {**_base_std(), "evaluation_date": "2026-02-30"},
            {**_base_std(), "evaluation_date": " 2026-06-01 "},
            {**_base_std(), "evaluation_date": None},
            {**_base_std(), "board": "nyse"},
            {**_base_std(), "issuer_category": "dual_primary"},
            {**_base_std(), "issued_shares": 0},
            {**_base_std(), "issued_shares": MAX_SHARES + 1},
            {**_base_std(), "issued_shares": True},
            {**_base_std(), "issued_shares": 100.5},
            {**_base_std(), "treasury_shares": -1},
            {**_base_std(), "treasury_shares": 1_000_000_000},
            {**_base_std(), "treasury_shares": None},
            {**_base_std(), "public_shares": 1_000_000_001},
            {**_base_std(), "treasury_shares": 800_000_000, "public_shares": 200_000_001},
            {**_base_std(), "public_float_market_value_cents": -1},
            {**_base_std(), "public_float_market_value_cents": MAX_MARKET_VALUE_CENTS + 1},
            {**_base_std(), "prescribed_bps": 1499},
            {**_base_std(), "prescribed_bps": 2501},
            {**_base_std(), "prescribed_bps": False},
            {**_base_std(), "trading_days_since_listing": -1},
            {**_base_std(), "trading_days_since_listing": MAX_TRADING_DAYS + 1},
            {**_base_std(), "takeovers_offeror_undertaking": "true"},
            {**_base_std(), "takeovers_offeror_undertaking": None},
        ]
        for bad in bad_cases:
            resp = client.post("/v1/eval/hk_hkex_public_float_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
