"""Unit, boundary-sweep, monotonicity, HTTP 422, and pin-integrity tests for Cap. 155Q (#424)."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402
from hk_rules_mcp.rules.cap155q_banking_liquidity_lcr_nsfr import (  # noqa: E402
    FACT_FILE,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    RULE_ID,
    STATUTORY_CUTOFFS,
)

TOOL = "hk_cap155q_banking_liquidity_eval"


def _cat1(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2026-06-01",
        "ai_category": "category_1",
        "hqla_cents": 100_000_000_000,
        "net_cash_outflows_cents": 100_000_000_000,
        "asf_cents": 100_000_000_000,
        "rsf_cents": 100_000_000_000,
    }
    payload.update(overrides)
    return payload


def _cat2(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2026-06-01",
        "ai_category": "category_2",
        "liquefiable_assets_cents": 25_000_000_000,
        "qualifying_liabilities_cents": 100_000_000_000,
    }
    payload.update(overrides)
    return payload


def _cat2a(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2026-06-01",
        "ai_category": "category_2a",
        "liquefiable_assets_cents": 25_000_000_000,
        "qualifying_liabilities_cents": 100_000_000_000,
        "core_funding_available_cents": 75_000_000_000,
        "core_funding_required_cents": 100_000_000_000,
    }
    payload.update(overrides)
    return payload


def test_cap155q_fact_pin_and_metadata_integrity() -> None:
    fact_path = REPO_ROOT / FACT_FILE
    pin_path = REPO_ROOT / "facts" / "pins" / "cap155q_banking_liquidity_lcr_nsfr.json"
    raw = fact_path.read_bytes()
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    facts = json.loads(raw.decode("utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap155Q"
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts
    assert STATUTORY_CUTOFFS["cap155q_lcr_lmr_commencement"] == "2015-01-01"
    assert STATUTORY_CUTOFFS["cap155q_part3a_nsfr_cfr_commencement"] == "2018-01-01"
    assert STATUTORY_CUTOFFS["cap155q_full_lcr100_cfr75_phase_in"] == "2019-01-01"
    assert MAX_AMOUNT_CENTS >= 10**17


def test_cap155q_vectors_all_pass() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap155q_banking_liquidity_lcr_nsfr.json").read_text(encoding="utf-8")
    )
    assert len(vec_doc["vectors"]) >= 12
    seen_ids: set[str] = set()
    for vec in vec_doc["vectors"]:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["rule_id"] == RULE_ID
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert "stale_weight_warning" not in res
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)


@pytest.mark.parametrize(
    ("dt", "expected_bps", "expected_regime"),
    [
        ("2015-01-01", 6000, "cap155q_2015_lcr60"),
        ("2015-12-31", 6000, "cap155q_2015_lcr60"),
        ("2016-01-01", 7000, "cap155q_2016_lcr70"),
        ("2017-01-01", 8000, "cap155q_2017_lcr80"),
        ("2018-01-01", 9000, "cap155q_2018_lcr90_nsfr_cfr50"),
        ("2018-12-31", 9000, "cap155q_2018_lcr90_nsfr_cfr50"),
        ("2019-01-01", 10000, "cap155q_2019_full_lcr100_nsfr100_cfr75"),
        ("2026-12-26", 10000, "cap155q_2019_full_lcr100_nsfr100_cfr75"),
    ],
)
def test_cap155q_lcr_phase_in_boundary_sweeps(dt: str, expected_bps: int, expected_regime: str) -> None:
    denom = 100_000_000_000
    floor = (denom * expected_bps) // 10_000
    extra: dict[str, Any] = {}
    if dt >= "2018-01-01":
        extra = {"asf_cents": denom, "rsf_cents": denom}
    for delta, ok in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL,
            {
                "assessment_date": dt,
                "ai_category": "category_1",
                "hqla_cents": floor + delta,
                "net_cash_outflows_cents": denom,
                **extra,
            },
        )
        assert res["regime_applied"] == expected_regime
        assert res["lcr_min_bps"] == expected_bps
        assert res["lcr_meets_floor"] is ok
        assert res["lcr_rule4_breach"] is (not ok)
        assert res["lcr_r14_notification_required"] is (not ok)
        assert res["lcr_shortfall_cents"] == (0 if ok else 1)


def test_cap155q_r6_monetization_and_r5_r8_notices() -> None:
    r6 = execute_tool(
        TOOL,
        _cat1(
            hqla_cents=99_999_999_999,
            is_monetizing_hqla_r6=True,
            anticipated_lcr_shortfall_r5=True,
        ),
    )
    assert r6["lcr_meets_floor"] is False
    assert r6["lcr_rule4_breach"] is False
    assert r6["lcr_monetization_r6_event"] is True
    assert r6["lcr_r5_notification_required"] is True
    assert r6["lcr_r14_notification_required"] is True
    assert r6["immediate_ma_notification_r14_required"] is True
    assert r6["overall_compliant"] is True
    assert "stale_weight_warning" not in r6

    r8 = execute_tool(TOOL, _cat2(anticipated_lmr_shortfall_r8=True))
    assert r8["lmr_meets_floor"] is True
    assert r8["lmr_r8_notification_required"] is True
    assert r8["immediate_ma_notification_r14_required"] is False
    assert r8["any_ma_notification_required"] is True
    assert r8["overall_compliant"] is True


def test_cap155q_nsfr_r8b_day_and_90pct_cliffs() -> None:
    first = date(2024, 2, 1)  # crosses 2024 leap day Feb 29
    for days, want_r8b in [(0, True), (29, True), (30, True), (31, False)]:
        assess = (first + timedelta(days=days)).isoformat()
        res = execute_tool(
            TOOL,
            _cat1(
                assessment_date=assess,
                asf_cents=90_000_000_000,
                rsf_cents=100_000_000_000,
                no_nsfr_shortfall_prior_12m=True,
                nsfr_first_shortfall_date=first.isoformat(),
            ),
        )
        assert res["nsfr_days_since_first_shortfall"] == days
        assert res["nsfr_r8b_self_rectification_active"] is want_r8b
        assert res["nsfr_r8c_notification_required"] is want_r8b
        assert res["nsfr_rule8a_breach"] is (not want_r8b)
        assert res["nsfr_r14_notification_required"] is (not want_r8b)
        assert res["overall_compliant"] is want_r8b

    # 90% cliff (threshold - 1 / threshold / threshold + 1)
    for delta, want_90 in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL,
            _cat1(
                asf_cents=90_000_000_000 + delta,
                rsf_cents=100_000_000_000,
                no_nsfr_shortfall_prior_12m=True,
                nsfr_first_shortfall_date="2026-05-20",
            ),
        )
        assert res["nsfr_meets_90pct_floor"] is want_90
        assert res["nsfr_r8b_self_rectification_active"] is want_90
        assert res["nsfr_rule8a_breach"] is (not want_90)


def test_cap155q_lmr_cfr_cliffs_and_non_integer_rounding() -> None:
    # Odd denominator testing exact cross-multiplication and ceil shortfall
    denom = 33_333_333_333
    req_lmr = (denom * 2500 + 9999) // 10_000
    for delta, ok in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL,
            _cat2(liquefiable_assets_cents=req_lmr + delta, qualifying_liabilities_cents=denom),
        )
        assert res["lmr_meets_floor"] is ok
        assert res["lmr_shortfall_cents"] == (0 if ok else 1)

    for dt, bps in [("2018-12-31", 5000), ("2019-01-01", 7500), ("2026-12-26", 7500)]:
        req_cfr = (denom * bps + 9999) // 10_000
        for delta, ok in [(-1, False), (0, True), (1, True)]:
            res = execute_tool(
                TOOL,
                _cat2a(
                    assessment_date=dt,
                    liquefiable_assets_cents=req_lmr,
                    qualifying_liabilities_cents=denom,
                    core_funding_available_cents=req_cfr + delta,
                    core_funding_required_cents=denom,
                ),
            )
            assert res["cfr_min_bps"] == bps
            assert res["cfr_meets_floor"] is ok
            assert res["cfr_rule8d_breach"] is (not ok)
            assert res["cfr_shortfall_cents"] == (0 if ok else 1)


def test_cap155q_monotonicity_sweep() -> None:
    prev_short = None
    for hqla in [50_000_000_000, 75_000_000_000, 99_999_999_999, 100_000_000_000, 150_000_000_000]:
        res = execute_tool(TOOL, _cat1(hqla_cents=hqla))
        cur = res["lcr_shortfall_cents"]
        if prev_short is not None:
            assert cur <= prev_short
        prev_short = cur


def test_cap155q_http_422_bad_inputs_unwrapped() -> None:
    cases: list[tuple[dict[str, Any], str]] = [
        ({}, "assessment_date"),
        ({"assessment_date": " 2026-06-01", "ai_category": "category_1"}, "YYYY-MM-DD"),
        ({"assessment_date": "2026-6-1", "ai_category": "category_1"}, "YYYY-MM-DD"),
        ({"assessment_date": "1899-12-31", "ai_category": "category_1"}, "1900..2100"),
        ({"assessment_date": "2101-01-01", "ai_category": "category_1"}, "1900..2100"),
        ({"assessment_date": "2026-06-01", "ai_category": "category_3"}, "ai_category"),
        # Missing active LCR/NSFR/LMR/CFR fields (no silent zero defaults)
        ({"assessment_date": "2026-06-01", "ai_category": "category_1"}, "hqla_cents"),
        (
            {
                "assessment_date": "2026-06-01",
                "ai_category": "category_1",
                "hqla_cents": 100,
                "net_cash_outflows_cents": 100,
            },
            "asf_cents",
        ),
        ({"assessment_date": "2026-06-01", "ai_category": "category_2"}, "liquefiable_assets_cents"),
        (
            {
                "assessment_date": "2026-06-01",
                "ai_category": "category_2a",
                "liquefiable_assets_cents": 25,
                "qualifying_liabilities_cents": 100,
            },
            "core_funding_available_cents",
        ),
        # Zero denominators
        (_cat1(net_cash_outflows_cents=0), "net_cash_outflows_cents"),
        (_cat1(rsf_cents=0), "rsf_cents"),
        (_cat2(qualifying_liabilities_cents=0), "qualifying_liabilities_cents"),
        (_cat2a(core_funding_required_cents=0), "core_funding_required_cents"),
        # Rule 8B chronological and applicability guards
        (
            _cat1(
                asf_cents=95_000_000_000,
                rsf_cents=100_000_000_000,
                no_nsfr_shortfall_prior_12m=True,
            ),
            "nsfr_first_shortfall_date",
        ),
        (
            _cat1(
                assessment_date="2026-06-01",
                nsfr_first_shortfall_date="2026-06-02",
            ),
            "cannot be after assessment_date",
        ),
        (
            {
                "assessment_date": "2017-12-31",
                "ai_category": "category_1",
                "hqla_cents": 100,
                "net_cash_outflows_cents": 100,
                "nsfr_first_shortfall_date": "2017-12-01",
            },
            "not applicable",
        ),
        # Type, range, null, unknown field checks
        (_cat1(hqla_cents=-1), "hqla_cents"),
        (_cat1(hqla_cents=MAX_AMOUNT_CENTS + 1), "hqla_cents"),
        (_cat1(hqla_cents=1.5), "hqla_cents"),
        (_cat1(is_monetizing_hqla_r6="true"), "is_monetizing_hqla_r6"),
        (_cat1(unknown_extra=1), "Unknown argument"),
        (_cat1(hqla_cents=None), "null"),
    ]
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for payload, want_substr in cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
            detail = str(resp.json().get("detail", ""))
            assert want_substr in detail, (payload, want_substr, detail)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
