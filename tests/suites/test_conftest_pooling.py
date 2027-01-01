"""Regression tests for `tests/conftest.py` batch interception and `TestClient` pooling."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests._lean_batch import run_lean_or_passthrough  # noqa: E402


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

    c1 = TestClient(app)
    c1.close()

    with TestClient(app) as c2:
        resp = c2.get("/echo")
        assert resp.status_code == 200

    c3 = TestClient(app)
    resp = c3.get("/echo")
    assert resp.status_code == 200
    assert resp.json() == {"x_test_leak": None, "x_custom": None, "cookie_leak": None}


def test_pooled_testclient_resets_headers_and_cookies_and_bypasses_custom_kwargs() -> None:
    app = _make_echo_app()

    c1 = TestClient(app)
    c1.headers["X-Test-Leak"] = "dirty"
    c1.cookies.set("leak", "1")
    dirty = c1.get("/echo").json()
    assert dirty["x_test_leak"] == "dirty"
    assert dirty["cookie_leak"] == "1"

    c_custom = TestClient(app, headers={"X-Custom": "1"})
    custom = c_custom.get("/echo").json()
    assert custom["x_custom"] == "1"
    assert custom["x_test_leak"] is None
    assert custom["cookie_leak"] is None

    c2 = TestClient(app)
    clean = c2.get("/echo").json()
    assert clean == {"x_test_leak": None, "x_custom": None, "cookie_leak": None}
