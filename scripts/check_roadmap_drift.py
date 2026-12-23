#!/usr/bin/env python3
"""CI guard preventing drift between roadmap.json chapter statuses and live MCP tools.

Verifies:
1. No non-live (`unclaimed`, `open`, `in_review`) module in `roadmap.json` references
   an already-registered live MCP tool (`KNOWN_TOOL_NAMES`) via `mcp_tool` or
   `candidate_slugs`, or corresponds to a registered `hk_rules_mcp/rules/<id>.py` plugin.
2. Every live `status == "live"` module with an `mcp_tool` resolves to `KNOWN_TOOL_NAMES`,
   and `stages.lean4 == "done"` modules carry `"Tier 3"` in `tier` with empty `needs_roles`.
3. Every domain plugin tool registered under `hk_rules_mcp/rules/*.py` is represented by at
   least one `status == "live"` module in `roadmap.json`.
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES  # noqa: E402


def discover_plugin_tools(rules_dir: Path | None = None) -> dict[str, set[str]]:
    target_dir = rules_dir if rules_dir is not None else (REPO_ROOT / "hk_rules_mcp" / "rules")
    by_stem: dict[str, set[str]] = {}
    if not target_dir.is_dir():
        return by_stem
    for py_file in sorted(target_dir.glob("*.py")):
        if py_file.name.startswith("_"):
            continue
        mod = importlib.import_module(f"hk_rules_mcp.rules.{py_file.stem}")
        handlers = getattr(mod, "HANDLERS", {})
        if isinstance(handlers, dict) and handlers:
            by_stem[py_file.stem] = {str(k) for k in handlers.keys()}
    return by_stem


def find_roadmap_drift(
    roadmap_doc: dict[str, Any],
    known_tool_names: frozenset[str] | set[str] = KNOWN_TOOL_NAMES,
    plugin_tools_by_stem: dict[str, set[str]] | None = None,
) -> list[str]:
    errors: list[str] = []
    modules = roadmap_doc.get("modules")
    if not isinstance(modules, list):
        return ["roadmap.json missing 'modules' list."]

    plugins = plugin_tools_by_stem if plugin_tools_by_stem is not None else discover_plugin_tools()
    known = set(known_tool_names)
    live_roadmap_tools: set[str] = set()
    seen_ids: set[str] = set()

    for mod in modules:
        if not isinstance(mod, dict) or not isinstance(mod.get("id"), str):
            errors.append(f"Invalid roadmap module entry: {mod!r}")
            continue
        mod_id = mod["id"]
        if mod_id in seen_ids:
            errors.append(f"Duplicate module id {mod_id!r} in roadmap.json.")
        seen_ids.add(mod_id)

        status = str(mod.get("status") or "")
        mcp_tool = mod.get("mcp_tool")
        raw_candidates = mod.get("candidate_slugs") or []
        candidates = [str(s) for s in raw_candidates if isinstance(s, str)]

        if status != "live":
            if isinstance(mcp_tool, str) and mcp_tool in known:
                errors.append(
                    f"Non-live roadmap module {mod_id!r} (status={status!r}) references live registered tool {mcp_tool!r} in mcp_tool."
                )
            colliding = sorted(set(candidates) & known)
            if colliding:
                errors.append(
                    f"Non-live roadmap module {mod_id!r} (status={status!r}) has candidate_slugs colliding with KNOWN_TOOL_NAMES: {colliding}."
                )
            if mod_id in plugins:
                errors.append(
                    f"Non-live roadmap module {mod_id!r} (status={status!r}) already has a live registered plugin hk_rules_mcp/rules/{mod_id}.py ({sorted(plugins[mod_id])})."
                )
        else:
            if isinstance(mcp_tool, str) and mcp_tool:
                if mcp_tool not in known:
                    errors.append(
                        f"Live roadmap module {mod_id!r} declares unknown mcp_tool {mcp_tool!r} not in KNOWN_TOOL_NAMES."
                    )
                else:
                    live_roadmap_tools.add(mcp_tool)
            colliding_live = sorted(set(candidates) & known)
            if colliding_live:
                errors.append(
                    f"Live roadmap module {mod_id!r} lists registered KNOWN_TOOL_NAMES inside candidate_slugs: {colliding_live}."
                )
            stages = mod.get("stages") if isinstance(mod.get("stages"), dict) else {}
            if stages.get("lean4") == "done":
                tier = str(mod.get("tier") or "")
                if "Tier 3" not in tier:
                    errors.append(
                        f"Live module {mod_id!r} has stages.lean4 == 'done' but tier is {tier!r} (expected 'Tier 3 · Lean 4')."
                    )
                if mod.get("needs_roles"):
                    errors.append(
                        f"Live Tier 3 module {mod_id!r} has stages.lean4 == 'done' but non-empty needs_roles={mod.get('needs_roles')!r}."
                    )

    for stem, tool_names in sorted(plugins.items()):
        unmapped = sorted(tool_names - live_roadmap_tools)
        if unmapped:
            errors.append(
                f"Live plugin hk_rules_mcp/rules/{stem}.py registers {unmapped} without a matching status='live' mcp_tool entry in roadmap.json."
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify zero drift between roadmap.json and live KNOWN_TOOL_NAMES.")
    parser.add_argument(
        "--roadmap",
        default=str(REPO_ROOT / "roadmap.json"),
        help="Path to roadmap.json (default: repo root roadmap.json).",
    )
    args = parser.parse_args(argv)

    roadmap_path = Path(args.roadmap)
    roadmap_doc = json.loads(roadmap_path.read_text(encoding="utf-8"))
    errors = find_roadmap_drift(roadmap_doc)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1

    live_count = sum(1 for m in roadmap_doc.get("modules", []) if isinstance(m, dict) and m.get("status") == "live")
    unclaimed_count = sum(
        1 for m in roadmap_doc.get("modules", []) if isinstance(m, dict) and m.get("status") == "unclaimed"
    )
    print(
        f"PASS: roadmap.json aligned with KNOWN_TOOL_NAMES ({live_count} live, {unclaimed_count} unclaimed, 0 drift)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
