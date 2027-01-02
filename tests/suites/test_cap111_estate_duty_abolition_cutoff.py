"""Unit, boundary-sweep, monotonicity, vector, and HTTP 422 tests for Cap. 111 Estate Duty."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap111_estate_duty_abolition_cutoff.json"
TOOL_NAME = "hk_cap111_estate_duty_eval"


def _eval(payload: dict[str, Any]) -> dict[str, Any]:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        return dict(execute_tool(TOOL_NAME, payload))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_all_vectors_pass() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["tool"] == TOOL_NAME
        assert vec["source_type"] == "clean_room_synthetic"
        out = _eval(vec["input"])
        assert out["ok"] is True
        for key, expected_val in vec["expect"].items():
            assert out[key] == expected_val, f"{vec['id']} field {key}: got {out[key]!r}, expected {expected_val!r}"
        assert out["fact_provenance"]["sha256"]


def test_abolition_and_part_date_boundaries() -> None:
    # Cap. 111 s. 2 lower boundary (1916-01-01)
    pre_1916 = _eval({"mode": "estate_duty_eval", "date_of_death": "1915-12-31", "principal_value_cents": 800_000_000})
    assert pre_1916["regime_applied"] == "pre_commencement_pre_1916_01_01"
    assert pre_1916["estate_duty_applies"] is False
    assert pre_1916["affidavit_required"] is False
    assert pre_1916["duty_cents"] == 0

    on_1916 = _eval(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "1916-01-01",
            "principal_value_cents": 800_000_000,
            "affidavit_delivered_date": "1917-01-02",
            "foreign_grant_obtained": False,
        }
    )
    assert on_1916["regime_applied"] == "pre_1996_schedule_out_of_scope"
    assert on_1916["verification_tier"] == "tier1_official_vectors"
    assert on_1916["s32_marginal_relief_applied"] is None
    assert on_1916["s16_limit_months"] == 12
    assert on_1916["s16_deadline_date"] == "1917-01-01"
    assert on_1916["s16_double_duty_applied"] is None

    # Pre-1996 step-down vs Part 22 start
    pre = _eval({"mode": "estate_duty_eval", "date_of_death": "1996-03-31", "principal_value_cents": 800_000_000})
    assert pre["regime_applied"] == "pre_1996_schedule_out_of_scope"
    assert pre["verification_tier"] == "tier1_official_vectors"
    assert pre["schedule_in_scope"] is False
    assert pre["s32_marginal_relief_applied"] is None
    assert pre["s16_double_duty_applied"] is None
    assert pre["duty_cents"] is None
    assert pre["lean_theorems"] == []

    p22 = _eval({"mode": "estate_duty_eval", "date_of_death": "1996-04-01", "principal_value_cents": 800_000_000})
    assert p22["regime_applied"] == "legacy_part22_1996_1997"
    assert p22["duty_cents"] == 48_000_000

    # Part 22 -> Part 23 boundary
    p22_end = _eval({"mode": "estate_duty_eval", "date_of_death": "1997-03-31", "principal_value_cents": 700_000_000})
    p23_start = _eval({"mode": "estate_duty_eval", "date_of_death": "1997-04-01", "principal_value_cents": 700_000_000})
    assert p22_end["regime_applied"] == "legacy_part22_1996_1997"
    assert p22_end["duty_cents"] == 42_000_000
    assert p23_start["regime_applied"] == "legacy_part23_1997_1998"
    assert p23_start["duty_cents"] == 0

    # Part 23 -> Part 24 boundary
    p23_end = _eval({"mode": "estate_duty_eval", "date_of_death": "1998-03-31", "principal_value_cents": 750_000_000})
    p24_start = _eval({"mode": "estate_duty_eval", "date_of_death": "1998-04-01", "principal_value_cents": 750_000_000})
    assert p23_end["regime_applied"] == "legacy_part23_1997_1998"
    assert p23_end["duty_cents"] == 45_000_000
    assert p24_start["regime_applied"] == "legacy_part24_1998_2005"
    assert p24_start["duty_cents"] == 0

    # Part 24 -> Part 25 boundary (flat HK$100, no s. 32 marginal relief)
    p24_end = _eval({"mode": "estate_duty_eval", "date_of_death": "2005-07-14", "principal_value_cents": 1_200_000_000})
    p25_start = _eval({"mode": "estate_duty_eval", "date_of_death": "2005-07-15", "principal_value_cents": 1_200_000_000})
    p25_narrow = _eval({"mode": "estate_duty_eval", "date_of_death": "2005-08-01", "principal_value_cents": 750_005_000})
    assert p24_end["regime_applied"] == "legacy_part24_1998_2005"
    assert p24_end["duty_cents"] == 180_000_000
    assert p25_start["regime_applied"] == "transitional_part25_2005_2006"
    assert p25_start["duty_cents"] == 10_000
    assert p25_narrow["duty_cents"] == 10_000
    assert p25_narrow["s32_marginal_relief_applied"] is False
    assert p25_narrow["marginal_cap_cents"] is None

    # Part 25 s. 16(1) doubling ("or amount", Ord. No. 21 of 2005 s. 9)
    p25_late = _eval(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "2005-07-20",
            "principal_value_cents": 2_000_000_000,
            "affidavit_delivered_date": "2006-07-21",
            "foreign_grant_obtained": False,
        }
    )
    assert p25_late["s16_double_duty_applied"] is True
    assert p25_late["duty_cents"] == 20_000

    # Part 25 -> Abolition boundary
    p25_end = _eval({"mode": "estate_duty_eval", "date_of_death": "2006-02-10", "principal_value_cents": 1_200_000_000})
    abol = _eval({"mode": "estate_duty_eval", "date_of_death": "2006-02-11", "principal_value_cents": 1_200_000_000})
    assert p25_end["regime_applied"] == "transitional_part25_2005_2006"
    assert p25_end["duty_cents"] == 10_000
    assert abol["regime_applied"] == "abolished_post_2006_02_11"
    assert abol["estate_duty_applies"] is False
    assert abol["cap10_probate_route"] is True
    assert abol["affidavit_required"] is False
    assert abol["duty_cents"] == 0

    # Pre-1916 / pre-1996 interest_check and quick_succession_relief
    int_pre1916 = _eval({"mode": "interest_check", "date_of_death": "1915-12-31", "payment_date": "1916-06-01", "unpaid_duty_cents": 100_000})
    assert int_pre1916["regime_applied"] == "pre_commencement_pre_1916_01_01"
    assert int_pre1916["estate_duty_applies"] is False
    assert int_pre1916["total_interest_cents"] == 0

    int_pre1996 = _eval({"mode": "interest_check", "date_of_death": "1995-06-01", "payment_date": "1996-06-01", "unpaid_duty_cents": 100_000})
    assert int_pre1996["verification_tier"] == "tier1_official_vectors"
    assert int_pre1996["lean_theorems"] == []

    qsr_pre1916 = _eval(
        {
            "mode": "quick_succession_relief",
            "first_death_date": "1915-12-31",
            "second_death_date": "1916-06-01",
            "property_kind": "leasehold_property",
            "second_death_property_duty_cents": 10_000_000,
        }
    )
    assert qsr_pre1916["s31_eligible"] is False
    assert qsr_pre1916["denial_reason"] == "first_death_pre_cap111_commencement_s2"
    assert qsr_pre1916["net_duty_cents"] == 10_000_000


@pytest.mark.parametrize(
    ("dod", "thresholds"),
    [
        ("1996-06-01", (650_000_000, 800_000_000, 950_000_000)),
        ("1997-06-01", (700_000_000, 850_000_000, 1_000_000_000)),
        ("2000-06-01", (750_000_000, 900_000_000, 1_050_000_000)),
        ("2005-08-01", (750_000_000, 750_010_000)),
    ],
)
def test_threshold_minus_one_exact_plus_one_monotonicity(dod: str, thresholds: tuple[int, ...]) -> None:
    points: list[int] = []
    for t in thresholds:
        points.extend((t - 1, t, t + 1))
    points = sorted(set(points))
    prev = -1
    for v in points:
        out = _eval({"mode": "estate_duty_eval", "date_of_death": dod, "principal_value_cents": v})
        duty = out["duty_cents"]
        assert isinstance(duty, int)
        assert duty >= prev, f"Monotonicity broken at {dod} v={v}: {duty} < {prev}"
        prev = duty


def test_part24_s32_breakeven_sweeps() -> None:
    # Band 1 break-even: 7,500,000 / 0.95 = 7,894,736.842...
    below = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 789_473_683})
    at = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 789_473_684})
    above = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 789_473_685})
    assert below["s32_marginal_relief_applied"] is True
    assert at["s32_marginal_relief_applied"] is False
    assert above["s32_marginal_relief_applied"] is False

    # Band 2 exact break-even: HK$9,500,000
    b2_below = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 949_999_900})
    b2_at = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 950_000_000})
    b2_above = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 950_000_100})
    assert b2_below["s32_marginal_relief_applied"] is True
    assert b2_below["s32_saving_cents"] == 90
    assert b2_at["s32_marginal_relief_applied"] is False
    assert b2_above["s32_marginal_relief_applied"] is False

    # Band 3 break-even: 9,450,000 / 0.85 = 11,117,647.058...
    b3_below = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 1_111_764_700})
    b3_above = _eval({"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 1_111_764_800})
    assert b3_below["s32_marginal_relief_applied"] is True
    assert b3_above["s32_marginal_relief_applied"] is False


def test_s16_and_s31_exact_boundaries() -> None:
    # s. 16 exact deadline day (on time) vs +1 day (doubled)
    on_time = _eval(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "2003-05-01",
            "principal_value_cents": 1_200_000_000,
            "affidavit_delivered_date": "2004-05-01",
            "foreign_grant_obtained": False,
        }
    )
    late = _eval(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "2003-05-01",
            "principal_value_cents": 1_200_000_000,
            "affidavit_delivered_date": "2004-05-02",
            "foreign_grant_obtained": False,
        }
    )
    fg_late = _eval(
        {
            "mode": "estate_duty_eval",
            "date_of_death": "2003-05-01",
            "principal_value_cents": 1_200_000_000,
            "affidavit_delivered_date": "2004-11-02",
            "foreign_grant_obtained": True,
        }
    )
    assert on_time["s16_double_duty_applied"] is False
    assert late["s16_double_duty_applied"] is True
    assert late["duty_cents"] == 2 * on_time["duty_cents"]
    assert fg_late["s16_double_duty_applied"] is True
    assert fg_late["duty_cents"] == 2 * on_time["duty_cents"]

    # s. 31 sliding scale exact year boundaries
    expected_bands = [
        ("2001-03-01", 50),
        ("2001-03-02", 40),
        ("2002-03-01", 40),
        ("2002-03-02", 30),
        ("2003-03-01", 30),
        ("2003-03-02", 20),
        ("2004-03-01", 20),
        ("2004-03-02", 10),
        ("2005-03-01", 10),
        ("2005-03-02", 0),
    ]
    for second_date, pct in expected_bands:
        out = _eval(
            {
                "mode": "quick_succession_relief",
                "first_death_date": "2000-03-01",
                "second_death_date": second_date,
                "property_kind": "leasehold_property",
                "second_death_property_duty_cents": 10_000_000,
            }
        )
        assert out["relief_pct"] == pct, f"{second_date}: expected {pct}%, got {out['relief_pct']}%"


def test_http_422_flat_json_rejections() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    bad_bodies: list[dict[str, Any]] = [
        {"mode": None, "date_of_death": "2006-02-11", "principal_value_cents": 0},
        {"mode": "estate_duty_eval", "date_of_death": " 2006-02-11", "principal_value_cents": 0},
        {"mode": "estate_duty_eval", "date_of_death": "2006-02-11", "principal_value_cents": -1},
        {"mode": "estate_duty_eval", "date_of_death": "2006-02-11", "principal_value_cents": True},
        {"mode": "estate_duty_eval", "date_of_death": "2006-02-11", "principal_value_cents": 100, "property_kind": None},
        {"mode": "estate_duty_eval", "date_of_death": "2005-01-01", "principal_value_cents": 100, "affidavit_delivered_date": "2005-06-01"},
        {"mode": "estate_duty_eval", "date_of_death": "2005-01-01", "principal_value_cents": 100, "affidavit_delivered_date": "2004-12-31", "foreign_grant_obtained": False},
        {"mode": "interest_check", "date_of_death": "2005-01-01", "payment_date": "2004-12-31", "unpaid_duty_cents": 100},
        {"mode": "interest_check", "date_of_death": "2005-01-01", "payment_date": "2005-06-01", "unpaid_duty_cents": 100, "foreign_grant_obtained": False},
        {"mode": "quick_succession_relief", "first_death_date": "2002-01-01", "second_death_date": "2001-12-31", "property_kind": "leasehold_property", "second_death_property_duty_cents": 100},
        {"mode": "quick_succession_relief", "first_death_date": "2001-01-01", "second_death_date": "2002-01-01", "property_kind": "shares", "second_death_property_duty_cents": 100},
        {"mode": "estate_duty_eval", "date_of_death": "2001-02-29", "principal_value_cents": 0},
        {"mode": "estate_duty_eval", "date_of_death": "2001-01-01", "principal_value_cents": 100, "extra_field": 1},
    ]
    try:
        with TestClient(app) as client:
            for body in bad_bodies:
                resp = client.post(f"/v1/eval/{TOOL_NAME}", json=body)
                assert resp.status_code == 422, f"Expected 422 for {body}, got {resp.status_code}: {resp.text}"
            # Positive flat-JSON check
            ok_resp = client.post(
                f"/v1/eval/{TOOL_NAME}",
                json={"mode": "estate_duty_eval", "date_of_death": "2006-02-11", "principal_value_cents": 1_000_000_000},
            )
            assert ok_resp.status_code == 200
            assert ok_resp.json()["duty_cents"] == 0
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
