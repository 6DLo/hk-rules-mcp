# hk-rules-mcp

**Proof-carrying Hong Kong statutory rules and live government fact bridge in Lean 4 + Model Context Protocol (MCP).**

> **Disclaimer:** `hk-rules-mcp` is independent open-source software and is **not** affiliated with or endorsed by the HKSAR Government. Calculations are deterministic formalizations of published ordinances and government schedules for developer verification and AI-agent grounding, not legal or tax advice.

## Why This Exists

Existing Hong Kong open-data MCP servers are **read-only dataset pipes** — they fetch bus ETAs, restaurant snapshots, or raw ordinance text, leaving LLMs to perform fragile multi-bracket arithmetic and guess effective dates from stale pretraining weights.

`hk-rules-mcp` owns the missing **verified decision layer**:
- **Live Published Govt Facts (`facts/`)**: SHA-256-locked official snapshots, including **51 gazetted Hong Kong public holidays (`2025–2027`)** from `DATA.GOV.HK` / `1823.gov.hk` and published schedules from `GovHK`, `IRD`, `Labour Department`, `ImmD`, and `Companies Registry`.
- **Pure Lean 4.36.0 Statutory Kernel (`HKRules/`)**: Zero `Mathlib`, zero floating-point math, zero unproven assumptions, and full compilation in **under 3 seconds**. Every bracketed schedule carries machine-checked monotonicity and notch-continuity theorems.
- **Dual Agent Distribution (`MCP` + `GitHub Pages / llms.txt` + `Official MCP Registry`)**: A zero-dependency pure-Python integer-cent runtime (`server/engine.py`, differential-checked in CI against a 154 KB compiled Lean 4.36.0 binary) powers a **6-tool MCP & REST server** (`stdio` + Streamable HTTP `POST /mcp`) with PII-free demand telemetry and per-IP rate limiting, alongside pre-rendered **static HTML boundary tables + `llms.txt`** in `docs/`.

## Verified `v0.1.0` Statutory Coverage

| MCP Tool | Statutory Domain & Post-2025/2026 Traps Protected | Kernel-Proved Invariants (`tests/Checks.lean`) |
| :--- | :--- | :--- |
| `hk_stamp_duty_eval` | **Cap. 117 Stamp Duty**: **26 Feb 2026** Scale 1/2 (residential up to `6.5%` above HK$100M + 6 marginal-relief notches) & Scale 3 (non-residential `4.25%` cap), lease tiers, and `0.1% + HK$5` stock transfers rounded up to HK$1 | `scale2Post2026_monotone`, `scale2Post2026_whole_dollar`, `scale2Post2026_all_12_handoffs_no_drop`, `legco_2026_brief_benchmarks` |
| `hk_employment_eval` | **Cap. 57 Continuous Contract**: **18 Jan 2026 `"468"` Rule** (`17.0h/wk` or `68.0h` 4-week rolling sum), Labour Dept Note 1 first-3-weeks new-hire exclusion, and non-retrospective `"418"` straddle weeks | `legacy18h_implies_post2026_17h`, `note1_first_three_weeks_exclusion_trap`, `rule468_rescues_week4_dip`, `straddle_cutoff_jan_18_2026` |
| `hk_tax_eval` | **IRD 2025/26 & 2026/27 Tax**: Salaries Tax lower-of progressive (`2%–17%`) vs. two-tier standard rate (`15%/16%`), `HK$18,000` MPF deduction cap, and Corporate Two-Tiered Profits Tax (`8.25%` first HK$2M / `16.5%` excess) | `salaries_tax_never_exceeds_standard_rate`, `salaries_progressive_monotone`, `corp_profits_two_tier_le_flat` |
| `hk_visa_eval` | **ImmD Talent Visas**: Enhanced **QMAS 12-criterion General Points Test** (`6-of-12` gate) and **TTPS** Category A (`HK$2.5M`, 36-month stay) vs. Categories B & C (24-month stay) | `qmas_score_bounded`, `ttps_catA_grants_36m_without_degree` |
| `hk_deadline_penalty_eval` | **Cap. 622 Form NAR1 & Cap. 117 Stamping Deadlines**: Escalating NAR1 late-fee tiers (`HK$105` to `HK$3,480` / `HK$4,800`), **Saturday non-extension trap**, and live `DATA.GOV.HK` holiday + T8/Black Rainstorm rollovers | `nar1_saturday_does_not_extend`, `nar1_private_fee_monotone`, `nar1_public_fee_monotone` |
| `hk_rules_manifest` | Active statutory effective-date cutoffs, theorem list, and `SHA-256` live government fact pins | Verified by `facts/lock.json` integrity gate |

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

### 3. Connect to Claude Code / Cursor / Codex (`stdio`)

```json
{
  "mcpServers": {
    "hk-rules": {
      "command": "python3",
      "args": ["-m", "server.mcp_server", "--stdio"]
    }
  }
}
```

### 4. Zero-Burn Cloud Run (`asia-east2` Hong Kong) + GitHub Actions OIDC + Official MCP Registry

Deploy the hardened non-root container (`Dockerfile` / `Containerfile`) strictly inside Hong Kong (`asia-east2` Cloud Run + `asia-east2-docker.pkg.dev` Artifact Registry, zero cross-region build/storage egress) with `--min-instances=0`, `--max-instances=2`, `--cpu-throttling`, per-IP sliding-window rate limiting (`HK_RULES_RATE_LIMIT_RPM=60`), and PII-free structured demand telemetry (`GET /v1/telemetry/summary`, zero payload values logged):

```bash
# One-time HK GCP + Artifact Registry cleanup + GitHub OIDC bootstrap
GCP_PROJECT_ID="<your-gcp-project-id>" ./scripts/setup_gcp_hk.sh

# Manual deploy (builds & pushes directly to asia-east2 Artifact Registry)
GCP_PROJECT_ID="<your-gcp-project-id>" ./scripts/deploy_cloudrun_hk.sh --stamp

# Publish to Official MCP Registry
mcp-publisher login github
mcp-publisher validate && mcp-publisher publish
```

Once `GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, and `GCP_DEPLOY_SA` are set as GitHub repository variables, `.github/workflows/deploy-cloudrun-hk.yml` builds and deploys automatically to `asia-east2` on merges to `main`.

### 5. Free Static Hosting via GitHub Pages (`docs/`)

`docs/` contains pre-rendered HTML boundary tables, an interactive browser verifier, and `llms.txt` / `llms-full.txt` generated directly from the verified engine (`python3 scripts/emit_pages.py`). Enable for free on GitHub under **Settings → Pages → Build and deployment → Deploy from a branch (`main`, `/docs`)**.

## Contributing

We welcome bite-sized statutory rule PRs from developers, legal engineers, and coding agents! Read [AGENTS.md](./AGENTS.md) and pick any open `[Rule Bounty]` or `[Proof Bounty]` on the issue tracker.

## License

MIT
