"""Unit, boundary-sweep, monotonicity, holiday-guard, vector, and HTTP 422 tests for environmental penalties."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap311_cap354_cap400_environmental_penalties.json"
STATUTE_FACT = REPO_ROOT / "facts" / "cap311_cap354_cap400_environmental_penalties.json"
EPD_POLICY_FACT = REPO_ROOT / "facts" / "cap603_epd_plastics_enforcement_policy.json"
TOOL_NAME = "hk_environmental_penalties_eval"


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
        assert isinstance(out["fact_provenance"], list) and len(out["fact_provenance"]) >= 1
        assert all(isinstance(p, dict) and p.get("sha256") for p in out["fact_provenance"])
        for key, expected_val in vec["expect"].items():
            assert out[key] == expected_val, f"{vec['id']} field {key}: got {out[key]!r}, expected {expected_val!r}"


def test_cap603_commencement_adaptation_and_fpn_boundaries() -> None:
    # 2024-04-21 / 2024-04-22 commencement cliff
    pre = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2024-04-21", "plastics_offence": "s73_tableware_supply_display"})
    start = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2024-04-22", "plastics_offence": "s73_tableware_supply_display"})
    assert pre["statutory_offence_in_force"] is False
    assert pre["base_max_fine_cents"] == 0
    assert start["statutory_offence_in_force"] is True
    assert start["epd_adaptation_period_active"] is True
    assert start["fixed_penalty_cents"] == 200_000
    assert start["base_max_fine_cents"] == 10_000_000
    assert len(start["fact_provenance"]) == 2
    prov_files = [p["file"] for p in start["fact_provenance"]]
    assert prov_files == [
        "facts/cap311_cap354_cap400_environmental_penalties.json",
        "facts/cap603_epd_plastics_enforcement_policy.json",
    ]

    # 2024-10-21 / 2024-10-22 adaptation end cliff
    end_adapt = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2024-10-21", "plastics_offence": "s77_other_plastic_supply_display"})
    full_enf = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2024-10-22", "plastics_offence": "s77_other_plastic_supply_display"})
    assert end_adapt["epd_adaptation_period_active"] is True
    assert end_adapt["epd_warning_rectification_working_days"] is None
    assert full_enf["epd_adaptation_period_active"] is False
    assert full_enf["epd_warning_rectification_working_days"] == 10

    # Non-FPN offences (s. 67 manufacture & s. 77(2) oxo-degradable) across stages
    for off in ("s67_prohibited_manufacture", "s77_oxo_degradable_supply_display"):
        for stage in ("penalty_notice", "demand_notice", "magistrate_recovery_order"):
            r = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2026-01-01", "plastics_offence": off, "enforcement_stage": stage})
            assert r["fixed_penalty_eligible"] is False
            assert r["stage_available"] is False
            assert r["total_fixed_penalty_payable_cents"] == 0
            assert r["base_max_fine_cents"] == 10_000_000
        rc = _eval({"mode": "cap603_plastics_ban", "contravention_date": "2026-01-01", "plastics_offence": off, "enforcement_stage": "court_prosecution"})
        assert rc["stage_available"] is True
        assert rc["base_max_fine_cents"] == 10_000_000

    # Medical exception does NOT exempt s. 80 or s. 82
    for off in ("s80_free_supply_or_promo_tissue", "s82_hotel_guesthouse_charge"):
        r = _eval({
            "mode": "cap603_plastics_ban",
            "contravention_date": "2026-01-01",
            "plastics_offence": off,
            "medical_or_disability_exception": True,
        })
        assert r["statutory_exception_applies"] is False
        assert r["offence_triggered"] is True
        assert r["fixed_penalty_eligible"] is True


def test_cap354_boundaries_and_monotonicity() -> None:
    # s. 16B 2014-08-03 / 2014-08-04 date cliff
    pre = _eval({
        "mode": "cap354_waste_disposal",
        "offence_date": "2014-08-03",
        "waste_offence": "s16b_private_lot_construction_waste",
        "deposited_area_sqm": 25,
    })
    on = _eval({
        "mode": "cap354_waste_disposal",
        "offence_date": "2014-08-04",
        "waste_offence": "s16b_private_lot_construction_waste",
        "deposited_area_sqm": 25,
    })
    assert pre["statutory_offence_in_force"] is False
    assert pre["total_max_fine_cents"] == 0
    assert on["statutory_offence_in_force"] is True
    assert on["base_max_fine_cents"] == 20_000_000

    # s. 16B 19 / 20 / 21 m^2 threshold sweep
    for area, expect_trig in ((19, False), (20, False), (21, True)):
        r = _eval({
            "mode": "cap354_waste_disposal",
            "offence_date": "2026-01-01",
            "waste_offence": "s16b_private_lot_construction_waste",
            "deposited_area_sqm": area,
        })
        assert r["offence_triggered"] is expect_trig
        assert r["s16b_area_threshold_exceeded"] is expect_trig

    # s. 17 first vs subsequent & s. 18(2) emergency defence
    s17_first = _eval({"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s17_chemical_waste_notice"})
    s17_sub = _eval({"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s17_chemical_waste_notice", "is_subsequent_conviction": True})
    s17_emg = _eval({"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s17_chemical_waste_notice", "emergency_public_danger_notified": True})
    assert s17_first["base_max_fine_cents"] == 10_000_000 and s17_first["max_imprisonment_months"] == 0
    assert s17_sub["base_max_fine_cents"] == 20_000_000 and s17_sub["max_imprisonment_months"] == 6
    assert s17_emg["s18_2_emergency_defence_applies"] is True and s17_emg["total_max_fine_cents"] == 0

    # Monotonicity in continuing_days for s. 16
    prev = -1
    for days in (0, 1, 2, 10, 30):
        cur = _eval({"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s16_unlicensed_waste_disposal", "continuing_days": days})["total_max_fine_cents"]
        assert cur > prev
        prev = cur


def test_cap311_boundaries_and_monotonicity() -> None:
    # s. 10(5) verbal confirmation 6 / 7 / 8 day boundary
    for days, overdue in ((6, False), (7, False), (8, True)):
        r = _eval({
            "mode": "cap311_air_pollution",
            "air_offence": "s10_abatement_notice_other",
            "verbal_notice_unconfirmed_days": days,
        })
        assert r["s10_5_written_confirmation_limit_days"] == 7
        assert r["s10_5_verbal_confirmation_overdue"] is overdue

    # s. 10(7)(b), s. 30, s. 30A first vs subsequent
    for off in ("s10_abatement_notice_other", "s30_chimney_plant_notice", "s30a_licence_condition_breach"):
        r1 = _eval({"mode": "cap311_air_pollution", "air_offence": off, "is_subsequent_conviction": False})
        r2 = _eval({"mode": "cap311_air_pollution", "air_offence": off, "is_subsequent_conviction": True})
        assert r1["base_max_fine_cents"] == 10_000_000 and r1["max_imprisonment_months"] == 0
        assert r2["base_max_fine_cents"] == 20_000_000 and r2["max_imprisonment_months"] == 6

    # s. 12 & s. 13 flat HK$200k + 6m + HK$20k/day
    for off in ("s12_best_practicable_means", "s13_unlicensed_specified_process"):
        r = _eval({"mode": "cap311_air_pollution", "air_offence": off, "continuing_days": 5})
        assert r["base_max_fine_cents"] == 20_000_000
        assert r["total_max_fine_cents"] == 30_000_000
        assert r["max_imprisonment_months"] == 6

    # s. 30B per-tonne doubling & monotonicity
    for t in (1, 10, 100):
        r1 = _eval({"mode": "cap311_air_pollution", "air_offence": "s30b_power_plant_excess_emission", "excess_emission_tonnes": t, "is_subsequent_conviction": False})
        r2 = _eval({"mode": "cap311_air_pollution", "air_offence": "s30b_power_plant_excess_emission", "excess_emission_tonnes": t, "is_subsequent_conviction": True})
        assert r1["total_max_fine_cents"] == 3_000_000 * t and r1["max_imprisonment_months"] == 0
        assert r2["total_max_fine_cents"] == 2 * r1["total_max_fine_cents"] and r2["max_imprisonment_months"] == 6


def test_cap400_minute_holiday_and_lead_boundaries() -> None:
    # Weekday non-holiday 2026-07-02 (Thu) s. 6 minute cliffs: 419/420/421 and 1139/1140/1141
    for minute, restricted in ((419, True), (420, False), (421, False), (1139, False), (1140, True), (1141, True)):
        r = _eval({
            "mode": "cap400_noise_control",
            "noise_offence": "s6_1_pme_construction",
            "activity_date": "2026-07-02",
            "local_minute_of_day": minute,
            "has_valid_cnp": False,
        })
        assert r["in_restricted_hours"] is restricted
        assert r["offence_triggered"] is restricted

    # Weekday non-holiday s. 4 minute cliffs: 419/420/421 and 1379/1380/1381
    for minute, restricted in ((419, True), (420, False), (421, False), (1379, False), (1380, True), (1381, True)):
        r = _eval({
            "mode": "cap400_noise_control",
            "noise_offence": "s4_domestic_night_holiday",
            "activity_date": "2026-07-02",
            "local_minute_of_day": minute,
        })
        assert r["in_restricted_hours"] is restricted
        assert r["base_max_fine_cents"] == (1_000_000 if restricted else 0)

    # s. 6(2) PCW outside designated area -> not triggered even during restricted hours
    r_out = _eval({
        "mode": "cap400_noise_control",
        "noise_offence": "s6_2_pcw_designated_area",
        "activity_date": "2026-07-02",
        "local_minute_of_day": 1200,
        "in_designated_area": False,
    })
    assert r_out["offence_triggered"] is False and r_out["total_max_fine_cents"] == 0

    # s. 6(3) daytime percussive piling requires CNP
    r_pp_no = _eval({
        "mode": "cap400_noise_control",
        "noise_offence": "s6_3_4_percussive_piling",
        "activity_date": "2026-07-02",
        "local_minute_of_day": 600,
        "has_valid_cnp": False,
    })
    r_pp_ok = _eval({
        "mode": "cap400_noise_control",
        "noise_offence": "s6_3_4_percussive_piling",
        "activity_date": "2026-07-02",
        "local_minute_of_day": 600,
        "has_valid_cnp": True,
    })
    assert r_pp_no["offence_triggered"] is True and r_pp_no["cnp_required"] is True
    assert r_pp_ok["offence_triggered"] is False and r_pp_ok["cnp_can_authorize"] is True

    # s. 13(5) NAN lead-days cliff: 20 / 21 / 22
    for lead, valid in ((20, False), (21, True), (22, True)):
        r = _eval({"mode": "cap400_noise_control", "noise_offence": "s13_noise_abatement_notice", "notice_lead_days": lead})
        assert r["s13_5_notice_lead_time_valid"] is valid
        assert r["offence_triggered"] is valid

    # s. 5 domestic any time
    r5 = _eval({"mode": "cap400_noise_control", "noise_offence": "s5_domestic_any_time"})
    assert r5["offence_triggered"] is True and r5["base_max_fine_cents"] == 1_000_000

    # Holiday coverage guard step-down outside locked 1823 years (e.g. 2029)
    r_stale = _eval({
        "mode": "cap400_noise_control",
        "noise_offence": "s6_1_pme_construction",
        "activity_date": "2029-05-01",
        "local_minute_of_day": 720,
    })
    assert r_stale["holiday_coverage_complete"] is False
    assert r_stale["verification_tier"] == "tier1_official_vectors"
    assert "stale_weight_warning" in r_stale


def test_http_422_validation_and_cross_mode_rejection() -> None:
    bad_payloads: list[dict[str, Any]] = [
        {},
        {"mode": "unknown_mode"},
        {"mode": "cap603_plastics_ban", "contravention_date": "2024-04-22", "plastics_offence": None},
        {"mode": "cap603_plastics_ban", "contravention_date": " 2024-04-22", "plastics_offence": "s73_tableware_supply_display"},
        {"mode": "cap603_plastics_ban", "contravention_date": "2024-04-22 ", "plastics_offence": "s73_tableware_supply_display"},
        {"mode": "cap603_plastics_ban", "contravention_date": "２０２４-04-22", "plastics_offence": "s73_tableware_supply_display"},
        {"mode": "cap603_plastics_ban", "contravention_date": "2024-04-22", "plastics_offence": "s73_tableware_supply_display", "continuing_days": 1},
        {"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s16b_private_lot_construction_waste"},
        {"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s16a_unlawful_waste_deposition", "deposited_area_sqm": 25},
        {"mode": "cap354_waste_disposal", "offence_date": "2026-01-01", "waste_offence": "s16a_unlawful_waste_deposition", "continuing_days": -1},
        {"mode": "cap311_air_pollution", "air_offence": "s30b_power_plant_excess_emission"},
        {"mode": "cap311_air_pollution", "air_offence": "s30b_power_plant_excess_emission", "excess_emission_tonnes": 0},
        {"mode": "cap311_air_pollution", "air_offence": "s30b_power_plant_excess_emission", "excess_emission_tonnes": 5, "continuing_days": 1},
        {"mode": "cap311_air_pollution", "air_offence": "s13_unlicensed_specified_process", "excess_emission_tonnes": 5},
        {"mode": "cap311_air_pollution", "air_offence": "s13_unlicensed_specified_process", "verbal_notice_unconfirmed_days": 5},
        {"mode": "cap400_noise_control", "noise_offence": "s6_1_pme_construction", "activity_date": "2026-07-02", "local_minute_of_day": 1440},
        {"mode": "cap400_noise_control", "noise_offence": "s6_1_pme_construction", "activity_date": "2026-07-02", "local_minute_of_day": 720, "in_designated_area": True},
        {"mode": "cap400_noise_control", "noise_offence": "s6_3_4_percussive_piling", "activity_date": "2026-07-02", "local_minute_of_day": 720, "domestic_diy_single_handheld_pme": True},
        {"mode": "cap400_noise_control", "noise_offence": "s13_noise_abatement_notice", "activity_date": "2026-07-02"},
        {"mode": "cap400_noise_control", "noise_offence": "s5_domestic_any_time", "is_subsequent_conviction": True},
        {"mode": "cap400_noise_control", "noise_offence": "s4_domestic_night_holiday", "activity_date": "2026-07-02", "local_minute_of_day": 1380, "continuing_days": 2},
        {
            "mode": "cap400_noise_control",
            "noise_offence": "s6_1_pme_construction",
            "activity_date": "2026-07-02",
            "local_minute_of_day": 720,
            "holiday_dates": [f"2026-01-{d:02d}" for d in range(1, 32)] + ["2026-02-01"],
        },
    ]

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_fact_files_clean_room_bounds() -> None:
    for path, limit in ((STATUTE_FACT, 300), (EPD_POLICY_FACT, 200)):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{path.name} must use LF line endings"
        assert len(raw) <= 16_384
        doc = json.loads(raw.decode("utf-8"))

        def _check(node: Any) -> None:
            if isinstance(node, str):
                assert len(node) <= limit, f"String too long ({len(node)} > {limit}): {node}"
            elif isinstance(node, dict):
                for v in node.values():
                    _check(v)
            elif isinstance(node, list):
                for v in node:
                    _check(v)

        _check(doc)
