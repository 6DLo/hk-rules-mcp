"""Tests for Zero-PII Hong Kong Agentic Statutory Demand Index (MIT) & Roadmap Auto-Ranking."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from server.mcp_server import KNOWN_TOOL_NAMES, RATE_LIMITER, TELEMETRY, app, execute_tool
from server.rules.demand_index import CANDIDATE_SLUGS_BY_CHAPTER


def test_demand_index_catalog_matches_roadmap_and_no_known_collisions() -> None:
    roadmap_doc = json.loads((Path(__file__).resolve().parents[2] / "roadmap.json").read_text(encoding="utf-8"))
    roadmap_ids = {m["id"] for m in roadmap_doc["modules"]}
    assert set(CANDIDATE_SLUGS_BY_CHAPTER.keys()).issubset(roadmap_ids)
    for slugs in CANDIDATE_SLUGS_BY_CHAPTER.values():
        assert not (set(slugs) & KNOWN_TOOL_NAMES)


def test_demand_index_zero_call_state() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    try:
        res = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 10})
        assert res["ok"] is True
        assert res["license"] == "MIT"
        assert res["pii_policy"] == "zero_payload_values_recorded"
        assert res["regime_applied"] == "hk_agentic_statutory_demand_index_mit"
        assert res["verification_tier"] == "tier2_boundary_swept"
        assert res["fact_provenance"] == []
        assert "anthropic_economic_index_reference" not in res
        assert res["live_window"]["window_scope"] == "process_memory_since_start"
        assert res["live_window"]["total_calls"] == 0
        assert res["live_window"]["stale_weight_warnings_fired"] == 0
        assert res["live_window"]["stale_trap_rate_bps"] == 0
        assert res["live_window"]["top_live_tools"] == []
        assert res["live_window"]["unmapped_unknown_slugs"] == []
        assert len(res["roadmap_demand_ranking"]) > 0
        assert all(item["status"] != "live" for item in res["roadmap_demand_ranking"])
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_demand_index_ranks_wedges_exact_bps_and_include_live() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        for _ in range(4):
            client.post("/v1/eval/hk_hkex_ch14_eval", json={})
        for _ in range(2):
            client.post("/v1/eval/hk_sme_frs_eval", json={})
        client.post(
            "/v1/eval/hk_stamp_duty_eval",
            json={
                "instrument_type": "residential",
                "consideration_cents": 10_500_000_000,
                "execution_date": "2026-06-15",
            },
        )

        res = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 25})
        assert res["license"] == "MIT"
        assert res["live_window"]["total_calls"] == 7
        assert res["live_window"]["stale_weight_warnings_fired"] == 1
        assert res["live_window"]["stale_trap_rate_bps"] == 1428
        assert res["live_window"]["top_live_tools"] == [
            {"tool": "hk_stamp_duty_eval", "calls": 1, "share_bps": 1428}
        ]
        assert res["live_window"]["unmapped_unknown_slugs"] == []
        assert res["roadmap_demand_ranking"][0]["chapter_id"] == "hkex_ch14_notifiable"
        assert res["roadmap_demand_ranking"][0]["observed_unfulfilled_calls"] == 4
        assert res["roadmap_demand_ranking"][1]["chapter_id"] == "cap622_sch3_reporting_exemption"
        assert res["roadmap_demand_ranking"][1]["observed_unfulfilled_calls"] == 2
        assert all(r["status"] != "live" for r in res["roadmap_demand_ranking"])

        res_live = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 25, "include_live": True})
        assert any(r["status"] == "live" for r in res_live["roadmap_demand_ranking"])
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_demand_index_pillar_isolation_and_top_n_boundaries() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        for _ in range(3):
            client.post("/v1/eval/hk_hkex_ch14_eval", json={})
        for _ in range(2):
            client.post("/v1/eval/hk_sme_frs_eval", json={})
        for _ in range(4):
            client.post("/v1/eval/hk_unmapped_future_eval", json={})
        for idx in range(1, 26):
            slug = f"hk_unknown_probe_{idx:02d}"
            client.post(f"/v1/eval/{slug}", json={})

        sec_res = execute_tool("hk_rules_demand_index", {"pillar": "securities", "top_n": 25})
        assert [r["chapter_id"] for r in sec_res["roadmap_demand_ranking"]] == ["hkex_ch14_notifiable"]
        assert sec_res["roadmap_demand_ranking"][0]["observed_unfulfilled_calls"] == 3

        unmapped_tools = [u["tool"] for u in sec_res["live_window"]["unmapped_unknown_slugs"]]
        assert "hk_sme_frs_eval" not in unmapped_tools
        assert "hk_hkex_ch14_eval" not in unmapped_tools
        assert "hk_unmapped_future_eval" in unmapped_tools
        assert len(unmapped_tools) == 25
        assert unmapped_tools[0] == "hk_unmapped_future_eval"
        assert "hk_unknown_probe_21" in unmapped_tools
        assert "hk_unknown_probe_24" in unmapped_tools
        assert "hk_unknown_probe_25" not in unmapped_tools

        top1 = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 1})
        assert len(top1["roadmap_demand_ranking"]) == 1
        assert len(top1["live_window"]["unmapped_unknown_slugs"]) == 1
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_demand_index_rejects_bad_inputs_with_422() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        for bad_payload in (
            {"pillar": "bogus"},
            {"top_n": 0},
            {"top_n": 26},
            {"top_n": True},
            {"top_n": 1.5},
            {"top_n": "5"},
            {"include_live": "true"},
        ):
            resp = client.post("/v1/eval/hk_rules_demand_index", json=bad_payload)
            assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)
