# Contributing to `hk-rules-mcp`

Thank you for helping build open, verifiable Hong Kong statutory infrastructure!

> **Unpaid MIT Open-Source Notice:** `hk-rules-mcp` is an independent, unfunded public-good project licensed under the [MIT License](./LICENSE). All contributions are voluntary — no monetary rewards or paid assignments are offered (`HK$` figures in issue titles refer strictly to statutory thresholds in Hong Kong ordinances).

## Four Ways to Contribute

You do **not** need Lean 4 installed to contribute statutory rules, government data pins, or worked examples. Every rule progresses through independent tiers:

1. **Domain Vectors (No Code Required)**: Add official worked examples from `.gov.hk` guides, FAQs, or Legislative Council briefs to `vectors/official_test_vectors.json`.
2. **Official Fact Pins (`JSON` + `SHA-256`)**: Snapshot published rate tables, schedules, or holiday calendars into `facts/<slug>.json` and lock their byte size and `SHA-256` digest in `facts/lock.json`.
3. **Pure-Python Statutory Evaluators (`Tier 1` / `Tier 2`, Zero Lean Required)**: Implement exact integer-cent evaluators in `server/engine.py` + MCP/REST validation in `server/mcp_server.py`, verified locally in seconds via `./scripts/check.sh --fast`.
4. **Lean `4.36.0` Formal Proofs (`Tier 3` Gold Badge)**: Formalize pure Lean `4.36.0` modules under `HKRules/Rules/` with constructive monotonicity/conservation theorems (`tests/Checks.lean`) and Python-vs-Lean differential parity (`tests/test_lean_parity.py`).

## Before You Start (Avoiding Duplicate PRs)

1. **Check open Pull Requests first**: Look at [Open Pull Requests](https://github.com/DUCKJAIII/hk-rules-mcp/pulls) to make sure another contributor does not already have an active PR for the same issue.
2. **Comment on the Issue**: Leave a short note on the target issue stating which tier/scope you are picking up.
3. **Paired Python + Lean 4 Issues**: When an ordinance has separate Python (`[Good First Issue]`) and Lean 4 (`[Help Wanted]`) issues, either wait for the Python schema to merge first so your Lean CLI matches its exact inputs/outputs, or submit both together in one unified PR.
4. **Branch from latest `main`**:
   ```bash
   git fetch origin
   git checkout -b feat/<short-topic-slug> origin/main
   pip install -e ".[dev]"
   ./scripts/check.sh --fast
   ```

## Engineering & Statutory Accuracy Checklist

Most review round-trips come from five recurring traps. Checking these upfront lets your PR pass CI and review on the first push:

### 1. Exact Integer Arithmetic & Statutory Precision (`server/engine.py`)

- **Zero Floating-Point Math**: Floating-point literals (`0.05`, `1.5`) and `float()` casts are **blocked by AST audit** in `server/engine.py` and `HKRules/**/*.lean`.
  - Represent HKD amounts in **exact integer cents** (`HK$22,500` = `2_250_000`).
  - Represent hours in **exact integer tenths** (`17.5h` = `175`).
  - Represent statutory time horizons at the ordinance's true unit granularity (for example, `term_months > 60` rather than coarse integer `term_years > 5` so a 66-month instrument is classified accurately).
- **Rounding Fidelity**: Match the ordinance's exact rounding rule — e.g., Cap. 117 stamp duty rounds **up to the nearest `HK$1`** (`ceil_div_dollar_cents`), whereas percentage levies on sub-dollar bases should document whether statutory truncation or half-up cent rounding (`(cents * rate + 50) // 100`) applies.
- **Per-Person vs. Pooled Caps**: Verify whether a statutory ceiling applies **per individual / per policy** (`sum(min(x, cap) for x in items)`, such as Cap. 112 s.26K VHIS `HK$8,000` per insured person) or as a **shared aggregate bucket** (`min(a + b, cap)`, such as Cap. 112 QDAP + TVC `HK$60,000`).
- **Effective-Date Routing**: Never overwrite historical statutory regimes when a rate or threshold changes. Route explicitly by `YYYY-MM-DD` effective dates (e.g., `2024-10-01` Cap. 584 `HK$500k -> HK$800k`, `2025-05-01` Cap. 57 MPF offset transition, `2026-01-18` Cap. 57 `"468"`, `2026-02-26` Cap. 117 Stamp Duty).
- **Direct Engine Guards**: Validate non-negative amounts and date ordering inside `server/engine.py` (`if amount_cents < 0: raise ValueError(...)`) so direct Python callers get the same safety guarantees as HTTP/MCP callers.

### 2. Strict MCP & REST Input Validation (`server/mcp_server.py`)

Never use raw `int(...)`, `bool(...)`, or `str(...)` casts on untrusted JSON tool arguments in `execute_tool`:
- In Python, `isinstance(True, int)` is `True` (`int(True) == 1`), `int(100.9)` silently truncates floats to `100`, `bool("false")` evaluates to `True`, and `str(arguments.get("date"))` turns JSON `null` into `"None"`.
- Always use the repository's strict validators in `server/mcp_server.py`:
  ```python
  income_cents = _req_int(arguments, "monthly_income_cents", min_val=0)
  exec_date = _req_iso_date(arguments.get("execution_date"), "execution_date").isoformat()
  category = _req_enum(arguments, "category", ("private", "guarantee", "public"), default="private")
  flag = _req_bool(arguments, "elected", default=False)
  ```
- **Bounded Arrays**: Every array parameter MUST enforce an explicit upper bound (`maxItems` in `inputSchema` and `len(items) <= MAX_*` in `execute_tool`) and validate each element's type and range (`0..MAX_INT_BOUND`, rejecting booleans and floats).
- **No Subprocesses or PII Logging**: `import subprocess` is banned by AST audit in `server/mcp_server.py`, and `TELEMETRY` must never record user payload values or raw client IP addresses.

### 3. Honest `verification_tier` Reporting

Every receipt declares `"verification_tier"`:
- `"tier1_official_vectors"`: Pure-Python rule backed by `3+` official `.gov.hk` worked examples in `vectors/official_test_vectors.json` and a `SHA-256` pin in `facts/lock.json`.
- `"tier2_boundary_swept"`: Includes automated `threshold - 1`, `threshold`, `threshold + 1` cliff and monotonicity sweeps in `tests/test_mcp_e2e.py`.
- `"tier3_lean4_proved"`: Proved in Lean `4.36.0` (`HKRules/Rules/`), audited via `#print axioms` in `tests/Checks.lean`, and differential-tested against `.lake/build/bin/hk-rules` in `tests/test_lean_parity.py`.

> **Important:** If you add new Python-only optional parameters to an existing `tier3_lean4_proved` tool (before the companion Lean 4 proof lands), dynamically step `"verification_tier"` down to `"tier1_official_vectors"` or `"tier2_boundary_swept"` whenever those unproved parameters are non-zero. Never label unproved code paths `tier3_lean4_proved`.

### 4. Fact Locking, Generated `docs/`, and Diff Hygiene

- **Pinning Official Snapshots**: Place structured official schedules in `facts/<slug>.json`, compute exact `bytes` and `sha256`, and add an entry with an `https://` official upstream URL to `facts/lock.json`.
- **Syncing `docs/` via `emit_pages.py`**: `scripts/check.sh` runs `python3 scripts/emit_pages.py --check`. After modifying `facts/lock.json` (or `scripts/emit_pages.py`), regenerate static assets instead of hand-editing generated marker sections in `docs/`:
  ```bash
  python3 scripts/emit_pages.py
  python3 scripts/emit_pages.py --check
  ```
- **Minimal, Merge-Friendly Diffs**:
  - In `vectors/official_test_vectors.json`, insert only your new test vectors without auto-reformatting unrelated existing vectors.
  - In `tests/test_mcp_e2e.py`, keep tool-count assertions flexible (`assert len(tools) == len(TOOLS) and len(TOOLS) >= 6`) so parallel rule PRs merge cleanly.
  - Include HTTP `422` negative validation tests (`client.post("/v1/eval/<tool>", json=bad_payload)`) for out-of-range, float, boolean, and malformed date inputs.

### 5. Lean `4.36.0` Proofs (`Tier 3` Contributions)

- Pure Lean `4.36.0` (`lean-toolchain`) with **zero `Mathlib`**, keeping full clean builds under 5 seconds.
- `sorry`, `sorryAx`, `admit`, `axiom`, `native_decide`, and `Float` are blocked by `test_lean_source_hygiene_and_reachability` and `scripts/check.sh`.
- Import every new `HKRules/Rules/<Cap>/<Module>.lean` file in `HKRules.lean`, add `#print axioms` lines for exported theorems in `tests/Checks.lean`, wire a CLI subcommand in `HKRules/Main.lean`, and add a Python-vs-Lean differential parity test in `tests/test_lean_parity.py`.

## Running the Verification Suite Before Opening a PR

- **Python / Fact-Pin PRs (`< 5s`, no Lean required)**:
  ```bash
  ./scripts/check.sh --fast
  ```
- **Lean `4.36.0` Proof & Parity PRs**:
  ```bash
  ./scripts/check.sh
  ```

By submitting a contribution, you agree that your work is clean-room authored from publicly published Hong Kong legislation and official government schedules and is licensed under the repository's [MIT License](./LICENSE).
