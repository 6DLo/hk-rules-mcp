"""Unit, boundary-sweep, monotonicity, and HTTP 422 tests for Cap. 622 Part 5 Share Capital."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_part5_share_capital.json"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool("hk_share_capital_part5_eval", payload)


def test_all_vectors_pass_and_carry_fact_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    assert len(doc["vectors"]) >= 12
    for vec in doc["vectors"]:
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap622_part5_share_capital.json"
        assert len(res["lean_theorems"]) == 9


def test_sr_15day_and_unopposed_5_to_7_week_boundary_sweeps() -> None:
    solv = dt.date(2026, 3, 1)
    # SR deadline sweep: day 14, 15 pass; day 16 fails
    for offset, expected in ((14, True), (15, True), (16, False)):
        sr = solv + dt.timedelta(days=offset)
        comp = sr + dt.timedelta(days=40)
        res = _run(
            {
                "transaction_type": "capital_reduction",
                "solvency_statement_date": solv.isoformat(),
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": sr.isoformat(),
                "completion_date": comp.isoformat(),
            }
        )
        assert res["sr_within_15_days"] is expected

    # Completion window sweep for both capital_reduction and buyback_out_of_capital
    sr = dt.date(2026, 3, 10)
    for tx in ("capital_reduction", "buyback_out_of_capital"):
        for delta, expected_ok, expected_status in (
            (34, False, "too_early_within_5_week_objection"),
            (35, False, "too_early_within_5_week_objection"),
            (36, True, "ok"),
            (49, True, "ok"),
            (50, False, "too_late_past_7_week_deadline"),
        ):
            res = _run(
                {
                    "transaction_type": tx,
                    "solvency_statement_date": "2026-03-01",
                    "total_directors": 2,
                    "signed_directors": 2,
                    "resolution_date": sr.isoformat(),
                    "completion_date": (sr + dt.timedelta(days=delta)).isoformat(),
                }
            )
            assert res["completion_window_ok"] is expected_ok
            assert res["completion_window_status"] == expected_status
            assert res["all_gates_passed"] is expected_ok


def test_sr_registration_nsc17_nsc2_and_s225_boundary_sweeps() -> None:
    sr = dt.date(2026, 3, 10)
    # SR registration 15-day sweep
    for delta, expected in ((14, True), (15, True), (16, False)):
        res = _run(
            {
                "transaction_type": "capital_reduction",
                "solvency_statement_date": "2026-03-01",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": sr.isoformat(),
                "sr_registration_date": (sr + dt.timedelta(days=delta)).isoformat(),
                "completion_date": (sr + dt.timedelta(days=40)).isoformat(),
            }
        )
        assert res["sr_registration_ok"] is expected

    # NSC17 filing vs earliest notice date
    for nsc17_iso, expected in (("2026-03-14", True), ("2026-03-15", True), ("2026-03-16", False)):
        res = _run(
            {
                "transaction_type": "capital_reduction",
                "solvency_statement_date": "2026-03-01",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": sr.isoformat(),
                "earliest_notice_date": "2026-03-15",
                "nsc17_filing_date": nsc17_iso,
                "completion_date": (sr + dt.timedelta(days=40)).isoformat(),
            }
        )
        assert res["nsc17_filing_ok"] is expected

    # Opposed s. 225 capital reduction 15-day court order sweep
    order_dt = dt.date(2026, 6, 1)
    for delta, expected_ok, expected_st in (
        (-1, False, "too_early_before_court_order"),
        (0, True, "ok"),
        (15, True, "ok"),
        (16, False, "too_late_past_s225_15day_deadline"),
    ):
        res = _run(
            {
                "transaction_type": "capital_reduction",
                "solvency_statement_date": "2026-03-01",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": sr.isoformat(),
                "court_objection_filed": True,
                "court_order_date": order_dt.isoformat(),
                "completion_date": (order_dt + dt.timedelta(days=delta)).isoformat(),
            }
        )
        assert res["completion_window_ok"] is expected_ok
        assert res["completion_window_status"] == expected_st

    # Opposed buy-back out of capital defers to court order terms
    opp_bb = _run(
        {
            "transaction_type": "buyback_out_of_capital",
            "solvency_statement_date": "2026-03-01",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": sr.isoformat(),
            "court_objection_filed": True,
            "court_order_date": order_dt.isoformat(),
            "completion_date": "2026-06-10",
        }
    )
    assert opp_bb["completion_window_status"] == "opposed_subject_to_court_order_terms"
    assert opp_bb["completion_window_ok"] is False

    # Form NSC2 15-day sweep after share delivery
    del_dt = dt.date(2026, 4, 20)
    for delta, expected in ((14, True), (15, True), (16, False)):
        res = _run(
            {
                "transaction_type": "buyback_out_of_capital",
                "solvency_statement_date": "2026-03-01",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": sr.isoformat(),
                "completion_date": (sr + dt.timedelta(days=40)).isoformat(),
                "share_delivery_date": del_dt.isoformat(),
                "nsc2_filing_date": (del_dt + dt.timedelta(days=delta)).isoformat(),
            }
        )
        assert res["nsc2_filing_ok"] is expected


def test_s283_5pct_monotonicity_and_s283_notice_sweep() -> None:
    funds = 10_000_000_00
    exact_cap = 500_000_00
    for total, expected in ((exact_cap - 1, True), (exact_cap, True), (exact_cap + 1, False)):
        res = _run(
            {
                "transaction_type": "fa_s283_5pct",
                "solvency_statement_date": "2026-04-01",
                "board_resolution_date": "2026-04-01",
                "total_directors": 3,
                "directors_voting_in_favour": 2,
                "signed_directors": 2,
                "completion_date": "2026-04-05",
                "shareholders_funds_cents": funds,
                "new_assistance_cents": total,
            }
        )
        assert res["s283_5pct_cap_ok"] is expected

    # Split-tranche warning triggers when new <= 5% alone but new + prior > 5%
    split_res = _run(
        {
            "transaction_type": "fa_s283_5pct",
            "solvency_statement_date": "2026-04-01",
            "board_resolution_date": "2026-04-01",
            "total_directors": 3,
            "directors_voting_in_favour": 2,
            "signed_directors": 2,
            "completion_date": "2026-04-05",
            "shareholders_funds_cents": funds,
            "prior_unrepaid_s283_cents": 300_000_00,
            "new_assistance_cents": 200_000_01,
        }
    )
    assert split_res["s283_5pct_cap_ok"] is False
    assert "Split-tranche trap" in split_res["stale_weight_warning"]

    # s. 283(4) post-assistance member notice 15-day sweep
    comp_dt = dt.date(2026, 4, 5)
    for delta, expected in ((14, True), (15, True), (16, False)):
        res = _run(
            {
                "transaction_type": "fa_s283_5pct",
                "solvency_statement_date": "2026-04-01",
                "board_resolution_date": "2026-04-01",
                "total_directors": 2,
                "directors_voting_in_favour": 2,
                "signed_directors": 2,
                "completion_date": comp_dt.isoformat(),
                "shareholders_funds_cents": funds,
                "new_assistance_cents": 100_000_00,
                "member_notice_date": (comp_dt + dt.timedelta(days=delta)).isoformat(),
            }
        )
        assert res["s283_member_notice_ok"] is expected


def test_s285_28day_14day_nsc9_order_and_dual_standing_sweeps() -> None:
    res_dt = dt.date(2026, 2, 15)
    # 14-day prior info notice sweep
    for prior_days, expected in ((13, False), (14, True), (15, True)):
        res = _run(
            {
                "transaction_type": "fa_s285_ordinary",
                "solvency_statement_date": "2026-01-15",
                "board_resolution_date": "2026-01-15",
                "total_directors": 2,
                "signed_directors": 2,
                "member_notice_date": (res_dt - dt.timedelta(days=prior_days)).isoformat(),
                "resolution_date": res_dt.isoformat(),
                "completion_date": (res_dt + dt.timedelta(days=28)).isoformat(),
            }
        )
        assert res["s285_prior_info_notice_ok"] is expected

    # s. 286(1) standing sweep: limited_by_shares=True uses voting rights ONLY; False uses headcount ONLY
    for lim_shares, diss_v, diss_m, expected_standing in (
        (True, 49, 0, False),
        (True, 50, 0, True),
        (True, 20, 1, False),
        (False, 50, 0, False),
        (False, 20, 1, True),
    ):
        res = _run(
            {
                "transaction_type": "fa_s285_ordinary",
                "solvency_statement_date": "2026-01-15",
                "board_resolution_date": "2026-01-15",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": res_dt.isoformat(),
                "completion_date": (res_dt + dt.timedelta(days=28)).isoformat(),
                "limited_by_shares": lim_shares,
                "total_voting_rights": 1000,
                "dissenting_voting_rights": diss_v,
                "total_members": 20,
                "dissenting_members": diss_m,
            }
        )
        assert res["s286_minority_restraint_standing"] is expected_standing

    # Regression: resolution_date < solvency_statement_date must fail on FA Tracks 2 & 3
    for tx, extra in (
        ("fa_s284_unanimous", {"unanimous_written_approval": True}),
        ("fa_s285_ordinary", {}),
    ):
        bad_order = _run(
            {
                "transaction_type": tx,
                "solvency_statement_date": "2026-02-10",
                "board_resolution_date": "2026-02-10",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": "2026-02-05",
                "completion_date": "2026-03-10",
                **extra,
            }
        )
        assert bad_order["completion_window_status"] == "resolution_before_solvency_statement"
        assert bad_order["completion_window_ok"] is False
        assert bad_order["all_gates_passed"] is False

    # NSC9 7-day sweep & s. 289 15-day sweep
    srv_dt = dt.date(2026, 3, 1)
    ord_dt = dt.date(2026, 4, 1)
    for nsc9_d, expected_nsc9, ord_d, expected_ord in ((7, True, 15, True), (8, False, 16, False)):
        res = _run(
            {
                "transaction_type": "fa_s285_ordinary",
                "solvency_statement_date": "2026-01-15",
                "board_resolution_date": "2026-01-15",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": res_dt.isoformat(),
                "completion_date": (res_dt + dt.timedelta(days=28)).isoformat(),
                "court_application_served_date": srv_dt.isoformat(),
                "nsc9_filing_date": (srv_dt + dt.timedelta(days=nsc9_d)).isoformat(),
                "court_order_date": ord_dt.isoformat(),
                "court_order_filing_date": (ord_dt + dt.timedelta(days=ord_d)).isoformat(),
            }
        )
        assert res["s286_nsc9_filing_ok"] is expected_nsc9
        assert res["s289_court_order_filing_ok"] is expected_ord

    # 12-month expiry sweep (leap-day clamped)
    for comp_iso, expected in (("2025-02-28", True), ("2025-03-01", False)):
        res = _run(
            {
                "transaction_type": "fa_s284_unanimous",
                "solvency_statement_date": "2024-02-29",
                "board_resolution_date": "2024-02-29",
                "total_directors": 2,
                "signed_directors": 2,
                "resolution_date": "2024-03-10",
                "completion_date": comp_iso,
                "unanimous_written_approval": True,
            }
        )
        assert res["solvency_within_12m"] is expected
        assert res["completion_window_ok"] is expected


def test_http_422_rejects_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        base = {
            "transaction_type": "capital_reduction",
            "solvency_statement_date": "2026-03-01",
            "total_directors": 2,
            "signed_directors": 2,
            "resolution_date": "2026-03-10",
            "completion_date": "2026-04-20",
        }
        bad_payloads = [
            {**base, "unknown_key": 1},
            {**base, "total_directors": True},
            {**base, "total_directors": 2.5},
            {**base, "signed_directors": 3},
            {**base, "solvency_statement_date": "2014-03-02"},
            {**base, "solvency_statement_date": "2026/03/01"},
            {**base, "transaction_type": "invalid_tx"},
            {k: v for k, v in base.items() if k != "resolution_date"},
            {k: v for k, v in base.items() if k != "completion_date"},
            {
                "transaction_type": "fa_s283_5pct",
                "solvency_statement_date": "2026-03-01",
                "total_directors": 2,
                "signed_directors": 2,
                "completion_date": "2026-03-10",
                "shareholders_funds_cents": 1000000000,
                "new_assistance_cents": 10000000,
            },
            {**base, "transaction_type": "fa_s283_5pct", "board_resolution_date": "2026-03-01", "new_assistance_cents": 1.5},
            {**base, "transaction_type": "fa_s285_ordinary", "board_resolution_date": "2026-03-01", "total_voting_rights": 10, "dissenting_voting_rights": 11},
            {**base, "transaction_type": "fa_s285_ordinary", "board_resolution_date": "2026-03-01", "total_members": 5, "dissenting_members": 6},
            {**base, "court_order_date": None},
        ]
        for payload in bad_payloads:
            resp = client.post("/v1/eval/hk_share_capital_part5_eval", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
