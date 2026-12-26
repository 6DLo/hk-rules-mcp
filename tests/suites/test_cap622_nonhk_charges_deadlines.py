"""Unit, boundary-sweep, rollover, month-end clamping, monotonicity, and HTTP 422 tests for Cap. 622 Part 8 & Part 16."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap622_nonhk_charges_deadlines import TOOLS

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_nonhk_charges_deadlines.json"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool("hk_cap622_charges_nonhk_eval", payload)


def test_schema_omits_mode_breaking_defaults() -> None:
    props = TOOLS[0]["inputSchema"]["properties"]
    assert "default" not in props["delivery_channel"]
    assert "default" not in props["change_form"]
    assert props["severe_weather_dates"]["maxItems"] == 64


def test_all_vectors_pass_and_carry_fact_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    assert len(doc["vectors"]) >= 16
    for vec in doc["vectors"]:
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        prov_files = [p["file"] for p in res["fact_provenance"]]
        assert prov_files == [
            "facts/cap622_nonhk_charges_deadlines.json",
            "facts/hk_public_holidays.json",
        ]
        assert len(res["lean_theorems"]) == 15


def test_nm1_month_end_clamping_and_saturday_no_extension() -> None:
    # 2026-01-31 + 1 calendar month = Saturday 2026-02-28 (28 days, NOT +30 days, NO Saturday extension)
    for filing, expected_on_time, expected_late in (
        ("2026-02-27", True, 0),
        ("2026-02-28", True, 0),
        ("2026-03-01", False, 1),
        ("2026-03-02", False, 2),
    ):
        res = _run(
            {
                "mode": "charge_registration_nm1",
                "creation_date": "2026-01-31",
                "filing_date": filing,
            }
        )
        assert res["raw_deadline_date"] == "2026-02-28"
        assert res["deadline_date"] == "2026-02-28"
        assert res["rollover_days"] == 0
        assert res["raw_due_is_non_holiday_saturday"] is True
        assert res["is_on_time"] is expected_on_time
        assert res["days_late"] == expected_late
        assert res["fee_cents"] == 34_000
        assert res["void_against_liquidator_and_creditors"] is (not expected_on_time)
        assert res["debt_immediately_payable_lender_option"] is (not expected_on_time)
        assert res["court_extension_required_s346"] is (not expected_on_time)
        assert res["registrar_waiver_permitted"] is False
        assert ("stale_weight_warning" in res) is (not expected_on_time)

    # Leap year 2024-01-31 -> 2024-02-29 (Thursday)
    for filing, expected_on_time, expected_late in (
        ("2024-02-28", True, 0),
        ("2024-02-29", True, 0),
        ("2024-03-01", False, 1),
    ):
        res = _run(
            {
                "mode": "charge_registration_nm1",
                "creation_date": "2024-01-31",
                "filing_date": filing,
            }
        )
        assert res["deadline_date"] == "2024-02-29"
        assert res["is_on_time"] is expected_on_time
        assert res["days_late"] == expected_late

    # 31-day month 2026-03-31 -> 2026-04-30 (30 days), and 2026-03-15 -> 2026-04-15 (31 days)
    res_30 = _run(
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2026-03-31",
            "filing_date": "2026-04-30",
        }
    )
    assert res_30["deadline_date"] == "2026-04-30"
    assert res_30["is_on_time"] is True
    assert res_30["days_from_anchor"] == 30

    res_31 = _run(
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2026-03-15",
            "filing_date": "2026-04-15",
        }
    )
    assert res_31["deadline_date"] == "2026-04-15"
    assert res_31["is_on_time"] is True
    assert res_31["days_from_anchor"] == 31


def test_cap1_s71_sunday_holiday_and_severe_weather_rollovers() -> None:
    # NM1: 2026-01-01 + 1m = Sunday 2026-02-01 -> Monday 2026-02-02
    r_sun = _run(
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2026-01-01",
            "filing_date": "2026-02-02",
        }
    )
    assert r_sun["raw_deadline_date"] == "2026-02-01"
    assert r_sun["deadline_date"] == "2026-02-02"
    assert r_sun["rollover_days"] == 1
    assert r_sun["is_on_time"] is True

    # NM1: 2026-04-01 + 1m = Labour Day (2026-05-01, Fri) -> Saturday 2026-05-02
    r_hol = _run(
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2026-04-01",
            "filing_date": "2026-05-02",
        }
    )
    assert r_hol["raw_deadline_date"] == "2026-05-01"
    assert r_hol["deadline_date"] == "2026-05-02"
    assert r_hol["rollover_days"] == 1
    assert r_hol["raw_due_is_non_holiday_saturday"] is False
    assert r_hol["is_on_time"] is True

    # NN3: 2026-01-04 + 42d = Sunday 2026-02-15 -> Monday 2026-02-16 (on time, HK$180)
    r_nn3_sun = _run(
        {
            "mode": "nonhk_annual_return_nn3",
            "anniversary_date": "2026-01-04",
            "filing_date": "2026-02-16",
        }
    )
    assert r_nn3_sun["raw_deadline_date"] == "2026-02-15"
    assert r_nn3_sun["deadline_date"] == "2026-02-16"
    assert r_nn3_sun["rollover_days"] == 1
    assert r_nn3_sun["is_on_time"] is True
    assert r_nn3_sun["delay_band_index"] == 0
    assert r_nn3_sun["fee_cents"] == 18_000

    # Severe weather on Wednesday 2026-06-10 rolls NN1 deadline to Thursday 2026-06-11
    r_sw = _run(
        {
            "mode": "nonhk_initial_registration_nn1",
            "place_of_business_established_date": "2026-05-10",
            "filing_date": "2026-06-11",
            "severe_weather_dates": ["2026-06-10"],
        }
    )
    assert r_sw["raw_deadline_date"] == "2026-06-10"
    assert r_sw["deadline_date"] == "2026-06-11"
    assert r_sw["rollover_days"] == 1
    assert r_sw["is_on_time"] is True
    assert "severe_weather_note" not in r_sw

    # Late result without severe_weather_dates carries severe_weather_note
    r_late = _run(
        {
            "mode": "nonhk_initial_registration_nn1",
            "place_of_business_established_date": "2026-05-10",
            "filing_date": "2026-06-11",
        }
    )
    assert r_late["is_on_time"] is False
    assert "severe_weather_note" in r_late


def test_nn1_initial_registration_boundary_and_channel_fees() -> None:
    for channel, expected_fee in (("electronic", 154_500), ("hard_copy", 172_000)):
        for filing, on_time, days_late in (
            ("2026-02-27", True, 0),
            ("2026-02-28", True, 0),
            ("2026-03-01", False, 1),
        ):
            res = _run(
                {
                    "mode": "nonhk_initial_registration_nn1",
                    "place_of_business_established_date": "2026-01-31",
                    "filing_date": filing,
                    "delivery_channel": channel,
                }
            )
            assert res["form"] == "NN1"
            assert res["deadline_date"] == "2026-02-28"
            assert res["is_on_time"] is on_time
            assert res["days_late"] == days_late
            assert res["fee_cents"] == expected_fee
            assert res["max_fine_cents"] == 5_000_000
            assert res["daily_default_fine_cents"] == 100_000
            assert res["void_against_liquidator_and_creditors"] is False
            assert res["court_extension_required_s346"] is False
            assert res["registrar_waiver_permitted"] is False


def test_nn3_threshold_minus1_exact_plus1_sweeps_and_monotonicity() -> None:
    anniv = dt.date(2026, 1, 1)
    cases = [
        ("2026-02-11", 0, 18_000, True, 0),
        ("2026-02-12", 0, 18_000, True, 0),
        ("2026-02-13", 1, 120_000, False, 1),
        ("2026-03-31", 1, 120_000, False, 47),
        ("2026-04-01", 1, 120_000, False, 48),
        ("2026-04-02", 2, 240_000, False, 49),
        ("2026-06-30", 2, 240_000, False, 138),
        ("2026-07-01", 2, 240_000, False, 139),
        ("2026-07-02", 3, 360_000, False, 140),
        ("2026-09-30", 3, 360_000, False, 230),
        ("2026-10-01", 3, 360_000, False, 231),
        ("2026-10-02", 4, 480_000, False, 232),
    ]
    prev_band = 0
    prev_fee = 0
    for filing_iso, exp_band, exp_fee, exp_on_time, exp_late in cases:
        res = _run(
            {
                "mode": "nonhk_annual_return_nn3",
                "anniversary_date": anniv.isoformat(),
                "filing_date": filing_iso,
            }
        )
        assert res["delay_band_index"] == exp_band, filing_iso
        assert res["fee_cents"] == exp_fee, filing_iso
        assert res["is_on_time"] is exp_on_time, filing_iso
        assert res["days_late"] == exp_late, filing_iso
        assert res["registrar_waiver_permitted"] is False
        assert res["max_fine_cents"] == 5_000_000
        assert res["daily_default_fine_cents"] == 100_000
        assert res["delay_band_index"] >= prev_band
        assert res["fee_cents"] >= prev_fee
        prev_band = res["delay_band_index"]
        prev_fee = res["fee_cents"]


def test_nn3_month_end_clamping_cutoffs() -> None:
    # 2026-01-31 + 42d = Saturday 2026-03-14 (non-holiday Saturday -> no extension)
    res = _run(
        {
            "mode": "nonhk_annual_return_nn3",
            "anniversary_date": "2026-01-31",
            "filing_date": "2026-04-30",
        }
    )
    assert res["raw_deadline_date"] == "2026-03-14"
    assert res["deadline_date"] == "2026-03-14"
    assert res["raw_due_is_non_holiday_saturday"] is True
    assert res["month3_cutoff_date"] == "2026-04-30"
    assert res["month6_cutoff_date"] == "2026-07-31"
    assert res["month9_cutoff_date"] == "2026-10-31"
    assert res["delay_band_index"] == 1
    assert res["fee_cents"] == 120_000

    res_late = _run(
        {
            "mode": "nonhk_annual_return_nn3",
            "anniversary_date": "2026-01-31",
            "filing_date": "2026-05-01",
        }
    )
    assert res_late["delay_band_index"] == 2
    assert res_late["fee_cents"] == 240_000


def test_nonhk_change_notice_exact_s791_penalty_tiers_and_boundaries() -> None:
    expected_penalties = {
        "NN6": (2_500_000, 70_000, "s. 791(6)"),
        "NN7": (2_500_000, 70_000, "s. 791(6)"),
        "NN8": (2_500_000, 70_000, "s. 791(6)"),
        "NN9": (5_000_000, 100_000, "s. 791(7)"),
    }
    for form, (exp_max, exp_daily, exp_sub) in expected_penalties.items():
        for filing, on_time, days_late in (
            ("2026-02-27", True, 0),
            ("2026-02-28", True, 0),
            ("2026-03-01", False, 1),
        ):
            res = _run(
                {
                    "mode": "nonhk_change_notice",
                    "change_date": "2026-01-31",
                    "filing_date": filing,
                    "change_form": form,
                }
            )
            assert res["form"] == form
            assert exp_sub in res["statutory_section"]
            assert res["deadline_date"] == "2026-02-28"
            assert res["is_on_time"] is on_time
            assert res["days_late"] == days_late
            assert res["fee_cents"] == 0
            assert res["max_fine_cents"] == exp_max
            assert res["daily_default_fine_cents"] == exp_daily
            assert res["registrar_waiver_permitted"] is False


def test_holiday_coverage_guard_steps_down_outside_pinned_years() -> None:
    res = _run(
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2090-01-01",
            "filing_date": "2090-02-01",
        }
    )
    assert res["holiday_coverage_complete"] is False
    assert res["verification_tier"] == "tier1_official_vectors"


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"mode": "invalid_mode", "creation_date": "2026-01-01", "filing_date": "2026-01-10"},
        {"mode": "charge_registration_nm1", "filing_date": "2026-01-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2014-03-02", "filing_date": "2014-03-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-03-10", "filing_date": "2026-03-09"},
        {"mode": "charge_registration_nm1", "creation_date": " 2026-01-01", "filing_date": "2026-01-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01 ", "filing_date": "2026-01-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": " 2026-01-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": "2026-01-10", "severe_weather_dates": [" 2026-02-01"]},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": "2026-01-10", "severe_weather_dates": ["2026-01-01"] * 65},
        {"mode": "charge_registration_nm1", "anniversary_date": "2026-01-01", "filing_date": "2026-01-10"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": "2026-01-10", "delivery_channel": "electronic"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": "2026-01-10", "change_form": "NN6"},
        {"mode": "charge_registration_nm1", "creation_date": "2026-01-01", "filing_date": "2026-01-10", "unknown_field": 1},
        {"mode": "nonhk_initial_registration_nn1", "place_of_business_established_date": "2026-01-01", "filing_date": "2026-01-10", "delivery_channel": "fax"},
        {"mode": "nonhk_change_notice", "change_date": "2026-01-01", "filing_date": "2026-01-10", "change_form": "NN1"},
        {"mode": "nonhk_annual_return_nn3", "anniversary_date": "2026-02-30", "filing_date": "2026-03-01"},
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    try:
        resp = client.post("/v1/eval/hk_cap622_charges_nonhk_eval", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
