"""Unit, boundary-sweep, monotonicity, vector, coverage-guard, and HTTP 422 tests for Cap. 585 Land Titles."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap585_land_titles_new_land_2026.json"
TOOL_NAME = "hk_cap585_land_titles_eval"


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
        for key, expected_val in vec["expect"].items():
            assert out[key] == expected_val, f"{vec['id']} field {key}: got {out[key]!r}, expected {expected_val!r}"
        assert isinstance(out["fact_provenance"], list)
        assert len(out["fact_provenance"]) == 1
        assert out["fact_provenance"][0]["file"] == "facts/cap585_land_titles_new_land_2026.json"
        assert out["fact_provenance"][0]["sha256"]
        assert "Cap. 347 s. 117E" not in out["statutory_citation"]


def test_regime_routing_term_and_date_boundaries() -> None:
    # Short-term tenancy threshold sweep: 6 / 7 / 8 years (Cap. 585 s. 2(1) <= 7 excluded)
    for term, expected_qual in ((6, False), (7, False), (8, True)):
        out = _eval(
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-04-01",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": term,
                "gazetted_commencement_date": "2027-04-01",
            }
        )
        assert out["qualifies_as_new_land"] is expected_qual
        assert out["is_short_term_tenancy_s2"] is (term <= 7)
        assert out["adverse_possession_cap347_applies"] is (not expected_qual)
        assert out["schedule_coverage_complete"] is True
        assert out["verification_tier"] == "tier3_lean4_proved"
        if expected_qual:
            assert "Cap. 585 Sch. 3 ss. 117E-117J amending Cap. 347 ss. 2(1), 7, 17" in out["statutory_citation"]

    # Commencement date boundary: day - 1 / day / day + 1
    for gdate, expected_qual in (("2027-03-31", False), ("2027-04-01", True), ("2027-04-02", True)):
        out = _eval(
            {
                "mode": "regime_routing",
                "lease_grant_date": gdate,
                "grant_kind": "private_treaty_grant",
                "lease_term_years": 50,
                "gazetted_commencement_date": "2027-04-01",
            }
        )
        assert out["qualifies_as_new_land"] is expected_qual
        assert out["cap585_title_register_applies"] is expected_qual
        assert out["cap128_deeds_system_applies"] is (not expected_qual)


def test_rectification_s82_s83_boundaries_displaced_bfp_and_culpable_owner() -> None:
    # Exact 12-year boundary for displaced non-possessing BFP for value:
    # 2015-06-30 -> 2027-06-30 (within 12y -> rectification permitted AND triggers s. 84A indemnity for displaced BFP)
    # 2015-06-29 -> 2027-06-30 (1 day past 12y -> s. 83(1) barred, no indemnity route)
    for entry_date, app_date, expected_within, expected_perm, expected_ind, expected_role in (
        ("2015-07-01", "2027-06-30", True, True, True, "displaced_non_possessing_bfp"),
        ("2015-06-30", "2027-06-30", True, True, True, "displaced_non_possessing_bfp"),
        ("2015-06-29", "2027-06-30", False, False, False, None),
    ):
        out = _eval(
            {
                "mode": "indefeasibility_rectification",
                "entry_date": entry_date,
                "application_date": app_date,
                "defect_cause": "third_party_fraud",
                "current_owner_bona_fide": True,
                "valuable_consideration_given": True,
                "current_owner_in_possession": False,
            }
        )
        assert out["rectification_within_12y_s83"] is expected_within
        assert out["rectification_permitted"] is expected_perm
        assert out["indemnity_fund_route_triggered"] is expected_ind
        assert out["indemnity_claimant_role"] == expected_role
        assert out["indemnity_section"] == ("Cap. 585 s. 84A" if expected_ind else None)

    # Displaced non-possessing BFP under Land Registry mistake/omission gets s. 84B indemnity
    non_poss_mo = _eval(
        {
            "mode": "indefeasibility_rectification",
            "entry_date": "2026-01-15",
            "application_date": "2027-06-15",
            "defect_cause": "land_registry_mistake_or_omission",
            "current_owner_bona_fide": True,
            "valuable_consideration_given": True,
            "current_owner_in_possession": False,
            "claimant_innocent": False,
        }
    )
    assert non_poss_mo["rectification_permitted"] is True
    assert non_poss_mo["indemnity_fund_route_triggered"] is True
    assert non_poss_mo["indemnity_section"] == "Cap. 585 s. 84B"
    assert non_poss_mo["indemnity_claimant_role"] == "displaced_non_possessing_bfp"

    # Culpable former owner (claimant_innocent=False) STILL gets s. 82(1) rectification against
    # fraudster or volunteer, while being barred from Part 12 indemnity against a possessing BFP.
    for bf, vc, ip, exp_perm, exp_ind in (
        (False, False, True, True, False),   # fraudster in possession -> rectifiable
        (True, False, True, True, False),    # volunteer/donee in possession -> rectifiable
        (True, True, False, True, True),     # non-possessing BFP -> rectifiable; displaced BFP gets indemnity
        (True, True, True, False, False),    # possessing BFP -> s. 82(2) bars rect; culpable former owner gets no indemnity
    ):
        res = _eval(
            {
                "mode": "indefeasibility_rectification",
                "entry_date": "2026-06-01",
                "application_date": "2027-06-01",
                "defect_cause": "third_party_fraud",
                "current_owner_bona_fide": bf,
                "valuable_consideration_given": vc,
                "current_owner_in_possession": ip,
                "claimant_innocent": False,
            }
        )
        assert res["rectification_permitted"] is exp_perm
        assert res["indemnity_fund_route_triggered"] is exp_ind

    # Leap-day entry 2028-02-29 + 12 years = 2040-02-29 (2040 is leap); post-horizon steps down to Tier 1
    leap_ok = _eval(
        {
            "mode": "indefeasibility_rectification",
            "entry_date": "2028-02-29",
            "application_date": "2040-02-29",
            "defect_cause": "land_registry_mistake_or_omission",
            "current_owner_bona_fide": True,
            "valuable_consideration_given": True,
            "current_owner_in_possession": True,
        }
    )
    assert leap_ok["rectification_deadline_date"] == "2040-02-29"
    assert leap_ok["rectification_within_12y_s83"] is True
    assert leap_ok["indemnity_fund_route_triggered"] is True
    assert leap_ok["indemnity_section"] == "Cap. 585 s. 84B"
    assert leap_ok["indemnity_claimant_role"] == "dispossessed_former_owner"
    assert leap_ok["schedule_coverage_complete"] is False
    assert leap_ok["verification_tier"] == "tier1_official_vectors"
    assert leap_ok["lean_theorems"] == []


def test_indemnity_claim_cap_deadlines_and_s86d_gating() -> None:
    # HK$50,000,000 fraud cap threshold - 1 / threshold / threshold + 1 (within 2027-06-30 horizon)
    cap = 5_000_000_000
    for loss, exp_cap_applied, exp_payable, exp_excess in (
        (cap - 1, False, cap - 1, 0),
        (cap, False, cap, 0),
        (cap + 1, True, cap, 1),
    ):
        out = _eval(
            {
                "mode": "indemnity_claim",
                "claim_cause": "fraud_s84a",
                "procedural_trigger": "court_rectification_order_s82",
                "trigger_date": "2026-07-01",
                "application_date": "2027-06-30",
                "verified_loss_cents": loss,
            }
        )
        assert out["eligible"] is True
        assert out["cap_applied"] is exp_cap_applied
        assert out["payable_indemnity_cents"] == exp_payable
        assert out["uncompensated_excess_cents"] == exp_excess
        assert out["provisional_payment_available_s86d"] is True
        assert out["verification_tier"] == "tier3_lean4_proved"

    # Zero net loss (verified_loss_cents == other_recovery_cents) -> provisional_payment_available_s86d is False
    zero_net = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "mistake_or_omission_s84b",
            "procedural_trigger": "registrar_rectification_s81_or_general_mo",
            "trigger_date": "2027-01-01",
            "application_date": "2027-06-01",
            "verified_loss_cents": 250_000_000,
            "other_recovery_cents": 250_000_000,
        }
    )
    assert zero_net["eligible"] is True
    assert zero_net["claim_timely"] is True
    assert zero_net["net_loss_cents"] == 0
    assert zero_net["payable_indemnity_cents"] == 0
    assert zero_net["provisional_payment_available_s86d"] is False

    # 1-year inclusive baseline boundary for trigger 2026-07-01: 2027-06-30 timely vs 2027-07-01 late without extension
    d_in = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2026-07-01",
            "application_date": "2027-06-30",
            "verified_loss_cents": 100_000_000,
        }
    )
    d_late = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2026-07-01",
            "application_date": "2027-07-01",
            "verified_loss_cents": 100_000_000,
            "registrar_extension_granted": False,
        }
    )
    d_ext = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2026-07-01",
            "application_date": "2027-07-01",
            "verified_loss_cents": 100_000_000,
            "registrar_extension_granted": True,
        }
    )
    assert d_in["claim_timely"] is True and d_in["schedule_coverage_complete"] is True
    assert d_late["claim_timely"] is False and d_late["payable_indemnity_cents"] == 0
    assert d_late["schedule_coverage_complete"] is False and d_late["verification_tier"] == "tier1_official_vectors"
    assert d_ext["claim_timely"] is True and d_ext["payable_indemnity_cents"] == 100_000_000
    assert d_ext["schedule_coverage_complete"] is False and d_ext["verification_tier"] == "tier1_official_vectors"

    # Leap-day trigger 2028-02-29: 1y inclusive -> 2029-02-28; 6y outer -> 2034-02-28
    leap_claim = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "mistake_or_omission_s84b",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2028-02-29",
            "application_date": "2029-02-28",
            "verified_loss_cents": 9_000_000_000,
        }
    )
    assert leap_claim["baseline_deadline_date"] == "2029-02-28"
    assert leap_claim["extension_outer_cap_date"] == "2034-02-28"
    assert leap_claim["payable_indemnity_cents"] == 9_000_000_000

    # Culpable claimant denied even when timely
    culp = _eval(
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2027-01-01",
            "application_date": "2027-02-01",
            "verified_loss_cents": 500_000_000,
            "claimant_fraud_or_lack_of_proper_care": True,
        }
    )
    assert culp["eligible"] is False
    assert culp["ineligible_reason"] == "claimant_fraud_or_lack_of_proper_care"
    assert culp["payable_indemnity_cents"] == 0
    assert culp["provisional_payment_available_s86d"] is False


def test_indemnity_levy_threshold_and_monotonicity() -> None:
    # HK$50,000,000 threshold - 1 / threshold / threshold + 1
    thresh = 5_000_000_000
    below = _eval({"mode": "indemnity_levy", "consideration_kind": "monetary_consideration", "consideration_cents": thresh - 1})
    exact = _eval({"mode": "indemnity_levy", "consideration_kind": "monetary_consideration", "consideration_cents": thresh})
    above = _eval({"mode": "indemnity_levy", "consideration_kind": "monetary_consideration", "consideration_cents": thresh + 1})

    assert below["cap_applied"] is False and below["levy_cents"] == 699_999 and below["sub_cent_remainder_per_100k"] == 99_986
    assert exact["cap_applied"] is False and exact["levy_cents"] == 700_000 and exact["sub_cent_remainder_per_100k"] == 0
    assert above["cap_applied"] is True and above["levy_cents"] == 700_000 and above["sub_cent_remainder_per_100k"] == 14

    # Monotonicity sweep across positive monetary range (>= 1 cent; 0 rejected under L.N. 134 s. 9)
    prev_levy = 0
    for val in (1, 7_143, 100_000, 10_000_000, 100_000_000, 1_000_000_000, 4_999_999_999, 5_000_000_000, 5_000_000_001, 20_000_000_000):
        res = _eval({"mode": "indemnity_levy", "consideration_kind": "monetary_consideration", "consideration_cents": val})
        assert res["levy_cents"] >= prev_levy
        assert res["levy_cents"] <= 700_000
        prev_levy = res["levy_cents"]

    # Registrar valuation of 0 under s. 10 is allowed and returns 0 levy
    s10_zero = _eval(
        {
            "mode": "indemnity_levy",
            "consideration_kind": "no_nominal_or_unascertainable_consideration",
            "registrar_determined_value_cents": 0,
        }
    )
    assert s10_zero["s10_registrar_valuation_applied"] is True
    assert s10_zero["levy_cents"] == 0


def test_http_422_flat_json_rejections() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    bad_bodies: list[dict[str, Any]] = [
        {"mode": None},
        {"mode": "unknown_mode"},
        # Whitespace & non-ASCII digits in dates
        {
            "mode": "regime_routing",
            "lease_grant_date": " 2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
        },
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01 ",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
        },
        {
            "mode": "regime_routing",
            "lease_grant_date": "\u0662\u0660\u0662\u0667-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
        },
        # Explicit null for optional key
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
            "gazetted_commencement_date": None,
        },
        # Commencement date before L.N. 130-137 gazettal (2026-10-16)
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
            "gazetted_commencement_date": "2026-10-15",
        },
        # Term out of bounds / bool disguised as int
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 0,
        },
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": True,
        },
        # Cross-mode key contamination
        {
            "mode": "regime_routing",
            "lease_grant_date": "2027-04-01",
            "grant_kind": "new_government_lease_sale",
            "lease_term_years": 50,
            "consideration_cents": 100,
        },
        # application_date < entry_date
        {
            "mode": "indefeasibility_rectification",
            "entry_date": "2027-06-01",
            "application_date": "2027-05-31",
            "defect_cause": "third_party_fraud",
            "current_owner_bona_fide": True,
            "valuable_consideration_given": True,
            "current_owner_in_possession": True,
        },
        # Missing required boolean in rectification
        {
            "mode": "indefeasibility_rectification",
            "entry_date": "2027-06-01",
            "application_date": "2027-06-02",
            "defect_cause": "third_party_fraud",
            "current_owner_bona_fide": True,
            "valuable_consideration_given": True,
        },
        # Invalid pairing: fraud_s84a with registrar_rectification_s81_or_general_mo
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "registrar_rectification_s81_or_general_mo",
            "trigger_date": "2027-01-01",
            "application_date": "2027-06-01",
            "verified_loss_cents": 100_000,
        },
        # Negative loss
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2027-01-01",
            "application_date": "2027-06-01",
            "verified_loss_cents": -1,
        },
        # application_date < trigger_date
        {
            "mode": "indemnity_claim",
            "claim_cause": "fraud_s84a",
            "procedural_trigger": "court_rectification_order_s82",
            "trigger_date": "2027-06-01",
            "application_date": "2027-05-31",
            "verified_loss_cents": 100,
        },
        # Levy zero monetary consideration bypass (must use no_nominal_or_unascertainable_consideration per s. 9)
        {
            "mode": "indemnity_levy",
            "consideration_kind": "monetary_consideration",
            "consideration_cents": 0,
        },
        # Levy mismatched keys
        {
            "mode": "indemnity_levy",
            "consideration_kind": "monetary_consideration",
        },
        {
            "mode": "indemnity_levy",
            "consideration_kind": "monetary_consideration",
            "consideration_cents": 100,
            "registrar_determined_value_cents": 100,
        },
        {
            "mode": "indemnity_levy",
            "consideration_kind": "no_nominal_or_unascertainable_consideration",
            "consideration_cents": 100,
        },
        {
            "mode": "indemnity_levy",
            "consideration_kind": "monetary_consideration",
            "consideration_cents": -1,
        },
        {
            "mode": "indemnity_levy",
            "consideration_kind": "monetary_consideration",
            "consideration_cents": 100,
            "extra_field": 1,
        },
    ]
    try:
        with TestClient(app) as client:
            for body in bad_bodies:
                resp = client.post(f"/v1/eval/{TOOL_NAME}", json=body)
                assert resp.status_code == 422, f"Expected 422 for {body}, got {resp.status_code}: {resp.text}"
            ok_resp = client.post(
                f"/v1/eval/{TOOL_NAME}",
                json={
                    "mode": "indemnity_levy",
                    "consideration_kind": "monetary_consideration",
                    "consideration_cents": 1_000_000_000,
                },
            )
            assert ok_resp.status_code == 200
            assert ok_resp.json()["levy_cents"] == 140_000
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
