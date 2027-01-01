"""Unit, boundary-sweep, monotonicity, and HTTP 422 tests for Cap. 571AL/AN/AO OTC Derivatives."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap571_otc_derivatives_reporting_clearing.json"
TOOL_NAME = "hk_cap571_otc_derivatives_eval"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL_NAME, payload)


def test_all_vectors_pass_and_carry_fact_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    assert len(doc["vectors"]) >= 31
    for vec in doc["vectors"]:
        assert vec["source_type"] == "clean_room_synthetic"
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap571_otc_derivatives_reporting_clearing.json"
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) == 13


def test_reporting_threshold_boundary_sweep() -> None:
    thresh = 3_000_000_000
    for notional, exp_exc, exp_exempt in (
        (thresh - 1, False, True),
        (thresh, False, True),
        (thresh + 1, True, False),
    ):
        res = _run(
            {
                "mode": "reporting_exemption",
                "governing_date": "2026-04-15",
                "product_class": "credit",
                "aggregate_outstanding_notional_usd_cents": notional,
                "ever_exceeded_threshold": False,
                "ever_previously_reported": False,
                "conducted_in_hk_non_exempt": False,
            }
        )
        assert res["product_class"] == "credit"
        assert res["reporting_threshold_exceeded"] is exp_exc
        assert res["exempt_person_eligible"] is exp_exempt
        assert res["grace_period_months"] == (0 if exp_exempt else 3)
        assert res["reporting_deadline_ok"] is None
        assert res["clearing_deadline_ok"] is None
        assert res["tr_fee_regime_active"] is None

    r_hk_disq = _run(
        {
            "mode": "reporting_exemption",
            "governing_date": "2026-04-15",
            "product_class": "fx",
            "aggregate_outstanding_notional_usd_cents": 500_000_000,
            "ever_exceeded_threshold": False,
            "ever_previously_reported": False,
            "conducted_in_hk_non_exempt": True,
            "starting_date": "2026-01-15",
        }
    )
    assert r_hk_disq["exemption_permanently_lost"] is True
    assert r_hk_disq["exempt_person_eligible"] is False
    assert r_hk_disq["grace_period_months"] == 3
    assert r_hk_disq["grace_period_deadline"] == "2026-04-15"


def test_clearing_threshold_and_exit_boundary_sweeps() -> None:
    clr_thresh = 2_000_000_000_000
    for avg_pos, exp_reached in (
        (clr_thresh - 1, False),
        (clr_thresh, True),
        (clr_thresh + 1, True),
    ):
        res = _run(
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": avg_pos,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 1,
            }
        )
        assert res["clearing_threshold_reached"] is exp_reached

    exit_thresh = 1_400_000_000_000
    for avg_pos, months, stayed, notice, exp_exited in (
        (exit_thresh - 1, 11, True, True, False),
        (exit_thresh - 1, 12, True, True, True),
        (exit_thresh - 1, 12, False, True, False),
        (exit_thresh - 1, 12, True, False, False),
        (exit_thresh, 12, True, True, False),
        (exit_thresh + 1, 12, True, True, False),
    ):
        res = _run(
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-12-01",
                "calc_period_window": "sep_nov",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": avg_pos,
                "clearing_already_triggered": True,
                "consecutive_months_below_exit_threshold": months,
                "position_stayed_below_exit_since_period": stayed,
                "exit_notice_submitted": notice,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 1,
            }
        )
        assert res["exited_clearing"] is exp_exited

    # prescribed_day - 1 vs prescribed_day gate for newly triggered calc period
    for gov_dt, exp_req, exp_ok in (
        ("2027-12-31", False, True),
        ("2028-01-01", True, False),
    ):
        r_pd = _run(
            {
                "mode": "clearing_obligation",
                "governing_date": gov_dt,
                "calc_period_window": "march_may",
                "calc_period_year": 2027,
                "calc_period_avg_position_usd_cents": clr_thresh,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 2,
            }
        )
        assert r_pd["clearing_threshold_reached"] is True
        assert r_pd["clearing_required"] is exp_req
        assert r_pd["clearing_deadline_ok"] is exp_ok


def test_hktr_fee_monotonicity_and_exemptions() -> None:
    prev = -1
    for txns in (0, 1, 1000, 27777, 27778, 50000):
        r_cap = _run(
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2016-12-31",
                "month_end_outstanding_transactions": txns,
                "months_billed": 8,
            }
        )
        assert r_cap["payable_fee_hk_cents"] >= prev
        assert r_cap["payable_fee_hk_cents"] <= 150_000_000
        prev = r_cap["payable_fee_hk_cents"]

    prev_two = -1
    for txns in (0, 1000, 40000, 80000):
        r_two = _run(
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2017-06-30",
                "month_end_outstanding_transactions": txns,
                "months_billed": 12,
            }
        )
        assert r_two["payable_fee_hk_cents"] >= prev_two
        assert r_two["payable_fee_hk_cents"] <= 300_000_000
        prev_two = r_two["payable_fee_hk_cents"]

    r_ytd = _run(
        {
            "mode": "hktr_reporting_fee",
            "governing_date": "2017-06-30",
            "month_end_outstanding_transactions": 60_000,
            "months_billed": 1,
            "prior_ytd_fee_paid_hk_cents": 150_000_000,
        }
    )
    assert r_ytd["payable_fee_hk_cents"] == 0

    prev_m = -1
    for months in range(1, 13):
        r_mix = _run(
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2017-07-01",
                "month_end_outstanding_transactions": 40_000,
                "months_billed": months,
            }
        )
        assert r_mix["payable_fee_hk_cents"] >= prev_m
        prev_m = r_mix["payable_fee_hk_cents"]

    # Cap. 571AL Rule 3 Phase 1 vs Phase 2 threshold scope boundary
    for gov_dt, exp_scope in (
        ("2017-06-30", "per_product_class"),
        ("2017-07-01", "aggregate_all_product_classes"),
    ):
        r_scope = _run(
            {
                "mode": "reporting_exemption",
                "governing_date": gov_dt,
                "product_class": "interest_rate",
                "aggregate_outstanding_notional_usd_cents": 3_000_000_000,
                "ever_exceeded_threshold": False,
                "ever_previously_reported": False,
                "conducted_in_hk_non_exempt": False,
            }
        )
        assert r_scope["reporting_threshold_scope"] == exp_scope

    # Cap. 571AN Rule 9 notice + 5%/10% cap boundary sweep
    r_r9_no_notice = _run(
        {
            "mode": "clearing_obligation",
            "governing_date": "2026-06-15",
            "calc_period_window": "march_may",
            "calc_period_year": 2026,
            "calc_period_avg_position_usd_cents": 2_500_000_000_000,
            "clearing_already_triggered": True,
            "consecutive_months_below_exit_threshold": 0,
            "position_stayed_below_exit_since_period": False,
            "exit_notice_submitted": False,
            "clearing_exemption": "designated_jurisdiction_r9",
            "exemption_notice_filed": False,
            "clearing_business_days_elapsed": 5,
        }
    )
    assert r_r9_no_notice["exemption_applied"] is False
    assert r_r9_no_notice["clearing_required"] is True

    for s_bps, a_bps, exp_ok in (
        (500, 1000, True),
        (501, 1000, False),
        (500, 1001, False),
    ):
        r_r9 = _run(
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 2_500_000_000_000,
                "clearing_already_triggered": True,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "designated_jurisdiction_r9",
                "exemption_notice_filed": True,
                "r9_max_single_jurisdiction_share_bps": s_bps,
                "r9_aggregate_jurisdictions_share_bps": a_bps,
                "clearing_business_days_elapsed": 5,
            }
        )
        assert r_r9["exemption_applied"] is exp_ok
        assert r_r9["clearing_required"] is (not exp_ok)

    # Cap. 571AN Rule 10 multilateral compression boundary sweep
    for participants, indep_op, exp_ok in (
        (2, True, False),
        (3, False, False),
        (3, True, True),
    ):
        r_r10 = _run(
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 2_500_000_000_000,
                "clearing_already_triggered": True,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "portfolio_compression_r10",
                "exemption_notice_filed": False,
                "r10_compression_participants": participants,
                "r10_independent_operator": indep_op,
                "clearing_business_days_elapsed": 5,
            }
        )
        assert r_r10["exemption_applied"] is exp_ok
        assert r_r10["clearing_required"] is (not exp_ok)


@pytest.mark.parametrize(
    ("bad_payload", "expected_substrs"),
    [
        # Unknown key (additionalProperties: False)
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
                "unexpected_extra": 123,
            },
            ("Unsupported field",),
        ),
        # Cross-mode inactive field rejection (non-null)
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
                "product_class": "fx",
            },
            ("not allowed for mode",),
        ),
        # Cross-mode inactive field rejection (null)
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
                "product_class": None,
            },
            ("not allowed for mode",),
        ),
        # exit_check_max_position_usd_cents without clearing_already_triggered
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "exit_check_max_position_usd_cents": 1_000_000,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("clearing_already_triggered=true",),
        ),
        # exit_check_max_position_usd_cents explicit null rejected
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": True,
                "exit_check_max_position_usd_cents": None,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("exit_check_max_position_usd_cents",),
        ),
        # prior_ytd_fee_paid_hk_cents explicit null rejected
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2017-06-30",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
                "prior_ytd_fee_paid_hk_cents": None,
            },
            ("prior_ytd_fee_paid_hk_cents",),
        ),
        # prior_ytd_fee_paid_hk_cents > 0 rejected on uncapped window
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 10000,
                "months_billed": 1,
                "prior_ytd_fee_paid_hk_cents": 150000000,
            },
            ("prior_ytd_fee_paid_hk_cents",),
        ),
        # Missing active required field
        (
            {
                "mode": "reporting_exemption",
                "governing_date": "2026-01-01",
                "product_class": "fx",
            },
            ("missing required field",),
        ),
        # Whitespace-padded ISO date rejected
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": " 2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
            },
            ("whitespace",),
        ),
        # Invalid calendar date (Python 3.12 vs 3.14 wording)
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-02-29",
                "month_end_outstanding_transactions": 100,
                "months_billed": 1,
            },
            ("day is out of range", "range 1.."),
        ),
        # Rewrite bypass blocked: governing_date < report_date
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2025-09-28",
                "event_type": "new_transaction",
                "event_date": "2025-09-26",
                "report_date": "2025-09-30",
                "business_days_elapsed": 2,
                "has_uti": False,
                "has_upi": False,
                "has_cde": False,
                "is_iso20022_xml": False,
            },
            ("governing_date must be on or after report_date",),
        ),
        # Rewrite bypass blocked: governing_date < event_date
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2025-09-28",
                "event_type": "new_transaction",
                "event_date": "2025-10-01",
                "report_date": "2025-10-02",
                "business_days_elapsed": 1,
                "has_uti": False,
                "has_upi": False,
                "has_cde": False,
                "is_iso20022_xml": False,
            },
            ("governing_date must be on or after event_date",),
        ),
        # starting_date > governing_date blocked in reporting_exemption
        (
            {
                "mode": "reporting_exemption",
                "governing_date": "2026-01-01",
                "product_class": "fx",
                "aggregate_outstanding_notional_usd_cents": 3_000_000_001,
                "ever_exceeded_threshold": False,
                "ever_previously_reported": False,
                "conducted_in_hk_non_exempt": False,
                "starting_date": "2030-01-01",
            },
            ("starting_date must be on or before governing_date",),
        ),
        # Chronological reversal: report_date < event_date
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2026-01-10",
                "event_type": "new_transaction",
                "event_date": "2026-01-05",
                "report_date": "2026-01-04",
                "business_days_elapsed": 0,
                "has_uti": True,
                "has_upi": True,
                "has_cde": True,
                "is_iso20022_xml": True,
            },
            ("report_date",),
        ),
        # Weekend span contradiction: Sat 2026-01-10 to Mon 2026-01-12 has only 1 weekday
        (
            {
                "mode": "reporting_deadline",
                "governing_date": "2026-01-12",
                "event_type": "new_transaction",
                "event_date": "2026-01-10",
                "report_date": "2026-01-12",
                "business_days_elapsed": 2,
                "has_uti": True,
                "has_upi": True,
                "has_cde": True,
                "is_iso20022_xml": True,
            },
            ("cannot exceed weekdays elapsed",),
        ),
        # Pre-commencement Schedule 2 window (2016 march_may)
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2016-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2016,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("2016-09-01",),
        ),
        # calc_period_year=2100 rejected so prescribed_day stays <= 2100-07-01
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2100-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2100,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("calc_period_year",),
        ),
        # maturity_or_termination_date < calc_period_start_date
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
                "maturity_or_termination_date": "2020-01-01",
            },
            ("maturity_or_termination_date must be on or after calc_period_start_date",),
        ),
        # Exit fields supplied when clearing_already_triggered=False
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 12,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("clearing_already_triggered=true",),
        ),
        # exemption_notice_filed=True when clearing_exemption='none'
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-01",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": True,
                "clearing_business_days_elapsed": 0,
            },
            ("exempt_affiliate_r8",),
        ),
        # exemption_notice_filed=True when clearing_exemption='portfolio_compression_r10'
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "portfolio_compression_r10",
                "exemption_notice_filed": True,
                "r10_compression_participants": 3,
                "r10_independent_operator": True,
                "clearing_business_days_elapsed": 0,
            },
            ("designated_jurisdiction_r9",),
        ),
        # designated_jurisdiction_r9 with notice missing cap shares
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "designated_jurisdiction_r9",
                "exemption_notice_filed": True,
                "clearing_business_days_elapsed": 0,
            },
            ("r9_max_single_jurisdiction_share_bps",),
        ),
        # designated_jurisdiction_r9 with aggregate < single
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "designated_jurisdiction_r9",
                "exemption_notice_filed": True,
                "r9_max_single_jurisdiction_share_bps": 600,
                "r9_aggregate_jurisdictions_share_bps": 500,
                "clearing_business_days_elapsed": 0,
            },
            ("must be >=",),
        ),
        # Rule 9 share fields on non-Rule-9 exemption
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "r9_max_single_jurisdiction_share_bps": 100,
                "clearing_business_days_elapsed": 0,
            },
            ("Rule 9 share fields",),
        ),
        # portfolio_compression_r10 missing required r10_* fields
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "portfolio_compression_r10",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("r10_compression_participants",),
        ),
        # Rule 10 fields on non-Rule-10 exemption
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-06-15",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "r10_compression_participants": 3,
                "clearing_business_days_elapsed": 0,
            },
            ("Rule 10 compression fields",),
        ),
        # governing_date < calc_period_start_date rejected
        (
            {
                "mode": "clearing_obligation",
                "governing_date": "2026-02-28",
                "calc_period_window": "march_may",
                "calc_period_year": 2026,
                "calc_period_avg_position_usd_cents": 0,
                "clearing_already_triggered": False,
                "consecutive_months_below_exit_threshold": 0,
                "position_stayed_below_exit_since_period": False,
                "exit_notice_submitted": False,
                "clearing_exemption": "none",
                "exemption_notice_filed": False,
                "clearing_business_days_elapsed": 0,
            },
            ("governing_date must be on or after calc_period_start_date",),
        ),
        # Float rejected on integer field
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 10.5,
                "months_billed": 1,
            },
            ("month_end_outstanding_transactions",),
        ),
        # Months billed out of range
        (
            {
                "mode": "hktr_reporting_fee",
                "governing_date": "2026-01-01",
                "month_end_outstanding_transactions": 100,
                "months_billed": 13,
            },
            ("months_billed",),
        ),
    ],
)
def test_http_422_rejects_invalid_inputs(bad_payload: dict[str, Any], expected_substrs: tuple[str, ...]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422, got {resp.status_code}: {resp.text}"
        detail = resp.json()["detail"]
        assert any(s in detail for s in expected_substrs), (
            f"None of {expected_substrs!r} found in detail {detail!r}"
        )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
