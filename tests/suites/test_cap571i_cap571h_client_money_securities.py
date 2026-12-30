"""Tier 2 boundary sweeps, ?packs=securities discovery, and HTTP 422 tests for Cap. 571I & Cap. 571H client assets."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap571i_cap571h_client_money_securities.json"
TOOL_NAME = "hk_cap571i_cap571h_client_assets_eval"


def test_cap571i_cap571h_securities_pack_discovery_and_vectors() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        sec_resp = client.post(
            "/mcp?packs=securities",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert TOOL_NAME in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert TOOL_NAME in manifest_sec["tools"]

        suite = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        assert len(suite["vectors"]) >= 12
        seen_ids: set[str] = set()
        for vec in suite["vectors"]:
            assert vec["id"] not in seen_ids
            seen_ids.add(vec["id"])
            assert vec["source_type"] == "clean_room_synthetic"
            res = execute_tool(vec["tool"], vec["input"])
            assert res["ok"] is True, vec["id"]
            assert res["verification_tier"] == "tier3_lean4_proved"
            assert res["fact_provenance"][0]["file"] == "facts/cap571i_cap571h_client_money_securities.json"
            for key, expected in vec["expect"].items():
                assert res[key] == expected, f"{vec['id']}: {key}={res[key]!r} != {expected!r}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap571i_segregation_and_notice_boundary_sweeps() -> None:
    # s.4(4) 1-BD segregation: 0 / 1 / 2
    for bd, ok in ((0, True), (1, True), (2, False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571i_client_money",
                "money_event_type": "receipt_segregation",
                "event_date": "2026-06-01",
                "action_date": "2026-06-05",
                "business_days_elapsed": bd,
                "settlement_or_margin_due_within_2bd": False,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        assert (r["penalty_indictable_fine_hkd"] == 0) is ok

    # s.4(3)(a)(ii) 2-BD exemption: 2 passes, 3 fails
    for bd, ok in ((2, True), (3, False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571i_client_money",
                "money_event_type": "receipt_segregation",
                "event_date": "2026-06-01",
                "action_date": "2026-06-05",
                "business_days_elapsed": bd,
                "settlement_or_margin_due_within_2bd": True,
                "intent_to_defraud": False,
            },
        )
        assert r["section_ref"] == "Cap. 571I s. 4(3)(a)(ii)"
        assert r["deadline_business_days"] == 2
        assert r["segregation_exempt"] is True
        assert r["all_gates_passed"] is ok
        assert r["legacy_pre_sfo_grace_business_days"] == 4
        assert (r["penalty_indictable_fine_hkd"] == 0) is ok

    # s.10 non-client money removal: 0 / 1 / 2
    for bd, ok in ((0, True), (1, True), (2, False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571i_client_money",
                "money_event_type": "non_client_money_removal",
                "event_date": "2026-06-01",
                "action_date": "2026-06-05",
                "business_days_elapsed": bd,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        assert "legacy_pre_sfo_grace_business_days" not in r
        assert r["penalty_indictable_fine_hkd"] == 0
        assert r["penalty_summary_fine_hkd"] == (0 if ok else 10000)
        assert r["penalty_section"] == ("none" if ok else "Cap. 571I s. 12(3)")

    # s.11 SFC notice: 0 / 1 / 2 (with fraud -> s. 12(4) Level 6 summary-only)
    for bd, ok in ((0, True), (1, True), (2, False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571i_client_money",
                "money_event_type": "non_compliance_notice",
                "event_date": "2026-06-01",
                "action_date": "2026-06-05",
                "business_days_elapsed": bd,
                "intent_to_defraud": True,
            },
        )
        assert r["all_gates_passed"] is ok
        assert "legacy_pre_sfo_grace_business_days" not in r
        assert r["penalty_indictable_fine_hkd"] == 0
        assert r["penalty_summary_fine_hkd"] == (0 if ok else 100000)
        assert r["penalty_section"] == ("none" if ok else "Cap. 571I s. 12(4)")


def test_cap571h_safe_custody_and_standing_authority_sweeps() -> None:
    # Cap. 571H s.5 safe custody: promptness review advisory only when deposited > 1 BD
    r_prompt = execute_tool(
        TOOL_NAME,
        {
            "evaluation_mode": "cap571h_safe_custody",
            "event_date": "2026-06-01",
            "action_date": "2026-06-04",
            "deposited_in_safe_custody": True,
            "business_days_elapsed": 2,
            "intent_to_defraud": False,
        },
    )
    assert r_prompt["all_gates_passed"] is True
    assert r_prompt["promptness_review_required"] is True

    # Standing authority reminder: 13 / 14 / 15 days
    for rem, ok in ((13, False), (14, True), (15, True)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "standing_authority",
                "authority_regime": "cap571h_client_securities",
                "is_professional_investor": False,
                "authority_start_date": "2026-01-01",
                "authority_expiry_date": "2027-01-01",
                "is_deemed_renewal": True,
                "reminder_notice_days_before_expiry": rem,
                "client_objected_before_expiry": False,
                "confirmation_sent_days_after_expiry": 7,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok

    # Standing authority confirmation: 6 / 7 / 8 days
    for conf, ok in ((6, True), (7, True), (8, False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "standing_authority",
                "authority_regime": "cap571i_client_money",
                "is_professional_investor": False,
                "authority_start_date": "2026-01-01",
                "authority_expiry_date": "2027-01-01",
                "is_deemed_renewal": True,
                "reminder_notice_days_before_expiry": 14,
                "client_objected_before_expiry": False,
                "confirmation_sent_days_after_expiry": conf,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        if not ok:
            assert r["penalty_section"] == "Cap. 571I s. 12(3)"
            assert r["penalty_indictable_fine_hkd"] == 0
            assert r["penalty_summary_fine_hkd"] == 10000

    # Non-PI 12-month boundary: 2027-01-14 / 2027-01-15 / 2027-01-16
    for exp, ok in (("2027-01-14", True), ("2027-01-15", True), ("2027-01-16", False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "standing_authority",
                "authority_regime": "cap571i_client_money",
                "is_professional_investor": False,
                "authority_start_date": "2026-01-15",
                "authority_expiry_date": exp,
                "is_deemed_renewal": False,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        assert r["penalty_section"] == "none"

    # Leap-year non-PI 12-month clamping: 2024-02-29 -> 2025-02-28 (ok) vs 2025-03-01 (exceeds)
    for exp, ok in (("2025-02-28", True), ("2025-03-01", False)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "standing_authority",
                "authority_regime": "cap571h_client_securities",
                "is_professional_investor": False,
                "authority_start_date": "2024-02-29",
                "authority_expiry_date": exp,
                "is_deemed_renewal": False,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        assert r["penalty_section"] == "none"

    # PI standing authority exempt from 12m cap, but deemed renewal still enforces 14d/7d gates
    r_pi_ren = execute_tool(
        TOOL_NAME,
        {
            "evaluation_mode": "standing_authority",
            "authority_regime": "cap571i_client_money",
            "is_professional_investor": True,
            "authority_start_date": "2026-01-01",
            "authority_expiry_date": "2028-01-01",
            "is_deemed_renewal": True,
            "reminder_notice_days_before_expiry": 13,
            "client_objected_before_expiry": False,
            "confirmation_sent_days_after_expiry": 8,
            "intent_to_defraud": False,
        },
    )
    assert r_pi_ren["exceeds_12_month_cap"] is False
    assert r_pi_ren["all_gates_passed"] is False
    assert r_pi_ren["penalty_section"] == "none"
    assert r_pi_ren["deficiencies"] == [
        "standing_authority_reminder_less_than_14_days",
        "standing_authority_confirmation_exceeds_7_days",
    ]

    # Safe custody not deposited: Cap. 571H s. 13(3) (no fraud) vs s. 13(4) (fraud)
    for fraud, want_sec in ((False, "Cap. 571H s. 13(3)"), (True, "Cap. 571H s. 13(4)")):
        r_dep = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571h_safe_custody",
                "event_date": "2026-06-01",
                "action_date": "2026-06-04",
                "deposited_in_safe_custody": False,
                "business_days_elapsed": 2,
                "intent_to_defraud": fraud,
            },
        )
        assert r_dep["penalty_section"] == want_sec


def test_cap571h_repledging_boundary_and_cutoff_sweeps() -> None:
    # 140% threshold - 1 / threshold / threshold + 1 (cure_bd = 0 -> within cure window)
    for val, ok, excess in ((13999999, True, 0), (14000000, True, 0), (14000001, False, 1)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571h_repledging_limit",
                "assessment_date": "2026-06-01",
                "intermediary_licensed_before_2006_10_01": False,
                "aggregate_repledged_value_cents": val,
                "aggregate_margin_loans_cents": 10000000,
                "cure_business_days_elapsed": 0,
                "intent_to_defraud": False,
            },
        )
        assert r["all_gates_passed"] is ok
        assert r["excess_repledged_value_cents"] == excess
        assert r["within_next_bd_cure_window"] is (not ok)
        assert r["uncured_s8a_breach"] is False
        assert r["penalty_indictable_fine_hkd"] == 0

    # Cure business day boundary: 0 / 1 / 2
    for cure_bd, uncured in ((0, False), (1, False), (2, True)):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571h_repledging_limit",
                "assessment_date": "2026-06-01",
                "intermediary_licensed_before_2006_10_01": False,
                "aggregate_repledged_value_cents": 15000000,
                "aggregate_margin_loans_cents": 10000000,
                "cure_business_days_elapsed": cure_bd,
                "intent_to_defraud": False,
            },
        )
        assert r["uncured_s8a_breach"] is uncured
        assert r["penalty_indictable_fine_hkd"] == (200000 if uncured else 0)

    # Effective-date routing across 2006-09-30 / 2006-10-01 / 2007-09-30 / 2007-10-01
    for dt_s, pre, expected_cap in (
        ("2006-09-30", True, 0),
        ("2006-10-01", True, 180),
        ("2006-10-01", False, 140),
        ("2007-09-30", True, 180),
        ("2007-10-01", True, 140),
    ):
        r = execute_tool(
            TOOL_NAME,
            {
                "evaluation_mode": "cap571h_repledging_limit",
                "assessment_date": dt_s,
                "intermediary_licensed_before_2006_10_01": pre,
                "aggregate_repledged_value_cents": 15000000,
                "aggregate_margin_loans_cents": 10000000,
                "cure_business_days_elapsed": 0,
                "intent_to_defraud": False,
            },
        )
        assert r["repledging_cap_pct"] == expected_cap

    # Zero margin loans with positive repledged collateral -> immediate excess
    r_zero = execute_tool(
        TOOL_NAME,
        {
            "evaluation_mode": "cap571h_repledging_limit",
            "assessment_date": "2026-06-01",
            "intermediary_licensed_before_2006_10_01": False,
            "aggregate_repledged_value_cents": 500,
            "aggregate_margin_loans_cents": 0,
            "cure_business_days_elapsed": 2,
            "intent_to_defraud": True,
        },
    )
    assert r_zero["max_repledged_value_cents"] == 0
    assert r_zero["excess_repledged_value_cents"] == 500
    assert r_zero["uncured_s8a_breach"] is True
    assert r_zero["penalty_section"] == "Cap. 571H s. 13(4)"
    assert r_zero["penalty_indictable_fine_hkd"] == 1000000
    assert r_zero["reporting_breach_max_fine_hkd"] == 100000


def test_cap571i_cap571h_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    client = TestClient(app)
    try:
        bad_cases: list[tuple[dict[str, object], str]] = [
            # Unknown / additional property
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                    "extra_field": 123,
                },
                "Unexpected or cross-mode",
            ),
            # Cross-mode field rejected
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                    "aggregate_margin_loans_cents": 100,
                    "intent_to_defraud": False,
                },
                "Unexpected or cross-mode",
            ),
            # Leading/trailing whitespace in ISO date rejected
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": " 2026-06-01 ",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                "no whitespace",
            ),
            # Pre-commencement event date
            (
                {
                    "evaluation_mode": "cap571i_client_money",
                    "money_event_type": "receipt_segregation",
                    "event_date": "2003-03-31",
                    "action_date": "2003-04-01",
                    "business_days_elapsed": 1,
                    "settlement_or_margin_due_within_2bd": False,
                    "intent_to_defraud": False,
                },
                "commencement",
            ),
            # Chronological inversion: action_date < event_date
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-05",
                    "action_date": "2026-06-04",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 0,
                    "intent_to_defraud": False,
                },
                "on or after event_date",
            ),
            # Missing required boolean (no silent optimistic default)
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                "deposited_in_safe_custody",
            ),
            # Missing settlement_or_margin_due_within_2bd for receipt_segregation
            (
                {
                    "evaluation_mode": "cap571i_client_money",
                    "money_event_type": "receipt_segregation",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                "settlement_or_margin_due_within_2bd",
            ),
            # settlement_or_margin_due_within_2bd rejected on non_client_money_removal
            (
                {
                    "evaluation_mode": "cap571i_client_money",
                    "money_event_type": "non_client_money_removal",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "business_days_elapsed": 1,
                    "settlement_or_margin_due_within_2bd": False,
                    "intent_to_defraud": False,
                },
                "only valid for money_event_type='receipt_segregation'",
            ),
            # Renewal field rejected when is_deemed_renewal=False
            (
                {
                    "evaluation_mode": "standing_authority",
                    "authority_regime": "cap571i_client_money",
                    "is_professional_investor": False,
                    "authority_start_date": "2026-01-01",
                    "authority_expiry_date": "2027-01-01",
                    "is_deemed_renewal": False,
                    "reminder_notice_days_before_expiry": 14,
                    "intent_to_defraud": False,
                },
                "is_deemed_renewal=False",
            ),
            # Missing renewal field when is_deemed_renewal=True
            (
                {
                    "evaluation_mode": "standing_authority",
                    "authority_regime": "cap571h_client_securities",
                    "is_professional_investor": False,
                    "authority_start_date": "2026-01-01",
                    "authority_expiry_date": "2027-01-01",
                    "is_deemed_renewal": True,
                    "reminder_notice_days_before_expiry": 14,
                    "client_objected_before_expiry": False,
                    "intent_to_defraud": False,
                },
                "confirmation_sent_days_after_expiry",
            ),
            # Authority expiry <= start
            (
                {
                    "evaluation_mode": "standing_authority",
                    "authority_regime": "cap571i_client_money",
                    "is_professional_investor": False,
                    "authority_start_date": "2026-06-01",
                    "authority_expiry_date": "2026-06-01",
                    "is_deemed_renewal": False,
                    "intent_to_defraud": False,
                },
                "strictly after authority_start_date",
            ),
            # Float rejected in HK cents input
            (
                {
                    "evaluation_mode": "cap571h_repledging_limit",
                    "assessment_date": "2026-06-01",
                    "intermediary_licensed_before_2006_10_01": False,
                    "aggregate_repledged_value_cents": 100.5,
                    "aggregate_margin_loans_cents": 1000,
                    "cure_business_days_elapsed": 0,
                    "intent_to_defraud": False,
                },
                "must be an integer",
            ),
            # Invalid calendar date (2026-02-29)
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-02-29",
                    "action_date": "2026-03-01",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                ("day is out of range", "range 1.."),
            ),
            # Bool passed as integer
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": True,
                    "intent_to_defraud": False,
                },
                "must be an integer",
            ),
            # String passed as boolean
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": "true",
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                "must be a boolean",
            ),
            # Negative integer
            (
                {
                    "evaluation_mode": "cap571h_repledging_limit",
                    "assessment_date": "2026-06-01",
                    "intermediary_licensed_before_2006_10_01": False,
                    "aggregate_repledged_value_cents": -1,
                    "aggregate_margin_loans_cents": 1000,
                    "cure_business_days_elapsed": 0,
                    "intent_to_defraud": False,
                },
                "out of range",
            ),
            # Missing intent_to_defraud
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                },
                "intent_to_defraud",
            ),
            # Pre-commencement date on cap571h_safe_custody
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2003-03-31",
                    "action_date": "2003-04-01",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 1,
                    "intent_to_defraud": False,
                },
                "commencement",
            ),
            # Pre-commencement date on cap571h_repledging_limit
            (
                {
                    "evaluation_mode": "cap571h_repledging_limit",
                    "assessment_date": "2003-03-31",
                    "intermediary_licensed_before_2006_10_01": True,
                    "aggregate_repledged_value_cents": 0,
                    "aggregate_margin_loans_cents": 0,
                    "cure_business_days_elapsed": 0,
                    "intent_to_defraud": False,
                },
                "commencement",
            ),
            # Pre-commencement date on standing_authority
            (
                {
                    "evaluation_mode": "standing_authority",
                    "authority_regime": "cap571i_client_money",
                    "is_professional_investor": False,
                    "authority_start_date": "2003-03-31",
                    "authority_expiry_date": "2004-03-31",
                    "is_deemed_renewal": False,
                    "intent_to_defraud": False,
                },
                "2003-04-01",
            ),
            # business_days_elapsed > calendar days (cap571i_client_money)
            (
                {
                    "evaluation_mode": "cap571i_client_money",
                    "money_event_type": "receipt_segregation",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "business_days_elapsed": 2,
                    "settlement_or_margin_due_within_2bd": False,
                    "intent_to_defraud": False,
                },
                "cannot exceed calendar days",
            ),
            # business_days_elapsed > calendar days (cap571h_safe_custody)
            (
                {
                    "evaluation_mode": "cap571h_safe_custody",
                    "event_date": "2026-06-01",
                    "action_date": "2026-06-02",
                    "deposited_in_safe_custody": True,
                    "business_days_elapsed": 3,
                    "intent_to_defraud": False,
                },
                "cannot exceed calendar days",
            ),
        ]
        for payload, expected_substr in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
            assert resp.status_code == 422, f"{payload} -> {resp.status_code} {resp.text}"
            detail = resp.json()["detail"]
            if isinstance(expected_substr, tuple):
                assert any(s in detail for s in expected_substr), f"{expected_substr!r} not in {detail!r}"
            else:
                assert expected_substr in detail, f"{expected_substr!r} not in {detail!r}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
