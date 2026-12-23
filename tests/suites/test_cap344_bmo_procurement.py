"""Tier 2 boundary sweeps, ?packs=statutes discovery, and HTTP 422 validation tests for Cap. 344 BMO."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap344_bmo_procurement import eval_cap344_bmo_procurement

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap344_bmo_procurement.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap344_bmo_procurement.py"


def test_cap344_clean_room_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 5
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap344_bmo_procurement.json"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {v!r}"


def test_cap344_ast_zero_floats_and_hygiene() -> None:
    src = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(RULE_PATH))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal {node.value!r} at line {node.lineno}")
        if isinstance(node, ast.Name) and node.id == "float":
            raise AssertionError(f"float identifier at line {node.lineno}")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert len(node.value) <= 200, f"String > 200 chars at line {node.lineno}"


def test_cap344_statutes_pack_discovery() -> None:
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
        assert "hk_cap344_bmo_procurement_eval" in stat_names

        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert "hk_cap344_bmo_procurement_eval" not in funds_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_cap344_bmo_procurement_eval" in manifest["tools"]
        assert (
            manifest["active_statutory_cutoffs"]["cap344_bmo_2024_amendment_commencement"]
            == "2025-07-13"
        )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap344_tender_and_non_terminating_3yr_average_boundaries() -> None:
    base = {
        "procurement_date": "2026-05-01",
        "procurement_subject": "general_supplies_or_services",
        "past_annual_expenditures_cents": [500_000_000, 500_000_000, 500_000_000],
        "eligible_flats_excl_carparks": 200,
        "total_owners": 200,
    }

    # 1. HK$10,000 cliff: 1_000_000 (0 tenders) vs 1_000_001 (3 tenders)
    r_10k = execute_tool("hk_cap344_bmo_procurement_eval", {**base, "procurement_amount_cents": 1_000_000})
    assert r_10k["min_tenders_required"] == 0
    assert r_10k["procurement_category"] == "petty_below_10k_no_tender"

    r_10k_plus = execute_tool("hk_cap344_bmo_procurement_eval", {**base, "procurement_amount_cents": 1_000_001})
    assert r_10k_plus["min_tenders_required"] == 3
    assert r_10k_plus["procurement_category"] == "standard_3_tender_band"

    # 2. HK$200,000 cliff (with 20% ref = HK$1M): 20_000_000 (3 tenders) vs 20_000_001 (5 tenders Type 1)
    r_200k = execute_tool("hk_cap344_bmo_procurement_eval", {**base, "procurement_amount_cents": 20_000_000})
    assert r_200k["min_tenders_required"] == 3
    assert r_200k["procurement_category"] == "standard_3_tender_band"
    assert r_200k["oc_general_meeting_resolution_required"] is False

    r_200k_plus = execute_tool("hk_cap344_bmo_procurement_eval", {**base, "procurement_amount_cents": 20_000_001})
    assert r_200k_plus["min_tenders_required"] == 5
    assert r_200k_plus["procurement_category"] == "type_1_high_value"
    assert r_200k_plus["oc_general_meeting_resolution_required"] is False

    # 3. Exact non-terminating 3-year average 20% cross-multiplication boundary:
    # sum = 300_000_001 -> exact 20% of 3-yr avg = 300_000_001 / 15 = 20_000_000 + 1/15 cents.
    non_term = {
        **base,
        "past_annual_expenditures_cents": [100_000_000, 100_000_000, 100_000_001],
    }
    at_20m = execute_tool("hk_cap344_bmo_procurement_eval", {**non_term, "procurement_amount_cents": 20_000_000})
    assert at_20m["exceeds_20pct_reference"] is False
    assert at_20m["min_tenders_required"] == 3

    at_20m_plus_1 = execute_tool(
        "hk_cap344_bmo_procurement_eval", {**non_term, "procurement_amount_cents": 20_000_001}
    )
    assert at_20m_plus_1["exceeds_20pct_reference"] is True
    assert at_20m_plus_1["procurement_category"] == "type_2_high_value"
    assert at_20m_plus_1["oc_general_meeting_resolution_required"] is True
    assert at_20m_plus_1["min_tenders_required"] == 5

    # sum = 300_000_016 -> exact 20% = 20_000_001 + 1/15 cents (truncating avg first would misclassify 20_000_001)
    non_term_hi = {
        **base,
        "past_annual_expenditures_cents": [100_000_005, 100_000_005, 100_000_006],
    }
    hi_le = execute_tool("hk_cap344_bmo_procurement_eval", {**non_term_hi, "procurement_amount_cents": 20_000_001})
    assert hi_le["exceeds_20pct_reference"] is False
    assert hi_le["procurement_category"] == "type_1_high_value"

    hi_gt = execute_tool("hk_cap344_bmo_procurement_eval", {**non_term_hi, "procurement_amount_cents": 20_000_002})
    assert hi_gt["exceeds_20pct_reference"] is True
    assert hi_gt["procurement_category"] == "type_2_high_value"

    # 4. Newly formed OC post-2025 fallback to annual_budget_cents when past_annual_expenditures_cents omitted
    new_oc = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {
            "procurement_date": "2026-06-01",
            "procurement_amount_cents": 10_000_001,
            "procurement_subject": "general_supplies_or_services",
            "annual_budget_cents": 50_000_000,
            "eligible_flats_excl_carparks": 40,
            "total_owners": 40,
        },
    )
    assert new_oc["exceeds_20pct_reference"] is True
    assert new_oc["procurement_category"] == "type_2_high_value"
    assert new_oc["min_tenders_required"] == 3
    assert new_oc["oc_general_meeting_resolution_required"] is True

    # 5. Tiny OC Type 2 (<= HK$10k -> 0 tenders) and small-OC LSMP (<= HK$200k -> 3 tenders)
    tiny_type2 = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {
            "procurement_date": "2026-06-01",
            "procurement_amount_cents": 800_000,
            "procurement_subject": "general_supplies_or_services",
            "annual_budget_cents": 3_000_000,
            "eligible_flats_excl_carparks": 4,
            "total_owners": 4,
        },
    )
    assert tiny_type2["exceeds_20pct_reference"] is True
    assert tiny_type2["procurement_category"] == "type_2_high_value"
    assert tiny_type2["min_tenders_required"] == 0

    small_lsmp = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {
            "procurement_date": "2026-06-01",
            "procurement_amount_cents": 15_000_000,
            "procurement_subject": "building_maintenance_or_works",
            "annual_budget_cents": 100_000_000,
            "eligible_flats_excl_carparks": 4,
            "total_owners": 4,
        },
    )
    assert small_lsmp["procurement_category"] == "large_scale_maintenance"
    assert small_lsmp["min_tenders_required"] == 3


def test_cap344_lsmp_cliff_subject_exclusions_and_in_person_floor_sweep() -> None:
    # 1. Exact 3_000_000 * flats vs +1 cent LSMP cliff & excluded subjects
    flats = 80
    exact_lsmp = 3_000_000 * flats  # 240_000_000 cents (HK$2.4M)
    base_lsmp = {
        "procurement_date": "2025-07-13",
        "past_annual_expenditures_cents": [2_000_000_000],  # 20% = HK$4.0M > HK$2.4M
        "eligible_flats_excl_carparks": flats,
        "total_owners": 80,
        "owners_voting_in_person": 3,
        "owners_voting_by_proxy": 10,
    }

    at_cap = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {**base_lsmp, "procurement_amount_cents": exact_lsmp, "procurement_subject": "building_maintenance_or_works"},
    )
    assert at_cap["is_large_scale_maintenance"] is False
    assert at_cap["procurement_category"] == "type_1_high_value"
    assert at_cap["required_in_person_voting_owners"] == 0

    over_cap = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {
            **base_lsmp,
            "procurement_amount_cents": exact_lsmp + 1,
            "procurement_subject": "building_maintenance_or_works",
        },
    )
    assert over_cap["is_large_scale_maintenance"] is True
    assert over_cap["procurement_category"] == "large_scale_maintenance"
    assert over_cap["required_in_person_voting_owners"] == 4
    assert over_cap["in_person_voting_threshold_met"] is False

    for excluded_subj in ("cleaning_or_security", "building_manager", "general_supplies_or_services"):
        ex = execute_tool(
            "hk_cap344_bmo_procurement_eval",
            {**base_lsmp, "procurement_amount_cents": exact_lsmp + 1, "procurement_subject": excluded_subj},
        )
        assert ex["is_large_scale_maintenance"] is False
        assert ex["required_in_person_voting_owners"] == 0

    # Pre-2025-07-13 never triggers LSMP even when > HK$30k/flat on building_maintenance_or_works
    pre_lsmp = execute_tool(
        "hk_cap344_bmo_procurement_eval",
        {
            **base_lsmp,
            "procurement_date": "2025-07-12",
            "annual_budget_cents": 2_000_000_000,
            "procurement_amount_cents": exact_lsmp + 1,
            "procurement_subject": "building_maintenance_or_works",
        },
    )
    assert pre_lsmp["is_large_scale_maintenance"] is False
    assert pre_lsmp["procurement_category"] == "pre_2025_s20a_over_200k"

    # 2. min(ceil(5% * owners), 100) sweep across 19, 20, 21, 1980, 1981, 1999, 2000, 2001
    owner_sweeps = [
        (19, 1, 2),
        (20, 1, 2),
        (21, 2, 3),
        (1980, 99, 198),
        (1981, 100, 199),
        (1999, 100, 200),
        (2000, 100, 200),
        (2001, 100, 201),
    ]
    for owners, exp_in_person, exp_quorum in owner_sweeps:
        fail_res = execute_tool(
            "hk_cap344_bmo_procurement_eval",
            {
                "procurement_date": "2026-08-01",
                "procurement_amount_cents": 3_000_000 * 10 + 1,
                "procurement_subject": "building_maintenance_or_works",
                "past_annual_expenditures_cents": [50_000_000],
                "eligible_flats_excl_carparks": 10,
                "total_owners": owners,
                "owners_voting_in_person": exp_in_person - 1,
                "owners_voting_by_proxy": exp_quorum,
            },
        )
        assert fail_res["required_in_person_voting_owners"] == exp_in_person
        assert fail_res["general_meeting_10pct_quorum_owners"] == exp_quorum
        assert fail_res["general_meeting_quorum_met"] is True
        assert fail_res["in_person_voting_threshold_met"] is False

        pass_res = execute_tool(
            "hk_cap344_bmo_procurement_eval",
            {
                "procurement_date": "2026-08-01",
                "procurement_amount_cents": 3_000_000 * 10 + 1,
                "procurement_subject": "building_maintenance_or_works",
                "past_annual_expenditures_cents": [50_000_000],
                "eligible_flats_excl_carparks": 10,
                "total_owners": owners,
                "owners_voting_in_person": exp_in_person,
                "owners_voting_by_proxy": exp_quorum - exp_in_person,
            },
        )
        assert pass_res["in_person_voting_threshold_met"] is True
        assert pass_res["general_meeting_quorum_met"] is True
        assert pass_res["resolution_voting_gates_met"] is True


def test_cap344_s27_cpa_audit_cliffs_and_direct_bool_rejection() -> None:
    # Post-2025: 50_000_000 vs 50_000_001 cents regardless of flat count
    for amt, exp_audit in ((50_000_000, False), (50_000_001, True)):
        r_post = execute_tool(
            "hk_cap344_bmo_procurement_eval",
            {
                "procurement_date": "2025-07-13",
                "procurement_amount_cents": 500_000,
                "past_annual_expenditures_cents": [amt],
                "eligible_flats_excl_carparks": 12,
                "total_owners": 12,
            },
        )
        assert r_post["mandatory_cpa_audit_required"] is exp_audit

    # Pre-2025: 50 vs 51 flats
    for flats, exp_audit in ((50, False), (51, True)):
        r_pre = execute_tool(
            "hk_cap344_bmo_procurement_eval",
            {
                "procurement_date": "2025-07-12",
                "procurement_amount_cents": 500_000,
                "annual_budget_cents": 10_000_000,
                "eligible_flats_excl_carparks": flats,
                "total_owners": flats,
            },
        )
        assert r_pre["mandatory_cpa_audit_required"] is exp_audit

    with pytest.raises(ValueError, match="no booleans"):
        eval_cap344_bmo_procurement(
            procurement_date="2026-01-01",
            procurement_amount_cents=True,  # type: ignore[arg-type]
            past_annual_expenditures_cents=[10_000_000],
            eligible_flats_excl_carparks=20,
            total_owners=20,
        )


def test_cap344_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid_base = {
            "procurement_date": "2026-04-01",
            "procurement_amount_cents": 5_000_000,
            "past_annual_expenditures_cents": [50_000_000, 52_000_000],
            "eligible_flats_excl_carparks": 40,
            "total_owners": 40,
        }
        ok_resp = client.post("/v1/eval/hk_cap344_bmo_procurement_eval", json=valid_base)
        assert ok_resp.status_code == 200

        bad_bodies = (
            {k: v for k, v in valid_base.items() if k != "procurement_date"},
            {k: v for k, v in valid_base.items() if k != "procurement_amount_cents"},
            {k: v for k, v in valid_base.items() if k != "eligible_flats_excl_carparks"},
            {k: v for k, v in valid_base.items() if k != "total_owners"},
            {k: v for k, v in valid_base.items() if k != "past_annual_expenditures_cents"},
            {**valid_base, "procurement_date": "2025-02-29"},
            {**valid_base, "procurement_amount_cents": -1},
            {**valid_base, "procurement_amount_cents": 100.5},
            {**valid_base, "procurement_amount_cents": True},
            {**valid_base, "procurement_subject": "landscaping_only"},
            {**valid_base, "past_annual_expenditures_cents": []},
            {**valid_base, "past_annual_expenditures_cents": [1, 2, 3, 4]},
            {**valid_base, "past_annual_expenditures_cents": [-1]},
            {**valid_base, "past_annual_expenditures_cents": [True]},
            {**valid_base, "past_annual_expenditures_cents": [10.5]},
            {**valid_base, "past_annual_expenditures_cents": "50000000"},
            {**valid_base, "annual_budget_cents": -1},
            {**valid_base, "annual_budget_cents": False},
            {**valid_base, "eligible_flats_excl_carparks": 0},
            {**valid_base, "eligible_flats_excl_carparks": 100_001},
            {**valid_base, "total_owners": 0},
            {**valid_base, "total_owners": 200_001},
            {**valid_base, "owners_voting_in_person": -1},
            {**valid_base, "owners_voting_by_proxy": -1},
            {**valid_base, "owners_voting_in_person": 25, "owners_voting_by_proxy": 16},
            {**valid_base, "annual_income_or_expenditure_max_cents": -1},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_cap344_bmo_procurement_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
