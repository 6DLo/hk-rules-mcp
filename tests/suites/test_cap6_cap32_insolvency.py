"""Unit, boundary-sweep, pack-discovery, and HTTP 422 validation tests for Cap. 6 & Cap. 32 insolvency (#188)."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

TOOL = "hk_insolvency_gates_eval"
VECTORS_PATH = Path(__file__).resolve().parents[2] / "vectors" / "suites" / "cap6_cap32_insolvency.json"


def test_cap6_cap32_official_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 8
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["fact_provenance"][0]["file"] == "facts/cap6_cap32_insolvency.json"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {v!r}"


def test_cap6_cap32_accounting_pack_discovery() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        acct_resp = client.post(
            "/mcp?packs=accounting",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert acct_resp.status_code == 200
        acct_names = {t["name"] for t in acct_resp.json()["result"]["tools"]}
        assert TOOL in acct_names

        funds_resp = client.post(
            "/mcp?packs=funds",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert funds_resp.status_code == 200
        funds_names = {t["name"] for t in funds_resp.json()["result"]["tools"]}
        assert TOOL not in funds_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert TOOL in manifest["tools"]
        assert manifest["active_statutory_cutoffs"]["cap6_s30ab_non_commencement_order"] == "2016-11-01"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_petition_demand_boundary_sweeps() -> None:
    base_corp = {
        "mode": "petition_demand",
        "petition_type": "corporate_winding_up",
        "debt_cents": 1_000_000,
        "debt_liquidated_and_unsecured": True,
        "bona_fide_disputed": False,
        "days_since_service": 21,
        "left_at_registered_office": True,
        "estimated_assets_cents": 20_000_000,
    }
    # HK$10,000 debt cliff
    for debt, ok in ((999_999, False), (1_000_000, True), (1_000_001, True)):
        r = execute_tool(TOOL, {**base_corp, "debt_cents": debt})
        assert r["debt_meets_minimum_floor"] is ok
        assert r["deemed_unable_to_pay"] is ok

    # 21-day compliance cliff
    for days, ok in ((20, False), (21, True), (22, True)):
        r = execute_tool(TOOL, {**base_corp, "days_since_service": days})
        assert r["statutory_demand_complies_21d"] is ok
        assert r["deemed_unable_to_pay"] is ok

    # HK$200,000 summary procedure ceiling cliff
    for assets, ok in ((19_999_999, True), (20_000_000, True), (20_000_001, False)):
        r = execute_tool(TOOL, {**base_corp, "estimated_assets_cents": assets})
        assert r["summary_procedure_eligible"] is ok

    # Dispute, unliquidated, and Form 1A service blockers
    r_disp = execute_tool(TOOL, {**base_corp, "bona_fide_disputed": True})
    assert r_disp["deemed_unable_to_pay"] is False
    assert "bona_fide_dispute" in r_disp["blocking_reasons"]

    r_unliq = execute_tool(TOOL, {**base_corp, "debt_liquidated_and_unsecured": False})
    assert r_unliq["deemed_unable_to_pay"] is False
    assert "debt_not_liquidated_or_secured" in r_unliq["blocking_reasons"]

    # Creditor bankruptcy petition (no left_at_registered_office key)
    base_cred = {k: v for k, v in base_corp.items() if k != "left_at_registered_office"} | {
        "petition_type": "creditor_bankruptcy",
    }
    assert execute_tool(TOOL, base_cred)["petition_gate_satisfied"] is True
    assert execute_tool(TOOL, base_cred)["oro_deposit_cents"] == 1_125_000
    assert execute_tool(TOOL, {**base_cred, "debt_cents": 999_999})["petition_gate_satisfied"] is False

    # Debtor self-petition has no HK$10k floor and HK$8,000 ORO deposit
    r_debtor = execute_tool(TOOL, {**base_cred, "petition_type": "debtor_bankruptcy", "debt_cents": 1, "days_since_service": 0})
    assert r_debtor["minimum_debt_floor_cents"] == 0
    assert r_debtor["petition_gate_satisfied"] is True
    assert r_debtor["oro_deposit_cents"] == 800_000
    assert r_debtor["total_upfront_cash_cents"] == 904_500


def test_discharge_boundary_sweeps_and_s30ab_cutoff() -> None:
    # 2016-10-31 vs 2016-11-01 cutoff
    pre = execute_tool(
        TOOL,
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2016-10-31",
            "is_repeat_bankrupt": False,
            "extension_years": 0,
            "non_commencement_order": False,
        },
    )
    assert pre["s30ab_applies"] is False
    assert pre["discharge_regime"] == "pre_2016_11_01_legacy"
    assert pre["projected_discharge_date"] == "2020-10-31"

    on = execute_tool(
        TOOL,
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2016-11-01",
            "is_repeat_bankrupt": False,
            "extension_years": 0,
            "non_commencement_order": False,
        },
    )
    assert on["s30ab_applies"] is True
    assert on["discharge_regime"] == "s30ab_nco_post_2016_11_01"

    # First-time 4y + ext <= 4 vs repeat 5y + ext <= 3
    for ext in range(5):
        r = execute_tool(
            TOOL,
            {
                "mode": "discharge",
                "bankruptcy_order_date": "2024-02-29",
                "is_repeat_bankrupt": False,
                "extension_years": ext,
                "non_commencement_order": False,
            },
        )
        assert r["total_relevant_period_years"] == 4 + ext <= 8
    for ext in range(4):
        r = execute_tool(
            TOOL,
            {
                "mode": "discharge",
                "bankruptcy_order_date": "2024-02-29",
                "is_repeat_bankrupt": True,
                "extension_years": ext,
                "non_commencement_order": False,
            },
        )
        assert r["total_relevant_period_years"] == 5 + ext <= 8

    # Non-leap Feb 29 clamping: 2024-02-29 + 5y = 2029-02-28
    r_clamp = execute_tool(
        TOOL,
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2024-02-29",
            "is_repeat_bankrupt": True,
            "extension_years": 0,
            "non_commencement_order": False,
        },
    )
    assert r_clamp["projected_discharge_date"] == "2029-02-28"

    # Compliance date lifts s. 30AB suspension
    r_comp = execute_tool(
        TOOL,
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2025-01-10",
            "is_repeat_bankrupt": False,
            "extension_years": 1,
            "non_commencement_order": True,
            "compliance_date": "2025-07-10",
        },
    )
    assert r_comp["clock_suspended"] is False
    assert r_comp["clock_start_date"] == "2025-07-10"
    assert r_comp["projected_discharge_date"] == "2030-07-10"


def test_clawback_window_boundary_sweeps() -> None:
    # Unrelated unfair preference: 6m
    for m, inside in ((5, True), (6, True), (7, False)):
        r = execute_tool(
            TOOL,
            {
                "mode": "clawback",
                "regime": "corporate_cap32",
                "transaction_type": "unfair_preference",
                "is_associate_or_connected": False,
                "months_before_commencement": m,
                "insolvent_at_or_by_transaction": True,
            },
        )
        assert r["lookback_window_months"] == 6
        assert r["within_lookback_window"] is inside
        assert r["clawback_potentially_actionable"] is inside
        assert r["desire_to_prefer_presumed"] is False

    # Associate unfair preference: 24m
    for m, inside in ((23, True), (24, True), (25, False)):
        r = execute_tool(
            TOOL,
            {
                "mode": "clawback",
                "regime": "personal_cap6",
                "transaction_type": "unfair_preference",
                "is_associate_or_connected": True,
                "months_before_commencement": m,
                "insolvent_at_or_by_transaction": True,
            },
        )
        assert r["lookback_window_months"] == 24
        assert r["within_lookback_window"] is inside
        assert r["desire_to_prefer_presumed"] is inside
        assert r["statutory_reference"] == "Cap. 6 ss. 50 & 51"

    # Transaction at undervalue: 60m
    for m, inside in ((59, True), (60, True), (61, False)):
        r = execute_tool(
            TOOL,
            {
                "mode": "clawback",
                "regime": "personal_cap6",
                "transaction_type": "transaction_at_undervalue",
                "is_associate_or_connected": False,
                "months_before_commencement": m,
                "insolvent_at_or_by_transaction": True,
            },
        )
        assert r["lookback_window_months"] == 60
        assert r["within_lookback_window"] is inside
        assert r["desire_to_prefer_presumed"] is False
        assert r["statutory_reference"] == "Cap. 6 ss. 49 & 51"

    # Solvent transaction is not actionable even within lookback window
    r_solv = execute_tool(
        TOOL,
        {
            "mode": "clawback",
            "regime": "corporate_cap32",
            "transaction_type": "transaction_at_undervalue",
            "is_associate_or_connected": True,
            "months_before_commencement": 12,
            "insolvent_at_or_by_transaction": False,
        },
    )
    assert r_solv["within_lookback_window"] is True
    assert r_solv["clawback_potentially_actionable"] is False


def test_subrogation_pwif_effective_date_cliffs() -> None:
    claims = {
        "mode": "s265_pwif_subrogation",
        "one_month_wages_cents": 6_000_000,
        "arrears_wages_within_4m_cents": 10_000_000,
        "wilon_owed_cents": 6_000_000,
        "severance_owed_cents": 39_000_000,
    }
    pre2022 = execute_tool(TOOL, {**claims, "termination_date": "2022-06-16"})
    on2022 = execute_tool(TOOL, {**claims, "termination_date": "2022-06-17"})
    pre2025 = execute_tool(TOOL, {**claims, "termination_date": "2025-03-20"})
    on2025 = execute_tool(TOOL, {**claims, "termination_date": "2025-03-21"})

    assert pre2022["pwif_schedule_regime"] == "pre_2022-06-17"
    assert pre2022["pwif_payout_cents"] == 3_600_000 + 2_250_000 + 22_000_000
    assert on2022["pwif_schedule_regime"] == "2022-06-17_to_2025-03-20"
    assert on2022["pwif_payout_cents"] == 8_000_000 + 4_500_000 + 24_500_000
    assert pre2025["pwif_payout_cents"] == on2022["pwif_payout_cents"]
    assert on2025["pwif_schedule_regime"] == "2025-03-21_current"
    assert on2025["pwif_payout_cents"] == 8_000_000 + 4_500_000 + 29_500_000

    for res in (pre2022, on2022, pre2025, on2025):
        assert res["pref_subrogated_cents"] == 1_800_000
        assert res["pref_subrogated_cents"] + res["ordinary_subrogated_cents"] == res["pwif_payout_cents"]
        assert res["pwif_payout_cents"] + res["employee_residual_pref_cents"] + res["employee_residual_ordinary_cents"] == res["total_owed_cents"]

    # Below-s265 claim keeps employee residual zero and stays strictly inside s265 caps
    small = execute_tool(
        TOOL,
        {
            "mode": "s265_pwif_subrogation",
            "termination_date": "2026-06-01",
            "one_month_wages_cents": 500_000,
            "arrears_wages_within_4m_cents": 500_000,
            "wilon_owed_cents": 150_000,
            "severance_owed_cents": 799_999,
        },
    )
    assert small["pref_subrogated_cents"] == small["pwif_payout_cents"] == 1_449_999
    assert small["ordinary_subrogated_cents"] == 0
    assert small["employee_residual_pref_cents"] == 0
    assert small["employee_residual_ordinary_cents"] == 0


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"mode": "unknown"},
        {
            "mode": "petition_demand",
            "petition_type": "creditor_bankruptcy",
            "debt_cents": 1000000.5,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 21,
            "estimated_assets_cents": 0,
        },
        {
            "mode": "petition_demand",
            "petition_type": "creditor_bankruptcy",
            "debt_cents": True,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 21,
            "estimated_assets_cents": 0,
        },
        {
            "mode": "petition_demand",
            "petition_type": "creditor_bankruptcy",
            "debt_cents": 1_000_000,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 21,
            "left_at_registered_office": True,
            "estimated_assets_cents": 0,
        },
        {
            "mode": "petition_demand",
            "petition_type": "corporate_winding_up",
            "debt_cents": 1_000_000,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 21,
            "estimated_assets_cents": 0,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2016-10-31",
            "is_repeat_bankrupt": False,
            "extension_years": 0,
            "non_commencement_order": True,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2025-01-01",
            "is_repeat_bankrupt": True,
            "extension_years": 4,
            "non_commencement_order": False,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2025-01-01",
            "is_repeat_bankrupt": False,
            "extension_years": 5,
            "non_commencement_order": False,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2025-05-01",
            "is_repeat_bankrupt": False,
            "extension_years": 0,
            "non_commencement_order": True,
            "compliance_date": "2025-04-30",
        },
        {
            "mode": "clawback",
            "regime": "corporate_cap32",
            "transaction_type": "unfair_preference",
            "is_associate_or_connected": False,
            "months_before_commencement": 6,
            "insolvent_at_or_by_transaction": True,
            "extra_field": 1,
        },
        {
            "mode": "s265_pwif_subrogation",
            "termination_date": "2025-03-21",
            "one_month_wages_cents": -1,
            "arrears_wages_within_4m_cents": 0,
            "wilon_owed_cents": 0,
            "severance_owed_cents": 0,
        },
    ],
)
def test_http_422_bad_inputs(bad_payload: dict) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
