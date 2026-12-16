"""End-to-end verification of compiled editorial GitHub Pages (`docs/`) and Node BigInt parity."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.emit_pages import build_outputs, validate_compiled_outputs  # noqa: E402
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
  t05: evalEmp468Receipt("10,10,50,20", "2026-02-01", 0).is_continuous_contract,
  t06: evalEmp468Receipt("20,20,18,10", "2026-02-01", 0).is_continuous_contract,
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
    shutil.copy2(REPO_ROOT / "facts" / "lock.json", facts_tmp / "lock.json")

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
