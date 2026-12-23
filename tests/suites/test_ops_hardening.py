"""Regression tests for Track 2 ops, holiday-sync, benchmark, registry, and packaging hardening."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from benchmarks import run_trap_benchmark as bench_mod  # noqa: E402
from scripts import stamp_registry_url as stamp_mod  # noqa: E402
from scripts import sync_1823_holidays as sync_mod  # noqa: E402


def test_benchmark_validate_remote_url_and_redirect_and_size_caps() -> None:
    assert bench_mod.validate_remote_url("https://example.com/mcp") == "https://example.com/mcp"
    assert bench_mod.validate_remote_url("http://127.0.0.1:8080/mcp") == "http://127.0.0.1:8080/mcp"
    assert bench_mod.validate_remote_url("http://localhost:8080/v1") == "http://localhost:8080/v1"

    for bad in (
        "",
        "https://example.com/mcp with-space",
        "file:///etc/passwd",
        "http://example.com/mcp",
        "https://user:pass@example.com/mcp",
        "https:///mcp",
    ):
        with pytest.raises(ValueError):
            bench_mod.validate_remote_url(bad, flag_name="--verify-remote-mcp")

    handler = bench_mod._SameOriginRedirectHandler()
    req = urllib.request.Request("https://example.com:8443/mcp")
    for target in (
        "http://example.com:8443/mcp",
        "https://evil.example/mcp",
        "https://example.com:9443/mcp",
        "https://user:pw@example.com:8443/mcp",
    ):
        with pytest.raises(urllib.error.HTTPError):
            handler.redirect_request(req, None, 302, "Found", {}, target)

    class _OversizedResponse:
        def __enter__(self) -> "_OversizedResponse":
            return self

        def __exit__(self, *args: Any) -> bool:
            return False

        def read(self, n: int = -1) -> bytes:
            return b"x" * (bench_mod.MAX_RESPONSE_BYTES + 1)

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 20) -> _OversizedResponse:
            return _OversizedResponse()

    orig_build_opener = urllib.request.build_opener
    urllib.request.build_opener = lambda *a, **kw: _FakeOpener()
    try:
        with pytest.raises(ValueError, match="byte limit"):
            bench_mod._open_and_read_json(req, timeout=5)
    finally:
        urllib.request.build_opener = orig_build_opener


def test_sync_1823_holidays_url_size_event_and_summary_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    sync_mod._validate_upstream_url(sync_mod.UPSTREAM_URL)
    for bad in (
        "http://www.1823.gov.hk/common/ical/en.json",
        "https://evil.example/common/ical/en.json",
        "https://user@www.1823.gov.hk/common/ical/en.json",
    ):
        with pytest.raises(ValueError):
            sync_mod._validate_upstream_url(bad)

    long_summary_feed = json.dumps(
        {"vcalendar": [{"vevent": [{"dtstart": ["20260101"], "summary": "X" * (sync_mod.MAX_SUMMARY_LEN + 1)}]}]}
    ).encode("utf-8")
    with pytest.raises(ValueError, match="summary exceeds"):
        sync_mod.parse_1823_feed(long_summary_feed)

    bad_delim_feed = json.dumps(
        {"vcalendar": [{"vevent": [{"dtstart": ["20260101"], "summary": "<script>alert(1)</script>"}]}]}
    ).encode("utf-8")
    with pytest.raises(ValueError, match="disallowed delimiters"):
        sync_mod.parse_1823_feed(bad_delim_feed)

    too_many_events = {
        "vcalendar": [
            {
                "vevent": [
                    {"dtstart": [f"{2020 + (i // 300):04d}{1 + ((i % 280) // 28):02d}{1 + (i % 28):02d}"], "summary": f"Holiday {i}"}
                    for i in range(sync_mod.MAX_HOLIDAY_EVENTS + 1)
                ]
            }
        ]
    }
    with pytest.raises(ValueError, match="unique holiday dates exceed"):
        sync_mod.parse_1823_feed(json.dumps(too_many_events).encode("utf-8"))

    class _Oversized1823Resp:
        status = 200

        def __enter__(self) -> "_Oversized1823Resp":
            return self

        def __exit__(self, *args: Any) -> bool:
            return False

        def read(self, n: int = -1) -> bytes:
            return b"{" * (sync_mod.MAX_UPSTREAM_BYTES + 1)

    class _FakeOpener:
        def open(self, req: Any, timeout: int = 20) -> _Oversized1823Resp:
            return _Oversized1823Resp()

    monkeypatch.setattr(urllib.request, "build_opener", lambda *a, **kw: _FakeOpener())
    with pytest.raises(ValueError, match="exceeded"):
        sync_mod._fetch_upstream_bytes(sync_mod.UPSTREAM_URL, timeout=5)


def test_stamp_registry_url_validation() -> None:
    assert stamp_mod._validate_remote_url("https://hk-rules.example.com/mcp") is None
    for bad in (
        "",
        "http://hk-rules.example.com/mcp",
        "https://hk-rules.example.com/mcp extra",
        "https://user:pw@hk-rules.example.com/mcp",
        "https://hk-rules.example.com/other",
        "https:///mcp",
    ):
        assert stamp_mod._validate_remote_url(bad) is not None


def test_setup_rejects_symlinked_packaging_inputs(tmp_path: Path) -> None:
    staging = tmp_path / "pkg_staging"
    staging.mkdir()
    for fname in ("setup.py", "pyproject.toml", "README.md", "LICENSE", "MANIFEST.in", "server.json", "roadmap.json"):
        shutil.copy2(REPO_ROOT / fname, staging / fname)
    shutil.copytree(REPO_ROOT / "hk_rules_mcp", staging / "hk_rules_mcp", ignore=shutil.ignore_patterns("__pycache__", "_data"))
    real_facts = staging / "real_facts"
    shutil.copytree(REPO_ROOT / "facts", real_facts)

    try:
        os.symlink(real_facts, staging / "facts", target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink creation unavailable in this environment: {exc}")

    proc = subprocess.run(
        [sys.executable, "setup.py", "build", "--build-base", str(tmp_path / "build")],
        cwd=str(staging),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0
    assert "Refusing symlinked facts directory" in proc.stderr

    (staging / "facts").unlink()
    shutil.copytree(real_facts, staging / "facts")
    real_manifest = staging / "real_server.json"
    (staging / "server.json").rename(real_manifest)
    os.symlink(real_manifest, staging / "server.json")

    proc_manifest = subprocess.run(
        [sys.executable, "setup.py", "build", "--build-base", str(tmp_path / "build2")],
        cwd=str(staging),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc_manifest.returncode != 0
    assert "Refusing symlinked server.json" in proc_manifest.stderr

    (staging / "server.json").unlink()
    real_manifest.rename(staging / "server.json")
    real_roadmap = staging / "real_roadmap.json"
    (staging / "roadmap.json").rename(real_roadmap)
    os.symlink(real_roadmap, staging / "roadmap.json")

    proc_roadmap = subprocess.run(
        [sys.executable, "setup.py", "build", "--build-base", str(tmp_path / "build3")],
        cwd=str(staging),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc_roadmap.returncode != 0
    assert "Refusing symlinked roadmap.json" in proc_roadmap.stderr
