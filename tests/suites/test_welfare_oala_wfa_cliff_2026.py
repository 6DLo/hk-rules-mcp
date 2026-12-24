"""Unit tests, boundary sweeps, worked vectors, and HTTP 422 checks for welfare_oala_wfa_cliff_2026 (#170)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_OALA_WFA = "hk_oala_wfa_eval"
TOOL_CLIFF = "hk_benefit_cliff_eval"
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "welfare_oala_wfa_cliff_2026.json"


def _assert_subset(actual: dict[str, Any], expected: dict[str, Any]) -> None:
    for key, val in expected.items():
        assert actual[key] == val, f"{key}: expected {val!r}, got {actual.get(key)!r}"


def test_worked_vectors_suite() -> None:
    data = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    assert len(data["vectors"]) >= 3
    for vec in data["vectors"]:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True, vec["id"]
        _assert_subset(res, vec["expect"])


@pytest.mark.parametrize(
    "date_iso,expected_regime,expected_allowance,s_inc,s_ass,c_inc,c_ass",
    [
        ("2026-01-31", "2025_26", 425000, 1077000, 40600000, 1644000, 61600000),
        ("2026-02-01", "2026_27", 434500, 1090000, 41500000, 1668000, 63000000),
    ],
)
def test_oala_regime_cutoff_and_limits(
    date_iso: str,
    expected_regime: str,
    expected_allowance: int,
    s_inc: int,
    s_ass: int,
    c_inc: int,
    c_ass: int,
) -> None:
    single_ok = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": date_iso,
            "applicant_age": 65,
            "marital_status": "single",
            "base_monthly_income_cents": s_inc,
            "gross_assets_cents": s_ass,
        },
    )
    assert single_ok["regime"] == expected_regime
    assert single_ok["eligible"] is True
    assert single_ok["monthly_allowance_cents"] == expected_allowance

    single_over_inc = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": date_iso,
            "applicant_age": 65,
            "marital_status": "single",
            "base_monthly_income_cents": s_inc + 1,
            "gross_assets_cents": s_ass,
        },
    )
    assert single_over_inc["eligible"] is False
    assert single_over_inc["monthly_allowance_cents"] == 0

    couple_ok = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": date_iso,
            "applicant_age": 65,
            "marital_status": "married",
            "spouse_age": 65,
            "spouse_also_eligible_oala": True,
            "base_monthly_income_cents": c_inc,
            "gross_assets_cents": c_ass,
        },
    )
    assert couple_ok["eligible"] is True
    assert couple_ok["couple_total_monthly_allowance_cents"] == expected_allowance * 2


def test_oala_age_and_disregard_boundaries() -> None:
    age_64 = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": "2026-06-01",
            "applicant_age": 64,
            "marital_status": "single",
            "base_monthly_income_cents": 0,
            "gross_assets_cents": 0,
        },
    )
    assert age_64["eligible"] is False
    assert age_64["age_pass"] is False

    # Co-residing adult children excluded completely
    with_children = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": "2026-06-01",
            "applicant_age": 70,
            "marital_status": "single",
            "base_monthly_income_cents": 100000,
            "gross_assets_cents": 10000000,
            "co_residing_children_income_cents": 50000000,
            "co_residing_children_assets_cents": 500000000,
        },
    )
    assert with_children["eligible"] is True
    assert with_children["co_residing_children_excluded"] is True
    assert with_children["countable_monthly_income_cents"] == 100000
    assert with_children["countable_assets_cents"] == 10000000

    # Spouse aged 65 does NOT receive under-65 MPF disregard
    sp65 = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": "2026-06-01",
            "applicant_age": 66,
            "marital_status": "married",
            "spouse_age": 65,
            "base_monthly_income_cents": 1700000,
            "gross_assets_cents": 95000000,
            "spouse_under_65_mpf_tvc_accrued_cents": 40000000,
            "spouse_under_65_mandatory_mpf_monthly_cents": 150000,
        },
    )
    assert sp65["spouse_under_65_disregard_applied"] is False
    assert sp65["eligible"] is False

    # Spouse aged 64 DOES receive under-65 MPF disregard
    sp64 = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": "2026-06-01",
            "applicant_age": 66,
            "marital_status": "married",
            "spouse_age": 64,
            "base_monthly_income_cents": 1700000,
            "gross_assets_cents": 95000000,
            "spouse_under_65_mpf_tvc_accrued_cents": 40000000,
            "spouse_under_65_mandatory_mpf_monthly_cents": 150000,
        },
    )
    assert sp64["spouse_under_65_disregard_applied"] is True
    assert sp64["eligible"] is True

    # Surrender value adds back to countable assets
    surrendered = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "oala",
            "assessment_date": "2026-06-01",
            "applicant_age": 65,
            "marital_status": "single",
            "base_monthly_income_cents": 0,
            "gross_assets_cents": 60000000,
            "annuity_lump_sum_premium_cents": 50000000,
            "annuity_surrender_value_cents": 31500100,
        },
    )
    assert surrendered["countable_assets_cents"] == 41500100
    assert surrendered["eligible"] is False


@pytest.mark.parametrize("hours_tenths,expected_tier", [(1439, "none"), (1440, "basic"), (1679, "basic"), (1680, "medium"), (1919, "medium"), (1920, "higher")])
def test_wfa_standard_hour_boundaries(hours_tenths: int, expected_tier: str) -> None:
    res = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "wfa",
            "assessment_date": "2026-05-01",
            "household_size": 2,
            "eligible_children": 0,
            "working_hours_tenths": hours_tenths,
            "monthly_income_cents": 1000000,
            "household_assets_cents": 10000000,
        },
    )
    assert res["hour_tier"] == expected_tier
    assert res["eligible"] is (expected_tier != "none")


@pytest.mark.parametrize("hours_tenths,expected_tier", [(359, "none"), (360, "basic"), (539, "basic"), (540, "medium"), (719, "medium"), (720, "higher")])
def test_wfa_single_parent_hour_boundaries(hours_tenths: int, expected_tier: str) -> None:
    res = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "wfa",
            "assessment_date": "2026-05-01",
            "household_size": 2,
            "eligible_children": 1,
            "working_hours_tenths": hours_tenths,
            "monthly_income_cents": 1000000,
            "household_assets_cents": 10000000,
            "is_single_parent": True,
        },
    )
    assert res["hour_tier"] == expected_tier
    assert res["eligible"] is (expected_tier != "none")


def test_wfa_plateaus_assets_cssa_and_regime_cutoff() -> None:
    # 2025/26 vs 2026/27 cutoff
    pre = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "wfa",
            "assessment_date": "2026-03-31",
            "household_size": 4,
            "eligible_children": 1,
            "working_hours_tenths": 1920,
            "monthly_income_cents": 2580000,
            "household_assets_cents": 60000000,
        },
    )
    assert pre["regime"] == "2025_26"
    assert pre["income_band"] == "full"
    assert pre["asset_pass"] is True

    post = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "wfa",
            "assessment_date": "2026-04-01",
            "household_size": 5,
            "eligible_children": 1,
            "working_hours_tenths": 1920,
            "monthly_income_cents": 2650000,
            "household_assets_cents": 67500000,
        },
    )
    assert post["regime"] == "2026_27"
    assert post["income_plateau_kind"] == "4p_5p_plateau"
    assert post["full_income_limit_cents"] == 2650000
    assert post["asset_limit_cents"] == 67500000

    # 6p..10+ plateau
    for sz, expected_asset in [(6, 73100000), (7, 78100000), (8, 81600000), (9, 90400000), (10, 97400000), (14, 97400000)]:
        r = execute_tool(
            TOOL_OALA_WFA,
            {
                "scheme": "wfa",
                "assessment_date": "2026-05-01",
                "household_size": sz,
                "eligible_children": 1,
                "working_hours_tenths": 1920,
                "monthly_income_cents": 2760000,
                "household_assets_cents": expected_asset,
            },
        )
        assert r["income_plateau_kind"] == "6p_plus_plateau"
        assert r["full_income_limit_cents"] == 2760000
        assert r["three_quarter_income_limit_cents"] == 3310000
        assert r["half_income_limit_cents"] == 3860000
        assert r["asset_limit_cents"] == expected_asset
        assert r["eligible"] is True

    # CSSA blocks WFA
    cssa = execute_tool(
        TOOL_OALA_WFA,
        {
            "scheme": "wfa",
            "assessment_date": "2026-05-01",
            "household_size": 4,
            "eligible_children": 2,
            "working_hours_tenths": 1920,
            "monthly_income_cents": 1500000,
            "household_assets_cents": 10000000,
            "receiving_cssa": True,
        },
    )
    assert cssa["eligible"] is False
    assert cssa["total_monthly_allowance_cents"] == 0


def test_benefit_cliff_prh_and_olas_gates() -> None:
    # 4p PRH ordinary income limit is 3,202,000 cents
    res = execute_tool(
        TOOL_CLIFF,
        {
            "assessment_date": "2026-05-01",
            "household_size": 4,
            "eligible_children": 2,
            "working_hours_tenths": 1920,
            "household_assets_cents": 40000000,
            "base_monthly_income_cents": 3202000,
            "new_monthly_income_cents": 3202100,
            "include_prh_gate": True,
            "include_legal_aid_gate": True,
            "legal_aid_disposable_capital_cents": 6808000,
            "legal_aid_applicant_age": 40,
        },
    )
    assert res["prh_eligible_base"] is True
    assert res["prh_eligible_new"] is False
    assert res["prh_gate_breached"] is True
    # 12 * 3,202,000 + 6,808,000 = 45,232,000 (exact OLAS limit pre-2026-12-04)
    assert res["olas_eligible_base"] is True
    assert res["olas_eligible_new"] is False
    assert res["olas_gate_breached"] is True
    assert res["any_gate_breached"] is True


def test_http_422_bad_inputs() -> None:
    client = TestClient(app)
    bad_cases = [
        (TOOL_OALA_WFA, {"scheme": "oala", "assessment_date": "2026-05-01", "household_size": 2}),
        (
            TOOL_OALA_WFA,
            {
                "scheme": "wfa",
                "assessment_date": "2026-05-01",
                "household_size": 2,
                "eligible_children": 2,
                "working_hours_tenths": 1500,
                "monthly_income_cents": 1000000,
                "household_assets_cents": 10000000,
            },
        ),
        (
            TOOL_OALA_WFA,
            {
                "scheme": "wfa",
                "assessment_date": "2026-05-01",
                "household_size": 2,
                "eligible_children": 0,
                "working_hours_tenths": 400,
                "monthly_income_cents": 1000000,
                "household_assets_cents": 10000000,
                "is_single_parent": True,
            },
        ),
        (
            TOOL_CLIFF,
            {
                "assessment_date": "2026-05-01",
                "household_size": 4,
                "eligible_children": 1,
                "working_hours_tenths": 1920,
                "household_assets_cents": 10000000,
                "base_monthly_income_cents": 2000000,
                "new_monthly_income_cents": 1999900,
            },
        ),
        (
            TOOL_CLIFF,
            {
                "assessment_date": "2026-03-31",
                "household_size": 4,
                "eligible_children": 1,
                "working_hours_tenths": 1920,
                "household_assets_cents": 10000000,
                "base_monthly_income_cents": 2000000,
                "new_monthly_income_cents": 2100000,
                "include_prh_gate": True,
            },
        ),
        (
            TOOL_CLIFF,
            {
                "assessment_date": "2026-03-26",
                "household_size": 4,
                "eligible_children": 1,
                "working_hours_tenths": 1920,
                "household_assets_cents": 10000000,
                "base_monthly_income_cents": 2000000,
                "new_monthly_income_cents": 2100000,
                "include_legal_aid_gate": True,
            },
        ),
    ]
    for tool_name, payload in bad_cases:
        resp = client.post(f"/v1/eval/{tool_name}", json=payload)
        assert resp.status_code == 422, (tool_name, payload, resp.status_code, resp.text)
