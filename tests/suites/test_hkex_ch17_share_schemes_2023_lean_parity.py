"""Differential parity tests between Python hk_hkex_ch17_share_schemes_eval and Lean hkex-ch17-share-schemes CLI."""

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
from hk_rules_mcp.rules.hkex_ch17_share_schemes_2023 import (
    GRANTEE_CATEGORIES,
    GRANTEE_ROLES,
    INSTRUMENT_TYPES,
    TOOL,
    VESTING_EXCEPTIONS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_ch17_share_schemes_2023.json"

COMMON_PARITY: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "mode",
    "grant_date",
    "ch17_2023_regime_active",
    "treasury_regime_active",
    "issued_shares",
    "treasury_shares",
    "effective_denominator",
    "lean_theorems",
)

MODE_PARITY: dict[str, tuple[str, ...]] = {
    "scheme_mandate": COMMON_PARITY
    + (
        "existing_scheme_shares_used",
        "proposed_grant_shares",
        "total_scheme_shares_after_grant",
        "mandate_limit_bps",
        "mandate_cap_shares_floor",
        "used_bps_floor",
        "exact_ratio_bps",
        "exceeds_scheme_mandate",
        "is_service_provider_grant",
        "service_provider_sublimit_shares",
        "service_provider_shares_used",
        "service_provider_total_after_grant",
        "service_provider_sublimit_exceeds_mandate",
        "exceeds_service_provider_sublimit",
        "is_refreshment",
        "refresh_3yr_rule_active",
        "next_ordinary_refresh_date",
        "within_3yr_cycle",
        "pro_rata_issue_unchanged_pct",
        "refresh_requires_independent_approval",
        "refresh_approval_path",
        "refresh_abstaining_parties",
        "grant_within_limits",
    ),
    "individual_cap_12m": COMMON_PARITY
    + (
        "trailing_12m_shares_granted",
        "proposed_grant_shares",
        "total_12m_shares",
        "cap_bps",
        "cap_shares_floor",
        "individual_12m_bps_floor",
        "exact_ratio_bps",
        "exceeds_1pct_cap",
        "requires_shareholder_approval",
        "abstaining_parties",
    ),
    "connected_grant_17_04": COMMON_PARITY
    + (
        "grantee_role",
        "instrument_type",
        "trailing_12m_shares_granted",
        "trailing_12m_share_awards_granted",
        "proposed_grant_shares",
        "total_12m_shares",
        "total_12m_awards_shares",
        "connected_cap_bps",
        "general_cap_bps",
        "grant_12m_bps_floor",
        "exact_ratio_bps",
        "exceeds_0_1pct_cap",
        "exceeds_1pct_cap",
        "aggregate_12m_value_cents",
        "legacy_hk5m_threshold_cents",
        "legacy_hk5m_threshold_removed",
        "legacy_hk5m_exemption_applied",
        "requires_ined_approval",
        "requires_named_disclosure_in_announcement",
        "requires_shareholder_approval",
        "approval_trigger",
        "abstaining_parties",
    ),
    "vesting_period": COMMON_PARITY
    + (
        "instrument_type",
        "grantee_category",
        "is_director_or_senior_management",
        "vesting_months",
        "vesting_exception",
        "scheme_document_permits_exception",
        "remuneration_committee_view_required",
        "remuneration_committee_view_disclosed",
        "min_vesting_rule_applicable",
        "min_vesting_months_required",
        "exception_used",
        "vesting_compliant",
        "violation_reason",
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
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    mode = inp["mode"]
    common = [
        "hkex-ch17-share-schemes",
        mode,
        str(inp["grant_date"]),
        str(inp["issued_shares"]),
        str(inp["treasury_shares"]),
    ]
    if mode == "scheme_mandate":
        return common + [
            str(inp["existing_scheme_shares_used"]),
            str(inp["proposed_grant_shares"]),
            _b(inp["is_service_provider_grant"]),
            str(inp.get("service_provider_sublimit_shares", 0)),
            str(inp.get("service_provider_shares_used", 0)),
            _b(inp["is_refreshment"]),
            str(inp.get("last_mandate_date", "2023-01-01")),
            _b(inp.get("pro_rata_issue_unchanged_pct", False)),
            _b(inp.get("has_controlling_shareholder", False)),
        ]
    if mode == "individual_cap_12m":
        return common + [
            str(inp["trailing_12m_shares_granted"]),
            str(inp["proposed_grant_shares"]),
        ]
    if mode == "connected_grant_17_04":
        return common + [
            str(inp["grantee_role"]),
            str(inp["instrument_type"]),
            str(inp["trailing_12m_shares_granted"]),
            str(inp.get("trailing_12m_share_awards_granted", 0)),
            str(inp["proposed_grant_shares"]),
            str(inp.get("aggregate_12m_value_cents", 0)),
        ]
    return common + [
        str(inp["instrument_type"]),
        str(inp["grantee_category"]),
        _b(inp["is_director_or_senior_management"]),
        str(inp["vesting_months"]),
        str(inp["vesting_exception"]),
        _b(inp["scheme_document_permits_exception"]),
        _b(inp.get("remuneration_committee_view_disclosed", False)),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool(TOOL, inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    ln = json.loads(proc.stdout)
    for field in MODE_PARITY[inp["mode"]]:
        assert ln[field] == py[field], f"Mismatch on {field!r} for {inp!r}: lean={ln[field]!r} vs py={py[field]!r}"


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_random_fuzz(lean_bin: Path) -> None:
    rng = random.Random(20230101)
    dates = ["2022-06-15", "2022-12-31", "2023-01-01", "2024-06-10", "2024-06-11", "2026-02-28"]
    for _ in range(30):
        gd = rng.choice(dates)
        issued = rng.randint(100_000, 2_000_000_000)
        treasury = rng.randint(0, issued // 5) if gd >= "2024-06-11" else 0
        choice = rng.randint(0, 3)
        if choice == 0:
            is_sp = (gd >= "2023-01-01") and rng.choice([True, False])
            is_ref = rng.choice([True, False])
            existing = rng.randint(0, issued // 8)
            inp: dict[str, Any] = {
                "mode": "scheme_mandate",
                "grant_date": gd,
                "issued_shares": issued,
                "treasury_shares": treasury,
                "existing_scheme_shares_used": existing,
                "proposed_grant_shares": rng.randint(0, issued // 10),
                "is_service_provider_grant": is_sp,
                "is_refreshment": is_ref,
            }
            if is_sp:
                inp["service_provider_sublimit_shares"] = rng.randint(0, issued // 7)
                inp["service_provider_shares_used"] = rng.randint(0, existing)
            if is_ref:
                inp["last_mandate_date"] = rng.choice(["2019-05-01", "2020-02-29", "2022-01-01"])
                inp["pro_rata_issue_unchanged_pct"] = rng.choice([True, False])
                inp["has_controlling_shareholder"] = rng.choice([True, False])
        elif choice == 1:
            inp = {
                "mode": "individual_cap_12m",
                "grant_date": gd,
                "issued_shares": issued,
                "treasury_shares": treasury,
                "trailing_12m_shares_granted": rng.randint(0, issued // 60),
                "proposed_grant_shares": rng.randint(0, issued // 60),
            }
        elif choice == 2:
            role = rng.choice(GRANTEE_ROLES)
            inst = "share_option" if gd < "2023-01-01" else rng.choice(INSTRUMENT_TYPES)
            trail = rng.randint(0, issued // 400)
            inp = {
                "mode": "connected_grant_17_04",
                "grant_date": gd,
                "issued_shares": issued,
                "treasury_shares": treasury,
                "grantee_role": role,
                "instrument_type": inst,
                "trailing_12m_shares_granted": trail,
                "proposed_grant_shares": rng.randint(0, issued // 400),
            }
            if gd >= "2023-01-01" and role == "executive_or_ned_director_or_ceo" and inst == "share_award":
                inp["trailing_12m_share_awards_granted"] = rng.randint(0, trail)
            if gd < "2023-01-01" and role in ("ined", "substantial_shareholder"):
                inp["aggregate_12m_value_cents"] = rng.choice([0, 499_999_999, 500_000_000, 500_000_001, 900_000_000])
        else:
            cat = rng.choice(GRANTEE_CATEGORIES)
            is_dir = rng.choice([True, False])
            months = rng.choice([0, 6, 11, 12, 24])
            exc = rng.choice(VESTING_EXCEPTIONS)
            doc_permits = rng.choice([True, False])
            inp = {
                "mode": "vesting_period",
                "grant_date": gd,
                "issued_shares": issued,
                "treasury_shares": treasury,
                "instrument_type": rng.choice(INSTRUMENT_TYPES),
                "grantee_category": cat,
                "is_director_or_senior_management": is_dir,
                "vesting_months": months,
                "vesting_exception": exc,
                "scheme_document_permits_exception": doc_permits,
            }
            if gd >= "2023-01-01" and months < 12 and cat == "employee_participant" and exc != "none" and doc_permits and is_dir:
                inp["remuneration_committee_view_disclosed"] = rng.choice([True, False])
        _assert_parity(lean_bin, inp)


def test_lean_cli_rejects_leading_zeros_and_whitespace(lean_bin: Path) -> None:
    bad_invocations = [
        ["hkex-ch17-share-schemes", "individual_cap_12m", "2025-05-01 ", "1000", "0", "0", "1"],
        ["hkex-ch17-share-schemes", "individual_cap_12m", " 2025-05-01", "1000", "0", "0", "1"],
        ["hkex-ch17-share-schemes", "individual_cap_12m", "2025-05-01", "01000", "0", "0", "1"],
        ["hkex-ch17-share-schemes", "individual_cap_12m", "2025-05-01", "1000", "00", "0", "1"],
        ["hkex-ch17-share-schemes", "individual_cap_12m", "2024-06-10", "1000", "10", "0", "1"],
        # service_provider_shares_used > existing_scheme_shares_used
        ["hkex-ch17-share-schemes", "scheme_mandate", "2025-05-01", "1000", "0", "10", "1", "true", "50", "11", "false", "2023-01-01", "false", "false"],
        # malformed last_mandate_date rejected even when is_refreshment=false
        ["hkex-ch17-share-schemes", "scheme_mandate", "2025-05-01", "1000", "0", "10", "1", "false", "0", "0", "false", "not-a-date", "false", "false"],
        # trailing_12m_share_awards_granted > trailing_12m_shares_granted for post-2023 director/CEO share_award
        ["hkex-ch17-share-schemes", "connected_grant_17_04", "2025-05-01", "1000000", "0", "executive_or_ned_director_or_ceo", "share_award", "500", "501", "100", "0"],
    ]
    for args in bad_invocations:
        proc = subprocess.run([str(lean_bin), *args], check=False, text=True, capture_output=True, timeout=10)
        assert proc.returncode != 0, f"Expected Lean CLI error for {args!r}"
