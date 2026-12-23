"""Differential parity tests between Python hk_sme_grant_bud_eval and Lean hkpc-bud-grant CLI."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkpc_bud_grant_sunset_gates.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "regime_applied",
    "programme",
    "application_date",
    "eligible",
    "sunset_blocked",
    "ineligibility_reasons",
    "eligible_economies_count",
    "matching_ratio_label",
    "matching_ratio_bps",
    "initial_payment_pct",
    "per_app_cap_cents",
    "max_duration_months",
    "audit_fee_cap_cents",
    "capped_audit_fee_cents",
    "max_audit_grant_cents",
    "total_eligible_spend_cents",
    "raw_matched_grant_cents",
    "ip_raw_grant_cents",
    "ip_grant_capped_cents",
    "remaining_concurrent_cents",
    "remaining_lifetime_cents",
    "remaining_ecom_cents",
    "remaining_ip_cents",
    "remaining_emf_cents",
    "emf_claim_deadline_date",
    "approved_grant_cents",
    "initial_payment_cents",
    "enterprise_cash_cents",
    "easy_bud_cooldown_next_eligible_date",
    "procurement_tier",
    "required_quotations",
    "open_tender_required",
    "lean_theorems",
)


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand_name = "hk-rules.exe" if sys.platform == "win32" else "hk-rules"
    cand = REPO_ROOT / ".lake" / "build" / "bin" / cand_name
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    return binary


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    return [
        "hkpc-bud-grant",
        str(inp["programme"]),
        str(inp["application_date"]),
        str(inp["eligible_spend_cents"]),
        str(inp.get("audit_fee_cents", 0)),
        "true" if inp.get("has_valid_br", True) else "false",
        "true" if inp.get("is_listed_company", False) else "false",
        "true" if inp.get("has_substantive_hk_ops", True) else "false",
        str(inp.get("project_duration_months", 12)),
        str(inp.get("active_bud_funding_cents", 0)),
        str(inp.get("cumulative_bud_used_cents", 0)),
        str(inp.get("cumulative_bud_projects", 0)),
        str(inp.get("cumulative_ecom_used_cents", 0)),
        str(inp.get("ip_spend_cents", 0)),
        str(inp.get("cumulative_ip_used_cents", 0)),
        str(inp.get("emf_prior_cumulative_grant_cents", 0)),
        str(inp["prior_easy_bud_submission_date"]) if "prior_easy_bud_submission_date" in inp else "-",
        str(inp["earliest_contract_or_deposit_date"]) if "earliest_contract_or_deposit_date" in inp else "-",
        str(inp["activity_completion_date"]) if "activity_completion_date" in inp else "-",
        str(inp.get("procurement_item_value_cents", 0)),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool("hk_sme_grant_bud_eval", inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=True,
        capture_output=True,
        text=True,
    )
    lean = json.loads(proc.stdout)
    for field in PARITY_FIELDS:
        assert py[field] == lean[field], f"Parity mismatch on {field} for {inp!r}: py={py[field]!r} lean={lean[field]!r}"


def test_hkpc_bud_vectors_lean_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"])


def test_hkpc_bud_randomized_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(2042026)
    programmes = ("bud_general", "bud_ecommerce_easy", "easy_bud", "emf_standalone", "tvp")
    dates = (
        "2024-12-30",
        "2024-12-31",
        "2025-01-01",
        "2025-03-13",
        "2025-03-14",
        "2026-04-29",
        "2026-04-30",
        "2026-06-14",
        "2026-06-15",
        "2026-06-30",
        "2026-07-01",
        "2026-08-29",
        "2026-08-30",
        "2026-10-15",
        "2027-03-31",
    )
    proc_vals = (0, 500000, 500001, 5000000, 5000001, 30000000, 30000001, 136000000, 136000001)
    for _ in range(40):
        spend = rng.choice((0, 1, 3, 4, 100_000, 40_000_000, 60_000_000, 120_000_000, 400_000_000))
        ip_spend = rng.randint(0, spend)
        inp: dict[str, Any] = {
            "programme": rng.choice(programmes),
            "application_date": rng.choice(dates),
            "eligible_spend_cents": spend,
            "audit_fee_cents": rng.choice((0, 400_000, 500_000, 800_000, 1_000_000, 1_500_000)),
            "has_valid_br": rng.choice((True, True, True, False)),
            "is_listed_company": rng.choice((False, False, False, True)),
            "has_substantive_hk_ops": rng.choice((True, True, True, False)),
            "project_duration_months": rng.choice((6, 12, 13, 24, 25)),
            "active_bud_funding_cents": rng.choice((0, 20_000_000, 60_000_000, 80_000_000, 90_000_000)),
            "cumulative_bud_used_cents": rng.choice((0, 300_000_000, 690_000_000, 700_000_000, 720_000_000)),
            "cumulative_bud_projects": rng.choice((0, 10, 69, 70, 75)),
            "cumulative_ecom_used_cents": rng.choice((0, 50_000_000, 95_000_000, 100_000_000, 110_000_000)),
            "ip_spend_cents": ip_spend,
            "cumulative_ip_used_cents": rng.choice((0, 30_000_000, 58_000_000, 60_000_000, 65_000_000)),
            "emf_prior_cumulative_grant_cents": rng.choice((0, 50_000_000, 92_000_000, 100_000_000, 105_000_000)),
            "procurement_item_value_cents": rng.choice(proc_vals),
        }
        if rng.random() < 0.5:
            inp["prior_easy_bud_submission_date"] = rng.choice(("2026-01-31", "2026-03-14", "2026-03-15", "2026-03-16"))
        if rng.random() < 0.5:
            inp["earliest_contract_or_deposit_date"] = rng.choice(("2026-06-14", "2026-06-15", "2026-06-16"))
        if rng.random() < 0.5:
            inp["activity_completion_date"] = rng.choice(("2026-06-29", "2026-06-30", "2026-07-01"))
        _assert_parity(lean_bin, inp)
