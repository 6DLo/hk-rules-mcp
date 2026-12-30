"""Shared pytest fixtures and speed hooks for `hk-rules-mcp`.

1. Routes captured text-mode `subprocess.run([hk-rules, ...])` calls through a
   persistent `hk-rules batch <nonce>` worker per `(pid, binary)` (see `_lean_batch.py`).
2. Reuses a context-entered `TestClient(app)` per `app` instance when called with no
   extra args/kwargs, clearing cookies and restoring default headers on each acquisition
   to avoid ~190 repeated ASGI lifespan startup/teardown cycles.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import fastapi.testclient
import starlette.testclient

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from tests._lean_batch import run_lean_or_passthrough, shutdown_all_workers  # noqa: E402

_ORIG_FASTAPI_TESTCLIENT = fastapi.testclient.TestClient
_ORIG_STARLETTE_TESTCLIENT = starlette.testclient.TestClient
_CLIENT_CACHE: dict[tuple[int, int], tuple[Any, Any, dict[str, str], Any, Any, Any, Any]] = {}
_PATCHED = False


class _PooledTestClientProxy:
    """Thin proxy over a context-entered TestClient that ignores `__exit__` teardown."""

    def __init__(self, inner: Any) -> None:
        object.__setattr__(self, "_inner", inner)

    def __enter__(self) -> _PooledTestClientProxy:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        return False

    def close(self) -> None:
        return None

    def __getattr__(self, name: str) -> Any:
        return getattr(object.__getattribute__(self, "_inner"), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(object.__getattribute__(self, "_inner"), name, value)


def _acquire_pooled_client(orig_cls: Any, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
    if len(args) != 1 or kwargs:
        return orig_cls(*args, **kwargs)
    app = args[0]
    key = (os.getpid(), id(app))
    entry = _CLIENT_CACHE.get(key)
    if entry is not None and entry[0] is app and not getattr(entry[1], "is_closed", False):
        client = entry[1]
        base_headers, base_url, base_auth, base_params, base_follow = entry[2:]
        client.cookies.clear()
        client.headers.clear()
        client.headers.update(base_headers)
        client.base_url = base_url
        client.auth = base_auth
        client.params = base_params
        client.follow_redirects = base_follow
        return _PooledTestClientProxy(client)

    raw_client = orig_cls(app)
    entered = raw_client.__enter__()
    base_headers = dict(entered.headers)
    _CLIENT_CACHE[key] = (
        app,
        entered,
        base_headers,
        entered.base_url,
        entered.auth,
        entered.params,
        entered.follow_redirects,
    )
    return _PooledTestClientProxy(entered)


def _cached_fastapi_testclient(*args: Any, **kwargs: Any) -> Any:
    return _acquire_pooled_client(_ORIG_FASTAPI_TESTCLIENT, args, kwargs)


def _cached_starlette_testclient(*args: Any, **kwargs: Any) -> Any:
    return _acquire_pooled_client(_ORIG_STARLETTE_TESTCLIENT, args, kwargs)


def _shutdown_clients() -> None:
    entries = list(_CLIENT_CACHE.values())
    _CLIENT_CACHE.clear()
    for entry in entries:
        client = entry[1]
        try:
            client.__exit__(None, None, None)
        except Exception:
            pass


def pytest_configure(config: Any) -> None:
    del config
    global _PATCHED
    if _PATCHED:
        return
    subprocess.run = run_lean_or_passthrough  # type: ignore[assignment]
    fastapi.testclient.TestClient = _cached_fastapi_testclient  # type: ignore[misc]
    starlette.testclient.TestClient = _cached_starlette_testclient  # type: ignore[misc]
    _PATCHED = True


def pytest_sessionfinish(session: Any, exitstatus: int) -> None:
    del session, exitstatus
    shutdown_all_workers()
    _shutdown_clients()
