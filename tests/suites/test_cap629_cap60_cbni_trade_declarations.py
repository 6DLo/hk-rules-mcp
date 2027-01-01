"""Unit, boundary-sweep, monotonicity, and HTTP 422 tests for Cap. 629 CBNI & Cap. 60E trade declarations."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap629_cap60_cbni_trade_declarations import (
    CBNI_LEAN_THEOREMS,
    CROSSING_MODES,
    DECLARATION_TYPES,
    FACT_FILE,
    TOOL,
    TRADE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap629_cap60_cbni_trade_declarations.json"
FACT_PATH = REPO_ROOT / FACT_FILE


def _cbni(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "mode": "cbni_cap629",
        "crossing_date": "2026-06-01",
        "crossing_mode": "arrival_control_point",
        "total_cbni_cents": 15_000_000,
    }
    base.update(overrides)
    return base


def _trade(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "mode": "trade_cap60e",
        "movement_date": "2026-06-01",
        "lodgement_date": "2026-06-10",
        "declaration_type": "non_food_import",
        "goods_value_cents": 4_600_000,
    }
    base.update(overrides)
    return base


def test_all_vectors_pass() -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(TOOL, vec["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']}: {k} expected {v!r}, got {res[k]!r}"


def test_no_dead_fact_parameters() -> None:
    facts = json.loads(FACT_PATH.read_text(encoding="utf-8"))
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap629_cap60_cbni_trade_declarations.py").read_text(
        encoding="utf-8"
    )
    meta = {"dataset_id", "source_provider", "upstream_url", "secondary_urls", "references", "retrieved_date"}
    for key in facts:
        if key not in meta:
            assert f'"{key}"' in src, f"Dead fact key in {FACT_FILE}: {key}"


def test_cbni_effective_date_and_120k_cliff_sweep() -> None:
    for d_str, exp_regime, exp_req in [
        ("2018-07-15", "pre_2018_no_cap629", False),
        ("2018-07-16", "post_2018_cap629", True),
        ("2018-07-17", "post_2018_cap629", True),
    ]:
        r = execute_tool(TOOL, _cbni(crossing_date=d_str, total_cbni_cents=12_000_001))
        assert r["regime_applied"] == exp_regime
        assert r["declaration_required"] is exp_req
        assert r["lean_theorems"] == list(CBNI_LEAN_THEOREMS)

    for amt, exp_exc, exp_req, exp_off in [
        (11_999_999, False, False, False),
        (12_000_000, False, False, False),
        (12_000_001, True, True, True),
    ]:
        r = execute_tool(TOOL, _cbni(total_cbni_cents=amt, declared_or_disclosed=False))
        assert r["exceeds_threshold"] is exp_exc
        assert r["declaration_required"] is exp_req
        assert r["offence_triggered"] is exp_off


def test_cbni_age_16_and_discharge_gates() -> None:
    for age, exp_young, exp_party in [
        (15, True, "accompanying_adult"),
        (16, False, "traveller"),
        (17, False, "traveller"),
    ]:
        r = execute_tool(TOOL, _cbni(traveller_age_years=age, accompanied_by_adult=True))
        assert r["is_young_person"] is exp_young
        assert r["responsible_party"] == exp_party

    # Discharge eligibility matrix
    assert execute_tool(TOOL, _cbni(declared_or_disclosed=False))["s13_discharge_eligible"] is True
    for bad_kw in [
        {"is_first_time_cbni_breach": False},
        {"no_prior_ml_tf_conviction": False},
        {"suspected_crime_or_terrorist_property": True},
        {"made_false_declaration": True},
        {"crossing_mode": "cargo_import"},
        {"crossing_mode": "cargo_export"},
    ]:
        r = execute_tool(TOOL, _cbni(declared_or_disclosed=False, **bad_kw))
        assert r["offence_triggered"] is True
        assert r["s13_discharge_eligible"] is False
        assert r["fixed_discharge_amount_cents"] == 0
        assert r["max_fine_cents"] == 50_000_000
        assert r["max_imprisonment_months"] == 24

    # Departure mode: disclosure required iff officer requested
    r_req = execute_tool(
        TOOL,
        _cbni(
            crossing_mode="departure_control_point",
            customs_officer_requested_disclosure=True,
            declared_or_disclosed=False,
        ),
    )
    assert r_req["declaration_required"] is True
    assert r_req["offence_triggered"] is True
    assert r_req["s13_discharge_eligible"] is True

    r_noreq = execute_tool(
        TOOL,
        _cbni(
            crossing_mode="departure_control_point",
            customs_officer_requested_disclosure=False,
            declared_or_disclosed=False,
        ),
    )
    assert r_noreq["declaration_required"] is False
    assert r_noreq["offence_triggered"] is False


def test_trade_ad_valorem_cliff_cap_and_monotonicity() -> None:
    for val, exp_uncapped in [
        (0, 0),
        (1, 20),
        (4_599_999, 20),
        (4_600_000, 20),
        (4_600_001, 40),
        (4_700_000, 40),
        (4_700_001, 50),
        (4_800_000, 50),
        (164_400_000, 20_000),
        (164_400_001, 20_010),
    ]:
        r = execute_tool(TOOL, _trade(goods_value_cents=val))
        assert r["uncapped_trade_charge_cents"] == exp_uncapped
        assert r["trade_declaration_charge_cents"] == min(exp_uncapped, 20_000)
        assert r["cap_200_applied"] is (exp_uncapped > 20_000)
        assert r["lean_theorems"] == list(TRADE_LEAN_THEOREMS)

    # Effective-date sweep on 2018-08-01 cap cutoff
    for d_str, exp_charge, exp_capped in [
        ("2018-07-31", 20_010, False),
        ("2018-08-01", 20_000, True),
        ("2018-08-02", 20_000, True),
    ]:
        lodge = (date.fromisoformat(d_str) + timedelta(days=5)).isoformat()
        r = execute_tool(TOOL, _trade(movement_date=d_str, lodgement_date=lodge, goods_value_cents=164_400_001))
        assert r["trade_declaration_charge_cents"] == exp_charge
        assert r["cap_200_applied"] is exp_capped

    # Clothing levy is uncapped and additive
    r_cl = execute_tool(
        TOOL,
        _trade(declaration_type="domestic_export_clothing_footwear", goods_value_cents=300_000_000),
    )
    assert r_cl["trade_declaration_charge_cents"] == 20_000
    assert r_cl["clothing_levy_cents"] == 90_000
    assert r_cl["total_payable_cents"] == 110_000

    # Strict monotonicity across all declaration types
    vals = [0, 1, 100_000, 4_600_000, 4_600_001, 10_000_000, 164_400_000, 164_400_001, 500_000_000]
    for dt_name in DECLARATION_TYPES:
        prev = -1
        for v in vals:
            res = execute_tool(TOOL, _trade(declaration_type=dt_name, goods_value_cents=v))
            assert res["trade_declaration_charge_cents"] >= prev
            prev = res["trade_declaration_charge_cents"]


def test_trade_deadline_rollover_and_late_penalty_sweep() -> None:
    # 2026-01-10 + 14d = 2026-01-24 (Saturday, not blocked)
    # 1m+14d = 2026-02-24; 2m+14d = 2026-03-24
    for lodge, exp_tier, exp_low, exp_high in [
        ("2026-01-24", "on_time", 0, 0),
        ("2026-01-25", "within_1m_14d", 2_000, 4_000),
        ("2026-02-24", "within_1m_14d", 2_000, 4_000),
        ("2026-02-25", "within_2m_14d", 4_000, 8_000),
        ("2026-03-24", "within_2m_14d", 4_000, 8_000),
        ("2026-03-25", "over_2m_14d", 10_000, 20_000),
    ]:
        r_lo = execute_tool(TOOL, _trade(movement_date="2026-01-10", lodgement_date=lodge, goods_value_cents=2_000_000))
        r_hi = execute_tool(TOOL, _trade(movement_date="2026-01-10", lodgement_date=lodge, goods_value_cents=2_000_001))
        assert r_lo["late_penalty_tier"] == exp_tier
        assert r_lo["late_penalty_cents"] == exp_low
        assert r_hi["late_penalty_cents"] == exp_high

    # Holiday + severe weather chained rollover past Sunday
    # 2026-06-14 + 14d = 2026-06-28 (Sun), 2026-06-29 holiday, 2026-06-30 weather -> 2026-07-01
    r_roll = execute_tool(
        TOOL,
        _trade(
            movement_date="2026-06-14",
            lodgement_date="2026-07-01",
            holidays=["2026-06-29"],
            severe_weather_days=["2026-06-30"],
        ),
    )
    assert r_roll["raw_deadline"] == "2026-06-28"
    assert r_roll["effective_deadline"] == "2026-07-01"
    assert r_roll["rollover_days"] == 3
    assert r_roll["is_on_time"] is True

    # Month-end Feb clamp: 2026-01-31 -> 1m = 2026-02-28 -> +14d = 2026-03-14 (Sat)
    r_clamp = execute_tool(TOOL, _trade(movement_date="2026-01-31", lodgement_date="2026-03-14"))
    assert r_clamp["one_month_14d_boundary"] == "2026-03-14"
    assert r_clamp["late_penalty_tier"] == "within_1m_14d"

    # Pre-2012-08-01 steps down to tier1_official_vectors; 2012-08-01 stays tier3_lean4_proved
    r_pre2012 = execute_tool(TOOL, _trade(movement_date="2010-01-01", lodgement_date="2010-01-10"))
    assert r_pre2012["verification_tier"] == "tier1_official_vectors"
    assert any("2012-08-01" in n for n in r_pre2012["notes"])
    r_at2012 = execute_tool(TOOL, _trade(movement_date="2012-08-01", lodgement_date="2012-08-10"))
    assert r_at2012["verification_tier"] == "tier3_lean4_proved"

    # Pre-2018-07-16 cargo returns responsible_party="none"
    r_pre_cargo = execute_tool(
        TOOL,
        _cbni(crossing_date="2018-07-15", crossing_mode="cargo_import", total_cbni_cents=20_000_000),
    )
    assert r_pre_cargo["responsible_party"] == "none"

    # Late-penalty 1m+14d boundary rolls forward over Sunday + holiday (2026-01-15 -> 2026-03-01 Sun -> 2026-03-03)
    r_roll_1m = execute_tool(
        TOOL,
        _trade(movement_date="2026-01-15", lodgement_date="2026-03-03", holidays=["2026-03-02"]),
    )
    assert r_roll_1m["one_month_14d_boundary"] == "2026-03-03"
    assert r_roll_1m["late_penalty_tier"] == "within_1m_14d"
    r_roll_2m = execute_tool(
        TOOL,
        _trade(movement_date="2026-01-15", lodgement_date="2026-03-04", holidays=["2026-03-02"]),
    )
    assert r_roll_2m["late_penalty_tier"] == "within_2m_14d"


def test_crossing_modes_all_reachable() -> None:
    for cm in CROSSING_MODES:
        r = execute_tool(TOOL, _cbni(crossing_mode=cm))
        assert r["crossing_mode"] == cm


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"mode": "unknown"},
        _cbni(crossing_date="2026-02-30"),
        _cbni(crossing_date=" 2026-06-01"),
        _cbni(crossing_date="2026-06-01 "),
        _cbni(crossing_date="\u00a02026-06-01"),
        _cbni(crossing_date="2026-6-1"),
        _cbni(crossing_mode="submarine"),
        _cbni(total_cbni_cents=-1),
        _cbni(total_cbni_cents=100_000_000_000_001),
        _cbni(traveller_age_years=151),
        _cbni(declared_or_disclosed="yes"),
        _cbni(movement_date="2026-06-01"),  # cross-mode field
        _cbni(extra_key=1),
        _cbni(traveller_age_years=None),
        {"mode": "cbni_cap629", "crossing_date": "2026-06-01"},  # missing required
        _trade(movement_date="2026-06-10", lodgement_date="2026-06-09"),
        _trade(movement_date="2026-06-01 "),
        _trade(lodgement_date=" 2026-06-10"),
        _trade(declaration_type="arms"),
        _trade(goods_value_cents=-1),
        _trade(holidays=["2026-06-01"] * 65),
        _trade(severe_weather_days=["2026-06-01\u2003"]),
        _trade(holidays="2026-06-01"),
        _trade(crossing_date="2026-06-01"),  # cross-mode field
        _cbni(crossing_mode="departure_control_point", customs_officer_requested_disclosure=False, made_false_declaration=True),
        {"mode": "trade_cap60e", "movement_date": "2026-06-01"},  # missing required
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, object]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
