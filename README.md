# hk-rules-mcp

**Exact Hong Kong tax, stamp duty, fund, employment, MPF, visa, housing, and company-deadline calculators for AI assistants (MCP & REST).**

[Live Web Calculator (繁中 / EN)](https://duckjaiii.github.io/hk-rules-mcp/) · [llms.txt](https://duckjaiii.github.io/hk-rules-mcp/llms.txt) · [Benchmarks](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/benchmarks/README.md) · [Agent Skill (SKILL.md)](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SKILL.md) · [Contributing](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md)

General-purpose LLMs frequently miscalculate Hong Kong statutory rules — quoting superseded tax brackets, missing marginal-relief notches, or treating a non-holiday Saturday as an extended filing deadline. `hk-rules-mcp` equips Claude, Cursor, Codex, and Gemini with **27 deterministic calculators and verification tools** backed by official `.gov.hk` schedules (including 51 gazetted `2025–2027` public holidays) and Lean 4 mathematical proofs.

## Quick Install

Connect in seconds via **Claude Desktop**, **Claude Code**, **Cursor**, **Codex**, or **Gemini CLI**:

### Option A — Zero-Install Hosted Endpoint (Hong Kong `asia-east2`)

```json
{
  "mcpServers": {
    "hk-rules": {
      "type": "streamable-http",
      "url": "https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp?profile=compact"
    }
  }
}
```

### Option B — Local `uvx` (`stdio`, Offline with All Schedules Bundled)

```json
{
  "mcpServers": {
    "hk-rules": {
      "command": "uvx",
      "args": ["hk-rules-mcp", "--profile", "compact"]
    }
  }
}
```

- **Full tool list vs. compact router**: `?profile=compact` (`--profile compact`) exposes 4 low-token routing and verification tools (`manifest`, `evaluate`, `compare`, `audit_draft`) that dispatch all 23 rule calculators on demand. Remove `?profile=compact` / `"--profile", "compact"` to expose all **27 tools** directly, or filter by domain pack via `?packs=statutes,funds`.
- **Portable skill & local CLI**: Drop [SKILL.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SKILL.md) into your coding agent's skill folder for automatic integer-cent grounding, or install from source (`pip install -e .`) and run `hk-rules-mcp` (`stdio`) or `hk-rules-mcp --http` (REST + Streamable HTTP).

## What You Can Ask Your AI

- *"How much buyer stamp duty is payable on a HK$4.6M Hong Kong residential flat signed in July 2026?"* → Applies the post-26 Feb 2026 `10%` marginal-relief band (`HK$77,500`, preventing an outdated flat `2.25%` `HK$103,500` quote).
- *"Should a married couple earning HK$720k and HK$480k with QDAP and TVC contributions elect joint or separate Salaries Tax for 2026/27?"* → Enforces `HK$145k / HK$290k` allowances, the shared `HK$60,000` `QDAP + TVC` cap, and flags when joint election increases tax.
- *"An employee hired in 2020 at HK$25,000/month is made redundant in August 2026 with HK$90,000 in employer mandatory MPF. What is the net Severance Payment?"* → Splits pre/post **1 May 2025** service so employer mandatory MPF only offsets the pre-transition tranche.
- *"Our private company's Annual Return date was 2 May 2026 and we filed Form NAR1 on Monday 15 June 2026. Is it on time?"* → Catches the Companies Registry **Saturday non-extension rule** (`HK$870` escalating fee instead of `HK$105`).
- *"Audit every statutory figure and filing deadline in this draft client memo before we send it."* → `hk_rules_audit_draft` batch-verifies 1–20 numeric, boolean, and `YYYY-MM-DD` claims in one call with zero PII stored.

## What's Covered (27 Live MCP Tools Across 13 HK Domains)

| Domain | Plain-English Capabilities | MCP Tools |
| :--- | :--- | :--- |
| **Progressive Router & Draft Auditor** | Inspect active statutory cutoffs & tool schemas on demand, evaluate any rule, compare 2–8 scenarios side by side, or batch-audit 1–20 draft claims | `hk_rules_manifest`, `hk_rules_evaluate`, `hk_rules_compare`, `hk_rules_audit_draft` |
| **Salaries, Profits & Property Tax** (`Cap. 112`, `112A`) | `2025/26` & `2026/27` Salaries Tax, married joint vs. separate election + shared `HK$60k` QDAP/TVC cap, two-tier Corporate Profits Tax (`8.25% / 16.5%`), Property Tax vs. Personal Assessment, and `60%` IA + `10%/20%/30%` machinery pooling / `s.16G` write-offs | `hk_tax_eval`, `hk_salaries_joint_qdap_eval`, `hk_depreciation_eval` |
| **2026 Fund, Carry & Family Office Reforms** (`Cap. 112`) | **9 Dec 2026** Unified Fund Exemption (`ss.20AM–20AY`, `HK$240M` SAVR funds-of-one), multi-strategy pod carried interest (`Sch. 16D`), Family Office FIHV/FSPE `0%` concession (`Sch. 16E`), anti-round-tripping (`s.20AX` + `20%` loan/bullion), and `YoA 2025/26` retroactive transition routing | `hk_ufe_fund_eval`, `hk_carried_interest_eval`, `hk_fihv_family_office_eval`, `hk_fund_roundtrip_eval`, `hk_fund_2526_transition_eval` |
| **Property, Stamp Duty & Housing** (`Cap. 117`, `116`, `7`, `HA`) | **26 Feb 2026** residential (`6.5%` above `HK$100M` + 6 notches) & non-residential Scale 3 (`4.25%`) Stamp Duty, stock & lease duty, progressive domestic quarterly rates (`5% / 8% / 12%`), Subdivided Unit Part IVA rent/utility caps, and `2026/27` PRH / HOS / WSM / Green Form eligibility | `hk_stamp_duty_eval`, `hk_property_rates_eval`, `hk_sdu_tenancy_eval`, `hk_housing_eval` |
| **Employment & MPF** (`Cap. 57`, `485`, `608`) | **18 Jan 2026 `"468"`** continuous contract rule (including Note 1 new-hire exclusion), **1 May 2026 `HK$43.10/hr`** Minimum Wage & phased statutory holidays/annual leave, **1 May 2025** SP/LSP MPF-offset abolition, and MPF monthly contributions + 30-day new-hire holiday | `hk_employment_eval`, `hk_severance_lsp_eval`, `hk_mpf_eval` |
| **Corporate Deadlines, BR & Small Claims** (`Cap. 622`, `310`, `338`) | Form NAR1 late-fee tiers + Saturday trap, 30-day stamping holiday/T8/Black Rainstorm rollovers (`2025–2027` `1823` holidays), `s.610` AGM `9m / 6m` windows, **1 Apr 2026** Business Registration + PWIF levy, and Small Claims Tribunal `HK$75,000` gate & 4-tier filing fees | `hk_deadline_penalty_eval`, `hk_business_reg_eval`, `hk_small_claims_eval` |
| **Visas, 7-Year PR & Deposit Protection** (`Cap. 115`, `ImmD`, `Cap. 581`) | Enhanced QMAS (`6-of-12` gate), TTPS (`Cat A` 36-month stay + Eligible Universities check), `Sch. 1` 7-year continuous ordinary residence & 28-day extension window, and **1 Oct 2024 `HK$800,000`** Deposit Protection payout calculator | `hk_visa_eval`, `hk_deposit_protection_eval` |
| **Securities, Accounting & Demand Index** (`HKEX Ch. 14`, `Cap. 622 Sch. 3`) | `?packs=securities` HKEX Main Board Chapter 14 notifiable-transaction size tests (`5% / 25% / 75% / 100%`), `?packs=accounting` Cap. 622 Schedule 3 SME reporting-exemption gates, and the zero-PII agentic statutory demand index | `hk_hkex_ch14_notifiable_eval`, `hk_cap622_sch3_reporting_eval`, `hk_rules_demand_index` |

## Why Deterministic Grounding Matters (`10/10` vs. Illustrative `1/10` Baseline)

On our reproducible 10-prompt post-2025/2026 evaluation suite ([full scorecard & CLI runner](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/benchmarks/README.md)), an illustrative fixture of ungrounded pre-2026 answers (`benchmarks/fixtures/stale_pre2026_llm_responses.jsonl`, no model or date attribution) scores **`1/10`** with **`HK$3,789,266`** in cumulative numeric drift:

| Real-World Trap | `hk-rules-mcp` | Unassisted Baseline | Why Unassisted LLMs Miss It |
| :--- | :---: | :---: | :--- |
| **Cap. 117** `HK$105M` Residential Stamp Duty (`2026-06-15`) | `HK$5,750,000` | `HK$4,462,500` | Quotes pre-26 Feb 2026 `4.25%` cap (`-HK$1,287,500`) or skips `30%` notch |
| **Cap. 57** `"468"` New-Hire `10h, 10h, 50h, 20h` (first 4 wks) | `false` | `true` | Misses First Schedule **Note 1** excluding the first 3 weeks of employment |
| **Cap. 622K** Form `NAR1` Day 42 on Saturday, filed Monday | `HK$870` | `HK$105` | Falsely extends a non-holiday Saturday 42nd day to Monday |

```bash
python3 benchmarks/run_trap_benchmark.py --verify-ground-truth
python3 benchmarks/run_trap_benchmark.py --demo-baseline
```

## How Verification Works

Every evaluator computes in **exact integer cents and integer tenths of an hour** (floating-point math is blocked by CI AST checks) against `SHA-256`-locked clean-room parameter snapshots, and returns a machine-readable `verification_tier` alongside any `stale_weight_warning` for recent statutory cutoffs. Schedules that end or are reviewed on a known date (BR fees, rates concessions, Housing Authority limits, the minimum wage and ImmD's university lists) pin a `covered_until` date: past it, receipts still use the latest pinned figures but add `schedule_coverage_complete: false` and a `schedule_coverage_warning`, and step `verification_tier` down to `tier1_official_vectors`. Dates before the pinned figures start are either rejected or flagged the same way (`covered_from`).

<details>
<summary><strong>Under the hood: Lean 4.36.0 proofs, SHA-256 fact locks & local test commands</strong></summary>

- **Clean-Room Locked Parameters (`facts/`)**: `21` `SHA-256`-pinned official schedules across `DATA.GOV.HK` / `1823.gov.hk` (`51` gazetted public holidays for `2025–2027`), `elegislation.gov.hk`, `GovHK`, `IRD`, `Labour Department`, `ImmD`, `Companies Registry`, `HKMA / HKDPB`, `Housing Authority`, `MPFA`, `RVD`, and `Judiciary` (including the live `securities` (`HKEX` Ch. 14) and `accounting` (`Cap. 622 Sch. 3`) packs).
- **Stdlib-Only Integer Math Engine + FastAPI MCP/REST Runtime (`server/`)**: Zero-float arithmetic in `server/engine.py` and auto-discovered `server/rules/*.py` plugins (`263` official & clean-room test vectors), served over `stdio` and Streamable HTTP (`POST /mcp`, `POST /v1/eval/<tool>`) with per-IP rate limiting, allowlisted `roadmap.json` candidate-slug telemetry, Uvicorn socket access logs disabled by default (`HK_RULES_ACCESS_LOG=0`), and zero application payload/IP retention (managed cloud ingress platforms such as Google Cloud Run's `run.googleapis.com/requests` logs still record standard HTTP transport metadata under the cloud project's log-retention policy; see [SECURITY.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/SECURITY.md)).
- **Pure Lean `4.36.0` Kernel (`HKRules/`)**: Zero `Mathlib`, zero unproven axioms (`239` theorems auto-discovered via Lake globs, audited via auto-generated `.lake/build/ChecksGen.lean`, and classified in per-module `server/lean_kinds/*.json` fragments), compiling in under 3 seconds and differential-tested against Python in `tests/test_lean_parity.py`.
- **Run local verification**:
  ```bash
  pip install -e ".[dev]"
  bash scripts/check.sh --fast   # Fast Python, SHA-256 lock, Pages & 10-trap suite (no Lean install needed)
  bash scripts/check.sh          # Full Lean 4.36.0 kernel build + Python-vs-Lean differential parity
  ```

</details>

## Contributing

Know how a Hong Kong ordinance, tax allowance, regulatory threshold, or fee schedule works? You can ship a verified pure-Python rule plugin in ~10 minutes across 4 conflict-free files with **no Lean 4 install required** — read [CONTRIBUTING.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md) (or [AGENTS.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/AGENTS.md) for coding agents) and grab any `[Good First Issue]` or `[Help Wanted]` task on the issue tracker.

## Disclaimer & License

`hk-rules-mcp` is independent open-source software licensed under the [MIT License](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/LICENSE) and is **not** affiliated with or endorsed by the HKSAR Government, SFC, HKEX, or HKICPA. Calculations are deterministic clean-room formalizations of published statutory and market rules for developer verification and AI-agent grounding, not legal, tax, or investment advice; see [NOTICE](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/NOTICE) for upstream IP boundaries.

<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->
