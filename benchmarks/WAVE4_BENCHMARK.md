# Wave 4 Hong Kong Statutory Trap Benchmark (`benchmarks/wave4_2026_trap_prompts.json`)

Deterministic 12-prompt clean-room synthetic evaluation suite (22 prompts when rolled up with the 10-prompt core domestic suite in `hk_2026_trap_prompts.json`) scoring raw LLM outputs against `hk-rules-mcp` tool receipts and `hk_rules_audit_draft` batch reconciliation across six Wave 4 Hong Kong evaluators.

The illustrative baseline fixture (`benchmarks/fixtures/ungrounded_wave4_llm_responses.jsonl`) encodes representative unassisted error modes without attributing outputs to any named model vendor or evaluation date. All prompts carry `"source_type": "clean_room_synthetic"` and contain no verbatim statutory or regulator prose.

## 1. Headline Scorecard (Wave 4-12 & Core-10 + Wave-4-12 Rollup)

| Track | Backing MCP Tools | `hk-rules-mcp` | Illustrative Baseline | Accuracy (`bps`) |
| :--- | :--- | :---: | :---: | :---: |
| Pillar: `securities` | `hk_sfc_takeovers_r26_eval`, `hk_cap571_doi_eval` | 4/4 (100.00%) | 0/4 (0.00%) | `0` bps |
| Pillar: `statutes` | `hk_rd_patent_box_eval`, `hk_cap344_bmo_procurement_eval`, `hk_sickness_parental_leave_eval`, `hk_cap619_competition_eval` | 8/8 (100.00%) | 1/8 (12.50%) | `1250` bps |
| Wave 4 Total (12 Prompts) | All 6 Wave 4 Evaluators | 12/12 (100.00%) | 1/12 (8.33%) | `833` bps |
| Core 2026 Domestic (10 Prompts) | Stamp Duty, Cap. 57, NAR1, ImmD | 10/10 (100.00%) | 1/10 (10.00%) | `1000` bps |
| Unified Rollup (`--include-core`, 22 Prompts) | 10 Evaluators + `hk_rules_audit_draft` | 22/22 (100.00%) | 2/22 (9.09%) | `909` bps |

## 2. Cumulative Absolute HKD Drift (Illustrative Baseline)

All monetary receipts are evaluated in exact integer HK cents (`receipt_divisor: 100` where whole-HKD output is requested). Share counts (`w4_02`) and owner counts (`w4_08`) are excluded from HKD monetary drift totals.

| Suite | Illustrative HKD Drift (Whole HKD) | Minor Units (`*_cents`) | `hk-rules-mcp` Drift |
| :--- | ---: | ---: | ---: |
| Wave 4 (5 monetary prompts) | 23,399,400 | 2,339,940,000 | 0 |
| Core-10 + Wave-4-12 Rollup (`--include-core`) | 27,188,666 | 2,718,866,600 | 0 |

## 3. Clean-Room 12-Scenario Matrix

| # | Pillar | Prompt ID | Tool | `hk-rules-mcp` | Baseline | Trap Focus |
| :---: | :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | `securities` | `w4_01_sfc_r26_note11_disposal_reset_mgo` | `hk_sfc_takeovers_r26_eval` | `true` | `false` | Note 11 trailing 12m low disposal reset (40% -> 34% -> 35%, +1.5% => +2.5% > 2%) |
| 2 | `securities` | `w4_02_sfc_r26_exact_50pct_creeper_headroom` | `hk_sfc_takeovers_r26_eval` | `500000` | `50000000` | Exact 50.00% stays in creeper band anchored to 48.50% trailing 12m low |
| 3 | `securities` | `w4_03_cap571_doi_truncated_band_non_crossing` | `hk_cap571_doi_eval` | `false` | `true` | Floor-truncated integer band non-crossing (5.12% -> 5.9999% stays in band 5) |
| 4 | `securities` | `w4_04_cap571_doi_prohibited_long_short_netting` | `hk_cap571_doi_eval` | `true` | `false` | Prohibited long/short netting (5.99% -> 6.00% long with 1.20% short triggers filing) |
| 5 | `statutes` | `w4_05_cap112_patent_box_nexus_uplift_s14_5` | `hk_rd_patent_box_eval` | `1428500` | `1263500` | Sch. 17FD 5% Patent Box 30% OECD nexus uplift + s. 14(5) two-tiered forfeiture |
| 6 | `statutes` | `w4_06_cap112_sch45_rd_split_type_b_a_subsidised` | `hk_rd_patent_box_eval` | `10200000` | `11400000` | Sch. 45 HK Type B (300%/200%) vs non-DLRI overseas Type A (100%) vs subsidised (0%) |
| 7 | `statutes` | `w4_07_cap344_lsmp_in_person_excludes_proxies` | `hk_cap344_bmo_procurement_eval` | `false` | `true` | Post-2025-07-13 LSMP excludes proxies from `min(ceil(5% * owners), 100)` floor |
| 8 | `statutes` | `w4_08_cap344_lsmp_mega_estate_100_owner_cap` | `hk_cap344_bmo_procurement_eval` | `100` | `200` | Mega-estate 100-owner cap on 5% LSMP in-person voting floor |
| 9 | `statutes` | `w4_09_cap57_maternity_14wk_80k_rmlp_cap` | `hk_sickness_parental_leave_eval` | `360000` | `392000` | 14-week maternity weeks 1-10 uncapped + weeks 11-14 HK$80,000 RMLP cap |
| 10 | `statutes` | `w4_10_cap57_sickness_3_isolated_days_zero_pay` | `hk_sickness_parental_leave_eval` | `0` | `2400` | 3 consecutive non-pregnancy sick days return HK$0 under s. 33(3) |
| 11 | `statutes` | `w4_11_cap619_sch1_s5_sacc_disqualification` | `hk_cap619_competition_eval` | `false` | `false` | Sch. 1 s. 5 HK$200M SME safe harbour disqualified on s. 2(1) price fixing |
| 12 | `statutes` | `w4_12_cap619_s93_top3_years_of_5_penalty_cap` | `hk_cap619_competition_eval` | `65000000` | `87000000` | s. 93(3)(b) 10% cap over top 3 HK local turnover years across 5 infringement years |

## 4. Methodology & Verification Guarantees

- **Zero Floating-Point Runner**: `benchmarks/run_wave4_trap_benchmark.py` uses Python stdlib only and computes all percentages in exact integer basis points (`accuracy_bps = (passed * 10000) // total`).
- **Live Oracle & Batch Audit Reconciliation**: `--verify-ground-truth` checks every prompt against `hk_rules_mcp.mcp_server.execute_tool`, enforces exact integer division when `receipt_divisor` is set, and reconciles claims in batches of `<= 20` through `hk_rules_audit_draft`.
- **Tier-Agnostic Compatibility**: Wave 4 plugins progress from `tier2_boundary_swept` to `tier3_lean4_proved` independently; tests assert each finding's `verification_tier` is in `{"tier2_boundary_swept", "tier3_lean4_proved"}` so the suite stays honest both before and after Lean formalization lands.
- **Clean-Room Hygiene**: Prompts, failure diagnostics, and baseline responses use synthetic figures only (`"source_type": "clean_room_synthetic"`), zero verbatim upstream prose, and zero copyright markers.

## 5. Repo-Relative CLI Usage

```bash
# 1. Verify all 12 Wave 4 ground-truth receipts + hk_rules_audit_draft reconciliation
python3 benchmarks/run_wave4_trap_benchmark.py --verify-ground-truth

# 2. Verify unified 22-prompt rollup (core 10 + Wave 4 12)
python3 benchmarks/run_wave4_trap_benchmark.py --verify-ground-truth --include-core

# 3. Print Markdown or JSON scorecards for the illustrative baseline
python3 benchmarks/run_wave4_trap_benchmark.py --demo-baseline
python3 benchmarks/run_wave4_trap_benchmark.py --demo-baseline --include-core
python3 benchmarks/run_wave4_trap_benchmark.py --demo-baseline --json

# 4. Filter by pillar (securities or statutes)
python3 benchmarks/run_wave4_trap_benchmark.py --demo-baseline --pillar securities
python3 benchmarks/run_wave4_trap_benchmark.py --demo-baseline --pillar statutes

# 5. Evaluate a live OpenAI-compatible /chat/completions endpoint at temperature 0
LLM_API_KEY="..." LLM_BASE_URL="https://api.openai.com/v1" \
  python3 benchmarks/run_wave4_trap_benchmark.py --live-llm --include-core \
  --model gpt-4o --save-jsonl /tmp/gpt4o_wave4_22.jsonl

# 6. Run the dedicated pytest suite
pytest -q tests/suites/test_wave4_trap_benchmark.py
```
