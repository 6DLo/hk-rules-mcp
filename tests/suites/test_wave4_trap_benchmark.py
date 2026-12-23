"""Deterministic regression tests for the 12-prompt Wave 4 Statutory Trap Benchmark Suite."""

from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.run_trap_benchmark import load_jsonl_responses, validate_remote_url  # noqa: E402
from benchmarks.run_wave4_trap_benchmark import (  # noqa: E402
    DEFAULT_WAVE4_BASELINE_PATH,
    WAVE4_PROMPTS_PATH,
    format_markdown_report,
    load_default_baseline_responses,
    load_wave4_benchmark,
    reconcile_via_audit_draft,
    score_responses,
    verify_ground_truth,
)
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

RUNNER_PATH = REPO_ROOT / "benchmarks" / "run_wave4_trap_benchmark.py"
ACCEPTED_WAVE4_TIERS = frozenset({"tier2_boundary_swept", "tier3_lean4_proved"})
FORBIDDEN_COPYRIGHT_MARKERS = (
    "all rights reserved",
    "reproduced with permission",
    "ifrs foundation",
    "illustrative example",
)


def test_wave4_12_prompt_ground_truth_and_tier_agnostic_audit_reconciliation() -> None:
    verified = verify_ground_truth(pillar="all", include_core=False)
    assert len(verified) == 12

    sec_items = [it for it in verified if it["pillar"] == "securities"]
    stat_items = [it for it in verified if it["pillar"] == "statutes"]
    assert len(sec_items) == 4
    assert len(stat_items) == 8

    # Confirm exactly 2 traps per Wave 4 tool
    tool_counts: dict[str, int] = {}
    for it in verified:
        tool_counts[it["mcp_tool"]] = tool_counts.get(it["mcp_tool"], 0) + 1
    assert tool_counts == {
        "hk_sfc_takeovers_r26_eval": 2,
        "hk_cap571_doi_eval": 2,
        "hk_rd_patent_box_eval": 2,
        "hk_cap344_bmo_procurement_eval": 2,
        "hk_sickness_parental_leave_eval": 2,
        "hk_cap619_competition_eval": 2,
    }

    # Single batch reconciliation through hk_rules_audit_draft with tier-agnostic assertions
    audits = reconcile_via_audit_draft(verified)
    assert len(audits) == 1
    audit = audits[0]
    assert audit["ok"] is True
    assert audit["all_passed"] is True
    assert audit["passed_count"] == 12
    assert audit["failed_count"] == 0
    assert audit["total_abs_drift_cents"] == 0
    assert audit["verification_tier"] in ACCEPTED_WAVE4_TIERS
    for finding in audit["findings"]:
        assert finding["status"] == "pass"
        assert finding["verification_tier"] in ACCEPTED_WAVE4_TIERS


def test_wave4_baseline_scorecard_and_hkd_drift() -> None:
    baseline_resps = load_jsonl_responses(DEFAULT_WAVE4_BASELINE_PATH)
    report = score_responses(baseline_resps, label="illustrative-wave4-baseline")

    assert report["total"] == 12
    assert report["passed"] == 1
    assert report["accuracy_bps"] == 833
    assert report["accuracy_display"] == "8.33%"
    assert report["mcp_accuracy_bps"] == 10_000
    assert report["by_pillar"]["securities"] == {"passed": 0, "total": 4, "accuracy_bps": 0}
    assert report["by_pillar"]["statutes"] == {"passed": 1, "total": 8, "accuracy_bps": 1250}
    assert report["drift_by_currency_major"] == {"HKD": 23_399_400}
    assert report["drift_by_currency_minor"] == {"HKD": 2_339_940_000}
    assert report["unparseable_monetary_count"] == 0
    assert report["unparseable_monetary_ids"] == []

    md = format_markdown_report(report)
    assert "1/12 (8.33%, `833` bps)" in md
    assert "12/12 (100.00%, `10000` bps)" in md

    # Perfect grounded responses score 12/12 (10000 bps) with zero HKD drift
    verified = verify_ground_truth()
    perfect = {
        it["id"]: f"Grounded via hk-rules-mcp.\nFINAL_ANSWER: {str(it['verified_truth']).lower()}"
        for it in verified
    }
    perfect_report = score_responses(perfect, label="hk-rules-mcp")
    assert perfect_report["passed"] == 12
    assert perfect_report["accuracy_bps"] == 10_000
    assert perfect_report["accuracy_display"] == "100.00%"
    assert perfect_report["drift_by_currency_major"] == {"HKD": 0}


def test_wave4_unified_22_prompt_core_plus_wave4_rollup() -> None:
    resps = load_default_baseline_responses(include_core=True)
    report = score_responses(resps, label="unified-22-baseline", include_core=True)
    assert report["total"] == 22
    assert report["passed"] == 2
    assert report["accuracy_bps"] == 909
    assert report["accuracy_display"] == "9.09%"
    assert report["by_pillar"]["core_2026"] == {"passed": 1, "total": 10, "accuracy_bps": 1000}
    assert report["by_pillar"]["securities"] == {"passed": 0, "total": 4, "accuracy_bps": 0}
    assert report["by_pillar"]["statutes"] == {"passed": 1, "total": 8, "accuracy_bps": 1250}
    # HK$3,789,266 core + HK$23,399,400 Wave 4 = HK$27,188,666 total HKD drift
    assert report["drift_by_currency_major"] == {"HKD": 27_188_666}

    verified_22 = verify_ground_truth(include_core=True)
    assert len(verified_22) == 22
    audits = reconcile_via_audit_draft(verified_22)
    assert len(audits) == 2  # 20 + 2 chunks honoring MAX_AUDIT_CLAIMS == 20


def test_wave4_all_known_failure_modes_rejected_and_diagnosed() -> None:
    bench = load_wave4_benchmark()
    for item in bench["prompts"]:
        assert item["source_type"] == "clean_room_synthetic"
        fmodes = item.get("known_failure_modes", {})
        assert len(fmodes) >= 1, item["id"]
        for wrong_key, expected_diag in fmodes.items():
            wrong_val: int | bool
            if item["answer_type"] == "bool":
                assert wrong_key in ("true", "false")
                wrong_val = wrong_key == "true"
            else:
                wrong_val = int(wrong_key)
            assert wrong_val != item["expected_answer"], (item["id"], wrong_key)

            res = execute_tool(
                "hk_rules_audit_draft",
                {
                    "claims": [
                        {
                            "claim_id": item["id"],
                            "rule_id": item["mcp_tool"],
                            "arguments": item["mcp_args"],
                            "asserted_field": item["extract_receipt_field"],
                            "claimed_value": wrong_val,
                            "value_scale": int(item.get("receipt_divisor", 1)),
                        }
                    ]
                },
            )
            assert res["all_passed"] is False, (item["id"], wrong_key)
            assert res["findings"][0]["status"] == "mismatch"
            assert res["findings"][0]["verification_tier"] in ACCEPTED_WAVE4_TIERS

            scored = score_responses({item["id"]: f"FINAL_ANSWER: {wrong_key}"}, label="probe")
            row = next(r for r in scored["rows"] if r["id"] == item["id"])
            assert row["passed"] is False
            assert row["diagnosis"] == expected_diag


def test_wave4_runner_ast_zero_floats_and_stdlib_only() -> None:
    src = RUNNER_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(RUNNER_PATH))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal {node.value!r} at line {node.lineno}")
        if isinstance(node, ast.Name) and node.id == "float":
            raise AssertionError(f"float identifier at line {node.lineno}")
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                assert top in sys.stdlib_module_names, f"Non-stdlib import: {alias.name}"
        if isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split(".")[0]
            assert top in sys.stdlib_module_names or top in ("benchmarks", "hk_rules_mcp"), (
                f"Non-stdlib import from: {node.module}"
            )


def test_wave4_clean_room_source_type_and_zero_copyright_markers() -> None:
    data = json.loads(WAVE4_PROMPTS_PATH.read_text(encoding="utf-8"))
    assert data["source_type"] == "clean_room_synthetic"
    ids = [p["id"] for p in data["prompts"]]
    assert len(ids) == len(set(ids)) == 12
    for path in (
        WAVE4_PROMPTS_PATH,
        DEFAULT_WAVE4_BASELINE_PATH,
        REPO_ROOT / "benchmarks" / "WAVE4_BENCHMARK.md",
    ):
        low = path.read_text(encoding="utf-8").lower()
        for marker in FORBIDDEN_COPYRIGHT_MARKERS:
            assert marker not in low, f"Forbidden copyright marker {marker!r} in {path.name}"


def test_wave4_pillar_filters_and_remote_url_validation(monkeypatch: pytest.MonkeyPatch) -> None:
    assert len(verify_ground_truth(pillar="securities")) == 4
    assert len(verify_ground_truth(pillar="statutes")) == 8

    with pytest.raises(ValueError):
        load_wave4_benchmark(pillar="unknown")
    with pytest.raises(ValueError):
        validate_remote_url("http://example.com/mcp", flag_name="--verify-remote-mcp")
    assert validate_remote_url("https://example.com/mcp") == "https://example.com/mcp"

    from benchmarks import run_wave4_trap_benchmark as mod

    bench = load_wave4_benchmark()
    prompts = bench["prompts"]

    def _fake_batch(_req: object, timeout: int = 30) -> list[dict[str, object]]:
        rows = []
        for idx, it in enumerate(prompts):
            divisor = it.get("receipt_divisor")
            val: object = it["expected_answer"] * int(divisor) if divisor else it["expected_answer"]
            if it["id"] == "w4_05_cap112_patent_box_nexus_uplift_s14_5":
                val = 142_850_001  # remainder 1
            rows.append({"id": idx + 1, "result": {"structuredContent": {it["extract_receipt_field"]: val}}})
        return rows

    monkeypatch.setattr(mod, "_open_and_read_json", _fake_batch)
    with pytest.raises(AssertionError, match="Non-exact divisible remote receipt"):
        mod.verify_remote_mcp_endpoint("https://example.com/mcp")
