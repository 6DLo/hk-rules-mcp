"""Boundary sweeps, OECD nexus uplift cliffs, s.14(5) two-tiered exclusion tests, and HTTP 422 checks for Cap. 112 R&D & Patent Box."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap112_rd_patent_box import IP_ASSET_TYPES, eval_rd_patent_box

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap112_rd_patent_box.json"
FACT_PATH = REPO_ROOT / "facts" / "cap112_rd_patent_box.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap112_rd_patent_box.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap112_rd_patent_box.py"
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


def test_cap112_rd_patent_box_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 7
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap112_rd_patent_box.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_cap112_rd_patent_box_statutes_pack_discovery_and_mcp_jsonrpc() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post("/mcp?packs=statutes", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_rd_patent_box_eval" in stat_names

        for other_pack in ("funds", "securities", "accounting"):
            other_resp = client.post(
                f"/mcp?packs={other_pack}",
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
            assert other_resp.status_code == 200
            other_names = {t["name"] for t in other_resp.json()["result"]["tools"]}
            assert "hk_rd_patent_box_eval" not in other_names

        call_resp = client.post(
            "/mcp?packs=statutes",
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {
                    "name": "hk_rd_patent_box_eval",
                    "arguments": {
                        "year_of_assessment_start": 2025,
                        "type_b_hk_direct_or_dlri_rd_cents": 500_000_000,
                        "type_a_other_qualifying_rd_cents": 300_000_000,
                    },
                },
            },
        )
        assert call_resp.status_code == 200
        sc = call_resp.json()["result"]["structuredContent"]
        assert sc["total_sch45_rd_deduction_cents"] == 1_500_000_000

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_rd_patent_box_eval" in manifest["tools"]
        cutoffs = manifest["active_statutory_cutoffs"]
        assert cutoffs["cap112_sch17fd_patent_box_gazetted"] == "2024-07-05"
        assert cutoffs["cap112_sch45_rd_enhanced_deduction"] == "2018-04-01"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap112_sch45_type_b_2m_tier_boundary_sweep() -> None:
    # Exact HK$2,000,000 (200_000_000 cents) +/- 1 cent cliff:
    # 199_999_999 -> all 300% -> deduction = 599_999_997, extra = 399_999_998
    # 200_000_000 -> all 300% -> deduction = 600_000_000, extra = 400_000_000
    # 200_000_001 -> 200M*3 + 1*2 = 600_000_002, extra = 400_000_001
    cases = [
        (0, 0, 0, 0, 0),
        (1, 1, 0, 3, 2),
        (199_999_999, 199_999_999, 0, 599_999_997, 399_999_998),
        (200_000_000, 200_000_000, 0, 600_000_000, 400_000_000),
        (200_000_001, 200_000_000, 1, 600_000_002, 400_000_001),
    ]
    for spend, exp_t1, exp_ex, exp_ded, exp_extra in cases:
        res = execute_tool(
            "hk_rd_patent_box_eval",
            {
                "year_of_assessment_start": 2018,
                "type_b_hk_direct_or_dlri_rd_cents": spend,
                "type_a_other_qualifying_rd_cents": 100,
                "non_qualifying_or_subsidised_rd_cents": 999,
            },
        )
        assert res["type_b_tier1_cents"] == exp_t1
        assert res["type_b_excess_cents"] == exp_ex
        assert res["type_b_deduction_cents"] == exp_ded
        assert res["type_b_extra_super_deduction_cents"] == exp_extra
        assert res["type_a_deduction_cents"] == 100
        assert res["total_sch45_rd_deduction_cents"] == exp_ded + 100


def test_cap112_sch17fd_oecd_nexus_uplift_cap_and_yoa_cutoff_boundaries() -> None:
    # 1. Exact OECD 30% uplift cap boundary: EE * 130 == TE * 100 when EE = 100, NE = 30 (TE = 130)
    # vs EE = 100, NE = 31 (TE = 131 -> 13000 / 13100 = 9923 bps < 100%)
    exact_cap = execute_tool(
        "hk_rd_patent_box_eval",
        {
            "year_of_assessment_start": 2023,
            "patent_box_elected": True,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 131_000_000,
            "nexus_eligible_rd_expenditure_cents": 100,
            "nexus_non_eligible_expenditure_cents": 30,
        },
    )
    assert exact_cap["yoa_patent_box_in_force"] is True
    assert exact_cap["patent_box_active"] is True
    assert exact_cap["nexus_uplift_capped_at_100pct"] is True
    assert exact_cap["nexus_ratio_bps"] == 10_000
    assert exact_cap["concessionary_ip_profits_cents"] == 131_000_000
    assert exact_cap["standard_rate_ip_profits_cents"] == 0

    below_cap = execute_tool(
        "hk_rd_patent_box_eval",
        {
            "year_of_assessment_start": 2023,
            "patent_box_elected": True,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 131_000_000,
            "nexus_eligible_rd_expenditure_cents": 100,
            "nexus_non_eligible_expenditure_cents": 31,
        },
    )
    assert below_cap["nexus_uplift_capped_at_100pct"] is False
    assert below_cap["nexus_ratio_bps"] == 9923
    assert below_cap["concessionary_ip_profits_cents"] == 130_000_000
    assert below_cap["standard_rate_ip_profits_cents"] == 1_000_000

    # 2. Zero TE and zero eligible IP profits edge cases
    zero_te = execute_tool(
        "hk_rd_patent_box_eval",
        {
            "year_of_assessment_start": 2025,
            "patent_box_elected": True,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 100_000_000,
            "nexus_eligible_rd_expenditure_cents": 0,
            "nexus_non_eligible_expenditure_cents": 0,
        },
    )
    assert zero_te["patent_box_active"] is True
    assert zero_te["nexus_uplift_capped_at_100pct"] is False
    assert zero_te["nexus_ratio_bps"] == 0
    assert zero_te["concessionary_ip_profits_cents"] == 0
    assert zero_te["standard_rate_ip_profits_cents"] == 100_000_000
    assert zero_te["two_tiered_disqualified_by_s14_5"] is True

    # Non-active Patent Box with positive EE/NE still reports informational nexus metrics with 0 concessionary profits
    inactive_with_nexus = execute_tool(
        "hk_rd_patent_box_eval",
        {
            "year_of_assessment_start": 2025,
            "patent_box_elected": False,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 100_000_000,
            "nexus_eligible_rd_expenditure_cents": 100,
            "nexus_non_eligible_expenditure_cents": 30,
        },
    )
    assert inactive_with_nexus["patent_box_active"] is False
    assert inactive_with_nexus["nexus_uplift_capped_at_100pct"] is True
    assert inactive_with_nexus["nexus_ratio_bps"] == 10_000
    assert inactive_with_nexus["concessionary_ip_profits_cents"] == 0
    assert inactive_with_nexus["two_tiered_disqualified_by_s14_5"] is False

    # 3. YoA 2022 vs 2023 Patent Box commencement cliff & all 5 IP asset types
    for yoa, exp_in_force in ((2018, False), (2022, False), (2023, True), (2026, True), (2100, True)):
        r = execute_tool(
            "hk_rd_patent_box_eval",
            {
                "year_of_assessment_start": yoa,
                "patent_box_elected": True,
                "ip_asset_type": "patent",
                "eligible_ip_assessable_profits_cents": 100_000_000,
                "nexus_eligible_rd_expenditure_cents": 100_000_000,
            },
        )
        assert r["yoa_patent_box_in_force"] is exp_in_force
        assert r["patent_box_active"] is exp_in_force

    for ip_type in IP_ASSET_TYPES:
        qual = ip_type in ("patent", "plant_variety_right", "copyrighted_software")
        r = execute_tool(
            "hk_rd_patent_box_eval",
            {
                "year_of_assessment_start": 2025,
                "patent_box_elected": True,
                "ip_asset_type": ip_type,
                "eligible_ip_assessable_profits_cents": 100_000_000,
                "nexus_eligible_rd_expenditure_cents": 100_000_000,
            },
        )
        assert r["ip_asset_qualifies"] is qual
        assert r["trademark_or_ineligible_ip_excluded"] is (not qual)
        assert r["patent_box_active"] is qual


def test_cap112_s14_5_two_tiered_band_and_unincorporated_rates() -> None:
    # Two-tiered first band HK$2,000,000 (200_000_000 cents) +/- 1 cent cliff when Patent Box is NOT elected
    for profits, exp_tax in (
        (199_999_999, (199_999_999 * 825) // 10_000),
        (200_000_000, 16_500_000),
        (200_000_001, (200_000_000 * 825 + 1 * 1650) // 10_000),
        (200_000_100, 16_500_016),
    ):
        r = execute_tool(
            "hk_rd_patent_box_eval",
            {
                "year_of_assessment_start": 2025,
                "entity_type": "corporation",
                "patent_box_elected": False,
                "other_non_ip_assessable_profits_cents": profits,
                "two_tiered_otherwise_available": True,
            },
        )
        assert r["baseline_no_patent_box_tax_cents"] == exp_tax
        assert r["effective_profits_tax_cents"] == exp_tax

    # Unincorporated without s.14A two-tiered availability (flat 15% baseline vs 5% Patent Box)
    uninc_no_two_tier = execute_tool(
        "hk_rd_patent_box_eval",
        {
            "year_of_assessment_start": 2025,
            "entity_type": "unincorporated",
            "patent_box_elected": True,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 200_000_000,
            "nexus_eligible_rd_expenditure_cents": 200_000_000,
            "other_non_ip_assessable_profits_cents": 100_000_000,
            "two_tiered_otherwise_available": False,
        },
    )
    assert uninc_no_two_tier["standard_tax_rate_bps"] == 1500
    assert uninc_no_two_tier["two_tiered_half_rate_bps"] == 750
    assert uninc_no_two_tier["baseline_no_patent_box_tax_cents"] == 45_000_000
    assert uninc_no_two_tier["effective_profits_tax_cents"] == 25_000_000
    assert uninc_no_two_tier["patent_box_net_tax_saving_vs_baseline_cents"] == 20_000_000


def test_cap112_rd_patent_box_rest_422_and_clean_room_ast_invariants() -> None:
    # 1. Verify AST zero-float, pin SHA-256/bytes, and <= 200-char string hygiene across rule + JSON artifacts
    tree = ast.parse(RULE_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant):
            assert not isinstance(node.value, float), f"Disallowed float constant: {node.value!r}"
            if isinstance(node.value, str):
                assert len(node.value) <= 200, f"String literal > 200 chars ({len(node.value)}): {node.value!r}"
                low = node.value.lower()
                for marker in FORBIDDEN_MARKERS:
                    assert marker not in low
        if isinstance(node, ast.Name):
            assert node.id != "float", "Disallowed float identifier in rule module"

    for json_path in (FACT_PATH, PIN_PATH, VECTORS_PATH):
        parsed = json.loads(json_path.read_text(encoding="utf-8"))
        for s in _iter_json_strings(parsed):
            assert len(s) <= 200, f"String > 200 chars in {json_path.name} ({len(s)}): {s!r}"
            low = s.lower()
            for marker in FORBIDDEN_MARKERS:
                assert marker not in low

    raw_fact = FACT_PATH.read_bytes()
    pin_doc = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin_doc["file"] == "facts/cap112_rd_patent_box.json"
    assert pin_doc["upstream_url"] == "https://www.ird.gov.hk/eng/tax/bus_patentbox.htm"
    assert pin_doc["authority_class"] == "hksar_statute"
    assert pin_doc["content_kind"] == "clean_room_parameters"
    assert pin_doc["retrieved_date"] == "2026-12-18"
    assert pin_doc["sha256"] == hashlib.sha256(raw_fact).hexdigest()
    assert pin_doc["bytes"] == len(raw_fact)

    # 2. HTTP 200 + 422 REST validation sweeps
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid_base = {
            "year_of_assessment_start": 2025,
            "entity_type": "corporation",
            "type_b_hk_direct_or_dlri_rd_cents": 200_000_000,
            "patent_box_elected": True,
            "ip_asset_type": "patent",
            "eligible_ip_assessable_profits_cents": 500_000_000,
            "nexus_eligible_rd_expenditure_cents": 500_000_000,
        }
        ok_resp = client.post("/v1/eval/hk_rd_patent_box_eval", json=valid_base)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["effective_profits_tax_cents"] == 25_000_000

        bad_bodies = (
            {},
            {**valid_base, "year_of_assessment_start": 2017},
            {**valid_base, "year_of_assessment_start": 2101},
            {**valid_base, "year_of_assessment_start": True},
            {**valid_base, "year_of_assessment_start": 2025.0},
            {**valid_base, "year_of_assessment_start": None},
            {**valid_base, "entity_type": "partnership_invalid"},
            {**valid_base, "entity_type": None},
            {**valid_base, "type_b_hk_direct_or_dlri_rd_cents": -1},
            {**valid_base, "type_b_hk_direct_or_dlri_rd_cents": 10**16 + 1},
            {**valid_base, "type_b_hk_direct_or_dlri_rd_cents": False},
            {**valid_base, "type_a_other_qualifying_rd_cents": -1},
            {**valid_base, "non_qualifying_or_subsidised_rd_cents": -1},
            {**valid_base, "patent_box_elected": "true"},
            {**valid_base, "patent_box_elected": None},
            {**valid_base, "ip_asset_type": "trade_secret"},
            {**valid_base, "eligible_ip_assessable_profits_cents": -1},
            {**valid_base, "nexus_eligible_rd_expenditure_cents": -1},
            {**valid_base, "nexus_non_eligible_expenditure_cents": -1},
            {**valid_base, "other_non_ip_assessable_profits_cents": -1},
            {**valid_base, "two_tiered_otherwise_available": 1},
        )
        for bad in bad_bodies:
            resp = client.post("/v1/eval/hk_rd_patent_box_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"

        for bad_kwargs in (
            {"year_of_assessment_start": 2017},
            {"year_of_assessment_start": 2101},
            {"year_of_assessment_start": True},
            {"year_of_assessment_start": 2025, "entity_type": "invalid"},
            {"year_of_assessment_start": 2025, "ip_asset_type": "invalid"},
            {"year_of_assessment_start": 2025, "patent_box_elected": 1},  # type: ignore[arg-type]
            {"year_of_assessment_start": 2025, "two_tiered_otherwise_available": "yes"},  # type: ignore[arg-type]
        ):
            with pytest.raises(ValueError):
                eval_rd_patent_box(**bad_kwargs)  # type: ignore[arg-type]
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
