"""Tier 2 boundary sweeps, pack discovery, and HTTP 422 validation tests for Cap. 91 & Cap. 91B Legal Aid means test."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap91_legal_aid_means import FORUMS, eval_legal_aid_means

VECTORS_PATH = Path(__file__).resolve().parents[2] / "vectors" / "suites" / "cap91_legal_aid_means.json"


def test_cap91_official_synthetic_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) == 7
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap91_legal_aid_means.json"
        for k, v in vec["expect"].items():
            assert res[k] == v, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {v!r}"


def test_cap91_statutes_pack_discovery() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post("/mcp?packs=statutes", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_legal_aid_means_eval" in stat_names

        sec_resp = client.post("/mcp?packs=securities", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_legal_aid_means_eval" not in sec_names

        manifest_stat = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_legal_aid_means_eval" in manifest_stat["tools"]
        assert (
            manifest_stat["active_statutory_cutoffs"]["cap91_legal_aid_means_2026_12_04_upgrade"]
            == "2026-12-04"
        )
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap91_date_cliffs_2026_03_27_and_2026_12_04() -> None:
    with pytest.raises(ValueError, match="2026-03-27"):
        execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-03-26",
                "applicant_age": 40,
                "forum": "district_court",
                "applicant_monthly_disposable_income_cents": 1_000_000,
                "applicant_disposable_capital_excl_primary_home_cents": 5_000_000,
            },
        )

    # Earliest supported prior-2026 schedule date (2026-03-27)
    earliest = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-03-27",
            "applicant_age": 60,
            "forum": "court_of_first_instance",
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 50_886_000,
        },
    )
    assert earliest["schedule_regime"] == "2026-03-27_to_2026-12-03"
    assert earliest["olas_limit_cents"] == 45_232_000
    assert earliest["slas_limit_cents"] == 226_160_000
    assert earliest["elder_capital_disregard_cents"] == 45_232_000
    assert earliest["counted_disposable_capital_cents"] == 5_654_000
    assert earliest["assessed_financial_resources_cents"] == 5_654_000
    assert earliest["olas_eligible"] is True
    assert earliest["olas_zero_contribution_band"] is True

    # Prior schedule zero-contribution +1 cent cliff (5_654_001 * 8 = 45_232_008 > 45_232_000)
    prior_plus1 = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-03-27",
            "applicant_age": 30,
            "forum": "court_of_first_instance",
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 5_654_001,
        },
    )
    assert prior_plus1["olas_eligible"] is True
    assert prior_plus1["olas_zero_contribution_band"] is False

    # Same HK$458,000 applicant on 2026-12-03 vs 2026-12-04 flips from SLAS (or ineligible) to OLAS
    common_payload = {
        "applicant_age": 42,
        "forum": "district_court",
        "is_slas_covered_proceeding": True,
        "applicant_monthly_disposable_income_cents": 2_500_000,
        "applicant_disposable_capital_excl_primary_home_cents": 15_800_000,
    }
    dec03 = execute_tool("hk_legal_aid_means_eval", {**common_payload, "application_date": "2026-12-03"})
    assert dec03["schedule_regime"] == "2026-03-27_to_2026-12-03"
    assert dec03["olas_limit_cents"] == 45_232_000
    assert dec03["slas_limit_cents"] == 226_160_000
    assert dec03["assessed_financial_resources_cents"] == 45_800_000
    assert dec03["olas_means_pass"] is False
    assert dec03["slas_means_pass"] is True
    assert dec03["olas_eligible"] is False
    assert dec03["slas_eligible"] is True
    assert dec03["eligible_scheme"] == "slas"

    dec04 = execute_tool("hk_legal_aid_means_eval", {**common_payload, "application_date": "2026-12-04"})
    assert dec04["schedule_regime"] == "2026-12-04_current"
    assert dec04["olas_limit_cents"] == 46_137_000
    assert dec04["slas_limit_cents"] == 230_683_000
    assert dec04["assessed_financial_resources_cents"] == 45_800_000
    assert dec04["olas_means_pass"] is True
    assert dec04["slas_means_pass"] is False
    assert dec04["olas_eligible"] is True
    assert dec04["slas_eligible"] is False
    assert dec04["eligible_scheme"] == "olas"

    # Prior schedule SLAS limit 226_160_000 vs 226_160_001 on 2026-12-03 vs 2026-12-04
    slas_dec03_fail = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-03",
            "applicant_age": 40,
            "forum": "court_of_first_instance",
            "is_slas_covered_proceeding": True,
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 226_160_001,
        },
    )
    assert slas_dec03_fail["slas_means_pass"] is False
    assert slas_dec03_fail["eligible_scheme"] == "ineligible"

    slas_dec04_pass = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-04",
            "applicant_age": 40,
            "forum": "court_of_first_instance",
            "is_slas_covered_proceeding": True,
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 226_160_001,
        },
    )
    assert slas_dec04_pass["slas_means_pass"] is True
    assert slas_dec04_pass["eligible_scheme"] == "slas"


def test_cap91_age_59_vs_60_disregard_cliff_and_age_bounds() -> None:
    # With HK$922,740 (92_274_000 cents) savings and 0 income on 2026-12-04:
    # Age 59 -> 0 disregard -> 92_274_000 > 46_137_000 (OLAS fail)
    # Age 60 -> 46_137_000 disregard -> 46_137_000 <= 46_137_000 (exact OLAS pass!)
    age59 = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-04",
            "applicant_age": 59,
            "forum": "district_court",
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 92_274_000,
        },
    )
    assert age59["elder_capital_disregard_cents"] == 0
    assert age59["counted_disposable_capital_cents"] == 92_274_000
    assert age59["olas_eligible"] is False
    assert age59["eligible_scheme"] == "ineligible"

    age60 = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-04",
            "applicant_age": 60,
            "forum": "district_court",
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": 92_274_000,
        },
    )
    assert age60["elder_capital_disregard_cents"] == 46_137_000
    assert age60["counted_disposable_capital_cents"] == 46_137_000
    assert age60["olas_eligible"] is True
    assert age60["eligible_scheme"] == "olas"

    # Capital below elder disregard floors at 0 (never negative offsetting income)
    elder_floor = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-04",
            "applicant_age": 70,
            "forum": "district_court",
            "applicant_monthly_disposable_income_cents": 1_000_000,
            "applicant_disposable_capital_excl_primary_home_cents": 10_000_000,
        },
    )
    assert elder_floor["counted_disposable_capital_cents"] == 0
    assert elder_floor["assessed_financial_resources_cents"] == 12_000_000

    # Age 0 and 150 valid; -1 and 151 raise ValueError
    for valid_age in (0, 150):
        r = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-04",
                "applicant_age": valid_age,
                "forum": "family_court",
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": 0,
            },
        )
        assert r["ok"] is True

    for invalid_age in (-1, 151):
        with pytest.raises(ValueError):
            eval_legal_aid_means(
                application_date="2026-12-04",
                applicant_age=invalid_age,
                forum="family_court",
                applicant_monthly_disposable_income_cents=0,
                applicant_disposable_capital_excl_primary_home_cents=0,
            )


def test_cap91_cent_cliffs_zero_contrib_olas_and_slas() -> None:
    # 1. Exact 12.5% zero-contribution cliff: HK$57,671.25 (5_767_125) vs HK$57,671.26 (5_767_126)
    # 8 * 5_767_125 = 46_137_000 <= 46_137_000 -> True; 8 * 5_767_126 = 46_137_008 > 46_137_000 -> False
    for cents, expected_zero_band in (
        (0, True),
        (5_767_124, True),
        (5_767_125, True),
        (5_767_126, False),
    ):
        res = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-04",
                "applicant_age": 35,
                "forum": "court_of_first_instance",
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": cents,
            },
        )
        assert res["olas_eligible"] is True
        assert res["eligible_scheme"] == "olas"
        assert res["olas_zero_contribution_band"] is expected_zero_band

    # 2. Exact OLAS HK$461,370 (46_137_000) +/- 1 cent cliff (with and without SLAS coverage)
    olas_cases = [
        # (cents, is_slas, olas_pass, slas_pass, olas_elig, slas_elig, scheme)
        (46_136_999, True, True, False, True, False, "olas"),
        (46_137_000, True, True, False, True, False, "olas"),
        (46_137_001, True, False, True, False, True, "slas"),
        (46_137_001, False, False, True, False, False, "ineligible"),
    ]
    for cents, is_slas, olas_p, slas_p, olas_e, slas_e, scheme in olas_cases:
        res = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-04",
                "applicant_age": 35,
                "forum": "court_of_first_instance",
                "is_slas_covered_proceeding": is_slas,
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": cents,
            },
        )
        assert res["olas_means_pass"] is olas_p
        assert res["slas_means_pass"] is slas_p
        assert res["olas_eligible"] is olas_e
        assert res["slas_eligible"] is slas_e
        assert res["eligible_scheme"] == scheme

    # 3. Exact SLAS HK$2,306,830 (230_683_000) +/- 1 cent cliff
    slas_cases = [
        (230_682_999, True, True, "slas"),
        (230_683_000, True, True, "slas"),
        (230_683_001, False, False, "ineligible"),
    ]
    for cents, slas_p, slas_e, scheme in slas_cases:
        res = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-04",
                "applicant_age": 35,
                "forum": "court_of_appeal",
                "is_slas_covered_proceeding": True,
                "applicant_monthly_disposable_income_cents": 0,
                "applicant_disposable_capital_excl_primary_home_cents": cents,
            },
        )
        assert res["olas_means_pass"] is False
        assert res["slas_means_pass"] is slas_p
        assert res["olas_eligible"] is False
        assert res["slas_eligible"] is slas_e
        assert res["eligible_scheme"] == scheme


def test_cap91_forums_spousal_carveouts_and_negative_income_isolation() -> None:
    eligible_forums = (
        "court_of_first_instance",
        "court_of_appeal",
        "court_of_final_appeal",
        "district_court",
        "family_court",
        "lands_tribunal",
        "labour_tribunal_appeal_cfi",
    )
    excluded_forums = ("small_claims_tribunal", "labour_tribunal")
    assert set(eligible_forums) | set(excluded_forums) == set(FORUMS)

    for forum in eligible_forums:
        r = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-17",
                "applicant_age": 30,
                "forum": forum,
                "is_hk_resident": False,
                "primary_dwelling_equity_cents": 900_000_000,
                "applicant_monthly_disposable_income_cents": 100_000,
                "applicant_disposable_capital_excl_primary_home_cents": 100_000,
            },
        )
        assert r["forum_eligible"] is True
        assert r["residency_gate_applied"] is False
        assert r["primary_dwelling_excluded"] is True
        assert r["olas_eligible"] is True
        assert r["olas_zero_contribution_band"] is True

    for forum in excluded_forums:
        r = execute_tool(
            "hk_legal_aid_means_eval",
            {
                "application_date": "2026-12-17",
                "applicant_age": 30,
                "forum": forum,
                "is_slas_covered_proceeding": True,
                "applicant_monthly_disposable_income_cents": 100_000,
                "applicant_disposable_capital_excl_primary_home_cents": 100_000,
            },
        )
        assert r["forum_eligible"] is False
        assert r["olas_means_pass"] is True
        assert r["olas_eligible"] is False
        assert r["slas_eligible"] is False
        assert r["eligible_scheme"] == "ineligible"
        assert r["olas_zero_contribution_band"] is False

    # Individual negative monthly disposable income is floored at 0 before spouse aggregation
    neg_app_pos_spouse = execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": "2026-12-17",
            "applicant_age": 40,
            "forum": "district_court",
            "applicant_monthly_disposable_income_cents": -500_000,
            "applicant_disposable_capital_excl_primary_home_cents": 1_000_000,
            "has_spouse": True,
            "spouse_monthly_disposable_income_cents": 2_000_000,
            "spouse_disposable_capital_excl_primary_home_cents": 3_000_000,
        },
    )
    assert neg_app_pos_spouse["spouse_resources_aggregated"] is True
    assert neg_app_pos_spouse["counted_monthly_disposable_income_cents"] == 2_000_000
    assert neg_app_pos_spouse["counted_disposable_capital_cents"] == 4_000_000
    assert neg_app_pos_spouse["assessed_financial_resources_cents"] == 28_000_000


def _resources(cents: int, date: str = "2026-12-04", **extra: object) -> dict:
    return execute_tool(
        "hk_legal_aid_means_eval",
        {
            "application_date": date,
            "applicant_age": 40,
            "forum": "court_of_first_instance",
            "applicant_monthly_disposable_income_cents": 0,
            "applicant_disposable_capital_excl_primary_home_cents": cents,
            **extra,
        },
    )


def test_cap91_olas_contribution_bands_use_all_resources_not_marginal_slices() -> None:
    # The published amounts for 2026-12-04 are in vectors/statute_oracle/lad_contribution_table.json.
    # Here: the 2026-03-27 schedule, whose bands are eighths of HK$452,320 (HK$56,540 each).
    eighth = 5_654_000
    rates = (0, 200, 250, 500, 1_000, 1_500, 2_000, 2_500)
    previous = -1
    for k, rate in enumerate(rates):
        for cents in (k * eighth + 1, (k + 1) * eighth):
            res = _resources(cents, "2026-03-27")
            assert res["olas_contribution_rate_bps"] == rate
            # rate x all resources, half up to a whole dollar
            assert res["olas_max_contribution_cents"] == (cents * rate + 500_000) // 1_000_000 * 100
            assert res["olas_max_contribution_cents"] >= previous
            previous = res["olas_max_contribution_cents"]
            assert (res["olas_max_contribution_cents"] == 0) is res["olas_zero_contribution_band"]
    assert previous == 11_308_000  # 25% x HK$452,320


def test_cap91_slas_interim_contributions() -> None:
    covered = {"is_slas_covered_proceeding": True}
    # Type II is 10% of resources only once that exceeds Type I (HK$115,343), i.e. above HK$1,153,430
    for cents, type_2 in (
        (46_137_001, 11_534_300),
        (115_343_000, 11_534_300),
        (115_348_000, 11_534_800),
        (230_683_000, 23_068_300),
    ):
        res = _resources(cents, **covered)
        assert res["eligible_scheme"] == "slas"
        assert res["slas_type_1_interim_contribution_cents"] == 11_534_300
        assert res["slas_type_2_interim_contribution_cents"] == type_2
        assert res["olas_contribution_rate_bps"] is None
        assert res["olas_max_contribution_cents"] is None
    assert _resources(45_232_001, "2026-12-03", **covered)["slas_type_1_interim_contribution_cents"] == 11_308_000


def test_cap91_contributions_are_null_when_the_scheme_does_not_apply() -> None:
    fields = (
        "olas_contribution_rate_bps",
        "olas_max_contribution_cents",
        "slas_type_1_interim_contribution_cents",
        "slas_type_2_interim_contribution_cents",
    )
    for res in (
        _resources(230_683_001, is_slas_covered_proceeding=True),  # above the SLAS limit
        _resources(60_000_000),  # above the OLAS limit, not a SLAS proceeding
        _resources(10_000_000, forum="labour_tribunal"),  # excluded forum
    ):
        assert res["eligible_scheme"] == "ineligible"
        assert [res[f] for f in fields] == [None] * 4
    olas = _resources(10_000_000, is_slas_covered_proceeding=True)
    assert olas["olas_max_contribution_cents"] == 200_000
    assert olas["slas_type_1_interim_contribution_cents"] is None


def test_cap91_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid_base = {
            "application_date": "2026-12-04",
            "applicant_age": 45,
            "forum": "district_court",
            "applicant_monthly_disposable_income_cents": 1_500_000,
            "applicant_disposable_capital_excl_primary_home_cents": 10_000_000,
        }
        ok_resp = client.post("/v1/eval/hk_legal_aid_means_eval", json=valid_base)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["eligible_scheme"] == "olas"

        bad_bodies = (
            {k: v for k, v in valid_base.items() if k != "application_date"},
            {**valid_base, "application_date": "2026-03-26"},
            {**valid_base, "application_date": "2026-02-29"},
            {**valid_base, "application_date": 20261204},
            {k: v for k, v in valid_base.items() if k != "applicant_age"},
            {**valid_base, "applicant_age": -1},
            {**valid_base, "applicant_age": 151},
            {**valid_base, "applicant_age": True},
            {**valid_base, "applicant_age": 45.0},
            {k: v for k, v in valid_base.items() if k != "forum"},
            {**valid_base, "forum": "magistrates_court"},
            {**valid_base, "is_slas_covered_proceeding": "false"},
            {**valid_base, "is_hk_resident": 1},
            {**valid_base, "primary_dwelling_equity_cents": -1},
            {**valid_base, "primary_dwelling_equity_cents": False},
            {k: v for k, v in valid_base.items() if k != "applicant_monthly_disposable_income_cents"},
            {**valid_base, "applicant_monthly_disposable_income_cents": True},
            {**valid_base, "applicant_monthly_disposable_income_cents": 1500.5},
            {**valid_base, "applicant_monthly_disposable_income_cents": 10**15 + 1},
            {**valid_base, "applicant_monthly_disposable_income_cents": -(10**15) - 1},
            {k: v for k, v in valid_base.items() if k != "applicant_disposable_capital_excl_primary_home_cents"},
            {**valid_base, "applicant_disposable_capital_excl_primary_home_cents": -1},
            {**valid_base, "applicant_disposable_capital_excl_primary_home_cents": True},
            {**valid_base, "has_spouse": "true"},
            {**valid_base, "spouse_has_contrary_interest": 0},
            {**valid_base, "living_separate_and_apart": "no"},
            {**valid_base, "spouse_monthly_disposable_income_cents": False},
            {**valid_base, "spouse_disposable_capital_excl_primary_home_cents": -1},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_legal_aid_means_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
