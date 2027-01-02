# AGENTS.md — Coding-Agent & Contributor Contract

Standalone machine contract for coding agents (`Claude Code`, `Codex`, `Cursor`, `Gemini`) working in `hk-rules-mcp` (`150` live MCP tools: `12` core in `hk_rules_mcp/mcp_server.py` + `138` auto-discovered plugin tools across `137` modules in `hk_rules_mcp/rules/*.py`). See [NOTICE](./NOTICE) for MIT scope vs. upstream IP boundaries and [CONTRIBUTING.md](./CONTRIBUTING.md) for human walkthroughs.

## 1. File Boundaries for New Rules (Conflict-Free Plugin Architecture)

- **CREATE (new rule PRs)**:
  - `facts/<slug>.json` + `facts/pins/<slug>.json` (`SHA-256` digest + exact `bytes` + `https://` `upstream_url`).
  - `hk_rules_mcp/rules/<slug>.py` exporting `TOOLS`, `HANDLERS`, optional `PACK` in `("statutes", "funds", "securities", "accounting")`, and optional `STATUTORY_CUTOFFS`.
  - `vectors/suites/<slug>.json` (`{"vectors": [...]}` with `3+` worked vectors and globally unique `"id"` values across all suites).
  - `tests/suites/test_<slug>.py` (unit tests, `threshold - 1 / threshold / threshold + 1` boundary sweeps, HTTP `422` bad-input tests, and optional `test_<slug>_lean_parity.py` honoring `HK_RULES_REQUIRE_LEAN=1`).
- **DO NOT EDIT IN PLUGIN PRS**: Leave `hk_rules_mcp/mcp_server.py`, `hk_rules_mcp/engine.py`, `facts/lock.json`, `vectors/official_test_vectors.json`, `tests/test_mcp_e2e.py`, and compiled `docs/*` (`index.html`, `llms.txt`, `llms-full.txt`, `verifier.js`, `site.css`, `.nojekyll`) untouched unless specifically modifying a built-in core tool or Pages generator.
- **Required Root Files & Registry Marker**: `NOTICE` and `SKILL.md` must remain at repo root (`tests/test_mcp_e2e.py`), and `README.md` must retain `<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->` (`scripts/stamp_registry_url.py`, `tests/test_distribution.py`).

## 2. Progressive Verification Tiers & Honesty Rule

1. **`tier1_official_vectors` (Pure Python, Zero Lean)**: Exact integer-cent evaluator + `SHA-256` pin + `3+` worked vectors + modular pytest suite passing `bash scripts/check.sh --fast`.
2. **`tier2_boundary_swept`**: Adds automated bracket cliff (`threshold - 1`, `threshold`, `threshold + 1`) and monotonicity sweeps plus HTTP `422` validation tests in `tests/suites/test_<slug>.py`.
3. **`tier3_lean4_proved` (Lean `4.36.0` Kernel)**: Pure Lean `4.36.0` formalization under `HKRules/Rules/` (zero `Mathlib`, zero `Float`, zero `sorry` / `sorryAx` / `admit` / `axiom` / `native_decide`), auto-discovered via `lakefile.toml` globs, audited via auto-generated `.lake/build/ChecksGen.lean`, classified in per-module `hk_rules_mcp/lean_kinds/<module>.json` (`python3 scripts/lean_audit.py --write-kinds`), optionally exporting `def cliCommands` (auto-registered in `.lake/build/gen/HKRulesRegistry.lean`), and differential-tested against `.lake/build/bin/hk-rules` via full `bash scripts/check.sh`.
- **Tier Step-Down Honesty**: Never report `"tier3_lean4_proved"` on unproved Python-only code paths; step `verification_tier` down dynamically whenever unproved optional parameters are active.
- **Schedule Coverage Guard (`covered_until`, #142)**: A dated `facts/<slug>.json` whose figures end on a published date (`"coverage_kind": "finite_published_table"`) or are revised on a regular review cycle or pinned to an annual verification horizon (`"annual_review"`, replacing ad-hoc `PINNED_THROUGH_*` constants) pins `"covered_until": "YYYY-MM-DD"` (last covered date) beside the figures; structural statutes with neither a review calendar nor a verification horizon leave both keys unset. Handlers using such a file return `apply_schedule_coverage_guard(res, fact_file=..., governing_date=..., schedule_label=...)` from `hk_rules_mcp.rules`: past `covered_until` the latest pinned figures are kept, but the receipt gets `schedule_coverage_complete: false`, `schedule_coverage_warning` and `schedule_covered_until`, and `verification_tier` steps down to `tier1_official_vectors` (`stale_weight_warning` is never touched). If the evaluator accepts dates before the figures start, also pin `"covered_from"`: earlier dates get the same treatment, plus `schedule_covered_from`.

## 3. Hard Runtime, AST & Test Invariants

- **Zero Floating-Point Math**: `float` literals and `float()` casts are AST-banned in `hk_rules_mcp/engine.py`, `hk_rules_mcp/rules/**/*.py`, and `HKRules/**/*.lean`. Use integer HK cents (`1 HKD = 100`), integer hour tenths (`17.5h = 175`), and exact statutory time units (`term_months`, days). Raise `ValueError` on negative or invalid domain inputs.
- **Mandatory Effective-Date Routing**: Route statutory amendments by explicit `YYYY-MM-DD` cutoffs (`2024-10-01` Cap. 581 DPS, `2025-05-01` Cap. 57 MPF offset, `2026-01-18` Cap. 57 `"468"`, `2026-02-26` Cap. 117 Stamp Duty) without overwriting historical regimes.
- **Strict Input Validators & Teardown**:
  - In `hk_rules_mcp/rules/<slug>.py`, import `req_int`, `req_bool`, `req_enum`, `req_iso_date`, `load_fact_json`, `fact_pin_for` from `hk_rules_mcp.rules` (never raw `int()` / `bool()` / `str()`). Note signature asymmetry: `req_int(arguments, "k")`, `req_bool(arguments, "k", default=False)`, `req_enum(arguments, "k", (...))`, vs. **`req_iso_date(arguments.get("k"), "k")`**. (Private `_req_*` helpers are only for built-in tools inside `hk_rules_mcp/mcp_server.py`.)
  - Enforce `maxItems` in `inputSchema` and `len(items) <= MAX_*` in handlers for every list input.
  - Never `import subprocess` in `hk_rules_mcp/**/*.py`; never log payload values or raw client IPs.
  - Any test calling `RATE_LIMITER.configure(limit_rpm=...)` **must** reset `RATE_LIMITER.configure(limit_rpm=None)` in a `try / finally` block.
- **4-Stage Verification Gate (`bash scripts/check.sh [--fast]`)**:
  - `[1/4]` `lean_audit.py --emit-generated` + `lake build HKRules HKRulesRegistry hk-rules` + `ChecksGen.lean` axiom allowlist audit (skipped in `--fast`).
  - `[2/4]` `emit_pages.py --check`, `stamp_registry_url.py --check`, `run_trap_benchmark.py --verify-ground-truth`.
  - `[3/4]` `pytest` (with `pytest-xdist` `-n auto --dist worksteal` when installed) across `test_mcp_e2e.py`, `test_pages_parity.py`, `test_distribution.py`, `tests/suites`, and `tests/test_lean_parity.py` (`--fast` ignores `test_lean_parity.py`, `tests/suites/test_*_lean_parity.py`, `test_lean_parity_tool_level.py`, and `test_lean_cli_coverage_and_fuzz.py`; full / `--lean-only` enforces them with `HK_RULES_REQUIRE_LEAN=1`).
  - `[4/4]` `tests/test_lean_parity.py` differential parity check (folded into `[3/4]` so one worker pool schedules all suites together).

## 4. Clean-Room Copyright & Multi-Authority Sourcing Contract

Hong Kong ordinances and subsidiary legislation are subject to HKSAR Government copyright (Cap. 528 s. 182–183), and private accounting/market standards remain the copyright of their issuers even when referenced by statute. Under MIT, **zero verbatim upstream prose, PDFs, HTML snapshots, or taxonomies may be committed**:

- **Zero Verbatim Upstream Content (`facts/` CI-enforced)**: Only `.json` (and `.gitkeep`) files may exist under `facts/`. All `facts/**/*.json` strings are capped at `<= 300` chars (`<= 200` chars for `hk_regulator_nonstatutory` and `private_standard_body`), `clean_room_parameters` files are capped at `<= 16 KB`, and copyright markers (`"All rights reserved"`, `"IFRS Foundation"`, `"reproduced with permission"`, `"Illustrative Example"`) are banned across `facts/` and `vectors/suites/`.
- **HKICPA / IFRS Foundation (`hkicpa.org.hk`, `ifrs.org`)**: Implement statutory Cap. 622 Schedule 3 reporting-exemption size tests from `elegislation.gov.hk` and pure accounting math clean-room (citing standard identifiers like `"HKFRS 16"` only; `authority_class: "private_standard_body"`, `content_kind: "clean_room_parameters"`). Never copy HKFRS/SME-FRS prose, IASB/HKICPA Illustrative Examples, or IFRS XBRL taxonomies; all vectors must use `"source_type": "clean_room_synthetic"`.
- **HKEX (`hkex.com.hk`, `en-rules.hkex.com.hk`) & SFC Non-Statutory Codes (`sfc.hk`)**: Extract only numerical thresholds, percentage ratios, day-counts, and short rule citations (e.g., `"MB LR 14.07"`, `"Takeovers Code r. 26.1"`; `authority_class: "hk_regulator_nonstatutory"`, `content_kind: "clean_room_parameters"`). Never scrape or copy rulebook prose, Guidance Letters, or FAQ examples; use `"source_type": "clean_room_synthetic"` vectors only.
- **SFC Subsidiary Legislation (`Cap. 571D`, `Cap. 571N`) & HKSAR Statutes**: Point `upstream_url` to `elegislation.gov.hk` (or `.gov.hk` rate tables), extract bare statutory thresholds/rates only, and never paste verbatim legislative text.
- **`DATA.GOV.HK` Open Data (`1823.gov.hk` Holidays)**: Retain `source_provider` + `upstream_url` attribution and observe `DATA.GOV.HK` Terms of Use (no direct resale of raw Government Data; no endorsement; documented in [NOTICE](./NOTICE)).
