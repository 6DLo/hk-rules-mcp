"""Unit, boundary-sweep, HTTP 422, and pin-integrity tests for Cap. 219 title root & deed formalities (#421)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402
from hk_rules_mcp.rules.cap219_conveyancing_title_root_15yr import (  # noqa: E402
    DISPOSITION_KINDS,
    LEAN_THEOREMS,
    MAX_LEASE_MONTHS,
    MAX_PREMIUM_CENTS,
    ROOT_DOC_TYPES,
)

TOOL = "hk_cap219_title_root_eval"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "contract_date": "2026-06-15",
        "government_lease_date": "1975-01-10",
        "root_doc_date": "2011-06-15",
        "root_doc_type": "assignment",
        "root_deals_with_whole_estate": True,
        "chain_unbroken": True,
        "contract_in_writing": True,
        "contract_signed_by_party_charged": True,
        "part_performance_or_court_sale": False,
        "disposition_kind": "assignment_legal_estate",
        "instrument_executed_by_deed": True,
        "lease_term_months": 0,
        "lease_in_possession": False,
        "lease_at_best_rent": False,
        "lease_premium_cents": 0,
        "execution_doc_date": "2011-06-15",
        "executed_by_corporation": True,
        "appears_duly_executed": True,
        "attested_by_potential_officers": True,
        "contrary_proof_exists": False,
    }
    payload.update(overrides)
    return payload


def test_cap219_vectors_and_pin_integrity() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap219_conveyancing_title_root_15yr.json").read_text(encoding="utf-8")
    )
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert set(res["lean_theorem_kinds"].values()) == {"general_property"}
        assert "stale_weight_warning" not in res
        assert "schedule_coverage_complete" not in res

    pin = json.loads(
        (REPO_ROOT / "facts" / "pins" / "cap219_conveyancing_title_root_15yr.json").read_text(encoding="utf-8")
    )
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap219"
    fact = json.loads((REPO_ROOT / "facts" / "cap219_conveyancing_title_root_15yr.json").read_text(encoding="utf-8"))
    assert "covered_until" not in fact
    assert "coverage_kind" not in fact


@pytest.mark.parametrize(
    ("contract_date", "expected_years", "expected_regime", "expected_cutoff"),
    [
        ("1984-11-01", 25, "cap219_s13_25yr", "1959-11-01"),
        ("1988-06-02", 25, "cap219_s13_25yr", "1963-06-02"),
        ("1988-06-03", 15, "cap219_s13_15yr", "1973-06-03"),
        ("2026-06-15", 15, "cap219_s13_15yr", "2011-06-15"),
        ("2024-02-29", 15, "cap219_s13_15yr", "2009-02-28"),
    ],
)
def test_cap219_s13_regime_cutoff_sweep(
    contract_date: str, expected_years: int, expected_regime: str, expected_cutoff: str
) -> None:
    res = execute_tool(
        TOOL,
        _base(
            contract_date=contract_date,
            government_lease_date="1950-01-01",
            root_doc_date="1955-01-01",
            execution_doc_date="1955-01-01",
        ),
    )
    assert res["s13_required_years"] == expected_years
    assert res["s13_regime"] == expected_regime
    assert res["s13_cutoff_date"] == expected_cutoff


@pytest.mark.parametrize(
    ("root_date", "expected_ok", "expected_days_short"),
    [
        ("2011-06-14", True, 0),
        ("2011-06-15", True, 0),
        ("2011-06-16", False, 1),
    ],
)
def test_cap219_s13_age_boundary_sweep(root_date: str, expected_ok: bool, expected_days_short: int) -> None:
    res = execute_tool(TOOL, _base(root_doc_date=root_date))
    assert res["root_meets_age_requirement"] is expected_ok
    assert res["days_short_of_s13_cutoff"] == expected_days_short
    assert res["s13_good_root_satisfied"] is expected_ok


@pytest.mark.parametrize("root_doc_type", ROOT_DOC_TYPES)
def test_cap219_root_doc_type_matrix(root_doc_type: str) -> None:
    root_date = "1975-01-10" if root_doc_type == "government_lease" else "2011-06-15"
    res = execute_tool(TOOL, _base(root_doc_type=root_doc_type, root_doc_date=root_date))
    expected = root_doc_type in ("government_lease", "assignment", "mortgage_by_assignment", "legal_charge")
    assert res["root_type_valid"] is expected
    assert res["s13_good_root_satisfied"] is expected


@pytest.mark.parametrize(
    ("term_months", "in_poss", "best_rent", "premium", "expected_exempt"),
    [
        (35, True, True, 0, True),
        (36, True, True, 0, True),
        (37, True, True, 0, False),
        (36, False, True, 0, False),
        (36, True, False, 0, False),
        (36, True, True, 1, False),
    ],
)
def test_cap219_s4_2d_lease_boundary_sweep(
    term_months: int, in_poss: bool, best_rent: bool, premium: int, expected_exempt: bool
) -> None:
    res = execute_tool(
        TOOL,
        _base(
            disposition_kind="lease",
            instrument_executed_by_deed=False,
            lease_term_months=term_months,
            lease_in_possession=in_poss,
            lease_at_best_rent=best_rent,
            lease_premium_cents=premium,
        ),
    )
    assert res["s4_2d_lease_exempt"] is expected_exempt
    assert res["s4_deed_required"] is (not expected_exempt)
    assert res["s4_formalities_satisfied"] is expected_exempt


@pytest.mark.parametrize("disp_kind", DISPOSITION_KINDS)
def test_cap219_s4_disposition_kind_matrix(disp_kind: str) -> None:
    res = execute_tool(
        TOOL,
        _base(
            disposition_kind=disp_kind,
            instrument_executed_by_deed=False,
            lease_term_months=36 if disp_kind == "lease" else 0,
            lease_in_possession=(disp_kind == "lease"),
            lease_at_best_rent=(disp_kind == "lease"),
            lease_premium_cents=0,
        ),
    )
    expected_exempt = disp_kind != "assignment_legal_estate"
    assert res["s4_deed_exempt"] is expected_exempt
    assert res["s4_formalities_satisfied"] is expected_exempt


def test_cap219_s23_s23a_boundaries() -> None:
    # Day before s. 23A commencement (2003-05-08): s. 23A not in force
    pre_23a = execute_tool(
        TOOL,
        _base(
            contract_date="2003-05-08",
            government_lease_date="1970-01-01",
            root_doc_date="1985-01-01",
            execution_doc_date="1985-01-01",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=True,
            contrary_proof_exists=False,
        ),
    )
    assert pre_23a["s23a_in_force"] is False
    assert pre_23a["s23a_2_conclusive_presumption"] is False
    assert pre_23a["s23a_1_rebuttable_presumption"] is False
    assert pre_23a["execution_presumed_valid"] is False

    # On 2003-05-09: s. 23A(2) applies conclusively to 1988-05-09 corporate deed even with contrary proof
    on_23a = execute_tool(
        TOOL,
        _base(
            contract_date="2003-05-09",
            government_lease_date="1970-01-01",
            root_doc_date="1985-01-01",
            execution_doc_date="1988-05-09",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=False,
            contrary_proof_exists=True,
        ),
    )
    assert on_23a["s23a_in_force"] is True
    assert on_23a["s23a_2_conclusive_presumption"] is True
    assert on_23a["execution_presumed_valid"] is True

    # 1 day short (1988-05-10) falls back to s. 23A(1) rebuttable presumption (fails on contrary proof)
    short_23a = execute_tool(
        TOOL,
        _base(
            contract_date="2003-05-09",
            government_lease_date="1970-01-01",
            root_doc_date="1985-01-01",
            execution_doc_date="1988-05-10",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=True,
            contrary_proof_exists=False,
        ),
    )
    assert short_23a["s23a_2_conclusive_presumption"] is False
    assert short_23a["s23a_1_rebuttable_presumption"] is True
    assert short_23a["execution_presumed_valid"] is True

    # Execution date on 2003-05-09 itself is NOT pre-amendment for s. 23A(1)
    no_pre_2003 = execute_tool(
        TOOL,
        _base(
            contract_date="2010-06-15",
            government_lease_date="1975-01-10",
            root_doc_date="1994-01-01",
            execution_doc_date="2003-05-09",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=True,
            contrary_proof_exists=False,
        ),
    )
    assert no_pre_2003["s23a_1_rebuttable_presumption"] is False
    assert no_pre_2003["execution_presumed_valid"] is False
    assert no_pre_2003["execution_presumption_basis"] == "no_statutory_presumption"


def test_cap219_s6_2_parol_short_lease_and_s23a_sale_only() -> None:
    oral_short = execute_tool(
        TOOL,
        _base(
            disposition_kind="lease",
            instrument_executed_by_deed=False,
            contract_in_writing=False,
            contract_signed_by_party_charged=False,
            part_performance_or_court_sale=False,
            lease_term_months=12,
            lease_in_possession=True,
            lease_at_best_rent=True,
            lease_premium_cents=0,
        ),
    )
    assert oral_short["s4_2d_lease_exempt"] is True
    assert oral_short["s3_enforceable"] is True
    assert oral_short["s3_basis"] == "s6_2_parol_short_lease"
    assert oral_short["overall_compliant"] is True

    lease_no_s23a = execute_tool(
        TOOL,
        _base(
            disposition_kind="lease",
            instrument_executed_by_deed=False,
            lease_term_months=12,
            lease_in_possession=True,
            lease_at_best_rent=True,
            lease_premium_cents=0,
            execution_doc_date="2011-06-15",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=False,
            contrary_proof_exists=True,
        ),
    )
    assert lease_no_s23a["s23a_2_conclusive_presumption"] is False
    assert lease_no_s23a["s23a_1_rebuttable_presumption"] is False
    assert lease_no_s23a["execution_presumed_valid"] is False
    assert lease_no_s23a["overall_compliant"] is False

    vesting_order = execute_tool(
        TOOL,
        _base(
            disposition_kind="vesting_order",
            instrument_executed_by_deed=False,
            contract_in_writing=False,
            contract_signed_by_party_charged=False,
            part_performance_or_court_sale=False,
            execution_doc_date="2011-06-15",
            executed_by_corporation=True,
            appears_duly_executed=False,
            attested_by_potential_officers=False,
            contrary_proof_exists=True,
        ),
    )
    assert vesting_order["s3_enforceable"] is True
    assert vesting_order["s3_basis"] == "s3_1_not_applicable_non_contract_disposition"
    assert vesting_order["s4_other_exempt"] is True
    assert vesting_order["s4_formalities_satisfied"] is True
    assert vesting_order["s23a_2_conclusive_presumption"] is False
    assert vesting_order["s23a_1_rebuttable_presumption"] is False
    assert vesting_order["execution_presumed_valid"] is False


def test_cap219_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        missing_field = _base()
        del missing_field["chain_unbroken"]
        bad_cases: list[tuple[dict[str, Any], str]] = [
            ({}, "Missing required"),
            (missing_field, "chain_unbroken"),
            (_base(unexpected_key=1), "Unknown argument"),
            (_base(contract_date="2026-06-15 "), "YYYY-MM-DD"),
            (_base(contract_date=" 2026-06-15"), "YYYY-MM-DD"),
            (_base(contract_date="2026-6-15"), "YYYY-MM-DD"),
            (_base(contract_date="2024-02-30"), "day"),
            (_base(contract_date="1984-10-31", government_lease_date="1970-01-01", root_doc_date="1970-01-01", execution_doc_date="1970-01-01"), "1984-11-01"),
            (_base(government_lease_date="2026-06-16"), "government_lease_date cannot be after contract_date"),
            (_base(government_lease_date="2012-01-01", root_doc_date="2011-06-15"), "root_doc_date cannot be before government_lease_date"),
            (_base(root_doc_date="2026-06-16"), "root_doc_date cannot be after contract_date"),
            (_base(execution_doc_date="2026-06-16"), "execution_doc_date cannot be after contract_date"),
            (_base(government_lease_date="2020-01-01", root_doc_date="2020-01-01", root_doc_type="government_lease", execution_doc_date="2019-12-31"), "execution_doc_date cannot be before government_lease_date"),
            (_base(root_doc_type="government_lease", root_doc_date="2011-06-15"), "root_doc_date must equal government_lease_date"),
            (_base(root_doc_type="invalid_root"), "root_doc_type"),
            (_base(disposition_kind="lease", lease_term_months=0), "lease_term_months must be >= 1"),
            (_base(disposition_kind="assignment_legal_estate", lease_term_months=12), "Lease-specific fields"),
            (_base(disposition_kind="assignment_legal_estate", lease_in_possession=True), "Lease-specific fields"),
            (_base(disposition_kind="assignment_legal_estate", lease_at_best_rent=True), "Lease-specific fields"),
            (_base(disposition_kind="assignment_legal_estate", lease_premium_cents=1), "Lease-specific fields"),
            (_base(lease_term_months=-1), "lease_term_months"),
            (_base(lease_term_months=MAX_LEASE_MONTHS + 1), "lease_term_months"),
            (_base(lease_premium_cents=MAX_PREMIUM_CENTS + 1), "lease_premium_cents"),
            (_base(lease_premium_cents=100.5), "lease_premium_cents"),
            (_base(chain_unbroken="true"), "chain_unbroken"),
            (_base(lease_premium_cents=None), "null"),
        ]
        for payload, substr in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
            assert substr in resp.json()["detail"], (payload, substr, resp.json())
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
