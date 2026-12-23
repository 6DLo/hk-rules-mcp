"""Tier 2 boundary sweeps and HTTP 422 validation tests for Cap. 282 Employees' Compensation Statutory Caps."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

VECTORS_PATH = Path(__file__).resolve().parents[2] / "vectors" / "suites" / "cap282_ec_caps.json"


def test_cap282_official_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 4
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap282_ec_caps.json"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {v!r}"


def test_cap282_date_cutoff_cliffs() -> None:
    with pytest.raises(ValueError, match="2023-04-13"):
        execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2023-04-12",
                "claim_type": "fatal",
                "age_at_accident": 34,
                "monthly_earnings_cents": 5_500_000,
            },
        )

    earliest = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2023-04-13",
            "claim_type": "fatal",
            "age_at_accident": 34,
            "monthly_earnings_cents": 5_500_000,
            "funeral_expenses_claimed_cents": 12_000_000,
        },
    )
    assert earliest["schedule_regime"] == "2023-04-13_to_2025-04-16"
    assert earliest["monthly_earnings_ceiling_cents"] == 3_655_000
    assert earliest["funeral_reimbursement_cents"] == 9_469_000

    day_before = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-04-16",
            "claim_type": "permanent_total_incapacity",
            "age_at_accident": 35,
            "monthly_earnings_cents": 5_000_000,
            "constant_attention_claimed_cents": 80_000_000,
        },
    )
    assert day_before["schedule_regime"] == "2023-04-13_to_2025-04-16"
    assert day_before["monthly_earnings_ceiling_cents"] == 3_655_000
    assert day_before["base_pti_compensation_cents"] == 350_880_000
    assert day_before["constant_attention_award_cents"] == 66_199_000
    assert day_before["total_statutory_payable_cents"] == 417_079_000

    day_on = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-04-17",
            "claim_type": "permanent_total_incapacity",
            "age_at_accident": 35,
            "monthly_earnings_cents": 5_000_000,
            "constant_attention_claimed_cents": 80_000_000,
        },
    )
    assert day_on["schedule_regime"] == "2025-04-17_current"
    assert day_on["monthly_earnings_ceiling_cents"] == 3_867_000
    assert day_on["base_pti_compensation_cents"] == 371_232_000
    assert day_on["constant_attention_award_cents"] == 70_039_000
    assert day_on["total_statutory_payable_cents"] == 441_271_000


def test_cap282_age_bracket_and_headcount_cliffs() -> None:
    expected_ages = [
        (39, "under_40", 84, 96),
        (40, "40_to_55", 60, 72),
        (55, "40_to_55", 60, 72),
        (56, "56_or_above", 36, 48),
    ]
    for age, bracket, fatal_m, pti_m in expected_ages:
        fatal_res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-05-01",
                "claim_type": "fatal",
                "age_at_accident": age,
                "monthly_earnings_cents": 4_000_000,
            },
        )
        assert fatal_res["age_bracket"] == bracket
        assert fatal_res["age_multiplier_months"] == fatal_m
        assert fatal_res["lump_sum_compensation_cents"] == 3_867_000 * fatal_m

        pti_res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-05-01",
                "claim_type": "permanent_total_incapacity",
                "age_at_accident": age,
                "monthly_earnings_cents": 4_000_000,
            },
        )
        assert pti_res["age_bracket"] == bracket
        assert pti_res["age_multiplier_months"] == pti_m
        assert pti_res["lump_sum_compensation_cents"] == 3_867_000 * pti_m

    for headcount, expected_cover in (
        (1, 10_000_000_000),
        (200, 10_000_000_000),
        (201, 20_000_000_000),
    ):
        res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-05-01",
                "claim_type": "fatal",
                "age_at_accident": 45,
                "monthly_earnings_cents": 2_000_000,
                "employee_headcount": headcount,
            },
        )
        assert res["s40_min_insurance_cover_cents"] == expected_cover


def test_cap282_ceiling_funeral_attention_and_floor_sweeps() -> None:
    # Monthly earnings ceiling +/- 1 (post-2025-04-17)
    for pay, eff in ((3_866_999, 3_866_999), (3_867_000, 3_867_000), (3_867_001, 3_867_000)):
        res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-06-01",
                "claim_type": "fatal",
                "age_at_accident": 40,
                "monthly_earnings_cents": pay,
            },
        )
        assert res["effective_monthly_earnings_cents"] == eff
        assert res["lump_sum_compensation_cents"] == eff * 60

    # Funeral cap +/- 1 (post-2025-04-17)
    for claimed, reimb in ((9_894_999, 9_894_999), (9_895_000, 9_895_000), (9_895_001, 9_895_000)):
        res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-06-01",
                "claim_type": "fatal",
                "age_at_accident": 40,
                "monthly_earnings_cents": 2_000_000,
                "funeral_expenses_claimed_cents": claimed,
            },
        )
        assert res["funeral_reimbursement_cents"] == reimb

    # Constant-attention cap +/- 1 (post-2025-04-17 PTI)
    for claimed, award in ((70_038_999, 70_038_999), (70_039_000, 70_039_000), (70_039_001, 70_039_000)):
        res = execute_tool(
            "hk_employees_comp_eval",
            {
                "accident_date": "2025-06-01",
                "claim_type": "permanent_total_incapacity",
                "age_at_accident": 40,
                "monthly_earnings_cents": 2_000_000,
                "constant_attention_claimed_cents": claimed,
            },
        )
        assert res["constant_attention_award_cents"] == award

    # Fatal minimum floor cliff (84m * 612_511 = 51_450_924 < 51_451_000; 84m * 612_512 = 51_451_008)
    below_fatal_floor = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "fatal",
            "age_at_accident": 30,
            "monthly_earnings_cents": 612_511,
        },
    )
    assert below_fatal_floor["minimum_floor_applied"] is True
    assert below_fatal_floor["lump_sum_compensation_cents"] == 51_451_000

    above_fatal_floor = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "fatal",
            "age_at_accident": 30,
            "monthly_earnings_cents": 612_512,
        },
    )
    assert above_fatal_floor["minimum_floor_applied"] is False
    assert above_fatal_floor["lump_sum_compensation_cents"] == 51_451_008

    # PTI minimum floor cliff (96m * 608_562 = 58_421_952 < 58_422_000; 96m * 608_563 = 58_422_048)
    below_pti_floor = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "permanent_total_incapacity",
            "age_at_accident": 30,
            "monthly_earnings_cents": 608_562,
        },
    )
    assert below_pti_floor["minimum_floor_applied"] is True
    assert below_pti_floor["base_pti_compensation_cents"] == 58_422_000

    above_pti_floor = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "permanent_total_incapacity",
            "age_at_accident": 30,
            "monthly_earnings_cents": 608_563,
        },
    )
    assert above_pti_floor["minimum_floor_applied"] is False
    assert above_pti_floor["base_pti_compensation_cents"] == 58_422_048


def test_cap282_s11_5_floor_and_s10_uncapped_sick_leave() -> None:
    # Post-2025-04-17 s.11(5) floor: 571_000 cents
    low_s10 = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "periodical_sick_leave",
            "age_at_accident": 35,
            "monthly_earnings_cents": 570_999,
            "post_accident_earning_power_cents": 0,
            "sick_leave_days": 30,
        },
    )
    assert low_s10["effective_monthly_earnings_cents"] == 571_000
    assert low_s10["minimum_floor_applied"] is True
    assert low_s10["s10_earnings_ceiling_applied"] is False
    assert low_s10["monthly_earnings_ceiling_cents"] is None
    assert low_s10["periodical_payment_cents"] == 456_800

    at_floor_s10 = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "periodical_sick_leave",
            "age_at_accident": 35,
            "monthly_earnings_cents": 571_000,
            "post_accident_earning_power_cents": 0,
            "sick_leave_days": 30,
        },
    )
    assert at_floor_s10["effective_monthly_earnings_cents"] == 571_000
    assert at_floor_s10["minimum_floor_applied"] is False
    assert at_floor_s10["periodical_payment_cents"] == 456_800

    # Pre-2025-04-17 s.11(5) floor: 550_000 cents
    pre_s10 = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-04-16",
            "claim_type": "periodical_sick_leave",
            "age_at_accident": 35,
            "monthly_earnings_cents": 400_000,
            "post_accident_earning_power_cents": 100_000,
            "sick_leave_days": 15,
        },
    )
    assert pre_s10["schedule_regime"] == "2023-04-13_to_2025-04-16"
    assert pre_s10["effective_monthly_earnings_cents"] == 550_000
    assert pre_s10["minimum_floor_applied"] is True
    assert pre_s10["periodical_payment_cents"] == (450_000 * 4 * 15) // (5 * 30)

    # Lump sum with earnings below s.11(5) minimum still clamps effective earnings to 571_000
    low_fatal = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "fatal",
            "age_at_accident": 56,
            "monthly_earnings_cents": 300_000,
        },
    )
    assert low_fatal["effective_monthly_earnings_cents"] == 571_000
    assert low_fatal["minimum_floor_applied"] is True
    assert low_fatal["lump_sum_compensation_cents"] == 51_451_000

    # Post-accident earning power >= effective earnings yields 0 periodical payment
    no_loss_s10 = execute_tool(
        "hk_employees_comp_eval",
        {
            "accident_date": "2025-06-01",
            "claim_type": "periodical_sick_leave",
            "age_at_accident": 40,
            "monthly_earnings_cents": 2_000_000,
            "post_accident_earning_power_cents": 2_500_000,
            "sick_leave_days": 30,
        },
    )
    assert no_loss_s10["periodical_payment_cents"] == 0
    assert no_loss_s10["total_statutory_payable_cents"] == 0


def test_cap282_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid_base = {
            "accident_date": "2025-04-17",
            "claim_type": "fatal",
            "age_at_accident": 34,
            "monthly_earnings_cents": 5_500_000,
        }
        ok_resp = client.post("/v1/eval/hk_employees_comp_eval", json=valid_base)
        assert ok_resp.status_code == 200

        bad_bodies = (
            {**valid_base, "accident_date": "2023-04-12"},
            {**valid_base, "accident_date": "2025-13-01"},
            {**valid_base, "claim_type": "temporary_unknown"},
            {**valid_base, "age_at_accident": 0},
            {**valid_base, "age_at_accident": 151},
            {**valid_base, "age_at_accident": 34.0},
            {**valid_base, "monthly_earnings_cents": -1},
            {**valid_base, "monthly_earnings_cents": 55000.0},
            {**valid_base, "claim_type": "permanent_partial_incapacity", "loss_of_earning_capacity_bps": 0},
            {**valid_base, "claim_type": "permanent_partial_incapacity", "loss_of_earning_capacity_bps": 10_001},
            {**valid_base, "claim_type": "periodical_sick_leave", "sick_leave_days": 1097},
            {**valid_base, "employee_headcount": 0},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_employees_comp_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
