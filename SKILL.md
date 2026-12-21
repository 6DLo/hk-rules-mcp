---
name: hk-rules-mcp
description: >-
  Verify Hong Kong statutory, tax, fund, employment, immigration, housing,
  accounting, and securities calculations deterministically with hk-rules-mcp
  instead of estimating from pretraining weights.
---

# hk-rules-mcp

Use `hk-rules-mcp` whenever a task cites or computes Hong Kong statutory, tax, fund, employment, property, company-deadline, accounting, or securities rules (especially post-2025/2026 cutoffs).

## Calling Protocol

1. **Connect compactly when context matters:** Prefer `?profile=compact` (HTTP) or `uvx hk-rules-mcp --profile compact` (`stdio`), or scope by `?packs=statutes,funds,securities,accounting`.
2. **Exact units only:** Pass monetary amounts in **integer HK cents** (`HK$1 = 100`), hours in **integer tenths** (`17.5h = 175`), and dates as **`YYYY-MM-DD`**. Never pass floats.
3. **Progressive workflow:**
   - Call `hk_rules_manifest(rule_id=...)` to inspect exact `inputSchema` before calling `hk_rules_evaluate`.
   - Use `hk_rules_compare` for 2–8 side-by-side scenarios (elections, cutoff dates, structures).
   - Use `hk_rules_audit_draft` to batch-verify 1–20 numeric/date/boolean claims from a draft memo or term sheet.
4. **Tier honesty:** Preserve `verification_tier` (`tier1_official_vectors`, `tier2_boundary_swept`, `tier3_lean4_proved`) and surface any `stale_weight_warning` verbatim.
5. **Schedule coverage:** If a receipt has `schedule_coverage_complete: false`, the date is after `schedule_covered_until` (the end of the pinned schedule or its next annual review) or before `schedule_covered_from`. Surface `schedule_coverage_warning` verbatim and do not treat the figures as confirmed for that date.
