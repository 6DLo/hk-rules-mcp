"""Unit, boundary-sweep, vector, pin, and HTTP 422 tests for `hk_tenancy_cr109_eval` (#176)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap7_tenancy_cr109_forfeiture import LEAN_THEOREMS, TOOL

ROOT = Path(__file__).resolve().parents[2]
FACT_NAME = "cap7_tenancy_cr109_forfeiture.json"

BASE_IV = {
    "tenancy_regime": "part_iv_domestic",
    "agreement_date": "2025-01-31",
    "term_commencement_date": "2025-03-01",
    "claim_amount_cents": 2_500_000,
}

BASE_IVA = {
    "tenancy_regime": "part_iva_sdu",
    "agreement_date": "2026-01-01",
    "term_commencement_date": "2026-02-10",
    "claim_amount_cents": 1_200_000,
}


def test_pin_and_vectors() -> None:
    raw = (ROOT / "facts" / FACT_NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / FACT_NAME).read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)

    vectors = json.loads((ROOT / "vectors/suites" / FACT_NAME).read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 6
    for v in vectors:
        assert v["tool"] == TOOL
        assert v["source_type"] == "clean_room_synthetic"
        res = execute_tool(TOOL, v["input"])
        assert res["ok"] is True
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert res["fact_provenance"][0]["file"] == f"facts/{FACT_NAME}"
        for k, expected in v["expect"].items():
            assert res[k] == expected, (v["id"], k, res[k], expected)


@pytest.mark.parametrize(
    ("agreement_date", "expected_deadline", "late_date"),
    [
        ("2025-01-31", "2025-02-28", "2025-03-01"),
        ("2024-01-31", "2024-02-29", "2024-03-01"),
        ("2026-03-31", "2026-04-30", "2026-05-01"),
        ("2026-12-31", "2027-01-31", "2027-02-01"),
        ("2026-05-15", "2026-06-15", "2026-06-16"),
    ],
)
def test_cr109_one_calendar_month_cliffs(agreement_date: str, expected_deadline: str, late_date: str) -> None:
    on_time = execute_tool(
        TOOL,
        {
            **BASE_IV,
            "agreement_date": agreement_date,
            "term_commencement_date": agreement_date,
            "notice_lodgement_date": expected_deadline,
            "notice_endorsed": False,
        },
    )
    assert on_time["free_deadline_date"] == expected_deadline
    assert on_time["notice_status"] == "on_time"
    assert on_time["notice_overdue_days"] == 0
    assert on_time["notice_fee_cents"] == 0
    assert on_time["can_maintain_rent_action"] is False
    assert on_time["lease_void_for_unendorsed_notice"] is False

    late = execute_tool(
        TOOL,
        {
            **BASE_IV,
            "agreement_date": agreement_date,
            "term_commencement_date": agreement_date,
            "notice_lodgement_date": late_date,
            "notice_endorsed": True,
        },
    )
    assert late["notice_status"] == "late"
    assert late["notice_overdue_days"] == 1
    assert late["notice_fee_cents"] == 31_000
    assert late["criminal_offence_risk"] is False
    assert late["can_maintain_rent_action"] is True
    assert late["lease_void_for_unendorsed_notice"] is False


def test_part_iva_ar2_60d_cliff_and_reasonable_excuse() -> None:
    day60 = execute_tool(TOOL, {**BASE_IVA, "notice_lodgement_date": "2026-04-11", "notice_endorsed": False})
    assert day60["required_form"] == "AR2"
    assert day60["deadline_anchor"] == "term_commencement_date"
    assert day60["free_deadline_date"] == "2026-04-11"
    assert day60["notice_status"] == "on_time"
    assert day60["notice_fee_cents"] == 0
    assert day60["criminal_offence_risk"] is False
    assert day60["can_maintain_rent_action"] is False

    day61 = execute_tool(TOOL, {**BASE_IVA, "notice_lodgement_date": "2026-04-12", "notice_endorsed": True})
    assert day61["notice_status"] == "late"
    assert day61["notice_overdue_days"] == 1
    assert day61["notice_fee_cents"] == 0
    assert day61["criminal_offence_risk"] is True
    assert day61["max_criminal_fine_cents"] == 1_000_000
    assert day61["continuing_daily_fine_cents"] == 20_000
    assert day61["can_maintain_rent_action"] is True

    excused = execute_tool(
        TOOL,
        {
            **BASE_IVA,
            "notice_lodgement_date": "2026-04-12",
            "has_reasonable_excuse_for_late_ar2": True,
        },
    )
    assert excused["criminal_offence_risk"] is False
    assert excused["max_criminal_fine_cents"] == 0
    assert excused["continuing_daily_fine_cents"] == 0


def test_s117_3_forfeiture_and_relief_sweeps() -> None:
    for overdue, expected in ((0, False), (13, False), (14, False), (15, True), (16, True)):
        post = execute_tool(
            TOOL,
            {**BASE_IV, "agreement_date": "2002-12-27", "rent_overdue_days": overdue},
        )
        assert post["s117_3_regime"] == "post_2002_12_27"
        assert post["implied_forfeiture_applies"] is True
        assert post["forfeiture_right_triggered"] is expected
        assert post["relief_min_period_days"] == 7

    pre_no_clause = execute_tool(
        TOOL,
        {
            **BASE_IV,
            "agreement_date": "2002-12-26",
            "term_commencement_date": "2002-12-26",
            "rent_overdue_days": 30,
            "has_express_forfeiture_clause": False,
        },
    )
    assert pre_no_clause["s117_3_regime"] == "pre_2002_12_27"
    assert pre_no_clause["implied_forfeiture_applies"] is False
    assert pre_no_clause["forfeiture_right_triggered"] is False
    assert pre_no_clause["relief_min_period_days"] == 28

    pre_express = execute_tool(
        TOOL,
        {
            **BASE_IV,
            "agreement_date": "2002-12-26",
            "term_commencement_date": "2002-12-26",
            "rent_overdue_days": 15,
            "has_express_forfeiture_clause": True,
            "first_forfeiture_relief_claimed": True,
        },
    )
    assert pre_express["forfeiture_covenant_active"] is True
    assert pre_express["forfeiture_right_triggered"] is True
    assert pre_express["relief_min_period_days"] == 28
    assert pre_express["relief_once_only_warning"] is True


@pytest.mark.parametrize(
    ("claim_cents", "seeks_poss", "expected_forum"),
    [
        (0, False, "small_claims_tribunal"),
        (7_499_999, False, "small_claims_tribunal"),
        (7_500_000, False, "small_claims_tribunal"),
        (7_500_001, False, "district_court"),
        (299_999_999, False, "district_court"),
        (300_000_000, False, "district_court"),
        (300_000_001, False, "court_of_first_instance"),
        (0, True, "lands_tribunal"),
        (7_500_000, True, "lands_tribunal"),
        (300_000_001, True, "lands_tribunal"),
    ],
)
def test_forum_routing_sweeps(claim_cents: int, seeks_poss: bool, expected_forum: str) -> None:
    res = execute_tool(
        TOOL,
        {
            **BASE_IV,
            "claim_amount_cents": claim_cents,
            "seeks_possession_or_forfeiture": seeks_poss,
        },
    )
    assert res["forum"] == expected_forum
    assert res["sct_bars_possession_claim"] is True


@pytest.mark.parametrize(
    "bad_payload",
    [
        {**BASE_IV, "tenancy_regime": "commercial"},
        {**BASE_IV, "agreement_date": "2025-02-29"},
        {**BASE_IV, "agreement_date": "1899-12-31"},
        {**BASE_IV, "claim_amount_cents": -1},
        {**BASE_IV, "claim_amount_cents": True},
        {**BASE_IV, "rent_overdue_days": -1},
        {**BASE_IV, "notice_endorsed": True},
        {**BASE_IV, "notice_lodgement_date": "2025-01-30"},
        {**BASE_IV, "evaluation_date": "2025-01-30"},
        {**BASE_IVA, "term_commencement_date": "2022-01-21"},
        {**BASE_IVA, "notice_lodgement_date": "2026-02-09"},
        {**BASE_IVA, "evaluation_date": "2026-02-09"},
        {**BASE_IV, "unexpected_field": 123},
    ],
)
def test_http_422_bad_inputs(bad_payload: dict) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, (bad_payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
