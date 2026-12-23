## Summary

- **Related Issue(s):** Closes #<!-- issue number (or N/A) -->
- **Ordinance / Regulatory Domain (if rule PR):** <!-- e.g., Cap. 485 MPFSO s.7AA(7), Cap. 117 First Schedule -->
- **Effective-Date Cutoff(s) (if rule PR):** <!-- e.g., 2026-02-26 (routes pre- vs. post-cutoff regimes) -->
- **Primary Official Source URL(s) (if rule PR):** <!-- e.g., https://www.elegislation.gov.hk/... or https://www.ird.gov.hk/... -->

## Contributor Pre-Flight Checklist

Please review [CONTRIBUTING.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md) and tick each item before requesting review:

- [ ] **No duplicate active PR & clean-room MIT terms:** Checked open PRs / issue claims for overlap and confirm zero verbatim copyrighted prose, PDFs, or non-synthetic private-standard examples are included ([NOTICE](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/NOTICE)).
- [ ] **Exact integer arithmetic (`0` floats) & date routing (or N/A — docs/CI PR):** Monetary values use integer cents (`1 HKD = 100`), hours use integer tenths, negative/invalid inputs raise `ValueError`, and historical regimes route by `YYYY-MM-DD` effective dates.
- [ ] **Modular plugin & strict input validation (or N/A — docs/CI PR):** New rules live in `hk_rules_mcp/rules/<slug>.py` + `tests/suites/test_<slug>.py` using `req_int`, `req_bool`, `req_enum`, and `req_iso_date` from `hk_rules_mcp.rules` (bounded arrays, HTTP `422` tests, and `try / finally: RATE_LIMITER.configure(limit_rpm=None)` if rate limits are adjusted).
- [ ] **Modular `SHA-256` pin, vectors & honest `verification_tier` (or N/A — docs/CI PR):** Pin added in `facts/pins/<slug>.json`, `3+` vectors added in `vectors/suites/<slug>.json`, and receipt reports `tier1_official_vectors` / `tier2_boundary_swept` unless proved in Lean `4.36.0`.
- [ ] **Fast verification suite passed (`bash scripts/check.sh --fast`):** Passed locally across Python, `SHA-256` locks, Pages compilation, MCP Registry check, and 10-prompt benchmark.
- [ ] **Lean `4.36.0` kernel & parity (`bash scripts/check.sh`) (or N/A — no Lean changes):** Fragment added in `hk_rules_mcp/lean_kinds/<module>.json` (`--write-kinds`), `cliCommands` exported if adding a subcommand, and auto-generated `.lake/build/ChecksGen.lean` axiom audit + differential parity passed for `Tier 3` Lean PRs.
