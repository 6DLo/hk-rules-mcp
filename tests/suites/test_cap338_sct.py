"""Tier 2 bracket boundary sweeps and HTTP 422 validation tests for Cap. 338 Small Claims Tribunal."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool


def test_cap338_four_fee_brackets_and_s8_vs_s9() -> None:
    boundaries = [
        (1, 2_000),
        (500_000, 2_000),
        (500_001, 4_000),
        (2_500_000, 4_000),
        (2_500_001, 7_000),
        (5_000_000, 7_000),
        (5_000_001, 12_000),
        (7_500_000, 12_000),
    ]
    for cents, expected_fee in boundaries:
        res = execute_tool(
            "hk_small_claims_eval",
            {"claim_amount_cents": cents, "cause_of_action": "consumer_claim", "witness_summons_count": 2},
        )
        assert res["within_jurisdiction"] is True
        assert res["filing_fee_cents"] == expected_fee
        assert res["witness_summons_fee_cents"] == 6_600
        assert res["total_initial_fee_cents"] == expected_fee + 6_600

    # Above 75k without s.9 abandonment fails
    over = execute_tool(
        "hk_small_claims_eval",
        {"claim_amount_cents": 7_500_001, "cause_of_action": "debt"},
    )
    assert over["within_jurisdiction"] is False
    assert over["disqualification_reason"] == "exceeds_75k_ceiling_without_s9_abandonment"

    # s.8 claim-splitting fails even if split amount <= 75k
    split = execute_tool(
        "hk_small_claims_eval",
        {"claim_amount_cents": 4_500_000, "cause_of_action": "debt", "is_split_from_larger_cause": True},
    )
    assert split["within_jurisdiction"] is False
    assert split["disqualification_reason"] == "prohibited_claim_splitting_s8"


def test_cap338_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad_body in (
            {"claim_amount_cents": 0, "cause_of_action": "debt"},
            {"claim_amount_cents": -500, "cause_of_action": "debt"},
            {"claim_amount_cents": 4000.0, "cause_of_action": "debt"},
            {"claim_amount_cents": 400_000, "cause_of_action": "bankruptcy"},
            {"claim_amount_cents": 400_000, "cause_of_action": "debt", "witness_summons_count": 101},
        ):
            resp = client.post("/v1/eval/hk_small_claims_eval", json=bad_body)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
