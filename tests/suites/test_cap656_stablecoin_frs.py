"""Unit, boundary-sweep, HTTP 422, and pin-integrity tests for Cap. 656 Stablecoins Ordinance (#190)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402
from hk_rules_mcp.rules.cap656_stablecoin_frs import (  # noqa: E402
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_BPS,
    MAX_DAYS,
)

TOOL = "hk_stablecoin_frs_eval"
CAPITAL_FLOOR = 2_500_000_000


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2025-08-01",
        "issued_in_hk": True,
        "references_hkd": True,
        "is_authorized_institution": False,
        "paid_up_capital_cents": CAPITAL_FLOOR,
        "approved_resources_cents": 0,
        "reserve_market_value_cents": 10_000_000_000,
        "circulating_active_par_cents": 10_000_000_000,
        "frozen_par_cents": 0,
        "reserve_in_segregated_trust": True,
        "redemption_settlement_business_days": 1,
        "ma_approved_redemption_extension": False,
        "redemption_at_par": True,
        "holder_yield_bps": 0,
        "is_permitted_offeror": True,
        "is_hkma_licensed_frs": True,
        "is_ma_exempt": False,
        "investor_class": "retail",
        "unauthorized_advertising": False,
        "continuing_offence_days": 0,
    }
    payload.update(overrides)
    return payload


def test_cap656_vectors_and_pin_integrity() -> None:
    vec_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap656_stablecoin_frs.json").read_text(encoding="utf-8"))
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 6
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert set(res["lean_theorem_kinds"].values()) == {"general_property"}

    pin = json.loads((REPO_ROOT / "facts" / "pins" / "cap656_stablecoin_frs.json").read_text(encoding="utf-8"))
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://")
    fact = json.loads((REPO_ROOT / "facts" / "cap656_stablecoin_frs.json").read_text(encoding="utf-8"))
    assert "covered_until" not in fact
    assert "coverage_kind" not in fact


@pytest.mark.parametrize(
    ("date", "expected_in_force", "expected_license_req"),
    [
        ("2025-07-31", False, False),
        ("2025-08-01", True, True),
        ("2025-08-02", True, True),
    ],
)
def test_cap656_commencement_boundary_sweep(date: str, expected_in_force: bool, expected_license_req: bool) -> None:
    res = execute_tool(TOOL, _base(assessment_date=date, issued_in_hk=False, references_hkd=True))
    assert res["in_force"] is expected_in_force
    assert res["hkma_license_required"] is expected_license_req
    assert res["s5_extraterritorial_hkd_trigger"] is expected_in_force


@pytest.mark.parametrize(
    ("paid_up", "approved", "expected_ok", "expected_shortfall"),
    [
        (CAPITAL_FLOOR - 1, 0, False, 1),
        (CAPITAL_FLOOR, 0, True, 0),
        (CAPITAL_FLOOR + 1, 0, True, 0),
        (2_000_000_000, 499_999_999, False, 1),
        (2_000_000_000, 500_000_000, True, 0),
        (2_000_000_000, 500_000_001, True, 0),
    ],
)
def test_cap656_non_ai_capital_threshold_sweep(
    paid_up: int, approved: int, expected_ok: bool, expected_shortfall: int
) -> None:
    res = execute_tool(TOOL, _base(paid_up_capital_cents=paid_up, approved_resources_cents=approved))
    assert res["required_capital_floor_cents"] == CAPITAL_FLOOR
    assert res["capital_compliant"] is expected_ok
    assert res["capital_shortfall_cents"] == expected_shortfall
    assert res["licensee_compliant"] is expected_ok

    # Cap. 155 Authorized Institutions are exempt from the HK$25M floor
    ai_res = execute_tool(
        TOOL,
        _base(is_authorized_institution=True, paid_up_capital_cents=paid_up, approved_resources_cents=approved),
    )
    assert ai_res["required_capital_floor_cents"] == 0
    assert ai_res["capital_compliant"] is True
    assert ai_res["capital_shortfall_cents"] == 0


@pytest.mark.parametrize(
    ("reserve_mv", "active", "frozen", "expected_suff", "expected_trap", "expected_shortfall"),
    [
        (9_999_999_999, 10_000_000_000, 0, False, False, 1),
        (10_000_000_000, 10_000_000_000, 0, True, False, 0),
        (10_000_000_001, 10_000_000_000, 0, True, False, 0),
        (10_000_000_000, 10_000_000_000, 1, False, True, 1),
        (10_000_000_001, 10_000_000_000, 1, True, False, 0),
        (10_499_999_999, 10_000_000_000, 500_000_000, False, True, 1),
        (10_500_000_000, 10_000_000_000, 500_000_000, True, False, 0),
    ],
)
def test_cap656_reserve_and_frozen_token_sweep(
    reserve_mv: int,
    active: int,
    frozen: int,
    expected_suff: bool,
    expected_trap: bool,
    expected_shortfall: int,
) -> None:
    res = execute_tool(
        TOOL,
        _base(
            reserve_market_value_cents=reserve_mv,
            circulating_active_par_cents=active,
            frozen_par_cents=frozen,
        ),
    )
    assert res["total_par_outstanding_cents"] == active + frozen
    assert res["reserve_amount_sufficient"] is expected_suff
    assert res["reserve_frozen_trap_triggered"] is expected_trap
    assert res["reserve_shortfall_cents"] == expected_shortfall
    assert res["reserve_compliant"] is expected_suff

    unseg = execute_tool(
        TOOL,
        _base(
            reserve_market_value_cents=reserve_mv,
            circulating_active_par_cents=active,
            frozen_par_cents=frozen,
            reserve_in_segregated_trust=False,
        ),
    )
    assert unseg["reserve_compliant"] is False


def test_cap656_redemption_and_zero_interest_sweeps() -> None:
    for days, ext, ok in ((0, False, True), (1, False, True), (2, False, False), (2, True, True)):
        res = execute_tool(
            TOOL,
            _base(redemption_settlement_business_days=days, ma_approved_redemption_extension=ext),
        )
        assert res["redemption_timely"] is ok
        assert res["redemption_compliant"] is ok

    below_par = execute_tool(TOOL, _base(redemption_at_par=False, redemption_settlement_business_days=0))
    assert below_par["redemption_compliant"] is False
    assert below_par["licensee_compliant"] is False

    for bps, ok in ((0, True), (1, False), (500, False)):
        res = execute_tool(TOOL, _base(holder_yield_bps=bps))
        assert res["zero_interest_compliant"] is ok
        assert res["licensee_compliant"] is ok


@pytest.mark.parametrize(
    ("investor_class", "permitted", "licensed", "ma_exempt", "expected_lawful", "expected_reason"),
    [
        ("retail", True, True, False, True, "retail_permitted_licensed"),
        ("retail", True, False, True, True, "retail_permitted_licensed"),
        ("retail", True, False, False, False, "retail_unlicensed_frs_prohibited"),
        ("retail", False, True, False, False, "unpermitted_offeror"),
        ("cap571_professional_investor", True, True, False, True, "pi_permitted_licensed"),
        ("cap571_professional_investor", True, False, False, True, "pi_permitted_unlicensed_frs"),
        ("cap571_professional_investor", False, False, False, False, "unpermitted_offeror"),
    ],
)
def test_cap656_offering_gate_matrix(
    investor_class: str,
    permitted: bool,
    licensed: bool,
    ma_exempt: bool,
    expected_lawful: bool,
    expected_reason: str,
) -> None:
    res = execute_tool(
        TOOL,
        _base(
            issued_in_hk=False,
            references_hkd=False,
            investor_class=investor_class,
            is_permitted_offeror=permitted,
            is_hkma_licensed_frs=licensed,
            is_ma_exempt=ma_exempt,
        ),
    )
    assert res["offering_lawful"] is expected_lawful
    assert res["offering_gate_reason"] == expected_reason


def test_cap656_http_422_bad_inputs_rejected() -> None:
    bad_payloads: list[dict[str, Any]] = [
        _base(unknown_field=123),
        _base(frozen_par_cents=None),
        _base(assessment_date="2025-8-1"),
        _base(assessment_date="1899-12-31"),
        _base(assessment_date="2101-01-01"),
        _base(assessment_date="2025-02-29"),
        _base(paid_up_capital_cents=-1),
        _base(paid_up_capital_cents=True),
        _base(paid_up_capital_cents=1.5),
        _base(paid_up_capital_cents=MAX_AMOUNT_CENTS + 1),
        _base(holder_yield_bps=MAX_BPS + 1),
        _base(redemption_settlement_business_days=MAX_DAYS + 1),
        _base(continuing_offence_days=MAX_DAYS + 1),
        _base(investor_class="qualified_buyer"),
        _base(issued_in_hk=1),
        _base(references_hkd="true"),
        {"assessment_date": "2025-08-01", "references_hkd": True},
        {"assessment_date": "2025-08-01", "issued_in_hk": True},
    ]
    RATE_LIMITER.configure(limit_rpm=500)
    client = TestClient(app)
    try:
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
