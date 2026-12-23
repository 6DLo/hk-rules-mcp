# Multi-Jurisdiction Statutory Corridor Trap Benchmark & Hallucination Scorecard

Deterministic 20-prompt cross-border evaluation suite (30 prompts when combined with the 10-prompt domestic Hong Kong 2026 suite) scoring raw LLM outputs against `hk-rules-mcp` receipts and the Lean 4.36.0 `HKRules.Kernel.ClaimAudit` batch verifier across five jurisdictions (Hong Kong, Singapore, the United States, the United Kingdom, and Ireland).

The illustrative baseline fixture (`benchmarks/fixtures/ungrounded_corridor_llm_responses.jsonl`) records representative unassisted failure modes across post-2024/2026 statutory cutoffs and strict-vs-inclusive boundary asymmetries without attributing outputs to any named model vendor or evaluation date. Users can score any live OpenAI-compatible `/chat/completions` model at temperature 0 with `benchmarks/run_corridor_trap_benchmark.py --live-llm`.

## 1. Headline Multi-Jurisdiction Scorecard (20 Cross-Border + 10 Domestic Traps)

| Track | Backing MCP Tool(s) | Jurisdictions | `hk-rules-mcp` | Illustrative Baseline | Verification Backbone |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Private Placement Corridor | `hk_corridor_private_placement_eval` | HK, SG, US | 10/10 (100.0%) | 1/10 (10.0%) | HK Tier 3 Lean 4 (5 SFC theorems) + SG/US Tier 2 |
| BEPS Pillar Two QDMTT Corridor | `hk_corridor_pillar2_qdmtt_eval` | HK, SG, UK, IE | 10/10 (100.0%) | 1/10 (10.0%) | HK Tier 3 Lean 4 (5 IRD theorems) + SG/UK/IE Tier 2 |
| Cross-Border Corridor Total | Both Corridor Plugins | HK, SG, US, UK, IE | 20/20 (100.0%) | 2/20 (10.0%) | Reconciled in 1 batch via `hk_rules_audit_draft` |
| HK Domestic 2026 Traps (`--include-domestic`) | Stamp Duty, Cap. 57, NAR1, ImmD | HK | 10/10 (100.0%) | 1/10 (10.0%) | Lean 4.36.0 + `DATA.GOV.HK` Fact Lock |
| Unified Headline Total (30 Prompts) | 6 Evaluators + `hk_rules_audit_draft` | HK, SG, US, UK, IE | 30/30 (100.0%) | 3/30 (10.0%) | Zero-float integer cents + Lean `ClaimAudit` |

## 2. Cumulative Monetary Drift Across Five Currencies

All monetary receipts in `hk-rules-mcp` are computed in exact integer minor units (`*_cents` or GBP pence) and reconciled at whole-unit scale (`receipt_divisor: 100`, proved exact by `HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff`). Drift is aggregated strictly per currency rather than summed across exchange rates:

| Currency | Cross-Border Suite Drift (20 Prompts) | Unified Suite Drift (30 Prompts) | Minor Units (Cross-Border) | `hk-rules-mcp` Drift | Primary Statutory Cliff Driving Error |
| :---: | ---: | ---: | ---: | ---: | :--- |
| HKD | 10,879,000 | 14,668,266 | 1,087,900,000 | 0 | Cap. 571D s. 5(2)(c) 1/3 associate share (+6,000,000) & Cap. 112 FY 2026 17% CbCR cliff (-4,879,000) |
| SGD | 277,700 | 277,700 | 27,770,000 | 0 | MAS 4 Oct 2024 SGD 200k DPT cap (+200,000) & FY 2025 9.6%/7.6% SG DTT SBIE (+77,700) |
| USD | 300,000 | 300,000 | 30,000,000 | 0 | 17 CFR 230.501(a)(5)(i)(B) 60-day cash-out mortgage clawback (+300,000) |
| GBP | 35,000 | 35,000 | 3,500,000 | 0 | UK F(No.2)A 2023 CbCR De Minimis strict less-than EUR 10M cliff (-35,000) |
| EUR | 100,000 | 100,000 | 10,000,000 | 0 | Ireland TCA 1997 Part 4A 12.5% trading ETR rescued by Routine Profits SBIE (+100,000) |

## 3. Private Placement Corridor Scorecard (Prompts 1 to 10)

| # | Jur. | Prompt ID | `hk-rules-mcp` | Baseline | Statutory Trap & Root-Cause Failure Attribution |
| :---: | :---: | :--- | :---: | :---: | :--- |
| 1 | HK | `pp_01_hk_cap571d_s5_real_estate_excluded` | `false` | `true` | Counts HKD 15M home equity toward Cap. 571D s. 5 liquid portfolio (0% real estate allowed; HKD 5M liquid fails HKD 8M) |
| 2 | HK | `pp_02_hk_cap571d_s5_associate_1_over_3_joint` | `6500000` | `12500000` | Overgeneralizes s. 5(2)(b) 100% spouse joint rule to 3-partner non-family account (s. 5(2)(c) splits 1/3 = HKD 3M; +HKD 6M error) |
| 3 | HK | `pp_03_hk_cap571d_s4_trust_corp_40m_assets_only` | `false` | `true` | Invents an HKD 8M portfolio limb for a s. 4 trust corporation (passes SG >SGD 10M and US >USD 5M, but HK s. 4 requires >=HKD 40M assets) |
| 4 | SG | `pp_04_sg_mas_oct2024_dpt_haircut_200k_cap` | `2100000` | `2300000` | Applies 50% haircut to SGD 800k crypto (SGD 400k) while missing the 4 Oct 2024 MAS SGD 200k hard cap (+SGD 200k error) |
| 5 | SG | `pp_05_sg_300k_inclusive_income_vs_strict_2m_npa` | `true` | `true` | Exact match: exact SGD 2M NPA and SGD 1M NFA fail strict `>`, rescued by inclusive >=SGD 300k 12-month income + opt-in |
| 6 | SG | `pp_06_sg_joint_opt_in_and_s272b_50_offeree_cap` | `false` | `true` | Conflates 18 final purchasers with SFA s. 272B 50-offeree cap (60 offerees > 50) and misses missing joint co-holder AI opt-in |
| 7 | US | `pp_07_us_rule501_60d_cashout_mortgage_clawback` | `850000` | `1150000` | Misses Rule 501(a)(5)(i)(B) deduction of USD 300k non-acquisition home-equity debt incurred 30 days pre-sale (+USD 300k error) |
| 8 | US | `pp_08_us_rule501_strict_gt_and_non_sec_cfa_cpa` | `false` | `true` | Misses strict `>` on exact USD 1M net worth / USD 200k income and hallucinates CFA/CPA as SEC-designated under Rule 501(a)(10) |
| 9 | HK+SG+US | `pp_09_corridor_corporate_asymmetry_hk_only` | `1` | `3` | Treats SG >SGD 10M and US >USD 5M corporate floors as inclusive `>=` (pushes US Rule 506(b) to 36 > 35 purchasers; only HK exempt) |
| 10 | HK+SG+US | `pp_10_corridor_series82_506c_self_cert_trap` | `1` | `2` | Credits Series 82 in US while missing that general solicitation forces Rule 506(c), where check-the-box self-certification fails (only SG s. 275 exempt) |

## 4. OECD BEPS Pillar Two QDMTT Corridor Scorecard (Prompts 11 to 20)

| # | Jur. | Prompt ID | `hk-rules-mcp` | Baseline | Statutory Trap & Root-Cause Failure Attribution |
| :---: | :---: | :--- | :---: | :---: | :--- |
| 11 | HK+SG+UK+IE | `p2_11_fy2024_straddle_uk_ie_live_vs_hk_sg_2025` | `2` | `4` | Retroactively applies HK Cap. 112 HKMTT and SG MMT Act DTT to FY 2024-01-01 (only UK and IE commenced on 2023-12-31) |
| 12 | HK+SG+UK+IE | `p2_12_wholly_domestic_uk_ie_vs_hk_sg_mne_only` | `2` | `0` | Assumes Pillar Two never covers wholly-domestic groups (UK DTT and IE QDTT cover wholly-domestic >=EUR 750M groups; HK and SG are MNE-only) |
| 13 | HK | `p2_13_hk_fy2026_cbcr_17pct_cliff_and_sbie` | `4879000` | `0` | Applies stale 15%/16% CbCR Simplified ETR in FY 2026 (16.5% fails FY 2026 17% step-up; triggers 5% on HKD 97.58M after 9.4%/7.4% SBIE) |
| 14 | HK | `p2_14_hk_zero_topup_mandatory_portal_filing` | `true` | `false` | Assumes 16.5% GloBE ETR (HKD 0 HKMTT) waives filing (Cap. 112 Part 4AA requires 6m notification and 15m/18m return for all in-scope MNEs) |
| 15 | SG | `p2_15_sg_fy2025_dtt_sbie_9_6_7_6_arithmetic` | `3299800` | `3377500` | Uses permanent 5%/5% SBIE instead of FY 2025 transitional 9.6% payroll / 7.6% asset carve-out on SGD 50M income at 8% ETR (+SGD 77,700 error) |
| 16 | SG | `p2_16_sg_mmt_act_2025_utpr_deferred_vs_uk_ie` | `false` | `false` | Exact match: SG MMT Act 2024 commenced DTT and MTT (IIR) on 2025-01-01 while leaving UTPR unimplemented |
| 17 | UK | `p2_17_uk_cbcr_de_minimis_strict_lt_10m_eur` | `35000` | `0` | Treats Transitional CbCR De Minimis EUR 10M revenue cap as inclusive `<=` (strict `< EUR 10M` fails at exact EUR 10M, triggering GBP 35,000 UK DTT) |
| 18 | IE | `p2_18_ie_tca1997_12m_registration_vs_6m_peers` | `12` | `6` | Overgeneralizes HK/SG/UK 6-month notification deadline to Ireland (TCA 1997 s. 111AAH grants 12 months after fiscal year-end) |
| 19 | HK+SG+UK+IE | `p2_19_utpr_safe_harbour_13m_fy_disqualified` | `false` | `true` | Checks 21% >= 20% UPE CIT rate and FY start <= 2025-12-31 while missing the strict <= 12-month fiscal year duration cap on Transitional UTPR Safe Harbour |
| 20 | IE | `p2_20_ie_12_5pct_routine_profits_sbie_zero_qdtt` | `0` | `100000` | Charges naive 2.5% top-up (15% - 12.5%) on EUR 4M Irish trading profit without checking Routine Profits SBIE (EUR 4.68M SBIE >= EUR 4M PBT -> EUR 0 QDTT) |

## 5. Deterministic Zero-Judge Scoring & Tier Honesty Protocol

1. Live Engine and Batch Audit Lock: Before grading any LLM output, `benchmarks/run_corridor_trap_benchmark.py` executes every prompt directly against `hk_rules_mcp.mcp_server.execute_tool`, resolves dotted nested receipt paths, asserts zero-remainder integer division on whole-currency scaling, and reconciles all 20 claims in one `hk_rules_audit_draft` batch call backed by `HKRules.Kernel.ClaimAudit`.
2. Tier Honesty Across Domestic and Foreign Legs: Composite corridor receipts emit `tier2_boundary_swept` with no top-level `lean_theorems`, while preserving `tier3_lean4_proved` and all 5 Lean 4 theorems inside `per_jurisdiction.HK` on Cap. 571D and MNE Cap. 112 Part 4AA evaluations (stepping the HK leg down on Prompt 12 when the corridor-level wholly-domestic exclusion overrides raw Cap. 112).
3. Zero-Judge Parsing and Root-Cause Attribution: Prompts enforce `FINAL_ANSWER: <value>` at `temperature: 0`. Grading uses strict Python type-and-value equality (`type(parsed) is type(truth) and parsed == truth`) with zero floating-point tolerance and maps 39 documented wrong values in `known_failure_modes` to exact statutory root causes.

## 6. Reproducible CLI Commands

From the repository root:

```bash
# 1. Verify all 20 cross-border receipts + single-batch hk_rules_audit_draft reconciliation
python3 benchmarks/run_corridor_trap_benchmark.py --verify-ground-truth

# 2. Verify all 30 receipts (10 domestic HK 2026 + 20 cross-border corridor traps)
python3 benchmarks/run_corridor_trap_benchmark.py --verify-ground-truth --include-domestic

# 3. Print the 20-prompt cross-border or 30-prompt unified Markdown / JSON scorecard
python3 benchmarks/run_corridor_trap_benchmark.py --demo-baseline
python3 benchmarks/run_corridor_trap_benchmark.py --demo-baseline --include-domestic
python3 benchmarks/run_corridor_trap_benchmark.py --demo-baseline --include-domestic --json

# 4. Filter to a single corridor plugin (private_placement or pillar2_qdmtt)
python3 benchmarks/run_corridor_trap_benchmark.py --demo-baseline --corridor private_placement
python3 benchmarks/run_corridor_trap_benchmark.py --demo-baseline --corridor pillar2_qdmtt

# 5. Evaluate any live OpenAI-compatible /chat/completions model at temperature 0
LLM_API_KEY="..." LLM_BASE_URL="https://api.openai.com/v1" \
  python3 benchmarks/run_corridor_trap_benchmark.py --live-llm --include-domestic \
  --model gpt-4o --save-jsonl /tmp/gpt4o_corridor_30.jsonl

# 6. Run the dedicated pytest suite (verifies all 39 known_failure_modes and Tier-3 step-down rules)
pytest -q tests/suites/test_corridor_trap_benchmark.py
```
