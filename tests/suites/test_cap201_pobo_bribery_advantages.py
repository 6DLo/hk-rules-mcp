"""Unit, boundary-sweep, and HTTP 422 tests for Cap. 201 POBO & AAN 2010."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from starlette.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap201_pobo_bribery_advantages import (
    FACT_FILE,
    OFFENCE_SECTIONS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap201_pobo_bribery_advantages.json"


def _adv(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "advantage_permission",
        "as_of_date": "2026-06-01",
        "advantage_category": "gift",
        "offeror_relationship": "close_personal_friend",
        "occasion_type": "special_occasion",
        "advantage_value_cents": 10000,
    }
    payload.update(overrides)
    return payload


def _pen(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "offence_penalty",
        "as_of_date": "2026-06-01",
        "offence_section": "s4",
        "trial_mode": "indictment",
        "advantage_value_cents": 50000,
    }
    payload.update(overrides)
    return payload


def test_suite_vectors_match_expectations() -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 16
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_fact_file_has_no_dead_parameter_keys() -> None:
    facts = json.loads((REPO_ROOT / FACT_FILE).read_text(encoding="utf-8"))
    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap201_pobo_bribery_advantages.py").read_text(encoding="utf-8")
    meta_keys = {
        "dataset_id",
        "source_provider",
        "upstream_url",
        "secondary_urls",
        "references",
        "retrieved_date",
    }
    for key in facts:
        if key in meta_keys:
            continue
        assert key in src, f"Top-level facts key {key!r} is not referenced in handler"
    for key in facts["aan_2010_limits"]:
        assert key in src, f"aan_2010_limits key {key!r} is not referenced in handler"


def test_penalty_ceiling_monotonicity_and_sections() -> None:
    for sec in OFFENCE_SECTIONS:
        ind = execute_tool(TOOL, _pen(offence_section=sec, trial_mode="indictment", advantage_value_cents=12345))
        summ = execute_tool(TOOL, _pen(offence_section=sec, trial_mode="summary", advantage_value_cents=12345))
        assert ind["max_fine_cents"] >= summ["max_fine_cents"]
        assert ind["max_imprisonment_months"] >= summ["max_imprisonment_months"]
        assert ind["mandatory_restitution_cents"] + ind["max_unexplained_property_order_cents"] == 12345

    assert execute_tool(TOOL, _pen(offence_section="s5", trial_mode="indictment"))["max_imprisonment_months"] == 120
    assert execute_tool(TOOL, _pen(offence_section="s6", trial_mode="indictment"))["max_imprisonment_months"] == 120
    assert execute_tool(TOOL, _pen(offence_section="s4", trial_mode="indictment"))["max_imprisonment_months"] == 84
    assert execute_tool(TOOL, _pen(offence_section="s9", trial_mode="indictment"))["max_imprisonment_months"] == 84


@pytest.mark.parametrize(
    ("relationship", "occasion", "limit"),
    [
        ("close_personal_friend", "special_occasion", 300000),
        ("close_personal_friend", "other_occasion", 50000),
        ("other_person", "special_occasion", 150000),
        ("other_person", "other_occasion", 25000),
    ],
)
def test_gift_and_passage_boundary_sweeps(relationship: str, occasion: str, limit: int) -> None:
    for cat in ("gift", "passage"):
        for delta, expected_ok in ((-1, True), (0, True), (1, False)):
            res = execute_tool(
                TOOL,
                _adv(
                    advantage_category=cat,
                    offeror_relationship=relationship,
                    occasion_type=occasion,
                    advantage_value_cents=limit + delta,
                ),
            )
            assert res["applicable_limit_cents"] == limit
            assert res["exceeds_monetary_limit"] is (not expected_ok)
            assert res["general_permission_granted"] is expected_ok
            assert res["special_permission_required"] is (not expected_ok)


def test_loan_amount_and_30_day_boundary_sweeps() -> None:
    for rel, limit in (("close_personal_friend", 300000), ("other_person", 150000)):
        for days, days_ok in ((29, True), (30, True), (31, False)):
            for delta, val_ok in ((-1, True), (0, True), (1, False)):
                res = execute_tool(
                    TOOL,
                    _adv(
                        advantage_category="loan_of_money",
                        offeror_relationship=rel,
                        advantage_value_cents=limit + delta,
                        loan_repayment_days=days,
                        is_solicited=True,
                    ),
                )
                assert res["general_permission_granted"] is (days_ok and val_ok)
                assert res["exceeds_monetary_limit"] is (not val_ok)
                assert res["loan_repayment_exceeds_limit"] is (not days_ok)


def test_aan_2010_cutoff_and_tradesman_and_special_permission() -> None:
    pre = execute_tool(TOOL, _adv(as_of_date="2010-04-08"))
    on = execute_tool(TOOL, _adv(as_of_date="2010-04-09"))
    assert pre["aan_2010_effective"] is False
    assert pre["verification_tier"] == "tier1_official_vectors"
    assert on["aan_2010_effective"] is True
    assert on["verification_tier"] == "tier3_lean4_proved"

    tr_ok = execute_tool(
        TOOL,
        _adv(
            advantage_category="discount",
            offeror_relationship="tradesman_company_public_terms",
            equal_public_terms=True,
            private_capacity=True,
            has_official_dealings=False,
        ),
    )
    assert tr_ok["general_permission_granted"] is True

    tr_bad = execute_tool(
        TOOL,
        _adv(
            advantage_category="discount",
            offeror_relationship="tradesman_company_public_terms",
            equal_public_terms=False,
            has_official_dealings=True,
        ),
    )
    assert tr_bad["general_permission_granted"] is False
    assert tr_bad["denial_reasons"] == ["not_equal_public_terms", "official_dealings_present"]

    with_spec = execute_tool(TOOL, _adv(advantage_value_cents=400000, has_special_permission=True))
    assert with_spec["general_permission_granted"] is False
    assert with_spec["s3_offence_risk"] is False


@pytest.mark.parametrize(
    "bad_payload",
    [
        _adv(as_of_date="2026-02-30"),
        _adv(as_of_date=" 2026-06-01"),
        _adv(as_of_date="2026-06-01 "),
        _adv(as_of_date="\u00a02026-06-01"),
        _adv(as_of_date="2026-6-1"),
        _adv(as_of_date="1899-12-31"),
        _adv(as_of_date="2101-01-01"),
        _adv(advantage_category="unknown"),
        _adv(offeror_relationship="stranger"),
        _adv(occasion_type="holiday"),
        _adv(advantage_value_cents=-1),
        _adv(advantage_value_cents=100_000_000_000_001),
        _adv(loan_repayment_days=-1),
        _adv(loan_repayment_days=3651),
        _adv(is_solicited="yes"),
        _adv(offence_section="s4"),
        _adv(trial_mode="indictment"),
        _adv(extra_field=1),
        _adv(occasion_type=None),
        _pen(offence_section="s99"),
        _pen(trial_mode="appeal"),
        _pen(advantage_category="gift"),
        _pen(offeror_relationship="relation"),
        {"mode": "unknown_mode", "as_of_date": "2026-06-01"},
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, object]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
