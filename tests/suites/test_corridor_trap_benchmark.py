"""Deterministic regression tests for the 20-prompt Cross-Border Corridor Trap Benchmark Suite."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from benchmarks.run_corridor_trap_benchmark import (  # noqa: E402
    DEFAULT_CORRIDOR_BASELINE_PATH,
    extract_dotted_field,
    format_markdown_report,
    load_corridor_benchmark,
    load_default_baseline_responses,
    score_responses,
    verify_ground_truth,
)
from benchmarks.run_trap_benchmark import load_jsonl_responses, validate_remote_url  # noqa: E402
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402


def test_corridor_20_prompt_ground_truth_and_lean_claim_audit_reconciliation() -> None:
    verified = verify_ground_truth(corridor="all", include_domestic=False)
    assert len(verified) == 20

    pp_items = [it for it in verified if it["corridor"] == "private_placement"]
    p2_items = [it for it in verified if it["corridor"] == "pillar2_qdmtt"]
    assert len(pp_items) == 10
    assert len(p2_items) == 10

    # Batch audit all 20 claims in one hk_rules_audit_draft call (MAX_AUDIT_CLAIMS == 20)
    claims = [
        {
            "claim_id": it["id"],
            "rule_id": it["mcp_tool"],
            "arguments": it["mcp_args"],
            "asserted_field": it["extract_receipt_field"],
            "claimed_value": it["verified_truth"],
            "value_scale": int(it.get("receipt_divisor", 1)),
        }
        for it in verified
    ]
    audit = execute_tool("hk_rules_audit_draft", {"claims": claims})
    assert audit["ok"] is True
    assert audit["all_passed"] is True
    assert audit["passed_count"] == 20
    assert audit["failed_count"] == 0
    assert audit["total_abs_drift_cents"] == 0
    assert audit["verification_tier"] == "tier3_lean4_proved"
    assert "HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff" in audit["lean_theorems"]
    assert "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents" in audit["lean_theorems"]


def test_corridor_hk_legs_preserve_tier3_theorems_and_step_down_honestly() -> None:
    bench = load_corridor_benchmark()
    by_id = {p["id"]: p for p in bench["prompts"]}

    # 1. Private placement corridor & HK leg both run at Tier 3 with Lean theorems
    pp01_receipt = execute_tool(by_id["pp_01_hk_cap571d_s5_real_estate_excluded"]["mcp_tool"],
                                by_id["pp_01_hk_cap571d_s5_real_estate_excluded"]["mcp_args"])
    assert pp01_receipt["verification_tier"] == "tier3_lean4_proved"
    assert len(pp01_receipt["lean_theorems"]) == 12
    hk_pp = extract_dotted_field(pp01_receipt, "per_jurisdiction.HK")
    assert hk_pp["verification_tier"] == "tier3_lean4_proved"
    assert len(hk_pp["lean_theorems"]) == 5

    # 2. Pillar Two corridor is Tier 3 (10 theorems) and its MNE HK leg runs at Tier 3 (5 theorems)
    p213_receipt = execute_tool(by_id["p2_13_hk_fy2026_cbcr_17pct_cliff_and_sbie"]["mcp_tool"],
                                by_id["p2_13_hk_fy2026_cbcr_17pct_cliff_and_sbie"]["mcp_args"])
    assert p213_receipt["verification_tier"] == "tier3_lean4_proved"
    assert len(p213_receipt["lean_theorems"]) == 10
    hk_p2_mne = extract_dotted_field(p213_receipt, "per_jurisdiction.HK")
    assert hk_p2_mne["verification_tier"] == "tier3_lean4_proved"
    assert len(hk_p2_mne["lean_theorems"]) == 5

    # 3. Pillar Two wholly-domestic override steps HK leg down to Tier 2 and strips lean_theorems
    p212_receipt = execute_tool(by_id["p2_12_wholly_domestic_uk_ie_vs_hk_sg_mne_only"]["mcp_tool"],
                                by_id["p2_12_wholly_domestic_uk_ie_vs_hk_sg_mne_only"]["mcp_args"])
    hk_p2_dom = extract_dotted_field(p212_receipt, "per_jurisdiction.HK")
    assert hk_p2_dom["wholly_domestic_mne_exclusion_applied"] is True
    assert hk_p2_dom["verification_tier"] == "tier2_boundary_swept"
    assert "lean_theorems" not in hk_p2_dom


def test_corridor_baseline_scorecard_and_multi_currency_drift() -> None:
    baseline_resps = load_jsonl_responses(DEFAULT_CORRIDOR_BASELINE_PATH)
    report = score_responses(baseline_resps, label="illustrative-baseline")

    assert report["total"] == 20
    assert report["passed"] == 2
    assert report["accuracy_display"] == "10.0%"
    assert report["by_corridor"]["private_placement"] == {"passed": 1, "total": 10}
    assert report["by_corridor"]["pillar2_qdmtt"] == {"passed": 1, "total": 10}
    assert report["drift_by_currency_major"] == {
        "HKD": 10_879_000,
        "SGD": 277_700,
        "USD": 300_000,
        "GBP": 35_000,
        "EUR": 100_000,
    }
    assert report["drift_by_currency_minor"] == {
        "HKD": 1_087_900_000,
        "SGD": 27_770_000,
        "USD": 30_000_000,
        "GBP": 3_500_000,
        "EUR": 10_000_000,
    }
    assert report["unparseable_monetary_count"] == 0
    assert report["unparseable_monetary_ids"] == []

    md = format_markdown_report(report)
    assert "2/20 (10.0%)" in md
    assert "20/20 (100.0%)" in md

    # Perfect grounded responses score 20/20 (100.0%) with zero currency drift
    verified = verify_ground_truth()
    perfect = {
        it["id"]: f"Grounded via hk-rules-mcp.\nFINAL_ANSWER: {str(it['verified_truth']).lower()}"
        for it in verified
    }
    perfect_report = score_responses(perfect, label="hk-rules-mcp")
    assert perfect_report["passed"] == 20
    assert perfect_report["accuracy_display"] == "100.0%"
    assert all(v == 0 for v in perfect_report["drift_by_currency_major"].values())


def test_unified_30_prompt_domestic_plus_corridor_headline_mode() -> None:
    unified_resps = load_default_baseline_responses(include_domestic=True)
    report = score_responses(unified_resps, label="unified-baseline", include_domestic=True)
    assert report["total"] == 30
    assert report["passed"] == 3
    assert report["accuracy_display"] == "10.0%"
    assert report["by_corridor"]["hk_domestic_2026"] == {"passed": 1, "total": 10}
    assert report["by_corridor"]["private_placement"] == {"passed": 1, "total": 10}
    assert report["by_corridor"]["pillar2_qdmtt"] == {"passed": 1, "total": 10}
    # HK$3,789,266 domestic + HK$10,879,000 corridor = HK$14,668,266 total HKD drift
    assert report["drift_by_currency_major"]["HKD"] == 14_668_266


def test_all_documented_known_failure_modes_rejected_and_diagnosed() -> None:
    bench = load_corridor_benchmark()
    for item in bench["prompts"]:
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

            # Confirm hk_rules_audit_draft catches every documented hallucination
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

            # Confirm runner maps raw FINAL_ANSWER to the exact documented root cause
            scored = score_responses({item["id"]: f"FINAL_ANSWER: {wrong_key}"}, label="probe")
            row = next(r for r in scored["rows"] if r["id"] == item["id"])
            assert row["passed"] is False
            assert row["diagnosis"] == expected_diag


def test_corridor_filter_and_url_security_reuse() -> None:
    pp_only = verify_ground_truth(corridor="private_placement")
    p2_only = verify_ground_truth(corridor="pillar2_qdmtt")
    assert len(pp_only) == 10
    assert len(p2_only) == 10

    with pytest.raises(ValueError):
        validate_remote_url("http://example.com/mcp", flag_name="--verify-remote-mcp")
    assert validate_remote_url("https://example.com/mcp") == "https://example.com/mcp"


def test_unparseable_monetary_answer_counted_and_reported() -> None:
    report = score_responses(
        {"p2_15_sg_fy2025_dtt_sbie_9_6_7_6_arithmetic": "Sorry, I cannot compute this."},
        label="unparseable-probe",
    )
    assert report["unparseable_monetary_count"] >= 1
    assert "p2_15_sg_fy2025_dtt_sbie_9_6_7_6_arithmetic" in report["unparseable_monetary_ids"]
    md = format_markdown_report(report)
    assert "excluded from numeric drift totals" in md


def test_verify_remote_mcp_rejects_bool_and_non_divisible_receipts(monkeypatch: pytest.MonkeyPatch) -> None:
    from benchmarks import run_corridor_trap_benchmark as mod

    bench = load_corridor_benchmark()
    prompts = bench["prompts"]

    def _fake_batch_non_div(_req: object, timeout: int = 30) -> list[dict[str, object]]:
        rows = []
        for idx, it in enumerate(prompts):
            divisor = it.get("receipt_divisor")
            val: object = it["expected_answer"] * int(divisor) if divisor else it["expected_answer"]
            if it["id"] == "p2_15_sg_fy2025_dtt_sbie_9_6_7_6_arithmetic":
                val = 329_980_001  # remainder 1
            cur: dict[str, object] = {}
            segs = it["extract_receipt_field"].split(".")
            d = cur
            for s in segs[:-1]:
                nxt: dict[str, object] = {}
                d[s] = nxt
                d = nxt
            d[segs[-1]] = val
            rows.append({"id": idx + 1, "result": {"structuredContent": cur}})
        return rows

    monkeypatch.setattr(mod, "_open_and_read_json", _fake_batch_non_div)
    with pytest.raises(AssertionError, match="Non-exact divisible remote receipt"):
        mod.verify_remote_mcp_endpoint("https://example.com/mcp")

    def _fake_batch_bool(_req: object, timeout: int = 30) -> list[dict[str, object]]:
        rows = _fake_batch_non_div(_req, timeout=timeout)
        for idx, it in enumerate(prompts):
            if it["id"] == "p2_15_sg_fy2025_dtt_sbie_9_6_7_6_arithmetic":
                rows[idx]["result"]["structuredContent"]["per_jurisdiction"]["SG"]["qdmtt_topup_tax_cents"] = True  # type: ignore[index]
        return rows

    monkeypatch.setattr(mod, "_open_and_read_json", _fake_batch_bool)
    with pytest.raises(AssertionError, match="Non-exact divisible remote receipt"):
        mod.verify_remote_mcp_endpoint("https://example.com/mcp")
