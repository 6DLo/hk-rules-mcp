"""Tier 3 Lean 4 parity-backed 1-share boundary sweeps, ?packs=securities discovery, holiday guard, and HTTP 422 tests for Cap. 571 Part XV."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap571_part_xv_doi import eval_cap571_doi

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap571_part_xv_doi.json"
FACT_PATH = REPO_ROOT / "facts" / "cap571_part_xv_doi.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap571_part_xv_doi.json"
MODULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap571_part_xv_doi.py"


def test_cap571_doi_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 7
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap571_part_xv_doi.json"
        assert res["fact_provenance"][1]["file"] == "facts/hk_public_holidays.json"
        for k, expected_val in vec["expect"].items():
            assert res[k] == expected_val, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected_val!r}"


def test_cap571_doi_securities_pack_discovery_and_cutoffs() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        sec_resp = client.post(
            "/mcp?packs=securities",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_cap571_doi_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        for other_pack in ("statutes", "funds", "accounting"):
            other_resp = client.post(
                f"/mcp?packs={other_pack}",
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
            assert other_resp.status_code == 200
            other_names = {t["name"] for t in other_resp.json()["result"]["tools"]}
            assert "hk_cap571_doi_eval" not in other_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_cap571_doi_eval" in manifest["tools"]
        assert manifest["active_statutory_cutoffs"]["cap571_part_xv_commencement"] == "2003-04-01"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap571_doi_one_share_boundary_sweeps_and_zero_netting() -> None:
    den = 1_000_000

    # 1. Exact 1-share 5% long substantial-shareholder acquisition & cessation cliffs (49,999 vs 50,000)
    sub_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 0,
            "post_long_shares": 49_999,
        },
    )
    assert sub_5["post_long_pct_band"] == 4
    assert sub_5["post_is_substantial"] is False
    assert sub_5["filing_required"] is False
    assert sub_5["long_trigger_reasons"] == []

    at_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "holder_entity_type": "individual",
            "issued_voting_shares": den,
            "pre_long_shares": 49_999,
            "post_long_shares": 50_000,
        },
    )
    assert at_5["pre_long_pct_band"] == 4
    assert at_5["post_long_pct_band"] == 5
    assert at_5["post_is_substantial"] is True
    assert at_5["filing_required"] is True
    assert at_5["long_trigger_reasons"] == ["acquired_5pct_notifiable_interest"]
    assert at_5["di_form"] == "Form_1"
    assert at_5["verification_tier"] == "tier3_lean4_proved"
    assert len(at_5["lean_theorems"]) == 9

    cease_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 49_999,
        },
    )
    assert cease_5["pre_is_substantial"] is True
    assert cease_5["post_is_substantial"] is False
    assert cease_5["filing_required"] is True
    assert cease_5["long_trigger_reasons"] == ["ceased_5pct_notifiable_interest"]

    # 2. Exact 1-share whole-percentage band crossings (59,999 vs 60,000 upward and downward)
    intra_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 59_999,
        },
    )
    assert intra_5["pre_long_pct_band"] == 5
    assert intra_5["post_long_pct_band"] == 5
    assert intra_5["filing_required"] is False

    up_to_6 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 59_999,
            "post_long_shares": 60_000,
        },
    )
    assert up_to_6["pre_long_pct_band"] == 5
    assert up_to_6["post_long_pct_band"] == 6
    assert up_to_6["filing_required"] is True
    assert up_to_6["long_trigger_reasons"] == ["crossed_whole_pct_long_band"]

    down_to_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 61_000,
            "post_long_shares": 59_999,
        },
    )
    assert down_to_5["pre_long_pct_band"] == 6
    assert down_to_5["post_long_pct_band"] == 5
    assert down_to_5["filing_required"] is True
    assert down_to_5["long_trigger_reasons"] == ["crossed_whole_pct_long_band"]

    # 3. Change in nature of long interest (triggers iff post_is_substantial)
    nature_chg = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 55_000,
            "post_long_shares": 55_000,
            "nature_of_long_interest_changed": True,
        },
    )
    assert nature_chg["filing_required"] is True
    assert nature_chg["long_trigger_reasons"] == ["changed_nature_of_long_interest"]

    nature_below_5 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 49_999,
            "post_long_shares": 49_999,
            "nature_of_long_interest_changed": True,
        },
    )
    assert nature_below_5["filing_required"] is False

    # 4. Exact 1-share 1% short-position cliffs with >= 5% long (9,999 vs 10,000 and 19,999 vs 20,000)
    short_9999 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 50_000,
            "pre_short_shares": 0,
            "post_short_shares": 9_999,
        },
    )
    assert short_9999["post_short_pct_band"] == 0
    assert short_9999["post_has_notifiable_short"] is False
    assert short_9999["filing_required"] is False

    short_10000 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 50_000,
            "pre_short_shares": 9_999,
            "post_short_shares": 10_000,
        },
    )
    assert short_10000["post_short_pct_band"] == 1
    assert short_10000["post_has_notifiable_short"] is True
    assert short_10000["short_trigger_reasons"] == ["came_to_have_1pct_short_position"]
    assert short_10000["filing_required"] is True

    short_intra = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 50_000,
            "pre_short_shares": 10_000,
            "post_short_shares": 19_999,
        },
    )
    assert short_intra["filing_required"] is False

    short_cross_2 = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 50_000,
            "pre_short_shares": 19_999,
            "post_short_shares": 20_000,
        },
    )
    assert short_cross_2["short_trigger_reasons"] == ["crossed_whole_pct_short_band"]
    assert short_cross_2["filing_required"] is True

    short_cease_via_long_drop = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": den,
            "pre_long_shares": 50_000,
            "post_long_shares": 49_999,
            "pre_short_shares": 15_000,
            "post_short_shares": 15_000,
        },
    )
    assert short_cease_via_long_drop["long_trigger_reasons"] == ["ceased_5pct_notifiable_interest"]
    assert short_cease_via_long_drop["short_trigger_reasons"] == ["ceased_1pct_short_position"]

    # 5. Director Form_3A initial & ongoing 1-share triggers (zero 5%/1% threshold floor)
    dir_init_zero = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "holder_capacity": "director_or_chief_executive",
            "is_initial_notification": True,
            "issued_voting_shares": den,
            "pre_long_shares": 0,
            "post_long_shares": 0,
        },
    )
    assert dir_init_zero["di_form"] == "Form_3A"
    assert dir_init_zero["filing_required"] is False

    dir_init_one = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2026-06-15",
            "holder_capacity": "director_or_chief_executive",
            "is_initial_notification": True,
            "issued_voting_shares": den,
            "pre_long_shares": 0,
            "post_long_shares": 1,
            "pre_short_shares": 0,
            "post_short_shares": 1,
        },
    )
    assert dir_init_one["di_form"] == "Form_3A"
    assert dir_init_one["long_trigger_reasons"] == ["initial_director_long_interest"]
    assert dir_init_one["short_trigger_reasons"] == ["initial_director_short_position"]
    assert dir_init_one["business_days_window"] == 10


def test_cap571_doi_holiday_coverage_guard_and_commencement_cutoff() -> None:
    with pytest.raises(ValueError, match="2003-04-01"):
        eval_cap571_doi(
            relevant_event_date=dt.date(2003, 3, 31),
            issued_voting_shares=1_000_000,
            pre_long_shares=0,
            post_long_shares=50_000,
        )

    # Exact commencement date 2003-04-01 succeeds and downgrades tier due to 2003 holiday coverage
    commencement_res = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2003-04-01",
            "issued_voting_shares": 1_000_000,
            "pre_long_shares": 0,
            "post_long_shares": 50_000,
        },
    )
    assert commencement_res["ok"] is True
    assert commencement_res["holiday_coverage_complete"] is False
    assert commencement_res["verification_tier"] == "tier1_official_vectors"
    assert "2003" in commencement_res["stale_weight_warning"]

    # Out-of-coverage year 2099 downgrades verification_tier and emits stale_weight_warning
    future_res = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2099-06-10",
            "issued_voting_shares": 1_000_000,
            "pre_long_shares": 49_999,
            "post_long_shares": 50_000,
        },
    )
    assert future_res["filing_required"] is True
    assert future_res["holiday_coverage_complete"] is False
    assert future_res["verification_tier"] == "tier1_official_vectors"
    assert "2099" in future_res["stale_weight_warning"]

    # Cross-year deadline walk starting in covered 2027 and spilling into uncovered 2028
    spill_res = execute_tool(
        "hk_cap571_doi_eval",
        {
            "relevant_event_date": "2027-12-30",
            "is_initial_notification": True,
            "issued_voting_shares": 1_000_000,
            "pre_long_shares": 0,
            "post_long_shares": 50_000,
        },
    )
    assert spill_res["holiday_coverage_complete"] is False
    assert spill_res["verification_tier"] == "tier1_official_vectors"
    assert "2028" in spill_res["stale_weight_warning"]


def test_cap571_doi_http_422_validation_and_clean_room_hygiene() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        base = {
            "relevant_event_date": "2026-06-15",
            "issued_voting_shares": 1_000_000,
            "pre_long_shares": 40_000,
            "post_long_shares": 50_000,
        }
        bad_payloads = [
            {**base, "relevant_event_date": "2003-03-31"},
            {**base, "relevant_event_date": "not-a-date"},
            {**base, "issued_voting_shares": 0},
            {**base, "issued_voting_shares": -100},
            {**base, "pre_long_shares": -1},
            {**base, "post_long_shares": -1},
            {**base, "pre_short_shares": -1},
            {**base, "post_short_shares": -1},
            {**base, "pre_long_shares": 1_000_001},
            {**base, "post_long_shares": 1_000_001},
            {**base, "pre_short_shares": 1_000_001},
            {**base, "post_short_shares": 1_000_001},
            {**base, "post_long_shares": 50_000.5},
            {**base, "issued_voting_shares": True},
            {**base, "holder_capacity": "trustee"},
            {**base, "holder_entity_type": "partnership"},
            {**base, "is_initial_notification": "yes"},
            {**base, "nature_of_long_interest_changed": 1},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_cap571_doi_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)

    # AST & pin integrity verification
    source = MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    float_consts = [
        node for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, float)
    ]
    float_names = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "float"]
    long_strings = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) > 200
    ]
    assert len(float_consts) == 0
    assert len(float_names) == 0
    assert len(long_strings) == 0

    fact_bytes = FACT_PATH.read_bytes()
    pin_doc = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin_doc["bytes"] == len(fact_bytes)
    assert pin_doc["sha256"] == hashlib.sha256(fact_bytes).hexdigest()
