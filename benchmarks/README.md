# HK 2026 Statutory Trap Benchmark (`benchmarks/`)

Deterministic 10-prompt evaluation suite comparing raw LLM answers against `hk-rules-mcp` Lean 4.36.0 + `DATA.GOV.HK` ground-truth receipts across post-2025/2026 Hong Kong statutory regime traps:

- **Traps 1–4 (`Cap. 117` Stamp Duty, effective 26 Feb 2026):** `HK$105M` `30%` marginal-relief notch (`HK$5,750,000` vs pre-2026 `HK$4,462,500` or naive `6.5%` `HK$6,825,000`), Non-Residential Scale 3 `4.25%` split (`HK$4,675,000`), `HK$110,000,005` `6.5%` statutory `HK$1` ceiling rounding (`HK$7,150,001`), and `HK$4.6M` post-`HK$4M` `10%` marginal relief (`HK$77,500`).
- **Traps 5–7 (`Cap. 57` `"468"` Continuous Contract, effective 18 Jan 2026):** First Schedule **Note 1** first-3-weeks new-hire aggregate exclusion (`false`), Week-4 dip rescue (`20+20+18+10 = 68.0h` -> `true`), and non-retrospective `2026-01-17` straddle cutoff (`false`).
- **Traps 8–9 (`Cap. 622` Form `NAR1` Deadlines & `1823` Holidays):** Non-holiday Saturday 42nd-day non-extension trap (`HK$870`) vs. consecutive Christmas / Boxing Day general holiday + Sunday rollover (`HK$105`).
- **Trap 10 (`ImmD` Enhanced `TTPS` Category A):** `36`-month initial stay (`>= HK$2.5M` annual income, no degree required).

## Usage

```bash
# 1. Verify all 10 ground-truth answers match live hk-rules-mcp receipts (10/10)
python3 benchmarks/run_trap_benchmark.py --verify-ground-truth

# 2. Print reproducible pre-2026 baseline failure-mode scorecard (Markdown or --json)
python3 benchmarks/run_trap_benchmark.py --demo-baseline

# 3. Score any saved JSONL of raw LLM responses ({"id": "...", "response": "..."})
python3 benchmarks/run_trap_benchmark.py --score-jsonl my_model_outputs.jsonl --label claude-or-gpt-raw

# 4. Evaluate a live OpenAI-compatible /chat/completions endpoint directly
LLM_API_KEY="..." LLM_BASE_URL="https://api.openai.com/v1" \
  python3 benchmarks/run_trap_benchmark.py --live-llm --model gpt-4o

# 5. Verify all 10 benchmark receipts live against the hosted Hong Kong (asia-east2) MCP endpoint
python3 benchmarks/run_trap_benchmark.py --verify-remote-mcp https://hk-rules-mcp-2yj6tk5jxq-df.a.run.app/mcp
```
