"""End-to-end verification tests for hk-rules-mcp Lean proofs, fact pins, MCP server, telemetry, and Registry."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import (  # noqa: E402
    RATE_LIMITER,
    TELEMETRY,
    TOOLS,
    app,
    execute_tool,
    load_lock,
)

# Construct forbidden token regex dynamically so this test file itself stays clean
BANNED_LEAN_RE = re.compile(
    r"\b("
    + "|".join(
        [
            "sor" + "ry",
            "sor" + "ryAx",
            "adm" + "it",
            "axi" + "om",
            "native_" + "decide",
            "Flo" + "at",
            "uns" + "afe",
            "implemented_" + "by",
            "ext" + "ern",
            "cs" + "imp",
            "par" + "tial",
            "opa" + "que",
            "trust" + "Compiler",
            "add" + "Decl",
            "dbg_" + "trace",
        ]
    )
    + r")\b"
)


def test_lean_source_hygiene_and_reachability() -> None:
    import tomllib

    lakefile = tomllib.loads((REPO_ROOT / "lakefile.toml").read_text(encoding="utf-8"))
    hk_lib = next((lib for lib in lakefile.get("lean_lib", []) if lib.get("name") == "HKRules"), None)
    assert hk_lib is not None, "lakefile.toml must define [[lean_lib]] name = 'HKRules'"
    globs = list(hk_lib.get("globs", []))
    assert globs, "HKRules library in lakefile.toml must declare recursive globs"

    def _covered_by_globs(mod_name: str) -> bool:
        for pat in globs:
            if pat.endswith(".+"):
                prefix = pat[:-2] + "."
                if mod_name.startswith(prefix):
                    return True
            elif pat.endswith(".*"):
                prefix = pat[:-2]
                if mod_name == prefix or mod_name.startswith(prefix + "."):
                    return True
            elif mod_name == pat:
                return True
        return False

    lean_files = sorted((REPO_ROOT / "HKRules").rglob("*.lean"))
    assert len(lean_files) >= 8

    for lf in lean_files:
        src = lf.read_text(encoding="utf-8")
        hit = BANNED_LEAN_RE.search(src)
        assert hit is None, f"Banned unproven/float token {hit.group(0)!r} found in {lf}"
        if lf.name != "Main.lean":
            rel_mod = ".".join(lf.relative_to(REPO_ROOT).with_suffix("").parts)
            assert _covered_by_globs(rel_mod), f"{rel_mod} is not covered by HKRules globs {globs} in lakefile.toml"


def test_lean_checks_covers_all_referenced_theorems() -> None:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import lean_audit  # noqa: E402

    discovered_theorems = set(lean_audit.public_theorems())
    assert len(discovered_theorems) >= 30

    referenced = lean_audit._referenced_theorems(REPO_ROOT)

    missing = sorted(referenced - discovered_theorems)
    assert not missing, (
        f"Theorems referenced in HKRules/**/*.lean / engine.py / rules/*.py missing from Lean sources: {missing}"
    )


def test_fact_lock_sha256_integrity() -> None:
    import datetime as dt

    lock = load_lock()
    assert len(lock["pins"]) >= 4
    seen_files: set[str] = set()
    for pin in lock["pins"]:
        rel_file = pin["file"]
        assert rel_file.startswith("facts/") and ".." not in Path(rel_file).parts
        assert rel_file not in seen_files, f"Duplicate pin file: {rel_file!r}"
        seen_files.add(rel_file)
        dt.date.fromisoformat(pin["retrieved_date"])
        fp = REPO_ROOT / rel_file
        assert fp.is_file(), f"Missing locked fact file: {rel_file} (add file or update facts/pins/<module>.json)"
        raw = fp.read_bytes()
        actual_sha = hashlib.sha256(raw).hexdigest()
        assert len(raw) == pin["bytes"], (
            f"Byte-size drift in {rel_file}: expected {pin['bytes']}, got {len(raw)} (sha256={actual_sha})"
        )
        assert actual_sha == pin["sha256"], (
            f"SHA-256 drift in {rel_file}: expected {pin['sha256']}, got {actual_sha} (bytes={len(raw)})"
        )
        assert pin["upstream_url"].startswith("https://")


def load_official_vectors(vectors_dir: Path = REPO_ROOT / "vectors") -> list[dict]:
    doc = json.loads((vectors_dir / "official_test_vectors.json").read_text(encoding="utf-8"))
    vectors = list(doc["vectors"])
    suites_dir = vectors_dir / "suites"
    if suites_dir.is_dir():
        for suite_path in sorted(suites_dir.glob("*.json")):
            suite_doc = json.loads(suite_path.read_text(encoding="utf-8"))
            suite_vecs = suite_doc["vectors"] if isinstance(suite_doc, dict) and "vectors" in suite_doc else suite_doc
            vectors.extend(suite_vecs)
    return vectors


def test_official_government_test_vectors() -> None:
    vectors = load_official_vectors()
    assert len(vectors) >= 16
    seen_ids: set[str] = set()
    for vec in vectors:
        vid = vec["id"]
        assert vid not in seen_ids, f"Duplicate test vector id across vector suites: {vid!r}"
        seen_ids.add(vid)
        actual = execute_tool(vec["tool"], vec["input"])
        assert actual["ok"] is True
        for k, expected_val in vec["expect"].items():
            assert actual[k] == expected_val, f"Vector {vid} key {k}: expected {expected_val}, got {actual.get(k)}"


def test_mcp_streamable_http_and_rest_lifecycle() -> None:
    RATE_LIMITER.configure(limit_rpm=100)
    TELEMETRY.reset()
    client = TestClient(app)

    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["ok"] is True

    init_resp = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "pytest"}},
        },
    )
    assert init_resp.status_code == 200
    assert init_resp.json()["result"]["serverInfo"]["name"] == "hk-rules-mcp"

    list_resp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = list_resp.json()["result"]["tools"]
    assert len(tools) == len(TOOLS) and len(TOOLS) >= 7

    call_resp = client.post(
        "/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "hk_stamp_duty_eval",
                "arguments": {
                    "instrument_type": "residential",
                    "consideration_cents": 10500000000,
                    "execution_date": "2026-12-13",
                },
            },
        },
    )
    assert call_resp.status_code == 200
    structured = call_resp.json()["result"]["structuredContent"]
    assert structured["duty_cents"] == 575000000
    assert "stale_weight_warning" in structured

    rest_resp = client.post(
        "/v1/eval/hk_employment_eval",
        json={
            "weekly_records": [
                {"week_end_date": "2026-01-31", "hours_tenths": 200},
                {"week_end_date": "2026-02-07", "hours_tenths": 200},
                {"week_end_date": "2026-02-14", "hours_tenths": 180},
                {"week_end_date": "2026-02-21", "hours_tenths": 100},
            ]
        },
    )
    assert rest_resp.status_code == 200
    assert rest_resp.json()["is_continuous_contract"] is True


def test_cap57_sp_lsp_mpf_offset_abolition_and_tier2_boundaries() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        # 1. Exact HK$22,500 +- 1 cent monthly wage cap boundaries (1 year post-transition)
        # Note: SP requires >= 24 months (2 years), so 1-year SP sets qualifying_service_met=False + note
        for wage_cents, expected_cents in (
            (2_249_999, 1_499_999),
            (2_250_000, 1_500_000),
            (2_250_001, 1_500_000),
        ):
            r = client.post(
                "/v1/eval/hk_severance_lsp_eval",
                json={
                    "termination_date": "2026-06-01",
                    "termination_monthly_wage_cents": wage_cents,
                    "post_transition_years": 1,
                },
            )
            assert r.status_code == 200
            body = r.json()
            assert body["rule_id"] == "cap57.sp_lsp.mpf_offset_abolition"
            assert body["verification_tier"] == "tier3_lean4_proved"
            assert body["post_transition_cents"] == expected_cents
            assert body["total_sp_lsp_cents"] == expected_cents
            assert body["qualifying_service_met"] is False
            assert "qualifying_service_note" in body

        # Qualifying service thresholds: SP >= 2 years, LSP >= 5 years
        sp_ok = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "termination_date": "2027-06-01",
                "termination_monthly_wage_cents": 2_250_000,
                "post_transition_years": 2,
            },
        )
        assert sp_ok.status_code == 200
        assert sp_ok.json()["qualifying_service_met"] is True
        assert "qualifying_service_note" not in sp_ok.json()

        lsp_short = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "lsp",
                "termination_date": "2029-06-01",
                "termination_monthly_wage_cents": 2_250_000,
                "post_transition_years": 4,
            },
        )
        assert lsp_short.status_code == 200
        assert lsp_short.json()["qualifying_service_met"] is False
        assert "5 years" in lsp_short.json()["qualifying_service_note"]

        # 2. Exact HK$390,000 +- 1 cent aggregate ceiling with excess deducted strictly from post-transition
        # Pre-transition fixed at 25 yrs @ HK$22,500 = HK$375,000 (37,500,000 cents)
        cliff_cases = [
            # 37,500,000 + 1,499,999 = 38,999,999 (HK$390,000 - 1 cent)
            (1, 2_249_999, 1_499_999, False, 1_499_999, 38_999_999),
            # 37,500,000 + 1,500,000 = 39,000,000 (HK$390,000 exact)
            (1, 2_250_000, 1_500_000, False, 1_500_000, 39_000_000),
            # 37,500,000 + 1,500,001 = 39,000_001 (HK$390,000 + 1 cent -> 1 cent deducted from post)
            (2, 1_125_001, 1_500_001, True, 1_500_000, 39_000_000),
        ]
        for post_yrs, post_wage, raw_post, cap_hit, capped_post, capped_tot in cliff_cases:
            r = client.post(
                "/v1/eval/hk_severance_lsp_eval",
                json={
                    "payment_type": "lsp",
                    "termination_date": "2027-05-01",
                    "pre_transition_monthly_wage_cents": 2_250_000,
                    "termination_monthly_wage_cents": post_wage,
                    "pre_transition_years": 25,
                    "post_transition_years": post_yrs,
                    "employer_mandatory_mpf_cents": 40_000_000,
                },
            )
            assert r.status_code == 200
            b = r.json()
            assert b["raw_pre_transition_cents"] == 37_500_000
            assert b["raw_post_transition_cents"] == raw_post
            assert b["pre_transition_cents"] == 37_500_000
            assert b["post_transition_cents"] == capped_post
            assert b["cap_390k_applied"] is cap_hit
            assert b["qualifying_service_met"] is True
            assert b["total_sp_lsp_cents"] == capped_tot
            # ERMC (HK$400k) can ONLY offset the HK$375k pre-transition portion, leaving capped_post payable in cash
            assert b["ermc_offset_cents"] == 37_500_000
            assert b["net_employer_cash_payable_cents"] == capped_post
            assert "stale_weight_warning" in b

        # 3. ERMC vs ERVC offset isolation + incomplete-year pro-rata days
        iso_resp = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "termination_date": "2028-11-01",
                "pre_transition_monthly_wage_cents": 1_500_000,
                "termination_monthly_wage_cents": 1_825_000,
                "pre_transition_years": 2,
                "pre_transition_days": 0,
                "post_transition_years": 3,
                "post_transition_days": 180,
                "employer_mandatory_mpf_cents": 5_000_000,
                "employer_voluntary_mpf_or_gratuity_cents": 1_500_000,
            },
        )
        assert iso_resp.status_code == 200
        iso = iso_resp.json()
        # Pre: HK$15,000 * 2/3 * 2 = HK$20,000 (2,000,000)
        # Post: HK$18,250 * 2/3 * (3 + 180/365) = 4,250,000
        assert iso["pre_transition_cents"] == 2_000_000
        assert iso["post_transition_cents"] == 4_250_000
        assert iso["qualifying_service_met"] is True
        assert iso["ermc_offset_cents"] == 2_000_000
        assert iso["ervc_offset_cents"] == 1_500_000
        assert iso["total_offset_cents"] == 3_500_000
        assert iso["net_employer_cash_payable_cents"] == 2_750_000
        assert iso["ermc_retained_by_employee_cents"] == 3_000_000
        assert iso["fact_provenance"][0]["file"] == "facts/cap57_sp_lsp_mpf_offset_20250501.json"

        # 4. Inclusive termination_date + leap-year 366 denominator + effective-date routing
        pre_cutoff = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "lsp",
                "commencement_date": "2020-05-01",
                "termination_date": "2025-04-30",
                "termination_monthly_wage_cents": 1_800_000,
                "employer_mandatory_mpf_cents": 7_000_000,
            },
        )
        assert pre_cutoff.status_code == 200
        pc = pre_cutoff.json()
        assert pc["pre_transition_years"] == 5
        assert pc["pre_transition_days"] == 0
        assert pc["post_transition_years"] == 0
        assert pc["post_transition_days"] == 0
        assert pc["qualifying_service_met"] is True
        assert pc["pre_transition_cents"] == 6_000_000
        assert pc["post_transition_cents"] == 0
        assert pc["ermc_offset_cents"] == 6_000_000
        assert pc["net_employer_cash_payable_cents"] == 0
        assert "stale_weight_warning" not in pc

        post_cutoff_straddle = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "lsp",
                "commencement_date": "2021-05-01",
                "termination_date": "2028-04-30",
                "pre_transition_monthly_wage_cents": 1_500_000,
                "termination_monthly_wage_cents": 1_800_000,
                "employer_mandatory_mpf_cents": 6_840_000,
            },
        )
        assert post_cutoff_straddle.status_code == 200
        ps = post_cutoff_straddle.json()
        assert ps["pre_transition_years"] == 4
        assert ps["pre_transition_days"] == 0
        assert ps["post_transition_years"] == 3
        assert ps["post_transition_days"] == 0
        assert ps["qualifying_service_met"] is True
        assert ps["pre_transition_cents"] == 4_000_000
        assert ps["post_transition_cents"] == 3_600_000
        assert ps["net_employer_cash_payable_cents"] == 3_600_000

        # Exact transition-day boundary: 2021-05-01..2025-05-01 -> pre=(4, 0), post=(0, 1)
        boundary_may1 = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "commencement_date": "2021-05-01",
                "termination_date": "2025-05-01",
                "pre_transition_monthly_wage_cents": 1_500_000,
                "termination_monthly_wage_cents": 1_825_000,
            },
        )
        assert boundary_may1.status_code == 200
        bm = boundary_may1.json()
        assert (bm["pre_transition_years"], bm["pre_transition_days"]) == (4, 0)
        assert (bm["post_transition_years"], bm["post_transition_days"]) == (0, 1)
        assert bm["qualifying_service_met"] is True

        # Post-transition inclusive 1-year: 2025-05-01..2026-04-30 -> (1, 0)
        post_1yr = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "commencement_date": "2025-05-01",
                "termination_date": "2026-04-30",
                "termination_monthly_wage_cents": 1_800_000,
            },
        )
        assert post_1yr.status_code == 200
        p1 = post_1yr.json()
        assert (p1["post_transition_years"], p1["post_transition_days"]) == (1, 0)
        assert p1["post_transition_cents"] == 1_200_000
        assert p1["qualifying_service_met"] is False

        # Leap-year service year: 2027-05-01..2028-04-30 -> (1, 0), vs 2027-05-01..2028-04-29 -> (0, 365) / 366
        leap_full = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "commencement_date": "2027-05-01",
                "termination_date": "2028-04-30",
                "termination_monthly_wage_cents": 2_196_000,
            },
        )
        assert leap_full.status_code == 200
        lf = leap_full.json()
        assert (lf["post_transition_years"], lf["post_transition_days"]) == (1, 0)
        assert lf["post_transition_cents"] == 1_464_000

        leap_365 = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "commencement_date": "2027-05-01",
                "termination_date": "2028-04-29",
                "termination_monthly_wage_cents": 2_196_000,
            },
        )
        assert leap_365.status_code == 200
        l365 = leap_365.json()
        assert (l365["post_transition_years"], l365["post_transition_days"]) == (0, 365)
        assert l365["post_transition_cents"] == 1_460_000  # 2,196,000 * 2/3 * 365/366
        assert l365["post_transition_cents"] < lf["post_transition_cents"]

        # Straddle qualifying service check across 2025-05-01: 2023-06-01..2025-05-31 = exact 2 years
        straddle_2y = client.post(
            "/v1/eval/hk_severance_lsp_eval",
            json={
                "payment_type": "sp",
                "commencement_date": "2023-06-01",
                "termination_date": "2025-05-31",
                "pre_transition_monthly_wage_cents": 1_500_000,
                "termination_monthly_wage_cents": 1_500_000,
            },
        )
        assert straddle_2y.status_code == 200
        assert straddle_2y.json()["qualifying_service_met"] is True

        # 5. Strict 422 rejection of malformed inputs
        bad_payloads = [
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": -1},
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": 1500000.5},
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": True},
            {"termination_date": "2026-02-30", "termination_monthly_wage_cents": 1500000},
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": 1500000, "payment_type": "bonus"},
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": 1500000, "post_transition_days": 366},
            {"termination_date": "2026-05-01", "termination_monthly_wage_cents": 1500000, "post_transition_years": 101},
            {"termination_date": "2025-04-30", "termination_monthly_wage_cents": 1500000, "post_transition_years": 1},
            {"commencement_date": "2020-05-01", "termination_date": "2025-04-30", "termination_monthly_wage_cents": 1800000, "pre_transition_monthly_wage_cents": 1500000},
            {"commencement_date": "2027-01-01", "termination_date": "2026-05-01", "termination_monthly_wage_cents": 1500000},
            {"commencement_date": "2025-06-01", "termination_date": "2028-06-01", "termination_monthly_wage_cents": 1500000, "pre_transition_years": 1, "pre_transition_monthly_wage_cents": 1500000},
            {"termination_date": "2028-05-01", "termination_monthly_wage_cents": 1800000, "pre_transition_years": 4},
        ]
        for bad in bad_payloads:
            bad_resp = client.post("/v1/eval/hk_severance_lsp_eval", json=bad)
            assert bad_resp.status_code == 422, f"Expected 422 for {bad}, got {bad_resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_pii_free_telemetry_never_leaks_payload_values(capsys: pytest.CaptureFixture[str]) -> None:
    RATE_LIMITER.configure(limit_rpm=100)
    TELEMETRY.reset()
    client = TestClient(app)
    capsys.readouterr()

    canary_cents = 10543219800
    canary_date = "2026-08-19"
    resp = client.post(
        "/mcp",
        headers={"X-Forwarded-For": "203.0.113.42"},
        json={
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "hk_stamp_duty_eval",
                "arguments": {
                    "instrument_type": "residential",
                    "consideration_cents": canary_cents,
                    "execution_date": canary_date,
                },
            },
        },
    )
    assert resp.status_code == 200

    miss_resp = client.post(
        "/mcp",
        headers={"X-Forwarded-For": "203.0.113.42"},
        json={
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "hk_mpf_offset_eval",
                "arguments": {"secret_salary_cents": 999888777},
            },
        },
    )
    assert miss_resp.status_code == 200
    assert miss_resp.json()["error"]["code"] == -32602

    captured = capsys.readouterr()
    assert captured.out == ""
    err_lines = [ln for ln in captured.err.strip().splitlines() if ln.strip()]
    assert len(err_lines) == 2

    # Zero PII / payload / client IP leaks in stderr structured logs
    for secret in (str(canary_cents), canary_date, "999888777", "203.0.113.42"):
        assert secret not in captured.err

    ev0 = json.loads(err_lines[0])
    assert ev0["tool_name"] == "hk_stamp_duty_eval"
    assert ev0["stale_weight_warning_fired"] is True
    assert ev0["verification_tier"] == "tier3_lean4_proved"

    ev1 = json.loads(err_lines[1])
    assert ev1["tool_name"] == "__unknown__"
    assert ev1["unknown_tool_requested"] == "hk_mpf_offset_eval"

    summary = client.get("/v1/telemetry/summary").json()
    assert summary["total_calls"] == 2
    assert summary["stale_weight_warnings_fired"] == 1
    assert summary["calls_by_tool"]["hk_stamp_duty_eval"] == 1
    assert summary["unknown_tools_top"] == [{"tool": "hk_mpf_offset_eval", "count": 1}]


def test_per_ip_rate_limiter_enforces_429_and_exempts_health(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
    RATE_LIMITER.configure(limit_rpm=3)
    TELEMETRY.reset()
    client = TestClient(app)

    # Rightmost XFF entry represents Google Cloud Run's appended client IP
    headers = {"X-Forwarded-For": "198.51.100.1, 198.51.100.77"}
    for idx in range(3):
        r = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": idx + 1, "method": "ping"})
        assert r.status_code == 200

    blocked = client.post("/mcp", headers=headers, json={"jsonrpc": "2.0", "id": 99, "method": "ping"})
    assert blocked.status_code == 429
    assert blocked.headers.get("retry-after") == "60"
    assert blocked.json()["error"]["code"] == -32029

    # Different client IP still passes, and /health stays unthrottled for Cloud Run probes
    other = client.post(
        "/mcp",
        headers={"X-Forwarded-For": "198.51.100.88"},
        json={"jsonrpc": "2.0", "id": 100, "method": "ping"},
    )
    assert other.status_code == 200
    assert client.get("/health", headers=headers).status_code == 200
    assert TELEMETRY.summary()["rate_limited_requests"] == 1
    RATE_LIMITER.configure(limit_rpm=None)


def test_ha_housing_prh_hos_gsh_gates_and_boundaries() -> None:
    from hk_rules_mcp import engine
    from hk_rules_mcp.mcp_server import load_ha_limits

    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        ha_doc = load_ha_limits()
        assert ha_doc["effective_date"] == "2026-04-01"

        # 1. Exact JSON-vs-engine table parity + +/-1 cent sweeps across all 10 PRH sizes
        ord_rows = ha_doc["prh_ordinary_family_2026_27"]
        assert len(ord_rows) == 10
        for row in ord_rows:
            sz = row["household_size"]
            inc_lim = row["monthly_income_limit_cents"]
            ast_lim = row["net_asset_limit_cents"]
            eld_lim = row["all_elderly_60_plus_net_asset_limit_cents"]
            assert engine.HA_PRH_ORDINARY_2026_27[sz] == (inc_lim, ast_lim)
            assert eld_lim == ast_lim * 2

            for delta, exp_ok in ((-1, True), (0, True), (1, False)):
                r_inc = execute_tool(
                    "hk_housing_eval",
                    {
                        "scheme": "prh",
                        "household_size": sz,
                        "monthly_gross_income_cents": inc_lim + delta,
                        "net_asset_cents": ast_lim,
                        "application_date": "2026-04-01",
                    },
                )
                assert r_inc["eligible"] is exp_ok
                assert r_inc["income_gate_passed"] is exp_ok

                r_ast = execute_tool(
                    "hk_housing_eval",
                    {
                        "scheme": "prh",
                        "household_size": sz,
                        "monthly_gross_income_cents": inc_lim,
                        "net_asset_cents": ast_lim + delta,
                        "application_date": "2026-04-01",
                    },
                )
                assert r_ast["eligible"] is exp_ok
                assert r_ast["asset_gate_passed"] is exp_ok

                r_eld = execute_tool(
                    "hk_housing_eval",
                    {
                        "scheme": "prh",
                        "household_size": sz,
                        "monthly_gross_income_cents": inc_lim,
                        "net_asset_cents": eld_lim + delta,
                        "all_elderly_60_plus": True,
                        "application_date": "2026-04-01",
                    },
                )
                assert r_eld["elderly_asset_doubled"] is True
                assert r_eld["asset_limit_cents"] == eld_lim
                assert r_eld["eligible"] is exp_ok

        # 12-person household clamps to 10+ ceiling
        r_12p = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "prh",
                "household_size": 12,
                "monthly_gross_income_cents": 6_915_000,
                "net_asset_cents": 97_400_000,
            },
        )
        assert r_12p["household_size_bucket"] == "10+"
        assert r_12p["eligible"] is True

        # 2. Non-related elderly schedule parity (2..10+) & no quadruple asset doubling
        nre_rows = ha_doc["prh_non_related_elderly_2026_27"]
        assert len(nre_rows) == 9
        for row in nre_rows:
            sz = row["household_size"]
            inc_lim = row["monthly_income_limit_cents"]
            ast_lim = row["net_asset_limit_cents"]
            assert engine.HA_PRH_NON_RELATED_ELDERLY_2026_27[sz] == (inc_lim, ast_lim)
            r_nre = execute_tool(
                "hk_housing_eval",
                {
                    "scheme": "prh",
                    "household_size": sz,
                    "monthly_gross_income_cents": inc_lim,
                    "net_asset_cents": ast_lim,
                    "is_non_related_elderly": True,
                    "all_elderly_60_plus": True,
                },
            )
            assert r_nre["asset_limit_cents"] == ast_lim
            assert r_nre["eligible"] is True

        # 3. Statutory mandatory MPF deduction (< HK$7,100 exempt, 5% rescue, HK$1,500 cap, voluntary excluded)
        r_low_earner = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "prh",
                "household_size": 1,
                "earner_monthly_gross_incomes_cents": [709_999],
                "net_asset_cents": 10_000_000,
            },
        )
        assert r_low_earner["deductible_mandatory_mpf_cents"] == 0

        r_mpf_rescue = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "prh",
                "household_size": 1,
                "earner_monthly_gross_incomes_cents": [1_390_000],
                "net_asset_cents": 20_000_000,
            },
        )
        assert r_mpf_rescue["deductible_mandatory_mpf_cents"] == 69_500
        assert r_mpf_rescue["assessable_monthly_income_cents"] == 1_320_500
        assert r_mpf_rescue["eligible"] is True
        assert "stale_weight_warning" in r_mpf_rescue

        # Declared MPF + voluntary excess capped at HK$1,500 (150,000 cents) for 1-person HOS White Form
        r_vol_capped = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "hos_white_form",
                "household_size": 1,
                "monthly_gross_income_cents": 3_150_000,
                "mandatory_mpf_deduction_cents": 400_000,
                "net_asset_cents": 61_500_000,
            },
        )
        assert r_vol_capped["deductible_mandatory_mpf_cents"] == 150_000
        assert r_vol_capped["assessable_monthly_income_cents"] == 3_000_000
        assert r_vol_capped["eligible"] is True

        # 4. Unborn child (>= 16 weeks pregnancy) promotes 1-person applicant to 2-person White Form / PRH tier
        r_unborn = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "wsm_white_form",
                "household_size": 1,
                "unborn_children_16w_plus": 1,
                "monthly_gross_income_cents": 5_500_000,
                "net_asset_cents": 110_000_000,
            },
        )
        assert r_unborn["effective_household_size"] == 2
        assert r_unborn["income_limit_cents"] == 6_000_000
        assert r_unborn["asset_limit_cents"] == 123_000_000
        assert r_unborn["eligible"] is True

        # 5. Green Form (HOS / GSH) income & asset exemption vs missing GFC or domestic property disqualification
        r_gf_ok = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "hos_green_form",
                "household_size": 2,
                "monthly_gross_income_cents": 9_000_000,
                "net_asset_cents": 300_000_000,
                "has_valid_green_form_or_prh_tenancy": True,
                "owns_hk_domestic_property": False,
            },
        )
        assert r_gf_ok["eligible"] is True
        assert "stale_weight_warning" in r_gf_ok

        r_gf_no_tenancy = execute_tool(
            "hk_housing_eval",
            {
                "scheme": "gsh_green_form",
                "household_size": 2,
                "has_valid_green_form_or_prh_tenancy": False,
            },
        )
        assert r_gf_no_tenancy["eligible"] is False
        assert "missing_green_form_or_prh_tenancy" in r_gf_no_tenancy["disqualification_reasons"]

        # 6. HTTP 422 bad-input rejections via REST endpoint
        bad_payloads = [
            {"scheme": "invalid_scheme", "household_size": 2, "monthly_gross_income_cents": 100, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 0, "monthly_gross_income_cents": 100, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 1, "monthly_gross_income_cents": 100.5, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 1, "monthly_gross_income_cents": -1, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 1, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 1, "monthly_gross_income_cents": 100},
            {"scheme": "prh", "household_size": 1, "is_non_related_elderly": True, "monthly_gross_income_cents": 100, "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 2, "monthly_gross_income_cents": 100, "net_asset_cents": 100, "application_date": "2026-03-31"},
            {"scheme": "prh", "household_size": 2, "earner_monthly_gross_incomes_cents": [], "net_asset_cents": 100},
            {"scheme": "prh", "household_size": 2, "earner_monthly_gross_incomes_cents": [1_000_000], "monthly_gross_income_cents": 2_000_000, "net_asset_cents": 100},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_housing_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for payload={bad}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)



def test_cap117_scale1_part2_rates_and_boundaries() -> None:
    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap117_scale1_part2.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        actual = execute_tool(vec["tool"], vec["input"])
        assert actual["ok"] is True
        for k, expected_val in vec["expect"].items():
            assert actual[k] == expected_val, f"Vector {vec['id']} key {k}: expected {expected_val}, got {actual.get(k)}"
    from hk_rules_mcp import engine

    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        benchmarks = [
            (0, 0),
            (200_000_000, 3_000_000),
            (210_000_000, 5_000_000),
            (217_647_000, 6_529_400),
            (300_000_000, 9_000_000),
            (310_000_000, 11_000_000),
            (400_000_000, 18_000_000),
            (420_000_000, 22_000_000),
            (600_000_000, 36_000_000),
            (650_000_000, 46_000_000),
            (2_000_000_000, 150_000_000),
            (2_100_000_000, 170_000_000),
            (2_173_913_000, 184_782_600),
            (3_000_000_000, 255_000_000),
        ]
        for cents, exp_duty in benchmarks:
            res = execute_tool(
                "hk_stamp_duty_eval",
                {
                    "instrument_type": "scale1_part2",
                    "consideration_cents": cents,
                    "execution_date": "2019-06-01",
                },
            )
            assert res["ok"] is True
            assert res["rule_id"] == "cap117.avd.scale1_part2"
            assert res["verification_tier"] == "tier3_lean4_proved"
            assert res["duty_cents"] == exp_duty
            assert res["duty_cents"] % 100 == 0
            assert res["scale3_duty_cents"] == engine.eval_scale3_post2026(cents)
            assert len(res["lean_theorems"]) == 6
            assert res["fact_provenance"][0]["file"] == "facts/cap117_scale1_part2_historical.json"
            assert "stale_weight_warning" not in res

        # Historical in-force window (2013-02-23..2020-11-25) vs repealed/pre-effective dates
        for in_force_date in ("2013-02-23", "2019-06-01", "2020-11-25"):
            ok_hist = execute_tool(
                "hk_stamp_duty_eval",
                {
                    "instrument_type": "scale1_part2",
                    "consideration_cents": 200_000_000,
                    "execution_date": in_force_date,
                },
            )
            assert ok_hist["fact_provenance"][0]["file"] == "facts/cap117_scale1_part2_historical.json"
            assert "stale_weight_warning" not in ok_hist

        for out_of_force_date in ("2013-02-22", "2020-11-26", "2026-12-13"):
            warn_hist = execute_tool(
                "hk_stamp_duty_eval",
                {
                    "instrument_type": "scale1_part2",
                    "consideration_cents": 200_000_000,
                    "execution_date": out_of_force_date,
                },
            )
            assert warn_hist["fact_provenance"][0]["file"] == "facts/cap117_scale1_part2_historical.json"
            assert "stale_weight_warning" in warn_hist
            assert "2020-11-26" in warn_hist["stale_weight_warning"]
            assert "2016-11-05" in warn_hist["stale_weight_warning"]
            assert "2024-02-28" in warn_hist["stale_weight_warning"]

        # Legislative rounding HK$1 (100-cent) dip at HK$3,290,330 and HK$4,428,580
        assert engine.eval_scale1_part2(329_033_000) == 14_806_600
        assert engine.eval_scale1_part2(329_033_001) == 14_806_500
        assert engine.eval_scale1_part2(329_033_333) == 14_806_500
        assert engine.eval_scale1_part2(329_033_334) == 14_806_600

        assert engine.eval_scale1_part2(442_858_000) == 26_571_600
        assert engine.eval_scale1_part2(442_858_001) == 26_571_500
        assert engine.eval_scale1_part2(442_858_333) == 26_571_500
        assert engine.eval_scale1_part2(442_858_334) == 26_571_600

        # Zero drop at all 8 other handoffs + universal HK$1-bounded monotonicity & HK$10 grid monotonicity
        s1p2_thresholds = [
            engine.S1P2_2M,
            engine.S1P2_2_17647M,
            engine.S1P2_3M,
            engine.S1P2_3_29033M,
            engine.S1P2_4M,
            engine.S1P2_4_42858M,
            engine.S1P2_6M,
            engine.S1P2_6_72M,
            engine.S1P2_20M,
            engine.S1P2_21_73913M,
        ]
        for b in s1p2_thresholds:
            if b not in (engine.S1P2_3_29033M, engine.S1P2_4_42858M):
                assert engine.eval_scale1_part2(b) <= engine.eval_scale1_part2(b + 1)
            for delta in (-1_000, -100, -1, 0, 1, 333, 334, 1_000):
                p = b + delta
                d_cur = engine.eval_scale1_part2(p)
                d_next = engine.eval_scale1_part2(p + 1)
                assert d_cur % 100 == 0
                assert d_cur <= d_next + 100
                assert engine.eval_scale3_post2026(p) <= d_cur
            k = b // 1_000
            assert engine.eval_scale1_part2((k - 1) * 1_000) <= engine.eval_scale1_part2(k * 1_000)
            assert engine.eval_scale1_part2(k * 1_000) <= engine.eval_scale1_part2((k + 1) * 1_000)

        # Exact HK$6,600.01 (660,001 cents) crossover against Scale 3 flat HK$100 band
        assert engine.eval_scale1_part2(660_000) == 9_900 < engine.eval_scale3_post2026(660_000) == 10_000
        assert engine.eval_scale1_part2(660_001) == 10_000 == engine.eval_scale3_post2026(660_001)

        # MCP JSON-RPC & REST round-trips + HTTP 422 bad-input checks
        mcp_resp = client.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": 77,
                "method": "tools/call",
                "params": {
                    "name": "hk_stamp_duty_eval",
                    "arguments": {
                        "instrument_type": "scale1_part2",
                        "consideration_cents": 2_500_000_000,
                        "execution_date": "2019-06-01",
                    },
                },
            },
        )
        assert mcp_resp.status_code == 200
        mcp_sc = mcp_resp.json()["result"]["structuredContent"]
        assert mcp_sc["duty_cents"] == 212_500_000
        assert "stale_weight_warning" not in mcp_sc

        rest_ok = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            json={
                "instrument_type": "scale1_part2",
                "consideration_cents": 320_000_000,
                "execution_date": "2026-12-13",
            },
        )
        assert rest_ok.status_code == 200
        assert rest_ok.json()["duty_cents"] == 13_000_000
        assert "stale_weight_warning" in rest_ok.json()

        for bad_payload in (
            {"instrument_type": "scale1_part2", "consideration_cents": -1, "execution_date": "2026-12-13"},
            {"instrument_type": "scale1_part2", "consideration_cents": 200_000_000.5, "execution_date": "2026-12-13"},
            {"instrument_type": "scale1_part2", "consideration_cents": True, "execution_date": "2026-12-13"},
            {"instrument_type": "scale1_part2", "consideration_cents": 200_000_000, "execution_date": "2026-02-29"},
        ):
            bad_resp = client.post("/v1/eval/hk_stamp_duty_eval", json=bad_payload)
            assert bad_resp.status_code == 422, f"Expected 422 for {bad_payload}, got {bad_resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)

def test_jsonrpc_batch_limits_and_rate_limit_cost(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
    RATE_LIMITER.configure(limit_rpm=3)
    TELEMETRY.reset()
    client = TestClient(app)
    headers = {"X-Forwarded-For": "198.51.100.90"}
    try:
        empty_batch = client.post("/mcp", headers=headers, json=[])
        assert empty_batch.status_code == 400
        assert empty_batch.json()["error"]["code"] == -32600

        oversized = client.post(
            "/mcp",
            headers=headers,
            json=[{"jsonrpc": "2.0", "id": i, "method": "ping"} for i in range(21)],
        )
        assert oversized.status_code == 400
        assert oversized.json()["error"]["code"] == -32600

        # Above invalid-batch checks consumed 2 slots; reset so a 3-item batch fits cleanly
        RATE_LIMITER.configure(limit_rpm=3)
        batch3 = client.post(
            "/mcp",
            headers=headers,
            json=[{"jsonrpc": "2.0", "id": i, "method": "ping"} for i in range(3)],
        )
        assert batch3.status_code == 200
        assert len(batch3.json()) == 3

        # Batch of 3 exhausted the 3-RPM cap, so the very next call is 429
        next_call = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 99, "method": "ping"},
        )
        assert next_call.status_code == 429
        assert next_call.json()["error"]["code"] == -32029
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_malformed_json_and_invalid_params_rejected_cleanly() -> None:
    RATE_LIMITER.configure(limit_rpm=100)
    client = TestClient(app)
    try:
        bad_mcp = client.post(
            "/mcp",
            content="{not-json",
            headers={"Content-Type": "application/json"},
        )
        assert bad_mcp.status_code == 400
        assert bad_mcp.json()["error"]["code"] == -32700

        bad_params = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": ["not-a-dict"]},
        )
        assert bad_params.status_code == 200
        assert bad_params.json()["error"]["code"] == -32602

        bad_rest_json = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            content="{bad",
            headers={"Content-Type": "application/json"},
        )
        assert bad_rest_json.status_code == 400

        non_obj_rest = client.post("/v1/eval/hk_stamp_duty_eval", json=[1, 2, 3])
        assert non_obj_rest.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_mcp_registry_manifest_and_well_known_discovery(monkeypatch: pytest.MonkeyPatch) -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "stamp_registry_url.py"), "--check"],
        cwd=str(REPO_ROOT),
        text=True,
        capture_output=True,
        check=True,
    )
    assert "PASS: server.json valid" in proc.stdout

    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        monkeypatch.delenv("HK_RULES_PUBLIC_URL", raising=False)

        # Non-loopback Host and X-Forwarded-Proto headers must omit remotes when HK_RULES_PUBLIC_URL is unset
        wk = client.get(
            "/.well-known/mcp.json",
            headers={"X-Forwarded-Proto": "http", "Host": "attacker.example.com"},
        )
        assert wk.status_code == 200
        doc = wk.json()
        assert doc["name"] == "io.github.DUCKJAIII/hk-rules-mcp"
        assert len(doc["description"]) <= 100
        assert "remotes" not in doc
        assert "run.app" not in json.dumps(doc)

        # Spoofed proto/host headers also omit remotes rather than reflecting headers or hosted run.app URL
        spoofed = client.get(
            "/.well-known/mcp.json",
            headers={"X-Forwarded-Proto": "javascript", "Host": "evil.com/path#x"},
        )
        assert spoofed.status_code == 200
        spoofed_doc = spoofed.json()
        assert "remotes" not in spoofed_doc
        assert "run.app" not in json.dumps(spoofed_doc)

        # Direct loopback Host header (localhost / 127.0.0.1) uses request.url.scheme + host
        local_wk = client.get(
            "/.well-known/mcp.json",
            headers={"X-Forwarded-Proto": "https", "Host": "localhost:8080"},
        )
        assert local_wk.status_code == 200
        assert local_wk.json()["remotes"] == [{"type": "streamable-http", "url": "http://localhost:8080/mcp"}]

        loopback_ip_wk = client.get(
            "/.well-known/mcp.json",
            headers={"Host": "127.0.0.1:9000"},
        )
        assert loopback_ip_wk.status_code == 200
        assert loopback_ip_wk.json()["remotes"] == [{"type": "streamable-http", "url": "http://127.0.0.1:9000/mcp"}]

        # Valid https:// HK_RULES_PUBLIC_URL overrides canonical remotes (even with untrusted Host)
        monkeypatch.setenv("HK_RULES_PUBLIC_URL", "https://mcp.example.hk")
        pinned = client.get(
            "/.well-known/mcp.json",
            headers={"X-Forwarded-Proto": "http", "Host": "untrusted.local"},
        )
        assert pinned.status_code == 200
        assert pinned.json()["remotes"] == [{"type": "streamable-http", "url": "https://mcp.example.hk/mcp"}]

        monkeypatch.setenv("HK_RULES_PUBLIC_URL", "https://hk-rules.asia-east2.run.app/")
        pinned_slash = client.get(
            "/.well-known/mcp.json",
            headers={"Host": "attacker.example.com"},
        )
        assert pinned_slash.status_code == 200
        assert pinned_slash.json()["remotes"] == [
            {"type": "streamable-http", "url": "https://hk-rules.asia-east2.run.app/mcp"}
        ]

        # Invalid HK_RULES_PUBLIC_URL values are ignored and remotes remain omitted for non-loopback hosts
        for bad_public_url in (
            "http://insecure.example.hk",
            "https://evil.example/path?x=1",
            "https://evil.example/path#frag",
            "https://evil.example/with space",
            "https://evil.example/\tcontrol",
            "https://",
        ):
            monkeypatch.setenv("HK_RULES_PUBLIC_URL", bad_public_url)
            res = client.get("/.well-known/mcp.json", headers={"Host": "attacker.example.com"})
            assert res.status_code == 200
            res_doc = res.json()
            assert "remotes" not in res_doc, f"Ignored check failed for {bad_public_url!r}"
            assert "run.app" not in json.dumps(res_doc)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_body_size_cap_and_pre_rate_limit_enforced(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
    RATE_LIMITER.configure(limit_rpm=100)
    client = TestClient(app)
    try:
        oversized_payload = '{"jsonrpc":"2.0","id":1,"method":"ping","pad":"' + ("a" * 70_000) + '"}'
        r_mcp = client.post(
            "/mcp",
            content=oversized_payload,
            headers={"Content-Type": "application/json", "X-Forwarded-For": "198.51.100.201"},
        )
        assert r_mcp.status_code == 413

        r_rest = client.post(
            "/v1/eval/hk_stamp_duty_eval",
            content=oversized_payload,
            headers={"Content-Type": "application/json", "X-Forwarded-For": "198.51.100.201"},
        )
        assert r_rest.status_code == 413

        # Pre-rate-limit blocks already-throttled client even on malformed JSON
        RATE_LIMITER.configure(limit_rpm=1)
        h = {"X-Forwarded-For": "198.51.100.202", "Content-Type": "application/json"}
        assert client.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 200
        blocked = client.post("/mcp", headers=h, content="{broken-json")
        assert blocked.status_code == 429
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_strict_input_validation_and_bounds() -> None:
    RATE_LIMITER.configure(limit_rpm=100)
    client = TestClient(app)
    try:
        bad_cases = [
            ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": -100, "execution_date": "2026-03-01"}),
            ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 100.5, "execution_date": "2026-03-01"}),
            ("hk_stamp_duty_eval", {"instrument_type": "crypto", "consideration_cents": 100, "execution_date": "2026-03-01"}),
            ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 100, "execution_date": "2026-02-31"}),
            ("hk_stamp_duty_eval", {"instrument_type": "residential"}),
            ("hk_tax_eval", {"tax_type": "salaries", "gross_or_profits_cents": 100, "two_tier_elected": "false"}),
            ("hk_employment_eval", {"weekly_records": [{"week_end_date": "2026-02-01", "hours_tenths": 100}] * 261}),
            ("hk_deadline_penalty_eval", {"regime": "cap622_nar1", "anchor_date": "2026-01-01", "submission_date": "2026-02-01", "severe_weather_dates": ["2026-02-01"] * 65}),
        ]
        for tool_name, payload in bad_cases:
            resp = client.post(f"/v1/eval/{tool_name}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {tool_name} payload={payload}, got {resp.status_code}"

        assert client.post("/v1/eval/hk_nonexistent_tool", json={}).status_code == 404
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_immd_eligible_universities_snapshot_and_exclusions() -> None:
    RATE_LIMITER.configure(limit_rpm=500)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        uni_doc = json.loads((REPO_ROOT / "facts" / "immd_eligible_universities.json").read_text(encoding="utf-8"))
        institutions = uni_doc["institutions"]
        delisted = uni_doc["delisted_institutions"]
        assert len(institutions) == uni_doc["counts"]["total_active_institutions"] == 203
        assert sum(1 for u in institutions if u["ttps_bachelor_eligible"]) == 197
        assert sum(1 for u in institutions if u["qmas_postgrad_eligible"]) == 203
        assert sum(1 for u in institutions if not u["ttps_bachelor_eligible"]) == 6
        for date_iso, n_added, n_delisted in (("2026-01-01", 5, 4), ("2027-01-01", 3, 6)):
            assert sum(1 for u in institutions if u.get("added_effective_date") == date_iso) == n_added
            assert sum(1 for u in delisted if u["delisted_effective_date"] == date_iso) == n_delisted
        assert len(delisted) == 10
        assert re.fullmatch(r"[0-9a-f]{64}", uni_doc["ttps_pdf_sha256"])
        assert re.fullmatch(r"[0-9a-f]{64}", uni_doc["qmas_pdf_sha256"])

        base_qmas_flags = [True, True, False, True, True, True, False, True, False, False, False, False]

        # 1. Exhaustive sweep across ALL 203 official institutions: 100% match, 0 false-positive branch exclusions
        for inst in institutions:
            name_en = inst["name_en"]
            q_res = execute_tool(
                "hk_visa_eval",
                {
                    "scheme": "qmas",
                    "university_name": name_en,
                    "qmas_prerequisites_all_met": True,
                    "qmas_criteria_flags": base_qmas_flags,
                    "application_date": "2027-01-01",
                },
            )
            assert q_res["verification_tier"] == "tier3_lean4_proved"
            assert q_res["university_verified"] is True, f"False negative on QMAS official entry: {name_en}"
            assert q_res["qmas_postgrad_institution_eligible"] is True
            assert q_res["university_exclusion_reason"] is None, f"False-positive exclusion on {name_en}"
            assert q_res["qmas_academic_criteria_overridden"] is False
            assert q_res["eligible"] is True and q_res["criteria_met"] == 6
            assert q_res["fact_provenance"][0]["file"] == "facts/immd_eligible_universities.json"

            t_res = execute_tool(
                "hk_visa_eval",
                {
                    "scheme": "ttps",
                    "university_name": name_en,
                    "work_experience_years": 4,
                    "application_date": "2027-01-01",
                },
            )
            assert t_res["verification_tier"] == "tier3_lean4_proved"
            assert t_res["matched_university_en"] == name_en
            if inst["ttps_bachelor_eligible"]:
                assert t_res["eligible"] is True
                assert t_res["category"] == "Category B"
                assert t_res["initial_stay_months"] == 24
                assert t_res["university_verified"] is True
                assert t_res["university_exclusion_reason"] is None
                assert "stale_weight_warning" not in t_res
            else:
                assert t_res["eligible"] is False
                assert t_res["category"] == "Ineligible"
                assert t_res["initial_stay_months"] == 0
                assert t_res["university_verified"] is False
                assert t_res["ttps_bachelor_institution_eligible"] is False
                assert t_res["qmas_postgrad_institution_eligible"] is True
                assert t_res["university_exclusion_reason"] == "qmas_postgrad_only_not_on_ttps_bachelor_list"
                assert "stale_weight_warning" in t_res

            if "name_zh" in inst:
                zh_res = execute_tool(
                    "hk_visa_eval",
                    {
                        "scheme": "qmas",
                        "university_name": inst["name_zh"],
                        "qmas_prerequisites_all_met": True,
                        "qmas_criteria_flags": base_qmas_flags,
                    },
                )
                assert zh_res["university_verified"] is True
                assert zh_res["matched_university_en"] == name_en
                assert zh_res["university_exclusion_reason"] is None

        # 2. Canonical aliases, diacritic/punctuation normalization, and benign faculty check
        alias_expectations = [
            ("HKU", "University of Hong Kong", True),
            ("CUHK", "Chinese University of Hong Kong", True),
            ("HKUST", "The Hong Kong University of Science and Technology", True),
            ("PolyU", "Hong Kong Polytechnic University", True),
            ("CityU", "City University of Hong Kong", True),
            ("MIT", "Massachusetts Institute of Technology", True),
            ("UCL", "University College London", True),
            ("LSE", "London School of Economics and Political Science", True),
            ("ETH Zurich", "ETH Zurich - Swiss Federal Institute of Technology", True),
            ("Ecole Polytechnique Federale de Lausanne", "École Polytechnique Fédérale de Lausanne", True),
            ("NUS", "National University of Singapore", True),
            ("NTU", "National Taiwan University (NTU)", True),
            ("NTU Singapore", "Nanyang Technological University, Singapore", True),
            ("清华大学", "Tsinghua University", True),
            ("LBS", "London Business School", False),
            ("CEIBS", "China Europe International Business School (CEIBS)", False),
        ]
        for alias_q, expected_en, expected_ttps in alias_expectations:
            ar = execute_tool(
                "hk_visa_eval",
                {
                    "scheme": "ttps",
                    "university_name": alias_q,
                    "awarding_unit_or_campus": "Faculty of Engineering",
                    "graduated_within_5_years": True,
                    "work_experience_years": 1,
                },
            )
            assert ar["matched_university_en"] == expected_en
            assert ar["eligible"] is expected_ttps
            if expected_ttps:
                assert ar["category"] == "Category C (annual quota applies)"

        # 3. TTPS & QMAS delisting boundary sweep across all 10 removed institutions (4 on 2026-01-01, 6 on 2027-01-01)
        for delist_rec in delisted:
            d_name = delist_rec["name_en"]
            cutoff = delist_rec["delisted_effective_date"]
            last_listed = {"2026-01-01": "2025-12-31", "2027-01-01": "2026-12-31"}[cutoff]
            pre_ttps = execute_tool(
                "hk_visa_eval",
                {"scheme": "ttps", "university_name": d_name, "work_experience_years": 3, "application_date": last_listed},
            )
            assert pre_ttps["eligible"] is True and pre_ttps["category"] == "Category B"
            assert pre_ttps["university_exclusion_reason"] is None
            assert "stale_weight_warning" not in pre_ttps

            post_ttps = execute_tool(
                "hk_visa_eval",
                {"scheme": "ttps", "university_name": d_name, "work_experience_years": 3, "application_date": cutoff},
            )
            assert post_ttps["eligible"] is False and post_ttps["category"] == "Ineligible"
            assert post_ttps["university_exclusion_reason"] == f"delisted_effective_{cutoff.replace('-', '_')}"
            assert "stale_weight_warning" in post_ttps

            post_qmas = execute_tool(
                "hk_visa_eval",
                {
                    "scheme": "qmas",
                    "university_name": d_name,
                    "qmas_prerequisites_all_met": True,
                    "qmas_criteria_flags": base_qmas_flags,
                    "application_date": cutoff,
                },
            )
            assert post_qmas["university_verified"] is False
            assert post_qmas["qmas_academic_criteria_overridden"] is True
            assert post_qmas["criteria_met"] == 5 and post_qmas["eligible"] is False
            assert "stale_weight_warning" in post_qmas

        # 4. Continuing-ed, extension, branch, subsidiary, honorary, and non-listed campus traps
        exclusion_cases = [
            ({"university_name": "The University of Hong Kong", "awarding_unit_or_campus": "HKU SPACE"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "HKU", "awarding_unit_or_campus": "School of Professional and Continuing Education"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "Harvard University", "awarding_unit_or_campus": "Harvard Extension School"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "Columbia University", "awarding_unit_or_campus": "School of Professional Studies"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "Beijing Normal University", "awarding_unit_or_campus": "珠海校區"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "清華大學", "awarding_unit_or_campus": "繼續教育學院"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "Sun Yat-sen University", "awarding_unit_or_campus": "獨立學院"}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "University of Oxford", "is_continuing_ed_or_branch_arm": True}, "continuing_ed_or_branch_arm_excluded"),
            ({"university_name": "University of Cambridge", "awarding_unit_or_campus": "Honorary Doctorate"}, "honorary_qualification_excluded"),
            ({"university_name": "香港大學", "awarding_unit_or_campus": "榮譽博士"}, "honorary_qualification_excluded"),
            ({"university_name": "The Chinese University of Hong Kong, Shenzhen"}, "not_on_immd_aggregate_list"),
            ({"university_name": "University of Nottingham Ningbo China"}, "not_on_immd_aggregate_list"),
            ({"university_name": "Xiamen University Malaysia"}, "not_on_immd_aggregate_list"),
        ]
        for extra_args, expected_reason in exclusion_cases:
            tr = execute_tool("hk_visa_eval", {"scheme": "ttps", "work_experience_years": 5, **extra_args})
            assert tr["eligible"] is False
            assert tr["university_verified"] is False
            assert tr["university_exclusion_reason"] == expected_reason
            if expected_reason != "not_on_immd_aggregate_list":
                assert "stale_weight_warning" in tr

            qr = execute_tool(
                "hk_visa_eval",
                {
                    "scheme": "qmas",
                    "qmas_prerequisites_all_met": True,
                    "qmas_criteria_flags": [True, True, True, True, True, True, False, False, False, False, False, False],
                    **extra_args,
                },
            )
            assert qr["qmas_postgrad_institution_eligible"] is False
            assert qr["qmas_academic_criteria_overridden"] is True
            assert qr["criteria_met"] == 4 and qr["eligible"] is False
            assert "stale_weight_warning" in qr

        # 5. Tier-3 backward compatibility & TTPS Category A degree-independence
        pure_t3 = execute_tool("hk_visa_eval", {"scheme": "ttps", "has_eligible_uni_bachelor": True, "work_experience_years": 3})
        assert pure_t3["verification_tier"] == "tier3_lean4_proved"
        assert "fact_provenance" not in pure_t3

        cat_a_with_unlisted = execute_tool(
            "hk_visa_eval",
            {"scheme": "ttps", "annual_income_cents": 260_000_000, "university_name": "Unlisted Regional College"},
        )
        assert cat_a_with_unlisted["eligible"] is True
        assert cat_a_with_unlisted["category"] == "Category A"
        assert cat_a_with_unlisted["initial_stay_months"] == 36
        assert cat_a_with_unlisted["ttps_bachelor_institution_eligible"] is False

        # 6. Strict HTTP 422 validation on malformed university / date inputs
        bad_visa_payloads = [
            {"scheme": "ttps", "university_name": ""},
            {"scheme": "ttps", "university_name": "   "},
            {"scheme": "ttps", "university_name": 12345},
            {"scheme": "ttps", "university_name": "U" * 257},
            {"scheme": "ttps", "university_name": "HKU\x00"},
            {"scheme": "ttps", "university_name": "HKU", "awarding_unit_or_campus": ""},
            {"scheme": "ttps", "university_name": "HKU", "awarding_unit_or_campus": ["HKU SPACE"]},
            {"scheme": "ttps", "university_name": "HKU", "is_continuing_ed_or_branch_arm": "true"},
            {"scheme": "ttps", "university_name": "HKU", "application_date": "2026-02-29"},
            {"scheme": "ttps", "application_date": "not-a-date"},
        ]
        for bad_payload in bad_visa_payloads:
            resp = client.post("/v1/eval/hk_visa_eval", json=bad_payload)
            assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap117_stamping_30d_rollover_tier3() -> None:
    from hk_rules_mcp import engine
    from hk_rules_mcp.mcp_server import MAX_WEATHER_DATES, load_holidays

    RATE_LIMITER.configure(limit_rpm=300)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        # 1. Non-holiday Saturday trap: 2026-05-07 + 30d = Sat 2026-06-06 (does NOT roll to Monday)
        sat_on_time = execute_tool(
            "hk_deadline_penalty_eval",
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-05-07", "submission_date": "2026-06-06"},
        )
        assert sat_on_time["verification_tier"] == "tier3_lean4_proved"
        assert sat_on_time["raw_30d_due_date"] == "2026-06-06"
        assert sat_on_time["effective_due_date"] == "2026-06-06"
        assert sat_on_time["rollover_days"] == 0
        assert sat_on_time["is_on_time"] is True
        assert sat_on_time["rollover_trace"] == []
        assert len(sat_on_time["lean_theorems"]) == 7
        assert (
            "HKRules.Rules.Cap117.StampingRollover.stamping_effective_due_is_first_eligible_day"
            in sat_on_time["lean_theorems"]
        )
        assert sat_on_time["fact_provenance"][0]["file"] == "facts/hk_public_holidays.json"

        sat_late_monday = execute_tool(
            "hk_deadline_penalty_eval",
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-05-07", "submission_date": "2026-06-08"},
        )
        assert sat_late_monday["effective_due_date"] == "2026-06-06"
        assert sat_late_monday["rollover_days"] == 0
        assert sat_late_monday["is_on_time"] is False

        # 2. IRD Stamping Circular No. 02/2024 multi-day chain: Christmas + Boxing Day + Sunday + T8/Black Rain
        chain_ok = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap117_stamping_30d",
                "anchor_date": "2026-11-25",
                "submission_date": "2026-12-29",
                "severe_weather_dates": ["2026-12-28"],
            },
        )
        assert chain_ok["verification_tier"] == "tier3_lean4_proved"
        assert chain_ok["raw_30d_due_date"] == "2026-12-25"
        assert chain_ok["effective_due_date"] == "2026-12-29"
        assert chain_ok["rollover_days"] == 4
        assert chain_ok["is_on_time"] is True
        assert chain_ok["rollover_trace"] == [
            "2026-12-25 (Christmas Day) -> rolled to next non-holiday",
            "2026-12-26 (The first weekday after Christmas Day) -> rolled to next non-holiday",
            "2026-12-27 (Sunday (Cap. 1 s.71)) -> rolled to next non-holiday",
            "2026-12-28 (Severe Weather Day (IRD Stamping Circular 02/2024)) -> rolled to next non-holiday",
        ]

        chain_late = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap117_stamping_30d",
                "anchor_date": "2026-11-25",
                "submission_date": "2026-12-30",
                "severe_weather_dates": ["2026-12-28"],
            },
        )
        assert chain_late["is_on_time"] is False

        # 3. Direct engine boundary & fuel exhaustion checks
        hols = load_holidays()
        with pytest.raises(ValueError, match="Deadline rollover exceeded"):
            engine.eval_stamping_30d("2026-11-25", "2026-12-29", hols, ["2026-12-28"], max_rollover_days=3)
        with pytest.raises(ValueError):
            engine.eval_stamping_30d("2026-11-25", "2026-12-29", hols, [], max_rollover_days=-1)
        with pytest.raises(ValueError):
            engine.eval_stamping_30d("2026-11-25", "2026-12-29", hols, [], max_rollover_days=True)

        # 4. Strict HTTP 422 validation on malformed deadline / weather inputs
        bad_payloads = [
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-02-29", "submission_date": "2026-03-30"},
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-11-25", "submission_date": "not-a-date"},
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-11-25", "submission_date": "2026-12-25", "severe_weather_dates": "2026-12-25"},
            {"regime": "cap117_stamping_30d", "anchor_date": "2026-11-25", "submission_date": "2026-12-25", "severe_weather_dates": ["2026-02-29"]},
            {
                "regime": "cap117_stamping_30d",
                "anchor_date": "2026-11-25",
                "submission_date": "2026-12-25",
                "severe_weather_dates": ["2026-12-25"] * (MAX_WEATHER_DATES + 1),
            },
        ]
        for bad_payload in bad_payloads:
            resp = client.post("/v1/eval/hk_deadline_penalty_eval", json=bad_payload)
            assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_ipv6_slash64_and_xff_default_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HK_RULES_TRUST_XFF", raising=False)
    RATE_LIMITER.configure(limit_rpm=2)
    client = TestClient(app)
    try:
        # Without HK_RULES_TRUST_XFF=1, rotating XFF headers does not create new buckets
        assert client.post("/mcp", headers={"X-Forwarded-For": "203.0.113.1"}, json={"jsonrpc": "2.0", "id": 1, "method": "ping"}).status_code == 200
        assert client.post("/mcp", headers={"X-Forwarded-For": "203.0.113.2"}, json={"jsonrpc": "2.0", "id": 2, "method": "ping"}).status_code == 200
        assert client.post("/mcp", headers={"X-Forwarded-For": "203.0.113.3"}, json={"jsonrpc": "2.0", "id": 3, "method": "ping"}).status_code == 429

        # With HK_RULES_TRUST_XFF=1, IPv6 addresses in the same /64 share a single bucket
        monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
        RATE_LIMITER.configure(limit_rpm=2)
        assert client.post("/mcp", headers={"X-Forwarded-For": "2001:db8:abcd:1::1"}, json={"jsonrpc": "2.0", "id": 4, "method": "ping"}).status_code == 200
        assert client.post("/mcp", headers={"X-Forwarded-For": "2001:db8:abcd:1::2"}, json={"jsonrpc": "2.0", "id": 5, "method": "ping"}).status_code == 200
        assert client.post("/mcp", headers={"X-Forwarded-For": "2001:db8:abcd:1::3"}, json={"jsonrpc": "2.0", "id": 6, "method": "ping"}).status_code == 429
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_docs_disabled_and_no_subprocess_in_server() -> None:
    import ast

    client = TestClient(app)
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404

    banned_modules = {"ctypes", "pickle", "marshal", "pty", "importlib"}
    banned_builtins = {"eval", "exec", "compile", "__import__"}

    def _is_banned_os_attr(attr: str) -> bool:
        return attr in {"system", "popen", "fork"} or attr.startswith(("exec", "spawn", "posix_spawn"))

    for src_path in sorted((REPO_ROOT / "hk_rules_mcp").rglob("*.py")):
        rel_src = src_path.relative_to(REPO_ROOT)
        is_rules_init = rel_src.as_posix() == "hk_rules_mcp/rules/__init__.py"
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    assert root_mod != "subprocess", f"subprocess import banned in {rel_src}"
                    if not is_rules_init:
                        assert root_mod not in banned_modules, (
                            f"Dangerous module import {alias.name!r} banned in {rel_src}"
                        )
            if isinstance(node, ast.ImportFrom) and node.module is not None:
                root_mod = node.module.split(".", 1)[0]
                assert root_mod != "subprocess", f"subprocess import banned in {rel_src}"
                if not is_rules_init:
                    assert root_mod not in banned_modules, (
                        f"Dangerous module import {node.module!r} banned in {rel_src}"
                    )
                    if root_mod == "os":
                        for alias in node.names:
                            assert not _is_banned_os_attr(alias.name), (
                                f"os.{alias.name} banned in {rel_src}"
                            )
            if not is_rules_init:
                if isinstance(node, ast.Name) and node.id in banned_builtins:
                    raise AssertionError(f"Dangerous builtin {node.id!r} banned in {rel_src}")
                if (
                    isinstance(node, ast.Attribute)
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "os"
                    and _is_banned_os_attr(node.attr)
                ):
                    raise AssertionError(f"os.{node.attr} banned in {rel_src}")


def test_mcp_stdio_transport() -> None:
    req_lines = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": "tools/call",
                    "params": {"name": "hk_rules_manifest", "arguments": {}},
                }
            ),
        ]
    ) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "hk_rules_mcp.mcp_server", "--stdio"],
        cwd=str(REPO_ROOT),
        input=req_lines,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert proc.stderr == ""
    lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
    assert len(lines) == 2
    assert lines[0]["id"] == 1
    manifest = lines[1]["result"]["structuredContent"]
    assert manifest["gazetted_holidays_loaded"] >= 50


def test_python_engine_zero_float_and_tier2_boundary_sweep() -> None:
    import ast
    from hk_rules_mcp import engine

    banned_numeric_modules = {"math", "cmath", "decimal", "fractions", "statistics"}

    def _is_negative_expr(expr: ast.AST) -> bool:
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.USub):
            return True
        if isinstance(expr, ast.Constant) and isinstance(expr.value, (int, float)) and expr.value < 0:
            return True
        return False

    rule_sources = [REPO_ROOT / "hk_rules_mcp" / "engine.py"]
    rules_dir = REPO_ROOT / "hk_rules_mcp" / "rules"
    if rules_dir.is_dir():
        rule_sources.extend(sorted(rules_dir.rglob("*.py")))
    for src_path in rule_sources:
        rel_src = src_path.relative_to(REPO_ROOT)
        tree = ast.parse(src_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, float):
                raise AssertionError(f"Float literal {node.value} banned in {rel_src}")
            if isinstance(node, ast.Name) and node.id in {"float", "complex", "round"}:
                raise AssertionError(f"{node.id}() banned in {rel_src}")
            if isinstance(node, ast.Attribute) and node.attr == "float":
                raise AssertionError(f".float attribute access banned in {rel_src}")
            if (
                isinstance(node, ast.BinOp)
                and isinstance(node.op, ast.Div)
                and not (isinstance(node.right, ast.Constant) and isinstance(node.right.value, str))
            ) or (isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Div)):
                raise AssertionError(f"True division (ast.Div) banned in {rel_src}")
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow) and _is_negative_expr(node.right):
                raise AssertionError(f"Negative exponent (ast.Pow) banned in {rel_src}")
            if isinstance(node, ast.AugAssign) and isinstance(node.op, ast.Pow) and _is_negative_expr(node.value):
                raise AssertionError(f"Negative exponent (**=) banned in {rel_src}")
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "pow"
                and len(node.args) >= 2
                and _is_negative_expr(node.args[1])
            ):
                raise AssertionError(f"Negative pow() exponent banned in {rel_src}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    assert root_mod not in banned_numeric_modules, (
                        f"Numeric/float module {alias.name!r} banned in {rel_src}"
                    )
            if isinstance(node, ast.ImportFrom) and node.module is not None:
                root_mod = node.module.split(".", 1)[0]
                assert root_mod not in banned_numeric_modules, (
                    f"Numeric/float module {node.module!r} banned in {rel_src}"
                )


    thresholds = [
        engine.B_4M, engine.B_4_32378M, engine.B_4_5M, engine.B_4_93548M,
        engine.B_6M, engine.B_6_64286M, engine.B_9M, engine.B_10_08M,
        engine.B_20M, engine.B_21_73912M, engine.B_100M, engine.B_109_57447M,
    ]
    for b in thresholds:
        for delta in (-100, -1, 0, 1, 100):
            p = b + delta
            d_cur = engine.eval_scale2_post2026(p)
            d_next = engine.eval_scale2_post2026(p + 1)
            assert d_cur % 100 == 0
            assert d_cur <= d_next, f"Monotonicity cliff at {p} -> {p + 1}"
            assert engine.eval_scale3_post2026(p) <= d_cur



def test_hk_2026_statutory_trap_benchmark_suite() -> None:
    from benchmarks.run_trap_benchmark import (
        DEFAULT_BASELINE_PATH,
        load_jsonl_responses,
        score_responses,
        verify_ground_truth,
    )

    verified = verify_ground_truth()
    assert len(verified) == 10

    baseline_resps = load_jsonl_responses(DEFAULT_BASELINE_PATH)
    baseline_report = score_responses(baseline_resps, label="stale-baseline")
    assert baseline_report["total"] == 10
    assert baseline_report["passed"] == 1

    perfect_resps = {
        item["id"]: f"Verified via hk-rules-mcp.\nFINAL_ANSWER: {str(item['verified_truth']).lower()}"
        for item in verified
    }
    perfect_report = score_responses(perfect_resps, label="hk-rules-mcp")
    assert perfect_report["passed"] == 10
    assert perfect_report["accuracy_pct"] == 100.0


def test_cap581_dps_and_tier2_boundaries() -> None:
    from hk_rules_mcp import engine

    RATE_LIMITER.configure(limit_rpm=100)
    client = TestClient(app)
    try:
        manifest = execute_tool("hk_rules_manifest", {})
        assert manifest["active_statutory_cutoffs"]["cap581_dps_800k_limit"] == "2024-10-01"
        assert "hk_deposit_protection_eval" in manifest["tools"]

        # Pre- vs post-2024-10-01 boundary sweep around HK$500k and HK$800k (+/- 1 cent)
        for eval_date, expected_limit in (
            ("2011-01-01", 50_000_000),
            ("2016-03-24", 50_000_000),
            ("2024-09-30", 50_000_000),
            ("2024-10-01", 80_000_000),
            ("2026-12-13", 80_000_000),
        ):
            prev_payout = 0
            for probe in (
                0,
                1,
                expected_limit - 100,
                expected_limit - 1,
                expected_limit,
                expected_limit + 1,
                expected_limit + 100,
            ):
                r = execute_tool(
                    "hk_deposit_protection_eval",
                    {
                        "evaluation_date": eval_date,
                        "is_scheme_member_bank": True,
                        "accounts": [{"balance_cents": probe, "account_kind": "savings"}],
                    },
                )
                assert r["rule_id"] == "cap581.dps.per_bank_compensation"
                assert r["verification_tier"] == "tier3_lean4_proved"
                assert r["statutory_limit_cents"] == expected_limit
                assert r["protected_payout_cents"] == min(probe, expected_limit)
                assert r["uninsured_excess_cents"] == probe - min(probe, expected_limit)
                assert r["cap_binding"] is (probe > expected_limit)
                assert r["protected_payout_cents"] >= prev_payout
                prev_payout = r["protected_payout_cents"]
                assert r["fact_provenance"][0]["file"] == "facts/cap581_dps_800k_20241001.json"
                if eval_date >= "2024-10-01" and r["protected_payout_cents"] > 50_000_000:
                    assert "stale_weight_warning" in r
                else:
                    assert "stale_weight_warning" not in r

        # Sub-dollar excess over HK$500k formats accurately (e.g. +HK$0.01 rather than +HK$0)
        subdollar_warn = execute_tool(
            "hk_deposit_protection_eval",
            {
                "evaluation_date": "2024-10-01",
                "is_scheme_member_bank": True,
                "accounts": [{"balance_cents": 50_000_001, "account_kind": "savings"}],
            },
        )
        assert "+HK$0.01 " in subdollar_warn["stale_weight_warning"]

        # Time deposit 60-month vs 61-month Schedule 1 s.1(a) cliff + joint equal-share floor conservation
        td_60 = engine.eval_deposit_protection(
            [{"balance_cents": 10_000_001, "account_kind": "time_deposit", "term_months": 60, "joint_holders": 3}],
            "2026-12-13",
        )
        assert td_60["total_eligible_cents"] == 3_333_333
        assert td_60["excluded_deposit_cents"] == 0
        assert td_60["total_eligible_cents"] * 3 <= 10_000_001

        td_61 = engine.eval_deposit_protection(
            [
                {"balance_cents": 10_000_000, "account_kind": "time_deposit", "term_months": 61, "joint_holders": 1},
                {"balance_cents": 20_000_000, "account_kind": "bearer_or_offshore", "joint_holders": 2},
                {"balance_cents": 5_000_000, "account_kind": "structured_deposit", "joint_holders": 1},
            ],
            "2026-12-13",
        )
        assert td_61["total_eligible_cents"] == 0
        assert td_61["excluded_deposit_cents"] == 25_000_000
        assert td_61["protected_payout_cents"] == 0
        assert "Schedule 1 s.1(c)-(d)" in td_61["account_breakdown"][1]["exclusion_reason"]
        assert "Schedule 1 s.1(aa) & s.2A" in td_61["account_breakdown"][2]["exclusion_reason"]

        # Pre-2011-01-01 unsupported historical date raises ValueError in engine
        with pytest.raises(ValueError, match="2011-01-01"):
            engine.eval_deposit_protection([{"balance_cents": 1000}], "2010-12-31")

        # Strict REST 422 validation on malformed or unsupported Cap. 581 inputs
        bad_dps_payloads = [
            {"evaluation_date": "2010-12-31", "accounts": [{"balance_cents": 1000}]},
            {"evaluation_date": "2026-12-13", "accounts": []},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 1000}] * 65},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": -1}]},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 100.5}]},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 1000, "term_months": 1201}]},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 1000, "joint_holders": 0}]},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 1000, "joint_holders": 51}]},
            {"evaluation_date": "2026-12-13", "accounts": [{"balance_cents": 1000, "account_kind": "e_wallet"}]},
            {"evaluation_date": "2026-02-30", "accounts": [{"balance_cents": 1000}]},
        ]
        for bad in bad_dps_payloads:
            resp = client.post("/v1/eval/hk_deposit_protection_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for bad DPS payload {bad}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_sync_1823_holidays_union_merge_and_idempotency(tmp_path: Path) -> None:
    from scripts.sync_1823_holidays import merge_holidays, parse_1823_feed, update_lock_pin

    # 1. UTF-8 BOM parsing + deduplication + sorting across rolling 2026-2028 window
    events_2026_2028 = [
        {"dtstart": ["20280101"], "summary": "The first day of January"},
        {"dtstart": ["20260101"], "summary": "The first day of January"},
        {"dtstart": ["20260101"], "summary": "The first day of January"},  # duplicate date
        {"dtstart": ["20260403"], "summary": "Good Friday"},
        {"dtstart": ["20260501"], "summary": "Labour Day"},
        {"dtstart": ["20260701"], "summary": "HKSAR Establishment Day"},
        {"dtstart": ["20261001"], "summary": "National Day"},
        {"dtstart": ["20261225"], "summary": "Christmas Day"},
        {"dtstart": ["20270101"], "summary": "The first day of January"},
        {"dtstart": ["20270501"], "summary": "Labour Day"},
        {"dtstart": ["20270701"], "summary": "HKSAR Establishment Day"},
        {"dtstart": ["20271001"], "summary": "National Day"},
        {"dtstart": ["20271225"], "summary": "Christmas Day"},
        {"dtstart": ["20280501"], "summary": "Labour Day"},
        {"dtstart": ["20281225"], "summary": "Christmas Day"},
    ]
    bom_bytes = b"\xef\xbb\xbf" + json.dumps({"vcalendar": [{"vevent": events_2026_2028}]}).encode("utf-8")
    parsed = parse_1823_feed(bom_bytes)
    assert len(parsed) == 14
    assert parsed[0] == {"date": "2026-01-01", "summary": "The first day of January"}
    assert parsed[-1] == {"date": "2028-12-25", "summary": "Christmas Day"}

    # 2. Union merge preserves historical 2025 dates when 1823 drops 2025 from rolling 3-year window
    existing_doc = {
        "dataset_id": "hk-dpo-1823-public-holidays",
        "upstream_raw_sha256": "old_sha",
        "retrieved_date": "2026-12-13",
        "coverage_years": [2025, 2026],
        "holiday_count": 2,
        "holidays": [
            {"date": "2025-01-01", "summary": "The first day of January"},
            {"date": "2026-01-01", "summary": "The first day of January"},
        ],
    }
    raw_sha = hashlib.sha256(bom_bytes).hexdigest()
    merged, changed = merge_holidays(existing_doc, parsed, raw_sha, "2027-06-01")
    assert len(changed) == 13
    assert merged["coverage_years"] == [2025, 2026, 2027, 2028]
    assert merged["holiday_count"] == 15
    assert merged["upstream_raw_sha256"] == raw_sha
    assert merged["retrieved_date"] == "2027-06-01"
    assert any(row["date"] == "2025-01-01" for row in merged["holidays"])
    assert any(row["date"] == "2028-12-25" for row in merged["holidays"])

    # 3. Idempotent no-op when no new or changed holiday rows exist
    idem_doc, idem_changed = merge_holidays(merged, parsed, "different_raw_sha", "2027-07-01")
    assert idem_changed == []
    assert idem_doc == merged
    assert idem_doc["retrieved_date"] == "2027-06-01"

    # 4. Malformed feed rejection (< 12 unique entries or missing structure)
    too_few = json.dumps({"vcalendar": [{"vevent": events_2026_2028[:11]}]}).encode("utf-8")
    with pytest.raises(ValueError, match="expected >= 12"):
        parse_1823_feed(too_few)
    with pytest.raises(ValueError):
        parse_1823_feed(b'{"vcalendar": []}')

    # 5. update_lock_pin updates SHA-256, bytes, retrieved_date with LF newlines
    lock_file = tmp_path / "lock.json"
    lock_file.write_text(
        json.dumps(
            {
                "version": "0.1.0",
                "pins": [
                    {
                        "file": "facts/hk_public_holidays.json",
                        "upstream_url": "https://www.1823.gov.hk/common/ical/en.json",
                        "retrieved_date": "2026-12-13",
                        "sha256": "0" * 64,
                        "bytes": 1,
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    sample_bytes = (json.dumps(merged, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    update_lock_pin(lock_file, "facts/hk_public_holidays.json", sample_bytes, "2027-06-01")
    raw_lock_bytes = lock_file.read_bytes()
    assert b"\r\n" not in raw_lock_bytes
    updated_lock = json.loads(raw_lock_bytes.decode("utf-8"))
    pin = updated_lock["pins"][0]
    assert pin["sha256"] == hashlib.sha256(sample_bytes).hexdigest()
    assert pin["bytes"] == len(sample_bytes)
    assert pin["retrieved_date"] == "2027-06-01"


def test_deadline_holiday_coverage_years_guard() -> None:
    # Covered year (2026): keeps its normal tier with holiday_coverage_complete=True
    # (NAR1 calendar receipts are tier3_lean4_proved since issue #143).
    for regime, anchor, sub, tier in (
        ("cap622_nar1", "2026-05-02", "2026-06-15", "tier3_lean4_proved"),
        ("cap117_stamping_30d", "2026-05-07", "2026-06-06", "tier3_lean4_proved"),
    ):
        ok_res = execute_tool(
            "hk_deadline_penalty_eval",
            {"regime": regime, "anchor_date": anchor, "submission_date": sub},
        )
        assert ok_res["holiday_coverage_complete"] is True
        assert ok_res["holiday_coverage_years"] == [2025, 2026, 2027]
        assert ok_res["verification_tier"] == tier
        assert "stale_weight_warning" not in ok_res

    # Out-of-range years (2024 and 2028) on both regimes step down to tier1_official_vectors + warning
    for regime, anchor, sub, missing_yr in (
        ("cap622_nar1", "2024-05-02", "2024-06-15", "2024"),
        ("cap622_nar1", "2028-05-02", "2028-06-15", "2028"),
        ("cap117_stamping_30d", "2024-05-07", "2024-06-06", "2024"),
        ("cap117_stamping_30d", "2028-05-07", "2028-06-06", "2028"),
    ):
        warn_res = execute_tool(
            "hk_deadline_penalty_eval",
            {"regime": regime, "anchor_date": anchor, "submission_date": sub},
        )
        assert warn_res["holiday_coverage_complete"] is False
        assert warn_res["holiday_coverage_years"] == [2025, 2026, 2027]
        assert warn_res["verification_tier"] == "tier1_official_vectors"
        assert "stale_weight_warning" in warn_res
        assert missing_yr in warn_res["stale_weight_warning"]


_FORBIDDEN_COPYRIGHT_MARKERS: tuple[str, ...] = (
    "all rights reserved",
    "reproduced with permission",
    "ifrs foundation",
    "illustrative example",
)
_VALID_AUTHORITY_CLASSES: frozenset[str] = frozenset(
    {"hksar_open_data", "hksar_statute", "hk_regulator_nonstatutory", "private_standard_body"}
)
_VALID_CONTENT_KINDS: frozenset[str] = frozenset({"clean_room_parameters", "derived_open_data"})
_LARGE_FACT_ALLOWLIST: frozenset[str] = frozenset({"immd_eligible_universities.json"})


def _iter_json_strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        out: list[str] = []
        for v in node.values():
            out.extend(_iter_json_strings(v))
        return out
    if isinstance(node, list):
        out = []
        for item in node:
            out.extend(_iter_json_strings(item))
        return out
    return []


def validate_clean_room_hygiene(
    facts_dir: Path,
    vectors_suites_dir: Path | None = None,
    *,
    repo_root: Path | None = None,
) -> None:
    from urllib.parse import urlparse

    if repo_root is not None:
        assert (repo_root / "NOTICE").is_file(), "Root NOTICE file is required."
        assert (repo_root / "SKILL.md").is_file(), "Root SKILL.md file is required."

    pin_meta_by_file: dict[str, dict[str, str]] = {}
    pins_dir = facts_dir / "pins"
    if pins_dir.is_dir():
        for pin_path in sorted(pins_dir.glob("*.json")):
            frag = json.loads(pin_path.read_text(encoding="utf-8"))
            entries = frag["pins"] if isinstance(frag, dict) and "pins" in frag else (frag if isinstance(frag, list) else [frag])
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                rel_file = entry.get("file", "")
                auth_cls = entry.get("authority_class")
                ckind = entry.get("content_kind")
                upstream = entry.get("upstream_url", "")
                if auth_cls is not None:
                    assert auth_cls in _VALID_AUTHORITY_CLASSES, f"Invalid authority_class {auth_cls!r} in {pin_path.name}"
                    host = (urlparse(upstream).hostname or "").lower()
                    if host in {"hkex.com.hk", "www.hkex.com.hk", "en-rules.hkex.com.hk", "sfc.hk", "www.sfc.hk"}:
                        assert auth_cls == "hk_regulator_nonstatutory", (
                            f"Non-statutory regulator URL {upstream!r} must use authority_class='hk_regulator_nonstatutory'"
                        )
                    elif host in {"hkicpa.org.hk", "www.hkicpa.org.hk", "ifrs.org", "www.ifrs.org"}:
                        assert auth_cls == "private_standard_body", (
                            f"Private standard URL {upstream!r} must use authority_class='private_standard_body'"
                        )
                if ckind is not None:
                    assert ckind in _VALID_CONTENT_KINDS, f"Invalid content_kind {ckind!r} in {pin_path.name}"
                if auth_cls in {"hk_regulator_nonstatutory", "private_standard_body"} and ckind is not None:
                    assert ckind == "clean_room_parameters", (
                        f"{auth_cls} pins must use content_kind='clean_room_parameters'"
                    )
                if isinstance(rel_file, str) and rel_file:
                    pin_meta_by_file[rel_file] = {
                        "authority_class": auth_cls or "",
                        "content_kind": ckind or "",
                    }

    for path in sorted(facts_dir.rglob("*")):
        if not path.is_file():
            continue
        if path.name == ".gitkeep":
            continue
        assert path.suffix.lower() == ".json", f"Disallowed non-JSON artifact under facts/: {path}"

        rel_key = f"facts/{path.relative_to(facts_dir).as_posix()}"
        meta = pin_meta_by_file.get(rel_key, {})
        auth_cls = meta.get("authority_class", "")
        ckind = meta.get("content_kind", "")

        if path.parent == facts_dir and path.name != "lock.json":
            if path.name not in _LARGE_FACT_ALLOWLIST and ckind != "derived_open_data":
                size_bytes = path.stat().st_size
                assert size_bytes <= 16_384, (
                    f"Fact file {path.name} exceeds 16 KB clean-room parameter ceiling ({size_bytes} bytes)"
                )

        parsed = json.loads(path.read_text(encoding="utf-8"))
        max_len = 200 if auth_cls in {"hk_regulator_nonstatutory", "private_standard_body"} else 300
        for s in _iter_json_strings(parsed):
            assert len(s) <= max_len, f"String exceeds {max_len}-char clean-room cap in {path}: {len(s)} chars"
            low = s.lower()
            for marker in _FORBIDDEN_COPYRIGHT_MARKERS:
                assert marker not in low, f"Forbidden copyright marker {marker!r} found in {path}"

    if vectors_suites_dir is not None and vectors_suites_dir.is_dir():
        for vpath in sorted(vectors_suites_dir.glob("*.json")):
            vdoc = json.loads(vpath.read_text(encoding="utf-8"))
            for s in _iter_json_strings(vdoc):
                low = s.lower()
                for marker in _FORBIDDEN_COPYRIGHT_MARKERS:
                    assert marker not in low, f"Forbidden copyright marker {marker!r} found in {vpath}"


def test_facts_clean_room_hygiene() -> None:
    validate_clean_room_hygiene(
        REPO_ROOT / "facts",
        REPO_ROOT / "vectors" / "suites",
        repo_root=REPO_ROOT,
    )


def test_mcp_cors_preflight_and_stateless_get_405(monkeypatch: pytest.MonkeyPatch) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    origin = "https://inspector.modelcontextprotocol.io"
    try:
        preflight = client.options(
            "/mcp",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type, mcp-protocol-version",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers.get("access-control-allow-origin") == "*"
        allow_methods = {m.strip().upper() for m in preflight.headers.get("access-control-allow-methods", "").split(",")}
        assert {"POST", "GET", "DELETE", "OPTIONS"}.issubset(allow_methods)
        allow_headers = {h.strip().lower() for h in preflight.headers.get("access-control-allow-headers", "").split(",")}
        assert {"content-type", "mcp-protocol-version"}.issubset(allow_headers)

        # Unlisted external Origin is blocked on POST /mcp unless explicitly allowlisted
        blocked_resp = client.post(
            "/mcp",
            headers={"Origin": origin},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
        )
        assert blocked_resp.status_code == 403

        monkeypatch.setenv("HK_RULES_ALLOWED_ORIGINS", origin)
        post_resp = client.post(
            "/mcp",
            headers={"Origin": origin},
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
        )
        assert post_resp.status_code == 200
        assert post_resp.headers.get("access-control-allow-origin") == "*"

        # Stateless POST-only Streamable HTTP MUST return 405 on GET /mcp per MCP spec
        get_resp = client.get("/mcp", headers={"Origin": origin})
        assert get_resp.status_code == 405
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_telemetry_allowlist_drops_unmapped_slugs_and_counts_candidates(capsys: pytest.CaptureFixture[str]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    capsys.readouterr()
    try:
        secret_slug = "hk_my_secret_phone_91234567"
        secret_resp = client.post(f"/v1/eval/{secret_slug}", json={})
        assert secret_resp.status_code == 404

        cand_resp = client.post("/v1/eval/hk_hkex_ch14a_eval", json={})
        assert cand_resp.status_code == 404

        captured = capsys.readouterr()
        assert secret_slug not in captured.err
        assert "91234567" not in captured.err

        err_lines = [json.loads(ln) for ln in captured.err.strip().splitlines() if ln.strip()]
        assert len(err_lines) == 2
        assert err_lines[0]["tool_name"] == "__unknown__"
        assert err_lines[0]["unknown_tool_requested"] == "__unmapped__"
        assert err_lines[1]["tool_name"] == "__unknown__"
        assert err_lines[1]["unknown_tool_requested"] == "hk_hkex_ch14a_eval"

        summary = client.get("/v1/telemetry/summary").json()
        assert summary["unmapped_unknown_calls"] == 1
        assert summary["unknown_tools_top"] == [{"tool": "hk_hkex_ch14a_eval", "count": 1}]
        assert secret_slug not in json.dumps(summary)

        demand = execute_tool("hk_rules_demand_index", {"pillar": "all", "top_n": 25, "include_live": True})
        assert demand["live_window"]["unmapped_unknown_calls"] == 1
        assert demand["live_window"]["unmapped_unknown_slugs"] == []
        assert demand["roadmap_demand_ranking"][0]["chapter_id"] == "hkex_ch14a_connected"
        assert demand["roadmap_demand_ranking"][0]["observed_unfulfilled_calls"] == 1
        assert secret_slug not in json.dumps(demand)
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_bounded_json_depth_and_oversized_int_http_resilience() -> None:
    from hk_rules_mcp.mcp_server import _parse_bounded_json

    assert _parse_bounded_json(("[" * 32) + "1" + ("]" * 32)) == [
        [
            [[[[[[[[[[[[[[[[[[[[[[[[[[[[[[1]]]]]]]]]]]]]]]]]]]]]]]]]]]]]]
        ]
    ]
    escaped_str_payload = '{"s":"' + ("[" * 100) + '\\"\\\\' + ("]" * 100) + '"}'
    parsed_escaped = _parse_bounded_json(escaped_str_payload)
    assert isinstance(parsed_escaped, dict) and parsed_escaped["s"].startswith("[")

    with pytest.raises(ValueError, match="depth"):
        _parse_bounded_json(("[" * 33) + "1" + ("]" * 33))

    deep_payload = ("[" * 30_000) + ("]" * 30_000)
    big_int_payload = '{"x":' + ("9" * 5000) + "}"

    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        for raw_payload in (deep_payload, big_int_payload):
            r_rest = client.post(
                "/v1/eval/hk_stamp_duty_eval",
                content=raw_payload,
                headers={"Content-Type": "application/json"},
            )
            assert r_rest.status_code == 400

            r_mcp = client.post(
                "/mcp",
                content=raw_payload,
                headers={"Content-Type": "application/json"},
            )
            assert r_mcp.status_code == 400
            assert r_mcp.json()["error"]["code"] == -32700
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_stdio_bounded_json_and_line_size_resilience() -> None:
    deep_line = ("[" * 30_000) + ("]" * 30_000)
    big_int_line = '{"jsonrpc":"2.0","id":1,"params":{"x":' + ("9" * 5000) + "}}"
    oversized_line = '{"jsonrpc":"2.0","id":2,"method":"ping","pad":"' + ("a" * 70_000) + '"}'
    ping_line = json.dumps({"jsonrpc": "2.0", "id": 10, "method": "ping"})
    tools_list_line = json.dumps({"jsonrpc": "2.0", "id": 11, "method": "tools/list"})

    stdin_stream = "\n".join([deep_line, big_int_line, oversized_line, ping_line, tools_list_line]) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "hk_rules_mcp.mcp_server", "--stdio"],
        cwd=str(REPO_ROOT),
        input=stdin_stream,
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert proc.stderr == ""
    out_lines = [json.loads(ln) for ln in proc.stdout.strip().splitlines()]
    assert len(out_lines) == 5
    assert out_lines[0]["error"]["code"] == -32700
    assert out_lines[1]["error"]["code"] == -32700
    assert out_lines[2]["error"]["code"] == -32600
    assert out_lines[3] == {"jsonrpc": "2.0", "id": 10, "result": {}}
    assert out_lines[4]["id"] == 11
    assert len(out_lines[4]["result"]["tools"]) >= 24


def test_extract_client_ip_trusted_hops_and_uvicorn_access_log_default(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace
    import uvicorn

    from hk_rules_mcp.mcp_server import extract_client_ip, main

    def _fake_request(xff: str | None, client_host: str | None = "10.0.0.5") -> object:
        headers = {"x-forwarded-for": xff} if xff is not None else {}
        client = SimpleNamespace(host=client_host) if client_host is not None else None
        return SimpleNamespace(headers=headers, client=client)

    monkeypatch.setenv("HK_RULES_TRUST_XFF", "1")
    monkeypatch.setenv("HK_RULES_TRUSTED_PROXY_HOPS", "2")
    assert extract_client_ip(_fake_request("203.0.113.9, 198.51.100.2")) == "203.0.113.9"
    assert extract_client_ip(_fake_request("[2001:db8::9]:8443, 198.51.100.2")) == "2001:db8::9"
    assert extract_client_ip(_fake_request("203.0.113.9:8443, 198.51.100.2")) == "203.0.113.9"
    assert extract_client_ip(_fake_request("not-an-ip, 198.51.100.2", client_host="10.0.0.5")) == "10.0.0.5"
    assert extract_client_ip(_fake_request("[2001:db8::9]:99999, 198.51.100.2", client_host="10.0.0.5")) == "10.0.0.5"
    assert extract_client_ip(_fake_request("bad:port, 198.51.100.2", client_host=None)) == "local"

    monkeypatch.setenv("HK_RULES_TRUSTED_PROXY_HOPS", "invalid")
    assert extract_client_ip(_fake_request("203.0.113.9, 198.51.100.2")) == "198.51.100.2"

    recorded_kwargs: list[dict[str, object]] = []

    def _fake_uvicorn_run(_app: object, **kwargs: object) -> None:
        recorded_kwargs.append(kwargs)

    monkeypatch.setattr(uvicorn, "run", _fake_uvicorn_run)
    monkeypatch.delenv("HK_RULES_ACCESS_LOG", raising=False)
    assert main(["--http", "--port", "8080"]) == 0
    assert recorded_kwargs[-1]["access_log"] is False

    monkeypatch.setenv("HK_RULES_ACCESS_LOG", "1")
    assert main(["--http", "--port", "8080"]) == 0
    assert recorded_kwargs[-1]["access_log"] is True


def test_stdio_invalid_utf8_and_bounded_line_reads() -> None:
    import io
    import os
    from types import SimpleNamespace

    from hk_rules_mcp.mcp_server import MAX_REQUEST_BODY_BYTES, _iter_bounded_stdio_lines

    class _RecordingBinaryStream:
        def __init__(self, data: bytes) -> None:
            self._buf = io.BytesIO(data)
            self.read_sizes: list[int] = []

        def readline(self, size: int = -1) -> bytes:
            self.read_sizes.append(size)
            return self._buf.readline(size)

    oversized_bin = b'{"jsonrpc":"2.0","id":2,"pad":"' + (b"a" * 200_000) + b'"}\n'
    valid_ping = b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
    recorder = _RecordingBinaryStream(oversized_bin + valid_ping)
    fake_stdin = SimpleNamespace(buffer=recorder)

    chunks = list(_iter_bounded_stdio_lines(fake_stdin, max_bytes=MAX_REQUEST_BODY_BYTES))
    assert chunks == [(None, True), (valid_ping, False)]
    assert all(0 < sz <= MAX_REQUEST_BODY_BYTES + 1 for sz in recorder.read_sizes)

    binary_stream = b"\xff\xfe\n" + oversized_bin + valid_ping
    env = {**os.environ, "PYTHONUTF8": "1"}
    proc = subprocess.run(
        [sys.executable, "-m", "hk_rules_mcp.mcp_server", "--stdio"],
        cwd=str(REPO_ROOT),
        input=binary_stream,
        env=env,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert proc.stderr == b""
    out_lines = [json.loads(ln) for ln in proc.stdout.decode("utf-8").strip().splitlines()]
    assert len(out_lines) == 3
    assert out_lines[0]["error"]["code"] == -32700
    assert out_lines[1]["error"]["code"] == -32600
    assert out_lines[2] == {"jsonrpc": "2.0", "id": 1, "result": {}}


def test_http_startup_warns_when_public_url_unset(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    import uvicorn

    from hk_rules_mcp.mcp_server import main

    monkeypatch.setattr(uvicorn, "run", lambda _app, **_kwargs: None)
    monkeypatch.delenv("HK_RULES_PUBLIC_URL", raising=False)
    assert main(["--http", "--port", "8080"]) == 0
    captured = capsys.readouterr()
    assert "HK_RULES_PUBLIC_URL" in captured.err

    monkeypatch.setenv("HK_RULES_PUBLIC_URL", "https://mcp.example.hk")
    assert main(["--http", "--port", "8080"]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
