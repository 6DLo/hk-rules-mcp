"""Unit tests, boundary sweeps, clean-room checks, and HTTP 422 validation for Cap. 112 IBA/CBA, Donations & Losses."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap112_iba_cba_losses_donations.json"
FACT_PATH = REPO_ROOT / "facts" / "cap112_iba_cba_losses_donations.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap112_iba_cba_losses_donations.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap112_iba_cba_losses_donations.py"

FORBIDDEN_MARKERS = (
    "all rights reserved",
    "reproduced with permission",
    "ifrs foundation",
    "illustrative example",
)


def _iter_json_strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        out: list[str] = []
        for val in node.values():
            out.extend(_iter_json_strings(val))
        return out
    if isinstance(node, list):
        out = []
        for item in node:
            out.extend(_iter_json_strings(item))
        return out
    return []


def test_cap112_iba_cba_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == "hk_cap112_iba_cba_losses_eval"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap112_iba_cba_losses_donations.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_cap112_iba_cba_fact_pin_and_clean_room() -> None:
    raw = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap112_iba_cba_losses_donations.json"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap112"
    assert pin["bytes"] == len(raw)
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert len(raw) <= 16_384

    fact_doc = json.loads(raw.decode("utf-8"))
    assert "covered_until" not in fact_doc
    assert "coverage_kind" not in fact_doc
    for s in _iter_json_strings(fact_doc):
        assert len(s) <= 300
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low

    vec_doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for s in _iter_json_strings(vec_doc):
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low


def test_cap112_iba_cba_no_floats_or_subprocess() -> None:
    source = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal banned: {node.value!r}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            raise AssertionError("float() cast banned")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            assert "subprocess" not in names


def test_cap112_iba_cba_pack_discovery_and_cutoffs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        acc_resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert acc_resp.status_code == 200
        acc_names = {t["name"] for t in acc_resp.json()["result"]["tools"]}
        assert "hk_cap112_iba_cba_losses_eval" in acc_names

        for other_pack in ("statutes", "funds", "securities"):
            resp = client.post(f"/mcp?packs={other_pack}", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            assert resp.status_code == 200
            names = {t["name"] for t in resp.json()["result"]["tools"]}
            assert "hk_cap112_iba_cba_losses_eval" not in names

        manifest = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert "hk_cap112_iba_cba_losses_eval" in manifest["tools"]
        cutoffs = manifest["active_statutory_cutoffs"]
        assert cutoffs["cap112_s33a_s34_limit_abolition_2024_25"] == "2024-04-01"
        assert cutoffs["cap112_s16d_s26c_donation_cap_25pct"] == "2003-04-01"
        assert cutoffs["cap112_s16d_s26c_donation_cap_35pct"] == "2008-04-01"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize(
    ("years", "expected_blocked"),
    [(24, False), (25, True), (26, True)],
)
def test_cap112_cba_legacy_25y_boundary_sweep(years: int, expected_blocked: bool) -> None:
    res = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": "2024-03-31",  # YA 2023/24
            "building_type": "cba",
            "years_since_first_use": years,
            "qualifying_cost_cents": 1_000_000_000,
            "residue_before_cents": 500_000_000,
        },
    )
    assert res["year_of_assessment"] == "2023/24"
    assert res["time_limit_blocked"] is expected_blocked
    assert res["annual_allowance_cents"] == (0 if expected_blocked else 40_000_000)

    for post_date in ("2024-04-01", "2024-12-31", "2025-03-31"):
        post = execute_tool(
            "hk_cap112_iba_cba_losses_eval",
            {
                "basis_period_end_date": post_date,  # YA 2024/25
                "building_type": "cba",
                "years_since_first_use": years,
                "qualifying_cost_cents": 1_000_000_000,
                "residue_before_cents": 500_000_000,
            },
        )
        assert post["year_of_assessment"] == "2024/25"
        assert post["building_limit_abolished"] is True
        assert post["time_limit_blocked"] is False
        assert post["annual_allowance_cents"] == 40_000_000


def test_cap112_second_hand_pre_and_post_2024() -> None:
    pre = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": "2024-03-31",
            "building_type": "cba",
            "is_second_hand_acquisition": True,
            "years_since_first_use": 15,
            "qualifying_cost_cents": 2_000_000_000,
            "residue_after_sale_cents": 500_000_000,
            "residue_before_cents": 500_000_000,
        },
    )
    assert pre["initial_allowance_cents"] == 0
    assert pre["annual_allowance_base_cents"] == 500_000_000
    assert pre["annual_allowance_cents"] == 50_000_000  # 500M / (25 - 15)

    post = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": "2024-12-31",
            "building_type": "cba",
            "is_second_hand_acquisition": True,
            "years_since_first_use": 15,
            "qualifying_cost_cents": 2_000_000_000,
            "residue_after_sale_cents": 500_000_000,
            "residue_before_cents": 500_000_000,
        },
    )
    assert post["initial_allowance_cents"] == 0
    assert post["annual_allowance_base_cents"] == 500_000_000
    assert post["annual_allowance_cents"] == 20_000_000  # 4% of 500M


@pytest.mark.parametrize(
    ("years", "expected_blocked"),
    [(49, False), (50, True), (51, True)],
)
def test_cap112_iba_pre1965_50y_boundary_sweep(years: int, expected_blocked: bool) -> None:
    res = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": "2024-03-31",
            "building_type": "iba",
            "is_new_construction": True,
            "first_used_before_1965_66": True,
            "years_since_first_use": years,
            "qualifying_cost_cents": 500_000_000,
            "residue_before_cents": 100_000_000,
        },
    )
    assert res["initial_rate_bps"] == 1000
    assert res["initial_allowance_cents"] == 50_000_000
    assert res["annual_rate_bps"] == 200
    assert res["legacy_time_limit_years"] == 50
    assert res["time_limit_blocked"] is expected_blocked
    assert res["annual_allowance_cents"] == (0 if expected_blocked else 10_000_000)


@pytest.mark.parametrize(
    ("date_str", "expected_ya", "expected_bps"),
    [
        ("2003-03-31", "2002/03", 1000),
        ("2003-04-01", "2003/04", 2500),
        ("2003-12-31", "2003/04", 2500),
        ("2008-03-31", "2007/08", 2500),
        ("2008-04-01", "2008/09", 3500),
        ("2008-12-31", "2008/09", 3500),
    ],
)
def test_cap112_donation_ya_cutoff_and_floor_sweeps(date_str: str, expected_ya: str, expected_bps: int) -> None:
    res = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": date_str,
            "assessable_profits_before_donations_cents": 100_000_000,
            "charitable_donations_cents": 40_000_000,
        },
    )
    assert res["year_of_assessment"] == expected_ya
    assert res["donation_cap_bps"] == expected_bps
    assert res["deductible_donation_cents"] == (100_000_000 * expected_bps) // 10_000

    for amt, met in ((9_999, False), (10_000, True), (10_001, True)):
        floor_res = execute_tool(
            "hk_cap112_iba_cba_losses_eval",
            {
                "basis_period_end_date": date_str,
                "assessable_profits_before_donations_cents": 100_000_000,
                "charitable_donations_cents": amt,
            },
        )
        assert floor_res["donation_floor_met"] is met
        assert floor_res["deductible_donation_cents"] == (amt if met else 0)


def test_cap112_s61b_pending_flag_preserves_bf_loss() -> None:
    res = execute_tool(
        "hk_cap112_iba_cba_losses_eval",
        {
            "basis_period_end_date": "2026-03-31",
            "assessable_profits_before_donations_cents": 100_000_000,
            "brought_forward_loss_cents": 80_000_000,
            "shareholding_change_dominant_tax_purpose": True,
        },
    )
    assert res["s61b_anti_avoidance_flagged"] is True
    assert res["s61b_disallowed_setoff_pending"] is True
    assert res["loss_set_off_cents"] == 0
    assert res["net_chargeable_profits_cents"] == 100_000_000
    assert res["loss_carried_forward_cents"] == 80_000_000


def test_cap112_iba_cba_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        bad_payloads = [
            {"basis_period_end_date": " 2025-03-31"},
            {"basis_period_end_date": "2025-03-31 "},
            {"basis_period_end_date": "2025-02-29"},
            {"basis_period_end_date": "1899-12-31"},
            {"basis_period_end_date": "2025-03-31", "building_type": "residential"},
            {"basis_period_end_date": "2025-03-31", "years_since_first_use": -1},
            {"basis_period_end_date": "2025-03-31", "years_since_first_use": 201},
            {"basis_period_end_date": "2025-03-31", "charitable_donations_cents": -100},
            {"basis_period_end_date": "2025-03-31", "qualifying_cost_cents": 10**15 + 1},
            {"basis_period_end_date": "2025-03-31", "is_disposed": "yes"},
            {"basis_period_end_date": "2025-03-31", "years_since_first_use": True},
            {"basis_period_end_date": "2025-03-31", "qualifying_cost_cents": 1.5},
            {
                "basis_period_end_date": "2025-03-31",
                "assessable_profits_before_donations_cents": 100,
                "current_year_loss_cents": 1,
            },
        ]
        for payload in bad_payloads:
            resp = client.post("/v1/eval/hk_cap112_iba_cba_losses_eval", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
