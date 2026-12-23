"""Boundary sweeps, ?packs=statutes discovery, and HTTP 422 tests for Cap. 619 (#152)."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap619_competition_sme_gates import eval_cap619_competition

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap619_competition_sme_gates.json"
FACTS_PATH = REPO_ROOT / "facts" / "cap619_competition_sme_gates.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap619_competition_sme_gates.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap619_competition_sme_gates.py"


def test_cap619_clean_room_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 5
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap619_competition_sme_gates.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_cap619_statutes_pack_discovery_and_cutoffs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_cap619_competition_eval" in stat_names

        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert "hk_cap619_competition_eval" not in funds_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_cap619_competition_eval" in manifest["tools"]
        assert manifest["active_statutory_cutoffs"]["cap619_conduct_rules_commencement"] == "2015-12-14"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap619_sch1_s5_200m_and_sacc_boundary_sweep() -> None:
    # Sch. 1 s.5 HK$200,000,000 (20_000_000_000 cents) +/- 1 cent cliff when SACC == 'none'
    for total_cents, exp_within, exp_excluded, exp_penalty in (
        (19_999_999_999, True, True, 0),
        (20_000_000_000, True, True, 0),
        (20_000_000_001, False, False, 500_000_000),
    ):
        part_a = 12_000_000_000
        part_b = total_cents - part_a
        res = execute_tool(
            "hk_cap619_competition_eval",
            {
                "conduct_rule": "first_conduct_rule",
                "undertaking_global_turnovers_cents": [part_a, part_b],
                "serious_anti_competitive_conduct": "none",
                "hk_local_annual_turnovers_cents": [5_000_000_000],
            },
        )
        assert res["conduct_date"] == "2026-12-18"
        assert res["combined_global_turnover_cents"] == total_cents
        assert res["fcr_turnover_within_200m"] is exp_within
        assert res["fcr_sacc_disqualified"] is False
        assert res["fcr_excluded_by_sch1_s5"] is exp_excluded
        assert res["s93_raw_10pct_3yr_ceiling_cents"] == 500_000_000
        assert res["s93_max_pecuniary_penalty_cents"] == exp_penalty

    # Every s.2(1) SACC category disqualifies Sch. 1 s.5 even below HK$200M
    for sacc in ("price_fixing", "market_sharing", "output_restriction", "bid_rigging"):
        res_sacc = execute_tool(
            "hk_cap619_competition_eval",
            {
                "conduct_rule": "first_conduct_rule",
                "undertaking_global_turnovers_cents": [100_000_000, 100_000_000],
                "serious_anti_competitive_conduct": sacc,
                "hk_local_annual_turnovers_cents": [100_000_000],
            },
        )
        assert res_sacc["fcr_turnover_within_200m"] is True
        assert res_sacc["fcr_sacc_disqualified"] is True
        assert res_sacc["fcr_excluded_by_sch1_s5"] is False
        assert res_sacc["s93_max_pecuniary_penalty_cents"] == 10_000_000


def test_cap619_sch1_s6_40m_and_both_mode_boundary_sweep() -> None:
    # Sch. 1 s.6 HK$40,000,000 (4_000_000_000 cents) +/- 1 cent cliff on subject undertaking (index 0)
    for subj_cents, exp_within, exp_excluded, exp_penalty in (
        (3_999_999_999, True, True, 0),
        (4_000_000_000, True, True, 0),
        (4_000_000_001, False, False, 250_000_000),
    ):
        res = execute_tool(
            "hk_cap619_competition_eval",
            {
                "conduct_rule": "second_conduct_rule",
                "undertaking_global_turnovers_cents": [subj_cents, 30_000_000_000],
                "serious_anti_competitive_conduct": "price_fixing",
                "hk_local_annual_turnovers_cents": [2_500_000_000],
            },
        )
        assert res["subject_global_turnover_cents"] == subj_cents
        assert res["scr_turnover_within_40m"] is exp_within
        assert res["scr_excluded_by_sch1_s6"] is exp_excluded
        assert res["s93_max_pecuniary_penalty_cents"] == exp_penalty

    # conduct_rule='both': penalty suppressed ONLY when BOTH FCR and SCR are excluded
    both_excl = execute_tool(
        "hk_cap619_competition_eval",
        {
            "conduct_rule": "both",
            "undertaking_global_turnovers_cents": [4_000_000_000, 16_000_000_000],
            "serious_anti_competitive_conduct": "none",
            "hk_local_annual_turnovers_cents": [2_000_000_000],
        },
    )
    assert both_excl["fcr_excluded_by_sch1_s5"] is True
    assert both_excl["scr_excluded_by_sch1_s6"] is True
    assert both_excl["s93_raw_10pct_3yr_ceiling_cents"] == 200_000_000
    assert both_excl["s93_max_pecuniary_penalty_cents"] == 0

    # FCR excluded (50M + 50M = 100M <= 200M) but SCR NOT excluded (subject = 50M > 40M) -> penalty active under 'both'
    fcr_only_excl = execute_tool(
        "hk_cap619_competition_eval",
        {
            "conduct_rule": "both",
            "undertaking_global_turnovers_cents": [5_000_000_000, 5_000_000_000],
            "serious_anti_competitive_conduct": "none",
            "hk_local_annual_turnovers_cents": [2_000_000_000],
        },
    )
    assert fcr_only_excl["fcr_excluded_by_sch1_s5"] is True
    assert fcr_only_excl["scr_excluded_by_sch1_s6"] is False
    assert fcr_only_excl["s93_max_pecuniary_penalty_cents"] == 200_000_000


def test_cap619_commencement_cliff_and_s93_year_selection_floor_math() -> None:
    # 2015-12-13 (pre-commencement) vs 2015-12-14 (commencement under L.N. 156 of 2015)
    pre = execute_tool(
        "hk_cap619_competition_eval",
        {
            "conduct_date": "2015-12-13",
            "conduct_rule": "both",
            "undertaking_global_turnovers_cents": [1_000_000_000],
            "serious_anti_competitive_conduct": "bid_rigging",
            "hk_local_annual_turnovers_cents": [1_000_000_000],
        },
    )
    assert pre["in_force"] is False
    assert pre["conduct_rules_in_force"] is False
    assert pre["fcr_excluded_by_sch1_s5"] is False
    assert pre["scr_excluded_by_sch1_s6"] is False
    assert pre["s93_raw_10pct_3yr_ceiling_cents"] == 100_000_000
    assert pre["s93_max_pecuniary_penalty_cents"] == 0

    on_commencement = execute_tool(
        "hk_cap619_competition_eval",
        {
            "conduct_date": "2015-12-14",
            "conduct_rule": "both",
            "undertaking_global_turnovers_cents": [1_000_000_000],
            "serious_anti_competitive_conduct": "bid_rigging",
            "hk_local_annual_turnovers_cents": [1_000_000_000],
        },
    )
    assert on_commencement["in_force"] is True
    assert on_commencement["conduct_rules_in_force"] is True
    assert on_commencement["fcr_excluded_by_sch1_s5"] is False
    assert on_commencement["scr_excluded_by_sch1_s6"] is True
    assert on_commencement["s93_max_pecuniary_penalty_cents"] == 100_000_000

    # s.93(3): 0 years, <=3 years (order preserved), >3 years (top 3 highest), exact floor integer division
    r_empty = execute_tool(
        "hk_cap619_competition_eval",
        {
            "undertaking_global_turnovers_cents": [30_000_000_000],
        },
    )
    assert r_empty["infringement_years_count"] == 0
    assert r_empty["s93_selected_hk_turnovers_cents"] == []
    assert r_empty["s93_max_pecuniary_penalty_cents"] == 0

    r_odd = execute_tool(
        "hk_cap619_competition_eval",
        {
            "undertaking_global_turnovers_cents": [30_000_000_000],
            "hk_local_annual_turnovers_cents": [19, 109, 25, 99, 109],
        },
    )
    assert r_odd["s93_selected_hk_turnovers_cents"] == [109, 109, 99]
    assert r_odd["s93_max_penalty_per_selected_year_cents"] == [10, 10, 9]
    assert r_odd["s93_max_pecuniary_penalty_cents"] == 29

    # Max allowed bounds (50 undertakings, 15 HK turnover years) succeed cleanly
    r_max_bounds = execute_tool(
        "hk_cap619_competition_eval",
        {
            "undertaking_global_turnovers_cents": [500_000_000] * 50,
            "hk_local_annual_turnovers_cents": [100_000_000 * i for i in range(1, 16)],
        },
    )
    assert r_max_bounds["undertaking_count"] == 50
    assert r_max_bounds["infringement_years_count"] == 15
    assert r_max_bounds["s93_selected_hk_turnovers_cents"] == [
        1_500_000_000,
        1_400_000_000,
        1_300_000_000,
    ]


def test_cap619_rest_422_and_direct_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid_base = {"undertaking_global_turnovers_cents": [5_000_000_000]}
        ok_resp = client.post("/v1/eval/hk_cap619_competition_eval", json=valid_base)
        assert ok_resp.status_code == 200

        bad_bodies = (
            {},
            {"undertaking_global_turnovers_cents": None},
            {"undertaking_global_turnovers_cents": []},
            {"undertaking_global_turnovers_cents": [100] * 51},
            {"undertaking_global_turnovers_cents": "5000000000"},
            {"undertaking_global_turnovers_cents": [-1]},
            {"undertaking_global_turnovers_cents": [True]},
            {"undertaking_global_turnovers_cents": [100.5]},
            {"undertaking_global_turnovers_cents": ["100"]},
            {"undertaking_global_turnovers_cents": [10**16 + 1]},
            {**valid_base, "conduct_date": "2026-02-30"},
            {**valid_base, "conduct_date": 20261218},
            {**valid_base, "conduct_rule": "merger_rule"},
            {**valid_base, "serious_anti_competitive_conduct": "resale_maintenance"},
            {**valid_base, "hk_local_annual_turnovers_cents": [100] * 16},
            {**valid_base, "hk_local_annual_turnovers_cents": "100"},
            {**valid_base, "hk_local_annual_turnovers_cents": [-5]},
            {**valid_base, "hk_local_annual_turnovers_cents": [False]},
            {**valid_base, "hk_local_annual_turnovers_cents": [99.9]},
            {**valid_base, "hk_local_annual_turnovers_cents": [10**16 + 1]},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_cap619_competition_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)

    with pytest.raises(ValueError):
        eval_cap619_competition(undertaking_global_turnovers_cents=[True])  # type: ignore[list-item]


def test_cap619_zero_float_ast_pin_sha256_and_clean_room_strings() -> None:
    # 1. Zero floats in rule AST
    src = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float))
        assert not (isinstance(node, ast.Name) and node.id == "float")
        assert not (isinstance(node, ast.Attribute) and node.attr == "float")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert len(node.value) <= 200, f"String > 200 chars in rule module: {node.value!r}"

    # 2. Pin SHA-256 and byte length exact match
    raw_facts = FACTS_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap619_competition_sme_gates.json"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap619"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["retrieved_date"] == "2026-12-18"
    assert pin["bytes"] == len(raw_facts)
    assert pin["sha256"] == hashlib.sha256(raw_facts).hexdigest()
