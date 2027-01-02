"""Unit, boundary-sweep, cross-field, monotonicity, holiday-guard, and HTTP 422 tests for Cap. 227/221/570."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap227_magistrates_summary_bars.json"
TOOL_NAME = "hk_cap227_magistrates_bars_eval"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL_NAME, payload)


def test_all_vectors_pass_and_carry_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["tool"] == TOOL_NAME
        assert vec["source_type"] == "clean_room_synthetic"
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap227_magistrates_summary_bars.json"
        if res.get("holiday_coverage_complete") is False:
            assert res["verification_tier"] == "tier1_official_vectors"
            assert "stale_weight_warning" in res
        else:
            assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) >= 3


def test_s26_summary_bar_sweeps_holidays_and_decoupling() -> None:
    # Default 6m boundary: 2026-01-15 -> 2026-07-15 (governing_date == offence_date allowed)
    for laid, exp_ok, exp_rem, exp_ov in (
        ("2026-07-14", True, 1, 0),
        ("2026-07-15", True, 0, 0),
        ("2026-07-16", False, 0, 1),
    ):
        res = _run(
            {
                "mode": "summary_prosecution_bar",
                "governing_date": "2026-01-15",
                "offence_category": "summary",
                "offence_date": "2026-01-15",
                "information_laid_date": laid,
            }
        )
        assert res["within_time"] is exp_ok
        assert res["time_barred"] is (not exp_ok)
        assert res["days_remaining"] == exp_rem
        assert res["days_overdue"] == exp_ov
        assert res["may_proceed"] is exp_ok
        assert res["holiday_coverage_complete"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"

    # Locked 1823 Gazette holiday rollover automatically applied without caller holiday_dates:
    # 2026-01-01 + 6m = 2026-07-01 (HKSAR Establishment Day) -> rolls to 2026-07-02
    hol_auto = _run(
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-01-01",
            "offence_category": "summary",
            "offence_date": "2026-01-01",
            "information_laid_date": "2026-07-02",
        }
    )
    assert hol_auto["raw_deadline_date"] == "2026-07-01"
    assert hol_auto["effective_deadline_date"] == "2026-07-02"
    assert hol_auto["rollover_days"] == 1
    assert hol_auto["within_time"] is True
    assert hol_auto["holiday_coverage_complete"] is True

    # Non-holiday Saturday does NOT roll over (2026-02-28 is Saturday)
    sat = _run(
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2025-08-31",
            "offence_category": "summary",
            "offence_date": "2025-08-31",
        }
    )
    assert sat["raw_deadline_date"] == "2026-02-28"
    assert sat["effective_deadline_date"] == "2026-02-28"
    assert sat["rollover_days"] == 0
    assert sat["within_time"] is None

    # Pre-1994 date works on Cap. 227 s. 26 (decoupled from Cap. 221 Sch. 8 1994-07-08 floor)
    # and steps down verification_tier outside locked 2025-2027 holiday coverage
    pre94 = _run(
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "1990-01-10",
            "offence_category": "summary",
            "offence_date": "1990-01-10",
        }
    )
    assert pre94["raw_deadline_date"] == "1990-07-10"
    assert pre94["holiday_coverage_complete"] is False
    assert pre94["verification_tier"] == "tier1_official_vectors"
    assert "stale_weight_warning" in pre94

    # Future year outside locked 2025-2027 holiday coverage also steps down honestly
    future = _run(
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2029-01-15",
            "offence_category": "summary",
            "offence_date": "2029-01-15",
            "override_months": 12,
        }
    )
    assert future["raw_deadline_date"] == "2030-01-15"
    assert future["holiday_coverage_complete"] is False
    assert future["verification_tier"] == "tier1_official_vectors"

    # Leap-year Feb 29 clamping (2023-08-31 + 6m -> 2024-02-29)
    leap = _run(
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2023-08-31",
            "offence_category": "summary",
            "offence_date": "2023-08-31",
        }
    )
    assert leap["raw_deadline_date"] == "2024-02-29"
    assert leap["effective_deadline_date"] == "2024-02-29"


def test_cap221_sch8_levels_and_s113c_band_boundaries() -> None:
    expected = (
        (1, 200000),
        (2, 500000),
        (3, 1000000),
        (4, 2500000),
        (5, 5000000),
        (6, 10000000),
    )
    prev_max = 0
    for lvl, max_c in expected:
        assert max_c > prev_max
        prev_max = max_c
        for proposed, exp_ok, exp_ex in (
            (max_c - 1, True, 0),
            (max_c, True, 0),
            (max_c + 1, False, 1),
        ):
            r = _run(
                {
                    "mode": "cap221_fine_level",
                    "governing_date": "2026-06-01",
                    "fine_level": lvl,
                    "proposed_fine_cents": proposed,
                }
            )
            assert r["max_fine_cents"] == max_c
            assert r["fine_within_ceiling"] is exp_ok
            assert r["fine_excess_cents"] == exp_ex
            assert r["verification_tier"] == "tier3_lean4_proved"

    for legacy, exp_lvl in (
        (1, 1),
        (200000, 1),
        (200001, 2),
        (500000, 2),
        (500001, 3),
        (1000000, 3),
        (1000001, 4),
        (2500000, 4),
        (2500001, 5),
        (5000000, 5),
        (5000001, 6),
        (10000000, 6),
    ):
        r = _run(
            {
                "mode": "cap221_fine_level",
                "governing_date": "1994-07-08",
                "legacy_fine_cents": legacy,
            }
        )
        assert r["fine_level"] == exp_lvl
        assert legacy <= r["max_fine_cents"]


def test_cap227_review_appeal_window_sweeps() -> None:
    # Conservative +14d across all three routes (with clear_days_applied & note on ss. 104/105)
    for route, exp_dl, exp_clear, exp_ext, exp_note_present in (
        ("s104_review", "2026-06-15", True, False, True),
        ("s105_case_stated", "2026-06-15", True, False, True),
        ("s113_s114_appeal", "2026-06-15", False, True, False),
    ):
        info = _run(
            {
                "mode": "review_appeal_window",
                "governing_date": "2026-06-01",
                "challenge_route": route,
                "determination_date": "2026-06-01",
            }
        )
        assert info["raw_deadline_date"] == exp_dl
        assert info["clear_days_applied"] is exp_clear
        assert info["extension_permitted"] is exp_ext
        assert (info["deadline_note"] is not None) is exp_note_present
        assert info["within_time"] is None
        assert info["holiday_coverage_complete"] is True

    # +14 vs +15 cliff on s. 104(1)
    on_time = _run(
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-01",
            "challenge_route": "s104_review",
            "determination_date": "2026-06-01",
            "filing_date": "2026-06-15",
        }
    )
    late = _run(
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-01",
            "challenge_route": "s104_review",
            "determination_date": "2026-06-01",
            "filing_date": "2026-06-16",
        }
    )
    assert on_time["within_time"] is True and on_time["may_proceed"] is True
    assert late["within_time"] is False and late["days_overdue"] == 1 and late["may_proceed"] is False

    # Pre-1994 review allowed (decoupled from Cap. 221 Sch. 8) with honest tier step-down
    pre94 = _run(
        {
            "mode": "review_appeal_window",
            "governing_date": "1992-05-01",
            "challenge_route": "s104_review",
            "determination_date": "1992-05-01",
            "filing_date": "1992-05-15",
        }
    )
    assert pre94["raw_deadline_date"] == "1992-05-15"
    assert pre94["holiday_coverage_complete"] is False
    assert pre94["verification_tier"] == "tier1_official_vectors"

    # Sunday rollover: 2026-06-07 + 14d = 2026-06-21 (Sunday) -> 2026-06-22 (Monday)
    sun = _run(
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-07",
            "challenge_route": "s113_s114_appeal",
            "determination_date": "2026-06-07",
            "filing_date": "2026-06-22",
        }
    )
    assert sun["raw_deadline_date"] == "2026-06-21"
    assert sun["effective_deadline_date"] == "2026-06-22"
    assert sun["rollover_days"] == 1
    assert sun["within_time"] is True
    assert sun["may_proceed"] is True

    # s. 113(2) guilty plea matrix
    for pleaded, target, exp_barred in (
        (True, "conviction", True),
        (True, "conviction_and_sentence", True),
        (True, "sentence", False),
        (False, "conviction", False),
        (False, "conviction_and_sentence", False),
        (False, "sentence", False),
    ):
        r = _run(
            {
                "mode": "review_appeal_window",
                "governing_date": "2026-06-30",
                "challenge_route": "s113_s114_appeal",
                "determination_date": "2026-06-01",
                "filing_date": "2026-06-15",
                "pleaded_guilty": pleaded,
                "appeal_target": target,
            }
        )
        assert r["appeal_barred_by_guilty_plea"] is exp_barred
        assert r["may_proceed"] is (not exp_barred)


def test_cap570_escalation_straddle_and_offence_cutoffs() -> None:
    # Straddle test: 2023-10-15 contravention evaluated on governing_date 2023-10-25 stays HK$1,500
    straddle = _run(
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2023-10-25",
            "contravention_date": "2023-10-15",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
            "notice_date": "2023-10-15",
            "payment_date": "2023-10-25",
        }
    )
    assert straddle["regime_applied"] == "cap570_pre_2023_1500_regime"
    assert straddle["total_payable_cents"] == 150000
    assert straddle["holiday_coverage_complete"] is False
    assert straddle["verification_tier"] == "tier1_official_vectors"

    # Cutoff 2023-10-21 vs 2023-10-22 across all three classes
    pre_shop = _run(
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-21",
            "cleanliness_offence_class": "shopfront_obstruction",
            "notice_stage": "magistrate_order",
        }
    )
    post_ind = _run(
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-22",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "magistrate_order",
        }
    )
    post_shop = _run(
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-22",
            "cleanliness_offence_class": "shopfront_obstruction",
            "notice_stage": "magistrate_order",
        }
    )
    post_waste = _run(
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-01-01",
            "contravention_date": "2023-10-22",
            "cleanliness_offence_class": "unlawful_waste_deposition",
            "notice_stage": "magistrate_order",
        }
    )
    assert pre_shop["total_payable_cents"] == 330000
    assert post_ind["total_payable_cents"] == 630000
    assert post_shop["total_payable_cents"] == 1230000
    assert post_waste["total_payable_cents"] == 1230000
    assert "Cap. 228 s. 4A" in post_shop["statutory_citation"]
    assert "Cap. 354 s. 16A" in post_waste["statutory_citation"]

    # Form 2 10-day window boundary (notice 2026-06-01 -> deadline 2026-06-11)
    for pay, exp_ok, exp_rem, exp_ov in (
        ("2026-06-10", True, 1, 0),
        ("2026-06-11", True, 0, 0),
        ("2026-06-12", False, 0, 1),
    ):
        r = _run(
            {
                "mode": "fixed_penalty_escalation",
                "governing_date": "2026-06-01",
                "contravention_date": "2026-06-01",
                "cleanliness_offence_class": "individual_cleanliness",
                "notice_stage": "form2_demand",
                "notice_date": "2026-06-01",
                "payment_date": pay,
            }
        )
        assert r["statutory_days"] == 10
        assert r["within_time"] is exp_ok
        assert r["days_remaining"] == exp_rem
        assert r["days_overdue"] == exp_ov
        assert r["holiday_coverage_complete"] is True


@pytest.mark.parametrize(
    "payload",
    [
        # Pre-1994-07-08 governing date on cap221_fine_level
        {
            "mode": "cap221_fine_level",
            "governing_date": "1994-07-07",
            "fine_level": 1,
        },
        # Explicit null on non-nullable field
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "proposed_fine_cents": None,
        },
        # Empty holiday_dates list in non-date mode (cap221_fine_level)
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "holiday_dates": [],
        },
        # Empty holiday_dates list in indictable mode
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-06-01",
            "offence_category": "indictable_or_either_way",
            "offence_date": "2026-01-01",
            "holiday_dates": [],
        },
        # Empty severe_weather_dates list in magistrate_order
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "magistrate_order",
            "severe_weather_dates": [],
        },
        # Both fine_level and legacy_fine_cents
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "legacy_fine_cents": 100000,
        },
        # Neither fine_level nor legacy_fine_cents
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
        },
        # Whitespace ISO date
        {
            "mode": "summary_prosecution_bar",
            "governing_date": " 2026-06-01",
            "offence_category": "summary",
            "offence_date": "2026-01-01",
        },
        # Override on indictable
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-06-01",
            "offence_category": "indictable_or_either_way",
            "offence_date": "2026-01-01",
            "override_months": 12,
        },
        # Extension requested on s. 104 review
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-30",
            "challenge_route": "s104_review",
            "determination_date": "2026-06-01",
            "filing_date": "2026-06-20",
            "extension_granted": True,
        },
        # Half guilty-plea pair
        {
            "mode": "review_appeal_window",
            "governing_date": "2026-06-30",
            "challenge_route": "s113_s114_appeal",
            "determination_date": "2026-06-01",
            "pleaded_guilty": True,
        },
        # Cap. 570 pre-2003-06-26 contravention_date
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2003-06-25",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
        },
        # Shopfront obstruction (Cap. 228 s. 4A) pre-2016-09-24
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2016-09-23",
            "cleanliness_offence_class": "shopfront_obstruction",
            "notice_stage": "form1_initial",
        },
        # Unlawful waste deposition (Cap. 354 s. 16A) pre-2023-10-22
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "contravention_date": "2023-10-21",
            "cleanliness_offence_class": "unlawful_waste_deposition",
            "notice_stage": "form1_initial",
        },
        # Missing contravention_date in fixed_penalty_escalation
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
        },
        # notice_date on magistrate_order
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "magistrate_order",
            "notice_date": "2026-06-01",
        },
        # payment_date without notice_date
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
            "payment_date": "2026-06-10",
        },
        # Too many holiday_dates (> 31)
        {
            "mode": "summary_prosecution_bar",
            "governing_date": "2026-08-01",
            "offence_category": "summary",
            "offence_date": "2026-01-01",
            "holiday_dates": ["2026-01-01"] * 32,
        },
        # Invalid / over-limit holiday_dates and severe_weather_dates when notice_date is omitted
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
            "holiday_dates": ["2026-01-01"] * 32,
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form1_initial",
            "holiday_dates": "not-a-list",
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form2_demand",
            "holiday_dates": ["NOT-A-DATE"],
        },
        {
            "mode": "fixed_penalty_escalation",
            "governing_date": "2026-06-30",
            "contravention_date": "2026-06-01",
            "cleanliness_offence_class": "individual_cleanliness",
            "notice_stage": "form2_demand",
            "severe_weather_dates": [12345],
        },
        # Unknown key
        {
            "mode": "cap221_fine_level",
            "governing_date": "2026-06-01",
            "fine_level": 1,
            "bogus_field": 1,
        },
    ],
)
def test_http_422_bad_inputs(payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
        assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
