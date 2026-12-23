"""Tier 2 boundary sweeps, treasury-share routing, and HTTP 422 tests for HKEX MB Ch. 14 (?packs=securities)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool


def test_hkex_ch14_securities_pack_discovery_and_exact_cross_multiplication_cliffs() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        # 1. Verify ?packs=securities exposes hk_hkex_ch14_notifiable_eval
        sec_resp = client.post("/mcp?packs=securities", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_hkex_ch14_notifiable_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_hkex_ch14_notifiable_eval" in manifest_sec["tools"]

        # 2. Exact +-1 cent boundary sweeps on Acquisition (denominator = 100,000,000 cents = HK$1M)
        den = 100_000_000
        acq_cliffs = [
            (4_999_999, "de_minimis_exempt", False),
            (5_000_000, "discloseable_transaction", False),
            (5_000_001, "discloseable_transaction", False),
            (24_999_999, "discloseable_transaction", False),
            (25_000_000, "major_transaction", True),
            (75_000_000, "major_transaction", True),  # 75% acquisition stays Major (NOT VSA!)
            (99_999_999, "major_transaction", True),
            (100_000_000, "very_substantial_acquisition", True),
        ]
        for num, expected_cls, expected_sh_vote in acq_cliffs:
            r = execute_tool(
                "hk_hkex_ch14_notifiable_eval",
                {
                    "transaction_type": "acquisition",
                    "transaction_date": "2026-10-15",
                    "subject_assets_cents": num,
                    "issuer_total_assets_cents": den,
                    "consideration_cents": 1_000,
                    "issuer_market_cap_5d_avg_cents": den,
                },
            )
            assert r["classification"] == expected_cls, f"num={num}: got {r['classification']}"
            assert r["shareholders_approval_required"] is expected_sh_vote

        # 3. Exact +-1 cent boundary sweeps on Disposal (75% triggers VSD!)
        disp_cliffs = [
            (4_999_999, "de_minimis_exempt"),
            (5_000_000, "discloseable_transaction"),
            (24_999_999, "discloseable_transaction"),
            (25_000_000, "major_transaction"),
            (74_999_999, "major_transaction"),
            (75_000_000, "very_substantial_disposal"),
            (100_000_000, "very_substantial_disposal"),
        ]
        for num, expected_cls in disp_cliffs:
            r = execute_tool(
                "hk_hkex_ch14_notifiable_eval",
                {
                    "transaction_type": "disposal",
                    "transaction_date": "2026-10-15",
                    "subject_assets_cents": num,
                    "issuer_total_assets_cents": den,
                    "consideration_cents": 1_000,
                    "issuer_market_cap_5d_avg_cents": den,
                },
            )
            assert r["classification"] == expected_cls

        # 4. Loss / negative profit & ordinary-course revenue exemption
        loss_res = execute_tool(
            "hk_hkex_ch14_notifiable_eval",
            {
                "transaction_type": "acquisition",
                "transaction_date": "2026-10-15",
                "subject_assets_cents": 6_000_000,
                "issuer_total_assets_cents": den,
                "consideration_cents": 6_000_000,
                "issuer_market_cap_5d_avg_cents": den,
                "subject_profits_cents": -500_000,
                "issuer_profits_cents": 20_000_000,
            },
        )
        assert loss_res["ratios"]["profits_ratio"]["applicable"] is False
        assert loss_res["exchange_consultation_or_alt_test_note"] is True
        assert loss_res["classification"] == "discloseable_transaction"

        ord_res = execute_tool(
            "hk_hkex_ch14_notifiable_eval",
            {
                "transaction_type": "acquisition",
                "transaction_date": "2026-10-15",
                "subject_assets_cents": 50_000_000,
                "issuer_total_assets_cents": den,
                "consideration_cents": 50_000_000,
                "issuer_market_cap_5d_avg_cents": den,
                "is_ordinary_course_revenue_nature": True,
            },
        )
        assert ord_res["classification"] == "exempt_ordinary_course_revenue"
        assert ord_res["is_notifiable"] is False

        # 5. HTTP 422 bad-input rejection (pre-2024-06-11 treasury shares, disposal with shares, zero denominator, single profit side)
        base = {
            "transaction_type": "acquisition",
            "transaction_date": "2026-10-15",
            "subject_assets_cents": 1_000_000,
            "issuer_total_assets_cents": 100_000_000,
            "consideration_cents": 1_000_000,
            "issuer_market_cap_5d_avg_cents": 100_000_000,
        }
        bad_payloads = [
            {**base, "issuer_total_assets_cents": 0},
            {**base, "issuer_market_cap_5d_avg_cents": 0},
            {
                **base,
                "transaction_date": "2024-06-10",
                "treasury_shares_transferred": 1000,
                "issuer_issued_shares_excl_treasury": 1_000_000,
            },
            {
                **base,
                "transaction_type": "disposal",
                "consideration_shares_issued": 1000,
                "issuer_issued_shares_excl_treasury": 1_000_000,
            },
            {**base, "consideration_shares_issued": 1000, "issuer_issued_shares_excl_treasury": 0},
            {**base, "subject_profits_cents": 500_000},
            {**base, "subject_assets_cents": 100.5},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_hkex_ch14_notifiable_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def _resolve_lean_bin():
    import os
    from pathlib import Path

    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand = Path(__file__).resolve().parent.parent.parent / ".lake" / "build" / "bin" / "hk-rules"
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


def test_hkex_ch14_python_vs_lean_differential_parity() -> None:
    import json
    import subprocess
    import pytest

    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "classification",
        "is_notifiable",
        "announcement_required",
        "circular_required",
        "shareholders_approval_required",
        "effective_consideration_cents",
        "fv_disparity_override_applied",
        "highest_applicable_ratio",
        "highest_ratio_bps_floor",
        "applicable_ratio_count",
        "exchange_consultation_or_alt_test_note",
        "ratios",
        "lean_theorems",
    )

    den = 100_000_000
    cases = [
        # (tx_type, i_ast, s_ast, cons, s_fv, s_rev, i_rev, p_mode, s_prof_py, i_prof_py, n_sh, t_sh, i_sh, flags_mask)
        ("acquisition", den, 0, 0, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("acquisition", den, 4_999_999, 3_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("acquisition", den, 4_999_999, 3_000_000, 0, 0, 0, 0, None, None, 1, 0, 100_000_000, 0),
        ("acquisition", den, 4_999_999, 3_000_000, 0, 0, 0, 0, None, None, 0, 2_000_000, 100_000_000, 0),
        ("acquisition", den, 5_000_000, 3_000_000, 0, 4_000_000, den, 2, 4_000_000, den, 0, 0, 0, 0),
        ("acquisition", 3, 1, 0, 0, 0, 0, 0, None, None, 0, 0, 0, 0),  # non-divisible 33.3333% (exact_divisible_bps=False)
        ("acquisition", den, 24_999_999, 24_999_999, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("acquisition", den, 24_999_999, 25_000_000, 0, 0, 0, 1, -500_000, den, 0, 0, 0, 0),
        ("acquisition", den, 49_999_999, 10_000_000, 0, 50_000_000, den, 0, None, None, 0, 0, 0, 0),
        ("acquisition", den, 74_999_999, 50_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 2),
        ("acquisition", den, 75_000_000, 50_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 2),
        ("acquisition", den, 20_000_000, 30_000_000, 25_000_000, 0, 0, 0, None, None, 0, 0, 0, 1),
        ("acquisition", den, 20_000_000, 30_000_000, 100_000_000, 0, 0, 0, None, None, 0, 0, 0, 1),
        ("acquisition", den, 99_999_999, 99_999_999, 0, 0, 0, 2, 120_000_000, den, 0, 0, 0, 4),
        ("acquisition", den, 10_000_000, 10_000_000, 0, 0, 0, 2, 100_000_000, den, 0, 0, 0, 0),
        ("acquisition", den, 100_000_000, 30_000_000, 0, 0, 0, 0, None, None, 5_000_000, 2_000_000, 100_000_000, 0),
        ("acquisition", den, 10_000_000, 10_000_000, 0, 0, 0, 0, None, None, 50_000_000, 50_000_000, 100_000_000, 0),
        ("acquisition", den, 80_000_000, 80_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 8),
        ("disposal", den, 4_999_999, 4_999_999, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 5_000_000, 4_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 24_999_999, 24_999_999, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 25_000_000, 10_000_000, 0, 5_000_000, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 74_999_999, 70_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 75_000_000, 70_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 100_000_000, 100_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 0),
        ("disposal", den, 90_000_000, 90_000_000, 0, 0, 0, 0, None, None, 0, 0, 0, 8),
    ]

    for tx_type, i_ast, s_ast, cons, s_fv, s_rev, i_rev, p_mode, s_prof_py, i_prof_py, n_sh, t_sh, i_sh, fmask in cases:
        py_args = {
            "transaction_type": tx_type,
            "transaction_date": "2026-10-15",
            "subject_assets_cents": s_ast,
            "issuer_total_assets_cents": i_ast,
            "consideration_cents": cons,
            "issuer_market_cap_5d_avg_cents": den,
            "subject_asset_fair_value_cents": s_fv,
            "has_significant_fv_disparity": bool(fmask & 1),
            "subject_revenue_cents": s_rev,
            "issuer_revenue_cents": i_rev,
            "revenue_not_applicable": bool(fmask & 2),
            "profits_ratio_disregarded_anomalous": bool(fmask & 4),
            "consideration_shares_issued": n_sh,
            "treasury_shares_transferred": t_sh,
            "issuer_issued_shares_excl_treasury": i_sh,
            "is_ordinary_course_revenue_nature": bool(fmask & 8),
        }
        if s_prof_py is not None and i_prof_py is not None:
            py_args["subject_profits_cents"] = s_prof_py
            py_args["issuer_profits_cents"] = i_prof_py

        py_res = execute_tool("hk_hkex_ch14_notifiable_eval", py_args)
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert len(py_res["lean_theorems"]) == 6

        s_prof_nat = max(0, s_prof_py) if s_prof_py is not None else 0
        i_prof_nat = max(0, i_prof_py) if i_prof_py is not None else 0
        proc = subprocess.run(
            [
                str(binary),
                "hkex-ch14",
                tx_type,
                "2026-10-15",
                str(s_ast),
                str(i_ast),
                str(cons),
                str(den),
                str(s_fv),
                str(s_rev),
                str(i_rev),
                str(p_mode),
                str(s_prof_nat),
                str(i_prof_nat),
                str(n_sh),
                str(t_sh),
                str(i_sh),
                str(fmask),
            ],
            check=True,
            text=True,
            capture_output=True,
            timeout=10,
        )
        ln_res = json.loads(proc.stdout)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for case {tx_type} s_ast={s_ast} fmask={fmask}"
