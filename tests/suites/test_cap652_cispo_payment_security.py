"""Tier 3 boundary sweeps, pack discovery, holiday guard, and HTTP 422 tests for Cap. 652 CISPO."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap652_cispo_payment_security import (
    MAX_AMOUNT_CENTS,
    eval_cap652_cispo,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap652_cispo_payment_security.json"
FACT_PATH = REPO_ROOT / "facts" / "cap652_cispo_payment_security.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap652_cispo_payment_security.json"
MODULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap652_cispo_payment_security.py"


def test_cap652_cispo_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 8
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap652_cispo_payment_security.json"
        assert res["fact_provenance"][1]["file"] == "facts/hk_public_holidays.json"
        for k, expected_val in vec["expect"].items():
            assert res[k] == expected_val, (
                f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected_val!r}"
            )


def test_cap652_cispo_statutes_pack_discovery_and_cutoffs() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert resp.status_code == 200
        statute_names = {t["name"] for t in resp.json()["result"]["tools"]}
        assert "hk_cap652_cispo_eval" in statute_names

        for other_pack in ("funds", "securities", "accounting"):
            other_resp = client.post(
                f"/mcp?packs={other_pack}",
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
            assert other_resp.status_code == 200
            other_names = {t["name"] for t in other_resp.json()["result"]["tools"]}
            assert "hk_cap652_cispo_eval" not in other_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_cap652_cispo_eval" in manifest["tools"]
        assert manifest["active_statutory_cutoffs"]["cap652_cispo_commencement"] == "2025-08-28"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap652_cispo_threshold_commencement_and_deadline_sweeps() -> None:
    # 1. Construction works HK$5,000,000 threshold - 1 / threshold / threshold + 1
    works_thr = 500_000_000
    for val, expected in ((works_thr - 1, False), (works_thr, True), (works_thr + 1, True)):
        r = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2025-08-28",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": val,
                "is_subcontract": True,
                "subcontract_value_cents": 1,
                "payment_claim_date": "2026-06-15",
            },
        )
        assert r["meets_main_contract_threshold"] is expected
        assert r["cap652_applies"] is expected
        assert r["cascade_covered"] is expected

    # 2. Supply-only HK$500,000 threshold - 1 / threshold / threshold + 1
    supply_thr = 50_000_000
    for val, expected in ((supply_thr - 1, False), (supply_thr, True), (supply_thr + 1, True)):
        r = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2025-08-28",
                "main_contract_category": "supply_related_goods_or_services",
                "main_contract_value_cents": val,
                "payment_claim_date": "2026-06-15",
            },
        )
        assert r["meets_main_contract_threshold"] is expected
        assert r["cap652_applies"] is expected

    # 3. Commencement date cutoff: 2025-08-27 excluded vs 2025-08-28 covered
    pre = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2025-08-27",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "has_conditional_payment_clause": True,
            "payment_claim_date": "2026-06-15",
        },
    )
    assert pre["cap652_applies"] is False
    assert pre["conditional_payment_clause_void"] is False
    assert pre["conditional_payment_clause_enforceable"] is True

    on_date = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2025-08-28",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "has_conditional_payment_clause": True,
            "upstream_party_insolvent": True,
            "payment_claim_date": "2026-06-15",
        },
    )
    assert on_date["cap652_applies"] is True
    assert on_date["conditional_payment_clause_void"] is True
    assert on_date["conditional_payment_clause_enforceable"] is False

    # 4. Payment response deadline boundary: on-time vs +1 day late
    on_time = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "payment_claim_date": "2026-06-15",
            "contract_payment_days": 60,
            "contract_response_days": 30,
            "payment_response_served": True,
            "payment_response_date": "2026-07-15",
        },
    )
    assert on_time["payment_response_timely"] is True
    assert on_time["setoff_permitted_in_adjudication"] is True

    late = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "payment_claim_date": "2026-06-15",
            "contract_payment_days": 60,
            "contract_response_days": 30,
            "payment_response_served": True,
            "payment_response_date": "2026-07-16",
        },
    )
    assert late["payment_response_timely"] is False
    assert late["setoff_permitted_in_adjudication"] is False

    # 5. s.9 exclusions: employment & non-value-referenced consideration & private existing buildings
    emp = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "is_employment_contract": True,
            "is_non_value_referenced_consideration": True,
            "payment_claim_date": "2026-06-15",
        },
    )
    assert emp["cap652_applies"] is False
    assert emp["exclusion_reasons"] == [
        "employment_contract_exclusion",
        "non_value_referenced_consideration_exclusion",
    ]
    for excl in (
        "existing_residential_unit",
        "common_parts_existing_residential",
        "minor_non_residential_no_ba_approval",
    ):
        priv = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": works_thr,
                "owner_type": "private_sector",
                "site_work_exclusion": excl,
                "payment_claim_date": "2026-06-15",
            },
        )
        assert priv["cap652_applies"] is False
        assert "private_sector_existing_building_exclusion" in priv["exclusion_reasons"]

    # 6. Payment/response day caps around 59/60/61 and 29/30/31
    for p_in, p_exp in ((59, 59), (60, 60), (61, 60)):
        r = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": works_thr,
                "payment_claim_date": "2026-06-15",
                "contract_payment_days": p_in,
                "contract_response_days": 30,
            },
        )
        assert r["payment_deadline_days"] == p_exp
    for r_in, r_exp in ((29, 29), (30, 30), (31, 30)):
        r = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": works_thr,
                "payment_claim_date": "2026-06-15",
                "contract_payment_days": 60,
                "contract_response_days": r_in,
            },
        )
        assert r["payment_response_deadline_days"] == r_exp

    # 7. Dual suspension notice requirement
    for to_pay, to_owner, expected_valid in (
        (True, True, True),
        (True, False, False),
        (False, True, False),
        (False, False, False),
    ):
        r = execute_tool(
            "hk_cap652_cispo_eval",
            {
                "main_contract_date": "2026-01-01",
                "main_contract_category": "construction_works",
                "main_contract_value_cents": works_thr,
                "payment_claim_date": "2026-06-15",
                "suspension_notice_to_paying_party": to_pay,
                "suspension_notice_to_site_owner": to_owner,
            },
        )
        assert r["suspension_notice_valid"] is expected_valid

    # 8. Working-day extension monotonicity
    d0 = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "payment_claim_date": "2026-06-15",
            "agreed_extension_working_days": 0,
        },
    )
    d10 = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": works_thr,
            "payment_claim_date": "2026-06-15",
            "agreed_extension_working_days": 10,
        },
    )
    assert d0["adjudication_determination_deadline_date"] < d10["adjudication_determination_deadline_date"]


def test_cap652_cispo_holiday_coverage_guard_step_down() -> None:
    # Future uncovered year 2099 steps verification_tier down to tier1_official_vectors
    future_res = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": 500_000_000,
            "payment_claim_date": "2099-06-15",
        },
    )
    assert future_res["holiday_coverage_complete"] is False
    assert future_res["verification_tier"] == "tier1_official_vectors"
    assert "2099" in future_res["stale_weight_warning"]

    # Cross-year determination walk spilling from covered 2027 into uncovered 2028
    spill_res = execute_tool(
        "hk_cap652_cispo_eval",
        {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": 500_000_000,
            "payment_claim_date": "2027-09-15",
            "adjudication_notice_date": "2027-11-15",
        },
    )
    assert spill_res["holiday_coverage_complete"] is False
    assert spill_res["verification_tier"] == "tier1_official_vectors"
    assert "2028" in spill_res["stale_weight_warning"]


def test_cap652_cispo_http_422_validation_and_clean_room_hygiene() -> None:
    with pytest.raises(ValueError, match="cannot precede"):
        eval_cap652_cispo(
            main_contract_date=dt.date(2026, 1, 1),
            main_contract_category="construction_works",
            main_contract_value_cents=500_000_000,
            payment_claim_date=dt.date(2026, 6, 15),
            payment_response_date=dt.date(2026, 6, 14),
        )

    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        base = {
            "main_contract_date": "2026-01-01",
            "main_contract_category": "construction_works",
            "main_contract_value_cents": 500_000_000,
            "payment_claim_date": "2026-06-15",
        }
        bad_payloads = [
            {**base, "unexpected_key": 123},
            {**base, "payment_response_date": None},
            {**base, "main_contract_date": "1899-12-31"},
            {**base, "main_contract_date": "2101-01-01"},
            {**base, "main_contract_date": "not-a-date"},
            {**base, "main_contract_category": "consulting"},
            {**base, "main_contract_value_cents": -1},
            {**base, "main_contract_value_cents": True},
            {**base, "main_contract_value_cents": 100.5},
            {**base, "main_contract_value_cents": MAX_AMOUNT_CENTS + 1},
            {**base, "subcontract_value_cents": -1},
            {**base, "subcontract_value_cents": MAX_AMOUNT_CENTS + 1},
            {**base, "owner_type": "charity"},
            {**base, "site_work_exclusion": "commercial_fitout"},
            {**base, "is_subcontract": "yes"},
            {**base, "contract_payment_days": 0},
            {**base, "contract_payment_days": 366},
            {**base, "contract_response_days": 0},
            {**base, "contract_response_days": 366},
            {**base, "agreed_extension_working_days": -1},
            {**base, "agreed_extension_working_days": 181},
            {**base, "payment_response_date": "2026-06-14"},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_cap652_cispo_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)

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
