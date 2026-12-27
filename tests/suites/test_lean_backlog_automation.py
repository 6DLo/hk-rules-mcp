"""Tests for automated Lean 4 backlog issue sync on push to main (open-PR dedup, --write-pages, and --github-output)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
import scripts.sync_backlog_issues as sync_backlog  # noqa: E402


def _sample_lean_roadmap() -> dict[str, Any]:
    return {
        "version": "0.1.0",
        "repository": "https://github.com/DUCKJAIII/hk-rules-mcp",
        "pillars": [
            {"id": "securities", "name_en": "Securities & Market Rules", "name_zh": "證券及市場規則"},
            {"id": "tax", "name_en": "Taxation & Revenue", "name_zh": "稅務與扣稅"},
            {"id": "employment", "name_en": "Employment & Payroll", "name_zh": "僱傭與薪酬"},
        ],
        "modules": [
            {
                "id": "hkex_ch14a_connected",
                "pillar": "securities",
                "cap": "HKEX MB Ch. 14A",
                "effective": "2024-06-11",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "HKEX Chapter 14A Connected Transactions",
                "title_zh": "港交所第 14A 章關連交易",
                "summary_en": "Evaluates 0.1% / 1% / 5% connected-person de minimis gates.",
                "summary_zh": "評估第 14A 章關連交易豁免門檻。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_hkex_ch14a_connected_eval",
            },
            {
                "id": "cap112_rd_patent_box",
                "pillar": "tax",
                "cap": "Cap. 112 Sch. 45 & Sch. 17FD",
                "effective": "2024-07-05",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Cap. 112 R&D Super-Deduction & Patent Box",
                "title_zh": "《稅務條例》研發超級扣稅及專利盒",
                "summary_en": "Computes Schedule 45 R&D super-deductions and Schedule 17FD 5% Patent Box nexus.",
                "summary_zh": "計算研發扣稅及專利盒關聯比率。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_rd_patent_box_eval",
            },
            {
                "id": "cap57_sickness_maternity_paternity",
                "pillar": "employment",
                "cap": "Cap. 57 Pts. III, IIIA & V",
                "effective": "2020-12-11",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Cap. 57 Sickness, Maternity & Paternity Pay",
                "title_zh": "《僱傭條例》疾病津貼、產假及侍產假薪酬",
                "summary_en": "Computes 4/5ths ADW sickness, maternity HK$80k cap, and 5-day paternity pay.",
                "summary_zh": "計算疾病津貼、產假及侍產假五分之四薪酬。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_sickness_parental_leave_eval",
            },
        ],
    }


def test_lean4_spec_includes_draft_pr_first_and_lean_audit_write_kinds() -> None:
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    assert len(specs) == 3
    for sp in specs:
        sync_backlog.validate_issue_spec_hygiene(sp)
        assert "Open a Draft PR (`Closes #<issue>`) early" in sp["body"]
        assert "no need to wait for issue assignment before starting" in sp["body"]
        assert "python3 scripts/lean_audit.py --write-kinds" in sp["body"]
        assert "hk_rules_mcp/lean_kinds/" in sp["body"]
        assert ".lake/build/ChecksGen.lean" in sp["body"]
        assert "def cliCommands" in sp["body"]


def test_skip_open_lean_prs_avoids_duplicate_issues_without_polluting_overlay(tmp_path: Path) -> None:
    rm_path = tmp_path / "roadmap.json"
    ov_path = tmp_path / "roadmap_issues.json"
    gh_out = tmp_path / "github_output.txt"
    rm_path.write_text(json.dumps(_sample_lean_roadmap(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ov_path.write_text(json.dumps({"schema_version": "1.0.0", "issues": {}}, indent=2) + "\n", encoding="utf-8")

    remote_items: list[dict[str, Any]] = [
        # 1. Open Lean 4 PR covering hkex_ch14a_connected -> must skip creation AND must NOT write #139 to overlay
        {
            "number": 139,
            "state": "open",
            "title": "feat(lean): prove Wave 3A HKEX Ch. 14A & Cap. 622",
            "body": "Adds `HKRules/Rules/HKEX/Ch14AConnected.lean` paired with `hk_rules_mcp/rules/hkex_ch14a_connected.py`.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/139"},
        },
        # 2. Open pure-Python PR whose CI summary mentions Lean 4.36.0 jobs -> must NOT false-positive skip cap112_rd_patent_box
        {
            "number": 160,
            "state": "open",
            "title": "feat(rules): add Wave 4 Python Tier 2 statutory plugins (#150)",
            "body": "Adds `hk_rules_mcp/rules/cap112_rd_patent_box.py`. Verified 111/111 Lean 4.36.0 jobs pass.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/160"},
        },
        # 3. Closed unmerged Lean PR -> must NOT block issue creation when stages.lean4 remains open
        {
            "number": 130,
            "state": "closed",
            "title": "feat(lean): WIP draft for cap112_rd_patent_box",
            "body": "WIP `HKRules/Rules/IRD/RdPatentBox.lean` for `cap112_rd_patent_box`.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/130"},
        },
        # 4. Existing live Lean 4 issue for cap57_sickness_maternity_paternity -> matched to #161
        {
            "number": 161,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Cap. 57 Sickness & Parental Leave Proofs (cap57_sickness_maternity_paternity)",
            "body": "<!-- hk-rules-backlog: cap57_sickness_maternity_paternity:lean4 -->\nVoluntary MIT proof.",
        },
    ]

    created_specs: list[dict[str, Any]] = []
    pages_rebuilt: list[bool] = []

    def fake_create(_repo: str, spec: dict[str, Any]) -> int:
        created_specs.append(spec)
        new_num = 163
        remote_items.append(
            {
                "number": new_num,
                "state": "open",
                "author_association": "OWNER",
                "title": spec["title"],
                "body": spec["body"],
            }
        )
        return new_num

    res = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        track="lean4",
        apply=True,
        write_pages=True,
        skip_open_lean_prs=True,
        pacing_seconds=0,
        fetch_issues_fn=lambda _r: list(remote_items),
        create_issue_fn=fake_create,
        emit_pages_fn=lambda: pages_rebuilt.append(True),
    )

    assert res["matched"] == {("cap57_sickness_maternity_paternity", "lean4"): 161}
    assert res["skipped_open_prs"] == {("hkex_ch14a_connected", "lean4"): 139}
    assert res["created"] == {("cap112_rd_patent_box", "lean4"): 163}
    assert res["remaining_uncreated"] == 0
    assert res["overlay_changed"] is True
    assert pages_rebuilt == [True]

    saved_overlay = json.loads(ov_path.read_text(encoding="utf-8"))
    assert saved_overlay == {
        "schema_version": "1.0.0",
        "issues": {
            "cap112_rd_patent_box": {"lean_issue": 163},
            "cap57_sickness_maternity_paternity": {"lean_issue": 161},
        },
    }
    assert "hkex_ch14a_connected" not in saved_overlay["issues"]

    sync_backlog.write_github_output(gh_out, res)
    out_lines = dict(line.split("=", 1) for line in gh_out.read_text(encoding="utf-8").strip().splitlines())
    assert out_lines == {
        "matched_count": "1",
        "created_count": "1",
        "skipped_open_pr_count": "1",
        "overlay_changed": "true",
        "created_issues": "#163",
    }

    # Immediate re-run with open PR #139 still open produces overlay_changed=False and 0 creations/page rebuilds
    pages_rebuilt.clear()
    res2 = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        track="lean4",
        apply=True,
        write_pages=True,
        skip_open_lean_prs=True,
        pacing_seconds=0,
        fetch_issues_fn=lambda _r: list(remote_items),
        create_issue_fn=fake_create,
        emit_pages_fn=lambda: pages_rebuilt.append(True),
    )
    assert res2["created"] == {}
    assert res2["skipped_open_prs"] == {("hkex_ch14a_connected", "lean4"): 139}
    assert res2["overlay_changed"] is False
    assert pages_rebuilt == []


def test_grouped_multi_marker_lean_issue_reconciles_all_tagged_modules() -> None:
    grouped_issue = [
        {
            "number": 180,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Wave 4 Securities & Competition Proofs",
            "body": (
                "<!-- hk-rules-backlog: hkex_ch14a_connected:lean4 -->\n"
                "<!-- hk-rules-backlog: cap112_rd_patent_box:lean4 -->\n"
                "Grouped voluntary MIT proof scope.\n"
            ),
        }
    ]
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    matched, to_create = sync_backlog.match_existing_issues(specs, grouped_issue)
    assert matched == {
        ("hkex_ch14a_connected", "lean4"): 180,
        ("cap112_rd_patent_box", "lean4"): 180,
    }
    assert [sp["module_id"] for sp in to_create] == ["cap57_sickness_maternity_paternity"]


def test_find_open_lean_pr_modules_avoids_false_positives_and_matches_parity_tests() -> None:
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    items: list[dict[str, Any]] = [
        # Non-proof PRs with substring traps ("improve ", "approve ") and prose HKRules/ mentions
        {
            "number": 201,
            "state": "open",
            "title": "fix: improve cap112_rd_patent_box validation",
            "body": "See HKRules/ architecture notes.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/201"},
        },
        {
            "number": 202,
            "state": "open",
            "title": "chore(roadmap,ci): sync Tier 3 & Wave 3 roadmap",
            "body": "Mentions HKRules/Rules/IRD/RdPatentBox.lean and cap112_rd_patent_box.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/202"},
        },
        {
            "number": 203,
            "state": "open",
            "title": "fix(security): harden Lean 4 kernel/CLI parsers",
            "body": "Updates parser handling near cap112_rd_patent_box and HKRules/Main.lean.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/203"},
        },
        {
            "number": 204,
            "state": "open",
            "title": "feat: approve wording for cap112_rd_patent_box",
            "body": "Copy edit only.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/204"},
        },
        # Valid Lean4 PR (no space) referencing only test_<mod_id>_lean_parity.py
        {
            "number": 205,
            "state": "open",
            "title": "feat(cap57): lean4 formalization",
            "body": "Adds tests/suites/test_cap57_sickness_maternity_paternity_lean_parity.py.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/205"},
        },
    ]
    covered = sync_backlog.find_open_lean_pr_modules(specs, items)
    assert covered == {("cap57_sickness_maternity_paternity", "lean4"): 205}


def test_run_sync_does_not_create_empty_overlay_when_all_specs_skipped(tmp_path: Path) -> None:
    rm_path = tmp_path / "roadmap.json"
    ov_path = tmp_path / "roadmap_issues.json"
    rm = _sample_lean_roadmap()
    rm["modules"] = [rm["modules"][0]]
    rm_path.write_text(json.dumps(rm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    remote_items = [
        {
            "number": 139,
            "state": "open",
            "title": "feat(lean): prove HKEX Ch. 14A",
            "body": "Adds HKRules/Rules/HKEX/Ch14AConnected.lean for hkex_ch14a_connected.",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/139"},
        }
    ]
    res = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        track="lean4",
        apply=True,
        skip_open_lean_prs=True,
        pacing_seconds=0,
        fetch_issues_fn=lambda _r: remote_items,
        create_issue_fn=lambda _r, _s: pytest.fail("should not create issue"),
    )
    assert res["skipped_open_prs"] == {("hkex_ch14a_connected", "lean4"): 139}
    assert res["overlay_changed"] is False
    assert not ov_path.exists()


def test_fetch_github_issues_falls_back_to_urllib_on_gh_timeout_and_clears_empty_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_env: dict[str, str] = {}
    seen_headers: dict[str, str] = {}

    monkeypatch.setenv("GH_TOKEN", "ambient-gh-token")
    monkeypatch.setenv("GITHUB_TOKEN", "ambient-github-token")
    monkeypatch.setattr(sync_backlog.shutil, "which", lambda _name: "/usr/bin/gh")

    def fake_run(cmd: list[str], **kwargs: Any) -> Any:
        assert kwargs.get("encoding") == "utf-8"
        seen_env.update(kwargs.get("env") or {})
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=45)

    class FakeResp:
        def __enter__(self) -> "FakeResp":
            return self

        def __exit__(self, *_args: Any) -> bool:
            return False

        def read(self) -> bytes:
            return b'[{"number": 42, "state": "open", "title": "test \\u4e2d\\u6587"}]'

    def fake_urlopen(req: Any, timeout: int = 20) -> FakeResp:
        seen_headers.update(dict(req.header_items()))
        return FakeResp()

    monkeypatch.setattr(sync_backlog.subprocess, "run", fake_run)
    monkeypatch.setattr(sync_backlog.urllib.request, "urlopen", fake_urlopen)

    items = sync_backlog.fetch_github_issues("DUCKJAIII/hk-rules-mcp", token="")
    assert len(items) == 1
    assert items[0]["number"] == 42
    assert "GH_TOKEN" not in seen_env
    assert "GITHUB_TOKEN" not in seen_env
    assert "Authorization" not in seen_headers


def test_sync_lean_backlog_workflow_contract() -> None:
    wf_path = REPO_ROOT / ".github" / "workflows" / "sync-lean-backlog.yml"
    assert wf_path.is_file()
    text = wf_path.read_text(encoding="utf-8")

    # Concurrency guard and safe defaults
    assert "group: sync-lean-backlog" in text
    assert "cancel-in-progress: false" in text

    # All GitHub Actions uses: references must be pinned to 40-char commit SHAs
    uses_refs = re.findall(r"^\s*(?:-\s*)?uses:\s*(\S+)", text, flags=re.MULTILINE)
    assert len(uses_refs) >= 5
    for ref in uses_refs:
        assert re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+@[0-9a-f]{40}", ref), f"Unpinned action: {ref}"

    # Both checkouts must disable persisted credentials, and run: blocks must not interpolate ${{ ... }}
    assert text.count("persist-credentials: false") >= 2
    in_run = False
    run_indent = 0
    for line in text.splitlines():
        m_run = re.match(r"^(\s*)run:\s*\|?\s*(.*)$", line)
        if m_run:
            in_run = True
            run_indent = len(m_run.group(1))
            assert "${{" not in m_run.group(2), f"Expression interpolation in run line: {line}"
            continue
        if in_run:
            if line.strip() and len(line) - len(line.lstrip()) <= run_indent:
                in_run = False
            else:
                assert "${{" not in line, f"Expression interpolation in run block: {line}"

    # Expected synchronizer flags & PR-only branch delivery (no --write-pages, push only to chore/sync-lean-backlog)
    assert "--skip-open-lean-prs" in text
    assert '--github-output "$GITHUB_OUTPUT"' in text
    assert "--write-pages" not in text
    push_lines = [ln.strip() for ln in text.splitlines() if re.search(r"\bgit\s+push\b", ln)]
    assert push_lines
    for ln in push_lines:
        assert re.fullmatch(r"git push --force origin chore/sync-lean-backlog", ln), f"Unexpected git push: {ln}"


def test_lean4_fallback_excludes_paired_python_and_dual_track_issues() -> None:
    rm = {
        "version": "0.1.0",
        "repository": "https://github.com/DUCKJAIII/hk-rules-mcp",
        "pillars": [{"id": "employment", "name_en": "Employment & Payroll", "name_zh": "僱傭與薪酬"}],
        "modules": [
            {
                "id": "cap57_eoy_deductions_wages",
                "pillar": "employment",
                "cap": "Cap. 57 Pt. IIA & s. 32",
                "effective": "2026-01-18",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Cap. 57 End-of-Year Payment & Deductions",
                "title_zh": "《僱傭條例》年終酬金及扣薪",
                "summary_en": "Evaluates end-of-year payment, wage deduction ceilings, and late wages.",
                "summary_zh": "評估年終酬金、扣薪上限及欠薪。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_cap57_eoy_deductions_eval",
            }
        ],
    }
    overlay = {"schema_version": "1.0.0", "issues": {"cap57_eoy_deductions_wages": {"issue": 171}}}
    specs = sync_backlog.collect_backlog_specs(rm, overlay)
    assert len(specs) == 1
    assert specs[0]["paired_python_issue"] == 171

    remote_issues = [
        {
            "number": 171,
            "state": "closed",
            "author_association": "OWNER",
            "title": (
                "[Help Wanted] Cap. 57 Part IIA End-of-Year Payment & s. 32 "
                "Wage-Deduction Dual/50% Ceilings Evaluator (Python + Lean 4)"
            ),
            "body": "Chapter ID: `cap57_eoy_deductions_wages`, tool `hk_cap57_eoy_deductions_eval`.",
        }
    ]
    matched, to_create = sync_backlog.match_existing_issues(specs, remote_issues)
    assert matched == {}
    assert [(sp["module_id"], sp["track"]) for sp in to_create] == [("cap57_eoy_deductions_wages", "lean4")]


def test_lean4_fallback_rejects_dual_track_without_pairing_but_keeps_lean_only_issue() -> None:
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    specs = [sp for sp in specs if sp["module_id"] in {"hkex_ch14a_connected", "cap112_rd_patent_box"}]
    assert all("paired_python_issue" not in sp for sp in specs)

    remote_issues = [
        # Dual-track issue with no paired_python_issue recorded -> must NOT match hkex_ch14a_connected
        {
            "number": 199,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] HKEX Ch. 14A Connected Transactions (Python + Lean 4)",
            "body": "Targets `hkex_ch14a_connected` and `hk_hkex_ch14a_connected_eval`.",
        },
        # Legacy markerless Lean-only issue (like #72) -> must STILL match cap112_rd_patent_box
        {
            "number": 72,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Formal Reconciliation Proofs for cap112_rd_patent_box",
            "body": "Formalize `hk_rd_patent_box_eval` in pure Lean 4.36.0.",
        },
    ]
    matched, to_create = sync_backlog.match_existing_issues(specs, remote_issues)
    assert matched == {("cap112_rd_patent_box", "lean4"): 72}
    assert [(sp["module_id"], sp["track"]) for sp in to_create] == [("hkex_ch14a_connected", "lean4")]


def test_match_existing_issues_rejects_untrusted_and_malformed_marker_spoofs() -> None:
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    remote_issues: list[dict[str, Any]] = [
        # Untrusted Pass 1 marker spoof
        {
            "number": 901,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "spammer"},
            "labels": [],
            "title": "Spoofed marker issue",
            "body": (
                "<!-- hk-rules-backlog: hkex_ch14a_connected:lean4 -->\n"
                "<!-- hk-rules-backlog: cap112_rd_patent_box:lean4 -->\n"
            ),
        },
        # Untrusted Pass 2 legacy title fallback spoof
        {
            "number": 902,
            "state": "open",
            "author_association": "FIRST_TIME_CONTRIBUTOR",
            "user": {"login": "spammer"},
            "labels": [{"name": "bug"}],
            "title": "Lean 4 cap57_sickness_maternity_paternity spoof",
            "body": "cap57_sickness_maternity_paternity",
        },
        # Malformed issue missing trust metadata (fail-closed)
        {
            "number": 903,
            "state": "open",
            "title": "Missing trust metadata",
            "body": "<!-- hk-rules-backlog: hkex_ch14a_connected:lean4 -->",
        },
        # Trusted via github-actions[bot] login
        {
            "number": 904,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "github-actions[bot]"},
            "labels": [],
            "title": "[Help Wanted] Lean 4 (cap112_rd_patent_box)",
            "body": "<!-- hk-rules-backlog: cap112_rd_patent_box:lean4 -->",
        },
        # Untrusted issue carrying auto-applied issue-form labels -> MUST be rejected
        {
            "number": 905,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "contributor"},
            "labels": [{"name": "help wanted"}, {"name": "good first issue"}],
            "title": "[Help Wanted] Lean 4 (cap57_sickness_maternity_paternity)",
            "body": "<!-- hk-rules-backlog: cap57_sickness_maternity_paternity:lean4 -->",
        },
        # Trusted via COLLABORATOR association
        {
            "number": 906,
            "state": "open",
            "author_association": "COLLABORATOR",
            "user": {"login": "maintainer"},
            "labels": [],
            "title": "[Help Wanted] Lean 4 (cap57_sickness_maternity_paternity)",
            "body": "<!-- hk-rules-backlog: cap57_sickness_maternity_paternity:lean4 -->",
        },
    ]
    matched, to_create = sync_backlog.match_existing_issues(specs, remote_issues)
    assert matched == {
        ("cap112_rd_patent_box", "lean4"): 904,
        ("cap57_sickness_maternity_paternity", "lean4"): 906,
    }
    assert [(sp["module_id"], sp["track"]) for sp in to_create] == [("hkex_ch14a_connected", "lean4")]


def test_find_open_lean_pr_modules_caps_untrusted_pr_spam() -> None:
    specs = sync_backlog.collect_backlog_specs(_sample_lean_roadmap(), {})
    # 1. Broad spam PR mentioning 5 modules is caught via all_module_ids even when specs (to_create) has only 2
    two_specs = [sp for sp in specs if sp["module_id"] in {"hkex_ch14a_connected", "cap112_rd_patent_box"}]
    spam_items: list[dict[str, Any]] = [
        {
            "number": 910,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "spammer"},
            "title": "feat(lean4): spam all modules",
            "body": "hkex_ch14a_connected cap112_rd_patent_box cap57_sickness_maternity_paternity mod_extra_1 mod_extra_2",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/910"},
        },
    ]
    assert (
        sync_backlog.find_open_lean_pr_modules(
            two_specs,
            spam_items,
            all_module_ids={
                "hkex_ch14a_connected",
                "cap112_rd_patent_box",
                "cap57_sickness_maternity_paternity",
                "mod_extra_1",
                "mod_extra_2",
            },
        )
        == {}
    )

    # 2. Per-author cap across multiple PRs by same untrusted login (2 + 1 -> 2nd PR dropped)
    multi_pr_items: list[dict[str, Any]] = [
        {
            "number": 911,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "contributor"},
            "title": "feat(lean4): two modules",
            "body": "hkex_ch14a_connected cap112_rd_patent_box",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/911"},
        },
        {
            "number": 912,
            "state": "open",
            "author_association": "NONE",
            "user": {"login": "Contributor"},
            "title": "feat(cap57): third module same author",
            "body": "cap57_sickness_maternity_paternity",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/912"},
        },
        # 3. Trusted maintainer PR takes precedence over earlier untrusted PR on overlapping spec
        {
            "number": 920,
            "state": "open",
            "author_association": "OWNER",
            "title": "feat(lean4): official cap112 proof",
            "body": "cap112_rd_patent_box",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/920"},
        },
    ]
    covered = sync_backlog.find_open_lean_pr_modules(specs, multi_pr_items)
    assert covered == {
        ("hkex_ch14a_connected", "lean4"): 911,
        ("cap112_rd_patent_box", "lean4"): 920,
    }
