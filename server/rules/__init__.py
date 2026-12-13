"""Auto-discovery registry and zero-float helpers for modular statutory rule plugins (`server/rules/*.py`)."""

from __future__ import annotations

import datetime as dt
import importlib
import json
from pathlib import Path
from typing import Any, Callable

ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]
RULES_DIR = Path(__file__).resolve().parent
_UNSET = object()


def discover_rule_plugins(
    existing_tool_names: frozenset[str] = frozenset(),
    existing_cutoffs: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], dict[str, ToolHandler], dict[str, str]]:
    """Discover sorted `server/rules/*.py` modules exporting `TOOLS`, `HANDLERS`, and optional `STATUTORY_CUTOFFS`."""
    tools: list[dict[str, Any]] = []
    handlers: dict[str, ToolHandler] = {}
    cutoffs: dict[str, str] = {}
    seen_names: set[str] = set()
    for mod_path in sorted(RULES_DIR.glob("*.py")):
        if mod_path.name.startswith("_"):
            continue
        mod = importlib.import_module(f"server.rules.{mod_path.stem}")
        mod_tools: list[dict[str, Any]] = list(getattr(mod, "TOOLS", ()))
        mod_handlers: dict[str, ToolHandler] = dict(getattr(mod, "HANDLERS", {}))
        declared_names: set[str] = set()
        for schema in mod_tools:
            tname = schema["name"]
            if tname in existing_tool_names:
                raise RuntimeError(f"Plugin tool {tname!r} in {mod_path.name} collides with existing tool")
            if tname in seen_names:
                raise RuntimeError(f"Duplicate MCP tool {tname!r} in {mod_path.name}")
            if tname not in mod_handlers:
                raise RuntimeError(f"Tool {tname!r} in {mod_path.name} missing HANDLERS entry")
            seen_names.add(tname)
            declared_names.add(tname)
            tools.append(schema)
        for hname, fn in mod_handlers.items():
            if hname not in declared_names:
                raise RuntimeError(f"Orphan handler {hname!r} in {mod_path.name} has no matching TOOLS entry")
            if hname in handlers:
                raise RuntimeError(f"Duplicate handler {hname!r} in {mod_path.name}")
            handlers[hname] = fn
        raw_cutoffs = getattr(mod, "STATUTORY_CUTOFFS", None)
        if raw_cutoffs is not None:
            if not isinstance(raw_cutoffs, dict):
                raise RuntimeError(f"STATUTORY_CUTOFFS in {mod_path.name} must be a dict[str, str]")
            for ckey, cval in raw_cutoffs.items():
                if not isinstance(ckey, str) or not ckey or not isinstance(cval, str) or not cval:
                    raise RuntimeError(
                        f"STATUTORY_CUTOFFS entry ({ckey!r}: {cval!r}) in {mod_path.name} must map non-empty str -> str"
                    )
                if ckey in existing_cutoffs:
                    raise RuntimeError(
                        f"Statutory cutoff {ckey!r} in {mod_path.name} collides with existing cutoff"
                    )
                if ckey in cutoffs:
                    raise RuntimeError(f"Duplicate statutory cutoff {ckey!r} in {mod_path.name}")
                cutoffs[ckey] = cval
    return tools, handlers, cutoffs


def discover_rule_pack_metadata(
    valid_packs: tuple[str, ...] = ("statutes", "funds", "securities", "accounting"),
) -> dict[str, str]:
    """Return mapping of plugin tool name -> pack name from optional module `PACK` or `TOOL_PACKS`."""
    pack_map: dict[str, str] = {}
    for mod_path in sorted(RULES_DIR.glob("*.py")):
        if mod_path.name.startswith("_"):
            continue
        mod = importlib.import_module(f"server.rules.{mod_path.stem}")
        mod_tools: list[dict[str, Any]] = list(getattr(mod, "TOOLS", ()))
        raw_pack = getattr(mod, "PACK", None)
        raw_tool_packs = getattr(mod, "TOOL_PACKS", None)
        if raw_pack is not None:
            if not isinstance(raw_pack, str) or raw_pack not in valid_packs:
                raise RuntimeError(f"PACK in {mod_path.name} must be one of {valid_packs}")
        if raw_tool_packs is not None:
            if not isinstance(raw_tool_packs, dict):
                raise RuntimeError(f"TOOL_PACKS in {mod_path.name} must be a dict[str, str]")
            for t_key, p_val in raw_tool_packs.items():
                if not isinstance(t_key, str) or not isinstance(p_val, str) or p_val not in valid_packs:
                    raise RuntimeError(f"TOOL_PACKS entry ({t_key!r}: {p_val!r}) in {mod_path.name} invalid")
        for schema in mod_tools:
            tname = schema["name"]
            if isinstance(raw_tool_packs, dict) and tname in raw_tool_packs:
                pack_map[tname] = raw_tool_packs[tname]
            elif isinstance(raw_pack, str):
                pack_map[tname] = raw_pack
            else:
                pack_map[tname] = "statutes"
    return pack_map


def load_fact_json(rel_file: str) -> dict[str, Any]:
    """Load a JSON schedule from `facts/` (supporting repo checkout and bundled wheel `_data/`)."""
    from server import mcp_server

    if not isinstance(rel_file, str) or not rel_file:
        raise ValueError(f"Fact path must be a non-empty relative POSIX string (got {rel_file!r})")
    if "\\" in rel_file or rel_file.startswith("/") or Path(rel_file).is_absolute() or ".." in Path(rel_file).parts:
        raise ValueError(f"Fact path must be a relative POSIX path under facts/ without traversal: {rel_file!r}")
    prefixed = rel_file if rel_file.startswith("facts/") else f"facts/{rel_file}"
    normalized = mcp_server._validate_pin_rel_path(prefixed)
    name = normalized.split("/", 1)[1]
    if not name or name.endswith("/"):
        raise ValueError(f"Fact path must identify a file under facts/: {rel_file!r}")
    facts_root = mcp_server.FACTS_DIR.resolve()
    target = (facts_root / name).resolve()
    if not target.is_relative_to(facts_root):
        raise ValueError(f"Fact path escapes facts directory: {rel_file!r}")
    return json.loads(target.read_text(encoding="utf-8"))


def fact_pin_for(rel_file: str) -> dict[str, Any]:
    from server import mcp_server

    return mcp_server.fact_pin_for(rel_file)


def req_int(
    arguments: dict[str, Any],
    key: str,
    *,
    default: Any = _UNSET,
    min_val: int = 0,
    max_val: int | None = None,
) -> int:
    from server import mcp_server

    kw: dict[str, Any] = {"min_val": min_val}
    if default is not _UNSET:
        kw["default"] = default
    if max_val is not None:
        kw["max_val"] = max_val
    return mcp_server._req_int(arguments, key, **kw)


def req_bool(arguments: dict[str, Any], key: str, *, default: bool) -> bool:
    from server import mcp_server

    return mcp_server._req_bool(arguments, key, default=default)


def req_enum(arguments: dict[str, Any], key: str, allowed: tuple[str, ...], *, default: str | None = None) -> str:
    from server import mcp_server

    return mcp_server._req_enum(arguments, key, allowed, default=default)


def req_iso_date(raw: Any, field: str) -> dt.date:
    from server import mcp_server

    return mcp_server._req_iso_date(raw, field)
