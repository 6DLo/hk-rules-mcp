# AGENTS.md — Contributor & Coding-Agent Contract

`hk-rules-mcp` bridges **SHA-256-locked Hong Kong published government facts** (`DATA.GOV.HK`, `GovHK`, `IRD`, `Labour Department`, `ImmD`, `Companies Registry`, `HKMA / HKDPB`, `Housing Authority`, `MPFA`) with **verified statutory evaluators** over MCP, REST, and static GitHub Pages (`docs/` + `llms.txt`).

Read [CONTRIBUTING.md](./CONTRIBUTING.md) alongside this contract before opening an Issue or Pull Request.

## Progressive Verification Tiers (Fast Dev Speed + Formal Proof Moat)

Lean 4 proofs **never block** shipping a new Hong Kong rule or Budget-Day rate update. Every rule declares its `verification_tier` in its Proof-Carrying Receipt and graduates asynchronously:

1. **`tier1_official_vectors` (Ship in Minutes — Pure Python, Zero Lean Required)**:
   - Implement exact integer-cent arithmetic in `server/rules/<module>.py` (exporting `TOOLS`, `HANDLERS`, and optional `STATUTORY_CUTOFFS` for conflict-free auto-discovery, or `server/engine.py` for core rules; floating-point literals and `float()` casts are blocked by AST check) with explicit non-negative and domain `ValueError` guards.
   - Pin official `.gov.hk` / statutory body JSON or schedule metadata in `facts/pins/<module>.json` (`SHA-256` + exact byte length; legacy core pins live in `facts/lock.json`).
   - Add at least 3 official worked examples to `vectors/suites/<module>.json` (without modifying `vectors/official_test_vectors.json`) and modular tests in `tests/suites/test_<module>.py`, run `python3 scripts/emit_pages.py --check`, and verify `./scripts/check.sh --fast`.
2. **`tier2_boundary_swept` (Automated Cliff & Monotonicity Sweep)**:
   - Add automated bracket boundary sweeps (`threshold - 1`, `threshold`, `threshold + 1` cent/day) and HTTP `422` bad-input rejection tests in `tests/test_mcp_e2e.py`.
3. **`tier3_lean4_proved` (Gold Badge — Async `[Help Wanted]` Lean Proof PRs)**:
   - Formalize the rule in pure Lean `4.36.0` (zero `Mathlib`, zero `Float`, zero `sorry` / `admit` / `axiom` / `native_decide`) under `HKRules/Rules/`, import it in `HKRules.lean`, register `#print axioms` in `tests/Checks.lean`, wire `HKRules/Main.lean`, and add a differential parity test in `tests/test_lean_parity.py` proving `server/engine.py == .lake/build/bin/hk-rules` via full `./scripts/check.sh`.

> **Tier Honesty Rule:** Never report `"tier3_lean4_proved"` on unproved Python-only code paths. When extending an existing Tier 3 tool with new Python-only parameters, step `verification_tier` down dynamically whenever those unproved parameters are active.

## Core Invariants Enforced by `./scripts/check.sh`

- **Exact Integer Arithmetic Only**: Represent HKD in integer cents (`1 HKD = 100 cents`) and hours in integer tenths (`17.5h = 175`). Zero `float` in `server/engine.py`, `server/rules/**/*.py`, or `HKRules/**/*.lean`.
- **Mandatory Effective-Date Routing**: Route statutory amendments by explicit `YYYY-MM-DD` cutoffs (such as `2024-10-01` Cap. 581 DPS, `2025-05-01` Cap. 57 MPF offset abolition, `2026-01-18` Cap. 57 `"468"`, and `2026-02-26` Cap. 117 Stamp Duty) rather than overwriting historical regimes.
- **Strict MCP & REST Input Validation (`server/mcp_server.py`)**: Always validate tool inputs via `_req_int`, `_req_bool`, `_req_enum`, and `_req_iso_date` (never raw `int()` / `bool()` / `str()` casts), cap all list lengths (`MAX_*` + `maxItems`), never `import subprocess` in `server/`, and never log payload values or raw IPs in `TELEMETRY`.
- **Generated Pages Sync (`docs/`)**: Never hand-edit generated marker regions in `docs/index.html`, `docs/llms.txt`, or `docs/llms-full.txt`; verify in-memory compilation via `python3 scripts/emit_pages.py --check` in PRs (GitHub Actions deploys compiled `docs/` automatically on `main`).
- **Open-Texture Restraint & Clean-Room Sourcing**: Accept discretionary human judgments as explicit boolean inputs, verify deterministic statutory calculations downstream, and ground every rate, threshold, and test vector directly in public `.gov.hk` / statutory sources under unpaid MIT open-source terms.
