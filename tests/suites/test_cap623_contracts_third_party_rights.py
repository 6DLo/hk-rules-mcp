"""Unit, date-cutoff, exclusion-matrix, s. 4 invariance, and HTTP 422 tests for Cap. 623."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap623_contracts_third_party_rights.json"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool("hk_cap623_third_party_rights_eval", payload)


def test_all_vectors_pass_and_carry_provenance() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap623_contracts_third_party_rights.json"
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) == 10


def test_commencement_and_ofc_cutoff_day_sweeps() -> None:
    # 2016-01-01 commencement cliff (L.N. 118 of 2015)
    for dt_str, exp_applies, exp_regime in (
        ("2015-12-30", False, "pre_cap623_common_law_privity"),
        ("2015-12-31", False, "pre_cap623_common_law_privity"),
        ("2016-01-01", True, "cap623_2016_to_2018_pre_ofc"),
        ("2016-01-02", True, "cap623_2016_to_2018_pre_ofc"),
    ):
        res = _run(
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": dt_str,
                "contract_class": "general_commercial",
            }
        )
        assert res["cap623_applies"] is exp_applies
        assert res["regime_applied"] == exp_regime

    # 2018-07-30 OFC s. 3(2)(h) cliff (Ord. No. 16 of 2016 s. 47; L.N. 96 of 2018):
    # Cap. 571 Pt. IVA (s. 112L) and Cap. 623 s. 3(2)(h) commenced simultaneously -> fail closed < 2018-07-30
    for pre_dt in ("2015-12-31", "2016-01-01", "2018-07-28", "2018-07-29"):
        with pytest.raises(ValueError, match="2018-07-30"):
            _run(
                {
                    "mode": "exclusion_schedule_check",
                    "contract_entered_date": pre_dt,
                    "contract_class": "ofc_instrument_cap571_s112l",
                }
            )
    for dt_str in ("2018-07-30", "2018-07-31", "2026-06-01"):
        res = _run(
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": dt_str,
                "contract_class": "ofc_instrument_cap571_s112l",
            }
        )
        assert res["ofc_s3_2_h_in_force"] is True
        assert res["statutory_exclusion_applies"] is True
        assert res["cap623_applies"] is False


def test_section3_exclusion_matrix_and_asymmetries() -> None:
    unconditional = (
        "negotiable_instrument",
        "deed_of_mutual_covenant",
        "land_covenant",
        "air_carriage_cap500",
        "letter_of_credit",
        "company_articles_cap622_s86",
    )
    for cls_name in unconditional:
        for tk in ("positive_benefit", "exclusion_or_limitation"):
            res = _run(
                {
                    "mode": "exclusion_schedule_check",
                    "contract_entered_date": "2026-06-01",
                    "contract_class": cls_name,
                    "term_kind": tk,
                }
            )
            assert res["cap623_applies"] is False
            assert res["statutory_exclusion_applies"] is True
            assert res["s3_3_carveout_applied"] is False

    # Cap. 440 sea carriage s. 3(3) carve-out applies ONLY to exclusion_or_limitation
    sea_pos = _run(
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "sea_carriage_cap440",
            "term_kind": "positive_benefit",
        }
    )
    sea_ex = _run(
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "sea_carriage_cap440",
            "term_kind": "exclusion_or_limitation",
        }
    )
    assert sea_pos["statutory_exclusion_applies"] is True and sea_pos["s3_3_carveout_applied"] is False
    assert sea_ex["statutory_exclusion_applies"] is False and sea_ex["s3_3_carveout_applied"] is True

    # Cap. 623 s. 3(4) employment asymmetry: employee barred, employer admissible
    emp_ee = _run(
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "employment_contract",
            "enforcement_target": "employee",
        }
    )
    emp_er = _run(
        {
            "mode": "exclusion_schedule_check",
            "contract_entered_date": "2026-06-01",
            "contract_class": "employment_contract",
            "enforcement_target": "employer",
        }
    )
    assert emp_ee["cap623_applies"] is False and emp_ee["statutory_exclusion_applies"] is True
    assert emp_er["cap623_applies"] is True and emp_er["statutory_exclusion_applies"] is False


def test_section4_consideration_existence_and_rebuttal_invariance() -> None:
    base = {
        "mode": "enforceability_eval",
        "contract_entered_date": "2026-06-01",
        "contract_class": "general_commercial",
        "term_kind": "positive_benefit",
        "expressly_allows_enforcement": False,
        "purports_to_confer_benefit": True,
        "third_party_identified_by": "class",
        "intent_rebutted_by_construction": False,
        "barred_by_other_term": False,
    }
    results = []
    for cons in (False, True):
        for existed in (False, True):
            r = _run({**base, "third_party_gave_consideration": cons, "third_party_existed_at_formation": existed})
            results.append((r["enforcement_permitted"], r["enforcement_basis"], r["denial_reason"]))
    assert all(item == (True, "s4_1_b_purported_benefit", None) for item in results)

    # Limb (a) express provision is invariant to intent_rebutted_by_construction
    for reb in (False, True):
        r = _run(
            {
                **base,
                "expressly_allows_enforcement": True,
                "intent_rebutted_by_construction": reb,
                "third_party_gave_consideration": False,
                "third_party_existed_at_formation": False,
            }
        )
        assert r["enforcement_permitted"] is True
        assert r["enforcement_basis"] == "s4_1_a_express"


def test_http_422_validation_and_200_smoke() -> None:
    client = TestClient(app)
    bad_cases: list[tuple[dict[str, Any], str]] = [
        # Unknown field
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "general_commercial",
                "unexpected_flag": True,
            },
            "Unknown field",
        ),
        # Cross-mode field in exclusion_schedule_check
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "general_commercial",
                "expressly_allows_enforcement": True,
            },
            "not allowed for mode",
        ),
        # Leading whitespace on ISO date
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": " 2026-06-01",
                "contract_class": "general_commercial",
            },
            "canonical YYYY-MM-DD",
        ),
        # enforcement_target missing for employment_contract
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "employment_contract",
            },
            "enforcement_target",
        ),
        # enforcement_target supplied for non-employment class
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "land_covenant",
                "enforcement_target": "employee",
            },
            "only valid for contract_class='employment_contract'",
        ),
        # term_kind missing for sea_carriage_cap440
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "sea_carriage_cap440",
            },
            "term_kind",
        ),
        # Missing boolean in enforceability_eval
        (
            {
                "mode": "enforceability_eval",
                "contract_entered_date": "2026-06-01",
                "contract_class": "general_commercial",
                "term_kind": "positive_benefit",
                "expressly_allows_enforcement": True,
                "purports_to_confer_benefit": False,
                "third_party_identified_by": "name",
                "intent_rebutted_by_construction": False,
                "barred_by_other_term": False,
                "third_party_gave_consideration": False,
            },
            "third_party_existed_at_formation is required",
        ),
        # Invalid contract_class enum
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "partnership_deed",
            },
            "contract_class",
        ),
        # Counterfactual pre-2018-07-30 OFC instrument (Cap. 571 s. 112L not yet in force)
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2018-07-29",
                "contract_class": "ofc_instrument_cap571_s112l",
            },
            "2018-07-30",
        ),
        (
            {
                "mode": "enforceability_eval",
                "contract_entered_date": "2015-12-31",
                "contract_class": "ofc_instrument_cap571_s112l",
                "term_kind": "positive_benefit",
                "expressly_allows_enforcement": True,
                "purports_to_confer_benefit": True,
                "third_party_identified_by": "name",
                "intent_rebutted_by_construction": False,
                "barred_by_other_term": False,
                "third_party_gave_consideration": False,
                "third_party_existed_at_formation": False,
            },
            "2018-07-30",
        ),
        # Explicit null on non-nullable inputSchema fields (mode, date, class, term_kind, target, and all 7 s. 4 fields)
        (
            {
                "mode": None,
                "contract_entered_date": "2026-06-01",
                "contract_class": "general_commercial",
            },
            "cannot be null",
        ),
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": None,
                "contract_class": "general_commercial",
            },
            "cannot be null",
        ),
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": None,
            },
            "cannot be null",
        ),
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "general_commercial",
                "term_kind": None,
            },
            "cannot be null",
        ),
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "land_covenant",
                "enforcement_target": None,
            },
            "cannot be null",
        ),
        (
            {
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "employment_contract",
                "enforcement_target": None,
            },
            "cannot be null",
        ),
    ]
    base_s4: dict[str, Any] = {
        "mode": "enforceability_eval",
        "contract_entered_date": "2026-06-01",
        "contract_class": "general_commercial",
        "term_kind": "positive_benefit",
        "expressly_allows_enforcement": True,
        "purports_to_confer_benefit": False,
        "third_party_identified_by": "name",
        "intent_rebutted_by_construction": False,
        "barred_by_other_term": False,
        "third_party_gave_consideration": False,
        "third_party_existed_at_formation": True,
    }
    for s4_key in (
        "expressly_allows_enforcement",
        "purports_to_confer_benefit",
        "third_party_identified_by",
        "intent_rebutted_by_construction",
        "barred_by_other_term",
        "third_party_gave_consideration",
        "third_party_existed_at_formation",
    ):
        bad_cases.append(({**base_s4, s4_key: None}, "cannot be null"))
    try:
        RATE_LIMITER.configure(limit_rpm=200)
        for payload, pat in bad_cases:
            resp = client.post("/v1/eval/hk_cap623_third_party_rights_eval", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
            assert pat.lower() in resp.text.lower(), f"Expected {pat!r} in {resp.text}"

        # Invalid calendar date: accept Python 3.12 ("day is out of range") and 3.14 ("range 1..")
        resp_cal = client.post(
            "/v1/eval/hk_cap623_third_party_rights_eval",
            json={
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2025-02-29",
                "contract_class": "general_commercial",
            },
        )
        assert resp_cal.status_code == 422
        body_lower = resp_cal.text.lower()
        assert ("day is out of range" in body_lower) or ("range 1.." in body_lower)

        # Direct HTTP 200 smoke
        ok_resp = client.post(
            "/v1/eval/hk_cap623_third_party_rights_eval",
            json={
                "mode": "exclusion_schedule_check",
                "contract_entered_date": "2026-06-01",
                "contract_class": "company_articles_cap622_s86",
            },
        )
        assert ok_resp.status_code == 200
        assert ok_resp.json()["statutory_exclusion_applies"] is True
        assert ok_resp.json()["statutory_citation"] == "Cap. 623 s. 3(2)(g); Cap. 622 s. 86"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
