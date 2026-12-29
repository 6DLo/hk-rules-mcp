"""Unit tests, boundary sweeps, dead-key checks, and HTTP 422 validation for Cap. 571AJ."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap571aj_short_position_reporting import (
    FACT_FILE,
    LEAN_THEOREMS,
    MAX_GAZETTE_HOURS,
    MAX_PRICE_CENTS,
    MAX_SHARE_COUNT,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap571aj_short_position_eval"


def _call(payload: dict[str, Any]) -> dict[str, Any]:
    res = execute_tool(TOOL, payload)
    assert res["ok"] is True
    return res


def test_suite_vectors_match_evaluator() -> None:
    suite_path = REPO_ROOT / "vectors" / "suites" / "cap571aj_short_position_reporting.json"
    suite = json.loads(suite_path.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = _call(vec["input"])
        for key, expected_val in vec["expect"].items():
            assert res[key] == expected_val, f"{vec['id']} field {key}: {res[key]!r} != {expected_val!r}"


def test_fact_file_has_no_dead_parameter_keys() -> None:
    fact_doc = json.loads((REPO_ROOT / FACT_FILE).read_text(encoding="utf-8"))
    metadata_keys = {
        "dataset_id",
        "source_provider",
        "upstream_url",
        "secondary_urls",
        "references",
        "retrieved_date",
        "law_from",
    }
    param_sections = set(fact_doc) - metadata_keys
    assert param_sections == {"effective_cutoffs", "thresholds", "deadlines", "penalties"}
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap571aj_short_position_reporting.py").read_text(
        encoding="utf-8"
    )
    for section in param_sections:
        for key in fact_doc[section]:
            assert f'"{key}"' in src, f"Unused fact key {section}.{key}"


def test_pct_threshold_boundary_sweep_below_150b() -> None:
    # Market cap = 1,000,000,000 shares * HK$50.00 (5000 cents) = HK$50B (< HK$150B crossover)
    # 0.02% = 200,000 shares = HK$10M
    for short_s, expected_rep, expected_pct in [
        (199_999, False, False),
        (200_000, True, True),
        (200_001, True, True),
    ]:
        res = _call(
            {
                "reporting_day": "2026-06-12",
                "instrument_type": "specified_shares",
                "issued_shares": 1_000_000_000,
                "short_shares": short_s,
                "long_shares": 0,
                "closing_price_cents": 5_000,
            }
        )
        assert res["reportable"] is expected_rep
        assert res["meets_pct_threshold"] is expected_pct
        assert res["meets_value_threshold"] is False
        assert res["binding_threshold"] == "pct_0_02_issued_shares"
        assert res["pct_threshold_min_shares"] == 200_000
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)


def test_value_30m_boundary_sweep_above_150b() -> None:
    # Market cap = 10,000,000,000 shares * HK$30.00 (3000 cents) = HK$300B (> HK$150B crossover)
    # HK$30M / HK$30 = 1,000,000 shares (0.01% < 0.02%)
    for short_s, expected_rep, expected_val in [
        (999_999, False, False),
        (1_000_000, True, True),
        (1_000_001, True, True),
    ]:
        res = _call(
            {
                "reporting_day": "2026-06-12",
                "instrument_type": "specified_shares",
                "issued_shares": 10_000_000_000,
                "short_shares": short_s,
                "long_shares": 0,
                "closing_price_cents": 3_000,
            }
        )
        assert res["reportable"] is expected_rep
        assert res["meets_value_threshold"] is expected_val
        assert res["meets_pct_threshold"] is False
        assert res["binding_threshold"] == "value_30m_hkd"


def test_non_integer_pct_ceiling_no_floor_drift() -> None:
    # issued_shares = 10,001 -> 0.02% = 2.0002 shares -> ceil = 3 shares
    # 2 shares * 10,000 = 20,000 < 20,002 (NOT reportable); 3 shares * 10,000 = 30,000 >= 20,002 (reportable)
    r_below = _call(
        {
            "reporting_day": "2026-06-12",
            "issued_shares": 10_001,
            "short_shares": 2,
            "closing_price_cents": 100,
        }
    )
    r_at = _call(
        {
            "reporting_day": "2026-06-12",
            "issued_shares": 10_001,
            "short_shares": 3,
            "closing_price_cents": 100,
        }
    )
    assert r_below["pct_threshold_min_shares"] == 3
    assert r_below["meets_pct_threshold"] is False
    assert r_below["reportable"] is False
    assert r_at["meets_pct_threshold"] is True
    assert r_at["reportable"] is True


def test_150b_crossover_sweep() -> None:
    # 1,000,000,000 shares: price HK$149.99 / HK$150.00 / HK$150.01
    for price_c, expected_binding in [
        (14_999, "pct_0_02_issued_shares"),
        (15_000, "tie_pct_and_value_30m"),
        (15_001, "value_30m_hkd"),
    ]:
        res = _call(
            {
                "reporting_day": "2026-06-12",
                "issued_shares": 1_000_000_000,
                "short_shares": 200_000,
                "closing_price_cents": price_c,
            }
        )
        assert res["binding_threshold"] == expected_binding


def test_cis_expansion_cutoff_and_flat_30m_sweep() -> None:
    # 2017-03-14 (pre-expansion) vs 2017-03-15 (effective)
    pre = _call(
        {
            "reporting_day": "2017-03-14",
            "instrument_type": "collective_investment_scheme",
            "issued_shares": 10_000_000,
            "short_shares": 2_000_000,
            "closing_price_cents": 2_000,
        }
    )
    assert pre["effective_regime"] == "initial_specified_shares_2012"
    assert pre["cis_covered_under_regime"] is False
    assert pre["reportable"] is False
    assert pre["binding_threshold"] == "cis_not_covered_pre_2017"

    # Post-expansion flat HK$30M sweep (price HK$100 = 10000 cents -> 300,000 units = HK$30M)
    for units, expected_rep in [(299_999, False), (300_000, True), (300_001, True)]:
        res = _call(
            {
                "reporting_day": "2017-03-15",
                "instrument_type": "collective_investment_scheme",
                "issued_shares": 10_000_000,
                "short_shares": units,
                "closing_price_cents": 10_000,
            }
        )
        assert res["effective_regime"] == "expanded_designated_securities_2017"
        assert res["cis_covered_under_regime"] is True
        assert res["meets_pct_threshold"] is False
        assert res["binding_threshold"] == "value_30m_cis_flat"
        assert res["reportable"] is expected_rep


def test_gazette_contingency_23_24_25_hours_and_holiday_rollover() -> None:
    # 2026-04-02 is Thursday before Good Friday (04-03), Sat (04-04), Sun (04-05), Mon (04-06), Tue (04-07)
    for hours, expected_valid, expected_active, expected_bd, expected_deadline in [
        (23, False, False, 2, "2026-04-09"),
        (24, True, True, 1, "2026-04-08"),
        (25, True, True, 1, "2026-04-08"),
    ]:
        res = _call(
            {
                "reporting_day": "2026-04-02",
                "issued_shares": 1_000_000_000,
                "short_shares": 250_000,
                "closing_price_cents": 5_000,
                "contingency_daily_mode": True,
                "gazette_notice_hours_before": hours,
            }
        )
        assert res["gazette_notice_valid"] is expected_valid
        assert res["daily_mode_active"] is expected_active
        assert res["business_days_window"] == expected_bd
        assert res["filing_deadline_date"] == expected_deadline
        assert res["skipped_non_business_days"] == [
            "2026-04-03",
            "2026-04-04",
            "2026-04-05",
            "2026-04-06",
            "2026-04-07",
        ]


def test_monotonicity_in_short_and_long_and_penalty_ceilings() -> None:
    vals = [
        _call(
            {
                "reporting_day": "2026-06-12",
                "issued_shares": 1_000_000_000,
                "short_shares": s,
                "long_shares": 100_000,
                "closing_price_cents": 2_000,
            }
        )["net_short_value_cents"]
        for s in (0, 50_000, 100_000, 150_000, 300_000)
    ]
    assert vals == [0, 0, 0, 100_000_000, 400_000_000]
    assert vals == sorted(vals)

    sample = _call(
        {
            "reporting_day": "2026-06-12",
            "issued_shares": 1_000_000_000,
            "short_shares": 250_000,
            "closing_price_cents": 5_000,
        }
    )
    assert sample["penalty_indictment_max_fine_cents"] == 10_000_000
    assert sample["penalty_indictment_max_imprisonment_months"] == 24
    assert sample["penalty_summary_max_fine_cents"] == 1_000_000
    assert sample["penalty_summary_max_imprisonment_months"] == 6
    assert sample["reasonable_excuse_defence_available"] is True


def test_holiday_coverage_step_down_post_2027() -> None:
    res = _call(
        {
            "reporting_day": "2028-01-07",
            "issued_shares": 1_000_000_000,
            "short_shares": 250_000,
            "closing_price_cents": 5_000,
        }
    )
    assert res["holiday_coverage_complete"] is False
    assert res["verification_tier"] == "tier1_official_vectors"
    assert "stale_weight_warning" in res


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"reporting_day": "2012-06-17", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": " 2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12 ", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "\u00a02026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12\n", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "\u20032026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-02-29", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "instrument_type": "warrant", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "instrument_type": "specified_shares", "issued_shares": 0, "short_shares": 100, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": -1, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "long_shares": -1, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 0},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": MAX_SHARE_COUNT + 1, "closing_price_cents": 100},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": MAX_PRICE_CENTS + 1},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100, "gazette_notice_hours_before": MAX_GAZETTE_HOURS + 1},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100, "contingency_daily_mode": "yes"},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100, "unknown_flag": True},
        {"reporting_day": "2026-06-12", "issued_shares": 1_000_000, "short_shares": 100, "closing_price_cents": 100, "long_shares": None},
    ],
)
def test_http_422_on_invalid_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"{bad_payload!r} -> {resp.status_code} {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
