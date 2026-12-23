"""Cross-plugin input validation (unknown keys, explicit null) and post-horizon step-down tests for Wave 4 rules."""

from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TOOLS, app, execute_tool

WAVE4_VALID_PAYLOADS: dict[str, dict[str, object]] = {
    "hk_sickness_parental_leave_eval": {
        "leave_type": "sickness",
        "leave_commencement_date": "2026-07-01",
        "total_wages_12m_cents": 36_500_000,
    },
    "hk_rd_patent_box_eval": {
        "year_of_assessment_start": 2025,
        "type_b_hk_direct_or_dlri_rd_cents": 100_000_000,
    },
    "hk_cap344_bmo_procurement_eval": {
        "procurement_date": "2026-05-01",
        "procurement_amount_cents": 25_000_000,
        "past_annual_expenditures_cents": [200_000_000],
        "eligible_flats_excl_carparks": 100,
        "total_owners": 100,
    },
    "hk_cap571_doi_eval": {
        "relevant_event_date": "2026-06-15",
        "issued_voting_shares": 1_000_000,
        "pre_long_shares": 49_000,
        "post_long_shares": 50_000,
    },
    "hk_cap619_competition_eval": {
        "conduct_date": "2026-06-15",
        "undertaking_global_turnovers_cents": [5_000_000_000],
    },
    "hk_sfc_takeovers_r26_eval": {
        "transaction_date": "2026-06-15",
        "total_voting_shares": 1_000_000,
        "pre_tx_acquirer_voting_shares": 290_000,
        "acquired_voting_shares": 20_000,
    },
}

OPTIONAL_NON_NULL_FIELD: dict[str, str] = {
    "hk_sickness_parental_leave_eval": "leave_days_requested",
    "hk_rd_patent_box_eval": "entity_type",
    "hk_cap344_bmo_procurement_eval": "annual_budget_cents",
    "hk_cap571_doi_eval": "holder_capacity",
    "hk_cap619_competition_eval": "conduct_rule",
    "hk_sfc_takeovers_r26_eval": "trailing_12m_lowest_collective_voting_shares",
}

# Wave 4 tools promoted to Tier 3 Lean 4 Proved; the rest are still Tier 2 Boundary Swept.
WAVE4_IN_HORIZON_TIER: dict[str, str] = {
    "hk_cap344_bmo_procurement_eval": "tier3_lean4_proved",
    "hk_cap571_doi_eval": "tier3_lean4_proved",
    "hk_cap619_competition_eval": "tier3_lean4_proved",
    "hk_rd_patent_box_eval": "tier3_lean4_proved",
    "hk_sfc_takeovers_r26_eval": "tier3_lean4_proved",
    "hk_sickness_parental_leave_eval": "tier3_lean4_proved",
}

FUTURE_HORIZON_PAYLOADS: dict[str, dict[str, object]] = {
    "hk_sickness_parental_leave_eval": {
        **WAVE4_VALID_PAYLOADS["hk_sickness_parental_leave_eval"],
        "leave_commencement_date": "2028-06-01",
    },
    "hk_rd_patent_box_eval": {
        **WAVE4_VALID_PAYLOADS["hk_rd_patent_box_eval"],
        "year_of_assessment_start": 2028,
    },
    "hk_cap344_bmo_procurement_eval": {
        **WAVE4_VALID_PAYLOADS["hk_cap344_bmo_procurement_eval"],
        "procurement_date": "2028-06-01",
    },
    "hk_cap571_doi_eval": {
        **WAVE4_VALID_PAYLOADS["hk_cap571_doi_eval"],
        "relevant_event_date": "2028-06-01",
    },
    "hk_cap619_competition_eval": {
        **WAVE4_VALID_PAYLOADS["hk_cap619_competition_eval"],
        "conduct_date": "2028-06-01",
    },
    "hk_sfc_takeovers_r26_eval": {
        **WAVE4_VALID_PAYLOADS["hk_sfc_takeovers_r26_eval"],
        "transaction_date": "2028-06-01",
    },
}


def test_wave4_schemas_enforce_additional_properties_false() -> None:
    by_name = {t["name"]: t for t in TOOLS}
    for tool_name in WAVE4_VALID_PAYLOADS:
        assert by_name[tool_name]["inputSchema"].get("additionalProperties") is False


def test_wave4_unknown_keys_and_explicit_null_rejected_across_all_six_tools() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    try:
        client = TestClient(app)
        for tool_name, valid in WAVE4_VALID_PAYLOADS.items():
            ok_res = execute_tool(tool_name, dict(valid))
            assert ok_res["ok"] is True
            assert ok_res["verification_tier"] == WAVE4_IN_HORIZON_TIER.get(tool_name, "tier2_boundary_swept")
            assert "stale_weight_warning" not in ok_res
            if tool_name != "hk_cap571_doi_eval":
                assert ok_res["schedule_coverage_complete"] is True
                assert ok_res["schedule_covered_until"] == "2027-03-31"
                assert "schedule_coverage_warning" not in ok_res

            bad_unknown = {**valid, "unexpected_extra_field": 1}
            with pytest.raises(ValueError, match="Unknown argument"):
                execute_tool(tool_name, bad_unknown)
            r_unk = client.post(f"/v1/eval/{tool_name}", json=bad_unknown)
            assert r_unk.status_code == 422

            opt_field = OPTIONAL_NON_NULL_FIELD[tool_name]
            bad_null = {**valid, opt_field: None}
            with pytest.raises(ValueError, match="cannot be null"):
                execute_tool(tool_name, bad_null)
            r_null = client.post(f"/v1/eval/{tool_name}", json=bad_null)
            assert r_null.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_wave4_post_horizon_dates_step_down_to_tier1_with_warning() -> None:
    for tool_name, future_args in FUTURE_HORIZON_PAYLOADS.items():
        res = execute_tool(tool_name, dict(future_args))
        assert res["ok"] is True
        assert res["verification_tier"] == "tier1_official_vectors"
        if tool_name == "hk_cap571_doi_eval":
            # Out of scope for #221: guarded by the public-holiday calendar table.
            assert isinstance(res.get("stale_weight_warning"), str)
            assert len(res["stale_weight_warning"]) > 10
        else:
            assert res["schedule_coverage_complete"] is False
            assert res["schedule_covered_until"] == "2027-03-31"
            assert isinstance(res.get("schedule_coverage_warning"), str)
            assert "2027-03-31" in res["schedule_coverage_warning"]
            assert "stale_weight_warning" not in res
