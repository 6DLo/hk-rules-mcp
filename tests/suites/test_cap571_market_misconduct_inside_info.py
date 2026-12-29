"""Unit, boundary-sweep, provenance, and HTTP 422 tests for Cap. 571 market misconduct, s. 307B & s. 170."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap571_market_misconduct_inside_info import (
    CONVICTION_MODES,
    FACT_FILE,
    OFFENCE_TYPES,
    PRIOR_PROCEEDINGS,
    RESPONDENT_ROLES,
    S170_EXEMPTIONS,
    SAFE_HARBOUR_CLAIMS,
    SAFE_HARBOURS_REQ_CONF,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap571_market_misconduct_inside_info.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap571_market_misconduct_inside_info.json"


def _dual(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "dual_track_misconduct",
        "event_date": "2026-06-01",
        "offence_type": "insider_dealing",
    }
    payload.update(overrides)
    return payload


def _xiva(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "inside_info_part_xiva",
        "event_date": "2026-06-01",
    }
    payload.update(overrides)
    return payload


def _s170(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "mode": "short_selling_s170",
        "event_date": "2026-06-01",
    }
    payload.update(overrides)
    return payload


def test_fact_pin_and_no_dead_keys() -> None:
    fact_path = REPO_ROOT / FACT_FILE
    raw = fact_path.read_bytes()
    assert b"\r\n" not in raw, "fact JSON must use LF line endings"
    assert len(raw) <= 16_384
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://")

    data = json.loads(raw.decode("utf-8"))
    py_src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap571_market_misconduct_inside_info.py").read_text(
        encoding="utf-8"
    )
    metadata_keys = {"dataset_id", "source_provider", "upstream_url", "retrieved_date"}
    for key in data:
        if key not in metadata_keys:
            assert f'"{key}"' in py_src, f"Dead fact key not wired in Python: {key}"


def test_all_suite_vectors() -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} field {k}: expected {v!r}, got {res[k]!r}"


def test_effective_date_boundaries() -> None:
    # Cap. 571 commencement boundary: 2003-04-01
    for d, expected in [("2003-03-31", False), ("2003-04-01", True), ("2003-04-02", True)]:
        res_dual = execute_tool(TOOL, _dual(event_date=d))
        assert res_dual["sfo_in_force"] is expected
        assert res_dual["can_institute_criminal"] is expected
        assert res_dual["can_institute_mmt_civil"] is expected
        res_s170 = execute_tool(TOOL, _s170(event_date=d))
        assert res_s170["sfo_in_force"] is expected
        assert res_s170["naked_short_sale_prohibited"] is expected

    # Part XIVA effective-date boundary: 2013-01-01
    for d, expected in [("2012-12-31", False), ("2013-01-01", True), ("2013-01-02", True)]:
        res = execute_tool(TOOL, _xiva(event_date=d))
        assert res["part_xiva_in_force"] is expected
        assert res["s307b_disclosure_required"] is expected
        assert res["max_mmt_regulatory_fine_cents"] == (800_000_000 if expected else 0)

    # Ord. No. 6 of 2014 Part 5 (L.N. 95 of 2015) criminal disgorgement cutoff: 2015-07-10
    for d, expected in [("2015-07-09", False), ("2015-07-10", True), ("2015-07-11", True)]:
        res_s300 = execute_tool(
            TOOL,
            _dual(
                event_date=d,
                offence_type="fraudulent_deceptive_device",
                estimated_gain_or_loss_avoided_cents=50_000_000,
            ),
        )
        assert res_s300["criminal_disgorgement_available"] is expected
        assert res_s300["max_disgorgement_cents"] == (50_000_000 if expected else 0)
        res_id = execute_tool(
            TOOL,
            _dual(
                event_date=d,
                offence_type="insider_dealing",
                estimated_gain_or_loss_avoided_cents=50_000_000,
            ),
        )
        assert res_id["criminal_disgorgement_available"] is expected
        # Pre-2015 parallel offence retains MMT disgorgement under s. 257(1)(d)
        assert res_id["max_disgorgement_cents"] == 50_000_000


def test_dual_track_exhaustive_matrix() -> None:
    for off in OFFENCE_TYPES:
        for prior in PRIOR_PROCEEDINGS:
            for conv in CONVICTION_MODES:
                res = execute_tool(
                    TOOL,
                    _dual(
                        offence_type=off,
                        prior_proceeding=prior,
                        conviction_mode=conv,
                        estimated_gain_or_loss_avoided_cents=123_456,
                    ),
                )
                assert res["dual_track_simultaneous_permitted"] is False
                assert res["max_mmt_regulatory_fine_cents"] == 0
                if off == "fraudulent_deceptive_device":
                    assert res["mmt_civil_track_exists"] is False
                    assert res["can_institute_mmt_civil"] is False
                    assert res["criminal_section"] == "s.300"
                if prior == "part_xiv_criminal":
                    assert res["s283_bars_mmt"] is True
                    assert res["double_jeopardy_bar_section"] == "s.283"
                    assert res["can_institute_mmt_civil"] is False
                    assert res["can_institute_criminal"] is False
                elif prior == "part_xiii_mmt":
                    assert res["s307_bars_criminal"] is True
                    assert res["double_jeopardy_bar_section"] == "s.307"
                    assert res["can_institute_mmt_civil"] is False
                    assert res["can_institute_criminal"] is False
                else:
                    assert res["can_institute_criminal"] is True
                    assert res["max_disgorgement_cents"] == 123_456


def test_part_xiva_safe_harbours_and_roles() -> None:
    for sh in SAFE_HARBOUR_CLAIMS:
        for prec in (False, True):
            for conf in (False, True):
                res = execute_tool(
                    TOOL,
                    _xiva(
                        safe_harbour_claim=sh,
                        reasonable_precautions_taken=prec,
                        confidentiality_preserved=conf,
                        sfc_waiver_granted=True,
                        respondent_role="director",
                    ),
                )
                assert res["max_imprisonment_months"] == 0
                assert res["max_criminal_fine_cents"] == 0
                if sh == "none":
                    assert res["safe_harbour_valid"] is False
                elif sh == "enactment_or_court_order_s307d_1":
                    assert res["safe_harbour_valid"] is True
                    assert res["safe_harbour_requires_confidentiality"] is False
                elif sh in SAFE_HARBOURS_REQ_CONF:
                    assert res["safe_harbour_requires_confidentiality"] is True
                    assert res["safe_harbour_valid"] is (prec and conf)
                    if sh == "sfc_waiver_s307e":
                        assert "s. 307E(2)" in res["notes"]
                else:
                    assert res["safe_harbour_valid"] is True

    # s. 307E waiver without grant fails even when precautions and confidentiality hold
    res_no_grant = execute_tool(
        TOOL,
        _xiva(
            safe_harbour_claim="sfc_waiver_s307e",
            reasonable_precautions_taken=True,
            confidentiality_preserved=True,
            sfc_waiver_granted=False,
        ),
    )
    assert res_no_grant["safe_harbour_requires_confidentiality"] is True
    assert res_no_grant["safe_harbour_valid"] is False

    for role in RESPONDENT_ROLES:
        res = execute_tool(TOOL, _xiva(respondent_role=role))
        if role == "non_director_officer":
            assert res["regulatory_fine_eligible"] is False
            assert res["max_mmt_regulatory_fine_cents"] == 0
        else:
            assert res["regulatory_fine_eligible"] is True
            assert res["max_mmt_regulatory_fine_cents"] == 800_000_000
        if role == "listed_corporation":
            assert res["max_disqualification_years"] == 0
            assert res["max_cold_shoulder_years"] == 0
        else:
            assert res["max_disqualification_years"] == 5
            assert res["max_cold_shoulder_years"] == 5


def test_s170_matrix() -> None:
    for on_mkt in (False, True):
        for has_right in (False, True):
            for ex in S170_EXEMPTIONS:
                res = execute_tool(
                    TOOL,
                    _s170(
                        on_recognized_stock_market=on_mkt,
                        has_presently_exercisable_right=has_right,
                        s170_exemption_claim=ex,
                    ),
                )
                expected_prohibited = on_mkt and (not has_right) and (ex == "none")
                assert res["naked_short_sale_prohibited"] is expected_prohibited
                assert res["max_criminal_fine_cents"] == (10_000_000 if expected_prohibited else 0)
                assert res["max_imprisonment_months"] == (24 if expected_prohibited else 0)


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"mode": "invalid_mode", "event_date": "2026-06-01"},
        _dual(event_date="2026-02-30"),
        _dual(event_date=" 2026-06-01"),
        _dual(event_date="2026-06-01 "),
        _dual(event_date="\u00a02026-06-01"),
        _dual(event_date="2026-6-1"),
        {"mode": "dual_track_misconduct", "event_date": "2026-06-01"},  # missing offence_type
        _dual(offence_type="unknown_offence"),
        _dual(prior_proceeding="civil_suit"),
        _dual(conviction_mode="tribunal"),
        _dual(estimated_gain_or_loss_avoided_cents=-1),
        _dual(estimated_gain_or_loss_avoided_cents=100_000_000_000_001),
        _dual(estimated_gain_or_loss_avoided_cents=1.5),
        _dual(safe_harbour_claim="trade_secret_s307d_2c_ii"),  # cross-mode
        _dual(on_recognized_stock_market=True),  # cross-mode
        _xiva(offence_type="insider_dealing"),  # cross-mode
        _xiva(safe_harbour_claim="not_a_harbour"),
        _xiva(respondent_role="shareholder"),
        _xiva(is_inside_information="yes"),
        _s170(offence_type="insider_dealing"),  # cross-mode
        _s170(safe_harbour_claim="none"),  # cross-mode
        _s170(s170_exemption_claim="magic"),
        _s170(on_recognized_stock_market="true"),
        _s170(extra_field="boom"),
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
