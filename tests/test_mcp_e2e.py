"""End-to-end verification tests for hk-rules-mcp Lean proofs, fact pins, MCP server, and static Pages."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server.mcp_server import TOOLS, app, execute_tool  # noqa: E402

# Construct forbidden token regex dynamically so this test file itself stays clean
BANNED_LEAN_RE = re.compile(
    r"\b("
    + "|".join(["sor" + "ry", "sor" + "ryAx", "adm" + "it", "axi" + "om", "native_" + "decide", "Flo" + "at"])
    + r")\b"
)


def test_lean_source_hygiene_and_reachability() -> None:
    root_lean = (REPO_ROOT / "HKRules.lean").read_text(encoding="utf-8")
    lean_files = sorted((REPO_ROOT / "HKRules").rglob("*.lean"))
    assert len(lean_files) >= 8

    for lf in lean_files:
        src = lf.read_text(encoding="utf-8")
        hit = BANNED_LEAN_RE.search(src)
        assert hit is None, f"Banned unproven/float token {hit.group(0)!r} found in {lf}"
        if lf.name != "Main.lean":
            rel_mod = ".".join(lf.relative_to(REPO_ROOT).with_suffix("").parts)
            assert f"import {rel_mod}" in root_lean, f"{rel_mod} is not imported in HKRules.lean"


def test_fact_lock_sha256_integrity() -> None:
    lock = json.loads((REPO_ROOT / "facts" / "lock.json").read_text(encoding="utf-8"))
    assert len(lock["pins"]) >= 4
    for pin in lock["pins"]:
        fp = REPO_ROOT / pin["file"]
        assert fp.is_file(), f"Missing locked fact file: {pin['file']}"
        raw = fp.read_bytes()
        assert len(raw) == pin["bytes"]
        assert hashlib.sha256(raw).hexdigest() == pin["sha256"]
        assert pin["upstream_url"].startswith("https://")


def test_official_government_test_vectors() -> None:
    doc = json.loads((REPO_ROOT / "vectors" / "official_test_vectors.json").read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 16
    for vec in vectors:
        actual = execute_tool(vec["tool"], vec["input"])
        assert actual["ok"] is True
        for k, expected_val in vec["expect"].items():
            assert actual[k] == expected_val, f"Vector {vec['id']} key {k}: expected {expected_val}, got {actual.get(k)}"


def test_mcp_streamable_http_and_rest_lifecycle() -> None:
    client = TestClient(app)

    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["ok"] is True

    init_resp = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "pytest"}},
        },
    )
    assert init_resp.status_code == 200
    assert init_resp.json()["result"]["serverInfo"]["name"] == "hk-rules-mcp"

    list_resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = list_resp.json()["result"]["tools"]
    assert len(tools) == len(TOOLS) == 6

    call_resp = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "hk_stamp_duty_eval",
                "arguments": {
                    "instrument_type": "residential",
                    "consideration_cents": 10500000000,
                    "execution_date": "2026-12-13",
                },
            },
        },
    )
    assert call_resp.status_code == 200
    structured = call_resp.json()["result"]["structuredContent"]
    assert structured["duty_cents"] == 575000000
    assert "stale_weight_warning" in structured

    rest_resp = client.post(
        "/v1/eval/hk_employment_eval",
        json={
            "weekly_records": [
                {"week_end_date": "2026-02-01", "hours_tenths": 200},
                {"week_end_date": "2026-02-08", "hours_tenths": 200},
                {"week_end_date": "2026-02-15", "hours_tenths": 180},
                {"week_end_date": "2026-02-22", "hours_tenths": 100},
            ]
        },
    )
    assert rest_resp.status_code == 200
    assert rest_resp.json()["is_continuous_contract"] is True


def test_mcp_stdio_transport() -> None:
    req_lines = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "hk_rules_manifest", "arguments": {}},
                }
            ),
        ]
    ) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "server.mcp_server", "--stdio"],
        cwd=str(REPO_ROOT),
        input=req_lines,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
    assert len(lines) == 2
    assert lines[0]["id"] == 1
    manifest = lines[1]["result"]["structuredContent"]
    assert manifest["gazetted_holidays_loaded"] >= 50



def test_python_engine_zero_float_and_tier2_boundary_sweep() -> None:
    import ast
    from server import engine

    tree = ast.parse((REPO_ROOT / "server" / "engine.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal {node.value} banned in server/engine.py")
        if isinstance(node, ast.Name) and node.id == "float":
            raise AssertionError("float() cast banned in server/engine.py")

    # Tier-2 automated cliff/monotonicity sweep across all 12 post-2026 Cap. 117 thresholds
    thresholds = [
        engine.B_4M, engine.B_4_32378M, engine.B_4_5M, engine.B_4_93548M,
        engine.B_6M, engine.B_6_64286M, engine.B_9M, engine.B_10_08M,
        engine.B_20M, engine.B_21_73912M, engine.B_100M, engine.B_109_57447M,
    ]
    for b in thresholds:
        for delta in (-100, -1, 0, 1, 100):
            p = b + delta
            d_cur = engine.eval_scale2_post2026(p)
            d_next = engine.eval_scale2_post2026(p + 1)
            assert d_cur % 100 == 0
            assert d_cur <= d_next, f"Monotonicity cliff at {p} -> {p + 1}"
            assert engine.eval_scale3_post2026(p) <= d_cur
