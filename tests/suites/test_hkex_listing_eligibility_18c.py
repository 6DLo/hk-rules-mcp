"""Tests for HKEX Listing Eligibility: MB LR 8.05, GEM LR 11.12A & Ch. 18C (Issue #283)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_listing_eligibility_18c import MAX_AMOUNT_CENTS

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_listing_eligibility_18c.json"
TOOL = "hk_hkex_listing_eligibility_eval"


def _eval(**kwargs: Any) -> dict[str, Any]:
    return execute_tool(TOOL, kwargs)


def _ch18c_rd(y1: tuple[int, int], y2: tuple[int, int], y3: tuple[int, int]) -> dict[str, int]:
    return {
        "rd_year1_cents": y1[0],
        "opex_year1_cents": y1[1],
        "rd_year2_cents": y2[0],
        "opex_year2_cents": y2[1],
        "rd_year3_cents": y3[0],
        "opex_year3_cents": y3[1],
    }


def _gem_rd_base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "route": "gem_rd",
        "application_date": "2024-01-01",
        "market_cap_cents": 25_000_000_000,
        "recent_year_revenue_cents": 5_000_000_001,
        "prior_year_revenue_cents": 5_000_000_000,
        "rd_year1_cents": 1_500_000_000,
        "opex_year1_cents": 10_000_000_000,
        "rd_year2_cents": 1_500_000_000,
        "opex_year2_cents": 10_000_000_000,
    }
    payload.update(overrides)
    return payload


def test_all_vectors_match_python_evaluator() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 16
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key!r}: got {res[key]!r}, expected {expected!r}"


def test_mb_profit_2022_date_cutoff_and_cliff_sweeps() -> None:
    pre = _eval(
        route="mb_profit",
        application_date="2021-12-31",
        market_cap_cents=50_000_000_000,
        recent_year_profit_cents=2_000_000_000,
        prior_2y_aggregate_profit_cents=3_000_000_000,
    )
    post = _eval(
        route="mb_profit",
        application_date="2022-01-01",
        market_cap_cents=50_000_000_000,
        recent_year_profit_cents=2_000_000_000,
        prior_2y_aggregate_profit_cents=3_000_000_000,
    )
    assert pre["eligible"] is True and pre["regime"] == "mb_profit_pre_2022_50m"
    assert "stale_weight_warning" in pre
    assert post["eligible"] is False and post["regime"] == "mb_profit_2022_80m"

    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(
            route="mb_profit",
            application_date="2021-12-31",
            market_cap_cents=50_000_000_000 + delta,
            recent_year_profit_cents=2_000_000_000,
            prior_2y_aggregate_profit_cents=3_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_profit",
            application_date="2021-12-31",
            market_cap_cents=50_000_000_000,
            recent_year_profit_cents=2_000_000_000 + delta,
            prior_2y_aggregate_profit_cents=3_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_profit",
            application_date="2021-12-31",
            market_cap_cents=50_000_000_000,
            recent_year_profit_cents=2_000_000_000,
            prior_2y_aggregate_profit_cents=3_000_000_000 + delta,
        )["eligible"] is exp

    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(
            route="mb_profit",
            application_date="2022-01-01",
            market_cap_cents=50_000_000_000 + delta,
            recent_year_profit_cents=3_500_000_000,
            prior_2y_aggregate_profit_cents=4_500_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_profit",
            application_date="2022-01-01",
            market_cap_cents=50_000_000_000,
            recent_year_profit_cents=3_500_000_000 + delta,
            prior_2y_aggregate_profit_cents=4_500_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_profit",
            application_date="2022-01-01",
            market_cap_cents=50_000_000_000,
            recent_year_profit_cents=3_500_000_000,
            prior_2y_aggregate_profit_cents=4_500_000_000 + delta,
        )["eligible"] is exp


def test_mb_mc_rev_cf_and_mc_rev_cliff_sweeps() -> None:
    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(
            route="mb_market_cap_revenue_cash_flow",
            application_date="2026-01-15",
            market_cap_cents=200_000_000_000 + delta,
            recent_year_revenue_cents=50_000_000_000,
            aggregate_operating_cash_flow_cents=10_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_market_cap_revenue_cash_flow",
            application_date="2026-01-15",
            market_cap_cents=200_000_000_000,
            recent_year_revenue_cents=50_000_000_000 + delta,
            aggregate_operating_cash_flow_cents=10_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_market_cap_revenue_cash_flow",
            application_date="2026-01-15",
            market_cap_cents=200_000_000_000,
            recent_year_revenue_cents=50_000_000_000,
            aggregate_operating_cash_flow_cents=10_000_000_000 + delta,
        )["eligible"] is exp
        assert _eval(
            route="mb_market_cap_revenue",
            application_date="2026-01-15",
            market_cap_cents=400_000_000_000 + delta,
            recent_year_revenue_cents=50_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="mb_market_cap_revenue",
            application_date="2026-01-15",
            market_cap_cents=400_000_000_000,
            recent_year_revenue_cents=50_000_000_000 + delta,
        )["eligible"] is exp


def test_gem_cash_flow_and_2024_rd_route_cliffs() -> None:
    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(
            route="gem_cash_flow",
            application_date="2025-01-01",
            market_cap_cents=15_000_000_000 + delta,
            aggregate_operating_cash_flow_cents=3_000_000_000,
        )["eligible"] is exp
        assert _eval(
            route="gem_cash_flow",
            application_date="2025-01-01",
            market_cap_cents=15_000_000_000,
            aggregate_operating_cash_flow_cents=3_000_000_000 + delta,
        )["eligible"] is exp

    # R&D route unavailable pre-2024-01-01
    pre = _eval(**_gem_rd_base(application_date="2023-12-31"))
    post = _eval(**_gem_rd_base(application_date="2024-01-01"))
    assert pre["route_available"] is False and pre["eligible"] is False
    assert post["route_available"] is True and post["eligible"] is True

    # 2y aggregate revenue cliff (HK$100M) with strict YoY growth preserved
    rev_lo = _eval(**_gem_rd_base(prior_year_revenue_cents=4_999_999_999, recent_year_revenue_cents=5_000_000_000))
    rev_eq = _eval(**_gem_rd_base(prior_year_revenue_cents=4_999_999_999, recent_year_revenue_cents=5_000_000_001))
    assert rev_lo["checks"]["meets_yoy_revenue_growth"] is True
    assert rev_lo["checks"]["meets_aggregate_2y_revenue"] is False and rev_lo["eligible"] is False
    assert rev_eq["checks"]["meets_aggregate_2y_revenue"] is True and rev_eq["eligible"] is True

    # YoY revenue growth cliff (declining / flat / growing) even when 2y sum >= HK$100M
    declining = _eval(**_gem_rd_base(prior_year_revenue_cents=6_000_000_000, recent_year_revenue_cents=5_000_000_000))
    flat = _eval(**_gem_rd_base(prior_year_revenue_cents=5_000_000_000, recent_year_revenue_cents=5_000_000_000))
    growing = _eval(**_gem_rd_base(prior_year_revenue_cents=5_000_000_000, recent_year_revenue_cents=5_000_000_001))
    assert declining["checks"]["meets_yoy_revenue_growth"] is False and declining["eligible"] is False
    assert flat["checks"]["meets_yoy_revenue_growth"] is False and flat["eligible"] is False
    assert growing["checks"]["meets_yoy_revenue_growth"] is True and growing["eligible"] is True

    # Aggregate 2y R&D, market cap, and BOTH per-year 15% ratio cliffs
    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(**_gem_rd_base(market_cap_cents=25_000_000_000 + delta))["eligible"] is exp
        assert _eval(**_gem_rd_base(rd_year1_cents=1_500_000_000 + delta))["eligible"] is exp
        assert _eval(**_gem_rd_base(rd_year1_cents=1_500_000_000 + delta, rd_year2_cents=3_000_000_000))["eligible"] is exp
        assert _eval(**_gem_rd_base(rd_year1_cents=3_000_000_000, rd_year2_cents=1_500_000_000 + delta))["eligible"] is exp


def test_gem_rd_zero_opex_fails_ratio() -> None:
    res = _eval(
        **_gem_rd_base(
            market_cap_cents=30_000_000_000,
            rd_year1_cents=0,
            opex_year1_cents=0,
            rd_year2_cents=3_000_000_000,
            opex_year2_cents=10_000_000_000,
        )
    )
    assert res["eligible"] is False
    assert res["checks"]["meets_rd_ratio_year1"] is False
    assert res["metrics"]["rd_ratio_year1_bps_floor"] is None


def test_ch18c_date_routing_3y_rd_gates_and_schedule_coverage_guard() -> None:
    full_50 = _ch18c_rd(
        (5_000_000_000, 10_000_000_000),
        (5_000_000_000, 10_000_000_000),
        (5_000_000_000, 10_000_000_000),
    )
    full_30 = _ch18c_rd(
        (3_000_000_000, 10_000_000_000),
        (3_000_000_000, 10_000_000_000),
        (3_000_000_000, 10_000_000_000),
    )
    full_15 = _ch18c_rd(
        (1_500_000_000, 10_000_000_000),
        (1_500_000_000, 10_000_000_000),
        (1_500_000_000, 10_000_000_000),
    )

    # Pre-2023-03-31 unavailable and does NOT invoke coverage guard
    for rt, rev in (("ch18c_commercial", 25_000_000_000), ("ch18c_pre_commercial", 15_000_000_000)):
        unavail = _eval(route=rt, application_date="2023-03-30", market_cap_cents=1_000_000_000_000, recent_year_revenue_cents=rev)
        assert unavail["route_available"] is False and unavail["eligible"] is False
        assert "schedule_coverage_complete" not in unavail

        avail = _eval(route=rt, application_date="2023-03-31", market_cap_cents=1_000_000_000_000, recent_year_revenue_cents=rev, **full_50)
        assert avail["route_available"] is True and avail["eligible"] is True
        assert avail["regime"] == "ch18c_2023_original"
        assert avail["schedule_coverage_complete"] is True

    # Commercial 2023 (HK$6B) vs 2024-09-01 temp mod (HK$4B)
    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(route="ch18c_commercial", application_date="2024-08-31", market_cap_cents=600_000_000_000 + delta, recent_year_revenue_cents=25_000_000_000, **full_15)["eligible"] is exp
        assert _eval(route="ch18c_commercial", application_date="2024-09-01", market_cap_cents=400_000_000_000 + delta, recent_year_revenue_cents=25_000_000_000, **full_15)["eligible"] is exp
        assert _eval(route="ch18c_commercial", application_date="2024-09-01", market_cap_cents=400_000_000_000, recent_year_revenue_cents=25_000_000_000 + delta, **full_15)["eligible"] is exp
        # 2/3 yearly + aggregate cliff around 15%
        assert _eval(
            route="ch18c_commercial",
            application_date="2024-09-01",
            market_cap_cents=400_000_000_000,
            recent_year_revenue_cents=25_000_000_000,
            **_ch18c_rd(
                (1_600_000_000, 10_000_000_000),
                (1_500_000_000, 10_000_000_000),
                (1_400_000_000 + delta, 10_000_000_000),
            ),
        )["eligible"] is exp

    # 1/3 years passing fails even if 3y aggregate >= 15%
    one_of_three = _eval(
        route="ch18c_commercial",
        application_date="2025-01-01",
        market_cap_cents=400_000_000_000,
        recent_year_revenue_cents=25_000_000_000,
        **_ch18c_rd(
            (3_000_000_000, 10_000_000_000),
            (1_400_000_000, 10_000_000_000),
            (1_400_000_000, 10_000_000_000),
        ),
    )
    assert one_of_three["rd_yearly_gate"]["years_met"] == 1
    assert one_of_three["checks"]["meets_rd_ratio_min_2_of_3_years"] is False
    assert one_of_three["checks"]["meets_rd_ratio_3y_aggregate"] is True
    assert one_of_three["eligible"] is False

    # Pre-commercial 2023 (HK$10B) vs 2024-09-01 temp mod (HK$8B) and revenue tier cutoffs
    for delta, exp in ((-1, False), (0, True), (1, True)):
        assert _eval(route="ch18c_pre_commercial", application_date="2024-08-31", market_cap_cents=1_000_000_000_000 + delta, recent_year_revenue_cents=15_000_000_000, **full_30)["eligible"] is exp
        assert _eval(route="ch18c_pre_commercial", application_date="2024-09-01", market_cap_cents=800_000_000_000 + delta, recent_year_revenue_cents=15_000_000_000, **full_30)["eligible"] is exp
        assert _eval(
            route="ch18c_pre_commercial",
            application_date="2025-01-01",
            market_cap_cents=800_000_000_000,
            recent_year_revenue_cents=15_000_000_000,
            **_ch18c_rd(
                (3_000_000_000, 10_000_000_000),
                (3_000_000_000, 10_000_000_000),
                (3_000_000_000 + delta, 10_000_000_000),
            ),
        )["eligible"] is exp
        assert _eval(
            route="ch18c_pre_commercial",
            application_date="2025-01-01",
            market_cap_cents=800_000_000_000,
            recent_year_revenue_cents=14_999_999_999,
            **_ch18c_rd(
                (5_000_000_000, 10_000_000_000),
                (5_000_000_000, 10_000_000_000),
                (5_000_000_000 + delta, 10_000_000_000),
            ),
        )["eligible"] is exp

    # Exact revenue cutoff switching pre-commercial R&D requirement 50% <-> 30%
    at_lo = _eval(route="ch18c_pre_commercial", application_date="2025-01-01", market_cap_cents=800_000_000_000, recent_year_revenue_cents=14_999_999_999, **full_30)
    at_eq = _eval(route="ch18c_pre_commercial", application_date="2025-01-01", market_cap_cents=800_000_000_000, recent_year_revenue_cents=15_000_000_000, **full_30)
    assert at_lo["thresholds"]["required_rd_ratio_bps"] == 5000 and at_lo["eligible"] is False
    assert at_eq["thresholds"]["required_rd_ratio_bps"] == 3000 and at_eq["eligible"] is True

    # Upper revenue guard: HK$250M qualifies as Commercial Company, so pre-commercial flags route_mismatch
    just_below = _eval(route="ch18c_pre_commercial", application_date="2025-01-01", market_cap_cents=800_000_000_000, recent_year_revenue_cents=24_999_999_999, **full_30)
    at_cap = _eval(route="ch18c_pre_commercial", application_date="2025-01-01", market_cap_cents=800_000_000_000, recent_year_revenue_cents=25_000_000_000, **full_30)
    assert just_below["eligible"] is True and "route_mismatch" not in just_below
    assert at_cap["eligible"] is False and at_cap["route_mismatch"] is True
    assert at_cap["checks"]["below_commercial_revenue_cap"] is False
    assert "stale_weight_warning" in at_cap

    # Schedule coverage guard boundary: 2027-08-31 covered vs 2027-09-01 past coverage
    covered = _eval(route="ch18c_commercial", application_date="2027-08-31", market_cap_cents=400_000_000_000, recent_year_revenue_cents=25_000_000_000, **full_15)
    past = _eval(route="ch18c_commercial", application_date="2027-09-01", market_cap_cents=400_000_000_000, recent_year_revenue_cents=25_000_000_000, **full_15)
    assert covered["schedule_coverage_complete"] is True
    assert covered["verification_tier"] == "tier2_boundary_swept"
    assert covered["schedule_covered_until"] == "2027-08-31"
    assert "schedule_coverage_warning" not in covered

    assert past["schedule_coverage_complete"] is False
    assert past["verification_tier"] == "tier1_official_vectors"
    assert past["schedule_covered_until"] == "2027-08-31"
    assert "schedule_coverage_warning" in past


def test_exact_integer_cross_multiplication_ratio_no_float_rounding() -> None:
    lo = _eval(
        route="ch18c_commercial",
        application_date="2025-01-01",
        market_cap_cents=400_000_000_000,
        recent_year_revenue_cents=25_000_000_000,
        **_ch18c_rd((104, 700), (104, 700), (104, 700)),
    )
    eq = _eval(
        route="ch18c_commercial",
        application_date="2025-01-01",
        market_cap_cents=400_000_000_000,
        recent_year_revenue_cents=25_000_000_000,
        **_ch18c_rd((105, 700), (105, 700), (105, 700)),
    )
    assert lo["eligible"] is False
    assert eq["eligible"] is True

    # 15% of 699 = 104.85 -> 104 fails, 105 passes
    lo2 = _eval(
        route="ch18c_commercial",
        application_date="2025-01-01",
        market_cap_cents=400_000_000_000,
        recent_year_revenue_cents=25_000_000_000,
        **_ch18c_rd((104, 699), (104, 699), (104, 699)),
    )
    eq2 = _eval(
        route="ch18c_commercial",
        application_date="2025-01-01",
        market_cap_cents=400_000_000_000,
        recent_year_revenue_cents=25_000_000_000,
        **_ch18c_rd((105, 699), (105, 699), (105, 699)),
    )
    assert lo2["eligible"] is False
    assert eq2["eligible"] is True


def test_http_422_rejects_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    client = TestClient(app)
    base: dict[str, Any] = {
        "route": "mb_profit",
        "application_date": "2025-06-01",
        "market_cap_cents": 50_000_000_000,
        "recent_year_profit_cents": 3_500_000_000,
        "prior_2y_aggregate_profit_cents": 4_500_000_000,
    }
    try:
        assert client.post(f"/v1/eval/{TOOL}", json=base).status_code == 200

        bad_cases: list[dict[str, Any]] = [
            {**base, "unexpected_key": 1},
            {**base, "route": "unknown_route"},
            {**base, "route": None},
            {**base, "application_date": "2025-02-30"},
            {**base, "application_date": " 2025-06-01 "},
            {**base, "application_date": None},
            {**base, "market_cap_cents": -1},
            {**base, "market_cap_cents": MAX_AMOUNT_CENTS + 1},
            {**base, "market_cap_cents": True},
            {**base, "market_cap_cents": 100.5},
            {**base, "recent_year_revenue_cents": -1},
            {**base, "prior_year_revenue_cents": -1},
            {**base, "recent_year_profit_cents": False},
            {**base, "rd_year1_cents": 100, "opex_year1_cents": 99},
            {**base, "rd_year2_cents": 1, "opex_year2_cents": 0},
            {**base, "rd_year3_cents": 10, "opex_year3_cents": 9},
            {**base, "rd_year1_cents": None},
            # Missing 3y R&D/opex inputs on active Ch. 18C must return 422
            {
                "route": "ch18c_commercial",
                "application_date": "2025-06-01",
                "market_cap_cents": 400_000_000_000,
                "recent_year_revenue_cents": 25_000_000_000,
                "rd_year1_cents": 1_500_000_000,
                "opex_year1_cents": 10_000_000_000,
            },
        ]
        for bad in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
