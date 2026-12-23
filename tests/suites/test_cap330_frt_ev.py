"""Unit, boundary-sweep, HTTP 422 validation, and coverage step-down tests for Cap. 330 FRT & EV (#186)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap330_frt_ev import (
    MAX_COMPONENT_CENTS,
    VEHICLE_CLASSES,
    eval_cap330_frt_ev,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_vehicle_frt_eval"


def test_cap330_worked_vectors() -> None:
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap330_frt_ev.json").read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) >= 6
    for vec in vectors:
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key}: got {res[key]!r}, want {expected!r}"


def test_cap330_private_car_bracket_boundaries_and_monotonicity() -> None:
    knots = (
        (14_999_999, 6_899_999),
        (15_000_000, 6_900_000),
        (15_000_001, 6_900_000),
        (29_999_999, 19_799_999),
        (30_000_000, 19_800_000),
        (30_000_001, 19_800_001),
        (49_999_999, 42_799_998),
        (50_000_000, 42_800_000),
        (50_000_100, 42_800_132),
    )
    prev = -1
    for tv, expected_gross in knots:
        res = execute_tool(
            TOOL,
            {
                "application_date": "2026-06-01",
                "vehicle_class": "private_car",
                "propulsion_type": "ice_or_hybrid",
                "published_retail_price_cents": tv,
            },
        )
        assert res["gross_frt_cents"] == expected_gross, tv
        assert res["net_frt_cents"] == expected_gross, tv
        assert res["gross_frt_cents"] >= prev
        prev = res["gross_frt_cents"]


def test_cap330_epc_500k_cliff_and_transitional_date_sweeps() -> None:
    base_ofo: dict[str, Any] = {
        "vehicle_class": "private_car",
        "propulsion_type": "electric",
        "ofo_replacement_elected": True,
        "old_pc_hk_reg_years": 6,
        "old_pc_continuous_ownership_months": 18,
        "old_pc_licensed_months_in_12m": 10,
    }
    # Ordinary window end: 2026-03-31 vs 2026-04-01 without order date
    ok_ord = execute_tool(TOOL, {**base_ofo, "application_date": "2026-03-31", "published_retail_price_cents": 50_000_000})
    exp_no_ord = execute_tool(TOOL, {**base_ofo, "application_date": "2026-04-01", "published_retail_price_cents": 50_000_000})
    assert ok_ord["ev_concession_applied_cents"] == 17_250_000
    assert exp_no_ord["ev_concession_applied_cents"] == 0

    # Transitional order cutoff: 2026-02-25 vs 2026-02-26
    ok_order = execute_tool(
        TOOL,
        {**base_ofo, "application_date": "2026-04-01", "order_or_shipment_date": "2026-02-25", "published_retail_price_cents": 50_000_000},
    )
    late_order = execute_tool(
        TOOL,
        {**base_ofo, "application_date": "2026-04-01", "order_or_shipment_date": "2026-02-26", "published_retail_price_cents": 50_000_000},
    )
    assert ok_order["ev_concession_applied_cents"] == 17_250_000
    assert late_order["ev_concession_applied_cents"] == 0

    # Transitional application deadline: 2027-02-24 vs 2027-02-25
    ok_dead = execute_tool(
        TOOL,
        {**base_ofo, "application_date": "2027-02-24", "order_or_shipment_date": "2026-02-25", "published_retail_price_cents": 50_000_000},
    )
    late_dead = execute_tool(
        TOOL,
        {**base_ofo, "application_date": "2027-02-25", "order_or_shipment_date": "2026-02-25", "published_retail_price_cents": 50_000_000},
    )
    assert ok_dead["ev_concession_applied_cents"] == 17_250_000
    assert late_dead["ev_concession_applied_cents"] == 0
    assert late_dead["regime_applied"] == "epc_expired_post_transitional_2027-02-24"

    # Hard cliff jump HK$500,000 -> HK$500,001 = HK$172,501.32
    at_500k = ok_order
    over_500k = execute_tool(
        TOOL,
        {**base_ofo, "application_date": "2026-04-01", "order_or_shipment_date": "2026-02-25", "published_retail_price_cents": 50_000_100},
    )
    assert over_500k["net_frt_cents"] - at_500k["net_frt_cents"] == 17_250_132


def test_cap330_ofo_old_car_eligibility_sweeps() -> None:
    base = {
        "application_date": "2026-03-15",
        "vehicle_class": "private_car",
        "propulsion_type": "electric",
        "published_retail_price_cents": 40_000_000,
        "ofo_replacement_elected": True,
        "old_pc_hk_reg_years": 6,
        "old_pc_continuous_ownership_months": 18,
        "old_pc_licensed_months_in_12m": 10,
        "old_pc_licensed_months_in_24m": 19,
    }
    assert execute_tool(TOOL, base)["ofo_eligible"] is True
    assert execute_tool(TOOL, {**base, "old_pc_hk_reg_years": 5})["ofo_eligible"] is False
    assert execute_tool(TOOL, {**base, "old_pc_continuous_ownership_months": 17})["ofo_eligible"] is False
    assert execute_tool(TOOL, {**base, "old_pc_licensed_months_in_12m": 9})["ofo_eligible"] is False
    assert execute_tool(TOOL, {**base, "old_pc_licensed_months_in_12m": 9, "old_pc_licensed_months_in_24m": 20})["ofo_eligible"] is True


def test_cap330_commercial_ev_waiver_and_disabled_exclusivity() -> None:
    for vc in VEHICLE_CLASSES:
        if vc == "private_car":
            continue
        res = execute_tool(
            TOOL,
            {
                "application_date": "2028-03-31",
                "vehicle_class": vc,
                "propulsion_type": "electric",
                "published_retail_price_cents": 50_000_000,
                "disabled_driver_exemption_elected": True,
            },
        )
        assert res["net_frt_cents"] == 0
        assert res["ev_concession_applied_cents"] == res["gross_frt_cents"]
        assert res["disabled_driver_exemption_eligible"] is False
        assert res["schedule_coverage_complete"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"

    # Disabled driver within 5-year cooldown loses exemption, falls back to OfO
    cooldown = execute_tool(
        TOOL,
        {
            "application_date": "2026-03-15",
            "vehicle_class": "private_car",
            "propulsion_type": "electric",
            "published_retail_price_cents": 40_000_000,
            "ofo_replacement_elected": True,
            "old_pc_hk_reg_years": 6,
            "old_pc_continuous_ownership_months": 18,
            "old_pc_licensed_months_in_12m": 10,
            "disabled_driver_exemption_elected": True,
            "disabled_driver_used_within_5_years": True,
        },
    )
    assert cooldown["disabled_driver_exemption_eligible"] is False
    assert cooldown["mutual_exclusion_triggered"] is False
    assert cooldown["concession_applied_kind"] == "epc_one_for_one_concession"
    assert cooldown["ev_concession_applied_cents"] == 17_250_000

    # Disabled driver above HK$500k still gets HK$198,000 cap (no 500k cliff)
    over_500k = execute_tool(
        TOOL,
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "propulsion_type": "electric",
            "published_retail_price_cents": 60_000_000,
            "disabled_driver_exemption_elected": True,
        },
    )
    assert over_500k["disabled_driver_exemption_applied_cents"] == 19_800_000
    assert over_500k["net_frt_cents"] == 56_000_000 - 19_800_000


def test_cap330_schedule_coverage_stepdown() -> None:
    covered = eval_cap330_frt_ev(
        application_date="2028-03-31",
        vehicle_class="non_van_goods_vehicle",
        propulsion_type="electric",
        published_retail_price_cents=40_000_000,
    )
    assert covered["schedule_coverage_complete"] is True
    assert covered["schedule_covered_until"] == "2028-03-31"
    assert covered["verification_tier"] == "tier3_lean4_proved"
    assert "schedule_coverage_warning" not in covered

    lapsed = eval_cap330_frt_ev(
        application_date="2028-04-01",
        vehicle_class="non_van_goods_vehicle",
        propulsion_type="electric",
        published_retail_price_cents=40_000_000,
    )
    assert lapsed["schedule_coverage_complete"] is False
    assert lapsed["schedule_covered_until"] == "2028-03-31"
    assert lapsed["verification_tier"] == "tier1_official_vectors"
    assert lapsed["net_frt_cents"] == 0
    assert lapsed["schedule_coverage_warning"].startswith("2028-04-01 is after 2028-03-31")


@pytest.mark.parametrize(
    "bad_payload",
    [
        # Unknown key
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 20_000_000,
            "unexpected_key": 1,
        },
        # Explicit null
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 20_000_000,
            "order_or_shipment_date": None,
        },
        # Float rejected
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 200000.5,
        },
        # Bool-as-int rejected
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": True,
        },
        # Negative value
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": -1,
        },
        # Over bound
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": MAX_COMPONENT_CENTS + 1,
        },
        # Invalid vehicle_class
        {
            "application_date": "2026-06-01",
            "vehicle_class": "hovercraft",
            "published_retail_price_cents": 20_000_000,
        },
        # Licensed months out of range
        {
            "application_date": "2026-06-01",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 20_000_000,
            "old_pc_licensed_months_in_12m": 13,
        },
        # Pre-2021-02-24 private car
        {
            "application_date": "2021-02-23",
            "vehicle_class": "private_car",
            "published_retail_price_cents": 20_000_000,
        },
        # Pre-2024-04-01 electric private car
        {
            "application_date": "2024-03-31",
            "vehicle_class": "private_car",
            "propulsion_type": "electric",
            "published_retail_price_cents": 20_000_000,
        },
    ],
)
def test_cap330_http_422_rejects_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, (bad_payload, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
