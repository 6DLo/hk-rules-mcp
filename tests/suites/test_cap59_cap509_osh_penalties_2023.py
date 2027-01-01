"""Unit, boundary-sweep, and HTTP 422 tests for Cap. 59 FIUO & Cap. 509 OSH 2023 Penalty Overhaul."""

from __future__ import annotations

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap59_cap509_osh_penalties_2023 import (
    CAP59_OSH_LEAN_THEOREMS,
    FACT_FILE,
    OFFENCE_CATEGORIES,
    ORDINANCES,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap59_cap509_osh_penalties_2023.json"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "ordinance": "cap59_fiuo",
        "offence_category": "employer_general_duty",
        "offence_date": "2024-06-01",
    }
    payload.update(overrides)
    return payload


def test_all_vectors_pass() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["lean_theorems"] == list(CAP59_OSH_LEAN_THEOREMS)
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} field {key}: got {res[key]!r}, expected {expected!r}"


def test_facts_no_dead_keys_and_pin_clean() -> None:
    raw = (REPO_ROOT / FACT_FILE).read_bytes()
    pin_path = REPO_ROOT / "facts" / "pins" / "cap59_cap509_osh_penalties_2023.json"
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    assert len(raw) <= 16_384
    assert b"\r\n" not in raw
    assert pin["file"] == FACT_FILE
    assert pin["bytes"] == len(raw)
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://")
    facts = json.loads(raw.decode("utf-8"))
    assert facts["effective_date"] == "2023-04-28"
    assert facts["summary_limitation_months_pre_2023"] == 6
    assert facts["summary_limitation_months_post_2023"] == 9
    assert len(facts["penalties_pre_2023"]) == 4
    assert len(facts["penalties_post_2023"]) == 4


def test_wilful_and_cap59_notice_note_boundaries() -> None:
    for ord_slug in ORDINANCES:
        non_wilful = execute_tool(
            TOOL,
            _base(
                ordinance=ord_slug,
                offence_category="employer_general_duty",
                offence_date="2024-06-01",
                prosecution_mode="indictment",
                wilful_or_reckless=False,
            ),
        )
        assert non_wilful["max_fine_cents"] == 1_000_000_000
        assert non_wilful["max_imprisonment_months"] == 0
        assert non_wilful["turnover_consideration_required"] is True

        wilful = execute_tool(
            TOOL,
            _base(
                ordinance=ord_slug,
                offence_category="employer_general_duty",
                offence_date="2024-06-01",
                prosecution_mode="indictment",
                wilful_or_reckless=True,
            ),
        )
        assert wilful["max_fine_cents"] == 1_000_000_000
        assert wilful["max_imprisonment_months"] == 24
        assert wilful["turnover_consideration_required"] is True

    emp_pre_nw = execute_tool(
        TOOL,
        _base(
            ordinance="cap59_fiuo",
            offence_category="employee_general_duty",
            offence_date="2023-04-27",
            wilful_or_reckless=False,
        ),
    )
    assert emp_pre_nw["max_fine_cents"] == 2_500_000
    assert emp_pre_nw["max_imprisonment_months"] == 0

    emp_pre_w = execute_tool(
        TOOL,
        _base(
            ordinance="cap59_fiuo",
            offence_category="employee_general_duty",
            offence_date="2023-04-27",
            wilful_or_reckless=True,
        ),
    )
    assert emp_pre_w["max_fine_cents"] == 5_000_000
    assert emp_pre_w["max_imprisonment_months"] == 6

    notice_cap59 = execute_tool(
        TOOL,
        _base(ordinance="cap59_fiuo", offence_category="improvement_notice", offence_date="2024-06-01"),
    )
    assert any("Cap. 509 ss. 9-10" in n for n in notice_cap59["notes"])


def test_2023_04_28_cutoff_sweep_all_ordinances_and_categories() -> None:
    cutoff = date(2023, 4, 28)
    for delta, expected_regime, expected_months in [
        (-1, "pre_2023_legacy_regime", 6),
        (0, "post_2023_overhaul_regime", 9),
        (1, "post_2023_overhaul_regime", 9),
    ]:
        d = (cutoff + timedelta(days=delta)).isoformat()
        for ord_slug in ORDINANCES:
            for cat in OFFENCE_CATEGORIES:
                res = execute_tool(TOOL, _base(ordinance=ord_slug, offence_category=cat, offence_date=d))
                assert res["regime_applied"] == expected_regime
                assert res["summary_limitation_months"] == expected_months
                assert res["verification_tier"] == "tier3_lean4_proved"

    # Strict monotonicity across the cutoff for every (ordinance, category, mode)
    for ord_slug in ORDINANCES:
        for cat in OFFENCE_CATEGORIES:
            for mode in ("summary", "indictment"):
                pre = execute_tool(
                    TOOL,
                    _base(ordinance=ord_slug, offence_category=cat, offence_date="2023-04-27", prosecution_mode=mode),
                )
                post = execute_tool(
                    TOOL,
                    _base(ordinance=ord_slug, offence_category=cat, offence_date="2023-04-28", prosecution_mode=mode),
                )
                assert post["max_fine_cents"] > pre["max_fine_cents"]


def test_summary_bar_boundary_sweep() -> None:
    # 2023-04-28 + 9m = 2024-01-28
    dl = date(2024, 1, 28)
    for delta, barred, rem, ovd in [(-1, False, 1, 0), (0, False, 0, 0), (1, True, 0, 1)]:
        p = (dl + timedelta(days=delta)).isoformat()
        res = execute_tool(TOOL, _base(offence_date="2023-04-28", prosecution_commenced_date=p))
        assert res["summary_prosecution_deadline"] == "2024-01-28"
        assert res["prosecution_time_barred"] is barred
        assert res["days_remaining_to_prosecute"] == rem
        assert res["days_overdue_to_prosecute"] == ovd

    # Pre-2023: 2023-04-27 + 6m = 2023-10-27
    dl_pre = date(2023, 10, 27)
    for delta, barred, rem, ovd in [(-1, False, 1, 0), (0, False, 0, 0), (1, True, 0, 1)]:
        p = (dl_pre + timedelta(days=delta)).isoformat()
        res = execute_tool(TOOL, _base(offence_date="2023-04-27", prosecution_commenced_date=p))
        assert res["summary_prosecution_deadline"] == "2023-10-27"
        assert res["prosecution_time_barred"] is barred
        assert res["days_remaining_to_prosecute"] == rem
        assert res["days_overdue_to_prosecute"] == ovd


def test_cap282_reporting_boundary_sweep() -> None:
    acc = date(2024, 7, 1)
    for sev, win, form in [
        ("fatal", 7, "Form 2"),
        ("non_fatal_gt_3_days", 14, "Form 2"),
        ("non_fatal_le_3_days", 14, "Form 2B"),
    ]:
        dl = acc + timedelta(days=win)
        for delta, late, rem, ovd in [(-1, False, 1, 0), (0, False, 0, 0), (1, True, 0, 1)]:
            nf = (dl + timedelta(days=delta)).isoformat()
            res = execute_tool(
                TOOL,
                _base(
                    offence_date="2024-07-01",
                    accident_severity=sev,
                    accident_date=acc.isoformat(),
                    notice_filed_date=nf,
                ),
            )
            assert res["cap282_window_days"] == win
            assert res["cap282_required_form"] == form
            assert res["cap282_reporting_deadline"] == dl.isoformat()
            assert res["cap282_reporting_late"] is late
            assert res["cap282_days_remaining"] == rem
            assert res["cap282_days_overdue"] == ovd
            assert res["cap282_max_fine_cents"] == 5_000_000


def test_suspension_notice_continuing_days_boundary() -> None:
    for days in (0, 1, 3650):
        res = execute_tool(
            TOOL,
            _base(
                ordinance="cap509_osho",
                offence_category="suspension_notice",
                offence_date="2024-05-01",
                continuing_breach_days=days,
            ),
        )
        assert res["continuing_fine_accrued_cents"] == days * 10_000_000
        assert res["total_max_fine_cents"] == 100_000_000 + days * 10_000_000


@pytest.mark.parametrize(
    "bad_payload",
    [
        _base(ordinance="cap57_eo"),
        _base(offence_category="unknown"),
        _base(prosecution_mode="appeal"),
        _base(offence_date="2024-02-30"),
        _base(offence_date=" 2024-06-01"),
        _base(offence_date="2024-06-01 "),
        _base(offence_date="2024-06-01\u00a0"),
        _base(offence_date="1899-12-31"),
        _base(offence_date="2101-01-01"),
        _base(prosecution_commenced_date="2024-05-31"),  # precedes offence_date
        _base(prosecution_commenced_date="2024-07-01 "),
        _base(wilful_or_reckless="yes"),
        _base(continuing_breach_days=-1),
        _base(continuing_breach_days=3651),
        _base(continuing_breach_days=True),
        _base(accident_severity="minor"),
        _base(accident_date="2024-06-01"),  # requires accident_severity != none
        _base(notice_filed_date="2024-06-05"),  # requires accident_severity != none
        _base(accident_severity="fatal", accident_date="2024-06-10", notice_filed_date="2024-06-09"),
        _base(accident_severity="fatal", notice_filed_date="2024-05-31"),  # precedes default offence_date
        _base(extra_field="boom"),
        _base(offence_date=None),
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
