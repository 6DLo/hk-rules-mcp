"""Unit, boundary-sweep, clean-room, and HTTP 422 tests for HKEX Ch. 17 (eff. 2023-01-01) share schemes."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.hkex_ch17_share_schemes_2023 import MAX_SHARES, TOOL

ROOT = Path(__file__).resolve().parents[2]
FACT_PATH = ROOT / "facts" / "hkex_ch17_share_schemes_2023.json"
PIN_PATH = ROOT / "facts" / "pins" / "hkex_ch17_share_schemes_2023.json"
VECTOR_PATH = ROOT / "vectors" / "suites" / "hkex_ch17_share_schemes_2023.json"


def _iter_strings(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, list):
        out: list[str] = []
        for item in obj:
            out.extend(_iter_strings(item))
        return out
    if isinstance(obj, dict):
        out = []
        for val in obj.values():
            out.extend(_iter_strings(val))
        return out
    return []


def test_clean_room_pin_and_string_caps() -> None:
    raw = FACT_PATH.read_bytes()
    assert len(raw) <= 16_384
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["authority_class"] == "hk_regulator_nonstatutory"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://")
    assert pin["bytes"] == len(raw)
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    facts = json.loads(raw.decode("utf-8"))
    for s in _iter_strings(facts):
        assert len(s) <= 200, f"String exceeds 200-char HKEX cap: {s!r}"
    assert "covered_until" not in facts
    assert "secondary_urls" in facts
    assert any("240412news" in u for u in facts["secondary_urls"])


def test_all_vectors_pass_and_globally_unique() -> None:
    seen: dict[str, Path] = {}
    for suite_file in sorted((ROOT / "vectors" / "suites").glob("*.json")):
        suite_doc = json.loads(suite_file.read_text(encoding="utf-8"))
        for v in suite_doc.get("vectors", []):
            vid = v["id"]
            assert vid not in seen, f"Duplicate vector id {vid!r} across {suite_file} and {seen[vid]}"
            seen[vid] = suite_file
    doc = json.loads(VECTOR_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']}: field {k!r} got {res[k]!r} != {expected!r}"


def test_scheme_mandate_boundaries_and_refresh_cycles() -> None:
    base = {
        "mode": "scheme_mandate",
        "grant_date": "2025-05-01",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "existing_scheme_shares_used": 90_000_000,
        "is_service_provider_grant": False,
        "is_refreshment": False,
    }
    for prop, exp_exceeds in ((9_999_999, False), (10_000_000, False), (10_000_001, True)):
        r = execute_tool(TOOL, {**base, "proposed_grant_shares": prop})
        assert r["exceeds_scheme_mandate"] is exp_exceeds
        assert r["grant_within_limits"] is (not exp_exceeds)

    # Service provider sublimit threshold sweep (limit = 5,000,000)
    sp_base = {
        **base,
        "existing_scheme_shares_used": 4_000_000,
        "is_service_provider_grant": True,
        "service_provider_sublimit_shares": 5_000_000,
        "service_provider_shares_used": 4_000_000,
    }
    for prop, exp_sp in ((999_999, False), (1_000_000, False), (1_000_001, True)):
        r = execute_tool(TOOL, {**sp_base, "proposed_grant_shares": prop})
        assert r["exceeds_service_provider_sublimit"] is exp_sp
        assert r["grant_within_limits"] is (not exp_sp)

    # Service provider sublimit itself > 10% mandate
    r_sub_bad = execute_tool(
        TOOL,
        {**sp_base, "service_provider_sublimit_shares": 100_000_001, "service_provider_shares_used": 0, "proposed_grant_shares": 1},
    )
    assert r_sub_bad["service_provider_sublimit_exceeds_mandate"] is True
    assert r_sub_bad["grant_within_limits"] is False

    # 3-year refreshment exact date boundary (2023-06-15 -> 2026-06-15)
    ref_base = {
        **base,
        "proposed_grant_shares": 0,
        "is_refreshment": True,
        "last_mandate_date": "2023-06-15",
        "pro_rata_issue_unchanged_pct": False,
        "has_controlling_shareholder": True,
    }
    assert execute_tool(TOOL, {**ref_base, "grant_date": "2026-06-14"})["refresh_requires_independent_approval"] is True
    assert execute_tool(TOOL, {**ref_base, "grant_date": "2026-06-15"})["refresh_requires_independent_approval"] is False
    assert execute_tool(TOOL, {**ref_base, "grant_date": "2026-06-16"})["refresh_requires_independent_approval"] is False

    # Pre-2023 refreshment does not trigger post-2023 3-year cycle or echo pro-rata exception
    r_pre_ref = execute_tool(
        TOOL,
        {**ref_base, "grant_date": "2022-12-31", "last_mandate_date": "2022-06-01", "pro_rata_issue_unchanged_pct": True},
    )
    assert r_pre_ref["refresh_3yr_rule_active"] is False
    assert r_pre_ref["pro_rata_issue_unchanged_pct"] is False
    assert r_pre_ref["refresh_requires_independent_approval"] is False
    assert r_pre_ref["refresh_approval_path"] == "pre_2023_ordinary_approval_30pct_cap_applies"

    # Treasury share cutoff: 2024-06-10 (inactive) vs 2024-06-11 (active) + threshold sweep with treasury > 0
    assert execute_tool(TOOL, {**base, "grant_date": "2024-06-10", "proposed_grant_shares": 0})["treasury_regime_active"] is False
    r_tr = execute_tool(TOOL, {**base, "grant_date": "2024-06-11", "treasury_shares": 100_000_000, "proposed_grant_shares": 0})
    assert r_tr["treasury_regime_active"] is True
    assert r_tr["effective_denominator"] == 900_000_000
    for prop, exp_ex in ((89_999_999, False), (90_000_000, False), (90_000_001, True)):
        r_tr_b = execute_tool(
            TOOL,
            {
                **base,
                "grant_date": "2024-06-11",
                "treasury_shares": 100_000_000,
                "existing_scheme_shares_used": 0,
                "proposed_grant_shares": prop,
            },
        )
        assert r_tr_b["effective_denominator"] == 900_000_000
        assert r_tr_b["exceeds_scheme_mandate"] is exp_ex


def test_individual_cap_1pct_boundary_sweep() -> None:
    base = {
        "mode": "individual_cap_12m",
        "grant_date": "2025-09-01",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "trailing_12m_shares_granted": 5_000_000,
    }
    for prop, exp_exceeds in ((4_999_999, False), (5_000_000, False), (5_000_001, True)):
        r = execute_tool(TOOL, {**base, "proposed_grant_shares": prop})
        assert r["exceeds_1pct_cap"] is exp_exceeds
        assert r["requires_shareholder_approval"] is exp_exceeds


def test_connected_17_04_cutoffs_and_role_matrix() -> None:
    # 0.1% boundary on INED post-2023 (1,000,000 / 1,000,000,000)
    ined = {
        "mode": "connected_grant_17_04",
        "grant_date": "2023-01-01",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "grantee_role": "ined",
        "instrument_type": "share_option",
        "trailing_12m_shares_granted": 0,
    }
    for prop, exp_sh in ((999_999, False), (1_000_000, False), (1_000_001, True)):
        r = execute_tool(TOOL, {**ined, "proposed_grant_shares": prop})
        assert r["requires_shareholder_approval"] is exp_sh
        assert r["requires_ined_approval"] is True
        assert r["legacy_hk5m_threshold_removed"] is True

    # Executive director: share_option > 0.1% (<= 1%) does NOT trigger 17.04(2); > 1% triggers 17.03D
    ed_opt = {**ined, "grantee_role": "executive_or_ned_director_or_ceo", "instrument_type": "share_option"}
    r_ed_mid = execute_tool(TOOL, {**ed_opt, "proposed_grant_shares": 5_000_000})
    assert r_ed_mid["exceeds_0_1pct_cap"] is True
    assert r_ed_mid["requires_shareholder_approval"] is False
    r_ed_hi = execute_tool(TOOL, {**ed_opt, "proposed_grant_shares": 10_000_001})
    assert r_ed_hi["exceeds_1pct_cap"] is True
    assert r_ed_hi["requires_shareholder_approval"] is True
    assert r_ed_hi["approval_trigger"] == "mb_lr_17_03d"

    # Executive director: share_award splits 0.1% awards-only (17.04(2)) vs 1% combined (17.03D)
    ed_awd_base = {
        **ined,
        "grant_date": "2025-05-01",
        "grantee_role": "executive_or_ned_director_or_ceo",
        "instrument_type": "share_award",
        "trailing_12m_shares_granted": 10_000_000,
        "trailing_12m_share_awards_granted": 500_000,
    }
    r_awd_1pct = execute_tool(TOOL, {**ed_awd_base, "proposed_grant_shares": 200_000})
    assert r_awd_1pct["total_12m_shares"] == 10_200_000
    assert r_awd_1pct["total_12m_awards_shares"] == 700_000
    assert r_awd_1pct["exceeds_0_1pct_cap"] is False
    assert r_awd_1pct["exceeds_1pct_cap"] is True
    assert r_awd_1pct["requires_shareholder_approval"] is True
    assert r_awd_1pct["approval_trigger"] == "mb_lr_17_03d"
    assert r_awd_1pct["abstaining_parties"] == "grantee_and_close_associates"

    r_awd_both = execute_tool(TOOL, {**ed_awd_base, "proposed_grant_shares": 500_001})
    assert r_awd_both["total_12m_awards_shares"] == 1_000_001
    assert r_awd_both["exceeds_0_1pct_cap"] is True
    assert r_awd_both["exceeds_1pct_cap"] is True
    assert r_awd_both["approval_trigger"] == "mb_lr_17_04_2"
    assert r_awd_both["abstaining_parties"] == "grantee_associates_and_core_connected_persons"

    # Legacy HK$5M cutoff sweep on 2022-12-31
    leg = {**ined, "grant_date": "2022-12-31", "proposed_grant_shares": 1_000_001}
    assert execute_tool(TOOL, {**leg, "aggregate_12m_value_cents": 499_999_999})["legacy_hk5m_exemption_applied"] is True
    assert execute_tool(TOOL, {**leg, "aggregate_12m_value_cents": 500_000_000})["legacy_hk5m_exemption_applied"] is True
    r_leg_hi = execute_tool(TOOL, {**leg, "aggregate_12m_value_cents": 500_000_001})
    assert r_leg_hi["legacy_hk5m_exemption_applied"] is False
    assert r_leg_hi["requires_shareholder_approval"] is True

    # MB LR 17.06A(2)(a): director/CEO, INED, and substantial shareholder ALWAYS require named disclosure even <= 0.1%
    for role in ("executive_or_ned_director_or_ceo", "ined", "substantial_shareholder"):
        r_small = execute_tool(
            TOOL,
            {**ined, "grantee_role": role, "instrument_type": "share_option", "proposed_grant_shares": 1},
        )
        assert r_small["exceeds_0_1pct_cap"] is False
        assert r_small["requires_ined_approval"] is True
        assert r_small["requires_named_disclosure_in_announcement"] is True

    # Related entity / service provider <= 0.1% does NOT trigger named disclosure
    for role in ("related_entity_participant", "service_provider"):
        r_small_ext = execute_tool(
            TOOL,
            {**ined, "grantee_role": role, "instrument_type": "share_award", "proposed_grant_shares": 1_000_000},
        )
        assert r_small_ext["exceeds_0_1pct_cap"] is False
        assert r_small_ext["requires_named_disclosure_in_announcement"] is False

    # Pre-2023 > 1% still triggers 17.03D even when value <= HK$5M
    r_leg_1pct = execute_tool(
        TOOL,
        {**leg, "proposed_grant_shares": 10_000_001, "aggregate_12m_value_cents": 100_000},
    )
    assert r_leg_1pct["requires_shareholder_approval"] is True
    assert r_leg_1pct["approval_trigger"] == "mb_lr_17_03d"


def test_vesting_period_boundaries() -> None:
    base = {
        "mode": "vesting_period",
        "grant_date": "2025-05-15",
        "issued_shares": 1_000_000_000,
        "treasury_shares": 0,
        "instrument_type": "share_award",
        "grantee_category": "employee_participant",
        "is_director_or_senior_management": False,
        "vesting_exception": "none",
        "scheme_document_permits_exception": False,
    }
    assert execute_tool(TOOL, {**base, "vesting_months": 11})["vesting_compliant"] is False
    assert execute_tool(TOOL, {**base, "vesting_months": 12})["vesting_compliant"] is True
    assert execute_tool(TOOL, {**base, "vesting_months": 13})["vesting_compliant"] is True

    # Missing remcom view disclosure for director (when scheme document permits exception)
    r_no_rc = execute_tool(
        TOOL,
        {
            **base,
            "is_director_or_senior_management": True,
            "vesting_months": 6,
            "vesting_exception": "admin_or_compliance_batch",
            "scheme_document_permits_exception": True,
            "remuneration_committee_view_disclosed": False,
        },
    )
    assert r_no_rc["vesting_compliant"] is False
    assert r_no_rc["remuneration_committee_view_required"] is True
    assert r_no_rc["violation_reason"] == "missing_remuneration_committee_view_disclosure"

    # When scheme_document_permits_exception=False, return non-compliant without demanding remcom view
    r_no_doc = execute_tool(
        TOOL,
        {
            **base,
            "is_director_or_senior_management": True,
            "vesting_months": 6,
            "vesting_exception": "admin_or_compliance_batch",
            "scheme_document_permits_exception": False,
        },
    )
    assert r_no_doc["vesting_compliant"] is False
    assert r_no_doc["remuneration_committee_view_required"] is False
    assert r_no_doc["violation_reason"] == "scheme_document_does_not_permit_exception"

    # Non-director employee shorter-vesting happy path (no remcom view required)
    r_emp_ok = execute_tool(
        TOOL,
        {
            **base,
            "is_director_or_senior_management": False,
            "vesting_months": 6,
            "vesting_exception": "make_whole_new_joiner",
            "scheme_document_permits_exception": True,
        },
    )
    assert r_emp_ok["vesting_compliant"] is True
    assert r_emp_ok["exception_used"] is True
    assert r_emp_ok["remuneration_committee_view_required"] is False
    assert r_emp_ok["violation_reason"] == "none"

    # Pre-2023 vesting floor not applicable
    r_pre = execute_tool(TOOL, {**base, "grant_date": "2022-12-31", "vesting_months": 0})
    assert r_pre["min_vesting_rule_applicable"] is False
    assert r_pre["vesting_compliant"] is True


def test_http_422_unwrapped_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        bad_payloads: list[dict[str, Any]] = [
            {"mode": "invalid"},
            # Whitespace / non-canonical dates
            {
                "mode": "individual_cap_12m",
                "grant_date": "2025-05-01 ",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            {
                "mode": "individual_cap_12m",
                "grant_date": " 2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            # Treasury shares > 0 before 2024-06-11
            {
                "mode": "individual_cap_12m",
                "grant_date": "2024-06-10",
                "issued_shares": 1000,
                "treasury_shares": 10,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            # Treasury >= issued
            {
                "mode": "individual_cap_12m",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 1000,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            # Cross-mode extra field rejected
            {
                "mode": "individual_cap_12m",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
                "vesting_months": 12,
            },
            # Service provider shares used cannot exceed existing_scheme_shares_used
            {
                "mode": "scheme_mandate",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "existing_scheme_shares_used": 10,
                "proposed_grant_shares": 1,
                "is_service_provider_grant": True,
                "service_provider_sublimit_shares": 50,
                "service_provider_shares_used": 11,
                "is_refreshment": False,
            },
            # Missing active field for service provider grant
            {
                "mode": "scheme_mandate",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "existing_scheme_shares_used": 0,
                "proposed_grant_shares": 1,
                "is_service_provider_grant": True,
                "is_refreshment": False,
            },
            # Service provider pre-2023 rejected
            {
                "mode": "scheme_mandate",
                "grant_date": "2022-12-31",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "existing_scheme_shares_used": 0,
                "proposed_grant_shares": 1,
                "is_service_provider_grant": True,
                "service_provider_sublimit_shares": 10,
                "service_provider_shares_used": 0,
                "is_refreshment": False,
            },
            # Chronological inversion: last_mandate_date > grant_date
            {
                "mode": "scheme_mandate",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "existing_scheme_shares_used": 0,
                "proposed_grant_shares": 0,
                "is_service_provider_grant": False,
                "is_refreshment": True,
                "last_mandate_date": "2025-05-02",
                "pro_rata_issue_unchanged_pct": False,
                "has_controlling_shareholder": True,
            },
            # Pre-2023 share_award rejected under connected_grant_17_04
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2022-12-31",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "grantee_role": "ined",
                "instrument_type": "share_award",
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            # Pre-2023 INED option missing aggregate_12m_value_cents
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2022-12-31",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "grantee_role": "ined",
                "instrument_type": "share_option",
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
            # Post-2023 INED option must not pass legacy aggregate_12m_value_cents
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2023-01-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "grantee_role": "ined",
                "instrument_type": "share_option",
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
                "aggregate_12m_value_cents": 100,
            },
            # Missing remuneration_committee_view_disclosed for director shorter vesting
            {
                "mode": "vesting_period",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "instrument_type": "share_award",
                "grantee_category": "employee_participant",
                "is_director_or_senior_management": True,
                "vesting_months": 6,
                "vesting_exception": "make_whole_new_joiner",
                "scheme_document_permits_exception": True,
            },
            # Missing trailing_12m_share_awards_granted for post-2023 director/CEO share_award
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2025-05-01",
                "issued_shares": 1_000_000_000,
                "treasury_shares": 0,
                "grantee_role": "executive_or_ned_director_or_ceo",
                "instrument_type": "share_award",
                "trailing_12m_shares_granted": 500_000,
                "proposed_grant_shares": 100_000,
            },
            # Superfluous trailing_12m_share_awards_granted on share_option
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2025-05-01",
                "issued_shares": 1_000_000_000,
                "treasury_shares": 0,
                "grantee_role": "executive_or_ned_director_or_ceo",
                "instrument_type": "share_option",
                "trailing_12m_shares_granted": 500_000,
                "trailing_12m_share_awards_granted": 0,
                "proposed_grant_shares": 100_000,
            },
            # trailing_12m_share_awards_granted > trailing_12m_shares_granted
            {
                "mode": "connected_grant_17_04",
                "grant_date": "2025-05-01",
                "issued_shares": 1_000_000_000,
                "treasury_shares": 0,
                "grantee_role": "executive_or_ned_director_or_ceo",
                "instrument_type": "share_award",
                "trailing_12m_shares_granted": 500_000,
                "trailing_12m_share_awards_granted": 500_001,
                "proposed_grant_shares": 100_000,
            },
            # Superfluous remuneration_committee_view_disclosed for non-director employee
            {
                "mode": "vesting_period",
                "grant_date": "2025-05-01",
                "issued_shares": 1000,
                "treasury_shares": 0,
                "instrument_type": "share_award",
                "grantee_category": "employee_participant",
                "is_director_or_senior_management": False,
                "vesting_months": 6,
                "vesting_exception": "make_whole_new_joiner",
                "scheme_document_permits_exception": True,
                "remuneration_committee_view_disclosed": True,
            },
            # Out-of-range integer
            {
                "mode": "individual_cap_12m",
                "grant_date": "2025-05-01",
                "issued_shares": MAX_SHARES + 1,
                "treasury_shares": 0,
                "trailing_12m_shares_granted": 0,
                "proposed_grant_shares": 1,
            },
        ]
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
