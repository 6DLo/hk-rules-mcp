"""Boundary, HTTP 422, and Python-vs-Lean 4.36.0 differential parity tests for Cap. 112 anti-round-tripping (#49)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_fund_roundtrip_2026 import INVESTOR_CATEGORIES, eval_fund_roundtrip_2026

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        try:
            with p.open("rb") as fh:
                if fh.read(4) == b"\x7fELF":
                    return False
        except OSError:
            return False
    return True


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and _is_runnable_binary(Path(override)):
        return Path(override)
    if sys.platform == "win32":
        exe_cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_cand):
            return exe_cand
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(cand):
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


def test_cap112_roundtrip_20pct_vs_30pct_boundaries_and_natural_person_overlays() -> None:
    # HK natural person operating a HK bullion business IS subject to specific 20% bullion overlay,
    # while remaining exempt on loan and equity sleeves
    nat_bullion = execute_tool(
        "hk_fund_roundtrip_eval",
        {
            "investor_category": "hk_natural_person",
            "beneficial_interest_bps": 2000,
            "is_associate_or_controller": False,
            "carries_on_hk_bullion_trading_biz": True,
            "fund_loan_profit_cents": 500_000_000,
            "fund_precious_metal_profit_cents": 500_000_000,
            "fund_other_sch16c_profit_cents": 500_000_000,
        },
    )
    assert nat_bullion["general_s20ax_triggered"] is False
    assert nat_bullion["specific_bullion_triggered"] is True
    assert nat_bullion["deemed_bullion_profit_cents"] == 100_000_000
    assert nat_bullion["deemed_loan_profit_cents"] == 0
    assert nat_bullion["deemed_other_profit_cents"] == 0


def test_cap112_roundtrip_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid = {
            "investor_category": "hk_resident_corp_or_trust",
            "beneficial_interest_bps": 2500,
            "is_associate_or_controller": False,
        }
        for bad_patch in (
            {"investor_category": "cayman_partnership"},
            {"beneficial_interest_bps": 10001},
            {"beneficial_interest_bps": -1},
            {"fund_loan_profit_cents": 12.5},
            {"is_associate_or_controller": None},
        ):
            resp = client.post("/v1/eval/hk_fund_roundtrip_eval", json={**valid, **bad_patch})
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap112_roundtrip_python_vs_lean_differential_parity() -> None:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "excluded_from_general_s20ax",
        "general_s20ax_triggered",
        "specific_loan_triggered",
        "specific_bullion_triggered",
        "deemed_loan_profit_cents",
        "deemed_bullion_profit_cents",
        "deemed_other_profit_cents",
        "total_deemed_assessable_cents",
        "investor_total_share_cents",
        "investor_exempt_share_cents",
        "lean_theorems",
    )

    for cat in INVESTOR_CATEGORIES:
        for bps in (0, 1, 500, 1999, 2000, 2999, 3000, 10000):
            for flags_mask in range(8):
                assoc = bool(flags_mask & 1)
                loan_biz = bool(flags_mask & 2)
                bul_biz = bool(flags_mask & 4)
                py_res = eval_fund_roundtrip_2026(
                    investor_category=cat,
                    beneficial_interest_bps=bps,
                    is_associate_or_controller=assoc,
                    carries_on_hk_fi_insurer_or_moneylender_biz=loan_biz,
                    carries_on_hk_bullion_trading_biz=bul_biz,
                    fund_loan_profit_cents=333_333_337,
                    fund_precious_metal_profit_cents=444_444_443,
                    fund_other_sch16c_profit_cents=555_555_559,
                )
                proc = subprocess.run(
                    [
                        str(binary),
                        "roundtrip2026",
                        cat,
                        str(bps),
                        str(flags_mask),
                        "333333337",
                        "444444443",
                        "555555559",
                    ],
                    check=True,
                    text=True,
                    capture_output=True,
                    timeout=10,
                )
                ln_res = json.loads(proc.stdout)
                for k in parity_keys:
                    assert py_res[k] == ln_res[k], f"Mismatch on {k} for ({cat}, {bps}, {flags_mask})"
