#!/usr/bin/env python3
"""Validate or stamp the live remote MCP URL into Official MCP Registry `server.json`."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SERVER_JSON_PATH = REPO_ROOT / "server.json"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"

EXPECTED_SCHEMA = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
VERSION_RE = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)


def read_pyproject_version() -> str:
    m = VERSION_RE.search(PYPROJECT_PATH.read_text(encoding="utf-8"))
    if not m:
        raise ValueError("Could not parse version from pyproject.toml")
    return m.group(1)


def validate_manifest(doc: dict) -> list[str]:
    errors: list[str] = []
    if doc.get("$schema") != EXPECTED_SCHEMA:
        errors.append(f"$schema must equal {EXPECTED_SCHEMA!r}")
    name = str(doc.get("name", ""))
    if not name.startswith("io.github.DUCKJAIII/"):
        errors.append("name must start with verified GitHub namespace 'io.github.DUCKJAIII/'")
    desc = str(doc.get("description", ""))
    if not (1 <= len(desc) <= 100):
        errors.append(f"description length must be 1..100 chars for MCP Registry (got {len(desc)})")
    expected_ver = read_pyproject_version()
    if doc.get("version") != expected_ver:
        errors.append(f"server.json version {doc.get('version')!r} != pyproject.toml {expected_ver!r}")
    remotes = doc.get("remotes")
    if not isinstance(remotes, list) or not remotes:
        errors.append("remotes must be a non-empty list")
    else:
        r0 = remotes[0]
        if r0.get("type") != "streamable-http":
            errors.append("remotes[0].type must be 'streamable-http'")
        url = str(r0.get("url", ""))
        if not (url.startswith("https://") and url.endswith("/mcp")):
            errors.append(f"remotes[0].url must be https://.../mcp (got {url!r})")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate or stamp remote URL in server.json.")
    parser.add_argument("remote_url", nargs="?", help="Optional https://.../mcp URL to stamp.")
    parser.add_argument("--check", action="store_true", help="Validate server.json without modifying.")
    args = parser.parse_args()

    doc = json.loads(SERVER_JSON_PATH.read_text(encoding="utf-8"))
    if args.remote_url and not args.check:
        url = args.remote_url.strip()
        doc["remotes"] = [{"type": "streamable-http", "url": url}]
        errs = validate_manifest(doc)
        if errs:
            for e in errs:
                print(f"FAIL: {e}", file=sys.stderr)
            return 1
        SERVER_JSON_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        print(f"Stamped {url} into {SERVER_JSON_PATH}")
        return 0

    errs = validate_manifest(doc)
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"PASS: server.json valid ({doc['name']} v{doc['version']}, desc={len(doc['description'])}/100 chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
