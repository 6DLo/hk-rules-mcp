"""Unit tests for scripts/sync_doc_counts.py.

Note: These tests never assert zero live doc drift on REPO_ROOT so conflict-free
plugin PRs can pass `scripts/check.sh --fast` without editing README.md or AGENTS.md;
`.github/workflows/sync-doc-counts.yml` reconciles live counts after merge to `main`.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_sync_module():
    spec = importlib.util.spec_from_file_location("sync_doc_counts", REPO_ROOT / "scripts" / "sync_doc_counts.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


sdc = _load_sync_module()


def _copy_docs(tmp_path: Path, *, eol: str = "\n") -> Path:
    for name in ("README.md", "AGENTS.md"):
        text = (REPO_ROOT / name).read_bytes().decode("utf-8").replace("\r\n", "\n")
        (tmp_path / name).write_bytes(text.replace("\n", eol).encode("utf-8"))
    return tmp_path


def _parse_readme_table_tools_by_row(readme_text: str) -> dict[str, list[str]]:
    start, end = sdc._find_coverage_section_bounds(readme_text)
    lines = readme_text[start:end].split("\n")
    rows: dict[str, list[str]] = {}
    for idx in sdc._iter_coverage_table_rows(lines):
        cells = sdc._split_markdown_cells(lines[idx])
        assert cells is not None
        rows[cells[0].strip()] = re.findall(r"`(hk_[A-Za-z0-9_]+)`", cells[-1])
    return rows


def test_live_counts_and_anchors_resolve_cleanly_on_copy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counts = sdc.compute_live_counts(REPO_ROOT)
    assert counts.total_tools == counts.meta_tools + counts.domain_tools
    assert counts.total_tools == counts.core_tools + counts.plugin_tools
    assert len(counts.live_tools) == counts.total_tools
    assert counts.fact_schedules >= 100
    assert counts.total_vectors >= 1000
    assert counts.lean_theorems >= 1000
    assert len(counts.tool_pillars) >= counts.domain_tools - 5

    # Sync against a disposable copy of live docs (never fails on legitimate plugin-PR drift)
    _copy_docs(tmp_path, eol="\n")
    monkeypatch.setattr(sdc, "compute_live_counts", lambda _root=REPO_ROOT: counts)

    apply_rc = sdc.main(["--repo-root", str(tmp_path)])
    assert apply_rc == 0

    gh_out = tmp_path / "github_output.txt"
    check_rc = sdc.main(["--check", "--repo-root", str(tmp_path), "--github-output", str(gh_out)])
    assert check_rc == 0

    kv = dict(line.split("=", 1) for line in gh_out.read_text(encoding="utf-8").splitlines())
    assert kv["changed"] == "false"
    assert kv["missing_tools_added"] == ""
    assert kv["extra_tools_removed"] == ""
    assert kv["duplicate_tools_removed"] == ""
    assert kv["total_tools"] == str(counts.total_tools)
    assert kv["plugin_modules"] == str(counts.plugin_modules)
    assert kv["fact_schedules"] == str(counts.fact_schedules)
    assert kv["total_vectors"] == str(counts.total_vectors)
    assert kv["lean_theorems"] == str(counts.lean_theorems)


def test_repairs_synthetic_stale_counts_and_is_idempotent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    counts = sdc.compute_live_counts(REPO_ROOT)
    _copy_docs(tmp_path, eol="\n")
    monkeypatch.setattr(sdc, "compute_live_counts", lambda _root=REPO_ROOT: counts)

    # First normalize copy to counts so the assertion isolates our injected stale counts
    assert sdc.main(["--repo-root", str(tmp_path)]) == 0
    baseline_agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    baseline_readme = (tmp_path / "README.md").read_text(encoding="utf-8")

    agents_stale = baseline_agents.replace(
        f"`{counts.total_tools}` live MCP tools: `{counts.core_tools}` core in `hk_rules_mcp/mcp_server.py` + "
        f"`{counts.plugin_tools}` auto-discovered plugin tools across `{counts.plugin_modules}` modules",
        "`99` live MCP tools: `10` core in `hk_rules_mcp/mcp_server.py` + "
        "`89` auto-discovered plugin tools across `88` modules",
    )
    assert agents_stale != baseline_agents
    (tmp_path / "AGENTS.md").write_text(agents_stale, encoding="utf-8", newline="\n")

    readme_stale = (
        baseline_readme.replace(
            f"**{counts.total_tools} deterministic calculators and verification tools**",
            "**99 deterministic calculators and verification tools**",
        )
        .replace(
            f"exposes {counts.meta_tools} low-token routing and verification tools",
            "exposes 3 low-token routing and verification tools",
        )
        .replace(
            f"dispatch all {counts.domain_tools} rule calculators and index tools on demand",
            "dispatch all 96 rule calculators and index tools on demand",
        )
        .replace(
            f"expose all **{counts.total_tools} tools** directly",
            "expose all **99 tools** directly",
        )
        .replace(
            f"## What's Covered ({counts.total_tools} Live MCP Tools Across {counts.domain_packs} Domain Packs)",
            "## What's Covered (99 Live MCP Tools Across 3 Domain Packs)",
        )
        .replace(
            f"`{counts.fact_schedules}` `SHA-256`-pinned official & clean-room schedules",
            "`77` `SHA-256`-pinned official & clean-room schedules",
        )
        .replace(
            f"(`{counts.total_vectors:,}` official & clean-room test vectors)",
            "(`900` official & clean-room test vectors)",
        )
        .replace(
            f"(`{counts.lean_theorems:,}` theorems auto-discovered via Lake globs",
            "(`1,234` theorems auto-discovered via Lake globs",
        )
    )
    assert readme_stale != baseline_readme
    (tmp_path / "README.md").write_text(readme_stale, encoding="utf-8", newline="\n")

    gh_check = tmp_path / "check_out.txt"
    assert sdc.main(["--check", "--repo-root", str(tmp_path), "--github-output", str(gh_check)]) == 1
    assert "changed=true\n" in gh_check.read_text(encoding="utf-8")
    assert (tmp_path / "AGENTS.md").read_text(encoding="utf-8") == agents_stale
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == readme_stale

    gh_apply = tmp_path / "apply_out.txt"
    assert sdc.main(["--repo-root", str(tmp_path), "--github-output", str(gh_apply)]) == 0
    assert "changed=true\n" in gh_apply.read_text(encoding="utf-8")

    repaired_agents = (tmp_path / "AGENTS.md").read_text(encoding="utf-8")
    repaired_readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert repaired_agents == baseline_agents
    assert repaired_readme == baseline_readme
    assert "Cap. 128" in repaired_readme
    assert sdc.MCP_NAME_MARKER in repaired_readme

    gh_second = tmp_path / "second_out.txt"
    assert sdc.main(["--repo-root", str(tmp_path), "--github-output", str(gh_second)]) == 0
    assert "changed=false\n" in gh_second.read_text(encoding="utf-8")


def test_routes_missing_tools_across_all_10_rows_using_roadmap_pillar(tmp_path: Path) -> None:
    base = sdc.compute_live_counts(REPO_ROOT)
    _copy_docs(tmp_path, eol="\n")
    sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=base)

    new_tools: dict[str, tuple[str, str, str]] = {
        # tool_name: (pack, pillar, expected_row_prefix)
        "hk_rules_synth_meta": ("meta", "", "**Progressive Router & Draft Auditor"),
        "hk_synth_tax_eval": ("accounting", "tax", "**Salaries, Profits, Property Tax,"),
        "hk_synth_fund_eval": ("funds", "tax", "**2026 Fund,"),
        "hk_synth_prop_eval": ("statutes", "property", "**Property, Stamp Duty,"),
        "hk_synth_emp_eval": ("statutes", "employment", "**Employment, Leave,"),
        "hk_synth_corp_eval": ("statutes", "corporate", "**Corporate Deadlines,"),
        "hk_synth_unmapped_eval": ("statutes", "", "**Corporate Deadlines,"),
        "hk_synth_visa_eval": ("statutes", "immigration", "**Visas, New CIES,"),
        "hk_synth_sec_eval": ("securities", "securities", "**Securities,"),
        "hk_synth_acct_eval": ("accounting", "accounting", "**Accounting, Insolvency,"),
        "hk_corridor_synth_V2": ("securities", "securities", "**Cross-Border Corridors**"),
    }
    augmented_packs = dict(base.tool_packs)
    augmented_pillars = dict(base.tool_pillars)
    for name, (pack, pillar, _) in new_tools.items():
        augmented_packs[name] = pack
        if pillar:
            augmented_pillars[name] = pillar

    augmented = sdc.DocCounts(
        total_tools=base.total_tools + len(new_tools),
        meta_tools=base.meta_tools + 1,
        domain_tools=base.domain_tools + len(new_tools) - 1,
        core_tools=base.core_tools,
        plugin_tools=base.plugin_tools + len(new_tools),
        plugin_modules=base.plugin_modules + len(new_tools),
        domain_packs=base.domain_packs,
        fact_schedules=base.fact_schedules,
        total_vectors=base.total_vectors,
        lean_theorems=base.lean_theorems,
        live_tools=base.live_tools + tuple(new_tools.keys()),
        meta_tool_names=base.meta_tool_names | {"hk_rules_synth_meta"},
        tool_packs=augmented_packs,
        tool_pillars=augmented_pillars,
    )

    before_rows = _parse_readme_table_tools_by_row((tmp_path / "README.md").read_text(encoding="utf-8"))
    assert len(before_rows) == 10

    res1 = sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=augmented)
    assert res1.changed is True
    assert set(res1.missing_tools_added) == set(new_tools.keys())
    assert res1.extra_tools_removed == ()
    assert res1.duplicate_tools_removed == ()

    after_readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert sdc.MCP_NAME_MARKER in after_readme
    after_rows = _parse_readme_table_tools_by_row(after_readme)

    all_tools = [t for tools in after_rows.values() for t in tools]
    assert len(all_tools) == len(set(all_tools)) == augmented.total_tools

    for first_cell, prev_list in before_rows.items():
        curr_list = after_rows[first_cell]
        assert curr_list[: len(prev_list)] == prev_list
        added_here = curr_list[len(prev_list) :]
        for tool_name, (_, _, row_prefix) in new_tools.items():
            if first_cell.startswith(row_prefix):
                assert tool_name in added_here
            else:
                assert tool_name not in added_here

    res2 = sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=augmented)
    assert res2.changed is False
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == after_readme


def test_removes_dead_and_duplicate_tools_and_fails_check(tmp_path: Path) -> None:
    base = sdc.compute_live_counts(REPO_ROOT)
    _copy_docs(tmp_path, eol="\n")
    sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=base)

    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    # Inject a dead tool and duplicate an existing tool across two rows
    mutated = readme.replace(
        "`hk_rules_audit_draft` |",
        "`hk_rules_audit_draft`, `hk_removed_legacy_eval` |",
        1,
    ).replace(
        "`hk_cap637_lpf_ofc_eval` |",
        "`hk_cap637_lpf_ofc_eval`, `hk_rules_manifest` |",
        1,
    )
    assert mutated != readme
    (tmp_path / "README.md").write_text(mutated, encoding="utf-8", newline="\n")

    check_res = sdc.sync_repo_docs(repo_root=tmp_path, check=True, counts=base)
    assert check_res.changed is True
    assert check_res.extra_tools_removed == ("hk_removed_legacy_eval",)
    assert check_res.duplicate_tools_removed == ("hk_rules_manifest",)
    # --check leaves disk untouched
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == mutated

    apply_res = sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=base)
    assert apply_res.changed is True
    assert apply_res.extra_tools_removed == ("hk_removed_legacy_eval",)
    assert apply_res.duplicate_tools_removed == ("hk_rules_manifest",)
    repaired = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "hk_removed_legacy_eval" not in repaired
    assert repaired.count("`hk_rules_manifest`") == 1
    assert sdc.sync_repo_docs(repo_root=tmp_path, check=True, counts=base).changed is False


def test_markdown_parser_handles_indented_links_crlf_and_pack_markers(tmp_path: Path) -> None:
    base = sdc.compute_live_counts(REPO_ROOT)
    _copy_docs(tmp_path, eol="\r\n")
    sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=base)
    readme_text = (tmp_path / "README.md").read_bytes().decode("utf-8")
    assert "\r\n" in readme_text

    # Test leading comment with no space after `|`, renamed link in first cell (no fallback prefix match),
    # and trailing pack marker at end of the MCP Tools cell.
    marked = readme_text.replace(
        "| **2026 Fund,",
        "|<!-- row -->[Renamed Funds Row](https://example.com),",
        1,
    ).replace(
        "`hk_cap637_lpf_ofc_eval` |",
        "`hk_cap637_lpf_ofc_eval` <!-- tool-pack:funds --> |",
        1,
    )
    (tmp_path / "README.md").write_bytes(marked.encode("utf-8"))

    augmented = sdc.DocCounts(
        total_tools=base.total_tools + 1,
        meta_tools=base.meta_tools,
        domain_tools=base.domain_tools + 1,
        core_tools=base.core_tools,
        plugin_tools=base.plugin_tools + 1,
        plugin_modules=base.plugin_modules + 1,
        domain_packs=base.domain_packs,
        fact_schedules=base.fact_schedules,
        total_vectors=base.total_vectors,
        lean_theorems=base.lean_theorems,
        live_tools=base.live_tools + ("hk_marked_fund_eval",),
        meta_tool_names=base.meta_tool_names,
        tool_packs={**base.tool_packs, "hk_marked_fund_eval": "funds"},
    )
    res = sdc.sync_repo_docs(repo_root=tmp_path, check=False, counts=augmented)
    assert res.changed is True
    assert res.missing_tools_added == ("hk_marked_fund_eval",)

    raw_after = (tmp_path / "README.md").read_bytes()
    assert b"\r\n" in raw_after
    assert b"\n" not in raw_after.replace(b"\r\n", b"")
    text_after = raw_after.decode("utf-8").replace("\r\n", "\n")
    rows = _parse_readme_table_tools_by_row(text_after)
    funds_key = next(k for k in rows if "Renamed Funds Row" in k)
    assert "hk_marked_fund_eval" in rows[funds_key]
    assert "`hk_cap637_lpf_ofc_eval`, `hk_marked_fund_eval` <!-- tool-pack:funds --> |" in text_after


def test_count_fact_schedules_accepts_list_fragment_and_rejects_duplicates(tmp_path: Path) -> None:
    facts_dir = tmp_path / "facts"
    pins_dir = facts_dir / "pins"
    pins_dir.mkdir(parents=True)
    (facts_dir / "lock.json").write_text(
        json.dumps({"pins": [{"file": "facts/a.json"}]}),
        encoding="utf-8",
    )
    (pins_dir / "list_frag.json").write_text(
        json.dumps([{"file": "facts/b.json"}, {"file": "facts/c.json"}]),
        encoding="utf-8",
    )
    (pins_dir / "single_frag.json").write_text(
        json.dumps({"file": "facts/d.json"}),
        encoding="utf-8",
    )
    assert sdc._count_fact_schedules(tmp_path) == 4

    (pins_dir / "dup_frag.json").write_text(
        json.dumps([{"file": "facts/a.json"}]),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate fact pin entry"):
        sdc._count_fact_schedules(tmp_path)


def test_mixed_checkout_repo_root_and_missing_anchor_exit_2(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Real compute_live_counts rejects a --repo-root outside the already-imported mcp_server checkout
    _copy_docs(tmp_path, eol="\n")
    assert sdc.main(["--check", "--repo-root", str(tmp_path)]) == 2

    counts = sdc.compute_live_counts(REPO_ROOT)
    (tmp_path / "AGENTS.md").write_text("# Broken AGENTS\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(sdc, "compute_live_counts", lambda _root=REPO_ROOT: counts)
    assert sdc.main(["--check", "--repo-root", str(tmp_path)]) == 2
