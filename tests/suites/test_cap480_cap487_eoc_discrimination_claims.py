"""Tests for Cap. 480/487/527/602 EOC discrimination claims plugin."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap480_cap487_eoc_discrimination_claims import (
    CLAIM_BASES,
    EXEMPTIONS,
    FACT_FILE,
    LEAN_THEOREMS,
    ORDINANCES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_eoc_discrimination_claims_eval"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ordinance": "sdo_cap480",
        "claim_basis": "direct_discrimination",
        "assessment_date": "2026-01-15",
        "act_date": "2025-06-15",
        "employee_count": 25,
        "eoc_complaint_filed": False,
        "court_proceedings_filed": False,
        "acted_in_course_of_employment": True,
        "has_written_policy": True,
        "has_staff_training": True,
        "has_grievance_mechanism": True,
        "took_prompt_remedial_action": True,
    }
    payload.update(overrides)
    return payload


def test_vectors_match_python() -> None:
    doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap480_cap487_eoc_discrimination_claims.json").read_text(
            encoding="utf-8"
        )
    )
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert res["fact_provenance"][0]["file"] == FACT_FILE
        assert "stale_weight_warning" not in res
        assert "schedule_coverage_warning" not in res


@pytest.mark.parametrize(
    ("ordinance", "before", "on_date"),
    [
        ("sdo_cap480", "1996-12-19", "1996-12-20"),
        ("ddo_cap487", "1996-12-19", "1996-12-20"),
        ("fsdo_cap527", "1997-11-20", "1997-11-21"),
        ("rdo_cap602", "2009-07-09", "2009-07-10"),
    ],
)
def test_commencement_boundary_sweeps(ordinance: str, before: str, on_date: str) -> None:
    r_before = execute_tool(TOOL, _base(ordinance=ordinance, act_date=before, assessment_date="2026-01-01"))
    r_on = execute_tool(TOOL, _base(ordinance=ordinance, act_date=on_date, assessment_date="2026-01-01"))
    assert r_before["ordinance_in_force"] is False
    assert r_before["claim_basis_covered"] is False
    assert r_on["ordinance_in_force"] is True
    assert r_on["claim_basis_covered"] is True


def test_2020_and_2021_amendment_cutoffs() -> None:
    for ord_slug in ("sdo_cap480", "ddo_cap487", "rdo_cap602"):
        pre = execute_tool(
            TOOL,
            _base(
                ordinance=ord_slug,
                claim_basis="workplace_participant_harassment",
                act_date="2020-06-18",
                assessment_date="2021-01-01",
            ),
        )
        on = execute_tool(
            TOOL,
            _base(
                ordinance=ord_slug,
                claim_basis="workplace_participant_harassment",
                act_date="2020-06-19",
                assessment_date="2021-01-01",
            ),
        )
        assert pre["claim_basis_covered"] is False
        assert on["claim_basis_covered"] is True

    fsdo = execute_tool(
        TOOL,
        _base(
            ordinance="fsdo_cap527",
            claim_basis="workplace_participant_harassment",
            act_date="2022-01-01",
            assessment_date="2022-06-01",
        ),
    )
    assert fsdo["claim_basis_covered"] is False

    bf_pre = execute_tool(
        TOOL,
        _base(ordinance="sdo_cap480", claim_basis="breastfeeding", act_date="2021-06-18", assessment_date="2022-01-01"),
    )
    bf_on = execute_tool(
        TOOL,
        _base(ordinance="sdo_cap480", claim_basis="breastfeeding", act_date="2021-06-19", assessment_date="2022-01-01"),
    )
    bf_ddo = execute_tool(
        TOOL,
        _base(ordinance="ddo_cap487", claim_basis="breastfeeding", act_date="2022-01-01", assessment_date="2022-06-01"),
    )
    assert bf_pre["claim_basis_covered"] is False
    assert bf_on["claim_basis_covered"] is True
    assert bf_ddo["claim_basis_covered"] is False


def test_rdo_small_employer_headcount_and_date_sweep() -> None:
    r_pre = execute_tool(
        TOOL,
        _base(
            ordinance="rdo_cap602",
            act_date="2009-07-09",
            assessment_date="2010-01-01",
            employee_count=5,
            exemption_claimed="rdo_small_employer_transitional",
        ),
    )
    assert r_pre["ordinance_in_force"] is False
    assert r_pre["rdo_small_employer_grace_active"] is False
    assert r_pre["exemption_valid"] is False

    r_goq_pre = execute_tool(
        TOOL,
        _base(
            ordinance="sdo_cap480",
            act_date="1996-12-19",
            assessment_date="1997-01-01",
            exemption_claimed="goq",
        ),
    )
    assert r_goq_pre["ordinance_in_force"] is False
    assert r_goq_pre["exemption_is_caller_asserted"] is True
    assert r_goq_pre["exemption_valid"] is False

    r5 = execute_tool(
        TOOL,
        _base(
            ordinance="rdo_cap602",
            act_date="2011-07-16",
            assessment_date="2011-10-01",
            employee_count=5,
            exemption_claimed="rdo_small_employer_transitional",
        ),
    )
    r6 = execute_tool(
        TOOL,
        _base(
            ordinance="rdo_cap602",
            act_date="2011-07-16",
            assessment_date="2011-10-01",
            employee_count=6,
            exemption_claimed="rdo_small_employer_transitional",
        ),
    )
    r_exp = execute_tool(
        TOOL,
        _base(
            ordinance="rdo_cap602",
            act_date="2011-07-17",
            assessment_date="2011-10-01",
            employee_count=5,
            exemption_claimed="rdo_small_employer_transitional",
        ),
    )
    assert r5["rdo_small_employer_grace_active"] is True
    assert r5["exemption_valid"] is True
    assert r6["rdo_small_employer_grace_active"] is False
    assert r6["exemption_valid"] is False
    assert r_exp["rdo_small_employer_grace_active"] is False
    assert r_exp["exemption_valid"] is False


def test_eoc_and_court_deadline_threshold_minus1_0_plus1() -> None:
    for assess, within, rem, overdue in [
        ("2026-06-14", True, 1, 0),
        ("2026-06-15", True, 0, 0),
        ("2026-06-16", False, 0, 1),
    ]:
        r = execute_tool(TOOL, _base(act_date="2025-06-15", assessment_date=assess))
        assert (r["eoc_within_12m_window"], r["eoc_days_remaining"], r["eoc_days_overdue"]) == (within, rem, overdue)

    for assess, within, rem, overdue in [
        ("2027-06-14", True, 1, 0),
        ("2027-06-15", True, 0, 0),
        ("2027-06-16", False, 0, 1),
    ]:
        r = execute_tool(TOOL, _base(act_date="2025-06-15", assessment_date=assess))
        assert (r["court_within_24m_adjusted_limit"], r["court_days_remaining"], r["court_days_overdue"]) == (
            within,
            rem,
            overdue,
        )


def test_exemption_matrix_never_excuses_harassment_victimisation_vilification() -> None:
    for ord_slug in ORDINANCES:
        for basis in ("harassment", "victimisation", "vilification", "workplace_participant_harassment"):
            for ex in EXEMPTIONS:
                r = execute_tool(
                    TOOL,
                    _base(
                        ordinance=ord_slug,
                        claim_basis=basis,
                        exemption_claimed=ex,
                        act_date="2025-01-01",
                        assessment_date="2025-06-01",
                    ),
                )
                assert r["exemption_valid"] is False, (ord_slug, basis, ex)


def test_vicarious_liability_all_16_step_combinations() -> None:
    for mask in range(16):
        flags = {
            "has_written_policy": bool(mask & 1),
            "has_staff_training": bool(mask & 2),
            "has_grievance_mechanism": bool(mask & 4),
            "took_prompt_remedial_action": bool(mask & 8),
        }
        r = execute_tool(TOOL, _base(**flags))
        assert r["reasonable_steps_met_count"] == bin(mask).count("1")
        assert r["reasonable_steps_defence_available"] is (mask == 15)
        assert r["employer_vicariously_liable"] is (mask != 15)


def test_all_four_ordinance_section_citations() -> None:
    expected = {
        "sdo_cap480": ("s. 46", "s. 84(4)(c)", "s. 86(1)", "s. 86(2A)", "s. 48"),
        "ddo_cap487": ("s. 48", "s. 80(4)(c)", "s. 82(1)", "s. 82(2A)", "s. 50"),
        "fsdo_cap527": ("s. 34", "s. 62(4)(c)", "s. 64(1)", "s. 64(3)", "s. 36"),
        "rdo_cap602": ("s. 47", "s. 78(4)(c)", "s. 80(1)", "s. 80(3)", "s. 49"),
    }
    for ord_slug, cites in expected.items():
        r = execute_tool(TOOL, _base(ordinance=ord_slug))
        got = (
            r["vicarious_liability_section"],
            r["eoc_complaint_section"],
            r["court_limitation_section"],
            r["eoc_disregard_section"],
            r["special_measures_section"],
        )
        assert got == cites, (ord_slug, got, cites)


def test_http_422_validation() -> None:
    bad_payloads: list[dict[str, Any]] = [
        _base(ordinance="unknown_cap"),
        _base(claim_basis="invalid_basis"),
        _base(assessment_date="2026-01-15 "),
        _base(act_date=" 2025-06-15"),
        _base(act_date="2026-01-16", assessment_date="2026-01-15"),
        _base(act_end_date="2025-06-14", act_date="2025-06-15"),
        _base(employee_count=-1),
        _base(employee_count=10_000_001),
        _base(employee_count="5"),
        _base(employee_count=5.0),
        _base(employee_count=True),
        _base(assessment_date="1899-12-31"),
        _base(assessment_date="2101-01-01"),
        _base(act_date="2025-06-15", act_end_date="2026-01-16", assessment_date="2026-01-15"),
        _base(eoc_complaint_filed=True),  # missing eoc_complaint_date
        _base(eoc_complaint_filed=False, eoc_complaint_date="2025-07-01"),
        _base(eoc_complaint_filed=False, eoc_disposed=True),
        _base(eoc_complaint_filed=False, eoc_disposal_date="2025-09-01"),
        _base(eoc_complaint_filed=True, eoc_complaint_date="2025-06-14"),  # before act_date
        _base(eoc_complaint_filed=True, eoc_complaint_date="2026-01-16"),  # after assessment_date
        _base(eoc_complaint_filed=True, eoc_complaint_date="2025-08-01", eoc_disposed=True),  # missing disposal date
        _base(
            eoc_complaint_filed=True,
            eoc_complaint_date="2025-08-01",
            eoc_disposed=True,
            eoc_disposal_date="2025-07-31",
        ),
        _base(
            eoc_complaint_filed=True,
            eoc_complaint_date="2025-08-01",
            eoc_disposed=True,
            eoc_disposal_date="2026-01-16",
        ),
        _base(
            eoc_complaint_filed=True,
            eoc_complaint_date="2025-08-01",
            eoc_disposed=False,
            eoc_disposal_date="2025-09-01",
        ),
        _base(court_proceedings_filed=True),  # missing court_filing_date
        _base(court_proceedings_filed=False, court_filing_date="2025-08-01"),
        _base(court_proceedings_filed=True, court_filing_date="2025-06-14"),
        _base(court_proceedings_filed=True, court_filing_date="2026-01-16"),
        _base(
            eoc_complaint_filed=True,
            eoc_complaint_date="2025-09-01",
            court_proceedings_filed=True,
            court_filing_date="2025-08-01",
        ),
        _base(unknown_field=1),
        _base(exemption_claimed=None),
        _base(act_end_date=None),
        _base(eoc_complaint_date=None),
        _base(eoc_disposed=None),
        _base(eoc_disposal_date=None),
        _base(court_filing_date=None),
        {k: v for k, v in _base().items() if k != "has_written_policy"},
        {k: v for k, v in _base().items() if k != "employee_count"},
        {k: v for k, v in _base().items() if k != "eoc_complaint_filed"},
    ]
    RATE_LIMITER.configure(limit_rpm=10_000)
    try:
        client = TestClient(app)
        assert client.post(f"/v1/eval/{TOOL}", json=_base()).status_code == 200
        for bad in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad)
            assert resp.status_code == 422, (bad, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
