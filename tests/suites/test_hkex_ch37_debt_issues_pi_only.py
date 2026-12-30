"""Unit, boundary-sweep, cross-mode, and HTTP 422 tests for HKEX MB LR Ch. 37 debt issues plugin."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_ch37_debt_issues_pi_only import (
    FACT_FILE,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_AUDITED_YEARS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
SUITE_PATH = REPO_ROOT / "vectors" / "suites" / "hkex_ch37_debt_issues_pi_only.json"
FACT_PATH = REPO_ROOT / FACT_FILE
PLUGIN_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "hkex_ch37_debt_issues_pi_only.py"


def _std_corp(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "listing_date": "2026-06-15",
        "entity_type": "corporate",
        "issue_structure": "standalone",
        "issue_kind": "standard_listed",
        "issue_size_cents": 10_000_000_000,
        "min_denomination_cents": 50_000_000,
        "freely_transferable": True,
        "duly_authorized": True,
        "professional_investors_only": True,
        "issuer_net_assets_cents": 100_000_000_000,
        "issuer_audited_years": 2,
    }
    payload.update(overrides)
    return payload


def test_ch37_all_vectors_match() -> None:
    suite = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert 12 <= len(vectors) <= 16
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key} mismatch ({res[key]!r} != {expected!r})"


def test_ch37_no_dead_fact_keys() -> None:
    facts = json.loads(FACT_PATH.read_text(encoding="utf-8"))
    source = PLUGIN_PATH.read_text(encoding="utf-8")

    def _walk_keys(obj: Any) -> list[str]:
        keys: list[str] = []
        if isinstance(obj, dict):
            for k, v in obj.items():
                keys.append(k)
                keys.extend(_walk_keys(v))
        return keys

    for key in _walk_keys(facts):
        assert f'"{key}"' in source, f"Unused fact key {key!r} in {FACT_FILE}"


@pytest.mark.parametrize(
    ("listing_date", "expected_overhaul", "expected_min_na", "expected_min_sz", "expected_reg_exempt"),
    [
        ("2020-10-31", False, 10_000_000_000, 0, True),
        ("2020-11-01", True, 100_000_000_000, 10_000_000_000, False),
        ("2020-11-02", True, 100_000_000_000, 10_000_000_000, False),
    ],
)
def test_ch37_overhaul_date_cutoff_sweep(
    listing_date: str,
    expected_overhaul: bool,
    expected_min_na: int,
    expected_min_sz: int,
    expected_reg_exempt: bool,
) -> None:
    res = execute_tool(
        TOOL,
        {
            "listing_date": listing_date,
            "entity_type": "regional_state_corp",
            "issue_structure": "standalone",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "issuer_net_assets_cents": 100_000_000_000,
            "issuer_audited_years": 2,
        },
    )
    assert res["overhaul_2020_in_force"] is expected_overhaul
    assert res["min_net_assets_cents"] == expected_min_na
    assert res["min_issue_size_cents"] == expected_min_sz
    assert res["issuer_exempt_from_financial_tests"] is expected_reg_exempt
    assert res["eligible"] is True


def test_ch37_threshold_minus1_exact_plus1_sweeps() -> None:
    # Net assets (HK$1B post-overhaul)
    for na, exp in ((99_999_999_999, False), (100_000_000_000, True), (100_000_000_001, True)):
        r = execute_tool(TOOL, _std_corp(issuer_net_assets_cents=na))
        assert r["issuer_net_assets_met"] is exp
        assert r["eligible"] is exp

    # Net assets (HK$100M pre-overhaul)
    for na, exp in ((9_999_999_999, False), (10_000_000_000, True), (10_000_000_001, True)):
        r = execute_tool(TOOL, _std_corp(listing_date="2020-10-31", issuer_net_assets_cents=na))
        assert r["issuer_net_assets_met"] is exp
        assert r["eligible"] is exp

    # Issue size (HK$100M post-overhaul standard_listed)
    for sz, exp in ((9_999_999_999, False), (10_000_000_000, True), (10_000_000_001, True)):
        r = execute_tool(TOOL, _std_corp(issue_size_cents=sz))
        assert r["issue_size_met"] is exp
        assert r["eligible"] is exp

    # Minimum denomination (HK$500k)
    for denom, exp in ((49_999_999, False), (50_000_000, True), (50_000_001, True)):
        r = execute_tool(TOOL, _std_corp(min_denomination_cents=denom))
        assert r["denomination_met"] is exp
        assert r["eligible"] is exp

    # Audited years (2 years)
    for yrs, exp in ((1, False), (2, True), (3, True)):
        r = execute_tool(TOOL, _std_corp(issuer_audited_years=yrs))
        assert r["issuer_audited_years_met"] is exp
        assert r["eligible"] is exp


def test_ch37_chronological_fy_end_boundary() -> None:
    same_day = execute_tool(TOOL, _std_corp(latest_audited_fy_end_date="2026-06-15"))
    assert same_day["eligible"] is True
    assert same_day["latest_audited_fy_end_date"] == "2026-06-15"

    with pytest.raises(ValueError, match="latest_audited_fy_end_date"):
        execute_tool(TOOL, _std_corp(latest_audited_fy_end_date="2026-06-16"))


def test_ch37_exempt_entity_optional_financials_never_block() -> None:
    # Supplying sub-threshold figures on an exempt entity records met=False honestly but stays eligible.
    res = execute_tool(
        TOOL,
        {
            "listing_date": "2026-06-15",
            "entity_type": "equity_listed_hkex",
            "issue_structure": "standalone",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "issuer_net_assets_cents": 100,
            "issuer_audited_years": 0,
        },
    )
    assert res["issuer_exempt_from_financial_tests"] is True
    assert res["issuer_net_assets_met"] is False
    assert res["issuer_audited_years_met"] is False
    assert res["eligible"] is True
    assert res["failure_reasons"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        _std_corp(extra_unknown=1),
        _std_corp(entity_type="invalid_entity"),
        _std_corp(entity_type="reit_recourse"),
        _std_corp(issue_structure="hybrid"),
        _std_corp(issue_kind="retail"),
        {k: v for k, v in _std_corp().items() if k != "freely_transferable"},
        {k: v for k, v in _std_corp().items() if k != "duly_authorized"},
        {k: v for k, v in _std_corp().items() if k != "professional_investors_only"},
        _std_corp(listing_date=" 2026-06-15"),
        _std_corp(listing_date="2026-06-15 "),
        _std_corp(listing_date="2026-06-15\n"),
        _std_corp(listing_date="1899-12-31"),
        _std_corp(listing_date="2101-01-01"),
        _std_corp(latest_audited_fy_end_date="2026-06-16"),
        _std_corp(latest_audited_fy_end_date=None),
        _std_corp(issue_size_cents=-1),
        _std_corp(issue_size_cents=MAX_AMOUNT_CENTS + 1),
        _std_corp(min_denomination_cents=-1),
        _std_corp(issuer_audited_years=MAX_AUDITED_YEARS + 1),
        _std_corp(freely_transferable="yes"),
        # Cross-mode rejections: standalone with guarantor_* keys
        _std_corp(guarantor_entity_type="state"),
        _std_corp(guarantor_wholly_owns_issuer=True),
        _std_corp(guarantor_unconditional_guarantee=True),
        _std_corp(guarantor_net_assets_cents=100_000_000_000),
        _std_corp(guarantor_audited_years=2),
        # Standalone non-exempt missing required financial fields
        {
            "listing_date": "2026-06-15",
            "entity_type": "corporate",
            "issue_structure": "standalone",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "issuer_audited_years": 2,
        },
        {
            "listing_date": "2020-11-01",
            "entity_type": "regional_state_corp",
            "issue_structure": "standalone",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "issuer_net_assets_cents": 100_000_000_000,
        },
        # Guaranteed mode rejections
        {
            "listing_date": "2026-06-15",
            "entity_type": "corporate",
            "issue_structure": "guaranteed",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "issuer_net_assets_cents": 100_000_000_000,
            "guarantor_entity_type": "state",
            "guarantor_wholly_owns_issuer": True,
            "guarantor_unconditional_guarantee": True,
        },
        {
            "listing_date": "2026-06-15",
            "entity_type": "state",
            "issue_structure": "guaranteed",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "guarantor_entity_type": "state",
            "guarantor_wholly_owns_issuer": True,
            "guarantor_unconditional_guarantee": True,
        },
        {
            "listing_date": "2026-06-15",
            "entity_type": "corporate",
            "issue_structure": "guaranteed",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "guarantor_entity_type": "abs_spv",
            "guarantor_wholly_owns_issuer": True,
            "guarantor_unconditional_guarantee": True,
        },
        {
            "listing_date": "2026-06-15",
            "entity_type": "corporate",
            "issue_structure": "guaranteed",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "guarantor_entity_type": "corporate",
            "guarantor_wholly_owns_issuer": True,
            "guarantor_unconditional_guarantee": True,
        },
    ],
)
def test_ch37_http_422_bad_inputs(payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=payload)
        assert resp.status_code == 422, (payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_ch37_http_422_invalid_calendar_date_py312_and_py314() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=_std_corp(listing_date="2026-02-30"))
        assert resp.status_code == 422, (resp.status_code, resp.text)
        assert re.search(r"day is out of range|range 1\.\.", resp.text), resp.text
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
