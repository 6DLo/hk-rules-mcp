"""Tier 2 boundary sweeps, exemptions, and HTTP 422 validation for Cap. 622 s.610 AGM."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap622_agm_due_date_cliff_sweeps() -> None:
    # Private standalone 9m cliff: ARP end 2025-12-31 -> due_dt 2026-09-30
    for prop_date, expected_on_time in (
        ("2026-09-29", True),
        ("2026-09-30", True),
        ("2026-10-01", False),
    ):
        res = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_agm",
                "company_category": "private",
                "accounting_reference_end_date": "2025-12-31",
                "proposed_agm_or_circulation_date": prop_date,
            },
        )
        assert res["agm_statutory_due_date"] == "2026-09-30"
        assert res["is_on_time"] is expected_on_time

    # Private subsidiary of public company 6m cliff: ARP end 2025-12-31 -> due_dt 2026-06-30
    for prop_date, expected_on_time in (
        ("2026-06-29", True),
        ("2026-06-30", True),
        ("2026-07-01", False),
    ):
        res = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_agm",
                "company_category": "private",
                "is_subsidiary_of_public_company": True,
                "accounting_reference_end_date": "2025-12-31",
                "proposed_agm_or_circulation_date": prop_date,
            },
        )
        assert res["prescribed_months"] == 6
        assert res["agm_statutory_due_date"] == "2026-06-30"
        assert res["is_on_time"] is expected_on_time


def test_cap622_agm_leap_clamping_and_first_arp_12m_boundary() -> None:
    # May 31 + 9 months in non-leap year 2026 -> 2026-02-28; in leap year 2028 -> 2028-02-29
    non_leap = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "guarantee",
            "accounting_reference_end_date": "2025-05-31",
            "proposed_agm_or_circulation_date": "2026-02-28",
        },
    )
    assert non_leap["agm_statutory_due_date"] == "2026-02-28"
    assert non_leap["coupled_nar1_return_date"] == "2026-02-28"
    assert non_leap["is_on_time"] is True

    leap = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "accounting_reference_end_date": "2027-05-31",
            "proposed_agm_or_circulation_date": "2028-02-29",
        },
    )
    assert leap["agm_statutory_due_date"] == "2028-02-29"

    # First ARP 12-month inclusive boundary (Cap. 622 s.368(1)/s.610(2)):
    # Inc 2025-01-01, ARP end 2025-12-31 (< first_anniv 2026-01-01): exact 12m -> standard 9m (2026-09-30)
    within_12m = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "is_first_accounting_period": True,
            "incorporation_date": "2025-01-01",
            "accounting_reference_end_date": "2025-12-31",
            "proposed_agm_or_circulation_date": "2026-09-30",
        },
    )
    assert within_12m["agm_statutory_due_date"] == "2026-09-30"
    assert "stale_weight_warning" not in within_12m

    # Inc 2025-01-01, ARP end 2026-01-01 (== first_anniv 2026-01-01, inclusive >12m): triggers s.610(2)
    # max(2026-01-01 + 9m = 2026-10-01, 2026-01-01 + 3m = 2026-04-01) -> 2026-10-01
    for prop_date, expected_on_time in (
        ("2026-09-30", True),
        ("2026-10-01", True),
        ("2026-10-02", False),
    ):
        at_12m_anniv = execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_agm",
                "company_category": "private",
                "is_first_accounting_period": True,
                "incorporation_date": "2025-01-01",
                "accounting_reference_end_date": "2026-01-01",
                "proposed_agm_or_circulation_date": prop_date,
            },
        )
        assert at_12m_anniv["agm_statutory_due_date"] == "2026-10-01"
        assert "stale_weight_warning" in at_12m_anniv
        assert at_12m_anniv["is_on_time"] is expected_on_time

    # s.610(2) where arp_end + 3m beats first_anniv + 6m (public company with 17.5m first ARP)
    pub_first = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "public",
            "is_first_accounting_period": True,
            "incorporation_date": "2025-01-01",
            "accounting_reference_end_date": "2026-05-31",
            "proposed_agm_or_circulation_date": "2026-08-31",
        },
    )
    # first_anniv (2026-01-01) + 6m = 2026-07-01 vs arp_end (2026-05-31) + 3m = 2026-08-31 -> max is 2026-08-31
    assert pub_first["agm_statutory_due_date"] == "2026-08-31"
    assert pub_first["is_on_time"] is True


def test_cap622_agm_exemptions_dormant_single_member_and_s613() -> None:
    # Single-member exemption (s.612(2)(a))
    single = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "is_single_member": True,
            "accounting_reference_end_date": "2025-12-31",
            "proposed_agm_or_circulation_date": "2026-09-15",
        },
    )
    assert single["agm_required"] is False
    assert single["agm_exemption_reason"] == "single_member_company_s612(2)(a)"
    assert single["is_on_time"] is True

    # Written dispensation resolution (s.612(2)(b) / s.613): AGM dispensed, circulation deadline still applies
    disp_ok = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "has_s613_dispensation_resolution": True,
            "accounting_reference_end_date": "2025-12-31",
            "proposed_agm_or_circulation_date": "2026-09-30",
        },
    )
    assert disp_ok["agm_required"] is False
    assert disp_ok["agm_exemption_reason"] == "written_dispensation_resolution_s612(2)(b)_s613"
    assert disp_ok["is_on_time"] is True

    disp_late = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "has_s613_dispensation_resolution": True,
            "accounting_reference_end_date": "2025-12-31",
            "proposed_agm_or_circulation_date": "2026-10-01",
        },
    )
    assert disp_late["agm_required"] is False
    assert disp_late["is_on_time"] is False

    # Dormant private company (s.611): exempt from AGM and s.429/s.431 financial statement laying
    dormant_priv = execute_tool(
        "hk_deadline_penalty_eval",
        {
            "regime": "cap622_agm",
            "company_category": "private",
            "is_dormant": True,
            "accounting_reference_end_date": "2025-12-31",
            "proposed_agm_or_circulation_date": "2027-01-15",
        },
    )
    assert dormant_priv["agm_required"] is False
    assert dormant_priv["agm_exemption_reason"] == "dormant_company_s611"
    assert dormant_priv["is_on_time"] is True

    # Dormant public company is invalid under Cap. 622 s.5
    with pytest.raises(ValueError, match="private companies"):
        execute_tool(
            "hk_deadline_penalty_eval",
            {
                "regime": "cap622_agm",
                "company_category": "public",
                "is_dormant": True,
                "accounting_reference_end_date": "2025-12-31",
                "proposed_agm_or_circulation_date": "2026-06-30",
            },
        )


def test_cap622_agm_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"regime": "cap622_agm", "accounting_reference_end_date": "2025-12-31"},
            {
                "regime": "cap622_agm",
                "is_first_accounting_period": True,
                "accounting_reference_end_date": "2026-03-31",
                "proposed_agm_or_circulation_date": "2026-10-15",
            },
            {
                "regime": "cap622_agm",
                "company_category": "public",
                "is_dormant": True,
                "accounting_reference_end_date": "2025-12-31",
                "proposed_agm_or_circulation_date": "2026-06-30",
            },
        ):
            resp = client.post("/v1/eval/hk_deadline_penalty_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
