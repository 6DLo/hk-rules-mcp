"""Unit, boundary-sweep, cross-field, monotonicity, and HTTP 422 tests for Cap. 32 Part IVA & Cap. 622 Part 9."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_directors_disqualification_books.json"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool("hk_cap622_directors_dq_books_eval", payload)


def test_all_vectors_pass_and_carry_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap622_directors_disqualification_books.json"
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) == 10


def test_s168e_and_all_grounds_threshold_sweeps() -> None:
    for tier, ceiling in (
        ("court_of_first_instance", 180),
        ("district_court", 120),
        ("magistrate", 60),
    ):
        for proposed, exp_ok, exp_exceeds in (
            (ceiling - 1, True, False),
            (ceiling, True, False),
            (ceiling + 1, False, True),
        ):
            res = _run(
                {
                    "mode": "disqualification_ceiling",
                    "governing_date": "2026-06-01",
                    "disqualification_ground": "s168e_indictable_offence",
                    "court_tier": tier,
                    "proposed_period_months": proposed,
                }
            )
            assert res["max_period_months"] == ceiling
            assert res["period_within_statutory_range"] is exp_ok
            assert res["period_exceeds_ceiling"] is exp_exceeds
            assert res["period_below_minimum"] is False

    for ground, min_m, max_m in (
        ("s168f_persistent_default", 0, 60),
        ("s168g_fraud_winding_up", 0, 180),
        ("s168h_unfit_insolvent", 12, 180),
        ("s168j_investigation", 0, 180),
        ("s168l_fraudulent_trading", 0, 180),
    ):
        for proposed in (max(0, min_m - 1), min_m, max_m, max_m + 1):
            res = _run(
                {
                    "mode": "disqualification_ceiling",
                    "governing_date": "2026-06-01",
                    "disqualification_ground": ground,
                    "proposed_period_months": proposed,
                }
            )
            assert res["min_period_months"] == min_m
            assert res["max_period_months"] == max_m
            assert res["period_within_statutory_range"] is (min_m <= proposed <= max_m)
            assert res["period_below_minimum"] is (proposed < min_m)
            assert res["period_exceeds_ceiling"] is (proposed > max_m)


def test_s168i_four_year_window_boundary_and_leap_year() -> None:
    # Cap. 32 s. 168I(2)(a): "4 years beginning ... with the day" (inclusive of start day).
    # 2021-06-01 -> expires at end of 2025-05-31.
    for app_dt, leave, exp_within, exp_proceed in (
        ("2025-05-30", False, True, True),
        ("2025-05-31", False, True, True),
        ("2025-06-01", False, False, False),
        ("2025-06-01", True, False, True),
        ("2025-06-02", False, False, False),
    ):
        res = _run(
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168h_unfit_insolvent",
                "winding_up_commencement_date": "2021-06-01",
                "application_date": app_dt,
                "court_leave_granted": leave,
            }
        )
        assert res["application_deadline_date"] == "2025-05-31"
        assert res["application_within_time"] is exp_within
        assert res["application_may_proceed"] is exp_proceed

    # Omitting application_date returns deadline only and keeps inactive booleans null
    # 2020-02-29 + 4y = 2024-02-29, minus 1 day (inclusive start) = 2024-02-28
    dl_only = _run(
        {
            "mode": "disqualification_ceiling",
            "governing_date": "2026-06-01",
            "disqualification_ground": "s168h_unfit_insolvent",
            "winding_up_commencement_date": "2020-02-29",
        }
    )
    assert dl_only["application_deadline_date"] == "2024-02-28"
    assert dl_only["application_within_time"] is None
    assert dl_only["court_leave_granted"] is None
    assert dl_only["application_may_proceed"] is None


def test_s168f_persistent_default_sweeps_and_leap_lookback() -> None:
    # Lookback boundary (inclusive of governing_date): 2024-02-29 minus 5y + 1d -> 2019-03-01
    res = _run(
        {
            "mode": "persistent_default_trigger",
            "governing_date": "2024-02-29",
            "default_dates": ["2019-02-28", "2019-03-01", "2022-01-01", "2024-02-29"],
        }
    )
    assert res["lookback_start_date"] == "2019-03-01"
    assert res["defaults_within_window"] == 3
    assert res["defaults_outside_window"] == 1
    assert res["persistent_default_triggered"] is True

    # Exact non-leap 5-year window ending with 2026-06-15 starts on 2021-06-16 (1,826 days incl. 2024-02-29)
    res_cliff = _run(
        {
            "mode": "persistent_default_trigger",
            "governing_date": "2026-06-15",
            "default_dates": ["2021-06-15", "2021-06-16", "2026-06-15"],
        }
    )
    assert res_cliff["lookback_start_date"] == "2021-06-16"
    assert res_cliff["defaults_within_window"] == 2
    assert res_cliff["defaults_outside_window"] == 1
    assert res_cliff["persistent_default_triggered"] is False

    # 2 vs 3 trigger cliff
    for n_dates, exp_triggered in ((0, False), (1, False), (2, False), (3, True), (4, True)):
        dates = [f"2024-0{i + 1}-01" for i in range(n_dates)]
        r = _run(
            {
                "mode": "persistent_default_trigger",
                "governing_date": "2026-06-01",
                "default_dates": dates,
            }
        )
        assert r["defaults_within_window"] == n_dates
        assert r["persistent_default_triggered"] is exp_triggered


def test_s168m_and_s168o_contravention_sweeps() -> None:
    ind = _run(
        {
            "mode": "dq_contravention_penalty",
            "governing_date": "2026-06-01",
            "prosecution_mode": "indictment",
            "acting_without_leave": True,
            "relevant_debts_cents": 1234567,
        }
    )
    summ = _run(
        {
            "mode": "dq_contravention_penalty",
            "governing_date": "2026-06-01",
            "prosecution_mode": "summary",
            "acting_without_leave": True,
            "relevant_debts_cents": 1234567,
        }
    )
    assert ind["max_fine_cents"] == 10000000
    assert ind["max_imprisonment_months"] == 24
    assert summ["max_fine_cents"] == 2500000
    assert summ["max_imprisonment_months"] == 6
    assert ind["max_fine_cents"] > summ["max_fine_cents"]
    assert ind["max_imprisonment_months"] > summ["max_imprisonment_months"]
    assert ind["personal_debt_liability_cents"] == 1234567
    assert summ["personal_debt_liability_cents"] == 1234567

    no_debt = _run(
        {
            "mode": "dq_contravention_penalty",
            "governing_date": "2026-06-01",
            "prosecution_mode": "indictment",
            "acting_without_leave": True,
        }
    )
    assert no_debt["relevant_debts_cents"] is None
    assert no_debt["personal_debt_liability_cents"] is None


def test_cap622_accounting_records_boundary_sweeps() -> None:
    # s. 374 overseas 6-month return cliff
    for months, exp_ok in ((5, True), (6, True), (7, False)):
        r = _run(
            {
                "mode": "accounting_records",
                "governing_date": "2026-06-01",
                "records_obligation": "s374_location_overseas",
                "months_between_hk_returns": months,
                "wilful_default": False,
            }
        )
        assert r["obligation_compliant"] is exp_ok
        assert r["offence_committed"] is (not exp_ok)
        assert r["max_fine_cents"] == (0 if exp_ok else 30000000)
        assert r["max_imprisonment_months"] == 0

    # s. 377 7-year retention cliff (normal & leap FY end)
    for fy_end, ret_end, earliest, disp_early, disp_ok in (
        ("2020-12-31", "2027-12-31", "2028-01-01", "2027-12-31", "2028-01-01"),
        ("2020-02-29", "2027-02-28", "2027-03-01", "2027-02-28", "2027-03-01"),
    ):
        r_early = _run(
            {
                "mode": "accounting_records",
                "governing_date": "2028-06-01",
                "records_obligation": "s377_preservation_7y",
                "fy_end_date": fy_end,
                "disposal_date": disp_early,
                "wilful_default": False,
            }
        )
        assert r_early["retention_end_date"] == ret_end
        assert r_early["earliest_lawful_disposal_date"] == earliest
        assert r_early["retention_shortfall_days"] == 1
        assert r_early["obligation_compliant"] is False
        assert r_early["statutory_defence_available"] is True
        assert r_early["max_fine_cents"] == 30000000
        assert r_early["max_imprisonment_months"] == 0

        r_ok = _run(
            {
                "mode": "accounting_records",
                "governing_date": "2028-06-01",
                "records_obligation": "s377_preservation_7y",
                "fy_end_date": fy_end,
                "disposal_date": disp_ok,
                "wilful_default": True,
            }
        )
        assert r_ok["retention_shortfall_days"] == 0
        assert r_ok["obligation_compliant"] is True
        assert r_ok["offence_committed"] is False
        assert r_ok["max_fine_cents"] == 0
        assert r_ok["max_imprisonment_months"] == 0

    # s. 377 deadline-only query leaves compliance null
    r_info = _run(
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s377_preservation_7y",
            "fy_end_date": "2025-03-31",
            "wilful_default": True,
        }
    )
    assert r_info["retention_end_date"] == "2032-03-31"
    assert r_info["earliest_lawful_disposal_date"] == "2032-04-01"
    assert r_info["obligation_compliant"] is None
    assert r_info["offence_committed"] is None
    assert r_info["statutory_max_fine_cents"] == 30000000
    assert r_info["statutory_max_imprisonment_months"] == 12

    # s. 373 wilful vs non-wilful with defence
    r_s373_w = _run(
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s373_keep_records",
            "records_kept_compliant": False,
            "wilful_default": True,
            "competent_person_defence": True,
        }
    )
    assert r_s373_w["statutory_defence_available"] is False
    assert r_s373_w["statutory_defence_applied"] is False
    assert r_s373_w["offence_committed"] is True
    assert r_s373_w["max_imprisonment_months"] == 12

    r_s373_nw = _run(
        {
            "mode": "accounting_records",
            "governing_date": "2026-06-01",
            "records_obligation": "s373_keep_records",
            "records_kept_compliant": False,
            "wilful_default": False,
            "competent_person_defence": True,
        }
    )
    assert r_s373_nw["statutory_defence_available"] is True
    assert r_s373_nw["statutory_defence_applied"] is True
    assert r_s373_nw["offence_committed"] is False
    assert r_s373_nw["max_fine_cents"] == 0


def test_http_422_validation_and_cross_mode_rejection() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    bad_cases: list[tuple[dict[str, Any], str]] = [
        # Pre-commencement cutoff
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2014-03-02",
                "disqualification_ground": "s168g_fraud_winding_up",
            },
            "precedes commencement",
        ),
        # Trailing newline in ISO date (Python '$' bypass regression test)
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01\n",
                "disqualification_ground": "s168g_fraud_winding_up",
            },
            "canonical YYYY-MM-DD",
        ),
        # Chronological violation: winding_up_commencement_date after governing_date
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168h_unfit_insolvent",
                "winding_up_commencement_date": "2026-06-02",
            },
            "cannot be after governing_date",
        ),
        # Chronological violation: application_date after governing_date
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168h_unfit_insolvent",
                "winding_up_commencement_date": "2024-06-01",
                "application_date": "2026-06-02",
            },
            "cannot be after governing_date",
        ),
        # Whitespace ISO date
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": " 2026-06-01",
                "disqualification_ground": "s168g_fraud_winding_up",
            },
            "canonical YYYY-MM-DD",
        ),
        # Unknown extra key
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168g_fraud_winding_up",
                "unexpected_key": 1,
            },
            "Unknown field",
        ),
        # Cross-mode inactive key
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168g_fraud_winding_up",
                "wilful_default": True,
            },
            "not allowed for mode",
        ),
        # court_tier rejected for non-s168e ground
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168g_fraud_winding_up",
                "court_tier": "magistrate",
            },
            "only valid for disqualification_ground='s168e_indictable_offence'",
        ),
        # Chronological violation: application_date before winding_up_commencement_date
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168h_unfit_insolvent",
                "winding_up_commencement_date": "2024-06-01",
                "application_date": "2024-05-31",
            },
            "cannot precede winding_up_commencement_date",
        ),
        # Future default date in s. 168F
        (
            {
                "mode": "persistent_default_trigger",
                "governing_date": "2026-06-01",
                "default_dates": ["2026-06-02"],
            },
            "cannot be after governing_date",
        ),
        # Too many default dates
        (
            {
                "mode": "persistent_default_trigger",
                "governing_date": "2026-06-01",
                "default_dates": ["2025-01-01"] * 51,
            },
            "cannot exceed 50",
        ),
        # Out-of-range integer
        (
            {
                "mode": "disqualification_ceiling",
                "governing_date": "2026-06-01",
                "disqualification_ground": "s168g_fraud_winding_up",
                "proposed_period_months": 361,
            },
            "between 0 and 360",
        ),
        # Chronological violation: disposal_date before fy_end_date
        (
            {
                "mode": "accounting_records",
                "governing_date": "2026-06-01",
                "records_obligation": "s377_preservation_7y",
                "fy_end_date": "2025-12-31",
                "disposal_date": "2025-12-30",
                "wilful_default": False,
            },
            "cannot precede fy_end_date",
        ),
        # Competent-person defence without disposal_date
        (
            {
                "mode": "accounting_records",
                "governing_date": "2026-06-01",
                "records_obligation": "s377_preservation_7y",
                "fy_end_date": "2025-12-31",
                "wilful_default": False,
                "competent_person_defence": True,
            },
            "requires disposal_date",
        ),
        # Negative integer
        (
            {
                "mode": "dq_contravention_penalty",
                "governing_date": "2026-06-01",
                "prosecution_mode": "summary",
                "acting_without_leave": True,
                "relevant_debts_cents": -1,
            },
            "out of range|non-negative|between",
        ),
    ]
    try:
        for payload, pat in bad_cases:
            resp = client.post("/v1/eval/hk_cap622_directors_dq_books_eval", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
            assert any(p.lower() in resp.text.lower() for p in pat.split("|")), (
                f"Expected error matching {pat!r} for {payload}, got {resp.text}"
            )

        # Invalid calendar date: accept both Python 3.12 ("day is out of range") and 3.14 ("range 1..")
        resp_cal = client.post(
            "/v1/eval/hk_cap622_directors_dq_books_eval",
            json={
                "mode": "disqualification_ceiling",
                "governing_date": "2025-02-29",
                "disqualification_ground": "s168g_fraud_winding_up",
            },
        )
        assert resp_cal.status_code == 422
        body_lower = resp_cal.text.lower()
        assert ("day is out of range" in body_lower) or ("range 1.." in body_lower)

        # Valid direct HTTP 200 smoke test
        ok_resp = client.post(
            "/v1/eval/hk_cap622_directors_dq_books_eval",
            json={
                "mode": "accounting_records",
                "governing_date": "2028-06-01",
                "records_obligation": "s377_preservation_7y",
                "fy_end_date": "2020-12-31",
                "disposal_date": "2028-01-01",
                "wilful_default": False,
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["obligation_compliant"] is True
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
