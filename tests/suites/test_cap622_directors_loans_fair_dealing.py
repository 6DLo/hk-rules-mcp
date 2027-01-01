"""Unit, boundary-sweep, clean-room, and HTTP 422 tests for Cap. 622 Part 11 fair dealing."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool, fact_pin_for
from hk_rules_mcp.rules import cap622_directors_loans_fair_dealing as mod

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_NAME = "hk_cap622_directors_loans_fair_dealing_eval"
FACT_PATH = REPO_ROOT / "facts" / "cap622_directors_loans_fair_dealing.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap622_directors_loans_fair_dealing.json"
VECTOR_PATH = REPO_ROOT / "vectors" / "suites" / "cap622_directors_loans_fair_dealing.json"
MODULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap622_directors_loans_fair_dealing.py"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL_NAME, payload)


def test_zero_floats_in_python_module() -> None:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal found: {node.value!r}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            raise AssertionError("float() cast found")


def test_fact_pin_and_zero_dead_keys() -> None:
    pin = fact_pin_for("facts/cap622_directors_loans_fair_dealing.json")
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap622"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert PIN_PATH.is_file()

    facts = json.loads(FACT_PATH.read_text(encoding="utf-8"))
    src = MODULE_PATH.read_text(encoding="utf-8")
    # Every leaf parameter key inside each section dict must be referenced in the Python evaluator.
    for section_key in (
        "cutoffs",
        "director_loan_de_minimis_s505",
        "home_loan_or_lease_s509_s510",
        "loss_of_office_s521_s525",
        "service_contract_s534_s535",
    ):
        assert f'"{section_key}"' in src, f"Missing section {section_key!r} in evaluator"
        for leaf_key in facts[section_key]:
            assert f'"{leaf_key}"' in src, f"Dead facts/ key: {section_key}.{leaf_key}"


def test_vectors_pass_and_are_clean_room() -> None:
    data = json.loads(VECTOR_PATH.read_text(encoding="utf-8"))
    vectors = data["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL_NAME
        res = _run(vec["input"])
        assert res["ok"] is True
        assert res["rule_id"] == mod.RULE_ID
        assert res["verification_tier"] == "tier3_lean4_proved"
        for key, expected_val in vec["expect"].items():
            assert res[key] == expected_val, f"{vec['id']}: {key} got {res[key]!r}, expected {expected_val!r}"


def test_s505_5pct_boundary_and_monotonicity_sweep() -> None:
    net_assets = 123_456_789
    cap = (net_assets * 500) // 10_000
    prev_within = True
    for amt in (cap - 1, cap, cap + 1, cap + 10_000):
        res = _run(
            {
                "mode": "director_loan_de_minimis_s505",
                "transaction_date": "2026-06-01",
                "company_type": "specified",
                "transaction_kind": "loan",
                "recipient_kind": "director",
                "transaction_amount_cents": amt,
                "has_relevant_financial_statements": True,
                "net_assets_cents": net_assets,
            }
        )
        assert res["max_exempt_cents"] == cap
        expected_within = amt <= cap
        assert res["within_exemption"] is expected_within
        assert res["compliant"] is expected_within
        assert res["criminal_offence"] is False
        assert res["civil_consequence"] == ("none" if expected_within else "voidable_s513")
        if not prev_within:
            assert not res["within_exemption"]
        prev_within = res["within_exemption"]


def test_s505_zero_net_assets_rejects_any_positive_loan() -> None:
    r0 = _run(
        {
            "mode": "director_loan_de_minimis_s505",
            "transaction_date": "2026-06-01",
            "company_type": "private",
            "transaction_kind": "loan",
            "recipient_kind": "director",
            "transaction_amount_cents": 0,
            "net_assets_cents": 0,
        }
    )
    assert r0["max_exempt_cents"] == 0
    assert r0["within_exemption"] is True
    r1 = _run(
        {
            "mode": "director_loan_de_minimis_s505",
            "transaction_date": "2026-06-01",
            "company_type": "private",
            "transaction_kind": "loan",
            "recipient_kind": "director",
            "transaction_amount_cents": 1,
            "net_assets_cents": 0,
        }
    )
    assert r1["within_exemption"] is False
    assert r1["compliant"] is False
    assert r1["civil_consequence"] == "voidable_s513"


def test_s509_effective_date_cutoff_and_boundary_sweeps() -> None:
    prop_val = 500_000_000
    cap_80 = (prop_val * 8000) // 10_000
    # Pre-2014-03-03 (legacy Cap. 32 s. 157HA): 80% property value cap enforced.
    for amt, exp_ok in ((cap_80 - 1, True), (cap_80, True), (cap_80 + 1, False)):
        res = _run(
            {
                "mode": "home_loan_or_lease_s509_s510",
                "transaction_date": "2014-03-02",
                "company_type": "specified",
                "exception_type": "home_loan_s509",
                "transaction_amount_cents": amt,
                "net_assets_cents": 20_000_000_000,
                "property_value_cents": prop_val,
            }
        )
        assert res["regime"] == "cap32_legacy"
        assert res["threshold_bps"] == 500
        assert res["property_value_cap_applies"] is True
        assert res["within_property_value_cap"] is exp_ok
        assert res["compliant"] is exp_ok
        assert res["criminal_offence"] is (not exp_ok)

    # On 2014-03-03 (Cap. 622 s. 509): 80% property value cap removed; 10% net assets cap applies.
    net_assets = 10_000_000_000
    cap_10 = (net_assets * 1000) // 10_000
    for amt, exp_ok in ((cap_10 - 1, True), (cap_10, True), (cap_10 + 1, False)):
        res = _run(
            {
                "mode": "home_loan_or_lease_s509_s510",
                "transaction_date": "2014-03-03",
                "company_type": "specified",
                "exception_type": "home_loan_s509",
                "transaction_amount_cents": amt,
                "net_assets_cents": net_assets,
                "property_value_cents": 100_000_000,
            }
        )
        assert res["regime"] == "cap622_current"
        assert res["threshold_bps"] == 1000
        assert res["property_value_cap_applies"] is False
        assert res["within_property_value_cap"] is True
        assert res["within_exemption"] is exp_ok
        assert res["compliant"] is exp_ok
        assert res["criminal_offence"] is False


def test_s510_10pct_and_legacy_5pct_sweeps_and_aggregate_80pct_cap() -> None:
    net_assets = 10_000_000_000
    cap_5 = (net_assets * 500) // 10_000
    cap_10 = (net_assets * 1000) // 10_000

    # Current Cap. 622 s. 510 leasing: 10% total exposure cap.
    for amt, exp_ok in ((cap_10 - 1, True), (cap_10, True), (cap_10 + 1, False)):
        res = _run(
            {
                "mode": "home_loan_or_lease_s509_s510",
                "transaction_date": "2026-06-01",
                "company_type": "specified",
                "exception_type": "leasing_s510",
                "transaction_amount_cents": amt,
                "net_assets_cents": net_assets,
            }
        )
        assert res["threshold_bps"] == 1000
        assert res["within_exemption"] is exp_ok
        assert res["compliant"] is exp_ok
        assert res["criminal_offence"] is False

    # Legacy Cap. 32 leasing & home loan: 5% net assets cap.
    for ex_type in ("home_loan_s509", "leasing_s510"):
        for amt, exp_ok in ((cap_5 - 1, True), (cap_5, True), (cap_5 + 1, False)):
            payload: dict[str, Any] = {
                "mode": "home_loan_or_lease_s509_s510",
                "transaction_date": "2014-03-02",
                "company_type": "specified",
                "exception_type": ex_type,
                "transaction_amount_cents": amt,
                "net_assets_cents": net_assets,
            }
            if ex_type == "home_loan_s509":
                payload["property_value_cents"] = 10_000_000_000
            res = _run(payload)
            assert res["regime"] == "cap32_legacy"
            assert res["threshold_bps"] == 500
            assert res["within_exemption"] is exp_ok
            assert res["compliant"] is exp_ok
            assert "Cap. 622" not in res["statutory_section"]
            assert "503" not in res["statutory_section"]

    # Legacy home-loan 80% property-value cap compares aggregate (tx + existing), not tx alone.
    r_agg = _run(
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2014-03-02",
            "company_type": "specified",
            "exception_type": "home_loan_s509",
            "transaction_amount_cents": 500_000_000,
            "existing_relevant_cents": 300_000_001,
            "net_assets_cents": 50_000_000_000,
            "property_value_cents": 1_000_000_000,
        }
    )
    assert r_agg["aggregate_amount_cents"] == 800_000_001
    assert r_agg["within_property_value_cap"] is False
    assert r_agg["within_exemption"] is False
    assert r_agg["compliant"] is False
    assert r_agg["criminal_offence"] is True


def test_legacy_private_outside_scope_sections_omit_cap622() -> None:
    r_s505 = _run(
        {
            "mode": "director_loan_de_minimis_s505",
            "transaction_date": "2014-03-02",
            "company_type": "private",
            "transaction_kind": "quasi_loan",
            "recipient_kind": "connected_entity",
            "transaction_amount_cents": 90_000_000,
            "net_assets_cents": 100_000_000,
        }
    )
    assert r_s505["prohibited_without_exception"] is False
    assert r_s505["compliant"] is True
    assert "Cap. 622" not in r_s505["statutory_section"]
    assert "501" not in r_s505["statutory_section"]
    assert "503" not in r_s505["statutory_section"]

    r_s510 = _run(
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2014-03-02",
            "company_type": "private",
            "exception_type": "leasing_s510",
            "transaction_amount_cents": 90_000_000,
            "net_assets_cents": 100_000_000,
        }
    )
    assert r_s510["prohibited_without_exception"] is False
    assert r_s510["compliant"] is True
    assert "Cap. 622" not in r_s510["statutory_section"]
    assert "503" not in r_s510["statutory_section"]


def test_s510_private_company_outside_s503() -> None:
    res = _run(
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2026-06-01",
            "company_type": "private",
            "exception_type": "leasing_s510",
            "transaction_amount_cents": 500_000_000,
            "net_assets_cents": 100_000_000,
        }
    )
    assert res["prohibited_without_exception"] is False
    assert res["within_exemption"] is False
    assert res["member_approval_required"] is False
    assert res["compliant"] is True


def test_s525_100k_boundary_sweep() -> None:
    for total, exp_ok in ((9_999_999, True), (10_000_000, True), (10_000_001, False)):
        res = _run(
            {
                "mode": "loss_of_office_s521_s525",
                "transaction_date": "2026-06-01",
                "transaction_amount_cents": total,
            }
        )
        assert res["within_exemption"] is exp_ok
        assert res["compliant"] is exp_ok
        assert res["civil_consequence"] == ("none" if exp_ok else "held_on_trust_and_indemnity_s527")
        assert res["criminal_offence"] is False


def test_s534_36m_and_6m_early_renewal_sweeps() -> None:
    for months, exp_ok in ((35, True), (36, True), (37, False)):
        res = _run(
            {
                "mode": "service_contract_s534_s535",
                "transaction_date": "2026-06-01",
                "guaranteed_term_months": months,
            }
        )
        assert res["within_exemption"] is exp_ok
        assert res["compliant"] is exp_ok
        assert res["civil_consequence"] == (
            "none" if exp_ok else "void_exceeding_term_reasonable_notice_s535"
        )

    for before, exp_agg in ((5, False), (6, False), (7, True)):
        res = _run(
            {
                "mode": "service_contract_s534_s535",
                "transaction_date": "2026-06-01",
                "guaranteed_term_months": 32,
                "is_further_contract": True,
                "existing_unexpired_months": before,
                "months_before_expiry": before,
                "pursuant_to_existing_right": False,
            }
        )
        assert res["early_renewal_aggregation_applied"] is exp_agg
        assert res["effective_guaranteed_months"] == (32 + before if exp_agg else 32)
        assert res["compliant"] is (not exp_agg)

    # Pursuant to existing right suppresses early-renewal aggregation even at 12 months before expiry,
    # and does not require existing_unexpired_months (nor months_before_expiry) to be supplied.
    r_right = _run(
        {
            "mode": "service_contract_s534_s535",
            "transaction_date": "2026-06-01",
            "guaranteed_term_months": 36,
            "is_further_contract": True,
            "months_before_expiry": 12,
            "pursuant_to_existing_right": True,
        }
    )
    assert r_right["early_renewal_aggregation_applied"] is False
    assert r_right["compliant"] is True

    r_right_min = _run(
        {
            "mode": "service_contract_s534_s535",
            "transaction_date": "2026-06-01",
            "guaranteed_term_months": 36,
            "is_further_contract": True,
            "pursuant_to_existing_right": True,
        }
    )
    assert r_right_min["early_renewal_aggregation_applied"] is False
    assert r_right_min["compliant"] is True


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"mode": "bad_mode", "transaction_date": "2026-06-01"},
        {"mode": "director_loan_de_minimis_s505"},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": " 2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01 ", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-6-1", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-02-30", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "1899-12-31", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": -1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1, "unknown_key": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1, "guaranteed_term_months": 12},
        {"mode": "loss_of_office_s521_s525", "transaction_date": "2026-06-01", "transaction_amount_cents": 100, "exception_type": "home_loan_s509"},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01", "guaranteed_term_months": -5},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01", "guaranteed_term_months": 1201},
        {"mode": "home_loan_or_lease_s509_s510", "transaction_date": "2026-06-01", "exception_type": "bad_ex", "transaction_amount_cents": 1},
        {"mode": "loss_of_office_s521_s525", "transaction_date": "2026-06-01"},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01"},
        # Reject < 2014-03-03 for Cap. 622-only Div. 3 & Div. 4 modes.
        {"mode": "loss_of_office_s521_s525", "transaction_date": "2014-03-02", "transaction_amount_cents": 100},
        {"mode": "service_contract_s534_s535", "transaction_date": "2014-03-02", "guaranteed_term_months": 24},
        # Require active benchmark / property / unexpired-month fields explicitly.
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1},
        {"mode": "director_loan_de_minimis_s505", "transaction_date": "2026-06-01", "transaction_kind": "loan", "recipient_kind": "director", "transaction_amount_cents": 1, "has_relevant_financial_statements": False},
        {"mode": "home_loan_or_lease_s509_s510", "transaction_date": "2026-06-01", "exception_type": "home_loan_s509", "transaction_amount_cents": 1},
        {"mode": "home_loan_or_lease_s509_s510", "transaction_date": "2026-06-01", "exception_type": "leasing_s510", "transaction_amount_cents": 1, "has_relevant_financial_statements": False},
        {"mode": "home_loan_or_lease_s509_s510", "transaction_date": "2014-03-02", "exception_type": "home_loan_s509", "transaction_amount_cents": 1, "net_assets_cents": 1000},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01", "guaranteed_term_months": 24, "is_further_contract": True, "months_before_expiry": 7},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01", "guaranteed_term_months": 24, "is_further_contract": True},
        {"mode": "service_contract_s534_s535", "transaction_date": "2026-06-01", "guaranteed_term_months": 24, "is_further_contract": True, "pursuant_to_existing_right": False},
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL_NAME}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
