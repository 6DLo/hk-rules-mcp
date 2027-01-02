#!/usr/bin/env python3
"""Synchronize live tool/fact/vector/theorem counts and tool-table coverage in README.md and AGENTS.md.

Usage:
  python3 scripts/sync_doc_counts.py [--check] [--github-output PATH]

Exit codes:
  0  Clean (or updated successfully in apply mode).
  1  Drift detected in --check mode (stale counts, missing/extra/duplicate table tools).
  2  Structural/anchor error (missing or ambiguous doc pattern, mixed-checkout import,
     duplicate or malformed fact pin, bad vector/roadmap JSON).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import importlib.util
import json
from pathlib import Path
import re
import sys
from typing import Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
MCP_NAME_MARKER = "<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->"

AGENTS_SUMMARY_RE = re.compile(
    r"(`)(\d+)(` live MCP tools: `)(\d+)(` core in `hk_rules_mcp/mcp_server\.py` \+ `)"
    r"(\d+)(` auto-discovered plugin tools across `)(\d+)(` modules in `hk_rules_mcp/rules/\*\.py`)"
)
README_INTRO_RE = re.compile(
    r"(\*\*)(\d+)( deterministic calculators and verification tools\*\*)"
)
README_COMPACT_RE = re.compile(
    r"(exposes )(\d+)( low-token routing and verification tools \([^\n]+\) that dispatch all )"
    r"(\d+)( rule calculators and index tools on demand\.[^\n]+to expose all \*\*)(\d+)( tools\*\* directly)"
)
README_HEADING_RE = re.compile(
    r"(## What's Covered \()(\d+)( Live MCP Tools Across )(\d+)( Domain Packs\))"
)
README_FACTS_RE = re.compile(
    r"(\*\*Clean-Room Locked Parameters \(`facts/`\)\*\*: `)(\d+)"
    r"(` `SHA-256`-pinned official & clean-room schedules)"
)
README_VECTORS_RE = re.compile(
    r"(auto-discovered `hk_rules_mcp/rules/\*\.py` plugins \(`)([\d,]+)(` official & clean-room test vectors\))"
)
README_THEOREMS_RE = re.compile(
    r"(zero unproven axioms \(`)([\d,]+)(` theorems auto-discovered via Lake globs)"
)
_TOOL_TOKEN_RE = re.compile(r"`(hk_[A-Za-z0-9_]+)`")
_NEXT_H2_RE = re.compile(r"^##\s+", re.MULTILINE)
_TABLE_SEP_CELL_RE = re.compile(r"^\s*:?-{3,}:?\s*$")
_LEADING_COMMENTS_RE = re.compile(r"^(?:<!--.*?-->\s*)+")
_TRAILING_PACK_MARKER_RE = re.compile(r"(\s*<!--\s*tool-pack:[a-z0-9_-]+\s*-->)$")
_UNESCAPED_PIPE_RE = re.compile(r"(?<!\\)\|")

# Deterministic fallback row prefixes (after stripping leading `|` and HTML comments)
# for all 10 rows of README.md's "What's Covered" table.
# An explicit `<!-- tool-pack:<bucket> -->` marker anywhere in a row takes precedence.
PACK_ROW_PREFIXES: dict[str, str] = {
    "meta": "**Progressive Router & Draft Auditor",
    "tax": "**Salaries, Profits, Property Tax,",
    "funds": "**2026 Fund,",
    "property": "**Property, Stamp Duty,",
    "employment": "**Employment, Leave,",
    "statutes": "**Corporate Deadlines,",
    "immigration": "**Visas, New CIES,",
    "securities": "**Securities,",
    "accounting": "**Accounting, Insolvency,",
    "corridor": "**Cross-Border Corridors**",
}


@dataclass(frozen=True)
class DocCounts:
    total_tools: int
    meta_tools: int
    domain_tools: int
    core_tools: int
    plugin_tools: int
    plugin_modules: int
    domain_packs: int
    fact_schedules: int
    total_vectors: int
    lean_theorems: int
    live_tools: tuple[str, ...]
    meta_tool_names: frozenset[str]
    tool_packs: dict[str, str]
    tool_pillars: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class SyncResult:
    changed: bool
    files_changed: tuple[str, ...]
    updates: tuple[str, ...]
    missing_tools_added: tuple[str, ...]
    extra_tools_removed: tuple[str, ...]
    duplicate_tools_removed: tuple[str, ...]
    counts: DocCounts


def _load_lean_audit(repo_root: Path):
    audit_path = repo_root / "scripts" / "lean_audit.py"
    if not audit_path.is_file():
        raise ValueError(f"Missing lean_audit script: {audit_path}")
    mod_name = "sync_doc_counts_lean_audit"
    spec = importlib.util.spec_from_file_location(mod_name, audit_path)
    if spec is None or spec.loader is None:
        raise ValueError(f"Could not load module spec for {audit_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _count_fact_schedules(repo_root: Path) -> int:
    lock_path = repo_root / "facts" / "lock.json"
    if not lock_path.is_file():
        raise ValueError(f"Missing fact lock file: {lock_path}")
    lock_doc = json.loads(lock_path.read_text(encoding="utf-8"))
    if not isinstance(lock_doc, dict) or not isinstance(lock_doc.get("pins"), list):
        raise ValueError("facts/lock.json must contain a 'pins' list")

    seen: set[str] = set()

    def _register(entry: object, source_label: str) -> None:
        if not isinstance(entry, dict):
            raise ValueError(f"Pin entry in {source_label} must be a JSON object")
        rel_file = entry.get("file")
        if not isinstance(rel_file, str) or not rel_file:
            raise ValueError(f"Invalid pin entry 'file' in {source_label}: {entry!r}")
        if rel_file in seen:
            raise ValueError(f"Duplicate fact pin entry for {rel_file!r} in {source_label}")
        seen.add(rel_file)

    for pin in lock_doc["pins"]:
        _register(pin, "facts/lock.json")

    pins_dir = repo_root / "facts" / "pins"
    if pins_dir.is_dir():
        for pin_path in sorted(pins_dir.glob("*.json")):
            source_label = f"facts/pins/{pin_path.name}"
            frag = json.loads(pin_path.read_text(encoding="utf-8"))
            if isinstance(frag, list):
                entries = frag
            elif isinstance(frag, dict) and "pins" in frag:
                raw_pins = frag["pins"]
                if not isinstance(raw_pins, list):
                    raise ValueError(f"'pins' in {source_label} must be a list")
                entries = raw_pins
            elif isinstance(frag, dict):
                entries = [frag]
            else:
                raise ValueError(f"Unsupported pin fragment structure in {source_label}")
            for entry in entries:
                _register(entry, source_label)
    return len(seen)


def _count_total_vectors(repo_root: Path) -> int:
    vector_files = [repo_root / "vectors" / "official_test_vectors.json"]
    suites_dir = repo_root / "vectors" / "suites"
    if suites_dir.is_dir():
        vector_files.extend(sorted(suites_dir.glob("*.json")))
    total = 0
    for vpath in vector_files:
        if not vpath.is_file():
            raise ValueError(f"Missing vector file: {vpath}")
        doc = json.loads(vpath.read_text(encoding="utf-8"))
        if not isinstance(doc, dict) or not isinstance(doc.get("vectors"), list):
            raise ValueError(f"Vector file {vpath.name} must contain a 'vectors' list")
        total += len(doc["vectors"])
    return total


def _load_tool_pillars(repo_root: Path) -> dict[str, str]:
    roadmap_path = repo_root / "roadmap.json"
    if not roadmap_path.is_file():
        return {}
    doc = json.loads(roadmap_path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or not isinstance(doc.get("modules"), list):
        raise ValueError("roadmap.json must contain a 'modules' list")
    by_tool: dict[str, set[str]] = {}
    for mod in doc["modules"]:
        if not isinstance(mod, dict):
            continue
        if mod.get("status") != "live":
            continue
        mcp_tool = mod.get("mcp_tool")
        pillar = mod.get("pillar")
        if isinstance(mcp_tool, str) and mcp_tool and isinstance(pillar, str) and pillar:
            by_tool.setdefault(mcp_tool, set()).add(pillar)
    return {tool: min(pillars) for tool, pillars in sorted(by_tool.items())}


def compute_live_counts(repo_root: Path = REPO_ROOT) -> DocCounts:
    resolved_root = repo_root.resolve()
    repo_root_str = str(resolved_root)
    if "hk_rules_mcp.mcp_server" not in sys.modules:
        if repo_root_str in sys.path:
            sys.path.remove(repo_root_str)
        sys.path.insert(0, repo_root_str)
    from hk_rules_mcp import mcp_server

    mcp_file = Path(mcp_server.__file__).resolve()
    if not mcp_file.is_relative_to(resolved_root):
        raise ValueError(
            f"Refusing mixed-checkout import: loaded {mcp_file} which is outside --repo-root {resolved_root}"
        )

    total_tools = len(mcp_server.TOOLS)
    meta_names = frozenset(mcp_server.META_TOOL_NAMES)
    meta_tools = len(meta_names)
    domain_tools = len(mcp_server.DOMAIN_TOOL_NAMES)
    core_tools = len(mcp_server._BUILTIN_TOOL_NAMES)
    plugin_tools = len(mcp_server._PLUGIN_TOOLS)
    domain_packs = len(mcp_server.VALID_PACKS)

    if total_tools != meta_tools + domain_tools:
        raise ValueError(f"Tool count mismatch: total={total_tools} != meta={meta_tools} + domain={domain_tools}")
    if total_tools != core_tools + plugin_tools:
        raise ValueError(f"Tool count mismatch: total={total_tools} != core={core_tools} + plugin={plugin_tools}")

    rules_dir = resolved_root / "hk_rules_mcp" / "rules"
    plugin_modules = sum(1 for p in rules_dir.glob("*.py") if not p.name.startswith("_"))

    fact_schedules = _count_fact_schedules(resolved_root)
    total_vectors = _count_total_vectors(resolved_root)
    tool_pillars = _load_tool_pillars(resolved_root)

    lean_audit = _load_lean_audit(resolved_root)
    lean_theorems = len(lean_audit.public_theorems(root=resolved_root))

    live_tools = tuple(t["name"] for t in mcp_server.TOOLS)
    tool_packs = dict(mcp_server._TOOL_PACK_MAP)
    missing_pack_entries = set(live_tools) - set(tool_packs)
    if missing_pack_entries:
        raise ValueError(f"Missing pack mapping for live tools: {sorted(missing_pack_entries)}")

    return DocCounts(
        total_tools=total_tools,
        meta_tools=meta_tools,
        domain_tools=domain_tools,
        core_tools=core_tools,
        plugin_tools=plugin_tools,
        plugin_modules=plugin_modules,
        domain_packs=domain_packs,
        fact_schedules=fact_schedules,
        total_vectors=total_vectors,
        lean_theorems=lean_theorems,
        live_tools=live_tools,
        meta_tool_names=meta_names,
        tool_packs=tool_packs,
        tool_pillars=tool_pillars,
    )


def _replace_exactly_once(
    text: str,
    pattern: re.Pattern[str],
    repl: Callable[[re.Match[str]], tuple[str, str | None]],
    label: str,
    updates: list[str],
) -> str:
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly 1 match for {label}, found {len(matches)}")
    match = matches[0]
    replacement, note = repl(match)
    if replacement == match.group(0):
        return text
    if note:
        updates.append(f"{label}: {note}")
    return text[: match.start()] + replacement + text[match.end() :]


def sync_agents_md(text: str, counts: DocCounts) -> tuple[str, list[str]]:
    updates: list[str] = []

    def _repl(m: re.Match[str]) -> tuple[str, str | None]:
        old = (m.group(2), m.group(4), m.group(6), m.group(8))
        new = (
            str(counts.total_tools),
            str(counts.core_tools),
            str(counts.plugin_tools),
            str(counts.plugin_modules),
        )
        out = (
            f"{m.group(1)}{new[0]}{m.group(3)}{new[1]}{m.group(5)}"
            f"{new[2]}{m.group(7)}{new[3]}{m.group(9)}"
        )
        note = (
            f"tools {old[0]}->{new[0]}, core {old[1]}->{new[1]}, "
            f"plugins {old[2]}->{new[2]}, modules {old[3]}->{new[3]}"
            if old != new
            else None
        )
        return out, note

    updated = _replace_exactly_once(text, AGENTS_SUMMARY_RE, _repl, "AGENTS.md summary line", updates)
    return updated, updates


def _target_bucket_for_tool(tool_name: str, counts: DocCounts) -> str:
    pack = counts.tool_packs.get(tool_name, "statutes")
    pillar = counts.tool_pillars.get(tool_name, "")
    if tool_name in counts.meta_tool_names or pack == "meta":
        return "meta"
    if tool_name.startswith("hk_corridor_"):
        return "corridor"
    if pack == "funds":
        return "funds"
    if pillar == "tax":
        return "tax"
    if pillar == "property":
        return "property"
    if pillar == "employment":
        return "employment"
    if pillar == "immigration":
        return "immigration"
    if pack == "securities" or pillar == "securities":
        return "securities"
    if pack == "accounting" or pillar == "accounting":
        return "accounting"
    return "statutes"


def _find_coverage_section_bounds(text: str) -> tuple[int, int]:
    matches = list(README_HEADING_RE.finditer(text))
    if len(matches) != 1:
        raise ValueError(f"Expected exactly 1 'What's Covered' heading in README.md, found {len(matches)}")
    start = matches[0].start()
    next_h2 = _NEXT_H2_RE.search(text, matches[0].end())
    end = next_h2.start() if next_h2 else len(text)
    return start, end


def _split_markdown_cells(line: str) -> list[str] | None:
    stripped = line.strip()
    if not (stripped.startswith("|") and stripped.endswith("|") and len(stripped) >= 2):
        return None
    cells = _UNESCAPED_PIPE_RE.split(stripped[1:-1])
    if len(cells) < 2:
        return None
    return cells


def _is_separator_row(cells: list[str]) -> bool:
    return all(_TABLE_SEP_CELL_RE.match(cell) for cell in cells)


def _iter_coverage_table_rows(lines: list[str]) -> list[int]:
    """Return line indices of data rows in the first Markdown table inside the section."""
    data_indices: list[int] = []
    seen_header = False
    seen_separator = False
    for idx, line in enumerate(lines):
        cells = _split_markdown_cells(line)
        if cells is None:
            if seen_separator:
                break
            seen_header = False
            continue
        if not seen_separator:
            if seen_header and _is_separator_row(cells):
                seen_separator = True
            else:
                seen_header = True
            continue
        if _is_separator_row(cells):
            continue
        data_indices.append(idx)
    return data_indices


def _split_row_last_cell(line: str) -> tuple[str, str, str]:
    """Split a Markdown table row into `(prefix_before_last_cell, last_cell_body, trailing_suffix)`."""
    stripped_right = line.rstrip(" \t")
    trailing_ws = line[len(stripped_right) :]
    inner_start = len(stripped_right) - len(stripped_right.lstrip(" \t"))
    if not stripped_right[inner_start:].startswith("|") or not stripped_right.endswith("|"):
        raise ValueError(f"Malformed Markdown table row in README.md: {line!r}")
    inner_end = len(stripped_right) - 1
    pipes = [m.start() for m in _UNESCAPED_PIPE_RE.finditer(stripped_right, inner_start, inner_end)]
    if len(pipes) < 2:
        raise ValueError(f"Malformed Markdown table row (missing column separator): {line!r}")
    sep_idx = pipes[-1]
    prefix = stripped_right[: sep_idx + 1]
    cell = stripped_right[sep_idx + 1 : inner_end]
    suffix = "|" + trailing_ws
    return prefix, cell, suffix


def _row_matches_bucket(line: str, bucket: str) -> bool:
    marker = f"<!-- tool-pack:{bucket} -->"
    if marker in line:
        return True
    stripped = line.strip()
    if not stripped.startswith("|"):
        return False
    after_pipe = stripped[1:].lstrip(" \t")
    after_pipe = _LEADING_COMMENTS_RE.sub("", after_pipe)
    return after_pipe.startswith(PACK_ROW_PREFIXES[bucket])


def _clean_last_cell_tools(
    last_cell: str,
    live_set: set[str],
    seen_live: set[str],
) -> tuple[str, str, str, list[str], list[str], list[str]]:
    """Filter dead and duplicate tool tokens from `last_cell`.

    Returns `(leading_ws, marker_and_trailing_ws, kept_parts, extra_removed, dup_removed, kept_tools)`.
    """
    leading_ws_len = len(last_cell) - len(last_cell.lstrip(" \t"))
    leading_ws = last_cell[:leading_ws_len]
    core_right = last_cell.rstrip(" \t")
    trailing_ws = last_cell[len(core_right) :]
    if not trailing_ws:
        trailing_ws = " "
    body = core_right[leading_ws_len:]
    marker_tail = ""
    m_comment = _TRAILING_PACK_MARKER_RE.search(body)
    if m_comment:
        marker_tail = m_comment.group(1)
        body = body[: m_comment.start()].rstrip(" \t")

    extra_removed: list[str] = []
    dup_removed: list[str] = []
    kept_parts: list[str] = []
    kept_tools: list[str] = []

    if body:
        for raw_part in body.split(","):
            part = raw_part.strip()
            if not part:
                continue
            matches = list(_TOOL_TOKEN_RE.finditer(part))
            if not matches:
                kept_parts.append(part)
                continue
            if len(matches) == 1:
                tool_name = matches[0].group(1)
                if tool_name not in live_set:
                    extra_removed.append(tool_name)
                elif tool_name in seen_live:
                    dup_removed.append(tool_name)
                else:
                    seen_live.add(tool_name)
                    kept_tools.append(tool_name)
                    kept_parts.append(part)
                continue
            # Multiple backticked tool tokens inside a single comma-separated segment.
            rebuilt: list[str] = []
            cursor = 0
            for match in matches:
                tool_name = match.group(1)
                if tool_name not in live_set:
                    extra_removed.append(tool_name)
                    cursor = match.end()
                    continue
                if tool_name in seen_live:
                    dup_removed.append(tool_name)
                    cursor = match.end()
                    continue
                seen_live.add(tool_name)
                kept_tools.append(tool_name)
                rebuilt.append(part[cursor : match.end()])
                cursor = match.end()
            rebuilt.append(part[cursor:])
            cleaned_seg = re.sub(r"\s{2,}", " ", "".join(rebuilt)).strip()
            if cleaned_seg:
                kept_parts.append(cleaned_seg)

    return leading_ws, f"{marker_tail}{trailing_ws}", kept_parts, extra_removed, dup_removed, kept_tools


def sync_readme_tool_table(
    text: str,
    counts: DocCounts,
) -> tuple[str, list[str], list[str], list[str]]:
    sec_start, sec_end = _find_coverage_section_bounds(text)
    section = text[sec_start:sec_end]
    lines = section.split("\n")

    row_indices = _iter_coverage_table_rows(lines)
    if not row_indices:
        raise ValueError("No Markdown data rows found in README.md 'What's Covered' table")

    live_set = set(counts.live_tools)
    seen_live: set[str] = set()
    extra_removed_all: list[str] = []
    dup_removed_all: list[str] = []
    row_state: dict[int, tuple[str, str, str, list[str], str, bool]] = {}

    for idx in row_indices:
        prefix, last_cell, suffix = _split_row_last_cell(lines[idx])
        leading_ws, tail, kept_parts, extra_rm, dup_rm, _ = _clean_last_cell_tools(
            last_cell, live_set, seen_live
        )
        dirty = bool(extra_rm or dup_rm)
        extra_removed_all.extend(extra_rm)
        dup_removed_all.extend(dup_rm)
        row_state[idx] = (prefix, leading_ws, tail, kept_parts, suffix, dirty)

    missing_tools = sorted(live_set - seen_live)
    by_bucket: dict[str, list[str]] = {}
    for tool_name in missing_tools:
        bucket = _target_bucket_for_tool(tool_name, counts)
        by_bucket.setdefault(bucket, []).append(tool_name)

    for bucket, tools_to_add in sorted(by_bucket.items()):
        marker = f"<!-- tool-pack:{bucket} -->"
        marker_hits = [idx for idx in row_indices if marker in lines[idx]]
        matched_rows = marker_hits if marker_hits else [idx for idx in row_indices if _row_matches_bucket(lines[idx], bucket)]
        if len(matched_rows) != 1:
            raise ValueError(
                f"Expected exactly 1 README.md table row for bucket {bucket!r}, found {len(matched_rows)}"
            )
        row_idx = matched_rows[0]
        prefix, leading_ws, tail, kept_parts, suffix, _ = row_state[row_idx]
        kept_parts.extend(f"`{t}`" for t in tools_to_add)
        row_state[row_idx] = (prefix, leading_ws, tail, kept_parts, suffix, True)

    changed_any = False
    for idx in row_indices:
        prefix, leading_ws, tail, kept_parts, suffix, dirty = row_state[idx]
        if not dirty:
            continue
        changed_any = True
        cell_ws = leading_ws if leading_ws else " "
        joined = ", ".join(kept_parts)
        if joined:
            lines[idx] = f"{prefix}{cell_ws}{joined}{tail}{suffix}"
        else:
            lines[idx] = f"{prefix}{cell_ws}{tail.lstrip(' \t')}{suffix}"

    if not changed_any:
        return text, [], sorted(set(extra_removed_all)), sorted(dup_removed_all)

    updated_section = "\n".join(lines)
    updated_text = text[:sec_start] + updated_section + text[sec_end:]
    return updated_text, missing_tools, sorted(set(extra_removed_all)), sorted(dup_removed_all)


def sync_readme_md(
    text: str,
    counts: DocCounts,
) -> tuple[str, list[str], list[str], list[str], list[str]]:
    had_marker = MCP_NAME_MARKER in text
    updates: list[str] = []

    def _repl_single(new_val: str, group_idx: int) -> Callable[[re.Match[str]], tuple[str, str | None]]:
        def _fn(m: re.Match[str]) -> tuple[str, str | None]:
            old_val = m.group(group_idx)
            parts = [m.group(i) for i in range(1, m.lastindex + 1)]
            parts[group_idx - 1] = new_val
            note = f"{old_val}->{new_val}" if old_val != new_val else None
            return "".join(parts), note

        return _fn

    def _repl_compact(m: re.Match[str]) -> tuple[str, str | None]:
        old = (m.group(2), m.group(4), m.group(6))
        new = (str(counts.meta_tools), str(counts.domain_tools), str(counts.total_tools))
        out = (
            f"{m.group(1)}{new[0]}{m.group(3)}{new[1]}{m.group(5)}"
            f"{new[2]}{m.group(7)}"
        )
        note = (
            f"meta {old[0]}->{new[0]}, domain {old[1]}->{new[1]}, total {old[2]}->{new[2]}"
            if old != new
            else None
        )
        return out, note

    def _repl_heading(m: re.Match[str]) -> tuple[str, str | None]:
        old = (m.group(2), m.group(4))
        new = (str(counts.total_tools), str(counts.domain_packs))
        out = f"{m.group(1)}{new[0]}{m.group(3)}{new[1]}{m.group(5)}"
        note = f"tools {old[0]}->{new[0]}, packs {old[1]}->{new[1]}" if old != new else None
        return out, note

    updated = _replace_exactly_once(
        text, README_INTRO_RE, _repl_single(str(counts.total_tools), 2), "README.md intro tool count", updates
    )
    updated = _replace_exactly_once(
        updated, README_COMPACT_RE, _repl_compact, "README.md compact router counts", updates
    )
    updated = _replace_exactly_once(
        updated, README_HEADING_RE, _repl_heading, "README.md What's Covered heading", updates
    )
    updated = _replace_exactly_once(
        updated,
        README_FACTS_RE,
        _repl_single(str(counts.fact_schedules), 2),
        "README.md fact schedule count",
        updates,
    )
    updated = _replace_exactly_once(
        updated,
        README_VECTORS_RE,
        _repl_single(f"{counts.total_vectors:,}", 2),
        "README.md test vector count",
        updates,
    )
    updated = _replace_exactly_once(
        updated,
        README_THEOREMS_RE,
        _repl_single(f"{counts.lean_theorems:,}", 2),
        "README.md Lean theorem count",
        updates,
    )

    updated, missing_added, extra_removed, dup_removed = sync_readme_tool_table(updated, counts)
    if missing_added:
        updates.append(f"README.md tool table added: {', '.join(missing_added)}")
    if extra_removed:
        updates.append(f"README.md tool table removed stale: {', '.join(extra_removed)}")
    if dup_removed:
        updates.append(f"README.md tool table removed duplicate: {', '.join(dup_removed)}")

    if had_marker and MCP_NAME_MARKER not in updated:
        raise ValueError(f"MCP registry ownership marker lost from README.md: {MCP_NAME_MARKER}")

    return updated, updates, missing_added, extra_removed, dup_removed


def _read_text_preserve_eol(path: Path) -> tuple[str, str]:
    raw = path.read_bytes()
    eol = "\r\n" if b"\r\n" in raw else "\n"
    text_lf = raw.decode("utf-8").replace("\r\n", "\n")
    return text_lf, eol


def _write_text_preserve_eol(path: Path, text_lf: str, eol: str) -> None:
    payload = text_lf.replace("\n", eol).encode("utf-8")
    path.write_bytes(payload)


def sync_repo_docs(
    repo_root: Path = REPO_ROOT,
    *,
    check: bool = False,
    counts: DocCounts | None = None,
) -> SyncResult:
    live = counts if counts is not None else compute_live_counts(repo_root)
    agents_path = repo_root / "AGENTS.md"
    readme_path = repo_root / "README.md"
    if not agents_path.is_file():
        raise ValueError(f"Missing AGENTS.md: {agents_path}")
    if not readme_path.is_file():
        raise ValueError(f"Missing README.md: {readme_path}")

    agents_text, agents_eol = _read_text_preserve_eol(agents_path)
    readme_text, readme_eol = _read_text_preserve_eol(readme_path)

    new_agents, agents_updates = sync_agents_md(agents_text, live)
    new_readme, readme_updates, missing_added, extra_removed, dup_removed = sync_readme_md(readme_text, live)

    files_changed: list[str] = []
    if new_agents != agents_text:
        files_changed.append("AGENTS.md")
        if not check:
            _write_text_preserve_eol(agents_path, new_agents, agents_eol)
    if new_readme != readme_text:
        files_changed.append("README.md")
        if not check:
            _write_text_preserve_eol(readme_path, new_readme, readme_eol)

    return SyncResult(
        changed=bool(files_changed),
        files_changed=tuple(files_changed),
        updates=tuple(agents_updates + readme_updates),
        missing_tools_added=tuple(missing_added),
        extra_tools_removed=tuple(extra_removed),
        duplicate_tools_removed=tuple(dup_removed),
        counts=live,
    )


def write_github_output(output_path: Path, result: SyncResult) -> None:
    c = result.counts
    lines = [
        f"changed={'true' if result.changed else 'false'}\n",
        f"missing_tools_added={','.join(result.missing_tools_added)}\n",
        f"extra_tools_removed={','.join(result.extra_tools_removed)}\n",
        f"duplicate_tools_removed={','.join(result.duplicate_tools_removed)}\n",
        f"total_tools={c.total_tools}\n",
        f"plugin_modules={c.plugin_modules}\n",
        f"fact_schedules={c.fact_schedules}\n",
        f"total_vectors={c.total_vectors}\n",
        f"lean_theorems={c.lean_theorems}\n",
    ]
    with output_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.writelines(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sync live tool, fact, vector, theorem counts and tool-table coverage in README.md and AGENTS.md."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify README.md and AGENTS.md are up to date without modifying files (exits 1 on drift).",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        default=None,
        help="Optional path to $GITHUB_OUTPUT file for GitHub Actions step outputs.",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=REPO_ROOT,
        help="Repository root path (defaults to parent of scripts/).",
    )
    args = parser.parse_args(argv)

    try:
        result = sync_repo_docs(repo_root=args.repo_root.resolve(), check=args.check)
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2

    if args.github_output is not None:
        write_github_output(args.github_output, result)

    c = result.counts
    counts_summary = (
        f"tools={c.total_tools} (core={c.core_tools}, plugins={c.plugin_tools}/{c.plugin_modules} modules, "
        f"meta={c.meta_tools}, domain={c.domain_tools}), facts={c.fact_schedules}, "
        f"vectors={c.total_vectors}, theorems={c.lean_theorems}"
    )
    if result.changed:
        verb = "DRIFT" if args.check else "UPDATED"
        print(f"{verb}: {', '.join(result.files_changed)} ({counts_summary})")
        for note in result.updates:
            print(f"  - {note}")
        return 1 if args.check else 0

    print(f"PASS: README.md and AGENTS.md in sync ({counts_summary})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
