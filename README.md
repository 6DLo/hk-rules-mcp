# hk-rules-mcp

**Proof-carrying Hong Kong statutory, accounting, securities, and fund rules bridge in Lean 4 + Model Context Protocol (MCP).**

> **Disclaimer & Clean-Room IP Notice:** `hk-rules-mcp` is independent open-source software and is **not** affiliated with or endorsed by the HKSAR Government, SFC, HKEX, or HKICPA. Calculations are deterministic clean-room formalizations of published statutory and market rules for developer verification and AI-agent grounding, not legal, tax, or investment advice. See [NOTICE](./NOTICE) for MIT scope vs. upstream IP boundaries.

## Why This Exists

Existing Hong Kong open-data MCP servers are **read-only dataset pipes** — they fetch bus ETAs, restaurant snapshots, or raw ordinance text, leaving LLMs to perform fragile multi-bracket arithmetic and guess effective dates from stale pretraining weights.

`hk-rules-mcp` owns the missing **verified decision layer**:
- **Clean-Room Locked Rule Parameters (`facts/`)**: SHA-256-locked official schedules and thresholds, including **51 gazetted Hong Kong public holidays (`2025–2027`)** from `DATA.GOV.HK` / `1823.gov.hk`, plus published schedules from `elegislation.gov.hk`, `GovHK`, `IRD`, `Labour Department`, `ImmD`, `Companies Registry`, `HKMA / HKDPB`, `Housing Authority`, `RVD`, and `Judiciary` (ready for `SFC`, `HKEX`, and clean-room `Cap. 622 / HKICPA` rules).
- **Pure Lean 4.36.0 Statutory Kernel (`HKRules/`)**: Zero `Mathlib`, zero floating-point math, zero unproven assumptions, and full compilation in **under 3 seconds**. Every bracketed schedule carries machine-checked monotonicity and notch-continuity theorems (`tests/Checks.lean`).
- **Dual Agent Distribution (`MCP` + `GitHub Pages / llms.txt` + `Official MCP Registry`)**: A zero-dependency pure-Python integer-cent runtime (`server/engine.py` + `server/rules/`, differential-checked in CI against a compiled Lean 4.36.0 binary) powers an **18-tool MCP & REST server** (`stdio` + Streamable HTTP `POST /mcp`) with **constant-token `?profile=compact` progressive routing**, authority packs (`statutes`, `funds`, `securities`, `accounting`), PII-free demand telemetry, per-IP rate limiting, a portable [SKILL.md](./SKILL.md), and pre-rendered **static HTML boundary tables + `llms.txt`** in `docs/`.

## HK 2026 Statutory Benchmark (`10/10` Verified vs. `1/10` Pre-2026 Baseline)

Reproducible 10-prompt evaluation suite ([`benchmarks/`](./benchmarks/README.md)) across post-2025/2026 Hong Kong statutory cutoffs and boundary rules:

| # | Statutory Scenario (`benchmarks/hk_2026_trap_prompts.json`) | `hk-rules-mcp` | Pre-2026 Baseline | Ungrounded LLM Failure Mode |
| :---: | :--- | :---: | :---: | :--- |
| 1 | **Cap. 117** `HK$105M` Residential (`2026-06-15`, `30%` relief notch) | `HK$5,750,000` | `HK$4,462,500` | Quotes pre-26-Feb-2026 `4.25%` cap (`-HK$1,287,500`) |
| 2 | **Cap. 117** `HK$110M` Non-Residential Scale 3 (`2026-09-01`) | `HK$4,675,000` | `HK$7,150,000` | Overgeneralizes residential `6.5%` to Scale 3 (`+HK$2,475,000`) |
| 3 | **Cap. 117** `HK$110,000,005` Residential `6.5%` ceiling rounding | `HK$7,150,001` | `HK$7,150,000` | Rounds `.325` down instead of statutory `HK$1` ceiling |
| 4 | **Cap. 117** `HK$4.6M` Residential `10%` marginal relief band | `HK$77,500` | `HK$103,500` | Applies obsolete flat `2.25%` (`+HK$26,000`) |
| 5 | **Cap. 57** `"468"` New-Hire `10h, 10h, 50h, 20h` (`90h` in first 4 wks) | `false` | `true` | Misses First Schedule **Note 1** first-3-weeks exclusion |
| 6 | **Cap. 57** `"468"` Week-4 dip `20h, 20h, 18h, 10h` (`68.0h` sum) | `true` | `false` | Rejects `10h` week under legacy `"418"` rule |
| 7 | **Cap. 57** `"468"` `17.5h × 4` straddling `2026-01-17` cutoff | `false` | `true` | Retroactively applies `17h` before `18 Jan 2026` |
| 8 | **Cap. 622K** Form `NAR1` Day 42 on non-holiday Saturday (`Filed Mon`) | `HK$870` | `HK$105` | Falsely extends Saturday 42nd day to Monday |
| 9 | **Cap. 622K** Form `NAR1` Day 42 on `25 Dec 2026` (`1823` holidays + Sun) | `HK$105` | `HK$105` | Exact match (`2026-12-28` rollover) |
| 10 | **ImmD** Enhanced `TTPS` Category A (`HK$2.8M` income, no degree) | `36 months` | `24 months` | Quotes pre-enhancement `24`-month initial stay |

```bash
# Verify all 10 receipts locally or live against the hosted Hong Kong (asia-east2) MCP endpoint
python3 benchmarks/run_trap_benchmark.py --verify-ground-truth
python3 benchmarks/run_trap_benchmark.py --verify-remote-mcp https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp

# Score any raw LLM JSONL or OpenAI-compatible /chat/completions endpoint
python3 benchmarks/run_trap_benchmark.py --demo-baseline
```

## Verified Coverage (18 Live MCP Tools Across Authority Packs)

| MCP Tool | Pack | Domain & Post-2025/2026 Rules Protected | Verification Tier / Kernel Theorems (`tests/Checks.lean`) |
| :--- | :---: | :--- | :--- |
| `hk_rules_manifest` | `meta` | Active cutoffs, SHA-256 `fact_lock`, pack catalog, and on-demand `rule_id` `inputSchema` inspection | Verified by `facts/lock.json` & `facts/pins/*.json` clean-room integrity gate |
| `hk_rules_evaluate` | `meta` | Constant-token progressive-disclosure router dispatching any registered `hk_*` rule tool | Preserves target tool `verification_tier` & `stale_weight_warning` |
| `hk_rules_compare` | `meta` | Side-by-side evaluator for 2–8 scenarios (elections, cutoffs, structures) with exact cent spreads | Honest lowest `verification_tier` across compared scenarios |
| `hk_rules_audit_draft` | `meta` | Closed-loop batch auditor reconciling 1–20 numeric/date/boolean draft claims against exact receipts | Honest lowest `verification_tier` & zero-PII audit summary |
| `hk_stamp_duty_eval` | `statutes` | **Cap. 117 Stamp Duty**: **26 Feb 2026** Scale 1/2 (`6.5%` >HK$100M + 6 notches), Scale 3 (`4.25%`), historical Scale 1 Part 2, leases, `0.1% + HK$5` stock transfers | **Tier 3**: `scale2Post2026_monotone`, `scale2Post2026_whole_dollar`, `scale2Post2026_all_12_handoffs_no_drop`, `scale1Part2_monotone` |
| `hk_employment_eval` | `statutes` | **Cap. 57 / Cap. 608**: **18 Jan 2026 `"468"` Rule** (`17.0h/wk` or `68.0h/4-wk`), Note 1 first-3-wks exclusion, `"418"` straddle, statutory holidays/annual leave, May 2026 `HK$43.10/hr` SMW | **Tier 3** (`continuous_468`): `legacy18h_implies_post2026_17h`, `note1_first_three_weeks_exclusion_trap`, `rule468_rescues_week4_dip`, `straddle_cutoff_jan_18_2026` |
| `hk_severance_lsp_eval` | `statutes` | **Cap. 57 SP / LSP**: **1 May 2025 MPF-offsetting abolition** two-tranche calculator (`HK$22,500` wage cap, `HK$390,000` total cap, ERMC vs ERVC isolation) | **Tier 2**: boundary-swept & `facts/pins/cap57_sp_lsp_mpf_offset_20250501.json` |
| `hk_tax_eval` | `statutes` | **IRD Cap. 112 Tax**: Salaries Tax (`2%–17%` vs `15%/16%`), QDAP/TVC/VHIS/rent shared-cap deductions, Corporate Two-Tier Profits Tax (`8.25%/16.5%`), Property Tax & Personal Assessment | **Tier 3** (base) / **Tier 1** (deductions): `salaries_tax_never_exceeds_standard_rate`, `corp_profits_two_tier_le_flat`, `qdap_tvc_shared_cap_bounded` |
| `hk_visa_eval` | `statutes` | **ImmD Talent & Cap. 115 PR**: Enhanced **QMAS** (`6-of-12` gate), **TTPS** Cat A (`HK$2.5M`, 36m) vs B/C (24m), Aggregate List university verification, and `pr_7yr` continuous ordinary residence | **Tier 3** (base) / **Tier 1** (uni lookup): `qmas_score_bounded`, `ttps_catA_grants_36m_without_degree` |
| `hk_deadline_penalty_eval` | `statutes` | **Cap. 622 NAR1 & AGM / Cap. 117 Stamping**: Escalating NAR1 fees (`HK$105–HK$4,800`), Saturday non-extension trap, `1823` holiday + T8/Black Rain rollovers, Cap. 622 s.610 AGM windows | **Tier 3** (`nar1` / `stamping_30d` within 2025–2027): `nar1_saturday_does_not_extend`, `stamping_rollover_lands_on_unblocked_day` |
| `hk_deposit_protection_eval` | `statutes` | **Cap. 581 DPS**: **1 Oct 2024 HK$800,000** per-depositor limit, joint-account equal shares, `>60m` time-deposit & structured-deposit exclusions | **Tier 3**: `dps_payout_le_statutory_limit`, `dps_joint_equal_share_conservation`, `dps_cutoff_2024_10_01_jump` |
| `hk_housing_eval` | `statutes` | **Housing Authority**: **2026-04-01** PRH income/asset ceilings (`1–10+` persons, Remark 2 all-elderly `2x`), HOS/WSM White Form, Green Form/GSH, `5%` MPF deduction (`HK$1,500` cap) | **Tier 2**: boundary-swept & `ha_income_asset_limits.json` |
| `hk_property_rates_eval` | `statutes` | **Cap. 116 Rates**: Progressive domestic rates (`5% / 8% / 12%` on `HK$550k / HK$800k` bands) + quarterly concessions & 3% Government rent | **Tier 2**: boundary-swept (`server/rules/cap116_rates.py`) |
| `hk_business_reg_eval` | `statutes` | **Cap. 310 Business Registration**: 1-year / 3-year fees and **1 Apr 2026** PWIF levy resumption | **Tier 2**: boundary-swept (`server/rules/cap310_br.py`) |
| `hk_small_claims_eval` | `statutes` | **Cap. 338 / Cap. 338B Small Claims Tribunal**: `HK$75,000` jurisdictional gate, split-claim bar, and 4-tier filing fee schedule | **Tier 2**: boundary-swept (`server/rules/cap338_sct.py`) |
| `hk_carried_interest_eval` | `funds` | **Cap. 112 Sch. 16D (9 Dec 2026 CSA)**: Multi-strategy pod carry non-tainting & Pillar Two GMT employee 100% Salaries Tax exclusion delinking | **Tier 3**: `pod_carry_non_tainting`, `gmt_employee_salaries_delinked`, `carry_allocation_conservation` |
| `hk_fihv_family_office_eval` | `funds` | **Cap. 112 Sch. 16E (9 Dec 2026 CSA)**: FIHV/FSPE `0%` tax concession, `>=95%` ownership, `HK$240M` 3-yr SAVR, `2-FTE / HK$2M` SFO substance, uncapped precious metals | **Tier 2**: boundary-swept (`server/rules/cap112_fihv_2026.py`) |
| `hk_fund_roundtrip_eval` | `funds` | **Cap. 112 ss.20AX–20AY**: Anti-round-tripping `30%` general vs `20%` loan/bullion sleeve overlays and single-taxation sleeve union | **Tier 3**: `natural_person_fund_of_one_zero_general_deeming`, `roundtrip_single_taxation_upper_bound` |

*(Authority packs `securities` and `accounting` are active in the router and `roadmap.json` for upcoming clean-room HKEX, SFC, and Cap. 622 Sch. 3 / HKFRS math plugins.)*

## Quick Start

### 1. Fast Python Mode (Zero Lean Install — Ships Rules in 5 Minutes)

```bash
pip install -e ".[dev]"
./scripts/check.sh --fast
```

### 2. Full Lean 4.36.0 Kernel + Differential Parity Referee

```bash
./scripts/check.sh
```

### 3. Connect to Claude Code / Cursor / Codex / Gemini CLI (`Remote HTTP` or `stdio`)

Zero-install remote Streamable HTTP (`asia-east2` Hong Kong) — add `?profile=compact` for constant-token 4-tool routing (`manifest`, `evaluate`, `compare`, `audit_draft`) or `?packs=statutes,funds` to filter by authority pack:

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

Or run locally over `stdio` in one line via `uvx` (zero network calls at runtime, SHA-256 facts bundled in the wheel; pass `--profile compact` or `--packs funds` as needed):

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

Drop [SKILL.md](./SKILL.md) into Claude Code / Codex / Gemini CLI skill folders for lightweight progressive-disclosure routing. From a local source checkout (`pip install -e .`), `hk-rules-mcp` (default `stdio`), `hk-rules-mcp --http`, and `python3 -m server.mcp_server --stdio` are all supported.

### 4. Zero-Burn Cloud Run (`asia-east2` Hong Kong) + GitHub Actions OIDC + Official MCP Registry

Deploy the hardened non-root container (`Dockerfile` / `Containerfile`) strictly inside Hong Kong (`asia-east2` Cloud Run + `asia-east2-docker.pkg.dev` Artifact Registry, zero cross-region build/storage egress) with `--min-instances=0`, `--max-instances=2`, `--cpu-throttling`, per-IP sliding-window rate limiting (`HK_RULES_RATE_LIMIT_RPM=60`), and PII-free structured demand telemetry (`GET /v1/telemetry/summary`, zero payload values logged):

```bash
# One-time HK GCP + Artifact Registry cleanup + GitHub OIDC bootstrap
GCP_PROJECT_ID="<your-gcp-project-id>" ./scripts/setup_gcp_hk.sh

# Manual deploy (builds & pushes directly to asia-east2 Artifact Registry)
GCP_PROJECT_ID="<your-gcp-project-id>" ./scripts/deploy_cloudrun_hk.sh --stamp

# Validate & publish to Official MCP Registry manually (or push a v* tag for OIDC CI release)
mcp-publisher login github
mcp-publisher validate && mcp-publisher publish
```

Once `GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, and `GCP_DEPLOY_SA` are set as GitHub repository variables, `.github/workflows/deploy-cloudrun-hk.yml` builds and deploys automatically to `asia-east2` on merges to `main`. Pushing a version tag (`git tag v0.1.0 && git push origin v0.1.0`) triggers `.github/workflows/release.yml` to verify version parity, smoke-test the isolated wheel, publish to **PyPI** via OIDC Trusted Publishing (`environment: pypi`), register both `uvx` and `streamable-http` endpoints in the **Official MCP Registry** via GitHub OIDC, and create the **GitHub Release**.

### 5. Free Static Hosting via GitHub Pages (`docs/`)

`docs/` contains pre-rendered HTML boundary tables, an interactive browser verifier, and `llms.txt` / `llms-full.txt` generated directly from the verified engine (`python3 scripts/emit_pages.py`). Enable for free on GitHub under **Settings → Pages → Build and deployment → Source → GitHub Actions** (deployed automatically by `.github/workflows/deploy-pages.yml` on merges to `main`).

## Contributing

We welcome volunteer open-source statutory rule and Lean 4 proof PRs under the MIT License! Read [AGENTS.md](./AGENTS.md) and pick any open `[Good First Issue]` or `[Help Wanted]` task on the issue tracker.

## License

MIT

<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->
