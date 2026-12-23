"""Tier 2 date-window boundary sweeps and HTTP 422 validation tests for Cap. 310 BR fees."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap310_all_four_windows_main_and_branch() -> None:
    cases = [
        ("2024-03-31", "main", 1, 215_000),
        ("2024-04-01", "main", 1, 220_000),
        ("2024-04-01", "main", 3, 587_000),
        ("2025-03-31", "main", 3, 587_000),
        ("2025-04-01", "main", 3, 602_000),
        ("2026-03-31", "main", 1, 220_000),
        ("2026-04-01", "main", 1, 235_000),
        ("2026-04-01", "main", 3, 617_000),
        ("2026-03-31", "branch", 1, 8_000),
        ("2026-04-01", "branch", 1, 23_000),
        ("2026-04-01", "branch", 3, 65_800),
    ]
    for d_iso, scope, yrs, expected_total in cases:
        res = execute_tool(
            "hk_business_reg_eval",
            {"certificate_scope": scope, "validity_years": yrs, "commencement_date": d_iso},
        )
        assert res["total_payable_cents"] == expected_total


def test_cap310_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"certificate_scope": "main", "validity_years": 2, "commencement_date": "2026-05-01"},
            {"certificate_scope": "main", "validity_years": True, "commencement_date": "2026-05-01"},
            {
                "certificate_scope": "main",
                "validity_years": 1,
                "application_mode": "simultaneous_cr_incorporation",
                "commencement_date": "2026-04-03",
            },
            {
                "certificate_scope": "main",
                "validity_years": 1,
                "application_mode": "simultaneous_cr_incorporation",
                "cr_submission_date": "2026-04-10",
                "commencement_date": "2026-04-03",
            },
        ):
            resp = client.post("/v1/eval/hk_business_reg_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
