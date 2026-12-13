#!/usr/bin/env python3
"""Compile static GitHub Pages (`docs/`) and `/llms.txt` directly from the verified Lean 4 binary.

Hosting `docs/` on GitHub Pages is 100% free on public GitHub repositories
(`Settings -> Pages -> Deploy from a branch -> main /docs`, or via GitHub Actions Pages).
Pre-rendering boundary tables into static HTML allows unconnected web-search agents
to read exact verified Hong Kong post-2026 figures without executing client-side JS.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server import engine  # noqa: E402
from server.mcp_server import execute_tool, load_holidays, load_lock  # noqa: E402

DOCS_DIR = REPO_ROOT / "docs"


def build_outputs() -> dict[str, str]:
    grid = engine.emit_boundary_grid()
    lock = load_lock()
    holidays = load_holidays()
    holiday_Pin = next(p for p in lock["pins"] if p["file"] == "facts/hk_public_holidays.json")
    stamp_pin = next(p for p in lock["pins"] if p["file"] == "facts/cap117_stamp_duty_20260226.json")

    emp_rescue = execute_tool(
        "hk_employment_eval",
        {
            "weekly_records": [
                {"week_end_date": "2026-02-01", "hours_tenths": 200},
                {"week_end_date": "2026-02-08", "hours_tenths": 200},
                {"week_end_date": "2026-02-15", "hours_tenths": 180},
                {"week_end_date": "2026-02-22", "hours_tenths": 100},
            ]
        },
    )
    emp_trap = execute_tool(
        "hk_employment_eval",
        {
            "weekly_records": [
                {"week_end_date": "2026-02-01", "hours_tenths": 100},
                {"week_end_date": "2026-02-08", "hours_tenths": 100},
                {"week_end_date": "2026-02-15", "hours_tenths": 500},
                {"week_end_date": "2026-02-22", "hours_tenths": 200},
            ]
        },
    )

    llms_txt = f"""# hk-rules-mcp: Verifiable Hong Kong Statutory Rules & Live Govt Fact Bridge

> Open-source Lean 4.36.0 (`0` unproven assumptions) formalization + Model Context Protocol (MCP) server for post-2025/2026 Hong Kong statutory calculations and live DATA.GOV.HK calendar rules.

## Active Post-Cutoff Regime Traps Protected
- **Cap. 117 Stamp Duty (Effective 26 February 2026)**: Residential Scale 1 Part 1 & Scale 2 top tiers raised to 6.5% over HK$100M (with HK$4.25M + 30% excess marginal relief from HK$100,000,001 to HK$109,574,470); Non-Residential Scale 3 capped at 4.25%; HK$100 fixed band up to HK$4,000,000; ceiling rounding to nearest HK$1.
- **Cap. 57 Employment Continuous Contract '468' Rule (Effective 18 January 2026)**: Lowered single-week threshold from 18h to 17h and added 68h 4-week rolling window, subject to Labour Dept Note 1 (468 aggregate does NOT apply during first 3 weeks of new employment) and non-retrospective pre-2026-01-18 straddle weeks.
- **Cap. 622 / Cap. 622K Form NAR1 Annual Return Fees & Deadlines**: Escalating private/guarantee tiers (HK$105 <=42d, HK$870 <=3m, HK$1,740 <=6m, HK$2,610 <=9m, HK$3,480 >9m); Saturday 42nd-day deadline does NOT extend, whereas Sundays/gazetted holidays ({len(holidays)} pinned 2025-2027 DATA.GOV.HK holidays, SHA-256 `{holiday_Pin['sha256'][:16]}...`) roll forward.
- **IRD 2025/26 & 2026/27 Salaries & Corporate Profits Tax**: Lower-of progressive (2%-17%) vs two-tier standard rate (15%/16%), HK$18,000 MPF deduction cap, and two-tiered corporate Profits Tax (8.25% first HK$2M / 16.5% excess).
- **ImmD Enhanced QMAS & TTPS**: 12-criterion QMAS General Points Test (6-of-12 minimum gate) and TTPS Cat A (HK$2.5M, 36-month initial stay) vs Cat B/C (24-month stay).

## Machine-Readable Endpoints & Full Reference
- Full pre-solved boundary tables: `llms-full.txt`
- MCP Tools (`POST /mcp` or `--stdio`): `hk_stamp_duty_eval`, `hk_employment_eval`, `hk_tax_eval`, `hk_visa_eval`, `hk_deadline_penalty_eval`, `hk_rules_manifest`
- Source & Lean 4 proofs: https://github.com/DUCKJAIII/hk-rules-mcp
"""

    md_rows = [
        "| Consideration (HKD) | Residential Scale 2 (>= 2026-02-26) | Scale 3 / Pre-2026-02-26 | 2026 Delta | Statutory Band |",
        "| ---: | ---: | ---: | ---: | :--- |",
    ]
    html_rows = []
    for r in grid:
        p = r["price_hkd"]
        s2 = r["scale2_2026_hkd"]
        s3 = r["scale3_or_pre2026_hkd"]
        delta = r["delta_2026_hkd"]
        band = r["band"]
        md_rows.append(
            f"| HK${p:,} | HK${s2:,} | HK${s3:,} | +HK${delta:,} | {band} |"
        )
        html_rows.append(
            f"<tr><td class='num'>HK${p:,}</td><td class='num strong'>HK${s2:,}</td>"
            f"<td class='num'>HK${s3:,}</td><td class='num'>+HK${delta:,}</td><td>{band}</td></tr>"
        )

    llms_full = (
        llms_txt
        + "\n## Pre-Solved Cap. 117 Stamp Duty Boundary Grid (Compiled by Lean 4.36.0)\n\n"
        + "\n".join(md_rows)
        + "\n\n## Verified Cap. 57 '468' Continuous Contract Reference Receipts\n\n```json\n"
        + json.dumps({"week4_rolling_rescue": emp_rescue, "note1_first3weeks_trap": emp_trap}, indent=2)
        + "\n```\n"
    )

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>hk-rules-mcp · Verifiable Hong Kong Statutory Rules &amp; Live Govt Fact Bridge</title>
  <style>
    :root {{
      color-scheme: light dark;
      --bg: #f8fafc;
      --card: #ffffff;
      --text: #0f172a;
      --muted: #475569;
      --border: #cbd5e1;
      --accent: #1d4ed8;
      --accent-bg: #eff6ff;
      --code-bg: #f1f5f9;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #0b1120;
        --card: #111827;
        --text: #f1f5f9;
        --muted: #94a3b8;
        --border: #334155;
        --accent: #60a5fa;
        --accent-bg: #172554;
        --code-bg: #1e293b;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.55;
    }}
    main {{ max-width: 920px; margin: 0 auto; padding: 24px 16px 56px; }}
    .badge {{
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--accent-bg);
      color: var(--accent);
      font-size: 12.5px;
      font-weight: 600;
      margin-bottom: 10px;
    }}
    h1 {{ font-size: 1.75rem; margin: 0 0 8px; line-height: 1.25; }}
    h2 {{ font-size: 1.2rem; margin: 28px 0 10px; }}
    p.sub {{ color: var(--muted); margin: 0 0 20px; }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
      margin-bottom: 18px;
    }}
    .grid-2 {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 14px;
    }}
    label {{ display: block; font-size: 0.86rem; color: var(--muted); margin-bottom: 6px; }}
    input, select {{
      width: 100%;
      padding: 9px 11px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 0.95rem;
    }}
    .result-box {{
      margin-top: 14px;
      padding: 13px;
      border-radius: 10px;
      background: var(--accent-bg);
      border: 1px solid var(--accent);
    }}
    .result-big {{ font-size: 1.35rem; font-weight: 700; color: var(--accent); }}
    .table-wrap {{ overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
    th, td {{ padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
    th {{ color: var(--muted); font-weight: 600; background: var(--code-bg); }}
    td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
    td.strong {{ font-weight: 600; color: var(--accent); }}
    pre {{
      background: var(--code-bg);
      padding: 12px;
      border-radius: 10px;
      overflow-x: auto;
      font-size: 0.82rem;
      margin: 8px 0 0;
    }}
    .meta {{ font-size: 0.8rem; color: var(--muted); margin-top: 8px; }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
<main>
  <span class="badge">Lean 4.36.0 Kernel Verified · MCP + llms.txt</span>
  <h1>hk-rules-mcp</h1>
  <p class="sub">
    Open-source bridge between live published Hong Kong government facts (<code>DATA.GOV.HK</code>)
    and machine-checked statutory decision rules (<code>Cap. 117</code>, <code>Cap. 57</code>,
    <code>Cap. 622</code>, <code>IRD</code>, <code>ImmD</code>) for AI agents and humans.
     Independent open-source software; not an official HKSAR Government service.
  </p>

  <div class="card">
    <h2 style="margin-top:0">Interactive Cap. 117 Stamp Duty Verifier (26 Feb 2026 Scale 1/2 &amp; Scale 3)</h2>
    <div class="grid-2">
      <div>
        <label for="priceInput">Consideration / Property Price (HKD)</label>
        <input id="priceInput" type="number" min="0" step="10000" value="4600000">
      </div>
      <div>
        <label for="scaleInput">Instrument Scale &amp; Regime</label>
        <select id="scaleInput">
          <option value="res2026">Residential Scale 1/2 (On or after 26 Feb 2026)</option>
          <option value="nonres2026">Non-Residential Scale 3 (On or after 26 Feb 2026 / Pre-2026 Res)</option>
        </select>
      </div>
    </div>
    <div class="result-box">
      <div class="result-big" id="dutyOut">HK$77,500</div>
      <div class="meta" id="bandOut">Marginal relief HK$4,500,001 to HK$4,935,480: HK$67,500 + 10% of excess over HK$4,500,000</div>
      <div class="meta">Proved invariant: <code>HKRules.Rules.Cap117.StampDuty.scale2Post2026_monotone</code> · GovHK SHA-256: <code>{stamp_pin['sha256'][:16]}…</code></div>
    </div>
  </div>

  <div class="card">
    <h2 style="margin-top:0">Pre-Solved Post-26-Feb-2026 Stamp Duty Boundary Table (For Search Agents &amp; Audit)</h2>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th class="num">Price (HKD)</th>
            <th class="num">Residential (&ge;2026-02-26)</th>
            <th class="num">Scale 3 / Pre-2026</th>
            <th class="num">2026 Delta</th>
            <th>Statutory Formula Band</th>
          </tr>
        </thead>
        <tbody>
          {"".join(html_rows)}
        </tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2 style="margin-top:0">Connect Any MCP Agent (Claude Code, Cursor, Codex, Gemini)</h2>
    <p class="meta">6 low-token trap-signaling tools · <code>{len(holidays)}</code> live gazetted HK public holidays pinned (<code>{holiday_Pin['sha256'][:16]}…</code>) · Machine index: <a href="./llms.txt">llms.txt</a> · <a href="./llms-full.txt">llms-full.txt</a></p>
    <pre>{{\n  "mcpServers": {{\n    "hk-rules": {{\n      "command": "python3",\n      "args": ["-m", "server.mcp_server", "--stdio"]\n    }}\n  }}\n}}</pre>
  </div>
</main>
<script>
  function ceilDollar(num, den) {{
    return Math.floor((num + den - 1) / den);
  }}
  function evalCap117Cents(pCents, isRes2026) {{
    if (pCents <= 400000000) return [100, "Up to HK$4,000,000: fixed HK$100"];
    if (pCents <= 432378000) return [100 + ceilDollar(pCents - 400000000, 500), "Marginal relief HK$4,000,001..HK$4,323,780: HK$100 + 20% over HK$4M"];
    if (pCents <= 450000000) return [ceilDollar(pCents * 3, 20000), "HK$4,323,781..HK$4,500,000: 1.5% rounded up to HK$1"];
    if (pCents <= 493548000) return [67500 + ceilDollar(pCents - 450000000, 1000), "Marginal relief HK$4,500,001..HK$4,935,480: HK$67,500 + 10% over HK$4.5M"];
    if (pCents <= 600000000) return [ceilDollar(pCents * 9, 40000), "HK$4,935,481..HK$6,000,000: 2.25% rounded up to HK$1"];
    if (pCents <= 664286000) return [135000 + ceilDollar(pCents - 600000000, 1000), "Marginal relief HK$6,000,001..HK$6,642,860: HK$135,000 + 10% over HK$6M"];
    if (pCents <= 900000000) return [ceilDollar(pCents * 3, 10000), "HK$6,642,861..HK$9,000,000: 3.0% rounded up to HK$1"];
    if (pCents <= 1008000000) return [270000 + ceilDollar(pCents - 900000000, 1000), "Marginal relief HK$9,000,001..HK$10,080,000: HK$270,000 + 10% over HK$9M"];
    if (pCents <= 2000000000) return [ceilDollar(pCents * 3, 8000), "HK$10,080,001..HK$20,000,000: 3.75% rounded up to HK$1"];
    if (pCents <= 2173912000) return [750000 + ceilDollar(pCents - 2000000000, 1000), "Marginal relief HK$20,000,001..HK$21,739,120: HK$750,000 + 10% over HK$20M"];
    if (!isRes2026 || pCents <= 10000000000) return [ceilDollar(pCents * 17, 40000), "4.25% rounded up to HK$1"];
    if (pCents <= 10957447000) return [4250000 + ceilDollar((pCents - 10000000000) * 3, 1000), "Marginal relief HK$100,000,001..HK$109,574,470: HK$4,250,000 + 30% over HK$100M"];
    return [ceilDollar(pCents * 13, 20000), "Above HK$109,574,470: 6.5% rounded up to HK$1"];
  }}
  function updateCalc() {{
    const raw = Math.max(0, Number(document.getElementById("priceInput").value || 0));
    const isRes = document.getElementById("scaleInput").value === "res2026";
    const [hkd, band] = evalCap117Cents(Math.round(raw * 100), isRes);
    document.getElementById("dutyOut").textContent = "HK$" + hkd.toLocaleString("en-US");
    document.getElementById("bandOut").textContent = band;
  }}
  document.getElementById("priceInput").addEventListener("input", updateCalc);
  document.getElementById("scaleInput").addEventListener("change", updateCalc);
  updateCalc();
</script>
</body>
</html>
"""
    return {
        ".nojekyll": "",
        "llms.txt": llms_txt,
        "llms-full.txt": llms_full,
        "index.html": index_html,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Verify docs/ has zero drift.")
    args = parser.parse_args()

    outputs = build_outputs()
    if args.check:
        drifted = []
        for rel, expected in outputs.items():
            target = DOCS_DIR / rel
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                drifted.append(rel)
        if drifted:
            print(f"FAIL: docs/ drift detected in {drifted}. Run `python3 scripts/emit_pages.py`.", file=sys.stderr)
            return 1
        print(f"PASS: docs/ ({len(outputs)} files) matches compiled Lean 4 binary output.")
        return 0

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for rel, content in outputs.items():
        (DOCS_DIR / rel).write_text(content, encoding="utf-8")
    print(f"Wrote {len(outputs)} static GitHub Pages & llms.txt files to {DOCS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
