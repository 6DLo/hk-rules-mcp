"""End-to-end verification of compiled editorial GitHub Pages (`docs/`) and Node BigInt parity."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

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

    index_html = (REPO_ROOT / "docs" / "index.html").read_text(encoding="utf-8")
    llms_txt = (REPO_ROOT / "docs" / "llms.txt").read_text(encoding="utf-8")
    llms_full = (REPO_ROOT / "docs" / "llms-full.txt").read_text(encoding="utf-8")
    site_css = (REPO_ROOT / "docs" / "site.css").read_text(encoding="utf-8")
    verifier_js = (REPO_ROOT / "docs" / "verifier.js").read_text(encoding="utf-8")

    # Never leak unfunded bounty wording into public pages or machine indexes
    forbidden_term = "bou" + "nty"
    for name, body in (
        ("index.html", index_html),
        ("site.css", site_css),
        ("verifier.js", verifier_js),
        ("llms.txt", llms_txt),
        ("llms-full.txt", llms_full),
    ):
        assert forbidden_term not in body.lower(), f"Forbidden paid terminology found in docs/{name}"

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
        assert kw in llms_txt, f"Missing bilingual/deep-link keyword {kw!r} in docs/llms.txt"
        assert kw in llms_full, f"Missing bilingual/deep-link keyword {kw!r} in docs/llms-full.txt"

    for panel_id in ("panel-stamp", "panel-emp468", "panel-tax", "panel-visa", "panel-deadline", "agent-receipt-json"):
        assert f'id="{panel_id}"' in index_html


def test_browser_js_bigint_matches_python_engine_across_all_5_tools() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        return

    verifier_js = (REPO_ROOT / "docs" / "verifier.js").read_text(encoding="utf-8")
    subprocess.run([node_bin, "--check", str(REPO_ROOT / "docs" / "verifier.js")], check=True, timeout=10)
    script_body = verifier_js.split("\nlet activeTool =", 1)[0]
    harness = (
        script_body
        + """
const out = {
  t01: evalStampReceipt("residential", "105000000", "2026-06-15", "0").duty_cents,
  t02: evalStampReceipt("non_residential", "110000000", "2026-09-01", "0").duty_cents,
  t03: evalStampReceipt("residential", "110000005", "2026-04-10", "0").duty_cents,
  t04: evalStampReceipt("residential", "4600000", "2026-07-01", "0").duty_cents,
  t05: evalEmp468Receipt("10,10,50,20", "2026-02-01", 0).is_continuous_contract,
  t06: evalEmp468Receipt("20,20,18,10", "2026-02-01", 0).is_continuous_contract,
  t07: evalEmp468Receipt("17.5,17.5,17.5,17.5", "2026-01-17", 0).is_continuous_contract,
  tax_sal: evalTaxReceipt("salaries", "600000", "30000", "0", "132000", "1").tax_payable_cents,
  tax_corp: evalTaxReceipt("profits_corp", "3000000", "0", "0", "0", "1").tax_payable_cents,
  visa_ttps: evalVisaReceipt("ttps", "2800000", "0", "0", 0, "1", 0).initial_stay_months,
  visa_qmas: evalVisaReceipt("qmas", "0", "0", "0", 0, "1", 6).eligible,
  dl_sat: evalDeadlineReceipt("cap622_nar1", "2026-05-02", "2026-06-15", "private", "").fee_cents,
  dl_xmas: evalDeadlineReceipt("cap622_nar1", "2026-11-13", "2026-12-28", "private", "").fee_cents,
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
    }
    assert js_out == expected
