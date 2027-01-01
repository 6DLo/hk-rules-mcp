"""Unit, boundary-sweep, and unwrapped HTTP 422 tests for Cap. 628 FIRO / Cap. 628B LAC / Cap. 628C Stay."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap628_fi_resolution_lac_stay import (
    MAX_AMOUNT_CENTS,
    MAX_BPS,
    MAX_MONTHS,
    MAX_SEVERE_WEATHER_DATES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap628_fi_resolution_eval"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2026-06-15",
        "entity_role": "resolution_entity",
        "is_gsib": False,
        "capital_component_bps": 800,
        "resolution_component_bps": 800,
        "leverage_capital_component_bps": 300,
        "leverage_resolution_component_bps": 300,
        "eligible_lac_cents": 16_000_000_000,
        "rwa_cents": 100_000_000_000,
        "leverage_exposure_cents": 100_000_000_000,
        "debt_remaining_maturity_months": 12,
        "debt_denomination_cents": 200_000_000,
    }
    payload.update(overrides)
    return payload


def _mat_sub(**overrides: Any) -> dict[str, Any]:
    payload = _base(entity_role="material_subsidiary", internal_lac_scalar_bps=7500)
    payload.pop("debt_remaining_maturity_months", None)
    payload.pop("debt_denomination_cents", None)
    payload.update(overrides)
    return payload


def test_cap628_worked_vectors_and_unique_ids() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap628_fi_resolution_lac_stay.json").read_text(encoding="utf-8")
    )
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res.get(key), expected)


def test_cap628_regime_cutoff_boundaries() -> None:
    assert execute_tool(TOOL, _base(assessment_date="2017-07-06"))["firo_in_force"] is False
    assert execute_tool(TOOL, _base(assessment_date="2017-07-07"))["firo_in_force"] is True

    assert execute_tool(TOOL, _base(assessment_date="2018-12-13"))["lac_rules_in_force"] is False
    assert execute_tool(TOOL, _base(assessment_date="2018-12-14"))["lac_rules_in_force"] is True

    assert execute_tool(TOOL, _base(assessment_date="2018-12-31"))["tlac_phase"] == "pre_tlac"
    assert execute_tool(TOOL, _base(assessment_date="2019-01-01"))["tlac_phase"] == "phase1_2019"
    assert execute_tool(TOOL, _base(assessment_date="2021-12-31"))["tlac_phase"] == "phase1_2019"
    assert execute_tool(TOOL, _base(assessment_date="2022-01-01"))["tlac_phase"] == "phase2_2022"

    assert execute_tool(TOOL, _base(assessment_date="2021-08-26"))["stay_rules_in_force"] is False
    assert execute_tool(TOOL, _base(assessment_date="2021-08-27"))["stay_rules_in_force"] is True


def test_cap628b_threshold_tlac_and_scalar_sweeps() -> None:
    # Phase-1 G-SIB TLAC floors (1600 bps RWA, 600 bps LRE)
    r_p1 = execute_tool(
        TOOL,
        _base(
            assessment_date="2021-12-31",
            is_gsib=True,
            capital_component_bps=500,
            resolution_component_bps=500,
            leverage_capital_component_bps=200,
            leverage_resolution_component_bps=200,
            rwa_cents=100_000_000_000,
            leverage_exposure_cents=100_000_000_000,
            eligible_lac_cents=16_000_000_000,
        ),
    )
    assert r_p1["gsib_rwa_floor_bps"] == 1600
    assert r_p1["gsib_lre_floor_bps"] == 600
    assert r_p1["lac_ratio_compliant"] is True

    # Phase-2 LRE 675 bps binding cliff & >HK$20T exposure support
    big_lre = 2_500_000_000_000_000  # HK$25T
    req_big = (big_lre * 675 + 9999) // 10_000
    for elig, ok, shortfall in [(req_big - 1, False, 1), (req_big, True, 0)]:
        r_big = execute_tool(
            TOOL,
            _base(
                is_gsib=True,
                rwa_cents=100_000_000_000,
                leverage_exposure_cents=big_lre,
                eligible_lac_cents=elig,
            ),
        )
        assert r_big["lac_binding_constraint"] == "leverage"
        assert r_big["lac_ratio_compliant"] is ok
        assert r_big["lac_shortfall_cents"] == shortfall

    # Internal LAC scalar bounds (non-HK parent: [7500, 9000]; HK parent: [7500, 10000])
    # Invalid scalar MUST yield lac_ratio_compliant=False and overall_compliant=False
    for scalar, expected in [(7499, False), (7500, True), (9000, True), (9001, False)]:
        r = execute_tool(
            TOOL,
            _mat_sub(
                parent_in_hong_kong=False,
                internal_lac_scalar_bps=scalar,
                eligible_lac_cents=20_000_000_000,
            ),
        )
        assert r["internal_lac_scalar_valid"] is expected
        assert r["lac_ratio_compliant"] is expected
        assert r["overall_compliant"] is expected
        assert r["debt_gate_status"] == "not_applicable"
        assert r["debt_instrument_qualifying"] is None

    for scalar, expected in [(7499, False), (7500, True), (9001, True), (10000, True)]:
        r = execute_tool(
            TOOL,
            _mat_sub(
                parent_in_hong_kong=True,
                internal_lac_scalar_bps=scalar,
                eligible_lac_cents=20_000_000_000,
            ),
        )
        assert r["internal_lac_scalar_valid"] is expected
        assert r["lac_ratio_compliant"] is expected
        assert r["overall_compliant"] is expected

    # Sch. 1 external debt maturity & denomination boundaries (resolution_entity only)
    for months, ok in [(11, False), (12, True), (13, True)]:
        assert execute_tool(TOOL, _base(debt_remaining_maturity_months=months))["debt_maturity_compliant"] is ok
    for denom, ok in [(199_999_999, False), (200_000_000, True), (200_000_001, True)]:
        assert execute_tool(TOOL, _base(debt_denomination_cents=denom))["debt_denomination_compliant"] is ok

    # Short external debt values on material_subsidiary do NOT fail overall_compliant
    r_ms_debt = execute_tool(
        TOOL,
        _mat_sub(debt_remaining_maturity_months=1, debt_denomination_cents=100),
    )
    assert r_ms_debt["debt_gate_status"] == "not_applicable"
    assert r_ms_debt["overall_compliant"] is True

    # Exact non-double-ceiling product for material_subsidiary: 6.75% * 75% = 5.0625% on HK$2B = HK$101.25M
    for elig, ok, shortfall in [(10_125_000_000, True, 0), (10_124_999_999, False, 1)]:
        r_exact = execute_tool(
            TOOL,
            _mat_sub(
                is_gsib=True,
                rwa_cents=50_000_000_000,
                leverage_exposure_cents=200_000_000_000,
                eligible_lac_cents=elig,
            ),
        )
        assert r_exact["required_lac_lre_cents"] == 10_125_000_000
        assert r_exact["lac_binding_constraint"] == "leverage"
        assert r_exact["lac_ratio_compliant"] is ok
        assert r_exact["lac_shortfall_cents"] == shortfall


def test_cap628_ncwol_rct_leap_year_and_extension() -> None:
    # Leap year clamping: 2027-11-30 + 3 months = 2028-02-29
    r_leap = execute_tool(
        TOOL,
        _base(
            assessment_date="2028-02-29",
            actual_resolution_recovery_cents=100,
            hypothetical_liquidation_recovery_cents=500,
            ncwol_notice_date="2027-11-30",
            rct_review_application_date="2028-02-29",
        ),
    )
    assert r_leap["rct_review_deadline_date"] == "2028-02-29"
    assert r_leap["rct_application_timely"] is True
    assert r_leap["ncwol_compensation_cents"] == 400

    # Good-cause extension under s. 107(4)
    r_ext = execute_tool(
        TOOL,
        _base(
            assessment_date="2027-03-05",
            ncwol_notice_date="2026-11-30",
            rct_review_application_date="2027-03-05",
            rct_extension_granted=True,
        ),
    )
    assert r_ext["rct_application_timely"] is True
    assert r_ext["rct_application_days_after_deadline"] == 5
    assert r_ext["decision_effect_status"] == "pending_rct_review"

    # s. 107(3) "beginning on": 3 months beginning on 2026-06-15 ends 2026-09-14
    r_beg_ok = execute_tool(
        TOOL,
        _base(
            assessment_date="2026-09-15",
            ncwol_notice_date="2026-06-15",
            rct_review_application_date="2026-09-14",
        ),
    )
    assert r_beg_ok["rct_review_deadline_date"] == "2026-09-14"
    assert r_beg_ok["rct_application_timely"] is True
    assert r_beg_ok["rct_application_days_after_deadline"] == 0

    r_beg_late = execute_tool(
        TOOL,
        _base(
            assessment_date="2026-09-15",
            ncwol_notice_date="2026-06-15",
            rct_review_application_date="2026-09-15",
        ),
    )
    assert r_beg_late["rct_review_deadline_date"] == "2026-09-14"
    assert r_beg_late["rct_application_timely"] is False
    assert r_beg_late["rct_application_days_after_deadline"] == 1

    # Cap. 628C post-2021-08-27: HK-law contract not required; foreign-law with clause compliant
    r_hk = execute_tool(TOOL, _base(contract_governed_by_foreign_law=False))
    assert r_hk["contractual_stay_required"] is False
    assert r_hk["contractual_stay_compliant"] is True
    assert r_hk["contractual_stay_status"] == "not_required"

    r_for_ok = execute_tool(
        TOOL, _base(contract_governed_by_foreign_law=True, contractual_stay_clause_included=True)
    )
    assert r_for_ok["contractual_stay_required"] is True
    assert r_for_ok["contractual_stay_compliant"] is True
    assert r_for_ok["contractual_stay_status"] == "compliant"

    # Uncovered holiday years (before 2025 & after 2027) step verification_tier down honestly
    for pub in ("2024-01-01", "2028-01-01"):
        r_uncovered = execute_tool(TOOL, _base(stay_publication_date=pub))
        assert r_uncovered["holiday_coverage_complete"] is False
        assert r_uncovered["verification_tier"] == "tier1_official_vectors"


def test_cap628_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        missing_debt_mat = _base()
        del missing_debt_mat["debt_remaining_maturity_months"]
        missing_debt_den = _base()
        del missing_debt_den["debt_denomination_cents"]
        missing_scalar = _mat_sub()
        del missing_scalar["internal_lac_scalar_bps"]

        bad_cases: list[tuple[dict[str, Any], str]] = [
            ({}, "Missing required field"),
            (_base(assessment_date="2026-6-15"), "YYYY-MM-DD"),
            (_base(assessment_date=" 2026-06-15"), "YYYY-MM-DD"),
            (_base(assessment_date="2026-06-15 "), "YYYY-MM-DD"),
            (_base(assessment_date="2026-02-29"), "day"),
            (_base(assessment_date="1899-12-31"), "1900..2100"),
            (_base(assessment_date="2101-01-01"), "1900..2100"),
            (_base(entity_role="other"), "entity_role"),
            (_base(is_gsib="yes"), "is_gsib"),
            (_base(capital_component_bps=MAX_BPS + 1), "capital_component_bps"),
            (_base(eligible_lac_cents=-1), "eligible_lac_cents"),
            (_base(eligible_lac_cents=True), "eligible_lac_cents"),
            (_base(eligible_lac_cents=100.5), "eligible_lac_cents"),
            (_base(rwa_cents=MAX_AMOUNT_CENTS + 1), "rwa_cents"),
            (_base(debt_remaining_maturity_months=MAX_MONTHS + 1), "debt_remaining_maturity_months"),
            (missing_debt_mat, "debt_remaining_maturity_months"),
            (missing_debt_den, "debt_denomination_cents"),
            (missing_scalar, "internal_lac_scalar_bps"),
            (_base(contract_governed_by_foreign_law=True), "contractual_stay_clause_included"),
            (_base(contractual_stay_clause_included=True), "contract_governed_by_foreign_law"),
            (_base(severe_weather_dates=["2026-05-13"]), "stay_publication_date"),
            (_base(severe_weather_dates=["2026-05-13"] * (MAX_SEVERE_WEATHER_DATES + 1)), "severe_weather_dates"),
            (_base(stay_publication_date="2026-05-12", severe_weather_dates=[" 2026-05-13"]), "severe_weather_dates"),
            (_base(ncwol_notice_date="2026-06-16"), "assessment_date"),
            (_base(ncwol_notice_date="2026-06-10", rct_review_application_date="2026-06-16"), "assessment_date"),
            (_base(rct_review_application_date="2026-07-01"), "ncwol_notice_date"),
            (_base(ncwol_notice_date="2026-06-10", rct_review_application_date="2026-06-09"), "earlier"),
            (_base(unexpected_key=1), "Unknown argument"),
            (_base(ncwol_notice_date=None), "null"),
        ]
        for payload, substr in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
            assert substr in resp.json()["detail"], (payload, substr, resp.json())
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
