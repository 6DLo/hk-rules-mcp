## Summary

- **Related Issue(s):** Closes #<!-- issue number -->
- **Ordinance / Statutory Domain:** <!-- e.g., Cap. 485 MPFSO s.7AA(7), Cap. 117 First Schedule -->
- **Effective-Date Cutoff(s):** <!-- e.g., 2026-02-26 (routes pre- vs. post-cutoff regimes) -->
- **Primary Official Source URL(s):** <!-- e.g., https://www.ird.gov.hk/... or https://www.mpfa.org.hk/... -->

## Contributor Pre-Flight Checklist

Please review [CONTRIBUTING.md](https://github.com/DUCKJAIII/hk-rules-mcp/blob/main/CONTRIBUTING.md) and confirm each applicable item before requesting review:

- [ ] **No duplicate active PR / claimed issue & MIT terms:** Checked open PRs and issue assignees/`in-progress` claims for overlap and confirm this is an unpaid clean-room contribution under the MIT License.
- [ ] **Exact integer arithmetic (`0` floats):** All HKD amounts use integer cents (`1 HKD = 100`), hours use integer tenths, and `server/engine.py` raises `ValueError` on negative or invalid domain inputs.
- [ ] **Statutory accuracy & effective-date routing:** Pre-cutoff and post-cutoff regimes route by explicit `YYYY-MM-DD` dates, and per-person vs. aggregate caps match the ordinance text.
- [ ] **Strict MCP/REST validation (`#17` parity):** `server/mcp_server.py` uses `_req_int`, `_req_bool`, `_req_enum`, and `_req_iso_date` (no raw `int()` / `bool()` / `str()` casts, no `subprocess`), caps all array inputs (`maxItems` + `MAX_*`), and includes HTTP `422` bad-input tests.
- [ ] **Honest `verification_tier`:** Receipt reports `tier1_official_vectors` or `tier2_boundary_swept` unless every active parameter path is proved in Lean `4.36.0` (`tier3_lean4_proved`).
- [ ] **Modular fact pin & vector suite:** Official schedule is `SHA-256`-pinned in `facts/pins/<module>.json`, worked examples live in `vectors/suites/<module>.json` (leaving `facts/lock.json` and `vectors/official_test_vectors.json` untouched), and `python3 scripts/emit_pages.py --check` passes.
- [ ] **Verification suite passed locally:**
  - [ ] `./scripts/check.sh --fast` passed (`Tier 1` / `Tier 2` Python & Fact-Pin PRs)
  - [ ] `./scripts/check.sh` passed including `#print axioms` in `tests/Checks.lean` and differential parity in `tests/test_lean_parity.py` (`Tier 3` Lean `4.36.0` PRs)
