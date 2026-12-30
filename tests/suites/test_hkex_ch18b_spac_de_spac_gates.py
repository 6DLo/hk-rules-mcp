"""Tests for HKEX MB LR Chapter 18B SPAC fundraising, de-SPAC deadlines & PIPE gates (Issue #430)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_ch18b_spac_de_spac_gates import (
    MAX_BPS,
    MAX_EXTENSION_MONTHS,
    MAX_INVESTORS,
    MAX_MONEY_CENTS,
    MAX_PRICE_CENTS,
    MAX_SHARES,
    MAX_SOPH_INVESTORS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkex_ch18b_spac_de_spac_gates.json"
TOOL_NAME = "hk_hkex_ch18b_spac_eval"


def _base_ipo(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "spac_ipo",
        "evaluation_date": "2025-03-01",
        "ipo_gross_proceeds_cents": 100_000_000_000,
        "share_issue_price_cents": 1_000,
        "escrow_funded_cents": 100_000_000_000,
        "professional_investors_count": 75,
        "institutional_pi_count": 20,
        "institutional_pi_holding_bps": 7_500,
        "total_shares_at_listing": 100_000_000,
        "promoter_shares_issued": 20_000_000,
        "earn_out_shares_max": 10_000_000,
        "total_warrant_underlying_shares": 50_000_000,
        "promoter_warrant_issue_price_cents": 100,
    }
    payload.update(overrides)
    return payload


def _base_deadlines(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "de_spac_deadlines",
        "evaluation_date": "2025-06-15",
        "listing_date": "2022-06-15",
        "announcement_date": "2024-06-15",
        "completion_date": "2025-06-15",
    }
    payload.update(overrides)
    return payload


def _base_pipe(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "de_spac_pipe",
        "evaluation_date": "2025-06-01",
        "ipo_gross_proceeds_cents": 100_000_000_000,
        "target_fair_market_value_cents": 80_000_000_000,
        "target_negotiated_value_cents": 100_000_000_000,
        "independent_pipe_cents": 25_000_000_000,
        "sophisticated_pipe_cents": 12_500_000_000,
        "sophisticated_investors_count": 3,
    }
    payload.update(overrides)
    return payload


def test_all_vectors_match_python_evaluator() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert 12 <= len(vectors) <= 16
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key!r}: got {res[key]!r}, expected {expected!r}"


def test_spac_ipo_boundary_sweeps() -> None:
    # Proceeds cliff around HK$1B (100_000_000_000 cents)
    for val, ok in (
        (99_999_999_999, False),
        (100_000_000_000, True),
        (100_000_000_001, True),
    ):
        res = execute_tool(TOOL_NAME, _base_ipo(ipo_gross_proceeds_cents=val, escrow_funded_cents=val))
        assert res["meets_min_ipo_proceeds"] is ok
        assert res["mode_compliant"] is ok

    # Share price cliff around HK$10 (1000 cents)
    for px, ok in ((999, False), (1000, True), (1001, True)):
        res = execute_tool(TOOL_NAME, _base_ipo(share_issue_price_cents=px, promoter_warrant_issue_price_cents=200))
        assert res["meets_min_share_price"] is ok

    # Promoter warrant price cliff around 10% of HK$10 = 100 cents
    for pwp, ok in ((99, False), (100, True), (101, True)):
        res = execute_tool(TOOL_NAME, _base_ipo(promoter_warrant_issue_price_cents=pwp))
        assert res["meets_promoter_warrant_min_price_10pct"] is ok

    # Open market PI sweeps: 74/75/76, 19/20/21, 7499/7500/7501
    for pi, ok in ((74, False), (75, True), (76, True)):
        assert execute_tool(TOOL_NAME, _base_ipo(professional_investors_count=pi))["meets_open_market_pi"] is ok
    for inst, ok in ((19, False), (20, True), (21, True)):
        assert execute_tool(TOOL_NAME, _base_ipo(institutional_pi_count=inst))["meets_open_market_pi"] is ok
    for bps, ok in ((7499, False), (7500, True), (7501, True)):
        assert execute_tool(TOOL_NAME, _base_ipo(institutional_pi_holding_bps=bps))["meets_open_market_pi"] is ok

    # Promoter 20%, combined 30%, warrant 50% dilution caps
    for prom, ok in ((19_999_999, True), (20_000_000, True), (20_000_001, False)):
        assert execute_tool(TOOL_NAME, _base_ipo(promoter_shares_issued=prom))["within_promoter_share_cap_20pct"] is ok
    for earn, ok in ((9_999_999, True), (10_000_000, True), (10_000_001, False)):
        assert execute_tool(TOOL_NAME, _base_ipo(earn_out_shares_max=earn))["within_promoter_combined_cap_30pct"] is ok
    for warr, ok in ((49_999_999, True), (50_000_000, True), (50_000_001, False)):
        assert execute_tool(TOOL_NAME, _base_ipo(total_warrant_underlying_shares=warr))["within_warrant_dilution_cap_50pct"] is ok


def test_deadlines_boundary_sweeps_and_extension_gates() -> None:
    # Announcement cliff: 2024-06-14 / 2024-06-15 / 2024-06-16
    for ad, ok in (("2024-06-14", True), ("2024-06-15", True), ("2024-06-16", False)):
        res = execute_tool(TOOL_NAME, _base_deadlines(announcement_date=ad, completion_date=None))
        assert res["announcement_met"] is ok
        assert res["trading_suspension_triggered"] is (not ok)

    # Completion cliff: 2025-06-14 / 2025-06-15 / 2025-06-16
    for cd, ok in (("2025-06-14", True), ("2025-06-15", True), ("2025-06-16", False)):
        res = execute_tool(TOOL_NAME, _base_deadlines(evaluation_date=cd, completion_date=cd))
        assert res["completion_met"] is ok
        assert res["return_of_funds_required"] is (not ok)
        assert res["return_of_funds_within_months"] == (0 if ok else 1)

    # Extension requires BOTH approvals
    for sh_ok, ex_ok, eff_ext in ((False, False, 0), (True, False, 0), (False, True, 0), (True, True, 6)):
        res = execute_tool(
            TOOL_NAME,
            _base_deadlines(
                evaluation_date="2024-07-01",
                announcement_date=None,
                completion_date=None,
                announcement_extension_months=6,
                completion_extension_months=6,
                extension_shareholder_approved=sh_ok,
                extension_exchange_approved=ex_ok,
            ),
        )
        assert res["effective_announcement_extension_months"] == eff_ext
        assert res["effective_completion_extension_months"] == eff_ext
        assert res["extension_approved"] is (sh_ok and ex_ok)


def test_pipe_tier_and_temp_mod_boundary_sweeps() -> None:
    # Tier cutoffs: HK$2B, HK$5B, HK$7B
    cases = (
        (199_999_999_999, "lt_2b", 2500),
        (200_000_000_000, "2b_to_lt_5b", 1500),
        (499_999_999_999, "2b_to_lt_5b", 1500),
        (500_000_000_000, "5b_to_lt_7b", 1000),
        (699_999_999_999, "5b_to_lt_7b", 1000),
        (700_000_000_000, "gte_7b", 750),
    )
    for nv, slug, bps in cases:
        res = execute_tool(
            TOOL_NAME,
            _base_pipe(target_negotiated_value_cents=nv, independent_pipe_cents=100_000_000_000, sophisticated_pipe_cents=60_000_000_000),
        )
        assert res["negotiated_value_tier"] == slug
        assert res["required_pipe_bps"] == bps

    # Temp mod date boundaries: 2024-08-31 (off) / 2024-09-01 (on) / 2027-08-31 (on) / 2027-09-01 (off + step-down)
    for dt_s, active, cov_ok, tier in (
        ("2024-08-31", False, True, "tier3_lean4_proved"),
        ("2024-09-01", True, True, "tier3_lean4_proved"),
        ("2027-08-31", True, True, "tier3_lean4_proved"),
        ("2027-09-01", False, False, "tier1_official_vectors"),
    ):
        res = execute_tool(
            TOOL_NAME,
            _base_pipe(
                evaluation_date=dt_s,
                target_negotiated_value_cents=1_000_000_000_000,
                independent_pipe_cents=50_000_000_000,
                sophisticated_pipe_cents=25_000_000_000,
            ),
        )
        assert res["temp_mod_active"] is active
        assert res["schedule_coverage_complete"] is cov_ok
        assert res["verification_tier"] == tier

    # FMV 80% cliff
    for fmv, ok in ((79_999_999_999, False), (80_000_000_000, True), (80_000_000_001, True)):
        assert execute_tool(TOOL_NAME, _base_pipe(target_fair_market_value_cents=fmv))["meets_target_fmv_80pct"] is ok

    # Sophisticated investor count cliff: 2 / 3 / 4
    for sc, ok in ((2, False), (3, True), (4, True)):
        assert execute_tool(TOOL_NAME, _base_pipe(sophisticated_investors_count=sc))["meets_sophisticated_count_3"] is ok


def test_cross_field_chronological_and_mode_rejections() -> None:
    # Pre-2022-01-01 rejected
    with pytest.raises(ValueError, match="2022-01-01"):
        execute_tool(TOOL_NAME, _base_ipo(evaluation_date="2021-12-31"))
    # Whitespace in ISO date rejected
    with pytest.raises(ValueError, match="whitespace"):
        execute_tool(TOOL_NAME, _base_ipo(evaluation_date=" 2025-03-01"))
    # Cross-mode inactive key rejected
    with pytest.raises(ValueError, match="not permitted"):
        execute_tool(TOOL_NAME, _base_ipo(listing_date="2022-06-15"))
    with pytest.raises(ValueError, match="not permitted"):
        execute_tool(TOOL_NAME, _base_pipe(extension_exchange_approved=True))
    # Unknown extra key rejected
    with pytest.raises(ValueError, match="Unknown argument"):
        execute_tool(TOOL_NAME, _base_ipo(bogus_key=1))
    # Cross-field constraints
    with pytest.raises(ValueError, match="institutional_pi_count"):
        execute_tool(TOOL_NAME, _base_ipo(professional_investors_count=50, institutional_pi_count=51))
    with pytest.raises(ValueError, match="promoter_shares_issued"):
        execute_tool(TOOL_NAME, _base_ipo(total_shares_at_listing=100, promoter_shares_issued=101))
    with pytest.raises(ValueError, match="sophisticated_pipe_cents"):
        execute_tool(TOOL_NAME, _base_pipe(independent_pipe_cents=100, sophisticated_pipe_cents=101))
    # Chronological constraints
    with pytest.raises(ValueError, match="after evaluation_date"):
        execute_tool(TOOL_NAME, _base_deadlines(evaluation_date="2024-01-01", listing_date="2024-01-02"))
    with pytest.raises(ValueError, match="before listing_date"):
        execute_tool(TOOL_NAME, _base_deadlines(announcement_date="2022-06-14"))
    with pytest.raises(ValueError, match="requires announcement_date"):
        execute_tool(TOOL_NAME, _base_deadlines(announcement_date=None, completion_date="2024-06-15"))
    with pytest.raises(ValueError, match="before announcement_date"):
        execute_tool(TOOL_NAME, _base_deadlines(announcement_date="2024-06-15", completion_date="2024-06-14"))
    # Upper bounds
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_deadlines(announcement_extension_months=MAX_EXTENSION_MONTHS + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_ipo(institutional_pi_holding_bps=MAX_BPS + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_ipo(ipo_gross_proceeds_cents=MAX_MONEY_CENTS + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_ipo(share_issue_price_cents=MAX_PRICE_CENTS + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_ipo(total_shares_at_listing=MAX_SHARES + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_ipo(professional_investors_count=MAX_INVESTORS + 1))
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, _base_pipe(sophisticated_investors_count=MAX_SOPH_INVESTORS + 1))


def test_http_eval_422_and_200_unwrapped() -> None:
    client = TestClient(app)
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        r_ok = client.post(f"/v1/eval/{TOOL_NAME}", json=_base_pipe())
        assert r_ok.status_code == 200
        assert r_ok.json()["mode_compliant"] is True

        r_bad_date = client.post(f"/v1/eval/{TOOL_NAME}", json=_base_pipe(evaluation_date="2025-02-29"))
        assert r_bad_date.status_code == 422
        body = r_bad_date.text.lower()
        assert ("day is out of range" in body) or ("range 1.." in body)

        r_ws = client.post(f"/v1/eval/{TOOL_NAME}", json=_base_pipe(evaluation_date="2025-06-01 "))
        assert r_ws.status_code == 422

        r_cross = client.post(f"/v1/eval/{TOOL_NAME}", json=_base_ipo(target_negotiated_value_cents=100))
        assert r_cross.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
