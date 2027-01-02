"""Unit, boundary-sweep, holiday-rollover, Sch. 35 transition, and HTTP 422 tests for Cap. 112 dispute procedure."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_objection_appeal_s64_s66 import MAX_WEATHER_DATES, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_objection_appeal_s64_s66.json"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL, payload)


def _base_s64(**overrides: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "mode": "s64_objection",
        "notice_date": "2026-03-04",
        "filing_date": "2026-04-08",
        "is_estimated_s59_3": False,
        "return_enclosed": False,
        "grounds_stated_precisely": True,
        "reasonable_cause": False,
    }
    d.update(overrides)
    return d


def _base_s66(**overrides: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "mode": "s66_bor_appeal",
        "determination_date": "2026-11-25",
        "appeal_date": "2026-12-28",
        "has_determination_copy": True,
        "has_reasons_and_facts": True,
        "has_grounds_statement": True,
        "served_on_commissioner": True,
        "reasonable_cause": False,
    }
    d.update(overrides)
    return d


def _base_s70a(**overrides: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "mode": "s70a_error_claim",
        "year_of_assessment": "2019/20",
        "notice_served_date": "2020-09-01",
        "claim_date": "2026-03-31",
        "error_kind": "return_error_or_omission",
        "matches_prevailing_practice": False,
    }
    d.update(overrides)
    return d


def _base_s82b(**overrides: Any) -> dict[str, Any]:
    d: dict[str, Any] = {
        "mode": "s82b_penalty_appeal",
        "imminent_departure_s82a_4a": False,
        "notice_of_intention_date": "2026-03-01",
        "representation_due_date": "2026-03-22",
        "has_intention_notice_copy": True,
        "submitted_representations": True,
        "has_written_reps_copy": True,
        "additional_tax_notice_date": "2026-05-06",
        "appeal_date": "2026-06-06",
        "has_assessment_notice_copy": True,
        "has_grounds_statement": True,
        "served_on_commissioner": True,
        "reasonable_cause": False,
    }
    d.update(overrides)
    return d


def test_all_vectors_pass_with_provenance_and_unique_ids() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen
        seen.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = _run(vec["input"])
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']} key {k}: {res[k]!r} != {expected!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap112_objection_appeal_s64_s66.json"


def test_s64_deadline_and_grounds_sweeps() -> None:
    for filing, exp_in_time, exp_out in (
        ("2026-04-07", True, "valid_in_time"),
        ("2026-04-08", True, "valid_in_time"),
        ("2026-04-09", False, "out_of_time_final_s70"),
    ):
        res = _run(_base_s64(filing_date=filing))
        assert res["in_time"] is exp_in_time
        assert res["outcome"] == exp_out
    assert _run(_base_s64(filing_date="2026-04-09", reasonable_cause=True))["outcome"] == "late_extension_discretionary"
    assert _run(_base_s64(grounds_stated_precisely=False))["outcome"] == "invalid_missing_precise_grounds"
    assert _run(_base_s64(is_estimated_s59_3=True, return_enclosed=True))["outcome"] == "valid_in_time"
    assert _run(_base_s64())["related_tool"] == "hk_provisional_tax_holdover_eval"
    r_uncov = _run(_base_s64(notice_date="2024-06-01", filing_date="2024-06-15"))
    assert r_uncov["holiday_coverage_complete"] is False
    assert r_uncov["verification_tier"] == "tier1_official_vectors"
    assert r_uncov["lean_theorems"] == []


def test_s66_sch35_2016_reform_and_1994_floor_sweeps() -> None:
    # Pre-2016 determination with post-2016 appeal -> post-2016 HK$25k + leave-to-appeal
    r_cross = _run(_base_s66(determination_date="2016-03-31", appeal_date="2016-04-01"))
    assert r_cross["post_2016_bor_reform"] is True
    assert r_cross["bor_costs_cap_cents"] == 2500000
    assert r_cross["s69_appeal_regime"] == "leave_to_appeal_cfi_1m_ca_14d"

    # Pre-2016 appeal with missing bor_decision_date -> fail closed (null + tier1)
    r_miss = _run(_base_s66(determination_date="2016-03-01", appeal_date="2016-03-31"))
    assert r_miss["post_2016_bor_reform"] is None
    assert r_miss["bor_costs_cap_cents"] is None
    assert r_miss["s69_appeal_regime"] == "indeterminate_missing_bor_decision_date"
    assert r_miss["verification_tier"] == "tier1_official_vectors"

    # Pre-2016 appeal + post-2016 decision -> HK$25k + leave-to-appeal
    r_dec_post = _run(_base_s66(determination_date="2016-03-01", appeal_date="2016-03-31", bor_decision_date="2016-04-01"))
    assert r_dec_post["post_2016_bor_reform"] is True
    assert r_dec_post["bor_costs_cap_cents"] == 2500000

    # Pre-2016 decision with vs without pre-cutoff case-stated application
    r_cs = _run(
        _base_s66(
            determination_date="2015-10-01",
            appeal_date="2015-10-20",
            bor_decision_date="2016-03-31",
            case_stated_applied_before_2016_04_01=True,
        )
    )
    assert r_cs["bor_costs_cap_cents"] == 500000
    assert r_cs["s69_appeal_regime"] == "case_stated_pre_2016"
    r_trans = _run(
        _base_s66(
            determination_date="2015-10-01",
            appeal_date="2015-10-20",
            bor_decision_date="2016-03-31",
            case_stated_applied_before_2016_04_01=False,
        )
    )
    assert r_trans["bor_costs_cap_cents"] == 500000
    assert r_trans["s69_appeal_regime"] == "leave_to_appeal_sch35_transitional"
    assert r_trans["s69_ca_refusal_window_days"] == 14

    # 1994 floor: 1993-12-31 unverified costs cap -> None + tier1; 1994-01-01 -> HK$5k
    r_pre94 = _run(_base_s66(determination_date="1993-10-01", appeal_date="1993-10-20", bor_decision_date="1993-12-31"))
    assert r_pre94["bor_costs_cap_cents"] is None
    assert r_pre94["verification_tier"] == "tier1_official_vectors"
    r_94 = _run(_base_s66(determination_date="1993-10-01", appeal_date="1993-10-20", bor_decision_date="1994-01-01"))
    assert r_94["bor_costs_cap_cents"] == 500000

    assert _run(_base_s66(has_determination_copy=False))["outcome"] == "invalid_missing_enclosures_s66_1"
    assert _run(_base_s66(served_on_commissioner=False))["outcome"] == "invalid_not_served_s66_2"
    assert _run(_base_s66(appeal_date="2026-12-29", reasonable_cause=True))["outcome"] == "late_extension_discretionary_s66_1a"
    assert _run(_base_s66(appeal_date="2026-12-29", reasonable_cause=False))["outcome"] == "out_of_time_barred"


def test_s70a_both_limbs_and_prevailing_practice_rules() -> None:
    for claim_dt, exp_in_time, exp_out in (
        ("2026-03-30", True, "eligible_s70a_correction"),
        ("2026-03-31", True, "eligible_s70a_correction"),
        ("2026-04-01", False, "out_of_time_s70a_barred"),
    ):
        res = _run(_base_s70a(claim_date=claim_dt))
        assert res["in_time"] is exp_in_time
        assert res["outcome"] == exp_out
    # Arithmetical error is NOT barred by prevailing-practice proviso
    r_arith = _run(_base_s70a(error_kind="arithmetical_error", matches_prevailing_practice=True))
    assert r_arith["prevailing_practice_bars"] is False
    assert r_arith["outcome"] == "eligible_s70a_correction"
    # Return error IS barred
    r_ret = _run(_base_s70a(error_kind="return_error_or_omission", matches_prevailing_practice=True))
    assert r_ret["prevailing_practice_bars"] is True
    assert r_ret["outcome"] == "barred_prevailing_practice_proviso"
    assert _run(_base_s70a(error_kind="legal_interpretation_only"))["outcome"] == "ineligible_not_error_or_omission"


def test_s82b_notice_rollover_and_enclosure_sweeps() -> None:
    # 21 calendar days ending on Sunday 2026-03-22 is STILL valid; taxpayer deadline rolls to Monday 2026-03-23
    r_sun = _run(_base_s82b(notice_of_intention_date="2026-03-01", representation_due_date="2026-03-22"))
    assert r_sun["representation_notice_valid"] is True
    assert r_sun["taxpayer_effective_rep_deadline"] == "2026-03-23"
    # 20 calendar days is defective
    r_20 = _run(_base_s82b(notice_of_intention_date="2026-03-02", representation_due_date="2026-03-22"))
    assert r_20["representation_notice_valid"] is False
    assert r_20["outcome"] == "procedural_defect_s82a_4_under_21d"
    # Missing mandatory s. 82B(1)(a) assessment copy, missing reps copy, missing CIR service, late w/ vs w/o cause
    assert _run(_base_s82b(has_assessment_notice_copy=False))["outcome"] == "appeal_invalid_missing_assessment_copy_s82b_1a"
    assert _run(_base_s82b(has_written_reps_copy=False))["outcome"] == "appeal_invalid_missing_enclosures_s82b_1"
    assert _run(_base_s82b(has_intention_notice_copy=False))["outcome"] == "appeal_invalid_missing_enclosures_s82b_1"
    assert _run(_base_s82b(served_on_commissioner=False))["outcome"] == "appeal_invalid_not_served_s82b_2"
    assert _run(_base_s82b(appeal_date="2026-06-08", reasonable_cause=False))["outcome"] == "appeal_out_of_time_s82b_barred"
    assert _run(_base_s82b(appeal_date="2026-06-08", reasonable_cause=True))["outcome"] == "late_extension_discretionary_s82b_1a"


def test_input_validation_and_http_422() -> None:
    bad_payloads = [
        {"mode": "unknown"},
        {"mode": "s71_surcharge"},  # removed regressive duplicate mode
        {"mode": "s82a_penalty_appeal"},  # replaced by s82b_penalty_appeal
        _base_s64(appeal_date="2026-04-08"),  # cross-mode field
        _base_s64(severe_weather_dates=None),  # explicit null
        _base_s64(notice_date=" 2026-03-04 "),  # whitespace
        _base_s64(filing_date="2026-03-03"),  # before notice_date
        _base_s64(severe_weather_dates=["2026-06-06"] * (MAX_WEATHER_DATES + 1)),  # exceeds maxItems
        _base_s66(bor_decision_date="2026-12-01"),  # before appeal_date
        _base_s66(case_stated_applied_before_2016_04_01=True),  # missing bor_decision_date
        _base_s66(bor_decision_date="2026-12-30", case_stated_applied_before_2016_04_01=True),  # post-2016
        _base_s70a(year_of_assessment="2020/22"),  # inconsistent YoA
        _base_s70a(year_of_assessment="2019/20", notice_served_date="2019-03-31"),  # before YoA start
        _base_s82b(imminent_departure_s82a_4a=True),  # must omit s. 82A(4) notice fields
        _base_s82b(submitted_representations=False),  # must omit has_written_reps_copy
        _base_s82b(additional_tax_notice_date="2026-02-28"),  # before notice_of_intention_date
    ]
    for bad in bad_payloads:
        with pytest.raises(ValueError):
            _run(bad)

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        for bad in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}: {resp.text}"
        ok_resp = client.post(f"/v1/eval/{TOOL}", json=_base_s64())
        assert ok_resp.status_code == 200
        assert ok_resp.json()["outcome"] == "valid_in_time"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
