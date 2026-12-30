"""Differential parity tests between Python hk_hkex_ch18b_spac_eval and Lean hkex-ch18b-spac CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_ch18b_spac_de_spac_gates.json"
TOOL_NAME = "hk_hkex_ch18b_spac_eval"

SHARED_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "mode",
    "evaluation_date",
    "module_ref",
    "rule_ref",
    "ch18b_effective_date",
    "lean_theorems",
    "mode_compliant",
)

MODE_FIELDS: dict[str, tuple[str, ...]] = {
    "spac_ipo": SHARED_FIELDS
    + (
        "ipo_gross_proceeds_cents",
        "share_issue_price_cents",
        "escrow_funded_cents",
        "professional_investors_count",
        "institutional_pi_count",
        "institutional_pi_holding_bps",
        "total_shares_at_listing",
        "promoter_shares_issued",
        "earn_out_shares_max",
        "total_warrant_underlying_shares",
        "promoter_warrant_issue_price_cents",
        "promoter_shares_bps_floor",
        "promoter_combined_bps_floor",
        "warrant_dilution_bps_floor",
        "meets_min_ipo_proceeds",
        "meets_min_share_price",
        "meets_escrow_100pct",
        "meets_open_market_pi",
        "within_promoter_share_cap_20pct",
        "within_promoter_combined_cap_30pct",
        "within_warrant_dilution_cap_50pct",
        "meets_promoter_warrant_min_price_10pct",
    ),
    "de_spac_deadlines": SHARED_FIELDS
    + (
        "listing_date",
        "announcement_date",
        "completion_date",
        "announcement_extension_months",
        "completion_extension_months",
        "extension_shareholder_approved",
        "extension_exchange_approved",
        "extension_approved",
        "effective_announcement_extension_months",
        "effective_completion_extension_months",
        "base_announcement_deadline",
        "effective_announcement_deadline",
        "base_completion_deadline",
        "effective_completion_deadline",
        "announcement_met",
        "completion_met",
        "announcement_breached",
        "completion_breached",
        "trading_suspension_triggered",
        "return_of_funds_required",
        "return_of_funds_within_months",
        "deadline_status",
    ),
    "de_spac_pipe": SHARED_FIELDS
    + (
        "pipe_regime",
        "temp_mod_start_date",
        "temp_mod_end_date",
        "temp_mod_active",
        "temp_mod_cap_cents",
        "temp_mod_cap_binding",
        "ipo_gross_proceeds_cents",
        "target_fair_market_value_cents",
        "target_negotiated_value_cents",
        "negotiated_value_tier",
        "required_pipe_bps",
        "pct_required_pipe_cents",
        "effective_required_pipe_cents",
        "independent_pipe_cents",
        "sophisticated_pipe_cents",
        "sophisticated_investors_count",
        "sophisticated_min_aum_hkd_cents",
        "meets_target_fmv_80pct",
        "meets_independent_pipe_min",
        "meets_sophisticated_share_50pct",
        "meets_sophisticated_count_3",
        "schedule_covered_until",
        "schedule_coverage_complete",
    ),
}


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
    try:
        yield binary
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    mode = str(inp["mode"])
    if mode == "spac_ipo":
        return [
            "hkex-ch18b-spac",
            "spac_ipo",
            str(inp["evaluation_date"]),
            str(inp["ipo_gross_proceeds_cents"]),
            str(inp["share_issue_price_cents"]),
            str(inp["escrow_funded_cents"]),
            str(inp["professional_investors_count"]),
            str(inp["institutional_pi_count"]),
            str(inp["institutional_pi_holding_bps"]),
            str(inp["total_shares_at_listing"]),
            str(inp["promoter_shares_issued"]),
            str(inp.get("earn_out_shares_max", 0)),
            str(inp["total_warrant_underlying_shares"]),
            str(inp.get("promoter_warrant_issue_price_cents", 0)),
        ]
    if mode == "de_spac_deadlines":
        ann = inp.get("announcement_date")
        comp = inp.get("completion_date")
        return [
            "hkex-ch18b-spac",
            "de_spac_deadlines",
            str(inp["evaluation_date"]),
            str(inp["listing_date"]),
            "none" if ann is None else str(ann),
            "none" if comp is None else str(comp),
            str(inp.get("announcement_extension_months", 0)),
            str(inp.get("completion_extension_months", 0)),
            "true" if inp.get("extension_shareholder_approved", False) else "false",
            "true" if inp.get("extension_exchange_approved", False) else "false",
        ]
    return [
        "hkex-ch18b-spac",
        "de_spac_pipe",
        str(inp["evaluation_date"]),
        str(inp["ipo_gross_proceeds_cents"]),
        str(inp["target_fair_market_value_cents"]),
        str(inp["target_negotiated_value_cents"]),
        str(inp["independent_pipe_cents"]),
        str(inp["sophisticated_pipe_cents"]),
        str(inp["sophisticated_investors_count"]),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool(TOOL_NAME, inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    ln = json.loads(proc.stdout)
    for field in MODE_FIELDS[str(inp["mode"])]:
        assert ln[field] == py[field], f"Mismatch on {field!r}: lean={ln[field]!r} vs py={py[field]!r}"


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_boundary_cliffs(lean_bin: Path) -> None:
    # PIPE tier cliffs & temp-mod edges
    for dt_s in ("2024-08-31", "2024-09-01", "2027-08-31", "2027-09-01"):
        for nv in (
            199_999_999_999,
            200_000_000_000,
            499_999_999_999,
            500_000_000_000,
            699_999_999_999,
            700_000_000_000,
        ):
            _assert_parity(
                lean_bin,
                {
                    "mode": "de_spac_pipe",
                    "evaluation_date": dt_s,
                    "ipo_gross_proceeds_cents": 100_000_000_000,
                    "target_fair_market_value_cents": 80_000_000_000,
                    "target_negotiated_value_cents": nv,
                    "independent_pipe_cents": 50_000_000_000,
                    "sophisticated_pipe_cents": 25_000_000_000,
                    "sophisticated_investors_count": 3,
                },
            )


def test_lean_cli_rejects_bad_args(lean_bin: Path) -> None:
    bad_invocations = [
        # Leading zero rejected by parseStrictNat
        ["hkex-ch18b-spac", "de_spac_pipe", "2025-06-01", "0100", "80", "100", "25", "12", "3"],
        # Trailing whitespace rejected by parseISOStrict
        ["hkex-ch18b-spac", "de_spac_pipe", "2025-06-01 ", "100", "80", "100", "25", "12", "3"],
        # Invalid calendar date
        ["hkex-ch18b-spac", "de_spac_pipe", "2025-02-29", "100", "80", "100", "25", "12", "3"],
        # Pre-2022-01-01
        ["hkex-ch18b-spac", "de_spac_pipe", "2021-12-31", "100", "80", "100", "25", "12", "3"],
        # Cross-field violation: completion without announcement
        ["hkex-ch18b-spac", "de_spac_deadlines", "2025-06-15", "2022-06-15", "none", "2025-06-15", "0", "0", "false", "false"],
        # Cross-field violation: sophisticated > independent
        ["hkex-ch18b-spac", "de_spac_pipe", "2025-06-01", "100", "80", "100", "25", "26", "3"],
        # Unknown mode
        ["hkex-ch18b-spac", "bad_mode", "2025-06-01"],
    ]
    for args in bad_invocations:
        proc = subprocess.run(
            [str(lean_bin), *args],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode != 0, f"Expected non-zero exit for {args!r}, got stdout={proc.stdout!r}"
        payload = json.loads(proc.stdout)
        assert payload["ok"] is False
