"""Tests for Progressive Router, Authority Packs, Tool Annotations, Audit Draft, and Clean-Room Gate."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import __version__  # noqa: E402
from hk_rules_mcp.mcp_server import (  # noqa: E402
    COMPACT_TOOL_NAMES,
    RATE_LIMITER,
    TELEMETRY,
    TOOLS,
    VALID_PACKS,
    app,
    execute_tool,
)
from tests.test_mcp_e2e import validate_clean_room_hygiene  # noqa: E402


def test_initialize_instructions_and_read_only_annotations() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)

    init_resp = client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
    )
    assert init_resp.status_code == 200
    result = init_resp.json()["result"]
    assert result["serverInfo"] == {"name": "hk-rules-mcp", "version": __version__}
    assert isinstance(result["instructions"], str) and len(result["instructions"]) > 50
    assert "hk_rules_manifest" in result["instructions"]

    list_resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert list_resp.status_code == 200
    tools = list_resp.json()["result"]["tools"]
    assert len(tools) == len(TOOLS)
    for t in tools:
        assert t["annotations"] == {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        }


def test_compact_profile_and_authority_pack_filtering() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)

    full_resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    compact_resp = client.post("/mcp?profile=compact", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert full_resp.status_code == 200
    assert compact_resp.status_code == 200

    full_tools = full_resp.json()["result"]["tools"]
    compact_tools = compact_resp.json()["result"]["tools"]
    assert [t["name"] for t in compact_tools] == list(COMPACT_TOOL_NAMES)

    full_bytes = len(json.dumps(full_tools))
    compact_bytes = len(json.dumps(compact_tools))
    assert compact_bytes <= int(full_bytes * 0.35), (
        f"Expected >=65% tools/list payload reduction, got full={full_bytes}B vs compact={compact_bytes}B"
    )

    funds_resp = client.post("/mcp?packs=funds", json={"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert funds_resp.status_code == 200
    funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
    assert set(COMPACT_TOOL_NAMES).issubset(funds_names)
    assert {
        "hk_carried_interest_eval",
        "hk_fihv_family_office_eval",
        "hk_fund_roundtrip_eval",
        "hk_fund_2526_transition_eval",
        "hk_ufe_fund_eval",
    }.issubset(funds_names)
    assert "hk_stamp_duty_eval" not in funds_names

    bad_profile = client.post("/mcp?profile=unknown", json={"jsonrpc": "2.0", "id": 4, "method": "tools/list"})
    assert bad_profile.status_code == 400
    assert bad_profile.json()["error"]["code"] == -32602

    bad_pack = client.post("/mcp?packs=bogus", json={"jsonrpc": "2.0", "id": 5, "method": "tools/list"})
    assert bad_pack.status_code == 400
    assert bad_pack.json()["error"]["code"] == -32602


def test_stdio_profile_compact_and_packs_silent_stderr() -> None:
    req = (
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        + "\n"
    )
    proc = subprocess.run(
        [sys.executable, "-m", "hk_rules_mcp.mcp_server", "--stdio", "--profile", "compact"],
        input=req,
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        check=True,
    )
    assert proc.stderr == ""
    lines = [json.loads(line) for line in proc.stdout.strip().splitlines()]
    assert len(lines) == 2
    assert "instructions" in lines[0]["result"]
    assert [t["name"] for t in lines[1]["result"]["tools"]] == list(COMPACT_TOOL_NAMES)

    proc_funds = subprocess.run(
        [sys.executable, "-m", "hk_rules_mcp.mcp_server", "--stdio", "--packs", "funds"],
        input=json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n",
        text=True,
        capture_output=True,
        cwd=str(REPO_ROOT),
        check=True,
    )
    assert proc_funds.stderr == ""
    funds_names = {t["name"] for t in json.loads(proc_funds.stdout.strip())["result"]["tools"]}
    assert "hk_fihv_family_office_eval" in funds_names
    assert "hk_housing_eval" not in funds_names


def test_manifest_schema_inspection_and_rest_query() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)

    m_full = execute_tool("hk_rules_manifest", {})
    assert m_full["profiles"] == ["full", "compact"]
    assert m_full["compact_tools"] == list(COMPACT_TOOL_NAMES)
    assert set(m_full["packs"].keys()) == set(VALID_PACKS)
    assert "hk_carried_interest_eval" in m_full["packs"]["funds"]

    m_rule = execute_tool("hk_rules_manifest", {"rule_id": "hk_stamp_duty_eval"})
    assert m_rule["rule_schema"]["tool_name"] == "hk_stamp_duty_eval"
    assert m_rule["rule_schema"]["pack"] == "statutes"
    assert m_rule["rule_schema"]["inputSchema"]["required"] == [
        "instrument_type",
        "consideration_cents",
        "execution_date",
    ]

    m_pack = execute_tool("hk_rules_manifest", {"pack": "funds"})
    assert m_pack["filtered_pack"] == "funds"
    assert "hk_fihv_family_office_eval" in m_pack["tools"]
    assert "hk_stamp_duty_eval" not in m_pack["tools"]

    rest_ok = client.get("/v1/manifest?rule_id=hk_stamp_duty_eval")
    assert rest_ok.status_code == 200
    assert rest_ok.json()["rule_schema"]["tool_name"] == "hk_stamp_duty_eval"

    rest_bad = client.get("/v1/manifest?rule_id=hk_nonexistent_tool")
    assert rest_bad.status_code == 422


def test_hk_rules_evaluate_dispatch_and_guards() -> None:
    res = execute_tool(
        "hk_rules_evaluate",
        {
            "rule_id": "hk_stamp_duty_eval",
            "arguments": {
                "instrument_type": "residential",
                "consideration_cents": 10_500_000_000,
                "execution_date": "2026-06-15",
            },
        },
    )
    assert res["dispatched_tool"] == "hk_stamp_duty_eval"
    assert res["duty_cents"] == 575_000_000
    assert res["verification_tier"] == "tier3_lean4_proved"

    with pytest.raises(ValueError, match="Recursive dispatch"):
        execute_tool("hk_rules_evaluate", {"rule_id": "hk_rules_evaluate", "arguments": {}})

    with pytest.raises(ValueError, match="Unknown rule_id"):
        execute_tool("hk_rules_evaluate", {"rule_id": "hk_nonexistent_tool", "arguments": {}})

    with pytest.raises(ValueError, match="required="):
        execute_tool("hk_rules_evaluate", {"rule_id": "hk_stamp_duty_eval", "arguments": {}})


def test_hk_rules_compare_side_by_side_and_bounds() -> None:
    res = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {
                    "label": "pre_budget_2026",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 10_500_000_000,
                        "execution_date": "2026-02-25",
                    },
                },
                {
                    "label": "post_budget_2026",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 10_500_000_000,
                        "execution_date": "2026-06-15",
                    },
                },
            ]
        },
    )
    assert res["scenarios_compared"] == 2
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert "HKRules.Kernel.ClaimAudit.scenario_delta_and_ranking_sound" in res["lean_theorems"]
    duty_summary = res["comparison_summary"]["duty_cents"]
    assert duty_summary["min_cents"] == 446_250_000
    assert duty_summary["max_cents"] == 575_000_000
    assert duty_summary["spread_cents"] == 128_750_000
    assert duty_summary["lowest_label"] == "pre_budget_2026"
    assert duty_summary["highest_label"] == "post_budget_2026"
    assert "stale_weight_warning" in res

    # Honest lowest tier across mixed tier3 + tier2 scenarios (the deferred cross-border
    # Pillar Two corridor evaluator stays tier2_boundary_swept)
    corridor_args = {
        "fiscal_year_start_date": "2024-01-01",
        "preceding_4yr_consolidated_revenues_eur_cents": [
            90_000_000_000,
            85_000_000_000,
            72_000_000_000,
            68_000_000_000,
        ],
        "upe_jurisdiction": "UK",
        "hk": {
            "net_globe_income_hkd_cents": 10_000_000_000,
            "adjusted_covered_taxes_hkd_cents": 800_000_000,
        },
        "sg": {
            "net_globe_income_cents": 5_000_000_000,
            "adjusted_covered_taxes_cents": 400_000_000,
        },
        "uk": {
            "net_globe_income_cents": 8_000_000_000,
            "adjusted_covered_taxes_cents": 2_000_000_000,
        },
        "ie": {
            "net_globe_income_cents": 4_000_000_000,
            "adjusted_covered_taxes_cents": 500_000_000,
        },
    }
    mixed = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {
                    "label": "tier3_stamp",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 400_000_000,
                        "execution_date": "2026-06-15",
                    },
                },
                {
                    "label": "tier2_corridor",
                    "rule_id": "hk_corridor_pillar2_qdmtt_eval",
                    "arguments": corridor_args,
                },
            ]
        },
    )
    assert mixed["verification_tier"] == "tier2_boundary_swept"

    with pytest.raises(ValueError, match="2..8"):
        execute_tool(
            "hk_rules_compare",
            {
                "scenarios": [
                    {
                        "label": "only_one",
                        "rule_id": "hk_stamp_duty_eval",
                        "arguments": {
                            "instrument_type": "residential",
                            "consideration_cents": 400_000_000,
                            "execution_date": "2026-06-15",
                        },
                    }
                ]
            },
        )


def test_hk_rules_audit_draft_drift_tolerance_and_pii_safety(capsys: pytest.CaptureFixture[str]) -> None:
    TELEMETRY.reset()
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)

    sentinel_claim_id = "SECRET_CLIENT_MEMO_987654"
    payload = {
        "claims": [
            {
                "claim_id": sentinel_claim_id,
                "rule_id": "hk_stamp_duty_eval",
                "arguments": {
                    "instrument_type": "residential",
                    "consideration_cents": 10_500_000_000,
                    "execution_date": "2026-06-15",
                },
                "asserted_field": "duty_cents",
                "claimed_value": 446_250_000,  # stale pre-2026 estimate: HK$1,287,500 short
            },
            {
                "claim_id": "c2_tolerance_pass",
                "rule_id": "hk_stamp_duty_eval",
                "arguments": {
                    "instrument_type": "non_residential",
                    "consideration_cents": 11_000_000_000,
                    "execution_date": "2026-09-01",
                },
                "asserted_field": "duty_cents",
                "claimed_value": 467_500_050,
                "tolerance_cents": 100,
            },
            {
                "claim_id": "c3_bool_pass",
                "rule_id": "hk_employment_eval",
                "arguments": {
                    "weekly_records": [
                        {"week_end_date": "2026-01-24", "hours_tenths": 200},
                        {"week_end_date": "2026-01-31", "hours_tenths": 200},
                        {"week_end_date": "2026-02-07", "hours_tenths": 180},
                        {"week_end_date": "2026-02-14", "hours_tenths": 100},
                    ],
                    "prior_employment_weeks": 4,
                },
                "asserted_field": "is_continuous_contract",
                "claimed_value": True,
            },
            {
                "claim_id": "c4_missing_field",
                "rule_id": "hk_corridor_pillar2_qdmtt_eval",
                "arguments": {
                    "fiscal_year_start_date": "2024-01-01",
                    "preceding_4yr_consolidated_revenues_eur_cents": [
                        90_000_000_000,
                        85_000_000_000,
                        72_000_000_000,
                        68_000_000_000,
                    ],
                    "upe_jurisdiction": "UK",
                    "hk": {
                        "net_globe_income_hkd_cents": 10_000_000_000,
                        "adjusted_covered_taxes_hkd_cents": 800_000_000,
                    },
                    "sg": {
                        "net_globe_income_cents": 5_000_000_000,
                        "adjusted_covered_taxes_cents": 400_000_000,
                    },
                    "uk": {
                        "net_globe_income_cents": 8_000_000_000,
                        "adjusted_covered_taxes_cents": 2_000_000_000,
                    },
                    "ie": {
                        "net_globe_income_cents": 4_000_000_000,
                        "adjusted_covered_taxes_cents": 500_000_000,
                    },
                },
                "asserted_field": "nonexistent.nested_field",
                "claimed_value": "anything",
            },
        ]
    }

    resp = client.post(
        "/mcp?profile=compact",
        json={
            "jsonrpc": "2.0",
            "id": 9,
            "method": "tools/call",
            "params": {"name": "hk_rules_audit_draft", "arguments": payload},
        },
    )
    assert resp.status_code == 200
    body = resp.json()["result"]["structuredContent"]
    assert body["claims_checked"] == 4
    assert body["passed_count"] == 2
    assert body["failed_count"] == 2
    assert body["all_passed"] is False
    assert body["total_abs_drift_cents"] == 128_750_000
    assert body["verification_tier"] == "tier2_boundary_swept"
    assert body["findings"][0]["status"] == "mismatch"
    assert body["findings"][0]["drift_cents"] == 128_750_000
    assert body["findings"][1]["status"] == "pass"
    assert body["findings"][2]["status"] == "pass"
    assert body["findings"][3]["status"] == "field_not_found"

    # Reject float claimed_value & >20 claims
    with pytest.raises(ValueError, match="no floats"):
        execute_tool(
            "hk_rules_audit_draft",
            {
                "claims": [
                    {
                        "claim_id": "bad_float",
                        "rule_id": "hk_stamp_duty_eval",
                        "arguments": {
                            "instrument_type": "residential",
                            "consideration_cents": 400_000_000,
                            "execution_date": "2026-06-15",
                        },
                        "asserted_field": "duty_cents",
                        "claimed_value": 100.5,
                    }
                ]
            },
        )

    captured = capsys.readouterr()
    assert sentinel_claim_id not in captured.err
    assert "446250000" not in captured.err
    assert "anything" not in captured.err
    telem = json.dumps(TELEMETRY.summary())
    assert sentinel_claim_id not in telem
    assert "446250000" not in telem


def test_clean_room_validator_rejects_bad_artifacts(tmp_path: Path) -> None:
    facts_dir = tmp_path / "facts"
    pins_dir = facts_dir / "pins"
    pins_dir.mkdir(parents=True)

    # 1. Reject non-JSON file (.pdf)
    pdf_file = facts_dir / "hkfrs16.pdf"
    pdf_file.write_bytes(b"%PDF-1.4")
    with pytest.raises(AssertionError, match="Disallowed non-JSON"):
        validate_clean_room_hygiene(facts_dir)
    pdf_file.unlink()

    # 2. Reject >200-char prose on private_standard_body
    (pins_dir / "hkicpa.json").write_text(
        json.dumps(
            {
                "file": "facts/cap622_sch3.json",
                "upstream_url": "https://www.hkicpa.org.hk/en/standards",
                "authority_class": "private_standard_body",
                "content_kind": "clean_room_parameters",
            }
        ),
        encoding="utf-8",
    )
    (facts_dir / "cap622_sch3.json").write_text(
        json.dumps({"long_clause": "x" * 205}),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="200-char clean-room cap"):
        validate_clean_room_hygiene(facts_dir)

    # 3. Reject forbidden copyright marker
    (facts_dir / "cap622_sch3.json").write_text(
        json.dumps({"note": "Copyright IFRS Foundation text"}),
        encoding="utf-8",
    )
    with pytest.raises(AssertionError, match="Forbidden copyright marker"):
        validate_clean_room_hygiene(facts_dir)


def test_hk_rules_audit_draft_10_prompt_trap_benchmark_and_value_scale() -> None:
    """Verifies whole-HKD value_scale=100 reconciliation across all 10 trap prompts and 15 failure modes."""
    from benchmarks.run_trap_benchmark import (
        DEFAULT_BASELINE_PATH,
        load_benchmark,
        load_jsonl_responses,
        parse_llm_answer,
    )

    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    try:
        bench = load_benchmark()
        prompts = bench["prompts"]

        # 1. All 10 ground-truth answers pass (every receipt is tier3, Cap. 622 NAR1 included since #143; ClaimAudit proves value_scale=100)
        gt_claims = [
            {
                "claim_id": item["id"],
                "rule_id": item["mcp_tool"],
                "arguments": item["mcp_args"],
                "asserted_field": item["extract_receipt_field"],
                "claimed_value": item["expected_answer"],
                "value_scale": item.get("receipt_divisor", 1),
            }
            for item in prompts
        ]
        gt_res = execute_tool("hk_rules_audit_draft", {"claims": gt_claims})
        assert gt_res["all_passed"] is True
        assert gt_res["passed_count"] == 10
        assert gt_res["failed_count"] == 0
        assert gt_res["total_abs_drift_cents"] == 0
        assert gt_res["verification_tier"] == "tier3_lean4_proved"
        assert "HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff" in gt_res["lean_theorems"]
        assert "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents" in gt_res["lean_theorems"]
        # Issue #143: NAR1 calendar receipts are proved in Lean too, so every finding is tier3.
        nar1_ids = {
            item["id"]
            for item in prompts
            if item["mcp_tool"] == "hk_deadline_penalty_eval" and item["mcp_args"].get("regime") == "cap622_nar1"
        }
        assert nar1_ids
        for f in gt_res["findings"]:
            assert f["verification_tier"] == "tier3_lean4_proved", f["claim_id"]

        # 3. All-Tier-3 batch with value_scale=100 stays at tier3_lean4_proved
        t3_scale_res = execute_tool(
            "hk_rules_audit_draft",
            {
                "claims": [
                    {
                        "claim_id": "stamp_res_whole_hkd",
                        "rule_id": "hk_stamp_duty_eval",
                        "arguments": {
                            "instrument_type": "residential",
                            "consideration_cents": 460_000_000,
                            "execution_date": "2026-06-15",
                        },
                        "asserted_field": "duty_cents",
                        "claimed_value": 77_500,
                        "value_scale": 100,
                    }
                ]
            },
        )
        assert t3_scale_res["all_passed"] is True
        assert t3_scale_res["verification_tier"] == "tier3_lean4_proved"
        assert t3_scale_res["findings"][0]["value_scale"] == 100

        # 2. Stale pre-2026 LLM baseline JSONL: 1/10 pass, 9/10 caught, 378,926,600 cents (HK$3,789,266) drift
        stale_raw = load_jsonl_responses(DEFAULT_BASELINE_PATH)
        stale_claims = [
            {
                "claim_id": item["id"],
                "rule_id": item["mcp_tool"],
                "arguments": item["mcp_args"],
                "asserted_field": item["extract_receipt_field"],
                "claimed_value": parse_llm_answer(stale_raw[item["id"]], item["answer_type"]),
                "value_scale": item.get("receipt_divisor", 1),
            }
            for item in prompts
        ]
        stale_res = execute_tool("hk_rules_audit_draft", {"claims": stale_claims})
        assert stale_res["all_passed"] is False
        assert stale_res["passed_count"] == 1
        assert stale_res["failed_count"] == 9
        assert stale_res["total_abs_drift_cents"] == 378_926_600

        # 3. All 15 documented known_failure_modes rejected (0/15 pass)
        fm_claims = []
        for item in prompts:
            for raw_wrong in item.get("known_failure_modes", {}):
                wrong_val: int | bool = (
                    (raw_wrong.lower() == "true") if item["answer_type"] == "bool" else int(raw_wrong)
                )
                fm_claims.append(
                    {
                        "claim_id": f"{item['id']}_{raw_wrong}",
                        "rule_id": item["mcp_tool"],
                        "arguments": item["mcp_args"],
                        "asserted_field": item["extract_receipt_field"],
                        "claimed_value": wrong_val,
                        "value_scale": item.get("receipt_divisor", 1),
                    }
                )
        assert len(fm_claims) == 15
        fm_res = execute_tool("hk_rules_audit_draft", {"claims": fm_claims})
        assert fm_res["passed_count"] == 0
        assert fm_res["failed_count"] == 15

        # 4. Reject invalid value_scale or value_scale=100 on non-cent field
        with pytest.raises(ValueError, match="value_scale"):
            execute_tool(
                "hk_rules_audit_draft",
                {
                    "claims": [
                        {
                            "claim_id": "bad_scale",
                            "rule_id": "hk_visa_eval",
                            "arguments": {"scheme": "ttps", "annual_income_cents": 280_000_000},
                            "asserted_field": "initial_stay_months",
                            "claimed_value": 36,
                            "value_scale": 100,
                        }
                    ]
                },
            )
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_hk_rules_audit_draft_value_scale_null_default_and_422_validation() -> None:
    """Regresses null-default value_scale=None and HTTP 422 guards on invalid value_scale inputs."""
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        null_scale_payload = {
            "claims": [
                {
                    "claim_id": "null_scale_tier3",
                    "rule_id": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "residential",
                        "consideration_cents": 10_500_000_000,
                        "execution_date": "2026-06-15",
                    },
                    "asserted_field": "duty_cents",
                    "claimed_value": 575_000_000,
                    "value_scale": None,
                }
            ]
        }

        direct_res = execute_tool("hk_rules_audit_draft", null_scale_payload)
        assert direct_res["all_passed"] is True
        assert direct_res["passed_count"] == 1
        assert direct_res["verification_tier"] == "tier3_lean4_proved"
        assert "value_scale" not in direct_res["findings"][0]

        rest_ok = client.post("/v1/eval/hk_rules_audit_draft", json=null_scale_payload)
        assert rest_ok.status_code == 200
        rest_body = rest_ok.json()
        assert rest_body["all_passed"] is True
        assert rest_body["passed_count"] == 1
        assert rest_body["verification_tier"] == "tier3_lean4_proved"

        for bad_scale in (0, 10, True, "100", 100.0):
            resp = client.post(
                "/v1/eval/hk_rules_audit_draft",
                json={
                    "claims": [
                        {
                            "claim_id": f"bad_scale_{type(bad_scale).__name__}_{bad_scale}",
                            "rule_id": "hk_stamp_duty_eval",
                            "arguments": {
                                "instrument_type": "residential",
                                "consideration_cents": 10_500_000_000,
                                "execution_date": "2026-06-15",
                            },
                            "asserted_field": "duty_cents",
                            "claimed_value": 5_750_000,
                            "value_scale": bad_scale,
                        }
                    ]
                },
            )
            assert resp.status_code == 422, f"Expected 422 for value_scale={bad_scale!r}, got {resp.status_code}"

        for non_int_claimed, rule_id, rule_args, field in (
            (
                True,
                "hk_employment_eval",
                {
                    "weekly_records": [
                        {"week_end_date": "2026-01-24", "hours_tenths": 200},
                        {"week_end_date": "2026-01-31", "hours_tenths": 200},
                        {"week_end_date": "2026-02-07", "hours_tenths": 180},
                        {"week_end_date": "2026-02-14", "hours_tenths": 100},
                    ],
                    "prior_employment_weeks": 4,
                },
                "is_continuous_contract",
            ),
            (
                "575000000",
                "hk_stamp_duty_eval",
                {
                    "instrument_type": "residential",
                    "consideration_cents": 10_500_000_000,
                    "execution_date": "2026-06-15",
                },
                "duty_cents",
            ),
        ):
            resp = client.post(
                "/v1/eval/hk_rules_audit_draft",
                json={
                    "claims": [
                        {
                            "claim_id": f"bad_non_int_{type(non_int_claimed).__name__}",
                            "rule_id": rule_id,
                            "arguments": rule_args,
                            "asserted_field": field,
                            "claimed_value": non_int_claimed,
                            "value_scale": 100,
                        }
                    ]
                },
            )
            assert resp.status_code == 422
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)
