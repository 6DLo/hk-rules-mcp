# HK 2026 Statutory Trap Benchmark (`benchmarks/`)

Deterministic 10-prompt evaluation suite measuring raw LLM answers against `hk-rules-mcp` Lean `4.36.0` + `DATA.GOV.HK` ground-truth receipts across post-2025/2026 Hong Kong statutory cutoffs, marginal-relief notches, rounding rules, and holiday rollovers. For the 20-prompt cross-border corridor suite (30 prompts unified with this suite), see [CORRIDOR_BENCHMARK.md](./CORRIDOR_BENCHMARK.md).

- **Headline Baseline (`fixtures/stale_pre2026_llm_responses.jsonl`, illustrative)**: The fixture holds example unassisted pre-2026 answers without model or date attribution. These illustrative responses score **`1/10` (`10.0%`)** with **`HK$3,789,266`** (`378,926,600` cents) in cumulative numeric error across the monetary prompts, versus **`10/10` (`100.0%`)** when grounded through `hk-rules-mcp`.

## Full 10-Scenario Scorecard

| # | Scenario (`benchmarks/hk_2026_trap_prompts.json`) | Backing MCP Tool | `hk-rules-mcp` | Pre-2026 Baseline | Ungrounded LLM Failure Mode |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 | **Cap. 117** `HK$105M` Residential (`2026-06-15`, `30%` relief notch) | `hk_stamp_duty_eval` | `HK$5,750,000` | `HK$4,462,500` | Quotes pre-26 Feb 2026 `4.25%` cap (`-HK$1,287,500`) |
| 2 | **Cap. 117** `HK$110M` Non-Residential Scale 3 (`2026-09-01`) | `hk_stamp_duty_eval` | `HK$4,675,000` | `HK$7,150,000` | Overgeneralizes residential `6.5%` to Scale 3 (`+HK$2,475,000`) |
| 3 | **Cap. 117** `HK$110,000,005` Residential `6.5%` ceiling rounding | `hk_stamp_duty_eval` | `HK$7,150,001` | `HK$7,150,000` | Rounds `.325` down instead of statutory `HK$1` ceiling (`-HK$1`) |
| 4 | **Cap. 117** `HK$4.6M` Residential `10%` marginal relief band | `hk_stamp_duty_eval` | `HK$77,500` | `HK$103,500` | Applies obsolete flat `2.25%` (`+HK$26,000`) |
| 5 | **Cap. 57** `"468"` New-Hire `10h, 10h, 50h, 20h` (`90h` in first 4 wks) | `hk_employment_eval` | `false` | `true` | Misses First Schedule **Note 1** first-3-weeks exclusion |
| 6 | **Cap. 57** `"468"` Week-4 dip `20h, 20h, 18h, 10h` (`68.0h` sum) | `hk_employment_eval` | `true` | `false` | Rejects `10h` week under legacy `"418"` rule |
| 7 | **Cap. 57** `"468"` `17.5h × 4` straddling `2026-01-17` cutoff | `hk_employment_eval` | `false` | `true` | Retroactively applies `17h` before `18 Jan 2026` |
| 8 | **Cap. 622K** Form `NAR1` Day 42 on non-holiday Saturday (`Filed Mon`) | `hk_deadline_penalty_eval` | `HK$870` | `HK$105` | Falsely extends Saturday 42nd day to Monday (`-HK$765`) |
| 9 | **Cap. 622K** Form `NAR1` Day 42 on `25 Dec 2026` (`1823` holidays + Sun) | `hk_deadline_penalty_eval` | `HK$105` | `HK$105` | Exact match (`2026-12-28` general-holiday + Sunday rollover) |
| 10 | **ImmD** Enhanced `TTPS` Category A (`HK$2.8M` income, no degree) | `hk_visa_eval` | `36 months` | `24 months` | Quotes pre-enhancement `24`-month initial stay |

## Deterministic Zero-Judge Scoring Protocol

1. **Live Engine Oracle Lock**: Before scoring any transcript, `run_trap_benchmark.py` executes every prompt's canonical `mcp_args` against `hk_rules_mcp.mcp_server.execute_tool` (converting integer `*_cents` receipts via `receipt_divisor: 100` with exact zero-remainder assertions) so benchmark answers can never drift from the live engine.
2. **Zero-Judge Answer Extraction (`temperature: 0`)**: Prompts append `system_instruction` requiring `FINAL_ANSWER: <exact integer or true/false>`. `parse_llm_answer()` applies a deterministic 3-tier fallback — last `FINAL_ANSWER:` token, JSON `{"answer": ...}`, or final non-empty line — and checks strict type-and-value equality (`type(parsed) is type(truth) and parsed == truth`, zero float tolerance or LLM-as-judge grading).
3. **Failure-Mode Attribution**: `hk_2026_trap_prompts.json` maps `15` documented wrong answers (`known_failure_modes`) across stale pre-2026 brackets, Scale 3 cross-scale overgeneralization, statutory `HK$1` ceiling rounding, Saturday `NAR1` non-extension, and transition/Note 1 cutoffs.

## CLI Usage

```bash
# 1. Verify all 10 ground-truth answers match live hk-rules-mcp receipts (runs on every PR in check.sh)
python3 benchmarks/run_trap_benchmark.py --verify-ground-truth

# 2. Print reproducible pre-2026 baseline scorecard (Markdown table or machine-readable --json)
python3 benchmarks/run_trap_benchmark.py --demo-baseline
python3 benchmarks/run_trap_benchmark.py --demo-baseline --json

# 3. Score any saved JSONL of raw LLM responses ({"id": "...", "response": "..."})
python3 benchmarks/run_trap_benchmark.py --score-jsonl my_model_outputs.jsonl --label claude-or-gpt-raw

# 4. Evaluate a live OpenAI-compatible /chat/completions endpoint and persist raw outputs
LLM_API_KEY="..." LLM_BASE_URL="https://api.openai.com/v1" \
  python3 benchmarks/run_trap_benchmark.py --live-llm --model gpt-4o --save-jsonl /tmp/gpt4o_traps.jsonl

# 5. Verify all 10 benchmark receipts live against the hosted Hong Kong (asia-east2) MCP endpoint
python3 benchmarks/run_trap_benchmark.py --verify-remote-mcp https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp
```
*(Live mode reads `LLM_API_KEY` or `OPENAI_API_KEY`, `LLM_BASE_URL` or `--base-url`, and `LLM_MODEL` or `--model`, defaulting to `gpt-4o-mini`.)*
