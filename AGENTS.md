# AGENTS.md — Contributor & Coding-Agent Contract

`hk-rules-mcp` bridges **SHA-256-locked Hong Kong published government facts** (`DATA.GOV.HK`, `GovHK`, `IRD`, `Labour Department`, `ImmD`, `Companies Registry`) with **verified statutory evaluators** over MCP, REST, and free static GitHub Pages (`docs/` + `llms.txt`).

## Progressive Verification Tiers (Fast Dev Speed + Formal Proof Moat)

Lean 4 proofs **never block** shipping a new Hong Kong rule or Budget-Day rate update. Every rule declares its `verification_tier` in its Proof-Carrying Receipt and graduates asynchronously:

1. **`tier1_official_vectors` (Ship in 5 Minutes — Pure Python, Zero Lean Required)**:
   - Implement exact integer-cent arithmetic in `server/engine.py` (floating-point literals and `float()` casts are blocked by AST check).
   - Pin official `.gov.hk` / `DATA.GOV.HK` JSON or table metadata in `facts/lock.json` (`SHA-256`).
   - Add at least 3 official government worked examples to `vectors/official_test_vectors.json`, run `python3 scripts/emit_pages.py`, and verify `./scripts/check.sh --fast` (passes in `< 1s` without Lean installed).
2. **`tier2_boundary_swept` (Automated Cliff & Monotonicity Sweep)**:
   - Add automated bracket boundary sweeps (`threshold - 1`, `threshold`, `threshold + 1` cent) in `tests/test_mcp_e2e.py`.
3. **`tier3_lean4_proved` (Gold Badge — Async `[Help Wanted]` Lean Proof PRs)**:
   - Formalize the rule in pure Lean `4.36.0` (zero `Mathlib`, zero unproven assumptions) under `HKRules/Rules/`, register `#print axioms` in `tests/Checks.lean`, and add a differential parity test in `tests/test_lean_parity.py` proving `server/engine.py == .lake/build/bin/hk-rules`.

## Core Invariants Enforced by `./scripts/check.sh`

- **Exact Integer Arithmetic Only**: Represent HKD in integer cents (`1 HKD = 100 cents`) and hours in integer tenths (`17.5h = 175`). Zero `float` in `server/engine.py` or `HKRules/**/*.lean`.
- **Mandatory Effective-Date Routing**: Route statutory amendments by explicit `YYYY-MM-DD` cutoffs (such as `2026-01-18` Cap. 57 `"468"` and `2026-02-26` Cap. 117 Stamp Duty) rather than overwriting historical regimes.
- **Open-Texture Restraint**: Accept discretionary human judgments as explicit boolean inputs; verify deterministic calculations downstream.
- **Clean-Room Official Sourcing**: Ground every rate, threshold, and test vector directly in official public `.gov.hk` / `DATA.GOV.HK` sources.
