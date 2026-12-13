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

from server import __version__  # noqa: E402
from server.mcp_server import (  # noqa: E402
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
        [sys.executable, "-m", "server.mcp_server", "--stdio", "--profile", "compact"],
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
        [sys.executable, "-m", "server.mcp_server", "--stdio", "--packs", "funds"],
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
    duty_summary = res["comparison_summary"]["duty_cents"]
    assert duty_summary["min_cents"] == 446_250_000
    assert duty_summary["max_cents"] == 575_000_000
    assert duty_summary["spread_cents"] == 128_750_000
    assert duty_summary["lowest_label"] == "pre_budget_2026"
    assert duty_summary["highest_label"] == "post_budget_2026"
    assert "stale_weight_warning" in res

    # Honest lowest tier across mixed tier3 + tier2 scenarios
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
                    "label": "tier2_rates",
                    "rule_id": "hk_property_rates_eval",
                    "arguments": {
                        "tenement_type": "domestic",
                        "annual_rateable_value_cents": 60_000_000,
                        "quarter_start_date": "2026-04-01",
                    },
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
                        {"week_end_date": "2026-01-25", "hours_tenths": 200},
                        {"week_end_date": "2026-02-01", "hours_tenths": 200},
                        {"week_end_date": "2026-02-08", "hours_tenths": 180},
                        {"week_end_date": "2026-02-15", "hours_tenths": 100},
                    ],
                    "prior_employment_weeks": 4,
                },
                "asserted_field": "is_continuous_contract",
                "claimed_value": True,
            },
            {
                "claim_id": "c4_missing_field",
                "rule_id": "hk_property_rates_eval",
                "arguments": {
                    "tenement_type": "domestic",
                    "annual_rateable_value_cents": 60_000_000,
                    "quarter_start_date": "2026-04-01",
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
