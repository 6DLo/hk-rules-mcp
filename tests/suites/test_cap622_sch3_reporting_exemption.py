"""Tier 2 boundary sweeps, pro-rata non-12m periods, 2-year transitions, and 422 tests for Cap. 622 Sch. 3 (?packs=accounting)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool


def test_cap622_sch3_accounting_pack_cliffs_prorata_and_transitions() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        # 1. Verify ?packs=accounting exposes hk_cap622_sch3_reporting_eval
        acc_resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert acc_resp.status_code == 200
        acc_names = {t["name"] for t in acc_resp.json()["result"]["tools"]}
        assert "hk_cap622_sch3_reporting_eval" in acc_names
        assert "hk_stamp_duty_eval" not in acc_names

        manifest_acc = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert "hk_cap622_sch3_reporting_eval" in manifest_acc["tools"]

        # 2. +-1 cent & +-1 employee cliffs on Small Private (when assets > HK$200M, both revenue AND employees must pass!)
        for rev_cents, emp, expected_ok in (
            (10_000_000_000, 100, True),
            (10_000_000_001, 100, False),
            (10_000_000_000, 101, False),
        ):
            r = execute_tool(
                "hk_cap622_sch3_reporting_eval",
                {
                    "entity_type": "private",
                    "annual_revenue_cents": rev_cents,
                    "total_assets_cents": 30_000_000_000,
                    "average_employees": emp,
                },
            )
            assert r["eligible"] is expected_ok

        # 3. +-1 bps voting cliff on s.360 Eligible Private (HK$200M)
        for bps, objected, expected_ok in (
            (7499, False, False),
            (7500, False, True),
            (10000, True, False),
        ):
            r = execute_tool(
                "hk_cap622_sch3_reporting_eval",
                {
                    "entity_type": "private",
                    "annual_revenue_cents": 20_000_000_000,
                    "total_assets_cents": 20_000_000_000,
                    "average_employees": 250,
                    "member_approval_voting_bps": bps,
                    "any_member_voted_against_or_objected": objected,
                },
            )
            assert r["eligible"] is expected_ok

        # 4. Schedule 3 s.2(1) non-12-month pro-rata revenue (6-month FY -> pro-rated Small Private cap is HK$50M = 5,000,000,000 cents,
        # while assets remain un-prorated at HK$100M)
        for six_month_rev, expected_ok in ((5_000_000_000, True), (5_000_000_001, False)):
            r = execute_tool(
                "hk_cap622_sch3_reporting_eval",
                {
                    "entity_type": "private",
                    "annual_revenue_cents": six_month_rev,
                    "total_assets_cents": 10_000_000_000,
                    "average_employees": 150,
                    "accounting_period_months": 6,
                },
            )
            assert r["revenue_prorated_to_12m"] is True
            assert r["eligible"] is expected_ok

        # 5. Two-consecutive-year entry & exit matrix (ss. 361-366) + cross-route regression checks
        transition_cases = [
            # (prior_route, prior_small, prior_elig, curr_rev, curr_ast, curr_emp, expected_ok, expected_state)
            ("none", False, False, 8_000_000_000, 8_000_000_000, 120, False, "blocked_pending_second_consecutive_qualifying_year"),
            ("none", True, False, 8_000_000_000, 8_000_000_000, 120, True, "entered_after_two_consecutive_passes"),
            ("small_private", True, False, 15_000_000_000, 15_000_000_000, 120, True, "retained_under_one_year_grace"),
            ("small_private", False, False, 15_000_000_000, 15_000_000_000, 120, False, "exited_after_two_consecutive_failures"),
            ("unanimous_s359_1_b", False, False, 8_000_000_000, 8_000_000_000, 50, False, "blocked_pending_second_consecutive_qualifying_year"),
            ("eligible_private", False, True, 8_000_000_000, 8_000_000_000, 50, False, "blocked_pending_second_consecutive_qualifying_year"),
            ("unanimous_s359_1_b", True, False, 15_000_000_000, 15_000_000_000, 120, False, "size_not_met"),
        ]
        for p_route, p_small, p_elig, cur_rev, cur_ast, cur_emp, exp_ok, exp_state in transition_cases:
            r = execute_tool(
                "hk_cap622_sch3_reporting_eval",
                {
                    "entity_type": "private",
                    "annual_revenue_cents": cur_rev,
                    "total_assets_cents": cur_ast,
                    "average_employees": cur_emp,
                    "is_first_financial_year": False,
                    "prior_year_qualification_route": p_route,
                    "prior_year_size_met_small": p_small,
                    "prior_year_size_met_eligible": p_elig,
                },
            )
            assert r["eligible"] is exp_ok
            assert r["two_year_transition_state"] == exp_state

        # 6. s.359(4) SFC-licensed / banking exclusion overrides even tiny size + 100% unanimous agreement
        reg_res = execute_tool(
            "hk_cap622_sch3_reporting_eval",
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 2,
                "unanimous_written_member_agreement": True,
                "is_ineligible_regulated_entity": True,
            },
        )
        assert reg_res["eligible"] is False
        assert "cap622_s359_4_excluded_regulated_entity" in reg_res["disqualification_reasons"]

        # 7. Strict HTTP 422 bad-input guards
        bad_payloads = [
            {"entity_type": "private", "annual_revenue_cents": 1_000_000},  # missing total_assets_cents & employees
            {"entity_type": "private", "annual_revenue_cents": 1_000_000, "total_assets_cents": 1_000_000},
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "accounting_period_months": 0,
            },
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "accounting_period_months": 19,
            },
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "member_approval_voting_bps": 10_001,
            },
            {"entity_type": "guarantee", "annual_revenue_cents": -1},
            {"entity_type": "guarantee", "annual_revenue_cents": 123.45},
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "is_group": True,
                "is_member_of_corporate_group": "false",
            },
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "is_first_financial_year": False,
                "prior_year_size_met_small": True,
                "prior_year_size_met_eligible": 123,
            },
            {
                "entity_type": "private",
                "annual_revenue_cents": 1_000_000,
                "total_assets_cents": 1_000_000,
                "average_employees": 5,
                "prior_year_qualification_route": "bogus",
            },
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_cap622_sch3_reporting_eval", json=bad)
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


def test_cap622_sch3_python_vs_lean_differential_parity() -> None:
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
        "eligible",
        "qualification_route",
        "member_approval_required",
        "revenue_prorated_to_12m",
        "small_2of3_criteria_passed",
        "eligible_2of3_criteria_passed",
        "two_year_transition_state",
        "lean_theorems",
    )

    private_probes = [
        # (prior_route, rev, ast, emp, months, vote_bps, flags_mask)
        ("none", 10_000_000_000, 30_000_000_000, 100, 12, 0, 1 << 5),
        ("none", 10_000_000_001, 30_000_000_000, 100, 12, 0, 1 << 5),
        ("none", 10_000_000_001, 10_000_000_000, 101, 12, 0, 1 << 5),
        ("none", 5_000_000_000, 10_000_000_000, 150, 6, 0, 1 << 5),
        ("none", 5_000_000_001, 10_000_000_000, 150, 6, 0, 1 << 5),
        ("none", 15_000_000_000, 10_000_000_000, 150, 18, 0, (1 << 5) | 1),
        ("none", 15_000_000_001, 10_000_000_000, 150, 18, 0, (1 << 5) | 1),
        ("none", 20_000_000_000, 20_000_000_000, 250, 12, 7499, 1 << 5),
        ("none", 20_000_000_000, 20_000_000_000, 250, 12, 7500, 1 << 5),
        ("none", 20_000_000_000, 20_000_000_000, 250, 12, 7500, (1 << 5) | 1),
        ("none", 20_000_000_000, 20_000_000_000, 250, 12, 9500, (1 << 5) | (1 << 3)),
        ("none", 20_000_000_000, 20_000_000_000, 250, 12, 10000, (1 << 5) | (1 << 3)),
        ("none", 50_000_000_000, 50_000_000_000, 300, 12, 0, (1 << 5) | (1 << 4)),
        ("none", 50_000_000_000, 50_000_000_000, 300, 12, 0, (1 << 5) | (1 << 4) | 1),
        ("none", 50_000_000_000, 50_000_000_000, 300, 12, 0, (1 << 5) | (1 << 4) | (1 << 1)),
        ("none", 8_000_000_000, 8_000_000_000, 120, 12, 0, 0),
        ("none", 8_000_000_000, 8_000_000_000, 120, 12, 0, 1 << 7),
        ("small_private", 8_000_000_000, 8_000_000_000, 120, 12, 0, 1 << 7),
        ("small_private", 15_000_000_000, 15_000_000_000, 120, 12, 0, 1 << 7),
        ("small_private", 15_000_000_000, 15_000_000_000, 120, 12, 0, 0),
        ("eligible_private", 15_000_000_000, 15_000_000_000, 120, 12, 8000, 1 << 8),
        ("unanimous_s359_1_b", 8_000_000_000, 8_000_000_000, 50, 12, 0, 0),
        ("eligible_private", 8_000_000_000, 8_000_000_000, 50, 12, 0, 1 << 8),
        ("unanimous_s359_1_b", 15_000_000_000, 15_000_000_000, 120, 12, 0, 1 << 7),
        ("none", 1_000_000, 1_000_000, 2, 12, 10000, (1 << 5) | (1 << 2) | (1 << 4)),
    ]

    for ent, probes in (
        ("private", private_probes),
        (
            "guarantee",
            [
                ("none", 2_500_000_000, 0, 0, 12, 0, 1 << 5),
                ("none", 2_500_000_001, 0, 0, 12, 0, 1 << 5),
                ("none", 1_250_000_000, 0, 0, 6, 0, (1 << 5) | 1),
                ("none", 1_250_000_001, 0, 0, 6, 0, (1 << 5) | 1),
                ("small_guarantee", 3_000_000_000, 0, 0, 12, 0, 1 << 7),
                ("small_guarantee", 3_000_000_000, 0, 0, 12, 0, 0),
                ("unanimous_s359_1_b", 2_000_000_000, 0, 0, 12, 0, 0),
                ("none", 1_000_000, 0, 0, 12, 0, (1 << 5) | (1 << 2)),
            ],
        ),
        (
            "public_or_other",
            [
                ("none", 1_000_000, 1_000_000, 1, 12, 10000, 1 << 5),
                ("none", 1_000_000, 1_000_000, 1, 6, 10000, (1 << 5) | (1 << 4)),
            ],
        ),
    ):
        for prior_route, rev, ast, emp, months, vote_bps, fmask in probes:
            py_args = {
                "entity_type": ent,
                "annual_revenue_cents": rev,
                "total_assets_cents": ast,
                "average_employees": emp,
                "accounting_period_months": months,
                "is_group": bool(fmask & 1),
                "is_member_of_corporate_group": bool(fmask & 2),
                "is_ineligible_regulated_entity": bool(fmask & 4),
                "member_approval_voting_bps": vote_bps,
                "any_member_voted_against_or_objected": bool(fmask & 8),
                "unanimous_written_member_agreement": bool(fmask & 16),
                "is_first_financial_year": bool(fmask & 32),
                "prior_year_qualification_route": prior_route,
                "prior_year_size_met_small": bool(fmask & 128),
                "prior_year_size_met_eligible": bool(fmask & 256),
            }
            py_res = execute_tool("hk_cap622_sch3_reporting_eval", py_args)
            assert py_res["verification_tier"] == "tier3_lean4_proved"
            assert len(py_res["lean_theorems"]) == 7

            proc = subprocess.run(
                [
                    str(binary),
                    "cap622-sch3",
                    ent,
                    prior_route,
                    str(rev),
                    str(ast),
                    str(emp),
                    str(months),
                    str(vote_bps),
                    str(fmask),
                ],
                check=True,
                text=True,
                capture_output=True,
                timeout=10,
            )
            ln_res = json.loads(proc.stdout)
            for k in parity_keys:
                assert py_res[k] == ln_res[k], f"Mismatch on {k} for ({ent}, prior={prior_route}, rev={rev}, fmask={fmask})"
