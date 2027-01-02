"""Unit, boundary-sweep, conservation, and HTTP 422 tests for Cap. 319 Foreign Judgments plugin."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, app

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap319_foreign_judgments_reciprocal.json"
TOOL = "hk_cap319_foreign_judgment_eval"

SCH1 = ("australia", "bermuda", "brunei", "india", "malaysia", "new_zealand", "singapore", "sri_lanka")
SCH2 = ("austria", "belgium", "france", "germany", "israel", "italy", "netherlands")
NON_DESIG_COMMON_LAW = ("united_kingdom", "united_states", "japan", "canada", "other_non_designated")


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "origin_jurisdiction": "singapore",
        "judgment_date": "2024-06-15",
        "application_date": "2026-06-15",
        "is_designated_superior_court": True,
        "is_final_and_conclusive": True,
        "is_civil_or_criminal_compensation": True,
        "is_excluded_in_personam_category": False,
        "is_tax_fine_or_penalty": False,
        "is_monetary_sum": True,
    }
    payload.update(overrides)
    return payload


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL, payload)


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
        assert res["fact_provenance"][0]["file"] == "facts/cap319_foreign_judgments_reciprocal.json"
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert len(res["lean_theorems"]) == 14


def test_all_15_cap319a_jurisdictions_and_non_designated_contrast() -> None:
    assert len(SCH1) == 8
    assert len(SCH2) == 7
    for jur in SCH1:
        res = _run(_base(origin_jurisdiction=jur))
        assert res["cap319a_designated"] is True
        assert res["cap319a_schedule"] == "schedule_1_commonwealth"
        assert res["enforcement_track"] == "cap319_statutory_registration"
        assert res["eligible_for_registration"] is True
        assert res["common_law_action_barred_s8"] is True
    for jur in SCH2:
        res = _run(_base(origin_jurisdiction=jur))
        assert res["cap319a_designated"] is True
        assert res["cap319a_schedule"] == "schedule_2_foreign"
        assert res["enforcement_track"] == "cap319_statutory_registration"
        assert res["eligible_for_registration"] is True
        assert res["common_law_action_barred_s8"] is True
    for jur in NON_DESIG_COMMON_LAW:
        res = _run(_base(origin_jurisdiction=jur))
        assert res["cap319a_designated"] is False
        assert res["cap319a_schedule"] == "none"
        assert res["enforcement_track"] == "common_law_action_on_debt"
        assert res["eligible_for_registration"] is False
        assert res["common_law_action_barred_s8"] is False

    ml_old = _run(_base(origin_jurisdiction="mainland_china", judgment_date="2024-01-28"))
    ml_new = _run(_base(origin_jurisdiction="mainland_china", judgment_date="2024-01-29"))
    assert ml_old["enforcement_track"] == "cap597_legacy_mainland_regime"
    assert ml_new["enforcement_track"] == "cap645_mainland_regime"
    assert ml_old["regime_contrast"]["cap319_jurisdiction_count"] == 15
    assert ml_new["regime_contrast"]["cap645_window_years"] == 2
    assert ml_new["regime_contrast"]["cap319_window_years"] == 6


def test_six_year_window_ord11_2026_and_o71_setting_aside_sweeps() -> None:
    # 6-year threshold sweep (2020-06-15 -> deadline 2026-06-15)
    for app_dt, exp_barred, exp_rem, exp_over in (
        ("2026-06-14", False, 1, 0),
        ("2026-06-15", False, 0, 0),
        ("2026-06-16", True, 0, 1),
    ):
        res = _run(_base(judgment_date="2020-06-15", application_date=app_dt))
        assert res["registration_time_barred"] is exp_barred
        assert res["days_remaining_to_register"] == exp_rem
        assert res["days_overdue_to_register"] == exp_over

    # Ord. No. 11 of 2026 adaptation cutoff (2026-11-27)
    assert _run(_base(application_date="2026-11-26"))["statutory_regime_period"] == "cap319_pre_ord11_2026"
    assert _run(_base(application_date="2026-11-27"))["statutory_regime_period"] == "cap319_post_ord11_2026_adapted"

    # RHC O. 71 r. 9 14-day window sweep (served 2026-12-01 -> deadline 2026-12-15)
    for as_of, exp_open, exp_stay, exp_enf in (
        ("2026-12-14", True, True, False),
        ("2026-12-15", True, True, False),
        ("2026-12-16", False, False, True),
    ):
        res = _run(
            _base(
                judgment_date="2025-01-01",
                application_date="2026-12-01",
                notice_served_date="2026-12-01",
                as_of_date=as_of,
            )
        )
        assert res["setting_aside_deadline"] == "2026-12-15"
        assert res["setting_aside_window_open"] is exp_open
        assert res["execution_stay_active"] is exp_stay
        assert res["can_enforce_under_cap319"] is exp_enf

    # Pending setting-aside application keeps stay active after deadline
    pend = _run(
        _base(
            judgment_date="2025-01-01",
            application_date="2026-12-01",
            notice_served_date="2026-12-01",
            as_of_date="2026-12-20",
            setting_aside_application_pending=True,
        )
    )
    assert pend["execution_stay_active"] is True
    assert pend["execution_stay_reason"] == "setting_aside_application_pending"
    assert pend["can_enforce_under_cap319"] is False


def test_s6_3_exceptions_and_amount_conservation() -> None:
    all_bases = (
        "none",
        "s6_2a_i_voluntary_appearance",
        "s6_2a_ii_plaintiff_or_counterclaim",
        "s6_2a_iii_prior_agreement",
        "s6_2a_iv_resident_or_principal_place",
        "s6_2a_v_office_transaction",
        "s6_2b_immovable_or_in_rem_situated",
        "s6_2c_other_hk_recognized",
    )
    s6_3b_overrides = {
        "s6_2a_iv_resident_or_principal_place",
        "s6_2a_v_office_transaction",
        "s6_2b_immovable_or_in_rem_situated",
    }
    submission_bases = {
        "s6_2a_i_voluntary_appearance",
        "s6_2a_ii_plaintiff_or_counterclaim",
        "s6_2a_iii_prior_agreement",
    }
    for basis in all_bases:
        for exc in (
            "none",
            "s6_3a_immovable_outside_origin",
            "s6_3b_contrary_to_dispute_agreement",
            "s6_3c_sovereign_diplomatic_immunity",
        ):
            if basis == "none":
                exp = False
            elif exc == "none":
                exp = True
            elif exc == "s6_3a_immovable_outside_origin":
                exp = False
            elif exc == "s6_3b_contrary_to_dispute_agreement":
                exp = basis not in s6_3b_overrides
            else:
                exp = basis in submission_bases
            res = _run(_base(s6_jurisdiction_basis=basis, s6_3_exception=exc))
            assert res["original_court_deemed_jurisdiction_s6_2"] is exp, f"{basis} x {exc}"
            assert res["must_set_aside_s6_1a"] is (not exp)
            assert ("s6_1a_ii_no_jurisdiction" in res["mandatory_setting_aside_grounds"]) is (not exp)

    # Conservation across mixed severance and partial satisfaction (including sat > registrable)
    for orig, tax, sat, intr, costs in (
        (10000, 0, 0, 500, 200),
        (10000, 3000, 2000, 500, 200),
        (10000, 4000, 8000, 500, 200),
        (10000, 10000, 0, 500, 200),
    ):
        res = _run(
            _base(
                original_amount_cents=orig,
                tax_or_penalty_component_cents=tax,
                already_satisfied_cents=sat,
                foreign_accrued_interest_cents=intr,
                registration_costs_cents=costs,
            )
        )
        assert res["balance_remaining_cents"] + res["excluded_original_cents"] == orig
        assert (
            res["total_enforceable_cents"]
            == res["enforceable_principal_cents"]
            + res["enforceable_interest_cents"]
            + res["enforceable_costs_cents"]
        )

    # 100%-paid principal + 0 interest (even with wholly_satisfied omitted and registration costs > 0)
    paid = _run(
        _base(
            original_amount_cents=10000,
            already_satisfied_cents=10000,
            foreign_accrued_interest_cents=0,
            registration_costs_cents=500,
        )
    )
    assert paid["eligible_for_registration"] is False
    assert "wholly_satisfied_s4_1" in paid["registration_bars"]
    assert paid["total_enforceable_cents"] == 0

    # 100%-paid principal via severance + sat, 0 interest -> also barred
    paid_sev = _run(
        _base(
            original_amount_cents=10000,
            tax_or_penalty_component_cents=3000,
            already_satisfied_cents=7000,
            foreign_accrued_interest_cents=0,
            registration_costs_cents=500,
        )
    )
    assert paid_sev["eligible_for_registration"] is False
    assert "wholly_satisfied_s4_1" in paid_sev["registration_bars"]
    assert paid_sev["total_enforceable_cents"] == 0

    # 100%-paid principal with unpaid interest > 0 remains registrable
    paid_intr = _run(
        _base(
            original_amount_cents=10000,
            already_satisfied_cents=10000,
            foreign_accrued_interest_cents=250,
            registration_costs_cents=500,
        )
    )
    assert paid_intr["eligible_for_registration"] is True
    assert paid_intr["total_enforceable_cents"] == 750

    # 100%-tax component clears scope & s. 8 bar even when is_tax_fine_or_penalty is False
    all_tax = _run(
        _base(
            original_amount_cents=10000,
            tax_or_penalty_component_cents=10000,
            is_tax_fine_or_penalty=False,
        )
    )
    assert all_tax["cap319_scope_applies"] is False
    assert all_tax["common_law_action_barred_s8"] is False
    assert all_tax["eligible_for_registration"] is False
    assert "no_registrable_monetary_balance_s3" in all_tax["registration_bars"]
    assert "wholly_satisfied_s4_1" not in all_tax["registration_bars"]


def test_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        ok_resp = client.post(f"/v1/eval/{TOOL}", json=_base())
        assert ok_resp.status_code == 200, ok_resp.text
        assert ok_resp.json()["ok"] is True

        bad_payloads: list[dict[str, Any]] = [
            _base(unknown_field=1),
            _base(origin_jurisdiction="switzerland"),
            _base(judgment_date="1960-05-05"),
            _base(judgment_date="2026-06-01", application_date="2026-05-31"),
            _base(judgment_date="2024-06-01", last_appeal_judgment_date="2024-05-01"),
            _base(judgment_date="2024-06-01", last_appeal_judgment_date="2026-07-01"),
            _base(judgment_date="2024-06-15 "),
            _base(original_amount_cents=100, tax_or_penalty_component_cents=101),
            _base(original_amount_cents=100, already_satisfied_cents=101),
            _base(notice_served_date="2026-06-14"),
            _base(as_of_date="2026-06-20"),
            _base(notice_served_date="2026-06-16", as_of_date="2026-06-15"),
            _base(setting_aside_period_days=0),
            _base(setting_aside_period_days=366),
            _base(last_appeal_judgment_date=None),
            _base(original_amount_cents=10**14 + 1),
        ]
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
            assert "Unknown arguments: arguments" not in resp.text, resp.text
        # Missing required boolean
        missing = _base()
        del missing["is_monetary_sum"]
        resp = client.post(f"/v1/eval/{TOOL}", json=missing)
        assert resp.status_code == 422
        assert "Unknown arguments: arguments" not in resp.text, resp.text
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
