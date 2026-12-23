# Contributing to `hk-rules-mcp`

Welcome! If you know how a Hong Kong ordinance, tax deduction, regulatory threshold, or fee table works, you can ship a verified rule in **pure Python in about 10 minutes — no Lean 4 install required**.

`hk-rules-mcp` is an independent, unfunded public-good project under the [MIT License](./LICENSE) (see [NOTICE](./NOTICE) for clean-room upstream IP boundaries). All contributions are voluntary (`HK$` amounts in issue titles refer strictly to statutory or regulatory thresholds).

## Pick Your Path

| Path | What You Touch | Lean 4 Needed? | Typical Time |
| :--- | :--- | :---: | :---: |
| **1. Worked Test Vectors** | `vectors/suites/<slug>.json` (`3+` worked examples) | No | ~5 min |
| **2. Clean-Room Fact Pin** | `facts/<slug>.json` + `SHA-256` pin in `facts/pins/<slug>.json` | No | ~10 min |
| **3. Python Rule Plugin (`Tier 1 / 2`)** | `hk_rules_mcp/rules/<slug>.py` + `tests/suites/test_<slug>.py` (+ fact pin & vectors) | No (`--fast`) | ~15 min |
| **4. Lean `4.36.0` Proof (`Tier 3`)** | `HKRules/Rules/.../*.lean` (with `cliCommands`) + `hk_rules_mcp/lean_kinds/<module>.json` + parity test | Yes | ~30 min |

## Before You Start

1. **Draft-PR first (no need to ask permission)**: Check [Open Pull Requests](https://github.com/DUCKJAIII/hk-rules-mcp/pulls) and linked PRs on your target `[Good First Issue]` or `[Help Wanted]` issue to avoid duplicate work, then open a **Draft PR** (`Closes #<issue>`) early to signal work in progress (`Assignees` stays open until a Draft PR is up). Comment first only when clarifying a statutory ambiguity or changing an existing receipt schema. (When an ordinance has paired Python and Lean 4 issues, let the Python schema merge first or submit both in one PR.)
2. **Branch from `main` & run the fast check**:
   ```bash
   git fetch origin
   git checkout -b feat/<short-topic-slug> origin/main
   pip install -e ".[dev]"
   bash scripts/install-hooks.sh
   bash scripts/check.sh --fast
   ```
   *(Seeing skipped Lean parity tests during `bash scripts/check.sh --fast` is normal — CI runs the full Lean `4.36.0` kernel automatically on your PR.)*
3. **Merge conflicts caused by merge order**: If your PR is marked *Ready for review* and falls behind `main` only because other PRs merged first, a maintainer may merge `main` into your branch (when *Allow edits by maintainers* is enabled) to resolve purely mechanical conflicts — for example entries in `roadmap.json`. New Lean 4 proof modules use drop-in Lake globs, auto-generated `.lake/build/ChecksGen.lean` / `HKRulesRegistry.lean`, and per-module `hk_rules_mcp/lean_kinds/<module>.json` fragments so parallel proof PRs do not collide. Maintainers use a merge commit (never a rebase or force-push), run the full `bash scripts/check.sh`, and comment on the PR right away, so please `git pull` before pushing again. Draft PRs and conflicts that touch your logic are always left to you.

## 10-Minute Python Plugin Quickstart (4 Conflict-Free Files)

New rules use auto-discovered modular files so parallel contributor PRs never collide on `hk_rules_mcp/mcp_server.py`, `facts/lock.json`, `vectors/official_test_vectors.json`, or `tests/test_mcp_e2e.py`:

### 1. Clean-Room Schedule & SHA-256 Pin (`facts/<slug>.json` + `facts/pins/<slug>.json`)

Extract **bare numerical rates, thresholds, ratios, and `YYYY-MM-DD` effective dates only** (never copy verbatim `.gov.hk`, SFC, HKEX, or HKICPA/IFRS prose, PDFs, or illustrative examples; see [AGENTS.md](./AGENTS.md) and [NOTICE](./NOTICE)). Then record exact byte length and `SHA-256` in `facts/pins/<slug>.json`:

```json
{
  "file": "facts/<slug>.json",
  "upstream_url": "https://www.elegislation.gov.hk/hk/cap...",
  "retrieved_date": "2026-12-14",
  "sha256": "<64-hex-sha256>",
  "bytes": 512
}
```

If the figures stop on a published date or are revised on a regular review date (for example a fee table that runs to 31 March, or limits reviewed every 1 April), also pin `"covered_until": "YYYY-MM-DD"` (the last date the figures cover) and `"coverage_kind"` (`"finite_published_table"` or `"annual_review"`) in `facts/<slug>.json`. `"annual_review"` also covers pinned annual verification horizons when no embedded dated table row list is stored. Leave both out for structural statutes with neither a review calendar nor a verification horizon. If your evaluator accepts dates before the figures start instead of rejecting them, pin `"covered_from"` (the first date they cover) as well.

### 2. Modular Rule Evaluator (`hk_rules_mcp/rules/<slug>.py`)

Export `TOOLS`, `HANDLERS`, optional `PACK` (`"statutes"`, `"funds"`, `"securities"`, or `"accounting"`), and optional `STATUTORY_CUTOFFS`. Use exact integer cents (`HK$1 = 100`) and the strict validators from `hk_rules_mcp.rules`:

> **Signature heads-up:** `req_int`, `req_bool` (`default=...` required), and `req_enum` take `arguments` first, whereas `req_iso_date(arguments.get("field"), "field")` takes the raw field value directly.

```python
from __future__ import annotations
from typing import Any
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
STATUTORY_CUTOFFS = {"my_rule_cutoff": "2026-04-01"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_example_eval",
        "description": "Deterministic evaluator for ...",
        "inputSchema": {
            "type": "object",
            "required": ["amount_cents", "effective_date"],
            "properties": {
                "amount_cents": {"type": "integer", "minimum": 0},
                "effective_date": {"type": "string", "description": "YYYY-MM-DD"},
                "category": {"type": "string", "enum": ["standard", "concession"]},
                "is_exempt": {"type": "boolean"},
            },
        },
    }
]


def handle_hk_example_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    amount_cents = req_int(arguments, "amount_cents", min_val=0)
    eff_date = req_iso_date(arguments.get("effective_date"), "effective_date").isoformat()
    category = req_enum(arguments, "category", ("standard", "concession"), default="standard")
    is_exempt = req_bool(arguments, "is_exempt", default=False)
    schedule = load_fact_json("facts/<slug>.json")
    fee_cents = 0 if is_exempt else (amount_cents * int(schedule["rate_bps"])) // 10_000
    return {
        "ok": True,
        "fee_cents": fee_cents,
        "regime_applied": "post_2026_04_01" if eff_date >= "2026-04-01" else "pre_2026_04_01",
        "verification_tier": "tier2_boundary_swept",
        "fact_provenance": [fact_pin_for("facts/<slug>.json")],
    }


HANDLERS = {"hk_example_eval": handle_hk_example_eval}
```

If `facts/<slug>.json` pins `covered_until`, pass the receipt through `apply_schedule_coverage_guard` (also from `hk_rules_mcp.rules`) before returning it: `return apply_schedule_coverage_guard(res, fact_file="facts/<slug>.json", governing_date=eff_date, schedule_label="...")`. Past `covered_until` it keeps the latest pinned figures, adds `schedule_coverage_complete: false` and `schedule_coverage_warning`, and steps `verification_tier` down to `tier1_official_vectors`. Dates before a pinned `covered_from` are treated the same way.

### 3. Worked Vector Suite (`vectors/suites/<slug>.json`)

Add `3+` worked vectors with **globally unique `id` strings** (for HKEX, SFC non-statutory codes, or HKICPA/IFRS math, use clean-room synthetic numbers and set `"source_type": "clean_room_synthetic"`):

```json
{
  "vectors": [
    {
      "id": "cap000_example_standard_post2026",
      "tool": "hk_example_eval",
      "source_type": "clean_room_synthetic",
      "input": {"amount_cents": 1000000, "effective_date": "2026-05-01"},
      "expect": {"fee_cents": 50000, "regime_applied": "post_2026_04_01"}
    }
  ]
}
```

### 4. Boundary Sweeps & HTTP `422` Tests (`tests/suites/test_<slug>.py`)

Sweep `threshold - 1`, `threshold`, and `threshold + 1` to qualify for `"tier2_boundary_swept"`, and test HTTP `422` rejection on bad inputs (always resetting `RATE_LIMITER` in `try / finally` if adjusted):

```python
from fastapi.testclient import TestClient
from hk_rules_mcp.mcp_server import RATE_LIMITER, app


def test_example_http_422_guards() -> None:
    client = TestClient(app)
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        assert client.post("/v1/eval/hk_example_eval", json={"amount_cents": 12.5, "effective_date": "2026-05-01"}).status_code == 422
        assert client.post("/v1/eval/hk_example_eval", json={"amount_cents": True, "effective_date": "2026-05-01"}).status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
```

## Five Precision Checks That Save Review Round-Trips

1. **Zero Floats Anywhere**: `float` literals (`0.05`) and `float()` casts are AST-banned across `hk_rules_mcp/engine.py`, `hk_rules_mcp/rules/**/*.py`, and `HKRules/**/*.lean`. Use integer cents (`1 HKD = 100`), integer hour tenths (`17.5h = 175`), and exact statutory time units (`term_months > 60`, not coarse years).
2. **Exact Statutory Rounding & Cap Scope**: Match the ordinance's exact rounding (e.g., Cap. 117 rounds **up** to `HK$1`, whereas percentage levies may truncate or round half-up) and check per-person caps (`sum(min(x, cap) ...)`, e.g., VHIS) vs. shared pooled caps (`min(a + b, cap)`, e.g., `QDAP + TVC` `HK$60,000`).
3. **Never Overwrite Historical Regimes**: Route statutory amendments explicitly by `YYYY-MM-DD` effective dates (`2024-10-01` DPS, `2025-05-01` MPF offset, `2026-01-18` `"468"`, `2026-02-26` Stamp Duty).
4. **Strict Validation & Array Bounds**: Never use raw `int()`, `bool()`, or `str()` on JSON inputs (`isinstance(True, int)` is `True` in Python). Use `req_*` in plugins (`_req_*` only when editing core tools in `hk_rules_mcp/mcp_server.py`), cap every array (`maxItems` + `len(items) <= MAX_*`), and never `import subprocess` in `hk_rules_mcp/`.
5. **Honest `verification_tier` & Tier 3 Lean `4.36.0` Parity**: Report `"tier1_official_vectors"` or `"tier2_boundary_swept"` unless every active parameter path is proved in pure Lean `4.36.0` (zero `Mathlib`, zero `sorry` / `admit` / `axiom` / `native_decide` / `Float`), auto-discovered via `lakefile.toml` globs and audited via `.lake/build/ChecksGen.lean`, classified in its own `hk_rules_mcp/lean_kinds/<module>.json` fragment via `python3 scripts/lean_audit.py --write-kinds`, exporting `def cliCommands` (auto-registered in `HKRulesRegistry`), and parity-tested in `tests/suites/test_<slug>_lean_parity.py` (or `tests/test_lean_parity.py` for core rules) via `bash scripts/check.sh`. Step `verification_tier` down dynamically whenever unproved optional parameters are active.

*(Feature PRs never need manual `docs/` edits — `scripts/check.sh` runs `python3 scripts/emit_pages.py --check` in memory, and `.github/workflows/deploy-pages.yml` deploys GitHub Pages automatically after merge to `main`.)*

By submitting a contribution, you confirm your work is clean-room authored per [AGENTS.md](./AGENTS.md) and [NOTICE](./NOTICE) and licensed under the [MIT License](./LICENSE).

<details>
<summary><strong>Maintainer Appendix: Cloud Run (asia-east2), PyPI OIDC & Official MCP Registry Releases</strong></summary>

- **Hong Kong Cloud Run (`asia-east2`) Bootstrap & Manual Deploy**:
  Hardened non-root containers (`Dockerfile` / `Containerfile`, UID `10001`) run strictly inside `asia-east2` (`--min-instances=0`, `--max-instances=2`, `--cpu-throttling`, `HK_RULES_RATE_LIMIT_RPM=60`, zero-PII `GET /v1/telemetry/summary`):
  ```bash
  GCP_PROJECT_ID="<your-gcp-project-id>" bash scripts/setup_gcp_hk.sh
  GCP_PROJECT_ID="<your-gcp-project-id>" bash scripts/deploy_cloudrun_hk.sh --stamp
  ```
- **Automated Cloud Run Deploys on `main` (`.github/workflows/deploy-cloudrun-hk.yml`)**:
  Configure **all four** required GitHub repository variables — `GCP_PROJECT_ID`, `GCP_WIF_PROVIDER`, `GCP_DEPLOY_SA`, and `GCP_RUNTIME_SA` (plus optional `HK_RULES_PUBLIC_URL`) — so merges to `main` deploy automatically via GitHub OIDC.
- **Tagged Releases to PyPI & Official MCP Registry (`.github/workflows/release.yml`)**:
  Keep version strings synchronized across all 4 locations (`pyproject.toml`, `hk_rules_mcp/__init__.py:__version__`, and both `version` fields in `server.json`, while preserving `<!-- mcp-name: io.github.DUCKJAIII/hk-rules-mcp -->` in `README.md`), then push a `v*` tag:
  ```bash
  git tag v0.1.0 && git push origin v0.1.0
  # Or validate & publish server.json manually:
  mcp-publisher login github
  mcp-publisher validate server.json && mcp-publisher publish server.json
  ```
- **Static GitHub Pages (`docs/` + `llms.txt`)**:
  Enable under **Settings → Pages → Build and deployment → Source → GitHub Actions** (deployed automatically by `.github/workflows/deploy-pages.yml`).

</details>
