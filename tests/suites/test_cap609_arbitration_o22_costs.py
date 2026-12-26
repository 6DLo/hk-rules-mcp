"""Unit, boundary-sweep, pin/vector, and HTTP 422 tests for Cap. 609 & RHC/RDC Order 22 (#365)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Collection
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool, load_holidays
from hk_rules_mcp.rules.cap609_arbitration_o22_costs import (
    ACTION_TYPES,
    ARB_LEAN_THEOREMS,
    COURT_FILING_ACTIONS,
    O22_LEAN_THEOREMS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
FACT_PATH = REPO_ROOT / "facts" / "cap609_arbitration_o22_costs.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap609_arbitration_o22_costs.json"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap609_arbitration_o22_costs.json"


def _roll_court(raw: date, is_court: bool, holidays: Collection[str]) -> tuple[date, int]:
    if not is_court:
        return raw, 0
    cur = raw
    steps = 0
    while cur.weekday() >= 5 or cur.isoformat() in holidays:
        cur += timedelta(days=1)
        steps += 1
    return cur, steps


def _assert_422(payload: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, payload)
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_fact_pin_and_clean_room_constraints() -> None:
    raw = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap609"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"

    doc = json.loads(raw.decode("utf-8"))
    assert "covered_until" not in doc
    assert "coverage_kind" not in doc


def test_all_vectors_pass() -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 14
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"]
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: field {key!r} expected {expected!r}, got {res[key]!r}"


@pytest.mark.parametrize(
    ("action_type", "expected_days", "expected_ref"),
    [
        ("challenge_arbitrator_tribunal", 15, "Cap. 609 s. 26 (Art. 13(2))"),
        ("challenge_arbitrator_court", 30, "Cap. 609 s. 26 (Art. 13(3))"),
        ("challenge_jurisdiction_court", 30, "Cap. 609 s. 34 (Art. 16(3))"),
        ("award_correction_additional", 30, "Cap. 609 s. 69 (Art. 33)"),
        ("set_aside_enforcement_order", 14, "Cap. 4A O. 73 r. 10(6)"),
        ("sch2_question_of_law_appeal", 30, "Cap. 609 Sch. 2 s. 6; Cap. 4A O. 73 r. 5(2)"),
    ],
)
def test_arbitration_deadline_boundary_sweeps(
    action_type: str, expected_days: int, expected_ref: str
) -> None:
    holidays = load_holidays()
    event = date(2026, 3, 15)
    raw_dl = event + timedelta(days=expected_days)
    is_court = action_type in COURT_FILING_ACTIONS
    eff_dl, exp_roll = _roll_court(raw_dl, is_court, holidays)
    for delta, exp_on_time, exp_rem in ((-1, True, 1), (0, True, 0), (1, False, -1)):
        filing = eff_dl + timedelta(days=delta)
        payload: dict[str, Any] = {
            "mode": "arbitration_deadlines",
            "action_type": action_type,
            "event_date": event.isoformat(),
            "filing_date": filing.isoformat(),
        }
        if action_type == "sch2_question_of_law_appeal":
            payload["sch2_opted_in"] = True
        res = execute_tool(TOOL, payload)
        assert res["available"] is True
        assert res["court_filing"] is is_court
        assert res["statutory_ref"] == expected_ref
        assert res["limit_value"] == expected_days
        assert res["limit_unit"] == "days"
        assert res["raw_deadline_date"] == raw_dl.isoformat()
        assert res["deadline_date"] == eff_dl.isoformat()
        assert res["rollover_days"] == exp_roll
        assert res["on_time"] is exp_on_time
        assert res["days_remaining_or_overdue"] == exp_rem
        assert res["lean_theorems"] == list(ARB_LEAN_THEOREMS)


@pytest.mark.parametrize(
    ("event_iso", "raw_iso", "eff_iso", "roll_days"),
    [
        ("2025-11-28", "2026-02-28", "2026-03-02", 2),  # Sat -> Mon
        ("2025-11-29", "2026-02-28", "2026-03-02", 2),
        ("2025-11-30", "2026-02-28", "2026-03-02", 2),
        ("2027-11-30", "2028-02-29", "2028-02-29", 0),  # Tue (leap day, outside holiday coverage -> still Tue)
        ("2026-01-31", "2026-04-30", "2026-04-30", 0),  # Thu
        ("2026-05-31", "2026-08-31", "2026-08-31", 0),  # Mon
        ("2026-10-31", "2027-01-31", "2027-02-01", 1),  # Sun -> Mon
    ],
)
def test_set_aside_award_three_calendar_months_clamping_and_rollover(
    event_iso: str, raw_iso: str, eff_iso: str, roll_days: int
) -> None:
    dl = date.fromisoformat(eff_iso)
    for delta, exp_on_time in ((-1, True), (0, True), (1, False)):
        res = execute_tool(
            TOOL,
            {
                "mode": "arbitration_deadlines",
                "action_type": "set_aside_award",
                "event_date": event_iso,
                "filing_date": (dl + timedelta(days=delta)).isoformat(),
            },
        )
        assert res["limit_value"] == 3
        assert res["limit_unit"] == "months"
        assert res["raw_deadline_date"] == raw_iso
        assert res["deadline_date"] == eff_iso
        assert res["rollover_days"] == roll_days
        assert res["on_time"] is exp_on_time
        assert res["days_remaining_or_overdue"] == -delta


def test_court_holiday_rollover_vs_tribunal_non_rollover() -> None:
    # 2026-04-01 + 30 days = 2026-05-01 (Labour Day Friday) -> Sat 2026-05-02 -> Sun 2026-05-03 -> Mon 2026-05-04
    court_res = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "challenge_arbitrator_court",
            "event_date": "2026-04-01",
            "filing_date": "2026-05-04",
        },
    )
    assert court_res["raw_deadline_date"] == "2026-05-01"
    assert court_res["deadline_date"] == "2026-05-04"
    assert court_res["rollover_days"] == 3
    assert court_res["on_time"] is True

    # Same date for tribunal submission stays on 2026-05-01.
    trib_res = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "award_correction_additional",
            "event_date": "2026-04-01",
            "filing_date": "2026-05-04",
        },
    )
    assert trib_res["raw_deadline_date"] == "2026-05-01"
    assert trib_res["deadline_date"] == "2026-05-01"
    assert trib_res["rollover_days"] == 0
    assert trib_res["on_time"] is False
    assert trib_res["days_remaining_or_overdue"] == -3


def test_sch2_opt_in_gate() -> None:
    res = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "sch2_question_of_law_appeal",
            "event_date": "2026-05-01",
            "filing_date": "2026-05-10",
        },
    )
    assert res["available"] is False
    assert res["deadline_date"] is None
    assert res["raw_deadline_date"] is None
    assert res["on_time"] is None
    assert res["days_remaining_or_overdue"] is None
    assert res["reason_code"] == "sch2_not_opted_in"
    assert any("ss. 100/101" in n for n in res["notes"])


def test_o22_threshold_sweeps_and_monotonicity() -> None:
    # 28-day court leave boundary + null latest_acceptance_date when < 28
    for days_before, exp_leave, exp_date in ((27, True, None), (28, False, "2026-04-29"), (29, False, "2026-04-29")):
        res = execute_tool(
            TOOL,
            {
                "mode": "sanctioned_offer_o22",
                "offeror": "plaintiff_offer",
                "offer_date": "2026-04-01",
                "offer_cents": 50_000_000,
                "judgment_cents": 50_000_000,
                "days_before_trial": days_before,
            },
        )
        assert res["court_leave_required_to_accept"] is exp_leave
        assert res["latest_acceptance_date"] == exp_date
        assert res["sanctioned_payment_required"] is False
        assert res["lean_theorems"] == list(O22_LEAN_THEOREMS)

    # Plaintiff offer (HK O. 22 r. 24(1)): strictly greater (>)!
    offer = 100_000_000
    for judg, exp_trig in ((offer - 1, False), (offer, False), (offer + 1, True)):
        res = execute_tool(
            TOOL,
            {
                "mode": "sanctioned_offer_o22",
                "offeror": "plaintiff_offer",
                "court": "high_court",
                "offer_date": "2026-04-01",
                "offer_cents": offer,
                "judgment_cents": judg,
                "days_before_trial": 40,
                "judgment_rate_bps": 800,
                "days_post_expiry": 180,
                "costs_principal_cents": 15_000_000,
            },
        )
        assert res["triggered"] is exp_trig
        assert res["indemnity_costs_eligible"] is exp_trig
        if exp_trig:
            assert res["enhanced_rate_bps_cap"] == 1800
            exp_j = (judg * 1800 * 180) // (10_000 * 365)
            exp_c = (15_000_000 * 1800 * 180) // (10_000 * 365)
            assert res["enhanced_interest_on_judgment_cents"] == exp_j
            assert res["enhanced_interest_on_costs_cents"] == exp_c
            assert res["total_enhanced_interest_ceiling_cents"] == exp_j + exp_c
        else:
            assert res["enhanced_rate_bps_cap"] == 0
            assert res["total_enhanced_interest_ceiling_cents"] == 0

    # Defendant offer (HK O. 22 r. 23(1)): <=
    for judg, exp_trig in ((offer - 1, True), (offer, True), (offer + 1, False)):
        res = execute_tool(
            TOOL,
            {
                "mode": "sanctioned_offer_o22",
                "offeror": "defendant_offer",
                "court": "district_court",
                "offer_date": "2026-04-01",
                "offer_cents": offer,
                "judgment_cents": judg,
                "days_before_trial": 40,
                "judgment_rate_bps": 800,
                "days_post_expiry": 180,
                "costs_principal_cents": 15_000_000,
            },
        )
        assert res["statutory_ref"] == "Cap. 336H O. 22 r. 23"
        assert res["sanctioned_payment_required"] is True
        assert res["triggered"] is exp_trig
        assert res["enhanced_interest_on_judgment_cents"] == 0
        if exp_trig:
            exp_c = (15_000_000 * 1800 * 180) // (10_000 * 365)
            assert res["enhanced_interest_on_costs_cents"] == exp_c
            assert res["total_enhanced_interest_ceiling_cents"] == exp_c
        else:
            assert res["enhanced_interest_on_costs_cents"] == 0

    # Interest pushes comparison_judgment_cents strictly above offer, while r. 24(2) uses principal only
    r_int = execute_tool(
        TOOL,
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-04-01",
            "offer_cents": offer,
            "judgment_cents": offer,
            "judgment_interest_cents": 1,
            "days_before_trial": 40,
            "judgment_rate_bps": 800,
            "days_post_expiry": 365,
        },
    )
    assert r_int["comparison_judgment_cents"] == offer + 1
    assert r_int["triggered"] is True
    assert r_int["enhanced_interest_on_judgment_cents"] == (offer * 1800 * 365) // (10_000 * 365)

    # Monotonicity in days_post_expiry
    prev = -1
    for d in (0, 1, 30, 180, 365, 730):
        res = execute_tool(
            TOOL,
            {
                "mode": "sanctioned_offer_o22",
                "offeror": "plaintiff_offer",
                "offer_date": "2026-04-01",
                "offer_cents": 10_000_000,
                "judgment_cents": 20_000_000,
                "days_before_trial": 30,
                "days_post_expiry": d,
                "costs_principal_cents": 5_000_000,
            },
        )
        assert res["total_enhanced_interest_ceiling_cents"] >= prev
        prev = res["total_enhanced_interest_ceiling_cents"]


def test_http_422_bad_inputs() -> None:
    bad_payloads: list[dict[str, Any]] = [
        {"mode": "invalid_mode"},
        {"mode": "arbitration_deadlines", "action_type": "unknown", "event_date": "2026-03-01"},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": "2011-05-31"},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": "2026-03-01 "},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": " 2026-03-01"},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": "2026-3-1"},
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-10",
            "filing_date": "2026-03-09",
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "challenge_arbitrator_court",
            "event_date": "2026-03-10",
            "art33_disposal_date": "2026-03-20",
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-10",
            "art33_disposal_date": "2026-03-09",
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-10",
            "offer_cents": 100,
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-10",
            "filing_date": None,
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2009-04-01",
            "offer_cents": 100,
            "judgment_cents": 100,
            "days_before_trial": 30,
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-01",
            "offer_cents": -1,
            "judgment_cents": 100,
            "days_before_trial": 30,
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-01",
            "offer_cents": 100,
            "judgment_cents": 100,
            "judgment_interest_cents": -1,
            "days_before_trial": 30,
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-01",
            "offer_cents": 100,
            "judgment_cents": 100,
            "days_before_trial": 30,
            "action_type": "set_aside_award",
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-10 ",
            "offer_cents": 100,
            "judgment_cents": 100,
            "days_before_trial": 30,
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-01",
            "offer_cents": 100,
            "judgment_cents": 100,
            "days_before_trial": -1,
        },
    ]
    assert len(ACTION_TYPES) == 7
    for payload in bad_payloads:
        _assert_422(payload)


def test_statutory_boundary_and_default_rate_notes() -> None:
    sa = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-01",
        },
    )
    assert any("Cap. 4A O. 3 r. 4" in n and "Cap. 1 s. 71(1A)" in n for n in sa["notes"])
    assert any("[2022] HKCFI 1397" in n for n in sa["notes"])
    assert any("Sch. 3 s. 1" in n for n in sa["notes"])
    assert any("art33_disposal_date" in n for n in sa["notes"])

    enf = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_enforcement_order",
            "event_date": "2026-03-01",
        },
    )
    assert any("outside Hong Kong" in n for n in enf["notes"])
    assert any("[2018] HKCFA 12" in n for n in enf["notes"])

    sch2 = execute_tool(
        TOOL,
        {
            "mode": "arbitration_deadlines",
            "action_type": "sch2_question_of_law_appeal",
            "event_date": "2026-03-01",
            "sch2_opted_in": True,
        },
    )
    assert any("made and served" in n for n in sch2["notes"])

    o22_def = execute_tool(
        TOOL,
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "defendant_offer",
            "offer_date": "2026-04-01",
            "offer_cents": 100_000,
            "judgment_cents": 100_000,
            "days_before_trial": 14,
        },
    )
    assert any("Cap. 4 s. 49(1)(b)" in n for n in o22_def["notes"])
    assert any("O. 22 rr. 15-16" in n for n in o22_def["notes"])
    assert any("excluding interest" in n and "latest acceptance date" in n for n in o22_def["notes"])
    assert any("sanctioned payment" in n and "O. 22 r. 3(2) and r. 2(4)" in n for n in o22_def["notes"])

    o22_explicit = execute_tool(
        TOOL,
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-04-01",
            "offer_cents": 100_000,
            "judgment_cents": 100_001,
            "days_before_trial": 30,
            "judgment_rate_bps": 800,
        },
    )
    assert not any("Cap. 4 s. 49(1)(b)" in n for n in o22_explicit["notes"])
    assert any("strictly >" in n for n in o22_explicit["notes"])
