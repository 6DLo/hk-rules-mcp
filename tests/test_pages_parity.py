"""End-to-end verification of compiled editorial GitHub Pages (`docs/`) and Node BigInt parity."""

from __future__ import annotations

import datetime as dt
import functools
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.emit_pages import _replace_marker, build_outputs, build_tax_scenarios, validate_compiled_outputs  # noqa: E402
from hk_rules_mcp.mcp_server import MAX_WEATHER_DATES, execute_tool  # noqa: E402


@functools.lru_cache(maxsize=1)
def _cached_outputs() -> dict[str, str]:
    return build_outputs()


def test_emit_pages_zero_drift_and_clean_terminology() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "emit_pages.py"), "--check"],
        cwd=str(REPO_ROOT),
        text=True,
        capture_output=True,
        check=True,
    )
    assert "PASS: docs/" in proc.stdout

    outputs = _cached_outputs()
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


def _run_js(node_bin: str, code: str) -> subprocess.CompletedProcess[str]:
    """Run `code` over stdin: verifier.js is longer than the 32,767-character Windows command line."""
    return subprocess.run(
        [node_bin, "-"], input=code, encoding="utf-8", capture_output=True, check=True, timeout=10
    )


def test_browser_js_bigint_matches_python_engine_across_all_5_tools(tmp_path: Path) -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        return

    verifier_js = _cached_outputs()["verifier.js"]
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
  tax_sal: evalTaxReceipt("salaries", "600000", "30000", "0", "", "1", "2025/26").tax_payable_cents,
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
    proc = _run_js(node_bin, harness)
    js_out = json.loads(proc.stdout)

    expected = {
        "t01": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 10_500_000_000, "execution_date": "2026-06-15"})["duty_cents"],
        "t02": execute_tool("hk_stamp_duty_eval", {"instrument_type": "non_residential", "consideration_cents": 11_000_000_000, "execution_date": "2026-09-01"})["duty_cents"],
        "t03": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 11_000_000_500, "execution_date": "2026-04-10"})["duty_cents"],
        "t04": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 460_000_000, "execution_date": "2026-07-01"})["duty_cents"],
        "t05": False,
        "t06": True,
        "t07": False,
        "tax_sal": 5_550_000,  # HK$450,000 chargeable, HK$58,500 less HK$3,000
        "tax_corp": 33_000_000,  # Default 2026/27, no reduction
        "visa_ttps": execute_tool("hk_visa_eval", {"scheme": "ttps", "annual_income_cents": 280_000_000})["initial_stay_months"],
        "visa_qmas": execute_tool("hk_visa_eval", {"scheme": "qmas", "qmas_prerequisites_all_met": True, "qmas_criteria_flags": [True] * 6 + [False] * 6})["eligible"],
        "dl_sat": execute_tool("hk_deadline_penalty_eval", {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15", "company_category": "private"})["fee_cents"],
        "dl_xmas": execute_tool("hk_deadline_penalty_eval", {"regime": "cap622_nar1", "anchor_date": "2026-11-13", "submission_date": "2026-12-28", "company_category": "private"})["fee_cents"],
        "stamp_pre2025_ok": False,
        "stamp_cutoff_ok": execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 350_000_000, "execution_date": "2025-02-26"})["duty_cents"],
    }
    assert js_out == expected


def _stamp_links(queries: list[str]) -> list[dict]:
    """Run the Pages query parser, field formatting, renderer and generated share link."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("JavaScript runtime unavailable")
    script = _cached_outputs()["verifier.js"].split('\ndocument.getElementById("lang-en").addEventListener', 1)[0]
    harness = script + "\nconst queries = " + json.dumps(queries) + r""";
// Standalone JS shells lack URLSearchParams. These fixtures use unique, URL-safe keys and values.
if (typeof URLSearchParams === "undefined") {
  globalThis.URLSearchParams = class extends Map {
    constructor(search = "") {
      super(search ? search.slice(1).split("&").map(pair => pair.split("=")) : []);
    }
    toString() { return Array.from(this, pair => pair.join("=")).join("&"); }
  };
}
const kinds = ["residential", "non_residential", "stock", "lease"];
let fields;
const document = { getElementById: id => fields[id], querySelectorAll: () => [] };
function openStamp(search) {
  fields = {
    stKind: {value: "residential", options: kinds.map(value => ({value}))},
    stPrice: {id: "stPrice", value: "", labels: [{dataset: {}}]}, stDate: {value: "2026-06-15"},
    stExtra: {id: "stExtra", value: "0", labels: [{dataset: {}}]},
    primaryVerdict: {}, secondaryVerdict: {}, "agent-receipt-json": {},
    deepLinkAnchor: {querySelector: () => ({})}
  };
  applyQueryParamsFromSearch(search);
  fields.stPrice.labels[0].textContent = I18N[currentLang].stPriceLbl;
  renderActiveTool(true);
  return {
    price: fields.stPrice.value, label: fields.stPrice.labels[0].textContent,
    bandLabel: fields.stExtra.labels[0].textContent,
    primary: fields.primaryVerdict.textContent, secondary: fields.secondaryVerdict.textContent,
    receipt: JSON.parse(fields["agent-receipt-json"].textContent),
    link: fields.deepLinkAnchor.href.split("#")[0]
  };
}
process.stdout.write(JSON.stringify(queries.map(query => {
  const page = openStamp(query);
  return [page, openStamp(page.link)];
})));
"""
    proc = _run_js(node_bin, harness)
    results = []
    for query, (page, reopened) in zip(queries, json.loads(proc.stdout), strict=True):
        assert page == reopened, query
        results.append(page)
    return results


@pytest.mark.parametrize(("kind", "field", "extra", "cases"), [
    # IRSD123, Head 2. Round each 0.1% note up to HK$1, then add one HK$5 deed.
    ("stock", "tax_base_cents", "", [(99_999, 7), (100_000, 7), (100_001, 9),
                                     (100_010, 9), (999_999_999_999_999, 20_000_000_005),
                                     (10**15, 20_000_000_005)]),
    # IRSD119 para. 5, notes 1–2. Round total rent up to HK$100, then 0.25% up to HK$1.
    ("lease", "rent_basis_cents", "&extra=1", [(39_999, 1), (40_000, 1), (40_001, 2), (4_000_000, 100)]),
    # 2025 Scale 2. HK$100 up to HK$4M, then 20% on the excess, rounded up to HK$1.
    ("residential", "consideration_cents", "", [(400_000_000, 100), (400_000_001, 101)]),
    ("non_residential", "consideration_cents", "", [(400_000_000, 100), (400_000_001, 101)]),
])
def test_stamp_link_cents(kind: str, field: str, extra: str, cases: list[tuple[int, int]]) -> None:
    queries = [f"?instrument_type={kind}&consideration_cents={c}&execution_date=2025-02-26{extra}" for c, _ in cases]
    for (cents, duty), page in zip(cases, _stamp_links(queries), strict=True):
        receipt = page["receipt"]
        assert receipt["duty_cents"] == 100 * duty, cents
        assert receipt[field] == cents
        assert receipt["verification_tier"] == "tier3_lean4_proved"
        assert page["primary"] == f"HK${duty:,}"
        whole, fraction = divmod(cents, 100)
        price = f"{whole:,}" + (f".{fraction:02}" if fraction else "")
        assert page["price"] == price
        assert parse_qs(urlsplit(page["link"]).query)["price"] == [price.replace(",", "")]


@pytest.mark.parametrize("kind", ["stock", "lease", "residential", "non_residential"])
def test_stamp_link_dates(kind: str) -> None:
    query = f"?instrument_type={kind}&consideration_cents=100001&execution_date="
    invalid = ["2025-2-25", "2026-02-30", "1899-12-31", "2101-01-01", ""]
    dates = invalid + ["2025-02-25", "2026-02-26", "2028-02-29", "2100-12-31"]
    pages = _stamp_links([query + d for d in dates] + [query + "&lang=zh"])
    for date, page in zip(dates, pages[:-1], strict=True):
        receipt = page["receipt"]
        if date in invalid or date == "2025-02-25":
            assert receipt.get("ok") is False, date
            assert "duty_cents" not in receipt and "verification_tier" not in receipt
            assert page["primary"] == "—"
            if date in invalid:
                assert "effective_date_used" not in receipt and "duty_hkd" not in receipt
                assert "execution date" in page["secondary"].lower()
            else:
                assert receipt["effective_date_used"] == date
        else:
            assert receipt["verification_tier"] == "tier3_lean4_proved"
    assert "簽立日期" in pages[-1]["secondary"]


def test_stamp_link_lease_rent_labels() -> None:
    en, zh = _stamp_links(["?instrument_type=lease&extra=1&lang=" + lang for lang in ("en", "zh")])
    assert "total rent" in en["label"] and "average annual rent" in en["label"]
    assert "全期租金" in zh["label"] and "平均年租" in zh["label"]
    assert "1 up to 1 year" in en["bandLabel"] and "1 不超過一年" in zh["bandLabel"]


def _render_receipts(cases: list[dict[str, str]]) -> list[dict]:
    """Render each case (field id -> value, plus "tool" and "lang") and return what the page shows."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("JavaScript runtime unavailable")
    script = _cached_outputs()["verifier.js"].split('\ndocument.getElementById("lang-en").addEventListener', 1)[0]
    harness = script + "\nconst cases = " + json.dumps(cases) + r""";
if (typeof URLSearchParams === "undefined") {
  globalThis.URLSearchParams = class extends Map {
    toString() { return Array.from(this, pair => pair.join("=")).join("&"); }
  };
}
let fields;
const document = { getElementById: id => fields[id] };
process.stdout.write(JSON.stringify(cases.map(({ tool, lang, ...values }) => {
  fields = { primaryVerdict: {}, secondaryVerdict: {}, "agent-receipt-json": {}, deepLinkAnchor: { querySelector: () => ({}) } };
  for (const [id, value] of Object.entries(values)) fields[id] = { value };
  activeTool = tool;
  currentLang = lang;
  renderActiveTool(false);
  return {
    primary: fields.primaryVerdict.textContent,
    secondary: fields.secondaryVerdict.textContent,
    receipt: JSON.parse(fields["agent-receipt-json"].textContent)
  };
})));
"""
    proc = _run_js(node_bin, harness)
    return json.loads(proc.stdout)


_EMP468 = {"tool": "emp468", "lang": "en", "empWeeks": "17,17,17,17", "empEnd": "2026-01-31", "empPrior": "0"}
_DEADLINE = {
    "tool": "deadline", "lang": "en", "dlRegime": "cap622_nar1", "dlAnchor": "2026-05-02",
    "dlSub": "2026-06-15", "dlCat": "private", "dlWeather": "",
}
_INVALID_DATES = ["2026-02-30", "2026-2-28", "1899-12-31", "2101-01-01", ""]


@pytest.mark.parametrize(("base", "field", "label_en", "label_zh"), [
    (_EMP468, "empEnd", "week 1 end date", "首週結束日期"),
    (_DEADLINE, "dlAnchor", "return or execution date", "申報表日期或文書簽立日"),
    (_DEADLINE, "dlSub", "submission date", "實際交付或加蓋印花日期"),
    (_DEADLINE | {"dlRegime": "cap117_stamping_30d"}, "dlAnchor", "return or execution date", "申報表日期或文書簽立日"),
    (_DEADLINE | {"dlRegime": "cap117_stamping_30d"}, "dlSub", "submission date", "實際交付或加蓋印花日期"),
])
def test_pages_reject_invalid_dates(base: dict[str, str], field: str, label_en: str, label_zh: str) -> None:
    """An invalid date must not be replaced by a default date and shown as a verified receipt."""
    pages = _render_receipts([base] + [base | {field: d} for d in _INVALID_DATES] + [base | {field: "", "lang": "zh"}])
    assert pages[0]["receipt"].get("ok") is not False and pages[0]["primary"] != "—"
    for date, page in zip([*_INVALID_DATES, "zh"], pages[1:], strict=True):
        assert set(page["receipt"]) == {"tool", "ok", "error", "explanation"}, date
        assert page["receipt"]["ok"] is False
        assert page["primary"] == "—"
        assert label_en in page["receipt"]["error"]
        assert (label_zh if date == "zh" else label_en) in page["secondary"]


def test_pages_reject_invalid_weather_dates_and_non_saturday_week_end() -> None:
    weather, blank_items, sunday = _render_receipts([
        _DEADLINE | {"dlWeather": "2026-06-15,2026-06-31"},
        _DEADLINE | {"dlWeather": " 2026-06-15 , ,"},
        _EMP468 | {"empEnd": "2026-02-01"},
    ])
    assert weather["receipt"]["ok"] is False and "T8 or Black Rain date" in weather["secondary"]
    assert blank_items["receipt"]["raw_42d_due_date"] == "2026-06-13"
    assert sunday["primary"] == "—" and "must be a Saturday" in sunday["secondary"]


def test_pages_reject_more_weather_dates_than_the_server() -> None:
    """Dates past the limit must not be dropped unseen, whether or not they are valid."""
    days = [(dt.date(2026, 6, 13) + dt.timedelta(days=i)).isoformat() for i in range(MAX_WEATHER_DATES + 1)]
    cases = [
        _DEADLINE | {"dlRegime": regime, "dlWeather": ",".join(weather), "lang": lang}
        for regime, weather, lang in (
            ("cap622_nar1", days[:-1], "en"),
            ("cap622_nar1", days, "en"),
            ("cap622_nar1", [*days[:-1], "2026-06-31"], "zh"),
            ("cap117_stamping_30d", days, "en"),
        )
    ]
    at_limit, *over_limit = _render_receipts(cases)
    args = {"regime": "cap622_nar1", "anchor_date": "2026-05-02", "submission_date": "2026-06-15"}
    py = execute_tool("hk_deadline_penalty_eval", args | {"severe_weather_dates": days[:-1]})
    assert at_limit["receipt"]["effective_on_time_due_date"] == py["effective_on_time_due_date"]
    with pytest.raises(ValueError, match=f"at most {MAX_WEATHER_DATES} dates"):
        execute_tool("hk_deadline_penalty_eval", args | {"severe_weather_dates": days})
    for page, shown in zip(over_limit, ("at most 64", "最多可輸入 64 個", "at most 64"), strict=True):
        assert set(page["receipt"]) == {"tool", "ok", "error", "explanation"}
        assert page["receipt"]["ok"] is False
        assert page["primary"] == "—"
        assert shown in page["secondary"]


def test_pages_reject_nar1_delivered_before_the_return_date() -> None:
    early, early_zh, same_day, stamping = _render_receipts([
        _DEADLINE | {"dlSub": "2026-05-01"},
        _DEADLINE | {"dlSub": "2026-05-01", "lang": "zh"},
        _DEADLINE | {"dlSub": "2026-05-02"},
        _DEADLINE | {"dlRegime": "cap117_stamping_30d", "dlSub": "2026-05-01"},
    ])
    assert early["receipt"]["ok"] is False and early["primary"] == "—"
    assert "before the return date" in early["secondary"] and "申報表日期之前" in early_zh["secondary"]
    assert same_day["receipt"]["is_on_time"] is stamping["receipt"]["is_on_time"] is True


def test_pages_say_when_a_late_result_assumes_no_weather_warning() -> None:
    stamping = _DEADLINE | {"dlRegime": "cap117_stamping_30d", "dlAnchor": "2026-05-02", "dlSub": "2026-06-05"}
    for base, regime, due in ((_DEADLINE, "cap622_nar1", "2026-06-13"), (stamping, "cap117_stamping_30d", "2026-06-01")):
        late, late_zh, listed, on_time = _render_receipts([
            base, base | {"lang": "zh"}, base | {"dlWeather": "2026-01-02"}, base | {"dlSub": due},
        ])
        assert late["receipt"]["is_on_time"] is False
        assert f"warning on {due}" in late["secondary"] and f"假設 {due}" in late_zh["secondary"]
        for page in (listed, on_time):
            assert "severe_weather_note" not in page["receipt"]
        args = {"regime": regime, "anchor_date": base["dlAnchor"], "submission_date": base["dlSub"]}
        assert due in execute_tool("hk_deadline_penalty_eval", args)["severe_weather_note"]


def test_pages_dates_computed_past_2100() -> None:
    # 2100-12-05 + 42 days = Sunday 2101-01-16, so NAR1 is due on Monday 17 January 2101.
    # 2100-12-17 + 30 days is the same Sunday. 2100-12-25 is the last Saturday in range.
    nar1, stamping, in_range, past_range = _render_receipts([
        _DEADLINE | {"dlAnchor": "2100-12-05", "dlSub": "2100-12-31"},
        _DEADLINE | {"dlRegime": "cap117_stamping_30d", "dlAnchor": "2100-12-17", "dlSub": "2100-12-31"},
        _EMP468 | {"empEnd": "2100-12-18", "empWeeks": "17,17"},
        _EMP468 | {"empEnd": "2100-12-18", "empWeeks": "17,17,17"},
    ])
    assert nar1["receipt"]["raw_42d_due_date"] == "2101-01-16"
    assert nar1["receipt"]["effective_on_time_due_date"] == "2101-01-17"
    assert stamping["receipt"]["raw_30d_due_date"] == "2101-01-16"
    assert stamping["receipt"]["effective_due_date"] == "2101-01-17"
    for page, regime, anchor, key in (
        (nar1, "cap622_nar1", "2100-12-05", "effective_on_time_due_date"),
        (stamping, "cap117_stamping_30d", "2100-12-17", "effective_due_date"),
    ):
        py = execute_tool(
            "hk_deadline_penalty_eval",
            {"regime": regime, "anchor_date": anchor, "submission_date": "2100-12-31"},
        )
        assert page["receipt"][key] == py[key]
        assert page["receipt"]["is_on_time"] is py["is_on_time"] is True
    assert in_range["receipt"]["week_verdicts"] == [True, True]
    # The server rejects weekly records dated after 2100.
    assert past_range["receipt"]["ok"] is False and "last week end date" in past_range["secondary"]


def test_tax_reference_links_and_browser_receipts() -> None:
    # Independently calculated from the IRD rates, then HK$3,000 off each 2025/26 bill.
    expected = [642_000, 5_550_000, 36_930_000, 90_412_000, 32_700_000]
    rows = build_tax_scenarios()
    calls = []
    for row, payable in zip(rows, expected, strict=True):
        query = parse_qs(urlsplit(row["deep_link"]).query)
        assert query["year_of_assessment"] == [row["args"]["year_of_assessment"]] == ["2025/26"]
        assert row["res"]["tax_payable_cents"] == payable
        calls.append([
            query["type"][0], query["income"][0], query.get("mpf", ["0"])[0], query.get("ded", ["0"])[0],
            query.get("allow", [""])[0], query.get("twotier", ["1"])[0], query["year_of_assessment"][0],
        ])

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("JavaScript runtime unavailable")
    script = _cached_outputs()["verifier.js"].split("\nlet activeTool =", 1)[0]
    harness = script + "\nconst calls = " + json.dumps(calls) + """;
process.stdout.write(JSON.stringify({
  examples: calls.map(args => evalTaxReceipt(...args)),
  omitted: evalTaxReceipt("salaries", "500000", "0", "0", "", "1"),
  zero: evalTaxReceipt("salaries", "500000", "0", "0", "0", "1", "2026/27"),
  small: evalTaxReceipt("salaries", "182000", "0", "0", "", "1", "2025/26"),
  tiered: evalTaxReceipt("profits_corp", "20000", "0", "0", "", "1", "2025/26"),
  flat: evalTaxReceipt("profits_corp", "20000", "0", "0", "", "0", "2025/26"),
  invalid: evalTaxReceipt("salaries", "500000", "0", "0", "", "1", "2024/25")
}));
"""
    proc = _run_js(node_bin, harness)
    result = json.loads(proc.stdout)
    for js, row in zip(result["examples"], rows, strict=True):
        assert js["tax_reduction_cents"] == js["tax_reduction_maximum_per_case_cents"] == 300_000
        for key, value in js.items():
            if key != "tool":
                assert value == row["res"][key], (row["deep_link"], key)
    assert result["omitted"]["year_of_assessment"] == "2026/27"
    assert result["omitted"]["tax_reduction_cents"] == 0
    assert result["omitted"]["tax_payable_cents"] == 4_235_000
    assert result["zero"]["tax_payable_cents"] == 6_700_000
    assert result["small"]["tax_before_reduction_cents"] == result["small"]["tax_reduction_cents"] == 100_000
    assert result["small"]["tax_payable_cents"] == 0
    assert result["tiered"]["tax_payable_cents"] == 0
    assert result["tiered"]["two_tier_savings_cents"] == result["flat"]["tax_payable_cents"] == 30_000
    assert result["flat"]["two_tier_savings_cents"] == 0
    assert result["invalid"]["ok"] is False
    assert "tax_payable_cents" not in result["invalid"]


def test_modular_dropin_pins_vectors_and_decoupled_docs_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Parallel PRs can add facts/pins/*.json and vectors/suites/*.json without touching docs/index.html."""
    import scripts.emit_pages as emit_mod
    import hk_rules_mcp.mcp_server as mcp_mod
    from tests.test_mcp_e2e import load_official_vectors

    facts_tmp = tmp_path / "facts"
    pins_tmp = facts_tmp / "pins"
    pins_tmp.mkdir(parents=True)
    for fpath in (REPO_ROOT / "facts").glob("*.json"):
        shutil.copy2(fpath, facts_tmp / fpath.name)
    # Pages tax scenarios read the same verified reduction schedule as joint assessment.
    shutil.copy2(REPO_ROOT / "facts" / "pins" / "ird_salaries_deductions_2026.json", pins_tmp)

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
  invalidDate: tryParseYmdKey("2026-02-30"),
  addDaysPastRange: addDaysIso("2100-12-31", 1),
  tenthsValid: parseTenths("17.5"),
  tenthsNeg: parseTenths("-5"),
  tenthsSci: parseTenths("1e5"),
  tenthsInf: parseTenths("Infinity"),
  centsClamped: parseHkdToCentsBig("999999999999999").toString(),
  stampNanBand: evalStampReceipt("lease", "100000", "2026-06-15", "abc").lease_band,
  stampStock: evalStampReceipt("stock", "100001", "2026-06-15", "0"),
  stampLease: evalStampReceipt("lease", "100001", "2026-06-15", "2"),
  empNanPrior: evalEmp468Receipt("20,20,18,10", "2026-01-31", "NaN").prior_employment_weeks,
  empWeekCap: evalEmp468Receipt(Array(300).fill("20").join(","), "2026-01-31", 0).week_verdicts.length,
  visaNanQmas: evalVisaReceipt("qmas", "0", "0", "0", 0, "1", "NaN").criteria_met,
  dlCovered: evalDeadlineReceipt("cap622_nar1", "2026-05-02", "2026-06-15", "private", ""),
  dlUncovered: evalDeadlineReceipt("cap622_nar1", "2029-05-02", "2029-06-15", "private", ""),
};
process.stdout.write(JSON.stringify(out));
"""
    )
    proc = _run_js(node_bin, harness)
    res = json.loads(proc.stdout)

    assert res["invalidDate"] is None
    assert res["addDaysPastRange"] == "2101-01-01"
    assert res["tenthsValid"] == 175
    assert res["tenthsNeg"] == 0
    assert res["tenthsSci"] == 0
    assert res["tenthsInf"] == 0
    assert res["centsClamped"] == "1000000000000000"
    assert res["stampNanBand"] == 0
    for key, kind, extra in (("stampStock", "stock", 0), ("stampLease", "lease", 2)):
        py = execute_tool(
            "hk_stamp_duty_eval",
            {
                "instrument_type": kind,
                "consideration_cents": 10_000_100,
                "execution_date": "2026-06-15",
                "secondary_cents_or_band": extra,
            },
        )
        assert res[key]["verification_tier"] == py["verification_tier"] == "tier3_lean4_proved"
        assert res[key]["duty_cents"] == py["duty_cents"]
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
    cap_proc = _run_js(node_bin, cap_harness)
    capped = json.loads(cap_proc.stdout)
    assert capped["verification_tier"] == "tier1_official_vectors"
    assert capped["holiday_coverage_complete"] is False
    assert "stale_weight_warning" in capped
    assert any("Rollover cap (90 days)" in t for t in capped["rollover_trace"])


def test_page_deadline_calculator_matches_python_for_every_2026_date() -> None:
    """Issue #143: the page labels these receipts tier 3, so compare them with the tool on every start date."""
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("JavaScript runtime unavailable")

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
    proc = _run_js(node_bin, harness)
    for case, page, tool in zip(cases, json.loads(proc.stdout), expected, strict=True):
        # The page words its trace and weather note in two languages and shows fees with thousands separators.
        assert (page.pop("severe_weather_note", None) is None) is ("severe_weather_note" not in tool), case
        assert len(page.pop("rollover_trace")) == len(tool["rollover_trace"]), case
        page.pop("fee_hkd", None)
        assert page.pop("tool") == "hk_deadline_penalty_eval"
        assert page == {k: tool[k] for k in page}, case
