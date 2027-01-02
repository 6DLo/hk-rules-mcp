"""Unit, boundary-sweep, monotonicity, vector, and HTTP 422 tests for Cap. 124 Lands Resumption."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap124_lands_resumption_compensation_clocks.json"
TOOL_NAME = "hk_cap124_lands_resumption_eval"


def _eval(payload: dict[str, Any]) -> dict[str, Any]:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        return dict(execute_tool(TOOL_NAME, payload))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_all_vectors_pass_and_provenance_is_list() -> None:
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
        prov = out["fact_provenance"]
        assert isinstance(prov, list) and len(prov) >= 1
        assert all(isinstance(item, dict) and item.get("sha256") for item in prov)


def test_mode1_cutoff_and_60d_14d_submission_boundaries() -> None:
    # 2023-08-31 vs 2023-09-01 Ord. No. 25 of 2023 cutoff
    pre = _eval(
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2023-08-31",
        }
    )
    post = _eval(
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2023-09-01",
        }
    )
    assert pre["statutory_procedure_applies"] is False
    assert pre["objection_valid"] is False
    assert post["statutory_procedure_applies"] is True
    assert post["objection_window_days"] == 60
    assert post["raw_objection_deadline"] == "2023-10-31"
    # 2023 is outside [2025, 2026, 2027] holiday coverage -> honest step-down
    assert post["holiday_coverage_complete"] is False
    assert post["verification_tier"] == "tier1_official_vectors"
    assert post["lean_theorems"] == []

    # 60d objection cliff (59 / 60 / 61 days) on non-holiday 2025-07-02 (2025-05-03 + 60d = 2025-07-02 Wed)
    for delivery, expected_timely, expected_valid in (
        ("2025-07-01", True, True),
        ("2025-07-02", True, True),
        ("2025-07-03", False, False),
    ):
        res = _eval(
            {
                "mode": "proposal_objection_clock",
                "notice_kind": "proposal_s2a",
                "notice_publication_date": "2025-05-03",
                "objection_delivery_date": delivery,
            }
        )
        assert res["raw_objection_deadline"] == "2025-07-02"
        assert res["effective_objection_deadline"] == "2025-07-02"
        assert res["objection_timely"] is expected_timely
        assert res["objection_valid"] is expected_valid
        assert res["verification_tier"] == "tier3_lean4_proved"

    # 14d reply-response cliff (13 / 14 / 15 days) + severe weather rollover on day 14 (with timely valid objection)
    for resp_date, weather, expected_given in (
        ("2025-07-15", [], True),
        ("2025-07-16", [], True),
        ("2025-07-17", [], False),
        ("2025-07-17", ["2025-07-16"], True),
        ("2025-07-18", ["2025-07-16"], False),
    ):
        res = _eval(
            {
                "mode": "proposal_objection_clock",
                "notice_kind": "proposal_s2a",
                "notice_publication_date": "2025-05-03",
                "objection_delivery_date": "2025-06-01",
                "authority_reply_date": "2025-07-02",
                "objector_response_date": resp_date,
                "severe_weather_dates": weather,
            }
        )
        assert res["reply_triggers_14d_window"] is True
        assert res["response_treated_as_given"] is expected_given

    # Omitted objection_delivery_date -> objection_valid is None and reply_triggers_14d_window is False
    no_deliv = _eval(
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-03",
            "authority_reply_date": "2025-07-02",
            "objector_response_date": "2025-07-10",
        }
    )
    assert no_deliv["objection_timely"] is None
    assert no_deliv["objection_valid"] is None
    assert no_deliv["reply_triggers_14d_window"] is False
    assert no_deliv["raw_reply_response_deadline"] is None
    assert no_deliv["response_treated_as_given"] is None

    # Standing, formal particulars, withdrawal, compensation-only, and untimely objections cannot trigger 14d reply window
    for bad_obj_kwargs in (
        {"objector_standing": "general_public_no_interest", "objection_delivery_date": "2025-06-01"},
        {"identifies_standing_and_effect": False, "objection_delivery_date": "2025-06-01"},
        {"objection_withdrawn": True, "objection_delivery_date": "2025-06-01"},
        {"objection_ground_kind": "compensation_or_assistance_only", "objection_delivery_date": "2025-06-01"},
        {"objection_delivery_date": "2025-07-03"},  # untimely (day 61)
    ):
        res_inv = _eval(
            {
                "mode": "proposal_objection_clock",
                "notice_kind": "proposal_s2a",
                "notice_publication_date": "2025-05-03",
                "authority_reply_date": "2025-07-05",
                "objector_response_date": "2025-07-10",
                **bad_obj_kwargs,
            }
        )
        assert res_inv["objection_valid"] is False
        assert res_inv["reply_triggers_14d_window"] is False
        assert res_inv["raw_reply_response_deadline"] is None
        assert res_inv["effective_reply_response_deadline"] is None
        assert res_inv["response_treated_as_given"] is False

    # Secretary extension sweep 0..3 (0, 2, 4, 6 months) and Part 4 s. 5F vs s. 5G
    prev_sub = ""
    for ext in range(4):
        res = _eval(
            {
                "mode": "proposal_objection_clock",
                "notice_kind": "boundary_adjustment_s5b",
                "notice_publication_date": "2025-05-03",
                "has_valid_unwithdrawn_objections": True,
                "secretary_extensions_granted": ext,
            }
        )
        assert res["extension_months_added"] == 2 * ext
        assert res["max_extension_months"] == 6
        assert res["authorization_authority"] == "chief_executive_in_council"
        assert res["raw_submission_deadline"] > prev_sub
        prev_sub = res["raw_submission_deadline"]

    # Amendment where initial 5m limb beats 3m amendment limb
    amend_init_wins = _eval(
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "amendment_s2c",
            "initial_proposal_notice_date": "2025-05-03",
            "notice_publication_date": "2025-05-15",
        }
    )
    assert amend_init_wins["base_submission_months"] == 5
    assert amend_init_wins["raw_submission_deadline"] == "2025-12-02"


def test_mode2_reversion_offer_claim_and_s18a_boundaries() -> None:
    # s. 4(3) 1m statutory floor vs 3m standard CE-authorized notice & s. 4(3A) 2023-09-01 cutoff
    pre_s43a = _eval({"mode": "reversion_and_claim_clocks", "notice_affixed_date": "2023-08-31"})
    post_s43a = _eval({"mode": "reversion_and_claim_clocks", "notice_affixed_date": "2023-09-01"})
    assert pre_s43a["s4_3a_enhanced_publicity_required"] is False
    assert post_s43a["s4_3a_enhanced_publicity_required"] is True
    assert post_s43a["authorized_notice_months"] == 1
    assert post_s43a["ce_longer_period_authorized"] is False
    assert post_s43a["reversion_date"] == "2023-10-01"

    # s. 6(1) 28d offer cliff (day 27 / 28 / 29) & s. 6(3)(a) 28d acceptance cliff (day 27 / 28 / 29)
    # Affixed 2025-04-01, 3m -> reversion 2025-07-01; +28d = 2025-07-29 (Tue)
    for offer_date, auth_timely in (("2025-07-28", True), ("2025-07-29", True), ("2025-07-30", False)):
        r = _eval(
            {
                "mode": "reversion_and_claim_clocks",
                "notice_affixed_date": "2025-04-01",
                "authorized_notice_months": 3,
                "s6_action_kind": "offer_s6_1_a",
                "s6_action_date": offer_date,
                "s6_offer_accepted": False,
            }
        )
        assert r["s6_authority_action_timely"] is auth_timely
        assert r["lands_tribunal_referral_open"] is True

    # Offer made 2025-07-15 -> +28d = 2025-08-12 (Tue)
    for acc_date, accepted_ok, trib_open in (
        ("2025-08-11", True, False),
        ("2025-08-12", True, False),
        ("2025-08-13", False, True),
    ):
        r = _eval(
            {
                "mode": "reversion_and_claim_clocks",
                "notice_affixed_date": "2025-04-01",
                "authorized_notice_months": 3,
                "s6_action_kind": "offer_s6_1_a",
                "s6_action_date": "2025-07-15",
                "s6_offer_accepted": True,
                "s6_response_or_acceptance_date": acc_date,
            }
        )
        assert r["s6_offer_accepted_in_time"] is accepted_ok
        assert r["lands_tribunal_referral_open"] is trib_open

    # s. 6(1)(b) claim notice route
    r_notice = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "s6_action_kind": "claim_notice_s6_1_b",
            "s6_action_date": "2025-07-15",
            "s6_notice_stipulated_days": 30,
            "s6_claim_submitted_date": "2025-08-14",
            "s6_agreement_reached": False,
        }
    )
    assert r_notice["s6_claim_submitted_in_time"] is True
    assert r_notice["lands_tribunal_referral_open"] is True

    # s. 8(3) 1y cliff (reversion 2025-07-01 -> +1y = 2026-07-01 HK SAR Establishment Day -> rolls to 2026-07-02 Thu!)
    for claim_date, expected_ok in (("2026-07-01", True), ("2026-07-02", True), ("2026-07-03", False)):
        r = _eval(
            {
                "mode": "reversion_and_claim_clocks",
                "notice_affixed_date": "2025-04-01",
                "authorized_notice_months": 3,
                "s6_action_kind": "none_notified_s8_route",
                "s8_claim_submitted_date": claim_date,
            }
        )
        assert r["s8_unnotified_1y_raw_deadline"] == "2026-07-01"
        assert r["s8_unnotified_1y_effective_deadline"] == "2026-07-02"
        assert r["s8_claim_timely"] is expected_ok

    # CE extension under s. 8(3) overrides 1y expiry
    r_ce = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "s6_action_kind": "none_notified_s8_route",
            "ce_extended_s8_deadline_date": "2026-12-31",
            "s8_claim_submitted_date": "2026-12-31",
        }
    )
    assert r_ce["s8_governing_deadline"] == "2026-12-31"
    assert r_ce["s8_claim_timely"] is True

    # s. 18A pre-2023-09-01 vs on 2023-09-01 application cliff
    r_s18a_pre = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2022-10-15",
            "authorized_notice_months": 3,
            "s18a_application_date": "2023-08-31",
        }
    )
    assert r_s18a_pre["s18a_regime_in_force"] is False
    assert r_s18a_pre["s18a_application_timely"] is False

    # s. 17(5) 5y Treasury clock triggers honest holiday step-down when landing in 2030
    r_treasury = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "s17_2_collection_notice_expiry_date": "2025-09-01",
        }
    )
    assert r_treasury["s17_5_treasury_5y_raw_deadline"] == "2030-09-01"
    assert r_treasury["s17_5_treasury_5y_effective_deadline"] == "2030-09-02"  # 2030-09-01 is Sunday
    assert r_treasury["holiday_coverage_complete"] is False
    assert r_treasury["verification_tier"] == "tier1_official_vectors"

    # s. 18 6m absent-owner clock rolling into 2028 triggers holiday coverage step-down
    r_s18_2028 = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "determination_date": "2027-09-01",
        }
    )
    assert r_s18_2028["s18_absent_owner_6m_raw_date"] == "2028-03-01"
    assert r_s18_2028["s18_absent_owner_6m_date"] == "2028-03-01"
    assert r_s18_2028["holiday_coverage_complete"] is False
    assert r_s18_2028["verification_tier"] == "tier1_official_vectors"
    assert r_s18_2028["lean_theorems"] == []

    # s. 18A(2)(b) CE extension with Sunday rollover and 2028 holiday step-down
    r_s18a_ext = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "ce_extended_s18a_deadline_date": "2026-10-04",  # Sunday -> rolls to 2026-10-05
            "s18a_application_date": "2026-10-05",
        }
    )
    assert r_s18a_ext["s18a_effective_deadline_date"] == "2026-10-05"
    assert r_s18a_ext["s18a_application_timely"] is True
    assert r_s18a_ext["verification_tier"] == "tier3_lean4_proved"

    r_s18a_ext_late = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "ce_extended_s18a_deadline_date": "2026-10-04",
            "s18a_application_date": "2026-10-06",
        }
    )
    assert r_s18a_ext_late["s18a_application_timely"] is False

    r_s18a_ext_2028 = _eval(
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "ce_extended_s18a_deadline_date": "2028-01-15",
        }
    )
    assert r_s18a_ext_2028["holiday_coverage_complete"] is False
    assert r_s18a_ext_2028["verification_tier"] == "tier1_official_vectors"


def test_mode3_valuation_cutoffs_conservation_and_monotonicity() -> None:
    # 1984-01-12 vs 1984-01-13 Ord. No. 5 of 1984 cutoff
    pre84 = _eval(
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "1984-01-12",
            "open_market_value_cents": 100_000_000,
            "moving_and_acquisition_expenses_cents": 5_000_000,
            "professional_costs_cents": 3_000_000,
        }
    )
    on84 = _eval(
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "1984-01-13",
            "open_market_value_cents": 100_000_000,
            "moving_and_acquisition_expenses_cents": 5_000_000,
            "professional_costs_cents": 3_000_000,
        }
    )
    assert pre84["ord5_1984_s10_2e_in_force"] is False
    assert pre84["total_statutory_compensation_cents"] == 100_000_000
    assert on84["ord5_1984_s10_2e_in_force"] is True
    assert on84["interest_bearing_compensation_cents"] == 105_000_000
    assert on84["non_interest_bearing_costs_cents"] == 3_000_000
    assert on84["total_statutory_compensation_cents"] == 108_000_000

    # Conservation law & abatement floor at 0 when repair cost exceeds OMV
    high_abate = _eval(
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "2025-05-01",
            "open_market_value_cents": 10_000_000,
            "compulsory_allowance_claimed_cents": 2_000_000,
            "illegal_lease_use_uplift_cents": 3_000_000,
            "nuisance_or_repair_abatement_cost_cents": 25_000_000,
        }
    )
    assert high_abate["assessed_land_and_building_cents"] == 0
    assert high_abate["s11_3b_abatement_deduction_cents"] == 10_000_000
    assert (
        high_abate["total_statutory_compensation_cents"]
        + high_abate["total_disallowed_exclusions_cents"]
        + high_abate["s11_3b_abatement_deduction_cents"]
        == high_abate["gross_claimed_cents"]
    )


def test_mode4_interest_cutoff_monotonicity_and_provisional_boundaries() -> None:
    # 2023-08-31 vs 2023-09-01 s. 23(3) regime boundary
    pre = _eval(
        {
            "mode": "statutory_interest",
            "reversion_date": "2023-08-31",
            "accrual_end_date": "2024-08-30",
            "compensation_principal_cents": 365_000_000,
            "legacy_note_issuing_24h_call_floor_bps": 100,
            "legacy_awarded_rate_bps": 25,
        }
    )
    post = _eval(
        {
            "mode": "statutory_interest",
            "reversion_date": "2023-09-01",
            "accrual_end_date": "2024-08-31",
            "compensation_principal_cents": 365_000_000,
            "hkab_1m_hibor_bps": 400,
        }
    )
    assert pre["regime_applied"] == "legacy_note_issuing_24h_call_floor"
    assert pre["legacy_statutory_floor_enforced"] is True
    assert pre["effective_segment1_rate_bps"] == 100
    assert pre["constant_rate_approximation_applied"] is False
    assert pre["verification_tier"] == "tier3_lean4_proved"
    assert post["regime_applied"] == "reformed_hkab_1m_hibor_daily"
    assert post["legacy_statutory_floor_enforced"] is False
    assert post["constant_rate_approximation_applied"] is True
    assert post["verification_tier"] == "tier1_official_vectors"
    assert post["lean_theorems"] == []

    # Post-2023 1-day vs 2-day constant-rate step-down boundary
    post_1d = _eval(
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2025-01-02",
            "compensation_principal_cents": 365_000_000,
            "hkab_1m_hibor_bps": 400,
            "is_non_publication_day_carryforward": True,
        }
    )
    post_2d = _eval(
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2025-01-03",
            "compensation_principal_cents": 365_000_000,
            "hkab_1m_hibor_bps": 400,
        }
    )
    assert post_1d["constant_rate_approximation_applied"] is False
    assert post_1d["verification_tier"] == "tier3_lean4_proved"
    assert post_2d["constant_rate_approximation_applied"] is True
    assert post_2d["verification_tier"] == "tier1_official_vectors"
    assert post_2d["lean_theorems"] == []

    # 1983-order / 1984-reversion straddle excludes professional costs while on-1984-01-13 order includes them
    straddle_pre = _eval(
        {
            "mode": "statutory_interest",
            "resumption_order_date": "1984-01-12",
            "reversion_date": "1984-04-12",
            "accrual_end_date": "1985-04-12",
            "compensation_principal_cents": 100_000_000,
            "professional_costs_cents": 5_000_000,
            "legacy_note_issuing_24h_call_floor_bps": 200,
        }
    )
    straddle_on = _eval(
        {
            "mode": "statutory_interest",
            "resumption_order_date": "1984-01-13",
            "reversion_date": "1984-04-13",
            "accrual_end_date": "1985-04-13",
            "compensation_principal_cents": 100_000_000,
            "professional_costs_cents": 5_000_000,
            "legacy_note_issuing_24h_call_floor_bps": 200,
        }
    )
    assert straddle_pre["ord5_1984_in_force"] is False
    assert straddle_pre["s10_2e_pre_1984_excluded"] is True
    assert straddle_pre["recoverable_professional_costs_cents"] == 0
    assert straddle_pre["net_final_settlement_payable_cents"] == 102_000_000
    assert straddle_on["ord5_1984_in_force"] is True
    assert straddle_on["s10_2e_pre_1984_excluded"] is False
    assert straddle_on["recoverable_professional_costs_cents"] == 5_000_000
    assert straddle_on["net_final_settlement_payable_cents"] == 107_000_000

    # Provisional payment threshold sweep (P - 1, P, P + 1)
    p = 100_000_000
    for q, exp_red, exp_over, exp_seg2_zero in (
        (p - 1, 1, 0, False),
        (p, 0, 0, True),
        (p + 1, 0, 1, True),
    ):
        r = _eval(
            {
                "mode": "statutory_interest",
                "reversion_date": "2025-01-01",
                "accrual_end_date": "2026-01-01",
                "compensation_principal_cents": p,
                "hkab_1m_hibor_bps": 500,
                "provisional_payment_date": "2025-07-02",
                "provisional_payment_cents": q,
            }
        )
        assert r["reduced_principal_after_provisional_cents"] == exp_red
        assert r["overpayment_recoverable_s16a_4_cents"] == exp_over
        if exp_seg2_zero:
            assert r["balance_interest_segment2_cents"] == 0

    # Monotonicity in principal & zero interest on professional costs
    prev_int = -1
    for princ in (0, 1, 1_000_000, 100_000_000, 1_000_000_000):
        r = _eval(
            {
                "mode": "statutory_interest",
                "reversion_date": "2025-01-01",
                "accrual_end_date": "2026-01-01",
                "compensation_principal_cents": princ,
                "professional_costs_cents": 99_999_999,
                "hkab_1m_hibor_bps": 400,
            }
        )
        assert r["interest_on_professional_costs_cents"] == 0
        assert r["total_interest_on_compensation_cents"] >= prev_int
        prev_int = r["total_interest_on_compensation_cents"]


def test_http_422_validation_strictness() -> None:
    bad_payloads: list[dict[str, Any]] = [
        {},
        {"mode": "unknown_mode"},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": None},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": " 2025-05-01"},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": "2025-05-01 "},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": "２０２５-05-01"},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": "2025-02-29"},
        {"mode": "proposal_objection_clock", "notice_kind": "amendment_s2c", "notice_publication_date": "2025-05-01"},
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "amendment_s2c",
            "initial_proposal_notice_date": "2023-08-31",
            "notice_publication_date": "2023-09-15",
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-01",
            "secretary_extensions_granted": 4,
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-01",
            "reply_is_mere_unwithdrawn_notice": True,
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "boundary_adjustment_s5b",
            "notice_publication_date": "2025-05-01",
            "legacy_s23_specified_project": True,
        },
        # Contradictory s. 5C valid unwithdrawn objection with has_valid_unwithdrawn_objections=False
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "boundary_adjustment_s5b",
            "notice_publication_date": "2025-05-01",
            "objector_standing": "owner",
            "objection_delivery_date": "2025-06-01",
            "has_valid_unwithdrawn_objections": False,
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-01",
            "severe_weather_dates": ["2025-06-01"] * 63,
        },
        # Cross-mode keys rejected
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-01",
            "open_market_value_cents": 100,
        },
        # Mode 2: authorized_notice_months=0 violates s. 4(3) 1-month minimum
        {"mode": "reversion_and_claim_clocks", "notice_affixed_date": "2025-04-01", "authorized_notice_months": 0},
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "purchased_by_agreement_s4a": True,
            "s8_claim_submitted_date": "2025-06-01",
        },
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "s6_action_kind": "offer_s6_1_a",
            "s6_action_date": "2025-05-10",
            "s6_offer_accepted": True,
        },
        # s. 18A(2)(b) CE extension earlier than raw 1y deadline
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "ce_extended_s18a_deadline_date": "2026-06-30",
        },
        # Mode 3: unfit_for_habitation pairing & abatement exclusivity
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "2025-05-01",
            "open_market_value_cents": 1000,
            "unfit_for_habitation": True,
        },
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "2025-05-01",
            "open_market_value_cents": 1000,
            "unfit_for_habitation": False,
            "site_and_materials_value_cents": 500,
        },
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "2025-05-01",
            "open_market_value_cents": 1000,
            "unfit_for_habitation": True,
            "site_and_materials_value_cents": 500,
            "nuisance_or_repair_abatement_cost_cents": 100,
        },
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "2025-05-01",
            "open_market_value_cents": -1,
        },
        # Mode 4: regime mismatch, unpaired provisional payment, pre-1984 s. 16A, inverted dates
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2024-12-31",
            "compensation_principal_cents": 1000,
            "hkab_1m_hibor_bps": 400,
        },
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2026-01-01",
            "compensation_principal_cents": 1000,
            "legacy_note_issuing_24h_call_floor_bps": 88,
        },
        {
            "mode": "statutory_interest",
            "reversion_date": "2023-08-31",
            "accrual_end_date": "2024-08-30",
            "compensation_principal_cents": 1000,
            "hkab_1m_hibor_bps": 400,
        },
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2026-01-01",
            "compensation_principal_cents": 1000,
            "hkab_1m_hibor_bps": 400,
            "provisional_payment_date": "2025-06-01",
        },
        {
            "mode": "statutory_interest",
            "reversion_date": "1983-06-01",
            "accrual_end_date": "1984-06-01",
            "compensation_principal_cents": 1000,
            "legacy_note_issuing_24h_call_floor_bps": 50,
            "provisional_payment_date": "1983-12-01",
            "provisional_payment_cents": 500,
        },
        # 1983-order / 1984-reversion straddle rejects s. 16A provisional payment
        {
            "mode": "statutory_interest",
            "resumption_order_date": "1983-12-15",
            "reversion_date": "1984-03-15",
            "accrual_end_date": "1985-03-15",
            "compensation_principal_cents": 1000,
            "legacy_note_issuing_24h_call_floor_bps": 50,
            "provisional_payment_date": "1984-09-01",
            "provisional_payment_cents": 500,
        },
        # resumption_order_date > reversion_date
        {
            "mode": "statutory_interest",
            "resumption_order_date": "2025-06-01",
            "reversion_date": "2025-05-01",
            "accrual_end_date": "2025-06-01",
            "compensation_principal_cents": 1000,
            "hkab_1m_hibor_bps": 400,
        },
        # is_non_publication_day_carryforward=True over > 4 days rejected
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-01-01",
            "accrual_end_date": "2025-01-06",
            "compensation_principal_cents": 1000,
            "hkab_1m_hibor_bps": 400,
            "is_non_publication_day_carryforward": True,
        },
    ]

    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    try:
        for idx, payload in enumerate(bad_payloads):
            resp = client.post(f"/v1/eval/{TOOL_NAME}", json=payload)
            assert resp.status_code == 422, f"Bad payload #{idx} expected 422, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
