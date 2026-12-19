"""End-to-end verification of compiled editorial GitHub Pages (`docs/`) and Node BigInt parity."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.emit_pages import _replace_marker, build_outputs, validate_compiled_outputs  # noqa: E402
from server.mcp_server import execute_tool  # noqa: E402


def test_emit_pages_zero_drift_and_clean_terminology() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "emit_pages.py"), "--check"],
        cwd=str(REPO_ROOT),
        text=True,
        capture_output=True,
        check=True,
    )
    assert "PASS: docs/" in proc.stdout

    outputs = build_outputs()
    validate_compiled_outputs(outputs)

    index_html = outputs["index.html"]
    llms_txt = outputs["llms.txt"]
    llms_full = outputs["llms-full.txt"]
    site_css = outputs["site.css"]
    verifier_js = outputs["verifier.js"]

    # Never leak unfunded bounty wording into public pages or machine indexes
    forbidden_term = "bou" + "nty"
    for name, body in (
        ("index.html", index_html),
        ("site.css", site_css),
        ("verifier.js", verifier_js),
        ("llms.txt", llms_txt),
        ("llms-full.txt", llms_full),
    ):
        assert forbidden_term not in body.lower(), f"Forbidden paid terminology found in compiled docs/{name}"

    for kw in (
        "香港印花稅計算機",
        "468",
        "連續性合約",
        "薪俸稅",
        "兩級制利得稅",
        "高才通",
        "優才計劃",
        "星期六",
        "?tool=stamp",
        "?tool=emp468",
        "?tool=tax",
        "?tool=visa",
        "?tool=deadline",
        "#agent-receipt-json",
    ):
        assert kw in llms_txt, f"Missing bilingual/deep-link keyword {kw!r} in compiled llms.txt"
        assert kw in llms_full, f"Missing bilingual/deep-link keyword {kw!r} in compiled llms-full.txt"

    for panel_id in ("panel-stamp", "panel-emp468", "panel-tax", "panel-visa", "panel-deadline", "agent-receipt-json"):
        assert f'id="{panel_id}"' in index_html


def test_browser_js_bigint_matches_python_engine_across_all_5_tools(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        return

    verifier_js = build_outputs()["verifier.js"]
    verifier_tmp = tmp_path / "verifier.js"
    verifier_tmp.write_text(verifier_js, encoding="utf-8")
    subprocess.run([node_bin, "--check", str(verifier_tmp)], check=True, timeout=10)
    script_body = verifier_js.split("\nlet activeTool =", 1)[0]
    harness = (
        script_body
        + """
const out = {
  t01: evalStampReceipt("residential", "105000000", "2026-06-15", "0").duty_cents,
  t02: evalStampReceipt("non_residential", "110000000", "2026-09-01", "0").duty_cents,
  t03: evalStampReceipt("residential", "110000005", "2026-04-10", "0").duty_cents,
  t04: evalStampReceipt("residential", "4600000", "2026-07-01", "0").duty_cents,
  t05: evalEmp468Receipt("10,10,50,20", "2026-01-31", 0).is_continuous_contract,
  t06: evalEmp468Receipt("20,20,18,10", "2026-01-31", 0).is_continuous_contract,
  t07: evalEmp468Receipt("17.5,17.5,17.5,17.5", "2026-01-17", 0).is_continuous_contract,
  tax_sal: evalTaxReceipt("salaries", "600000", "30000", "0", "132000", "1").tax_payable_cents,
  tax_corp: evalTaxReceipt("profits_corp", "3000000", "0", "0", "0", "1").tax_payable_cents,
  visa_ttps: evalVisaReceipt("ttps", "2800000", "0", "0", 0, "1", 0).initial_stay_months,
  visa_qmas: evalVisaReceipt("qmas", "0", "0", "0", 0, "1", 6).eligible,
  dl_sat: evalDeadlineReceipt("cap622_nar1", "2026-05-02", "2026-06-15", "private", "").fee_cents,
  dl_xmas: evalDeadlineReceipt("cap622_nar1", "2026-11-13", "2026-12-28", "private", "").fee_cents,
  stamp_pre2025_ok: evalStampReceipt("residential", "3500000", "2024-06-01", "0").ok,
  stamp_cutoff_ok: evalStampReceipt("residential", "3500000", "2025-02-26", "0").duty_cents,
};
process.stdout.write(JSON.stringify(out));
"""
    )
    proc = subprocess.run([node_bin, "-e", harness], text=True, capture_output=True, check=True, timeout=10)
    js_out = json.loads(proc.stdout)

    expected = {
        "t01": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 10_500_000_000, "execution_date": "2026-06-15"})["duty_cents"],
        "t02": execute_tool("hk_stamp_duty_eval", {"instrument_type": "non_residential", "consideration_cents": 11_000_000_000, "execution_date": "2026-09-01"})["duty_cents"],
        "t03": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 11_000_000_500, "execution_date": "2026-04-10"})["duty_cents"],
        "t04": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 460_000_000, "execution_date": "2026-07-01"})["duty_cents"],
        "t05": False,
        "t06": True,
        "t07": False,
        "tax_sal": execute_tool("hk_tax_eval", {"tax_type": "salaries", "gross_or_profits_cents": 60_000_000, "mpf_paid_cents": 3_000_000, "allowances_cents": 13_200_000})["tax_payable_cents"],
        "tax_corp": execute_tool("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": 300_000_000, "two_tier_elected": True})["tax_payable_cents"],
        "visa_ttps": execute_tool("hk_visa_eval", {"scheme": "ttps", "annual_income_cents": 280_000_000})["initial_stay_months"],
        "visa_qmas": execute_tool("hk_visa_eval", {"scheme": "qmas", "qmas_prerequisites_all_met": True, "qmas_criteria_flags": [True] * 6 + [False] * 6})["eligible"],
        "dl_sat": execute_tool("hk_deadline_penalty_eval", {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15", "company_category": "private"})["fee_cents"],
        "dl_xmas": execute_tool("hk_deadline_penalty_eval", {"regime": "cap622_nar1", "anchor_date": "2026-11-13", "submission_date": "2026-12-28", "company_category": "private"})["fee_cents"],
        "stamp_pre2025_ok": False,
        "stamp_cutoff_ok": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 350_000_000, "execution_date": "2025-02-26"})["duty_cents"],
    }
    assert js_out == expected


def test_modular_dropin_pins_vectors_and_decoupled_docs_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Parallel PRs can add facts/pins/*.json and vectors/suites/*.json without touching docs/index.html."""
    import scripts.emit_pages as emit_mod
    import server.mcp_server as mcp_mod
    from tests.test_mcp_e2e import load_official_vectors

    facts_tmp = tmp_path / "facts"
    pins_tmp = facts_tmp / "pins"
    pins_tmp.mkdir(parents=True)
    for fpath in (REPO_ROOT / "facts").glob("*.json"):
        shutil.copy2(fpath, facts_tmp / fpath.name)

    new_fact_rel = "facts/_ci_smoke_module.json"
    raw = b'{"module":"ci_smoke"}\n'
    (facts_tmp / "_ci_smoke_module.json").write_bytes(raw)
    (pins_tmp / "ci_smoke.json").write_text(
        json.dumps(
            [
                {
                    "file": new_fact_rel,
                    "upstream_url": "https://www.gov.hk/en/residents/taxes/",
                    "retrieved_date": "2026-12-13",
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "bytes": len(raw),
                }
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(mcp_mod, "FACTS_DIR", facts_tmp)
    monkeypatch.setattr(mcp_mod, "LOCK_PATH", facts_tmp / "lock.json")
    monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)

    merged_lock = mcp_mod.load_lock()
    assert any(p["file"] == new_fact_rel for p in merged_lock["pins"])

    # Duplicate pin detection
    (pins_tmp / "zz_duplicate.json").write_text(
        json.dumps(
            {
                "file": new_fact_rel,
                "upstream_url": "https://www.gov.hk/en/residents/taxes/",
                "retrieved_date": "2026-12-13",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
    with pytest.raises(ValueError, match="Duplicate fact pin"):
        mcp_mod.load_lock()
    (pins_tmp / "zz_duplicate.json").unlink()

    # Path traversal rejection
    (pins_tmp / "zz_bad_path.json").write_text(
        json.dumps(
            {
                "file": "facts/../secrets.json",
                "upstream_url": "https://www.gov.hk/en/residents/taxes/",
                "retrieved_date": "2026-12-13",
                "sha256": hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
    with pytest.raises(ValueError, match="traversal"):
        mcp_mod.load_lock()
    (pins_tmp / "zz_bad_path.json").unlink()

    # Decoupled docs/ check passes on stale disk docs/ while --check-disk fails
    docs_tmp = tmp_path / "docs"
    shutil.copytree(REPO_ROOT / "docs", docs_tmp)
    monkeypatch.setattr(mcp_mod, "_LOCK_CACHE", None)
    monkeypatch.setattr(emit_mod, "DOCS_DIR", docs_tmp)

    compiled = emit_mod.build_outputs()
    assert new_fact_rel in compiled["index.html"]
    assert compiled["index.html"] != (docs_tmp / "index.html").read_text(encoding="utf-8")

    monkeypatch.setattr(sys, "argv", ["emit_pages.py", "--check"])
    assert emit_mod.main() == 0
    captured = capsys.readouterr()
    assert "disk sync deferred" in captured.out

    monkeypatch.setattr(sys, "argv", ["emit_pages.py", "--check-disk"])
    assert emit_mod.main() == 1
    capsys.readouterr()

    # Modular vector suite discovery + execution
    vectors_tmp = tmp_path / "vectors"
    suites_tmp = vectors_tmp / "suites"
    suites_tmp.mkdir(parents=True)
    shutil.copy2(REPO_ROOT / "vectors" / "official_test_vectors.json", vectors_tmp / "official_test_vectors.json")
    (suites_tmp / "ci_smoke.json").write_text(
        json.dumps(
            {
                "vectors": [
                    {
                        "id": "ci_dropin_suite_smoke_4m_stamp",
                        "tool": "hk_stamp_duty_eval",
                        "input": {
                            "instrument_type": "residential",
                            "consideration_cents": 400_000_000,
                            "execution_date": "2026-06-01",
                        },
                        "expect": {"duty_cents": 10_000},
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    loaded = load_official_vectors(vectors_tmp)
    smoke_vec = next(v for v in loaded if v["id"] == "ci_dropin_suite_smoke_4m_stamp")
    res = execute_tool(smoke_vec["tool"], smoke_vec["input"])
    assert res["ok"] is True
    assert res["duty_cents"] == smoke_vec["expect"]["duty_cents"]


def test_emit_pages_marker_and_roadmap_hardening(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.emit_pages as emit_mod

    # 1. _replace_marker rejects payloads embedding start/end marker tags
    doc = "prefix <!-- BEGIN_X -->old<!-- END_X --> suffix"
    with pytest.raises(ValueError, match="Marker payload"):
        _replace_marker(doc, "<!-- BEGIN_X -->", "<!-- END_X -->", "evil <!-- END_X -->")
    with pytest.raises(ValueError, match="Marker payload"):
        _replace_marker(doc, "<!-- BEGIN_X -->", "<!-- END_X -->", "<!-- BEGIN_X --> evil")

    # 2. build_roadmap_board_html rejects non-GitHub / javascript: URLs and non-int PR/issue
    base_roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))

    bad_url_rm = json.loads(json.dumps(base_roadmap))
    bad_url_rm["repository"] = "javascript:alert(1)"
    bad_rm_path = tmp_path / "roadmap_bad_url.json"
    bad_rm_path.write_text(json.dumps(bad_url_rm), encoding="utf-8")
    monkeypatch.setattr(emit_mod, "ROADMAP_PATH", bad_rm_path)
    with pytest.raises(ValueError, match="Invalid repository URL"):
        emit_mod.build_roadmap_board_html()

    bad_pr_rm = json.loads(json.dumps(base_roadmap))
    target_pr_mod = next((m for m in bad_pr_rm["modules"] if m.get("status") != "live"), bad_pr_rm["modules"][-1])
    target_pr_mod["status"] = "in_review"
    target_pr_mod["pr"] = "18' onclick='alert(1)"
    bad_pr_path = tmp_path / "roadmap_bad_pr.json"
    bad_pr_path.write_text(json.dumps(bad_pr_rm), encoding="utf-8")
    monkeypatch.setattr(emit_mod, "ROADMAP_PATH", bad_pr_path)
    with pytest.raises(ValueError, match="positive integer"):
        emit_mod.build_roadmap_board_html()

    bad_issue_rm = json.loads(json.dumps(base_roadmap))
    target_issue_mod = next((m for m in bad_issue_rm["modules"] if m.get("status") != "live"), bad_issue_rm["modules"][-1])
    target_issue_mod["status"] = "open"
    target_issue_mod["issue"] = True
    bad_issue_path = tmp_path / "roadmap_bad_issue.json"
    bad_issue_path.write_text(json.dumps(bad_issue_rm), encoding="utf-8")
    monkeypatch.setattr(emit_mod, "ROADMAP_PATH", bad_issue_path)
    with pytest.raises(ValueError, match="positive integer"):
        emit_mod.build_roadmap_board_html()

    # 3. Default roadmap board emits rel='noopener noreferrer' and zero bare rel='noopener'
    monkeypatch.setattr(emit_mod, "ROADMAP_PATH", REPO_ROOT / "roadmap.json")
    board_html = emit_mod.build_roadmap_board_html()
    assert "rel='noopener noreferrer'" in board_html
    assert not re.search(r"rel=['\"]noopener['\"]", board_html)


def test_sync_1823_holidays_hardening() -> None:
    from scripts.sync_1823_holidays import (
        MAX_SUMMARY_LEN,
        _Strict1823RedirectHandler,
        _fetch_upstream_bytes,
        parse_1823_feed,
    )

    # 1. Disallowed upstream URLs (HTTP, off-host, userinfo)
    for bad_url in (
        "http://www.1823.gov.hk/common/ical/en.json",
        "https://evil.example.com/common/ical/en.json",
        "https://user@www.1823.gov.hk/common/ical/en.json",
    ):
        with pytest.raises(ValueError, match="Disallowed 1823 upstream URL"):
            _fetch_upstream_bytes(url=bad_url)

    handler = _Strict1823RedirectHandler()
    with pytest.raises(ValueError, match="Disallowed 1823 upstream URL"):
        handler.redirect_request(None, None, 302, "Found", {}, "http://www.1823.gov.hk/x.json")
    with pytest.raises(ValueError, match="Disallowed 1823 upstream URL"):
        handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/x.json")

    # 2. Oversized, control-char, and comment/HTML delimiter summaries rejected
    base_events = [{"dtstart": [f"202601{i:02d}"], "summary": f"Holiday {i}"} for i in range(1, 13)]

    def _encode(evts: list[dict[str, object]]) -> bytes:
        return json.dumps({"vcalendar": [{"vevent": evts}]}).encode("utf-8")

    too_long = list(base_events)
    too_long[0] = {"dtstart": ["20260101"], "summary": "X" * (MAX_SUMMARY_LEN + 1)}
    with pytest.raises(ValueError, match="exceeds"):
        parse_1823_feed(_encode(too_long))

    for bad_summary in ("Bad */ comment", "Bad /* comment", "<script>", "Ctrl\nChar"):
        bad_evts = list(base_events)
        bad_evts[0] = {"dtstart": ["20260101"], "summary": bad_summary}
        with pytest.raises(ValueError):
            parse_1823_feed(_encode(bad_evts))

    out_of_range_year = list(base_events)
    out_of_range_year[0] = {"dtstart": ["18990101"], "summary": "Ancient Day"}
    with pytest.raises(ValueError, match="out of bounds"):
        parse_1823_feed(_encode(out_of_range_year))


def test_docs_html_csp_and_verifier_js_hardening(tmp_path: Path) -> None:
    index_html = (REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    assert 'http-equiv="Content-Security-Policy"' in index_html
    assert "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline';" in index_html
    assert '<meta name="referrer" content="no-referrer">' in index_html
    assert not re.search(r"rel=['\"]noopener['\"]", index_html)

    node_bin = shutil.which("node")
    if not node_bin:
        return

    verifier_js = (REPO_ROOT / "docs" / "verifier.js").read_text(encoding="utf-8")
    verifier_tmp = tmp_path / "verifier.js"
    verifier_tmp.write_text(verifier_js, encoding="utf-8")
    subprocess.run([node_bin, "--check", str(verifier_tmp)], check=True, timeout=10)

    # renderActiveTool must not mutate browser history on keystrokes
    assert "function renderActiveTool" in verifier_js
    render_block = verifier_js.split("function renderActiveTool", 1)[1].split("document.getElementById(\"lang-en\")", 1)[0]
    assert "replaceState" not in render_block

    script_body = verifier_js.split("\nlet activeTool =", 1)[0]
    harness = (
        script_body
        + """
const out = {
  invalidDate: parseYmdKey("2026-02-30"),
  addDaysSafe: addDaysIso("2026-02-30", 5),
  tenthsValid: parseTenths("17.5"),
  tenthsNeg: parseTenths("-5"),
  tenthsSci: parseTenths("1e5"),
  tenthsInf: parseTenths("Infinity"),
  centsClamped: parseHkdToCentsBig("999999999999999").toString(),
  stampNanBand: evalStampReceipt("lease", "100000", "2026-06-15", "abc").lease_band,
  empNanPrior: evalEmp468Receipt("20,20,18,10", "2026-01-31", "NaN").prior_employment_weeks,
  empWeekCap: evalEmp468Receipt(Array(300).fill("20").join(","), "2026-01-31", 0).week_verdicts.length,
  visaNanQmas: evalVisaReceipt("qmas", "0", "0", "0", 0, "1", "NaN").criteria_met,
  dlCovered: evalDeadlineReceipt("cap622_nar1", "2026-05-02", "2026-06-15", "private", ""),
  dlUncovered: evalDeadlineReceipt("cap622_nar1", "2029-05-02", "2029-06-15", "private", ""),
  dlWeatherCapped: evalDeadlineReceipt(
    "cap622_nar1",
    "2026-05-02",
    "2026-06-15",
    "private",
    Array.from({ length: 100 }, (_, i) => {
      const dt = new Date(Date.UTC(2026, 5, 13 + i));
      return dt.toISOString().slice(0, 10);
    }).join(",")
  ),
};
process.stdout.write(JSON.stringify(out));
"""
    )
    proc = subprocess.run([node_bin, "-e", harness], text=True, capture_output=True, check=True, timeout=10)
    res = json.loads(proc.stdout)

    assert res["invalidDate"] == [20260226, "2026-02-26"]
    assert res["addDaysSafe"] == "2026-03-03"
    assert res["tenthsValid"] == 175
    assert res["tenthsNeg"] == 0
    assert res["tenthsSci"] == 0
    assert res["tenthsInf"] == 0
    assert res["centsClamped"] == "1000000000000000"
    assert res["stampNanBand"] == 0
    assert res["empNanPrior"] == 0
    assert res["empWeekCap"] == 260
    assert res["visaNanQmas"] == 0

    # Issue #143: the Pages verifier labels the NAR1 calendar receipt like the MCP tool (tier3 in covered years).
    py_dl = execute_tool(
        "hk_deadline_penalty_eval",
        {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15", "company_category": "private"},
    )
    assert res["dlCovered"]["verification_tier"] == py_dl["verification_tier"] == "tier3_lean4_proved"
    assert res["dlCovered"]["holiday_coverage_complete"] is True
    assert "stale_weight_warning" not in res["dlCovered"]

    assert res["dlUncovered"]["verification_tier"] == "tier1_official_vectors"
    assert res["dlUncovered"]["holiday_coverage_complete"] is False
    assert "Holiday coverage outside pinned 1823 calendar years" in res["dlUncovered"]["stale_weight_warning"]

    # Weather list is capped at MAX_WEATHER_DATES (64), well under MAX_ROLLOVER_DAYS (90);
    # also test hitting MAX_ROLLOVER_DAYS directly in a 90-day stretch
    assert res["dlWeatherCapped"]["verification_tier"] == "tier3_lean4_proved"

    # Test hitting MAX_ROLLOVER_DAYS=90 when MAX_WEATHER_DATES (64) + Sundays exceed 90 days?
    # Since MAX_WEATHER_DATES is 64 and every 7th day is Sunday (~13 Sundays in 90 days -> 77 days < 90),
    # let's test the rollover cap directly by injecting 90 synthetic holidays in HOLIDAYS_1823 in Node:
    cap_harness = (
        script_body
        + """
for (let i = 0; i < 95; i++) {
  const iso = new Date(Date.UTC(2026, 5, 13 + i)).toISOString().slice(0, 10);
  HOLIDAYS_1823[iso] = "Synthetic Holiday";
}
const capped = evalDeadlineReceipt("cap622_nar1", "2026-05-02", "2026-06-15", "private", "");
process.stdout.write(JSON.stringify(capped));
"""
    )
    cap_proc = subprocess.run([node_bin, "-e", cap_harness], text=True, capture_output=True, check=True, timeout=10)
    capped = json.loads(cap_proc.stdout)
    assert capped["verification_tier"] == "tier1_official_vectors"
    assert capped["holiday_coverage_complete"] is False
    assert "stale_weight_warning" in capped
    assert any("Rollover cap (90 days)" in t for t in capped["rollover_trace"])


def test_page_deadline_calculator_matches_python_for_every_2026_date() -> None:
    """Issue #143: the page labels these receipts tier 3, so compare them with the tool on every start date."""
    node_bin = shutil.which("node")
    if not node_bin:
        return

    cases: list[list[str]] = []
    expected: list[dict[str, object]] = []
    for n in range(365):
        anchor = (dt.date(2026, 1, 1) + dt.timedelta(days=n)).isoformat()
        for regime, due_key in (
            ("cap622_nar1", "effective_on_time_due_date"),
            ("cap117_stamping_30d", "effective_due_date"),
        ):
            category = ("private", "public")[n % 2]
            args = {"regime": regime, "anchor_date": anchor, "company_category": category}
            due = execute_tool("hk_deadline_penalty_eval", {**args, "submission_date": anchor})[due_key]
            # On the due date, the day after, and about 4, 7 and 11 months later in turn.
            submitted = (dt.date.fromisoformat(due) + dt.timedelta(days=(0, 1, 90, 180, 300)[n % 5])).isoformat()
            cases.append([regime, anchor, submitted, category, ""])
            receipt = execute_tool("hk_deadline_penalty_eval", {**args, "submission_date": submitted})
            assert receipt["verification_tier"] == "tier3_lean4_proved"
            expected.append(receipt)

    script_body = (REPO_ROOT / "docs" / "verifier.js").read_text(encoding="utf-8").split("\nlet activeTool =", 1)[0]
    harness = f"{script_body}\nprocess.stdout.write(JSON.stringify({json.dumps(cases)}.map(c => evalDeadlineReceipt(...c))));"
    proc = subprocess.run([node_bin, "-e", harness], text=True, capture_output=True, check=True, timeout=10)
    for case, page, tool in zip(cases, json.loads(proc.stdout), expected, strict=True):
        # The page words its trace in two languages and shows fees with thousands separators.
        assert len(page.pop("rollover_trace")) == len(tool["rollover_trace"]), case
        page.pop("fee_hkd", None)
        assert page.pop("tool") == "hk_deadline_penalty_eval"
        assert page == {k: tool[k] for k in page}, case
