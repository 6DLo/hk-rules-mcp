"""Regression tests for `tests/conftest.py` batch interception and `TestClient` pooling."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import fastapi.testclient
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests._lean_batch import _get_worker, _is_batch_eligible, run_lean_or_passthrough  # noqa: E402


def _proxy_cls() -> type:
    return fastapi.testclient.TestClient.__globals__["_PooledTestClientProxy"]


def _make_echo_app() -> FastAPI:
    app = FastAPI()

    @app.get("/echo")
    def echo(request: Request) -> dict[str, object]:
        return {
            "x_test_leak": request.headers.get("x-test-leak"),
            "x_custom": request.headers.get("x-custom"),
            "cookie_leak": request.cookies.get("leak"),
        }

    return app


def test_subprocess_run_is_patched_for_lean_batch() -> None:
    assert subprocess.run is run_lean_or_passthrough


def test_pooled_testclient_survives_close_and_context_exit() -> None:
    app = _make_echo_app()
    proxy_cls = _proxy_cls()

    c1 = TestClient(app)
    assert isinstance(c1, proxy_cls)
    c1.close()

    with TestClient(app) as c2:
        assert isinstance(c2, proxy_cls)
        assert c1._inner is c2._inner
        resp = c2.get("/echo")
        assert resp.status_code == 200

    c3 = TestClient(app)
    assert isinstance(c3, proxy_cls)
    assert c1._inner is c3._inner
    resp = c3.get("/echo")
    assert resp.status_code == 200
    assert resp.json() == {"x_test_leak": None, "x_custom": None, "cookie_leak": None}


def test_pooled_testclient_resets_headers_and_cookies_and_bypasses_custom_kwargs() -> None:
    app = _make_echo_app()
    proxy_cls = _proxy_cls()

    c1 = TestClient(app)
    assert isinstance(c1, proxy_cls)
    c1.headers["X-Test-Leak"] = "dirty"
    c1.cookies.set("leak", "1")
    dirty = c1.get("/echo").json()
    assert dirty["x_test_leak"] == "dirty"
    assert dirty["cookie_leak"] == "1"

    c_custom = TestClient(app, headers={"X-Custom": "1"})
    assert not isinstance(c_custom, proxy_cls)
    custom = c_custom.get("/echo").json()
    assert custom["x_custom"] == "1"
    assert custom["x_test_leak"] is None
    assert custom["cookie_leak"] is None

    c2 = TestClient(app)
    assert isinstance(c2, proxy_cls)
    assert c1._inner is c2._inner
    clean = c2.get("/echo").json()
    assert clean == {"x_test_leak": None, "x_custom": None, "cookie_leak": None}


def test_bare_hk_rules_resolves_via_which(monkeypatch: object) -> None:
    import pytest
    import tests._lean_batch as lb

    mp = monkeypatch  # type: ignore[assignment]
    fake_bin = str((REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules").resolve())
    mp.setattr(lb.shutil, "which", lambda name: fake_bin if name == "hk-rules" else None)
    worker = _get_worker(Path("hk-rules"))
    try:
        assert str(worker.binary) == fake_bin
    finally:
        lb.shutdown_all_workers()

    def _forbid_which(name: str) -> str | None:
        raise AssertionError(f"shutil.which must not run for explicit relative path {name!r}")

    mp.setattr(lb.shutil, "which", _forbid_which)
    elig_rel = _is_batch_eligible(["./hk-rules", "echo", "ok"], {"capture_output": True, "text": True})
    assert elig_rel is not None
    exe_rel, _, is_bare_rel = elig_rel
    assert is_bare_rel is False
    worker_rel = _get_worker(exe_rel, is_bare=is_bare_rel)
    try:
        assert worker_rel.binary == Path("./hk-rules").resolve()
    finally:
        lb.shutdown_all_workers()

    elig_bare = _is_batch_eligible(["hk-rules", "echo", "ok"], {"capture_output": True, "text": True})
    assert elig_bare is not None
    exe_bare, _, is_bare_bare = elig_bare
    assert is_bare_bare is True
    mp.setattr(lb.shutil, "which", lambda _name: None)
    with pytest.raises(FileNotFoundError):
        _get_worker(exe_bare, is_bare=is_bare_bare)

    captured: dict[str, object] = {}

    def _fake_orig(args: object, *_pargs: object, **_kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["args"] = args
        return subprocess.CompletedProcess(args, 0, stdout="fallback", stderr="")

    mp.setattr(lb, "ORIG_SUBPROCESS_RUN", _fake_orig)
    res = run_lean_or_passthrough(["hk-rules", "echo", "ok"], capture_output=True, text=True)
    assert captured["args"] == ["hk-rules", "echo", "ok"]
    assert res.stdout == "fallback"


def test_batch_eligibility_allows_supplementary_unicode_and_rejects_surrogates() -> None:
    assert _is_batch_eligible(["hk-rules", "echo", "😀"], {"capture_output": True, "text": True}) is not None
    assert _is_batch_eligible(["hk-rules", "echo", "\ud83d"], {"capture_output": True, "text": True}) is None
    assert _is_batch_eligible(["hk-rules", "echo", "a\x00b"], {"capture_output": True, "text": True}) is None
