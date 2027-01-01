"""Tests for HK + SG + UK Privacy & Data Breach Corridor (`hk_corridor_privacy_breach_eval`, #382)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.corridor_hk_sg_uk_privacy import FACT_FILE, LEAN_THEOREMS, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_sg_uk_privacy.json"
FACTS_PATH = REPO_ROOT / FACT_FILE


def test_corridor_privacy_worked_vectors() -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) >= 10
    for vec in vectors:
        assert vec["tool"] == TOOL
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key!r} got {res[key]!r}, expected {expected!r}"
        if vec["expect"].get("verification_tier") == "tier1_official_vectors":
            assert res["verification_tier"] == "tier1_official_vectors"
            assert res["lean_theorems"] == []
            assert not res.get("lean_theorem_kinds")
        else:
            assert res["verification_tier"] == "tier3_lean4_proved"
            assert len(res["lean_theorems"]) == len(LEAN_THEOREMS)
            assert set(res["lean_theorem_kinds"].keys()) == set(LEAN_THEOREMS)


def test_corridor_privacy_hk_domestic_receipt_exact_parity() -> None:
    hk_cases: list[dict[str, Any]] = [
        {"mode": "access_request", "received_date": "2026-01-31"},
        {
            "mode": "access_request",
            "received_date": "2026-03-01",
            "response": "refused",
            "response_date": "2026-03-10",
            "refusal_ground": "identity_not_shown",
        },
        {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": 5000, "cost_cents": 3000},
        {
            "mode": "direct_marketing",
            "activity": "provide_to_others",
            "for_gain": True,
            "informed": False,
            "consent": "none",
            "stop_request": "none",
        },
        {
            "mode": "doxxing",
            "disclosure_date": "2026-06-10",
            "relevant_consent": False,
            "state_of_mind": "intent",
            "harm_caused": True,
        },
        {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01"},
    ]
    for hk_args in hk_cases:
        direct = execute_tool("hk_pdpo_compliance_eval", hk_args)
        corridor = execute_tool(
            TOOL,
            {"assessment_date": "2026-06-15", "hk": hk_args},
        )
        nested = corridor["hk_domestic_receipt"]
        assert set(nested.keys()) == set(direct.keys()), hk_args
        assert ("lean_theorem_kinds" in nested) == bool(direct["lean_theorems"]), hk_args
        assert nested.get("lean_theorem_kinds") == direct.get("lean_theorem_kinds"), hk_args
        assert nested == direct, hk_args


def test_corridor_privacy_tier_stepdown_when_hk_holiday_coverage_incomplete() -> None:
    hk_args = {"mode": "access_request", "received_date": "2099-01-01"}
    direct = execute_tool("hk_pdpo_compliance_eval", hk_args)
    assert direct["verification_tier"] != "tier3_lean4_proved"
    corridor = execute_tool(TOOL, {"assessment_date": "2099-01-05", "hk": hk_args})
    assert corridor["verification_tier"] == "tier1_official_vectors"
    assert corridor["lean_theorems"] == []
    assert not corridor.get("lean_theorem_kinds")
    assert isinstance(corridor.get("verification_scope_note"), str) and corridor["verification_scope_note"]
    assert set(corridor["hk_domestic_receipt"].keys()) == set(direct.keys())
    assert corridor["hk_domestic_receipt"] == direct


def test_corridor_privacy_boundary_sweeps() -> None:
    # 1. SG scale threshold: 499 / 500 / 501
    for affected, exp_notify in ((499, False), (500, True), (501, True)):
        res = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-06-15",
                "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
                "breach": {
                    "occurred": True,
                    "awareness_date": "2026-06-10",
                    "affected_individuals_count": affected,
                },
                "sg": {"applicable": True},
                "uk": {"applicable": False},
            },
        )
        assert res["sg_notifiable_by_scale"] is exp_notify
        assert res["sg_breach_notify_pdpc_required"] is exp_notify
        assert res["sg_notify_individuals_required"] is False

    # 2. SG turnover penalty cutoff date: 2022-09-30 vs 2022-10-01
    for dt_str, exp_regime, exp_cap in (
        ("2022-09-30", "sg_flat_1m_legacy", 100_000_000),
        ("2022-10-01", "sg_turnover_10pct", 300_000_000),
    ):
        res = execute_tool(
            TOOL,
            {
                "assessment_date": dt_str,
                "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
                "sg": {"applicable": True, "annual_sg_turnover_cents": 3_000_000_000},
                "uk": {"applicable": False},
            },
        )
        assert res["sg_penalty_regime"] == exp_regime
        assert res["sg_max_penalty_cents"] == exp_cap

    # 3. SG turnover threshold: 999_999_999 / 1_000_000_000 / 1_000_000_001 / 1_000_000_010
    for turn, exp_regime, exp_cap in (
        (999_999_999, "sg_flat_1m_post_2022", 100_000_000),
        (1_000_000_000, "sg_flat_1m_post_2022", 100_000_000),
        (1_000_000_001, "sg_turnover_10pct", 100_000_000),
        (1_000_000_010, "sg_turnover_10pct", 100_000_001),
    ):
        res = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-06-15",
                "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
                "sg": {"applicable": True, "annual_sg_turnover_cents": turn},
                "uk": {"applicable": False},
            },
        )
        assert res["sg_penalty_regime"] == exp_regime
        assert res["sg_max_penalty_cents"] == exp_cap

    # 4. UK standard crossover (GBP 435M) & higher crossover (GBP 437.5M)
    for tier, turn, exp_cap in (
        ("standard", 43_500_000_000, 870_000_000),
        ("standard", 43_500_000_049, 870_000_000),
        ("standard", 43_500_000_050, 870_000_001),
        ("higher", 43_750_000_000, 1_750_000_000),
        ("higher", 43_750_000_024, 1_750_000_000),
        ("higher", 43_750_000_025, 1_750_000_001),
    ):
        res = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-06-15",
                "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
                "sg": {"applicable": False},
                "uk": {"applicable": True, "penalty_tier": tier, "annual_global_turnover_pence": turn},
            },
        )
        assert res["uk_max_penalty_pence"] == exp_cap

    # 5. SG assessment 30d boundary: day 30 (ok) vs day 31 (exceeded)
    for comp_dt, exp_exc in (("2026-07-01", False), ("2026-07-02", True)):
        res = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-07-10",
                "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
                "breach": {
                    "occurred": True,
                    "awareness_date": "2026-06-01",
                    "assessment_complete_date": comp_dt,
                    "affected_individuals_count": 500,
                },
                "sg": {"applicable": True},
                "uk": {"applicable": False},
            },
        )
        assert res["sg_assessment_exceeded_30d_guidance"] is exp_exc

    # 6. HK vs SG vs UK DAR tie-breaks and month-end rollover
    res_dec = execute_tool(
        TOOL,
        {
            "assessment_date": "2026-12-01",
            "hk": {"mode": "access_request", "received_date": "2026-12-15"},
            "sg": {"applicable": True},
            "uk": {"applicable": True, "dsar_complex_extension": False},
        },
    )
    assert res_dec["sg_dar_deadline_date"] == "2027-01-14"
    assert res_dec["uk_dsar_deadline_date"] == "2027-01-15"
    assert res_dec["binding_dar_deadline_date"] == "2027-01-14"
    assert res_dec["binding_dar_jurisdictions"] == ["SG"]


def test_corridor_privacy_facts_all_keys_referenced_and_no_dead_constants() -> None:
    facts = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "corridor_hk_sg_uk_privacy.py").read_text(encoding="utf-8")
    metadata_keys = {"dataset_id", "source_provider", "upstream_url", "secondary_urls", "retrieved_date"}
    for key in set(facts.keys()) - metadata_keys:
        assert f'facts["{key}"]' in src, f"Fact key {key!r} is not read by corridor_hk_sg_uk_privacy.py"


@pytest.mark.parametrize(
    "bad_payload",
    [
        # Leading/trailing whitespace in dates
        {
            "assessment_date": " 2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
        },
        {
            "assessment_date": "2026-06-15 ",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {"occurred": True, "awareness_date": " 2026-06-10"},
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {
                "occurred": True,
                "awareness_date": "2026-06-10",
                "assessment_complete_date": "2026-06-11 ",
            },
        },
        # Pre-cutoff assessment_date
        {
            "assessment_date": "2021-10-07",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
        },
        # breach.occurred=true missing awareness_date
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {"occurred": True},
        },
        # breach.occurred=false with breach details
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {"occurred": False, "awareness_date": "2026-06-10"},
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {"occurred": False, "affected_individuals_count": 1},
        },
        # assessment_complete_date before awareness_date
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {
                "occurred": True,
                "awareness_date": "2026-06-10",
                "assessment_complete_date": "2026-06-09",
            },
        },
        # uk_high_risk without uk_risk
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {
                "occurred": True,
                "awareness_date": "2026-06-10",
                "uk_risk_to_rights_and_freedoms": False,
                "uk_high_risk_to_individuals": True,
            },
        },
        # Unknown key / null value / negative turnover
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "extra_key": 1,
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "sg": None,
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "sg": {"annual_sg_turnover_cents": -1},
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "uk": {"penalty_tier": "ultra"},
        },
    ],
)
def test_corridor_privacy_http_422_validation(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"{bad_payload!r} returned {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
