"""Tests for Zero-PII Hong Kong Agentic Statutory Demand Index (MIT) & Roadmap Auto-Ranking."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES, RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.demand_index import CANDIDATE_SLUGS_BY_CHAPTER


def test_demand_index_catalog_matches_roadmap_and_no_known_collisions() -> None:
    roadmap_doc = json.loads((Path(__file__).resolve().parents[2] / "roadmap.json").read_text(encoding="utf-8"))
    roadmap_modules = {m["id"]: m for m in roadmap_doc["modules"]}
    assert set(CANDIDATE_SLUGS_BY_CHAPTER.keys()).issubset(set(roadmap_modules.keys()))
    for cid, slugs in CANDIDATE_SLUGS_BY_CHAPTER.items():
        assert not (set(slugs) & KNOWN_TOOL_NAMES)
        assert roadmap_modules[cid].get("candidate_slugs") == list(slugs)


def test_demand_index_zero_call_state() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    try:
        res = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 10})
        assert res["ok"] is True
        assert res["license"] == "MIT"
        assert res["pii_policy"] == "zero_payload_values_recorded"
        assert res["regime_applied"] == "hk_agentic_statutory_demand_index_mit"
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) == 5
        assert res["fact_provenance"] == []
        assert "anthropic_economic_index_reference" not in res
        assert res["live_window"]["window_scope"] == "process_memory_since_start"
        assert res["live_window"]["total_calls"] == 0
        assert res["live_window"]["stale_weight_warnings_fired"] == 0
        assert res["live_window"]["stale_trap_rate_bps"] == 0
        assert res["live_window"]["top_live_tools"] == []
        assert res["live_window"]["unmapped_unknown_calls"] == 0
        assert res["live_window"]["unmapped_unknown_slugs"] == []
        roadmap = json.loads((Path(__file__).resolve().parents[2] / "roadmap.json").read_text(encoding="utf-8"))
        unclaimed = sum(c["status"] == "unclaimed" for c in roadmap["modules"])
        assert len(res["roadmap_demand_ranking"]) == min(10, unclaimed)
        assert all(r["status"] == "unclaimed" and r["observed_unfulfilled_calls"] == 0 for r in res["roadmap_demand_ranking"])

        res_live = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 10, "include_live": True})
        assert len(res_live["roadmap_demand_ranking"]) == 10
        assert any(item["status"] == "live" for item in res_live["roadmap_demand_ranking"])
        assert all(item["status"] in {"live", "unclaimed"} for item in res_live["roadmap_demand_ranking"])
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_demand_index_ranks_wedges_exact_bps_and_include_live() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        for _ in range(4):
            client.post("/v1/eval/hk_hkex_ch14a_eval", json={})
        for _ in range(2):
            client.post("/v1/eval/hk_distributable_profits_eval", json={})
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
        assert res["live_window"]["unmapped_unknown_calls"] == 0
        assert res["live_window"]["unmapped_unknown_slugs"] == []
        roadmap = json.loads((Path(__file__).resolve().parents[2] / "roadmap.json").read_text(encoding="utf-8"))
        unclaimed = sorted(m["id"] for m in roadmap["modules"] if m["status"] == "unclaimed")
        assert [r["chapter_id"] for r in res["roadmap_demand_ranking"]] == unclaimed[:25]
        assert all(r["status"] == "unclaimed" and r["observed_unfulfilled_calls"] == 0 for r in res["roadmap_demand_ranking"])

        res_live = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 25, "include_live": True})
        assert res_live["roadmap_demand_ranking"][0]["chapter_id"] == "hkex_ch14a_connected"
        assert res_live["roadmap_demand_ranking"][0]["observed_unfulfilled_calls"] == 4
        assert res_live["roadmap_demand_ranking"][1]["chapter_id"] == "cap622_consolidation_distributable"
        assert res_live["roadmap_demand_ranking"][1]["observed_unfulfilled_calls"] == 2
        assert any(r["status"] == "live" for r in res_live["roadmap_demand_ranking"])
        assert all(r["status"] in {"live", "unclaimed"} for r in res_live["roadmap_demand_ranking"])
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_demand_index_pillar_isolation_and_top_n_boundaries() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        for _ in range(3):
            client.post("/v1/eval/hk_hkex_ch14a_eval", json={})
        for _ in range(2):
            client.post("/v1/eval/hk_cap380_pwif_eval", json={})
        for _ in range(4):
            client.post("/v1/eval/hk_unmapped_future_eval", json={})
        for idx in range(1, 26):
            slug = f"hk_unknown_probe_{idx:02d}"
            client.post(f"/v1/eval/{slug}", json={})

        sec_res = execute_tool("hk_rules_demand_index", {"pillar": "securities", "top_n": 25})
        assert {r["chapter_id"] for r in sec_res["roadmap_demand_ranking"]} == set()
        assert all(r["observed_unfulfilled_calls"] == 0 for r in sec_res["roadmap_demand_ranking"])

        sec_live_res = execute_tool(
            "hk_rules_demand_index",
            {"pillar": "securities", "top_n": 25, "include_live": True},
        )
        sec_ranking = sec_live_res["roadmap_demand_ranking"]
        assert len(sec_ranking) == 25
        assert all(r["pillar"] == "securities" and r["status"] == "live" for r in sec_ranking)
        assert sec_ranking[0]["chapter_id"] == "hkex_ch14a_connected"
        assert sec_ranking[0]["observed_unfulfilled_calls"] == 3

        roadmap_doc = json.loads((Path(__file__).resolve().parents[2] / "roadmap.json").read_text(encoding="utf-8"))
        roadmap_by_id = {m["id"]: m for m in roadmap_doc["modules"]}
        live_sec_ids = [
            m["id"]
            for m in roadmap_doc["modules"]
            if m.get("pillar") == "securities" and m.get("status") == "live"
        ]
        expected_top25 = ["hkex_ch14a_connected"] + sorted(
            cid for cid in live_sec_ids if cid != "hkex_ch14a_connected"
        )[:24]
        assert [r["chapter_id"] for r in sec_ranking] == expected_top25
        assert "cap571_s103_offers_investments_prospectus" in expected_top25
        for cid in (
            "hkex_ch14a_connected",
            "cap571n_sfc_frr",
            "cap571d_pi_private_placement",
            "sfc_takeovers_r26",
            "cap571_part_xv_doi",
            "cap656_stablecoin_frs",
            "hkex_public_float_2026",
            "hkex_listing_eligibility_18c",
        ):
            assert roadmap_by_id[cid]["pillar"] == "securities"
            assert roadmap_by_id[cid]["status"] == "live"
        assert sec_res["live_window"]["unmapped_unknown_calls"] == 29
        assert sec_res["live_window"]["unmapped_unknown_slugs"] == []

        telem_summary = client.get("/v1/telemetry/summary").json()
        assert telem_summary["unmapped_unknown_calls"] == 29
        recorded_unknown = {item["tool"] for item in telem_summary["unknown_tools_top"]}
        assert "hk_hkex_ch14a_eval" in recorded_unknown
        assert "hk_cap380_pwif_eval" in recorded_unknown
        assert "hk_unmapped_future_eval" not in recorded_unknown
        assert all(not t.startswith("hk_unknown_probe_") for t in recorded_unknown)

        top1 = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 1, "include_live": True})
        assert len(top1["roadmap_demand_ranking"]) == 1
        assert top1["roadmap_demand_ranking"][0]["chapter_id"] == "hkex_ch14a_connected"
        assert top1["live_window"]["unmapped_unknown_slugs"] == []
        assert top1["live_window"]["unmapped_unknown_calls"] == 29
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
