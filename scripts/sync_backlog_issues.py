#!/usr/bin/env python3
"""Idempotent GitHub Issue backlog synchronizer for unclaimed Python chapters and open Lean 4 proofs.

Reads `roadmap.json` and the optional `roadmap_issues.json` sidecar overlay, emits deterministic
`[Good First Issue]` (pure-Python statutory rules) and `[Help Wanted]` (Lean 4.36.0 proofs) issue
specifications tagged with HTML markers (`<!-- hk-rules-backlog: <module_id>:<track> -->`), enforces
clean-room unpaid MIT terminology hygiene, reconciles against existing open/closed GitHub issues
(and optionally open Lean 4 Pull Requests) without creating duplicates, and writes resolved issue
numbers to `roadmap_issues.json`.
"""

from __future__ import annotations

import argparse
import copy
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROADMAP_PATH = REPO_ROOT / "roadmap.json"
DEFAULT_OVERLAY_PATH = REPO_ROOT / "roadmap_issues.json"
DEFAULT_REPO = "DUCKJAIII/hk-rules-mcp"
OVERLAY_SCHEMA_VERSION = "1.0.0"
VALID_TRACKS = ("python", "lean4")
MODULE_ID_RE = re.compile(r"^[a-z0-9_]+$")
BACKLOG_MARKER_RE = re.compile(r"<!--\s*hk-rules-backlog:\s*([a-z0-9_]+):(python|lean4)\s*-->")
TARGET_TOOL_LINE_RE = re.compile(r"\*\*Target Python Rule / MCP Tool:\*\*\s*`([^`]+)`")
HTTP_PLAIN_URL_RE = re.compile(r"\bhttp://", re.IGNORECASE)
NON_PROOF_PR_PREFIX_RE = re.compile(
    r"^(?:chore|docs|ci|fix|test|refactor|build|style|perf)(?:\([^)]*\))?!?:",
    re.IGNORECASE,
)
LEAN_SCOPE_RE = re.compile(r"^feat\(\s*lean[a-z0-9_/-]*\s*\)!?:", re.IGNORECASE)
PROVE_WORD_RE = re.compile(r"\bprove\b", re.IGNORECASE)
LEAN_GENERIC_TITLE_RE = re.compile(r"(?:\blean\s*4\b|\btier\s*3\b)", re.IGNORECASE)
LEAN_BODY_FILE_RE = re.compile(r"\bhkrules/[a-z0-9_/.-]+\.lean\b", re.IGNORECASE)

FORBIDDEN_PAID_TERMS: tuple[str, ...] = (
    "bou" + "nty",
    "bou" + "nties",
    "paid reward",
    "cash prize",
    "cash reward",
    "monetary reward",
)

TRUSTED_AUTHOR_ASSOCIATIONS: frozenset[str] = frozenset({"OWNER", "MEMBER", "COLLABORATOR"})
TRUSTED_BOT_LOGINS: frozenset[str] = frozenset({"github-actions[bot]"})
MAX_UNTRUSTED_PR_MATCHED_SPECS = 2


def _is_trusted_author(item: dict[str, Any]) -> bool:
    assoc = item.get("author_association")
    if isinstance(assoc, str) and assoc.upper() in TRUSTED_AUTHOR_ASSOCIATIONS:
        return True
    user = item.get("user")
    if isinstance(user, dict):
        login = user.get("login")
        if isinstance(login, str) and login.lower() in TRUSTED_BOT_LOGINS:
            return True
    return False


def _is_trusted_backlog_issue(item: dict[str, Any]) -> bool:
    return _is_trusted_author(item)


def make_backlog_marker(module_id: str, track: str) -> str:
    if not MODULE_ID_RE.match(module_id):
        raise ValueError(f"Invalid module_id {module_id!r}")
    if track not in VALID_TRACKS:
        raise ValueError(f"Invalid track {track!r}; expected one of {VALID_TRACKS}")
    return f"<!-- hk-rules-backlog: {module_id}:{track} -->"


def _extract_overlay_issues(overlay: dict[str, Any] | None) -> dict[str, dict[str, int]]:
    if not overlay:
        return {}
    if not isinstance(overlay, dict):
        raise ValueError("Overlay must be a dictionary.")

    raw_issues: Any
    if "issues" in overlay and isinstance(overlay["issues"], dict) and (
        "schema_version" in overlay
        or not any(k in overlay["issues"] for k in ("issue", "lean_issue", "secondary_issue"))
    ):
        raw_issues = overlay["issues"]
    else:
        raw_issues = overlay

    normalized: dict[str, dict[str, int]] = {}
    for mod_id, entry in raw_issues.items():
        if not isinstance(mod_id, str) or not isinstance(entry, dict):
            continue
        clean: dict[str, int] = {}
        for key in ("issue", "lean_issue", "secondary_issue"):
            val = entry.get(key)
            if isinstance(val, int) and not isinstance(val, bool) and val > 0:
                clean[key] = val
        if clean:
            normalized[mod_id] = clean
    return normalized


def load_overlay_doc(path: Path = DEFAULT_OVERLAY_PATH) -> dict[str, Any]:
    if not path.is_file():
        return {"schema_version": OVERLAY_SCHEMA_VERSION, "issues": {}}
    doc = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(doc, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return {
        "schema_version": str(doc.get("schema_version") or OVERLAY_SCHEMA_VERSION),
        "issues": _extract_overlay_issues(doc),
    }


def merge_issue_links_into_overlay(
    overlay_doc: dict[str, Any] | None,
    issue_links: dict[tuple[str, str], int],
) -> dict[str, Any]:
    existing_map = _extract_overlay_issues(overlay_doc)
    merged_issues: dict[str, dict[str, int]] = {k: dict(v) for k, v in existing_map.items()}

    for (mod_id, track), issue_num in sorted(issue_links.items()):
        if not isinstance(issue_num, int) or isinstance(issue_num, bool) or issue_num <= 0:
            raise ValueError(f"Invalid issue number {issue_num!r} for {(mod_id, track)}")
        field = "issue" if track == "python" else "lean_issue"
        slot = merged_issues.setdefault(mod_id, {})
        slot[field] = issue_num

    ordered_issues: dict[str, dict[str, int]] = {}
    for mod_id in sorted(merged_issues):
        entry = merged_issues[mod_id]
        ordered_entry: dict[str, int] = {}
        for key in ("issue", "lean_issue", "secondary_issue"):
            if key in entry:
                ordered_entry[key] = entry[key]
        if ordered_entry:
            ordered_issues[mod_id] = ordered_entry

    schema_ver = OVERLAY_SCHEMA_VERSION
    if isinstance(overlay_doc, dict) and isinstance(overlay_doc.get("schema_version"), str):
        schema_ver = overlay_doc["schema_version"]
    return {
        "schema_version": schema_ver,
        "issues": ordered_issues,
    }


def serialize_overlay_doc(overlay_doc: dict[str, Any]) -> str:
    return json.dumps(overlay_doc, indent=2, ensure_ascii=False) + "\n"


def write_overlay_doc(path: Path, overlay_doc: dict[str, Any]) -> None:
    serialized = serialize_overlay_doc(overlay_doc)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(serialized)


def merge_issue_links_into_roadmap(
    roadmap_doc: dict[str, Any],
    issue_links: dict[tuple[str, str], int],
) -> dict[str, Any]:
    updated = copy.deepcopy(roadmap_doc)
    for mod in updated.get("modules", []):
        if not isinstance(mod, dict) or not isinstance(mod.get("id"), str):
            continue
        mod_id = mod["id"]
        py_num = issue_links.get((mod_id, "python"))
        if py_num is not None and "issue" not in mod:
            mod["issue"] = py_num
            if mod.get("status") == "unclaimed":
                mod["status"] = "open"
        lean_num = issue_links.get((mod_id, "lean4"))
        if lean_num is not None and "lean_issue" not in mod:
            mod["lean_issue"] = lean_num
    return updated


def collect_backlog_specs(roadmap: dict[str, Any], overlay: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if not isinstance(roadmap, dict) or not isinstance(roadmap.get("modules"), list):
        raise ValueError("Invalid roadmap document: missing 'modules' list.")

    repo_url = str(roadmap.get("repository") or f"https://github.com/{DEFAULT_REPO}").rstrip("/")
    pillar_map: dict[str, dict[str, Any]] = {
        str(p["id"]): p
        for p in roadmap.get("pillars", [])
        if isinstance(p, dict) and isinstance(p.get("id"), str)
    }
    overlay_map = _extract_overlay_issues(overlay)
    specs: list[dict[str, Any]] = []

    for raw_m in roadmap["modules"]:
        if not isinstance(raw_m, dict) or not isinstance(raw_m.get("id"), str):
            continue
        m = dict(raw_m)
        mod_id = m["id"]
        mod_overlay = overlay_map.get(mod_id, {})
        for field in ("issue", "lean_issue", "secondary_issue"):
            if field not in m and field in mod_overlay:
                m[field] = mod_overlay[field]

        status = str(m.get("status") or "")
        stages = m.get("stages") if isinstance(m.get("stages"), dict) else {}
        p_info = pillar_map.get(str(m.get("pillar") or ""), {})
        p_en = str(p_info.get("name_en") or m.get("pillar") or "Statutory Rules")
        p_zh = str(p_info.get("name_zh") or "").strip()
        pillar_label = f"{p_en} ({p_zh})" if p_zh else p_en
        raw_source_hint = str(m.get("source_hint") or "").strip()

        # (a) track="python": status == "unclaimed" modules lacking "issue"
        if status == "unclaimed" and "issue" not in m:
            marker = make_backlog_marker(mod_id, "python")
            source_url = raw_source_hint or "https://www.elegislation.gov.hk/"
            title = f"[Good First Issue] {m['cap']}: {m['title_en']} (Pure Python Tier 1)"
            trap_text = str(m.get("trap_en") or m.get("summary_en") or "").strip()
            body = (
                f"{marker}\n"
                f"## Voluntary Unpaid MIT Open-Source Contribution\n\n"
                f"`hk-rules-mcp` is an independent, unfunded MIT open-source project (`[Good First Issue]`, zero Lean 4 install required). "
                f"Open a Draft PR (`Closes #<issue>`) early to signal work in progress (no need to wait for issue assignment before starting), and review [`CONTRIBUTING.md`]({repo_url}/blob/main/CONTRIBUTING.md) and [`NOTICE`]({repo_url}/blob/main/NOTICE).\n\n"
                f"### Ordinance Chapter & Section / Government Schedule\n\n"
                f"- **Chapter ID:** `{mod_id}`\n"
                f"- **Pillar:** {pillar_label}\n"
                f"- **Ordinance / Regulatory Reference:** {m['cap']} — {m['title_en']}\n"
                f"- **Target Tier:** {m.get('tier', 'Tier 1')}\n\n"
                f"### Primary Official .gov.hk / Statutory Body URL\n\n"
                f"{source_url}\n\n"
                f"### Effective-Date Cutoff(s)\n\n"
                f"`{m['effective']}`\n\n"
                f"### Common Ungrounded LLM Failure Mode / Statutory Trap\n\n"
                f"{trap_text}\n\n"
                f"### Proposed Inputs, Receipt Fields & Worked Vectors\n\n"
                f"- **Scope Summary:** {m['summary_en']}\n"
                f"- [ ] Pin clean-room numerical schedule parameters (`SHA-256` + byte length, zero verbatim upstream prose) in `facts/{mod_id}.json` and `facts/pins/{mod_id}.json`\n"
                f"- [ ] Implement exact integer-cent evaluator (`0` floats, strict `req_*` validators from `hk_rules_mcp.rules`) in `hk_rules_mcp/rules/{mod_id}.py`\n"
                f"- [ ] Add `3+` worked vectors in `vectors/suites/{mod_id}.json` and boundary-sweep + HTTP `422` tests in `tests/suites/test_{mod_id}.py`\n"
                f"- [ ] Verify `bash scripts/check.sh --fast` passes locally\n"
            )
            py_spec: dict[str, Any] = {
                "module_id": mod_id,
                "track": "python",
                "marker": marker,
                "title": title,
                "labels": ["good first issue"],
                "body": body,
                "source_hint": source_url,
                "mcp_tool": str(m.get("mcp_tool") or ""),
            }
            specs.append(py_spec)

        # (b) track="lean4": stages.get("lean4") == "open" and status in {"live", "in_review", "open"} lacking "lean_issue"
        if stages.get("lean4") == "open" and status in {"live", "in_review", "open"} and "lean_issue" not in m:
            marker = make_backlog_marker(mod_id, "lean4")
            target_tool = str(m.get("mcp_tool") or m.get("tool") or mod_id)
            paired_refs: list[str] = []
            if "issue" in m:
                paired_refs.append(f"paired Python Issue #{m['issue']}")
            if "pr" in m:
                paired_refs.append(f"PR #{m['pr']}")
            paired_suffix = f" ({', '.join(paired_refs)})" if paired_refs else ""
            source_line = f"- **Primary Official Source:** {raw_source_hint}\n" if raw_source_hint else ""
            title = f"[Help Wanted] Lean 4.36.0 Formalization & Differential Parity for {m['cap']} ({mod_id})"
            body = (
                f"{marker}\n"
                f"## Voluntary Unpaid MIT Open-Source Contribution\n\n"
                f"All Lean proofs in `hk-rules-mcp` compile on pure `Lean 4.36.0` (`0` `Mathlib`, `0` `Float`, `0` `sorry` / `admit` / `axiom` / `native_decide`) "
                f"in under 5 seconds under the [MIT License]({repo_url}/blob/main/LICENSE). "
                f"Open a Draft PR (`Closes #<issue>`) early to signal work in progress (no need to wait for issue assignment before starting), and review [`CONTRIBUTING.md`]({repo_url}/blob/main/CONTRIBUTING.md).\n\n"
                f"### Target Python Rule / MCP Tool & Paired Issue\n\n"
                f"- **Chapter ID:** `{mod_id}`\n"
                f"- **Pillar:** {pillar_label}\n"
                f"- **Target Python Rule / MCP Tool:** `{target_tool}`{paired_suffix}\n"
                f"- **Ordinance / Effective Date:** {m['cap']} · `{m['effective']}`\n"
                f"{source_line}"
                f"- **Summary:** {m['summary_en']}\n\n"
                f"### Target Constructive Theorems (Auto-Audited via `.lake/build/ChecksGen.lean`)\n\n"
                f"- [ ] Formalize pure `Lean 4.36.0` kernel definitions and decision rules under `HKRules/Rules/` (`0` `Mathlib`, `0` `Float`; auto-discovered by Lake globs and `.lake/build/ChecksGen.lean`)\n"
                f"- [ ] Prove constructive monotonicity, ceiling-bound, conservation, or effective-date routing theorems (automatically audited via `#print axioms` in `.lake/build/ChecksGen.lean`)\n"
                f"- [ ] Generate the per-module fragment `hk_rules_mcp/lean_kinds/<module>.json` via `python3 scripts/lean_audit.py --write-kinds`\n\n"
                f"### CLI Subcommand & Differential Parity Sweep (`tests/test_lean_parity.py`)\n\n"
                f"- [ ] Export `def cliCommands` in the rule module (auto-registered in `HKRulesRegistry`) matching `{target_tool}` integer inputs and receipt fields\n"
                f"- [ ] Add Python-vs-Lean differential parity sweeps against `.lake/build/bin/hk-rules` in `tests/suites/test_{mod_id}_lean_parity.py` (or `tests/test_lean_parity.py`) and verify full `bash scripts/check.sh`\n"
            )
            lean_spec: dict[str, Any] = {
                "module_id": mod_id,
                "track": "lean4",
                "marker": marker,
                "title": title,
                "labels": ["help wanted"],
                "body": body,
                "mcp_tool": str(m.get("mcp_tool") or ""),
            }
            if isinstance(m.get("issue"), int) and not isinstance(m.get("issue"), bool):
                lean_spec["paired_python_issue"] = int(m["issue"])
            if raw_source_hint:
                lean_spec["source_hint"] = raw_source_hint
            specs.append(lean_spec)

    return specs


def validate_issue_spec_hygiene(spec: dict[str, Any]) -> None:
    if not isinstance(spec, dict):
        raise ValueError("Issue spec must be a dictionary.")

    module_id = str(spec.get("module_id") or "")
    track = str(spec.get("track") or "")
    if not MODULE_ID_RE.match(module_id):
        raise ValueError(f"Invalid or missing module_id: {module_id!r}")
    if track not in VALID_TRACKS:
        raise ValueError(f"Invalid or missing track: {track!r}")

    expected_marker = make_backlog_marker(module_id, track)
    marker = str(spec.get("marker") or "")
    title = str(spec.get("title") or "").strip()
    body = str(spec.get("body") or "")
    labels = spec.get("labels")

    if not title:
        raise ValueError(f"Missing issue title for {module_id}:{track}")
    if not isinstance(labels, list) or not labels or not all(isinstance(lbl, str) and lbl.strip() for lbl in labels):
        raise ValueError(f"Invalid or empty labels list for {module_id}:{track}")
    if marker != expected_marker or expected_marker not in body:
        raise ValueError(f"Missing or mismatched backlog marker {expected_marker!r} in spec for {module_id}:{track}")

    if track == "python":
        if not title.startswith("[Good First Issue]"):
            raise ValueError(f"Python spec title must start with '[Good First Issue]': {title!r}")
        if "good first issue" not in labels:
            raise ValueError(f"Python spec must carry 'good first issue' label: {labels!r}")
    elif track == "lean4":
        if not title.startswith("[Help Wanted]"):
            raise ValueError(f"Lean 4 spec title must start with '[Help Wanted]': {title!r}")
        if "help wanted" not in labels:
            raise ValueError(f"Lean 4 spec must carry 'help wanted' label: {labels!r}")

    combined_lower = f"{title}\n{body}".lower()
    for term in FORBIDDEN_PAID_TERMS:
        if term in combined_lower:
            raise ValueError(f"Forbidden paid-reward terminology detected in spec for {module_id}:{track}")

    if "source_hint" in spec and spec["source_hint"] is not None:
        hint = str(spec["source_hint"]).strip()
        if hint and not hint.startswith("https://"):
            raise ValueError(f"Non-HTTPS source_hint {hint!r} in spec for {module_id}:{track}")

    if HTTP_PLAIN_URL_RE.search(f"{title}\n{body}"):
        raise ValueError(f"Non-HTTPS http:// URL detected in spec for {module_id}:{track}")


def _extract_spec_mcp_tool(spec: dict[str, Any]) -> str:
    raw = str(spec.get("mcp_tool") or "").strip()
    if raw:
        return raw
    m = TARGET_TOOL_LINE_RE.search(str(spec.get("body") or ""))
    if m:
        candidate = m.group(1).strip()
        if candidate and candidate != str(spec.get("module_id") or ""):
            return candidate
    return ""


def _contains_token_bounded(text: str, token: str) -> bool:
    if not token:
        return False
    pattern = rf"(?<![A-Za-z0-9_]){re.escape(token)}(?![A-Za-z0-9_])"
    return re.search(pattern, text) is not None


def find_open_lean_pr_modules(
    specs: list[dict[str, Any]],
    existing_items: list[dict[str, Any]],
    *,
    all_module_ids: set[str] | None = None,
) -> dict[tuple[str, str], int]:
    """Return {(module_id, 'lean4'): pr_number} for specs already covered by an open Lean 4 PR."""
    open_lean_prs: list[dict[str, Any]] = []
    for item in existing_items:
        if not isinstance(item, dict) or not item.get("pull_request"):
            continue
        if str(item.get("state") or "").lower() != "open":
            continue
        num = item.get("number")
        if not isinstance(num, int) or isinstance(num, bool) or num <= 0:
            continue
        title = str(item.get("title") or "").strip()
        body = str(item.get("body") or "")
        is_non_proof_prefix = NON_PROOF_PR_PREFIX_RE.match(title) is not None
        is_lean_pr = (
            LEAN_SCOPE_RE.match(title) is not None
            or PROVE_WORD_RE.search(title) is not None
            or (
                not is_non_proof_prefix
                and (
                    LEAN_GENERIC_TITLE_RE.search(title) is not None
                    or LEAN_BODY_FILE_RE.search(body) is not None
                )
            )
        )
        if is_lean_pr:
            open_lean_prs.append(item)

    # Process trusted maintainer/bot PRs first, then untrusted PRs (each ascending by PR number)
    # so an untrusted PR cannot shadow a trusted PR for the same module.
    open_lean_prs.sort(key=lambda pr: (0 if _is_trusted_author(pr) else 1, int(pr["number"])))
    lean_specs = [
        sp for sp in specs if str(sp.get("track") or "") == "lean4" and str(sp.get("module_id") or "")
    ]
    scope_module_ids = (
        {m for m in all_module_ids if m}
        if all_module_ids
        else {str(sp.get("module_id") or "") for sp in specs if sp.get("module_id")}
    )
    covered: dict[tuple[str, str], int] = {}
    claimed_by_author: dict[str, set[str]] = {}
    for pr in open_lean_prs:
        pr_num = int(pr["number"])
        combined = f"{pr.get('title') or ''}\n{pr.get('body') or ''}"
        matched_keys: list[tuple[str, str]] = []
        for spec in lean_specs:
            mod_id = str(spec.get("module_id") or "")
            track = str(spec.get("track") or "")
            mcp_tool = _extract_spec_mcp_tool(spec)
            parity_test_stem = f"test_{mod_id}_lean_parity"
            if (
                _contains_token_bounded(combined, mod_id)
                or _contains_token_bounded(combined, parity_test_stem)
                or (mcp_tool and _contains_token_bounded(combined, mcp_tool))
            ):
                matched_keys.append((mod_id, track))
        if not _is_trusted_author(pr):
            broad_hits = sum(1 for mid in scope_module_ids if _contains_token_bounded(combined, mid))
            if max(broad_hits, len(matched_keys)) > MAX_UNTRUSTED_PR_MATCHED_SPECS:
                continue
            user = pr.get("user")
            login = user.get("login") if isinstance(user, dict) else None
            author_key = login.lower() if isinstance(login, str) and login else f"__anon_pr_{pr_num}"
            prior_mods = claimed_by_author.get(author_key, set())
            new_mods = {m for m, _ in matched_keys}
            if len(prior_mods | new_mods) > MAX_UNTRUSTED_PR_MATCHED_SPECS:
                continue
            claimed_by_author[author_key] = prior_mods | new_mods
        for key in matched_keys:
            covered.setdefault(key, pr_num)
    return covered


def _is_legacy_lean_only_title(title: str) -> bool:
    lower = title.lower()
    return "lean 4" in lower and "(python" not in lower and "python +" not in lower


def match_existing_issues(
    specs: list[dict[str, Any]],
    existing_issues: list[dict[str, Any]],
) -> tuple[dict[tuple[str, str], int], list[dict[str, Any]]]:
    real_issues: list[dict[str, Any]] = []
    for item in existing_issues:
        if not isinstance(item, dict):
            continue
        if item.get("pull_request"):
            continue
        num = item.get("number")
        if not isinstance(num, int) or isinstance(num, bool) or num <= 0:
            continue
        if not _is_trusted_backlog_issue(item):
            continue
        real_issues.append(item)

    # Prefer open issues over closed issues, then lower issue number for determinism
    real_issues.sort(
        key=lambda iss: (
            0 if str(iss.get("state") or "open").lower() == "open" else 1,
            int(iss["number"]),
        )
    )

    markers_by_issue: dict[int, set[tuple[str, str]]] = {}
    for iss in real_issues:
        num = int(iss["number"])
        body_str = str(iss.get("body") or "")
        markers_by_issue[num] = {(m_id, trk) for m_id, trk in BACKLOG_MARKER_RE.findall(body_str)}

    paired_python_issues: set[int] = {
        int(spec["paired_python_issue"])
        for spec in specs
        if isinstance(spec.get("paired_python_issue"), int)
        and not isinstance(spec.get("paired_python_issue"), bool)
    }

    matched_map: dict[tuple[str, str], int] = {}
    used_issue_numbers: set[int] = set()

    # Pass 1: Exact HTML marker match (supports multi-marker grouped issues such as #180)
    for spec in specs:
        key = (str(spec["module_id"]), str(spec["track"]))
        if key in matched_map:
            continue
        for iss in real_issues:
            num = int(iss["number"])
            if key in markers_by_issue.get(num, set()):
                matched_map[key] = num
                used_issue_numbers.add(num)
                break

    # Pass 2: Legacy markerless Lean 4 fallback match (e.g., Issue #72)
    for spec in specs:
        mod_id = str(spec["module_id"])
        track = str(spec["track"])
        key = (mod_id, track)
        if key in matched_map or track != "lean4":
            continue

        mcp_tool = _extract_spec_mcp_tool(spec)
        fallback_num: int | None = None

        # Priority A: module_id appears in body (or title) of a Lean-only issue without another module's marker
        for iss in real_issues:
            num = int(iss["number"])
            if num in used_issue_numbers or num in paired_python_issues or markers_by_issue.get(num):
                continue
            title = str(iss.get("title") or "")
            body = str(iss.get("body") or "")
            if _is_legacy_lean_only_title(title) and (mod_id in body or mod_id in title):
                fallback_num = num
                break

        # Priority B: mcp_tool appears in title or body of a Lean-only issue without another module's marker
        if fallback_num is None and mcp_tool:
            for iss in real_issues:
                num = int(iss["number"])
                if num in used_issue_numbers or num in paired_python_issues or markers_by_issue.get(num):
                    continue
                title = str(iss.get("title") or "")
                body = str(iss.get("body") or "")
                title_or_body = f"{title}\n{body}"
                if _is_legacy_lean_only_title(title) and mcp_tool in title_or_body:
                    fallback_num = num
                    break

        if fallback_num is not None:
            matched_map[key] = fallback_num
            used_issue_numbers.add(fallback_num)

    to_create = [spec for spec in specs if (str(spec["module_id"]), str(spec["track"])) not in matched_map]
    return matched_map, to_create


def _resolve_github_token() -> str:
    return (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()


def fetch_github_issues(repo: str, token: str | None = None) -> list[dict[str, Any]]:
    resolved_token = (token if token is not None else _resolve_github_token()).strip()
    user_agent = os.environ.get("HK_RULES_HTTP_USER_AGENT", "hk-rules-mcp/sync-backlog-issues").strip()
    gh_bin = shutil.which("gh")
    if gh_bin:
        gh_env = os.environ.copy()
        if resolved_token:
            gh_env["GH_TOKEN"] = resolved_token
        elif token is not None:
            gh_env.pop("GH_TOKEN", None)
            gh_env.pop("GITHUB_TOKEN", None)
        try:
            proc = subprocess.run(
                [
                    gh_bin,
                    "api",
                    "--paginate",
                    "--slurp",
                    f"repos/{repo}/issues?state=all&per_page=100",
                ],
                text=True,
                encoding="utf-8",
                capture_output=True,
                check=False,
                timeout=45,
                env=gh_env,
            )
        except (subprocess.TimeoutExpired, OSError):
            proc = None
        if proc is not None and proc.returncode == 0:
            pages = json.loads(proc.stdout)
            flattened: list[dict[str, Any]] = []
            if isinstance(pages, list):
                for entry in pages:
                    if isinstance(entry, list):
                        flattened.extend(x for x in entry if isinstance(x, dict))
                    elif isinstance(entry, dict):
                        flattened.append(entry)
            return flattened

    per_page = 50
    all_items: list[dict[str, Any]] = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{repo}/issues?state=all&per_page={per_page}&page={page}"
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": user_agent,
        }
        if resolved_token:
            headers["Authorization"] = f"Bearer {resolved_token}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
        except http.client.IncompleteRead:
            if per_page > 20:
                per_page = 20
                all_items.clear()
                page = 1
                continue
            raise
        if not isinstance(batch, list):
            raise RuntimeError(f"Unexpected GitHub issues payload type: {type(batch).__name__}")
        all_items.extend(item for item in batch if isinstance(item, dict))
        if len(batch) < per_page:
            break
        page += 1
    return all_items


def create_github_issue(repo: str, spec: dict[str, Any], token: str | None = None) -> int:
    validate_issue_spec_hygiene(spec)
    resolved_token = (token if token is not None else _resolve_github_token()).strip()
    payload = {
        "title": spec["title"],
        "body": spec["body"],
        "labels": spec["labels"],
    }

    if resolved_token:
        url = f"https://api.github.com/repos/{repo}/issues"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            method="POST",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {resolved_token}",
                "Content-Type": "application/json; charset=utf-8",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "hk-rules-mcp/sync-backlog-issues",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            created = json.loads(resp.read().decode("utf-8"))
        num = created.get("number")
        if not isinstance(num, int) or isinstance(num, bool) or num <= 0:
            raise RuntimeError(f"GitHub create issue response missing valid 'number': {created!r}")
        return num

    gh_bin = shutil.which("gh")
    if gh_bin:
        proc = subprocess.run(
            [
                gh_bin,
                "api",
                "--method",
                "POST",
                f"repos/{repo}/issues",
                "--input",
                "-",
            ],
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=True,
            timeout=30,
        )
        created = json.loads(proc.stdout)
        num = created.get("number")
        if not isinstance(num, int) or isinstance(num, bool) or num <= 0:
            raise RuntimeError(f"`gh api` create issue response missing valid 'number': {created!r}")
        return num

    raise RuntimeError("Set GITHUB_TOKEN / GH_TOKEN or authenticate `gh` CLI to create issues.")


def write_github_output(output_path: Path, result: dict[str, Any]) -> None:
    matched_count = len(result.get("matched", {}))
    created_map = result.get("created", {})
    created_count = len(created_map)
    skipped_count = len(result.get("skipped_open_prs", {}))
    overlay_changed = "true" if result.get("overlay_changed") else "false"
    created_nums = ",".join(f"#{num}" for num in sorted(set(created_map.values())))
    lines = [
        f"matched_count={matched_count}\n",
        f"created_count={created_count}\n",
        f"skipped_open_pr_count={skipped_count}\n",
        f"overlay_changed={overlay_changed}\n",
        f"created_issues={created_nums}\n",
    ]
    with output_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.writelines(lines)


def run_sync(
    *,
    roadmap_path: Path = DEFAULT_ROADMAP_PATH,
    overlay_path: Path = DEFAULT_OVERLAY_PATH,
    repo: str = DEFAULT_REPO,
    track: str = "all",
    limit: int | None = None,
    apply: bool = False,
    write_roadmap: bool = False,
    write_pages: bool = False,
    skip_open_lean_prs: bool = False,
    pacing_seconds: int = 2,
    fetch_issues_fn: Callable[[str], list[dict[str, Any]]] | None = None,
    create_issue_fn: Callable[[str, dict[str, Any]], int] | None = None,
    emit_pages_fn: Callable[[], None] | None = None,
    sleep_fn: Callable[[int], None] = time.sleep,
) -> dict[str, Any]:
    if track not in ("all", "python", "lean4"):
        raise ValueError(f"Unsupported track filter: {track!r}")
    if limit is not None and limit < 0:
        raise ValueError(f"--limit must be >= 0, got {limit}")

    roadmap_doc = json.loads(roadmap_path.read_text(encoding="utf-8"))
    prev_overlay_existed = overlay_path.is_file()
    prev_overlay_text = overlay_path.read_text(encoding="utf-8") if prev_overlay_existed else ""
    overlay_doc = load_overlay_doc(overlay_path)

    all_specs = collect_backlog_specs(roadmap_doc, overlay_doc)
    filtered_specs = [sp for sp in all_specs if track == "all" or sp["track"] == track]
    for sp in filtered_specs:
        validate_issue_spec_hygiene(sp)

    if not apply:
        planned = filtered_specs[:limit] if limit is not None else filtered_specs
        return {
            "mode": "dry_run",
            "specs_total": len(filtered_specs),
            "planned_count": len(planned),
            "planned": planned,
            "matched": {},
            "created": {},
            "skipped_open_prs": {},
            "overlay_changed": False,
        }

    fetcher = fetch_issues_fn if fetch_issues_fn is not None else (lambda r: fetch_github_issues(r))
    creator = create_issue_fn if create_issue_fn is not None else (lambda r, s: create_github_issue(r, s))

    existing_issues = fetcher(repo)
    matched_map, to_create = match_existing_issues(filtered_specs, existing_issues)

    skipped_open_prs: dict[tuple[str, str], int] = {}
    if skip_open_lean_prs and to_create:
        all_roadmap_module_ids = {
            str(m.get("id") or "")
            for m in roadmap_doc.get("modules", [])
            if isinstance(m, dict) and m.get("id")
        }
        skipped_open_prs = find_open_lean_pr_modules(
            to_create,
            existing_issues,
            all_module_ids=all_roadmap_module_ids,
        )
        if skipped_open_prs:
            to_create = [
                sp for sp in to_create if (str(sp["module_id"]), str(sp["track"])) not in skipped_open_prs
            ]

    if limit is not None:
        to_create = to_create[:limit]

    created_map: dict[tuple[str, str], int] = {}
    for idx, sp in enumerate(to_create):
        if idx > 0 and pacing_seconds > 0:
            sleep_fn(pacing_seconds)
        issue_num = creator(repo, sp)
        created_map[(sp["module_id"], sp["track"])] = issue_num

    combined_links: dict[tuple[str, str], int] = {**matched_map, **created_map}
    new_overlay_doc = merge_issue_links_into_overlay(overlay_doc, combined_links)
    new_overlay_text = serialize_overlay_doc(new_overlay_doc)
    overlay_changed = bool(combined_links) and (not prev_overlay_existed or new_overlay_text != prev_overlay_text)

    if overlay_changed:
        write_overlay_doc(overlay_path, new_overlay_doc)

    if write_roadmap and combined_links:
        updated_roadmap = merge_issue_links_into_roadmap(roadmap_doc, combined_links)
        serialized_rm = json.dumps(updated_roadmap, indent=2, ensure_ascii=False) + "\n"
        with roadmap_path.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(serialized_rm)

    if write_pages and overlay_changed:
        if emit_pages_fn is not None:
            emit_pages_fn()
        else:
            subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "emit_pages.py")],
                cwd=str(REPO_ROOT),
                check=True,
            )

    return {
        "mode": "apply",
        "specs_total": len(filtered_specs),
        "matched": matched_map,
        "created": created_map,
        "skipped_open_prs": skipped_open_prs,
        "remaining_uncreated": len(filtered_specs) - len(matched_map) - len(created_map) - len(skipped_open_prs),
        "overlay_changed": overlay_changed,
        "overlay": new_overlay_doc,
    }


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Synchronize hk-rules-mcp unclaimed Python and open Lean 4 backlog issues idempotently.",
    )
    parser.add_argument(
        "--roadmap",
        type=Path,
        default=DEFAULT_ROADMAP_PATH,
        help="Path to roadmap.json (default: repo root roadmap.json).",
    )
    parser.add_argument(
        "--overlay",
        type=Path,
        default=DEFAULT_OVERLAY_PATH,
        help="Path to sidecar roadmap_issues.json overlay (default: repo root roadmap_issues.json).",
    )
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help=f"Target owner/repo slug (default: {DEFAULT_REPO}).",
    )
    parser.add_argument(
        "--track",
        choices=("all", "python", "lean4"),
        default="all",
        help="Filter backlog track to sync: all, python, or lean4 (default: all).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of missing issues to create (or display in --dry-run).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview pending backlog issue specs without making GitHub API calls (default when --apply is omitted).",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Reconcile against existing GitHub issues, create missing issues with 2s pacing, and update roadmap_issues.json.",
    )
    parser.add_argument(
        "--skip-open-lean-prs",
        action="store_true",
        help="Skip creating Lean 4 issues for modules already covered by an open Lean 4 Pull Request.",
    )
    parser.add_argument(
        "--write-roadmap",
        action="store_true",
        help="Also write matched/created issue and lean_issue numbers back into roadmap.json.",
    )
    parser.add_argument(
        "--write-pages",
        action="store_true",
        help="Rebuild compiled docs/ via scripts/emit_pages.py whenever roadmap_issues.json changes.",
    )
    parser.add_argument(
        "--github-output",
        type=Path,
        default=None,
        help="Optional path to $GITHUB_OUTPUT file for GitHub Actions step outputs.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    if args.apply and args.dry_run:
        parser.error("Cannot combine --apply and --dry-run.")

    result = run_sync(
        roadmap_path=args.roadmap,
        overlay_path=args.overlay,
        repo=args.repo,
        track=args.track,
        limit=args.limit,
        apply=bool(args.apply),
        write_roadmap=bool(args.write_roadmap),
        write_pages=bool(args.write_pages),
        skip_open_lean_prs=bool(args.skip_open_lean_prs),
    )

    if args.github_output is not None:
        write_github_output(args.github_output, result)

    if result["mode"] == "dry_run":
        print(
            f"DRY-RUN: {result['planned_count']} of {result['specs_total']} backlog issue spec(s) "
            f"(track={args.track}) passed clean-room MIT hygiene:"
        )
        for sp in result["planned"]:
            print(f"  - [{sp['track']}] {sp['module_id']}: {sp['title']}")
        return 0

    print(
        f"SYNCED ({args.repo}, track={args.track}): "
        f"matched={len(result['matched'])}, created={len(result['created'])}, "
        f"skipped_open_prs={len(result['skipped_open_prs'])}, "
        f"overlay_changed={result['overlay_changed']}, "
        f"remaining={result['remaining_uncreated']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
