"""Unit, boundary-sweep, monotonicity, vector, and HTTP 422 tests for Cap. 123 Minor Works, s. 40 & s. 47."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap123_buildings_minor_works_penalties.json"
FACT_FILE = REPO_ROOT / "facts" / "cap123_buildings_minor_works_penalties.json"
TOOL_NAME = "hk_cap123_minor_works_penalties_eval"


def _eval(payload: dict[str, Any]) -> dict[str, Any]:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        return dict(execute_tool(TOOL_NAME, payload))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_all_vectors_pass() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["tool"] == TOOL_NAME
        assert vec["source_type"] == "clean_room_synthetic"
        out = _eval(vec["input"])
        assert out["ok"] is True
        for key, expected_val in vec["expect"].items():
            assert out[key] == expected_val, f"{vec['id']} field {key}: got {out[key]!r}, expected {expected_val!r}"
        assert isinstance(out["fact_provenance"], list) and len(out["fact_provenance"]) >= 1
        assert out["fact_provenance"][0]["file"] == "facts/cap123_buildings_minor_works_penalties.json"
        assert out["fact_provenance"][0]["sha256"]


def test_minor_works_7d_prior_notice_and_14d_completion_boundaries() -> None:
    # Both Class I and Class II require >= 7 calendar days prior notice (NOT 14 days for Class I).
    for mw_class, form, sec in (
        ("class_i", "MW01", "Cap. 123N s. 30"),
        ("class_ii", "MW03", "Cap. 123N s. 33"),
    ):
        for notice_date, expected_timely, expected_before, expected_short in (
            ("2026-05-09", True, 8, 0),   # threshold + 1 (8 days lead)
            ("2026-05-10", True, 7, 0),   # exact threshold (7 days lead)
            ("2026-05-11", False, 6, 1),  # threshold - 1 (6 days lead)
            ("2026-05-17", False, 0, 7),  # same day as commencement
            ("2026-05-19", False, 0, 9),  # after commencement
        ):
            res = _eval(
                {
                    "mode": "minor_works_simplified",
                    "minor_works_class": mw_class,
                    "is_demolition": False,
                    "commencement_date": "2026-05-17",
                    "pbp_appointed": mw_class == "class_i",
                    "prc_appointed": True,
                    "commencement_notice_date": notice_date,
                }
            )
            assert res["commencement_notice_required"] is True
            assert res["prior_notice_min_days"] == 7
            assert res["commencement_form"] == form
            assert res["commencement_section"] == sec
            assert res["commencement_notice_timely"] is expected_timely
            assert res["commencement_notice_days_before"] == expected_before
            assert res["commencement_notice_days_short"] == expected_short
            assert res["s58_contravention_count"] == (0 if expected_timely else 1)
            assert res["s58_procedural_offence_risk"] is (not expected_timely)
            assert res["s58_max_fine_cents"] == (0 if expected_timely else 5_000_000)

    # All three classes require 14-day post-completion submission (threshold -1 / 0 / +1).
    for mw_class in ("class_i", "class_ii", "class_iii"):
        for sub_date, expected_timely, expected_rem, expected_over in (
            ("2026-06-14", True, 1, 0),   # 13 days after 2026-06-01
            ("2026-06-15", True, 0, 0),   # exact 14th day
            ("2026-06-16", False, 0, 1),  # 15th day (1 day overdue)
        ):
            res = _eval(
                {
                    "mode": "minor_works_simplified",
                    "minor_works_class": mw_class,
                    "is_demolition": False,
                    "commencement_date": "2026-06-01",
                    "pbp_appointed": True,
                    "prc_appointed": True,
                    "completion_date": "2026-06-01",
                    "completion_submission_date": sub_date,
                }
            )
            assert res["completion_submission_window_days"] == 14
            assert res["completion_submission_timely"] is expected_timely
            assert res["completion_days_remaining"] == expected_rem
            assert res["completion_days_overdue"] == expected_over
            assert res["s58_contravention_count"] == (0 if expected_timely else 1)
            assert res["s58_procedural_offence_risk"] is (not expected_timely)


def test_minor_works_cutoff_2010_12_31_and_separate_contravention_counts() -> None:
    pre = _eval(
        {
            "mode": "minor_works_simplified",
            "minor_works_class": "class_i",
            "is_demolition": False,
            "commencement_date": "2010-12-30",
            "pbp_appointed": False,
            "prc_appointed": False,
        }
    )
    on = _eval(
        {
            "mode": "minor_works_simplified",
            "minor_works_class": "class_i",
            "is_demolition": False,
            "commencement_date": "2010-12-31",
            "pbp_appointed": False,
            "prc_appointed": False,
        }
    )
    assert pre["mwcs_in_force"] is False
    assert pre["requires_s14_1_prior_approval_and_consent"] is True
    assert pre["s40_1ab_contravention_count"] == 0
    assert pre["s40_1ab_max_fine_cents"] == 0
    assert "L.N. 118 of 2010; L.N. 119 of 2010" in pre["section_references"]
    assert all("103 of 2010" not in ref for ref in pre["section_references"])

    # Class I missing BOTH PBP & PRC = 2 separate s. 40(1AB) counts (HK$200,000 aggregate).
    assert on["mwcs_in_force"] is True
    assert on["s14aa_simplified_route_available"] is True
    assert on["s40_1ab_contravention_count"] == 2
    assert on["s40_1ab_max_fine_cents"] == 20_000_000

    # Appointment contravention count matrix across classes
    for mw_class, pbp, prc, expected_count in (
        ("class_i", True, True, 0),
        ("class_i", False, True, 1),
        ("class_i", True, False, 1),
        ("class_i", False, False, 2),
        ("class_ii", False, True, 0),
        ("class_ii", True, False, 1),
        ("class_ii", False, False, 1),
        ("class_iii", False, True, 0),
        ("class_iii", True, False, 1),
        ("class_iii", False, False, 1),
    ):
        res = _eval(
            {
                "mode": "minor_works_simplified",
                "minor_works_class": mw_class,
                "is_demolition": False,
                "commencement_date": "2026-06-01",
                "pbp_appointed": pbp,
                "prc_appointed": prc,
            }
        )
        assert res["s40_1ab_contravention_count"] == expected_count
        assert res["appointment_compliant"] is (expected_count == 0)
        assert res["s40_1ab_appointment_offence_risk"] is (expected_count > 0)
        assert res["s40_1ab_max_fine_cents"] == expected_count * 10_000_000

    # Dual Cap. 123N s. 58 breaches (late commencement notice + late completion submission = 2 counts = HK$100,000)
    dual_s58 = _eval(
        {
            "mode": "minor_works_simplified",
            "minor_works_class": "class_ii",
            "is_demolition": True,
            "commencement_date": "2026-05-17",
            "pbp_appointed": False,
            "prc_appointed": True,
            "commencement_notice_date": "2026-05-12",  # 5d lead -> late s. 33
            "completion_date": "2026-06-01",
            "completion_submission_date": "2026-06-18",  # day 17 -> late s. 35
        }
    )
    assert dual_s58["s58_contravention_count"] == 2
    assert dual_s58["s58_procedural_offence_risk"] is True
    assert dual_s58["s58_max_fine_cents"] == 10_000_000


def test_s40_penalties_cutoffs_monotonicity_and_dominance() -> None:
    # Cutoff 2004-12-31 for Ord. No. 15 of 2004 offences
    for cat in ("s40_1aa_ubw_no_approval", "s40_1ba_s24_removal_order", "s40_1b_s26_s27a_s28_order"):
        pre = _eval({"mode": "s40_penalty_ceiling", "offence_category": cat, "offence_date": "2004-12-30", "continuing_days": 1})
        on = _eval({"mode": "s40_penalty_ceiling", "offence_category": cat, "offence_date": "2004-12-31", "continuing_days": 1})
        assert pre["verification_tier"] == "tier1_official_vectors"
        assert pre["lean_theorems"] == []
        assert pre["max_total_fine_cents"] is None
        assert on["verification_tier"] == "tier3_lean4_proved"
        assert on["offence_in_force"] is True
        assert on["max_total_fine_cents"] > 0

    # Cutoff 2010-12-31 for MWCS offences + L.N. 118/119 of 2010 citation check
    for cat in (
        "s40_1bb_s24aa_minor_works_order",
        "s40_1ab_mwcs_failure_to_appoint",
        "s40_2e_mwcs_outside_registration",
        "s40_2g_mwcs_unregistered_execution",
        "cap123n_s58_submission_default",
    ):
        pre = _eval({"mode": "s40_penalty_ceiling", "offence_category": cat, "offence_date": "2010-12-30", "continuing_days": 5})
        on = _eval({"mode": "s40_penalty_ceiling", "offence_category": cat, "offence_date": "2010-12-31", "continuing_days": 5})
        assert pre["offence_in_force"] is False
        assert pre["max_total_fine_cents"] == 0
        assert any("L.N. 118 of 2010; L.N. 119 of 2010" in ref for ref in pre["section_references"])
        assert on["offence_in_force"] is True
        assert on["max_total_fine_cents"] > 0
        assert any("L.N. 118 of 2010; L.N. 119 of 2010" in ref for ref in on["section_references"])

    # Monotonicity in continuing_days & ordering dominance
    for cat in (
        "s40_1aa_ubw_no_approval",
        "s40_1ba_s24_removal_order",
        "s40_1b_s26_s27a_s28_order",
        "s40_1bb_s24aa_minor_works_order",
        "s40_2e_mwcs_outside_registration",
        "s40_2g_mwcs_unregistered_execution",
    ):
        prev = -1
        for d in (0, 1, 2, 10, 365, 36500):
            r = _eval({"mode": "s40_penalty_ceiling", "offence_category": cat, "offence_date": "2026-06-01", "continuing_days": d})
            assert r["max_total_fine_cents"] == r["max_principal_fine_cents"] + r["max_daily_fine_cents"] * d
            assert r["max_total_fine_cents"] >= prev
            prev = r["max_total_fine_cents"]

    for d in (0, 1, 50):
        r1aa = _eval({"mode": "s40_penalty_ceiling", "offence_category": "s40_1aa_ubw_no_approval", "offence_date": "2026-06-01", "continuing_days": d})
        r1ba = _eval({"mode": "s40_penalty_ceiling", "offence_category": "s40_1ba_s24_removal_order", "offence_date": "2026-06-01", "continuing_days": d})
        r1b = _eval({"mode": "s40_penalty_ceiling", "offence_category": "s40_1b_s26_s27a_s28_order", "offence_date": "2026-06-01", "continuing_days": d})
        r1bb = _eval({"mode": "s40_penalty_ceiling", "offence_category": "s40_1bb_s24aa_minor_works_order", "offence_date": "2026-06-01", "continuing_days": d})
        assert r1aa["max_total_fine_cents"] > r1ba["max_total_fine_cents"] > r1b["max_total_fine_cents"] == r1bb["max_total_fine_cents"]


def test_s47_appeal_21d_s44_2_3_stay_and_cap123l_citations() -> None:
    # Notification sent 2026-05-01 -> +21d = 2026-05-22 (Fri, working day).
    for rec, timely, rem, late in (
        ("2026-05-21", True, 1, 0),   # threshold - 1 (day 20)
        ("2026-05-22", True, 0, 0),   # exact threshold (day 21)
        ("2026-05-23", False, 0, 1),  # threshold + 1 (day 22, late!)
    ):
        res = _eval(
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": rec,
            }
        )
        assert res["effective_appeal_deadline"] == "2026-05-22"
        assert res["appeal_timely"] is timely
        assert res["appeal_days_remaining"] == rem
        assert res["appeal_days_late"] == late
        assert res["tribunal_can_extend_s47_window"] is False
        assert res["decision_requires_works"] is True
        assert res["s44_3_emergency_notice_served"] is False
        assert res["order_enforcement_suspended_pending_appeal"] is timely
        assert res["sop_required"] is timely
        assert "Cap. 123 s. 44(2)-(3)" in res["section_references"]
        assert "Cap. 123L s. 13" in res["section_references"]

    # Cap. 123 s. 44(2)(a) & s. 44(3) stay matrix on a timely appeal
    for req_works, emerg, expected_stay in (
        (True, False, True),
        (False, False, False),
        (True, True, False),
        (False, True, False),
    ):
        res = _eval(
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": "2026-05-15",
                "decision_requires_works": req_works,
                "s44_3_emergency_notice_served": emerg,
            }
        )
        assert res["appeal_timely"] is True
        assert res["order_enforcement_suspended_pending_appeal"] is expected_stay

    # Holiday coverage guard step-down outside pinned holiday years (e.g. 2030)
    future = _eval(
        {
            "mode": "appeal_window_s47",
            "notification_sent_date": "2030-05-01",
            "notice_of_appeal_received_date": "2030-05-15",
        }
    )
    assert future["holiday_coverage_complete"] is False
    assert future["verification_tier"] == "tier1_official_vectors"
    assert future["lean_theorems"] == []
    assert "stale_weight_warning" in future


def test_http_422_bad_inputs_and_cross_mode_rejection() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    try:
        bad_payloads: list[dict[str, Any]] = [
            {},
            {"mode": "unknown_mode"},
            # Explicit null rejection (including new Mode 3 optional bools)
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_i",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": True,
                "prc_appointed": True,
                "completion_date": None,
            },
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": "2026-05-10",
                "decision_requires_works": None,
            },
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": "2026-05-10",
                "s44_3_emergency_notice_served": None,
            },
            # Cross-mode field leak
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_i",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": True,
                "prc_appointed": True,
                "decision_requires_works": True,
            },
            # Class III rejects commencement_notice_date
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_iii",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": False,
                "prc_appointed": True,
                "commencement_notice_date": "2026-05-10",
            },
            # completion_submission_date without completion_date
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_iii",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": False,
                "prc_appointed": True,
                "completion_submission_date": "2026-05-20",
            },
            # severe_weather_dates without completion_date in Mode 1
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_i",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": True,
                "prc_appointed": True,
                "severe_weather_dates": ["2026-05-20"],
            },
            # completion_date before commencement_date
            {
                "mode": "minor_works_simplified",
                "minor_works_class": "class_iii",
                "is_demolition": False,
                "commencement_date": "2026-05-17",
                "pbp_appointed": False,
                "prc_appointed": True,
                "completion_date": "2026-05-16",
            },
            # Leading/trailing whitespace & Unicode digits & non-leap Feb 29
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": " 2026-05-01",
                "continuing_days": 0,
            },
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "2026-05-01 ",
                "continuing_days": 0,
            },
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "２０２６-05-01",
                "continuing_days": 0,
            },
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "2025-02-29",
                "continuing_days": 0,
            },
            # Negative / bool / float continuing_days
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "2026-05-01",
                "continuing_days": -1,
            },
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "2026-05-01",
                "continuing_days": True,
            },
            {
                "mode": "s40_penalty_ceiling",
                "offence_category": "s40_1aa_ubw_no_approval",
                "offence_date": "2026-05-01",
                "continuing_days": 1.5,
            },
            # Appeal received before sent / SoP before appeal / > 62 weather dates
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-10",
                "notice_of_appeal_received_date": "2026-05-09",
            },
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": "2026-05-10",
                "statement_of_particulars_date": "2026-05-09",
            },
            {
                "mode": "appeal_window_s47",
                "notification_sent_date": "2026-05-01",
                "notice_of_appeal_received_date": "2026-05-10",
                "severe_weather_dates": ["2026-05-15"] * 63,
            },
        ]
        for idx, payload in enumerate(bad_payloads):
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
            assert resp.status_code == 422, f"Bad payload #{idx} ({payload}) returned {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_facts_clean_room_string_lengths_and_no_dead_keys() -> None:
    doc = json.loads(FACT_FILE.read_text(encoding="utf-8"))

    def _walk_strings(obj: Any) -> None:
        if isinstance(obj, str):
            assert len(obj) <= 300, f"String exceeds 300 chars: {obj!r}"
            assert "103 of 2010" not in obj
        elif isinstance(obj, list):
            for item in obj:
                _walk_strings(item)
        elif isinstance(obj, dict):
            for val in obj.values():
                _walk_strings(val)

    _walk_strings(doc)
    assert "covered_until" not in doc
    assert "coverage_kind" not in doc
