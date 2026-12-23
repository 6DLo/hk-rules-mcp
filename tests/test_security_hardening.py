"""Security hardening regression tests (H1-H2, M1-M3, L1-L3)."""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

import hk_rules_mcp.mcp_server as mcp_mod  # noqa: E402
from hk_rules_mcp import rules as rules_pkg  # noqa: E402
from hk_rules_mcp.rules import cap112_fund_transition_2026, cap112_ufe_2026  # noqa: E402


def _make_temp_facts(tmp_path: Path, payload: bytes = b'{"rate_cents": 4200}\n') -> tuple[Path, str]:
    facts_tmp = tmp_path / "facts"
    facts_tmp.mkdir()
    rel_file = "facts/test_sched.json"
    (facts_tmp / "test_sched.json").write_bytes(payload)
    pin = {
        "file": rel_file,
        "upstream_url": "https://www.gov.hk/en/residents/taxes/",
        "retrieved_date": "2026-12-13",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
    }
    (facts_tmp / "lock.json").write_text(json.dumps({"pins": [pin]}), encoding="utf-8")
    return facts_tmp, rel_file


def _restore_real_lock_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ensure global caches are cleanly reset after monkeypatched FACTS_DIR tests
    monkeypatch.undo()
    mcp_mod._LOCK_CACHE = None
    mcp_mod.load_lock()


# ---------------------------------------------------------------------------
# H1 + M3: Fail-closed SHA-256 fact verification & verified caching
# ---------------------------------------------------------------------------


def test_h1_tampered_fact_rejected_and_cache_resets_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    facts_tmp, rel_file = _make_temp_facts(tmp_path)
    monkeypatch.setattr(mcp_mod, "FACTS_DIR", facts_tmp)
    monkeypatch.setattr(mcp_mod, "LOCK_PATH", facts_tmp / "lock.json")
    monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)

    try:
        # First load succeeds and caches verified data
        loaded = rules_pkg.load_fact_json(rel_file)
        assert loaded == {"rate_cents": 4200}

        # Mutate returned copy: cache isolation via deepcopy prevents cache poisoning
        loaded["rate_cents"] = 999999
        assert rules_pkg.load_fact_json(rel_file) == {"rate_cents": 4200}

        # Tamper fact file on disk and reset _LOCK_CACHE -> both load_lock and load_fact_json fail closed
        (facts_tmp / "test_sched.json").write_bytes(b'{"rate_cents": 9999}\n')
        monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
        with pytest.raises(ValueError, match="mismatch"):
            mcp_mod.load_lock()
        with pytest.raises(ValueError, match="mismatch"):
            rules_pkg.load_fact_json(rel_file)

        # Unpinned file fails closed
        (facts_tmp / "test_sched.json").write_bytes(b'{"rate_cents": 4200}\n')
        (facts_tmp / "unpinned.json").write_bytes(b'{"x": 1}\n')
        monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
        with pytest.raises(ValueError, match="not pinned"):
            rules_pkg.load_fact_json("facts/unpinned.json")
    finally:
        _restore_real_lock_cache(monkeypatch)


def test_h1_invalid_pin_metadata_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    facts_tmp, rel_file = _make_temp_facts(tmp_path)
    monkeypatch.setattr(mcp_mod, "FACTS_DIR", facts_tmp)
    monkeypatch.setattr(mcp_mod, "LOCK_PATH", facts_tmp / "lock.json")

    try:
        bad_pins = [
            {
                "file": rel_file,
                "upstream_url": "http://www.gov.hk/insecure",
                "retrieved_date": "2026-12-13",
                "sha256": "0" * 64,
                "bytes": 21,
            },
            {
                "file": rel_file,
                "upstream_url": "https://user:pass@www.gov.hk/",
                "retrieved_date": "2026-12-13",
                "sha256": "0" * 64,
                "bytes": 21,
            },
            {
                "file": rel_file,
                "upstream_url": "https://www.gov.hk/",
                "retrieved_date": "2026-12-13",
                "sha256": "not-a-sha256",
                "bytes": 21,
            },
            {
                "file": rel_file,
                "upstream_url": "https://www.gov.hk/",
                "retrieved_date": "2026-12-13",
                "sha256": "0" * 64,
                "bytes": True,
            },
        ]
        for bad_pin in bad_pins:
            (facts_tmp / "lock.json").write_text(json.dumps({"pins": [bad_pin]}), encoding="utf-8")
            monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
            with pytest.raises(ValueError):
                mcp_mod.load_lock()
    finally:
        _restore_real_lock_cache(monkeypatch)


# ---------------------------------------------------------------------------
# H2: Origin, Host, Content-Type & default 127.0.0.1 bind
# ---------------------------------------------------------------------------


def test_h2_origin_host_content_type_and_default_bind(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp_mod.RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(mcp_mod.app)
    ping_body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    rest_body = {
        "instrument_type": "stock",
        "consideration_cents": 1_000_000,
        "execution_date": "2026-03-01",
    }
    try:
        # 1. Origin rejection (403) for unlisted external & null origins
        for bad_origin in ("https://evil.example.com", "null", "javascript://x"):
            r_mcp = client.post("/mcp", headers={"Origin": bad_origin}, json=ping_body)
            assert r_mcp.status_code == 403
            assert r_mcp.json()["detail"] == "Origin not allowed."

            r_rest = client.post(
                "/v1/eval/hk_stamp_duty_eval",
                headers={"Origin": bad_origin},
                json=rest_body,
            )
            assert r_rest.status_code == 403

        # Loopback origins & requests without Origin work
        for ok_origin in ("http://localhost:3000", "http://127.0.0.1:8080", "http://[::1]:5173"):
            assert client.post("/mcp", headers={"Origin": ok_origin}, json=ping_body).status_code == 200
        assert client.post("/mcp", json=ping_body).status_code == 200

        # HK_RULES_ALLOWED_ORIGINS & HK_RULES_PUBLIC_URL allow configured origins
        monkeypatch.setenv("HK_RULES_ALLOWED_ORIGINS", "https://trusted-client.example.org")
        assert (
            client.post(
                "/mcp",
                headers={"Origin": "https://trusted-client.example.org"},
                json=ping_body,
            ).status_code
            == 200
        )
        monkeypatch.delenv("HK_RULES_ALLOWED_ORIGINS", raising=False)

        # 2. Content-Type rejection (415)
        r_ct_mcp = client.post(
            "/mcp",
            content=json.dumps(ping_body),
            headers={"Content-Type": "text/plain"},
        )
        assert r_ct_mcp.status_code == 415
        assert r_ct_mcp.json()["detail"] == "Content-Type must be application/json."

        r_ct_rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            content=json.dumps(rest_body),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        assert r_ct_rest.status_code == 415

        # Charset parameter on application/json still works
        r_ct_ok = client.post(
            "/mcp",
            content=json.dumps(ping_body),
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        assert r_ct_ok.status_code == 200

        # 3. DNS rebinding protection: external Host rejected in local mode
        r_rebind_mcp = client.post("/mcp", headers={"Host": "rebind.evil.com:8080"}, json=ping_body)
        assert r_rebind_mcp.status_code == 403
        assert r_rebind_mcp.json()["detail"] == "Host not allowed."

        r_rebind_rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            headers={"Host": "rebind.evil.com"},
            json=rest_body,
        )
        assert r_rebind_rest.status_code == 403

        # Loopback Host variants (including [::1]) succeed in local mode
        for ok_host in ("localhost:8080", "127.0.0.1:8080", "[::1]:8080", "testserver"):
            assert client.post("/mcp", headers={"Host": ok_host}, json=ping_body).status_code == 200

        # HK_RULES_ALLOWED_HOSTS enforces explicit allowlist
        monkeypatch.setenv("HK_RULES_ALLOWED_HOSTS", "api.hk-rules.example.com,[::1]")
        assert client.post("/mcp", headers={"Host": "api.hk-rules.example.com:443"}, json=ping_body).status_code == 200
        assert client.post("/mcp", headers={"Host": "localhost:8080"}, json=ping_body).status_code == 403
        monkeypatch.delenv("HK_RULES_ALLOWED_HOSTS", raising=False)

        # Cloud Run mode (HK_RULES_TRUST_XFF=1) accepts *.a.run.app Host even when HK_RULES_PUBLIC_URL is unset,
        # while still enforcing Origin checks for unlisted external browser origins
        monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
        monkeypatch.delenv("HK_RULES_PUBLIC_URL", raising=False)
        assert (
            client.post("/mcp", headers={"Host": "hk-rules-mcp-2yj6tk5jxq-df.a.run.app"}, json=ping_body).status_code
            == 200
        )
        assert (
            client.post(
                "/mcp",
                headers={"Host": "hk-rules-mcp-2yj6tk5jxq-df.a.run.app", "Origin": "https://evil.example.com"},
                json=ping_body,
            ).status_code
            == 403
        )
        monkeypatch.delenv("HK_RULES_TRUST_XFF", raising=False)
    finally:
        mcp_mod.RATE_LIMITER.configure(limit_rpm=None)


# ---------------------------------------------------------------------------
# M1: RecursionError, NaN/Infinity, body bounds & run_stdio hardening
# ---------------------------------------------------------------------------


def test_m1_deep_nesting_nan_infinity_and_stdio_bounds(monkeypatch: pytest.MonkeyPatch) -> None:
    mcp_mod.RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(mcp_mod.app)
    try:
        deep_json = ("[" * 30_000) + "1" + ("]" * 30_000)
        r_deep_mcp = client.post(
            "/mcp",
            content=deep_json,
            headers={"Content-Type": "application/json"},
        )
        assert r_deep_mcp.status_code == 400
        assert r_deep_mcp.json()["error"]["code"] == -32700

        r_deep_rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            content=deep_json,
            headers={"Content-Type": "application/json"},
        )
        assert r_deep_rest.status_code == 400

        for non_std in (
            '{"jsonrpc":"2.0","id":1,"method":"ping","x":NaN}',
            '{"jsonrpc":"2.0","id":1,"method":"ping","x":Infinity}',
            '{"jsonrpc":"2.0","id":1,"method":"ping","x":-Infinity}',
        ):
            r_nan = client.post("/mcp", content=non_std, headers={"Content-Type": "application/json"})
            assert r_nan.status_code == 400
            assert r_nan.json()["error"]["code"] == -32700

        r_nan_rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            content='{"x":NaN}',
            headers={"Content-Type": "application/json"},
        )
        assert r_nan_rest.status_code == 400

        # run_stdio survives deep nesting, NaN, huge int req_id, >64KB line, and processes following valid ping
        oversized_line = '{"jsonrpc":"2.0","id":1,"method":"ping","pad":"' + ("a" * 70_000) + '"}'
        huge_id_line = json.dumps({"jsonrpc": "2.0", "id": 10**25, "method": "ping"})
        valid_ping = json.dumps({"jsonrpc": "2.0", "id": 42, "method": "ping"})
        stdin_data = "\n".join(
            [
                deep_json,
                '{"jsonrpc":"2.0","id":1,"method":"ping","x":NaN}',
                huge_id_line,
                oversized_line,
                valid_ping,
            ]
        ) + "\n"
        fake_in = io.StringIO(stdin_data)
        fake_out = io.StringIO()
        monkeypatch.setattr(sys, "stdin", fake_in)
        monkeypatch.setattr(sys, "stdout", fake_out)
        rc = mcp_mod.run_stdio()
        assert rc == 0
        out_lines = [json.loads(line) for line in fake_out.getvalue().strip().splitlines()]
        assert len(out_lines) == 5
        assert out_lines[0]["error"]["code"] == -32700
        assert out_lines[1]["error"]["code"] == -32700
        assert out_lines[2]["error"]["code"] == -32600
        assert out_lines[3]["error"]["code"] == -32600
        assert out_lines[3]["error"]["message"] == "Request payload too large"
        assert out_lines[4] == {"jsonrpc": "2.0", "id": 42, "result": {}}
    finally:
        mcp_mod.RATE_LIMITER.configure(limit_rpm=None)


# ---------------------------------------------------------------------------
# M2 + M3: uvicorn flags, security response headers, well-known Host non-reflection
# ---------------------------------------------------------------------------


def test_m2_m3_uvicorn_flags_security_headers_and_well_known(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_uvicorn_run(app_arg: Any, **kwargs: Any) -> None:
        captured["app"] = app_arg
        captured["kwargs"] = kwargs

    import uvicorn

    monkeypatch.setattr(uvicorn, "run", fake_uvicorn_run)
    rc = mcp_mod.main(["--http"])
    assert rc == 0
    assert captured["kwargs"]["host"] == "127.0.0.1"
    assert captured["kwargs"]["access_log"] is False
    assert captured["kwargs"]["proxy_headers"] is False
    assert captured["kwargs"]["server_header"] is False

    mcp_mod.RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(mcp_mod.app)
    try:
        for resp in (
            client.get("/health"),
            client.get("/.well-known/mcp.json", headers={"Host": "attacker.example.com"}),
            client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"}),
        ):
            assert resp.headers.get("x-content-type-options") == "nosniff"
            assert resp.headers.get("x-frame-options") == "DENY"
            assert resp.headers.get("content-security-policy") == "default-src 'none'"
            assert resp.headers.get("referrer-policy") == "no-referrer"
            assert resp.headers.get("cache-control") == "no-store"

        wk = client.get("/.well-known/mcp.json", headers={"Host": "attacker.example.com"})
        assert wk.status_code == 200
        assert "attacker.example.com" not in json.dumps(wk.json())
    finally:
        mcp_mod.RATE_LIMITER.configure(limit_rpm=None)


# ---------------------------------------------------------------------------
# L1 / L2 / L3: req_id bounds, method/name bounds, KeyError separation, RPM clamp, ASCII YoA
# ---------------------------------------------------------------------------


def test_l1_l2_l3_validation_tightening(monkeypatch: pytest.MonkeyPatch) -> None:
    # L2: huge integer req_id rejected cleanly
    for bad_id in (10**19, -(10**19), True):
        resp = mcp_mod.handle_jsonrpc_message({"jsonrpc": "2.0", "id": bad_id, "method": "ping"})
        assert resp is not None
        assert resp["error"]["code"] == -32600

    # Long / non-str method and params.name rejected before echoing
    bad_method_resp = mcp_mod.handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "m" * 129})
    assert bad_method_resp is not None and bad_method_resp["error"]["code"] == -32600
    bad_name_resp = mcp_mod.handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "x" * 129, "arguments": {}}}
    )
    assert bad_name_resp is not None and bad_name_resp["error"]["code"] == -32602

    # Unknown tool returns -32602 on MCP, while internal KeyError does NOT masquerade as -32602
    unk_resp = mcp_mod.handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}}
    )
    assert unk_resp is not None and unk_resp["error"]["code"] == -32602

    def _boom_execute(_name: str, _args: dict[str, Any]) -> dict[str, Any]:
        raise KeyError("secret_internal_key")

    monkeypatch.setattr(mcp_mod, "execute_tool", _boom_execute)
    int_err_resp = mcp_mod.handle_jsonrpc_message(
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "hk_stamp_duty_eval", "arguments": {}}}
    )
    assert int_err_resp is not None
    assert "result" in int_err_resp
    assert int_err_resp["result"]["isError"] is True
    assert "secret_internal_key" not in int_err_resp["result"]["content"][0]["text"]
    monkeypatch.undo()

    # L2: HK_RULES_RATE_LIMIT_RPM safe parsing & clamping
    mcp_mod.RATE_LIMITER.configure(limit_rpm=None)
    monkeypatch.setenv("HK_RULES_RATE_LIMIT_RPM", "invalid")
    assert mcp_mod.RATE_LIMITER.current_limit_rpm() == 60
    monkeypatch.setenv("HK_RULES_RATE_LIMIT_RPM", "0")
    assert mcp_mod.RATE_LIMITER.current_limit_rpm() == 1
    monkeypatch.setenv("HK_RULES_RATE_LIMIT_RPM", "-25")
    assert mcp_mod.RATE_LIMITER.current_limit_rpm() == 1

    # L3: Non-ASCII Unicode digits rejected in YoA parsers
    with pytest.raises(ValueError):
        cap112_fund_transition_2026._parse_yoa_start_year("٢٠٢٥/٢٦")
    with pytest.raises(ValueError):
        cap112_ufe_2026._parse_yoa_year("٢٠٢٥/٢٦")
