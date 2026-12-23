"""Verification tests for conflict-free `hk_rules_mcp/rules/*.py` and `tests/suites/test_*.py` auto-discovery."""

from __future__ import annotations

import importlib
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pytest

import hk_rules_mcp.rules as rules_pkg


@contextmanager
def _with_fake_plugins(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    modules: dict[str, str],
) -> Iterator[None]:
    fake_pkg_dir = tmp_path / "fake_rules"
    fake_pkg_dir.mkdir(exist_ok=True)
    mod_files: dict[str, Path] = {}
    for stem, source in modules.items():
        mod_file = fake_pkg_dir / f"{stem}.py"
        mod_file.write_text(source, encoding="utf-8")
        mod_files[f"hk_rules_mcp.rules.{stem}"] = mod_file

    real_import = importlib.import_module

    def _fake_import(name: str):
        mod_file = mod_files.get(name)
        if mod_file is not None:
            spec = importlib.util.spec_from_file_location(name, mod_file)
            assert spec and spec.loader
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            spec.loader.exec_module(mod)
            return mod
        return real_import(name)

    monkeypatch.setattr(rules_pkg, "RULES_DIR", fake_pkg_dir)
    monkeypatch.setattr(importlib, "import_module", _fake_import)
    try:
        yield
    finally:
        for full_name in mod_files:
            sys.modules.pop(full_name, None)


def test_rule_plugin_discovery_registers_and_dispatches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = """
STATUTORY_CUTOFFS = {"cap999_sample_cutoff": "2026-07-01"}

TOOLS = [
    {
        "name": "hk_sample_plugin_eval",
        "description": "Synthetic zero-float plugin smoke test.",
        "inputSchema": {"type": "object", "properties": {"amount_cents": {"type": "integer"}}, "required": ["amount_cents"]},
    }
]

def _handle(arguments: dict) -> dict:
    return {"ok": True, "doubled_cents": int(arguments["amount_cents"]) * 2}

HANDLERS = {"hk_sample_plugin_eval": _handle}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"sample_rule": src}):
        tools, handlers, cutoffs = rules_pkg.discover_rule_plugins()
        assert [t["name"] for t in tools] == ["hk_sample_plugin_eval"]
        assert handlers["hk_sample_plugin_eval"]({"amount_cents": 250}) == {"ok": True, "doubled_cents": 500}
        assert cutoffs == {"cap999_sample_cutoff": "2026-07-01"}


def test_rule_plugin_rejects_builtin_tool_collision(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = """
TOOLS = [{"name": "hk_stamp_duty_eval", "description": "Collides", "inputSchema": {"type": "object"}}]
HANDLERS = {"hk_stamp_duty_eval": lambda args: {"ok": True}}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"colliding_rule": src}):
        with pytest.raises(RuntimeError, match="collides with existing tool"):
            rules_pkg.discover_rule_plugins(existing_tool_names=frozenset({"hk_stamp_duty_eval"}))


def test_rule_plugin_rejects_orphan_handler(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = """
TOOLS = [{"name": "hk_declared_eval", "description": "Declared", "inputSchema": {"type": "object"}}]
HANDLERS = {
    "hk_declared_eval": lambda args: {"ok": True},
    "hk_orphan_eval": lambda args: {"ok": True},
}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"orphan_rule": src}):
        with pytest.raises(RuntimeError, match="Orphan handler"):
            rules_pkg.discover_rule_plugins()


def test_rule_plugin_cutoff_collisions_and_validation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src_builtin_collide = """
STATUTORY_CUTOFFS = {"cap117_stamp_duty_budget_2026": "2026-02-26"}
TOOLS = []
HANDLERS = {}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"cutoff_collide": src_builtin_collide}):
        with pytest.raises(RuntimeError, match="collides with existing cutoff"):
            rules_pkg.discover_rule_plugins(existing_cutoffs=frozenset({"cap117_stamp_duty_budget_2026"}))

    src_dup_a = """
STATUTORY_CUTOFFS = {"shared_plugin_cutoff": "2026-05-01"}
TOOLS = []
HANDLERS = {}
"""
    src_dup_b = """
STATUTORY_CUTOFFS = {"shared_plugin_cutoff": "2026-06-01"}
TOOLS = []
HANDLERS = {}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"dup_a": src_dup_a, "dup_b": src_dup_b}):
        with pytest.raises(RuntimeError, match="Duplicate statutory cutoff"):
            rules_pkg.discover_rule_plugins()

    src_bad_type = """
STATUTORY_CUTOFFS = {"bad_cutoff": 20260501}
TOOLS = []
HANDLERS = {}
"""
    with _with_fake_plugins(tmp_path, monkeypatch, {"bad_cutoff": src_bad_type}):
        with pytest.raises(RuntimeError, match="STATUTORY_CUTOFFS entry"):
            rules_pkg.discover_rule_plugins()


def test_load_fact_json_valid_and_rejects_path_traversal() -> None:
    hols_prefixed = rules_pkg.load_fact_json("facts/hk_public_holidays.json")
    hols_bare = rules_pkg.load_fact_json("hk_public_holidays.json")
    assert len(hols_prefixed["holidays"]) >= 50
    assert hols_prefixed == hols_bare

    for bad_path in (
        "../secrets.json",
        "facts/../secrets.json",
        "foo\\bar.json",
        "/etc/passwd",
        "facts/",
        "",
    ):
        with pytest.raises(ValueError):
            rules_pkg.load_fact_json(bad_path)


def test_rule_plugin_helpers_roundtrip() -> None:
    assert rules_pkg.req_int({"x": 4200}, "x") == 4200
    assert rules_pkg.req_bool({}, "flag", default=False) is False
    assert rules_pkg.req_enum({"mode": "a"}, "mode", ("a", "b")) == "a"
    assert rules_pkg.req_iso_date("2026-05-01", "d").isoformat() == "2026-05-01"
    pin = rules_pkg.fact_pin_for("facts/hk_public_holidays.json")
    assert pin["file"] == "facts/hk_public_holidays.json"
