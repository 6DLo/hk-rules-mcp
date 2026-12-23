"""Boundary sweeps, monotonicity, coverage-guard, and HTTP 422 tests for hk_sme_grant_bud_eval (#204)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "hkpc_bud_grant_sunset_gates.json"


def _load_vectors() -> list[dict[str, Any]]:
    return json.loads(VECTOR_FILE.read_text(encoding="utf-8"))["vectors"]


@pytest.mark.parametrize("vec", _load_vectors(), ids=lambda v: v["id"])
def test_hkpc_bud_official_vectors(vec: dict[str, Any]) -> None:
    res = execute_tool(vec["tool"], vec["input"])
    for key, expected in vec["expect"].items():
        assert res[key] == expected, f"{vec['id']} field {key}: got {res.get(key)!r}, expected {expected!r}"


def test_tvp_and_emf_date_cutoff_sweeps() -> None:
    # TVP: 2024-12-31 allowed, 2025-01-01 blocked
    r_pre = execute_tool("hk_sme_grant_bud_eval", {"programme": "tvp", "application_date": "2024-12-31", "eligible_spend_cents": 100000})
    r_post = execute_tool("hk_sme_grant_bud_eval", {"programme": "tvp", "application_date": "2025-01-01", "eligible_spend_cents": 100000})
    assert r_pre["sunset_blocked"] is False and r_pre["eligible"] is True
    assert r_pre["verification_tier"] == "tier1_official_vectors"
    assert r_pre["matching_ratio_label"] == "legacy_unmodeled_pre_closure"
    assert r_post["sunset_blocked"] is True and r_post["eligible"] is False
    assert r_post["verification_tier"] == "tier3_lean4_proved"
    assert r_post["matching_ratio_label"] == "closed"

    # EMF: activity completion 2026-06-30 allowed, 2026-07-01 blocked
    e_pre = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "emf_standalone", "application_date": "2026-07-01", "activity_completion_date": "2026-06-30", "eligible_spend_cents": 4000000},
    )
    e_post = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "emf_standalone", "application_date": "2026-07-01", "activity_completion_date": "2026-07-01", "eligible_spend_cents": 4000000},
    )
    assert e_pre["eligible"] is True and e_pre["sunset_blocked"] is False and e_pre["approved_grant_cents"] == 1000000
    assert e_post["eligible"] is False and e_post["sunset_blocked"] is True and e_post["approved_grant_cents"] == 0


    # EMF > HK$400k spend capped at HK$100k per application
    e_cap = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "emf_standalone", "application_date": "2026-07-05", "activity_completion_date": "2026-06-30", "eligible_spend_cents": 200000000},
    )
    assert e_cap["eligible"] is True and e_cap["raw_matched_grant_cents"] == 50000000 and e_cap["approved_grant_cents"] == 10000000
    assert e_cap["per_app_cap_cents"] == 10000000

    # EMF 60-day claim window boundary (2026-06-30 + 60d = 2026-08-29 allowed, 2026-08-30 expired)
    e_d60 = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "emf_standalone", "application_date": "2026-08-29", "activity_completion_date": "2026-06-30", "eligible_spend_cents": 4000000},
    )
    e_d61 = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "emf_standalone", "application_date": "2026-08-30", "activity_completion_date": "2026-06-30", "eligible_spend_cents": 4000000},
    )
    assert e_d60["eligible"] is True and e_d60["emf_claim_deadline_date"] == "2026-08-29"
    assert e_d61["eligible"] is False and "emf_claim_window_60d_expired" in e_d61["ineligibility_reasons"]


def test_matching_ratio_and_easy_bud_cap_cutoffs() -> None:
    # 2025-03-13 -> 1:1 (50%), 75% initial; 2025-03-14 -> 1:3 (25%), 20% initial
    m_pre = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2025-03-13", "eligible_spend_cents": 80000000})
    m_post = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2025-03-14", "eligible_spend_cents": 80000000})
    assert m_pre["matching_ratio_bps"] == 5000 and m_pre["initial_payment_pct"] == 75
    assert m_post["matching_ratio_bps"] == 2500 and m_post["initial_payment_pct"] == 20
    assert m_post["approved_grant_cents"] <= m_pre["approved_grant_cents"]

    # Easy BUD: 2026-06-14 -> HK$100k / 40 econ; 2026-06-15 -> HK$150k / 48 econ
    eb_pre = execute_tool("hk_sme_grant_bud_eval", {"programme": "easy_bud", "application_date": "2026-06-14", "eligible_spend_cents": 60000000})
    eb_post = execute_tool("hk_sme_grant_bud_eval", {"programme": "easy_bud", "application_date": "2026-06-15", "eligible_spend_cents": 60000000})
    assert eb_pre["per_app_cap_cents"] == 10000000 and eb_pre["eligible_economies_count"] == 40
    assert eb_post["per_app_cap_cents"] == 15000000 and eb_post["eligible_economies_count"] == 48
    assert eb_pre["initial_payment_pct"] == 0 and eb_post["initial_payment_pct"] == 0


def test_procurement_tier_cliffs_and_monotonicity() -> None:
    cliffs = [
        (0, "up_to_5k", 0, False),
        (499999, "up_to_5k", 0, False),
        (500000, "up_to_5k", 0, False),
        (500001, "over_5k_to_50k", 2, False),
        (4999999, "over_5k_to_50k", 2, False),
        (5000000, "over_5k_to_50k", 2, False),
        (5000001, "over_50k_to_300k", 3, False),
        (29999999, "over_50k_to_300k", 3, False),
        (30000000, "over_50k_to_300k", 3, False),
        (30000001, "over_300k_to_1_36m", 5, False),
        (135999999, "over_300k_to_1_36m", 5, False),
        (136000000, "over_300k_to_1_36m", 5, False),
        (136000001, "open_tender", 5, True),
    ]
    prev_q = 0
    for val, exp_tier, exp_q, exp_tender in cliffs:
        res = execute_tool(
            "hk_sme_grant_bud_eval",
            {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 100000, "procurement_item_value_cents": val},
        )
        assert res["procurement_tier"] == exp_tier
        assert res["required_quotations"] == exp_q
        assert res["open_tender_required"] is exp_tender
        assert res["required_quotations"] >= prev_q
        prev_q = res["required_quotations"]


def test_easy_bud_cooldown_month_end_clamping_and_next_day() -> None:
    # 2026-01-31 + 3 months clamped to 2026-04-30
    blocked = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "easy_bud", "application_date": "2026-04-29", "eligible_spend_cents": 1000000, "prior_easy_bud_submission_date": "2026-01-31"},
    )
    allowed = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "easy_bud", "application_date": "2026-04-30", "eligible_spend_cents": 1000000, "prior_easy_bud_submission_date": "2026-01-31"},
    )
    assert blocked["eligible"] is False and "easy_bud_3m_cooldown_active" in blocked["ineligibility_reasons"]
    assert allowed["eligible"] is True

    # Next-day commencement rule
    same_day = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "easy_bud", "application_date": "2026-08-10", "eligible_spend_cents": 1000000, "earliest_contract_or_deposit_date": "2026-08-10"},
    )
    next_day = execute_tool(
        "hk_sme_grant_bud_eval",
        {"programme": "easy_bud", "application_date": "2026-08-10", "eligible_spend_cents": 1000000, "earliest_contract_or_deposit_date": "2026-08-11"},
    )
    assert same_day["eligible"] is False and "easy_bud_commenced_before_next_day" in same_day["ineligibility_reasons"]
    assert next_day["eligible"] is True


def test_lifetime_project_limit_and_duration_cliffs() -> None:
    p69 = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "cumulative_bud_projects": 69})
    p70 = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "cumulative_bud_projects": 70})
    assert p69["eligible"] is True and p70["eligible"] is False

    d12 = execute_tool("hk_sme_grant_bud_eval", {"programme": "easy_bud", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "project_duration_months": 12})
    d13 = execute_tool("hk_sme_grant_bud_eval", {"programme": "easy_bud", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "project_duration_months": 13})
    assert d12["eligible"] is True and d13["eligible"] is False

    g24 = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "project_duration_months": 24})
    g25 = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 4000000, "project_duration_months": 25})
    assert g24["eligible"] is True and g25["eligible"] is False


def test_schedule_coverage_guard_past_2027_03_31() -> None:
    in_cov = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2027-03-31", "eligible_spend_cents": 4000000})
    past_cov = execute_tool("hk_sme_grant_bud_eval", {"programme": "bud_general", "application_date": "2027-04-01", "eligible_spend_cents": 4000000})
    assert in_cov["schedule_coverage_complete"] is True
    assert in_cov["verification_tier"] == "tier3_lean4_proved"
    assert past_cov["schedule_coverage_complete"] is False
    assert past_cov["schedule_covered_until"] == "2027-03-31"
    assert "schedule_coverage_warning" in past_cov
    assert past_cov["verification_tier"] == "tier1_official_vectors"


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"programme": "unknown", "application_date": "2026-08-01", "eligible_spend_cents": 1000},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": -1},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 100.5},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": True},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 100, "ip_spend_cents": 101},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 100, "extra_key": 1},
        {"programme": "bud_general", "application_date": "2026-13-01", "eligible_spend_cents": 100},
        {"programme": "bud_general", "application_date": "2026-08-01", "eligible_spend_cents": 100, "has_valid_br": "yes"},
        {"programme": "emf_standalone", "application_date": "2026-07-05", "eligible_spend_cents": 100, "emf_prior_cumulative_grant_cents": -1},
    ],
)
def test_http_422_validation(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post("/v1/eval/hk_sme_grant_bud_eval", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
