"""Unit, boundary-sweep, conservation, and HTTP 422 tests for Cap. 112 ss. 16E-16EC & s. 21A."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_ip_deductions_s16e_s21a import (
    IP_CATEGORIES,
    IP_DEDUCTION_LEAN_THEOREMS,
    MAX_CENTS_BOUND,
    S21A_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_ip_deductions_s16e_s21a.json"
TOOL = "hk_cap112_ip_deductions_eval"


def _run(payload: dict[str, Any]) -> dict[str, Any]:
    return execute_tool(TOOL, payload)


def _base_ip(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "mode": "ip_capital_deduction",
        "governing_date": "2026-06-15",
        "ip_category": "copyright",
        "capital_expenditure_cents": 100_000_000,
    }
    base.update(overrides)
    return base


def _base_s21a(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "mode": "s21a_royalty_deeming",
        "governing_date": "2026-06-15",
        "deeming_head": "s15_1_b_ip_used_in_hk",
        "gross_royalty_cents": 100_000_000,
        "entity_type": "corporation",
    }
    base.update(overrides)
    return base


def test_all_vectors_and_metadata() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = _run(vec["input"])
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} mismatch on {k}: got {res[k]!r}, expected {v!r}"
        assert res["fact_provenance"][0]["file"] == "facts/cap112_ip_deductions_s16e_s21a.json"
        assert res["verification_tier"] == "tier3_lean4_proved"
        expected_thms = (
            list(IP_DEDUCTION_LEAN_THEOREMS)
            if vec["input"]["mode"] == "ip_capital_deduction"
            else list(S21A_LEAN_THEOREMS)
        )
        assert res["lean_theorems"] == expected_thms
        for t in expected_thms:
            assert LEAN_THEOREM_KINDS[t] == GENERAL_PROPERTY
            assert res["lean_theorem_kinds"][t] == GENERAL_PROPERTY


def test_s16ea_effective_date_boundary_sweeps() -> None:
    for cat in ("copyright", "registered_design", "registered_trade_mark"):
        for d, in_force in (("2011-12-15", False), ("2011-12-16", True), ("2011-12-17", True)):
            res = _run(_base_ip(ip_category=cat, governing_date=d))
            assert res["statutory_section"] == "s.16EA"
            assert res["category_in_force"] is in_force
            assert res["deduction_allowed"] is in_force
            assert res["spread_years"] == (5 if in_force else 0)

    for cat in ("performers_economic_right", "protected_layout_design", "protected_plant_variety_right"):
        for d, in_force in (("2018-06-28", False), ("2018-06-29", True), ("2018-06-30", True)):
            res = _run(_base_ip(ip_category=cat, governing_date=d))
            assert res["statutory_section"] == "s.16EA"
            assert res["category_in_force"] is in_force
            assert res["deduction_allowed"] is in_force

    for cat in ("patent_right", "know_how"):
        res = _run(_base_ip(ip_category=cat, governing_date="2000-01-01"))
        assert res["statutory_section"] == "s.16E"
        assert res["category_in_force"] is True
        assert res["spread_years"] == 1
        assert res["annual_base_deduction_cents"] == 100_000_000
        assert res["remainder_cents"] == 0


def test_registered_trade_mark_stays_five_years_regardless_of_remaining_years() -> None:
    for rem in (1, 2, 3, 4, 5, 10):
        res = _run(_base_ip(ip_category="registered_trade_mark", remaining_protection_years=rem))
        assert res["spread_years"] == 5
        assert res["annual_base_deduction_cents"] == 20_000_000
        assert res["remainder_cents"] == 0


def test_spread_years_apportionment_and_conservation_sweeps() -> None:
    for rem, exp_spread in ((1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (6, 5), (100, 5)):
        res = _run(_base_ip(capital_expenditure_cents=100_000_007, remaining_protection_years=rem))
        assert res["spread_years"] == exp_spread
        assert res["annual_base_deduction_cents"] * exp_spread + res["remainder_cents"] == 100_000_007
        assert 0 <= res["remainder_cents"] < exp_spread

    for bps in (0, 1, 5000, 9999, 10000):
        res = _run(_base_ip(capital_expenditure_cents=100_000_003, chargeable_profits_use_bps=bps))
        exp_q = (100_000_003 * bps) // 10000
        assert res["qualifying_expenditure_cents"] == exp_q
        assert res["total_deductible_over_schedule_cents"] == exp_q
        assert res["annual_base_deduction_cents"] * res["spread_years"] + res["remainder_cents"] == exp_q


def test_s16ec_anti_avoidance_and_s16eb_disposal_matrix() -> None:
    for cat in IP_CATEGORIES:
        r_assoc = _run(_base_ip(ip_category=cat, purchased_from_associate=True, s16ec5_end_user_safe_harbour_met=True))
        assert r_assoc["disqualification_reason"] == "s16ec2_associate_purchase"
        assert r_assoc["deduction_allowed"] is False
        assert r_assoc["qualifying_expenditure_cents"] == 0

        r_slb = _run(_base_ip(ip_category=cat, sale_and_leaseback=True, s16ec5_end_user_safe_harbour_met=False))
        assert r_slb["disqualification_reason"] == "s16ec4a_sale_and_leaseback"
        assert r_slb["deduction_allowed"] is False

        r_safe = _run(_base_ip(ip_category=cat, sale_and_leaseback=True, s16ec5_end_user_safe_harbour_met=True))
        assert r_safe["disqualification_reason"] == "none"
        assert r_safe["deduction_allowed"] is True

        r_off = _run(
            _base_ip(
                ip_category=cat,
                used_principally_outside_hk_by_other=True,
                s16ec5_end_user_safe_harbour_met=True,
            )
        )
        assert r_off["disqualification_reason"] == "s16ec4b_offshore_licensee_use"
        assert r_off["deduction_allowed"] is False

    # Post-2011-12-16 s. 16EB(2) balancing deduction, clawback, and capital-gain excess
    for proceeds, prior, use_bps, exp_bal, exp_cb, exp_cg in (
        (0, 40_000_000, 10000, 0, 0, 0),
        (25_000_000, 40_000_000, 10000, 35_000_000, 0, 0),
        (60_000_000, 40_000_000, 10000, 0, 0, 0),
        (80_000_000, 40_000_000, 10000, 0, 20_000_000, 0),
        (180_000_000, 40_000_000, 10000, 0, 40_000_000, 80_000_000),
        (100_000_000, 20_000_000, 5000, 0, 20_000_000, 0),
    ):
        res = _run(
            _base_ip(
                capital_expenditure_cents=100_000_000,
                chargeable_profits_use_bps=use_bps,
                subsequent_disposal_proceeds_cents=proceeds,
                prior_deductions_allowed_cents=prior,
            )
        )
        assert res["balancing_deduction_cents"] == exp_bal
        assert res["clawback_trading_receipt_cents"] == exp_cb
        assert res["capital_gain_excess_cents"] == exp_cg
        if proceeds > 0:
            assert (
                res["unallowed_amount_cents"] + exp_cb + exp_cg
                == res["relevant_proceeds_cents"] + exp_bal
            )

    # Pre-2011-12-16 s. 16E(3) uncapped relevant proceeds when prior deduction > 0
    r_pre = _run(
        _base_ip(
            ip_category="patent_right",
            governing_date="2011-12-15",
            capital_expenditure_cents=100_000_000,
            chargeable_profits_use_bps=5000,
            subsequent_disposal_proceeds_cents=200_000_000,
            prior_deductions_allowed_cents=50_000_000,
        )
    )
    assert r_pre["s16e3_uncapped_pre_2011_applied"] is True
    assert r_pre["relevant_proceeds_cents"] == 100_000_000
    assert r_pre["clawback_trading_receipt_cents"] == 100_000_000
    assert r_pre["capital_gain_excess_cents"] == 0
    assert r_pre["balancing_deduction_cents"] == 0


def test_s21a_historical_rates_cutoffs_and_s15_1_bb() -> None:
    rate_matrix = [
        ("1998-04-01", "corporation", 1600, 1000),
        ("2003-03-31", "corporation", 1600, 1000),
        ("2003-04-01", "corporation", 1750, 3000),
        ("2004-03-31", "corporation", 1750, 3000),
        ("2004-04-01", "corporation", 1750, 3000),
        ("2008-03-31", "corporation", 1750, 3000),
        ("2008-04-01", "corporation", 1650, 3000),
        ("1998-04-01", "unincorporated", 1500, 1000),
        ("2003-03-31", "unincorporated", 1500, 1000),
        ("2003-04-01", "unincorporated", 1550, 3000),
        ("2004-03-31", "unincorporated", 1550, 3000),
        ("2004-04-01", "unincorporated", 1600, 3000),
        ("2008-03-31", "unincorporated", 1600, 3000),
        ("2008-04-01", "unincorporated", 1500, 3000),
    ]
    for d, ent, exp_rate, exp_deemed in rate_matrix:
        res = _run(_base_s21a(governing_date=d, entity_type=ent))
        assert res["standard_tax_rate_bps"] == exp_rate, (d, ent, res)
        assert res["deemed_profit_ratio_bps"] == exp_deemed, (d, ent, res)
        exp_tax = ((100_000_000 * exp_deemed) // 10000 * exp_rate) // 10000
        assert res["tax_payable_cents"] == exp_tax

    for d, in_force in (("2004-06-24", False), ("2004-06-25", True), ("2004-06-26", True)):
        res = _run(_base_s21a(deeming_head="s15_1_ba_ip_used_outside_hk_deductible", governing_date=d))
        assert res["head_in_force"] is in_force
        assert res["s21a_applicable"] is in_force
        assert res["deemed_profit_ratio_bps"] == (3000 if in_force else 0)

    for d, in_force, code in (
        ("2018-06-28", False, "s15_1_bb_not_yet_in_force"),
        ("2018-06-29", True, "s15_1_bb_outside_s21a_normal_assessment"),
    ):
        res = _run(
            _base_s21a(
                deeming_head="s15_1_bb_performers_right_hk",
                governing_date=d,
                recipient_is_associate=True,
                ip_previously_owned_in_hk=True,
                two_tiered_eligible=True,
            )
        )
        assert res["head_in_force"] is in_force
        assert res["s21a_applicable"] is False
        assert res["s21a_100pct_triggered"] is False
        assert res["two_tiered_applied"] is False
        assert res["s21a_basis_code"] == code
        assert res["deemed_profit_ratio_bps"] == 0
        assert res["tax_payable_cents"] == 0

    for head in ("s15_1_a_film_broadcast", "s15_1_b_ip_used_in_hk", "s15_1_ba_ip_used_outside_hk_deductible"):
        for assoc in (False, True):
            for prior_hk in (False, True):
                res = _run(_base_s21a(deeming_head=head, recipient_is_associate=assoc, ip_previously_owned_in_hk=prior_hk))
                want_100 = assoc and prior_hk
                assert res["s21a_100pct_triggered"] is want_100
                assert res["deemed_profit_ratio_bps"] == (10000 if want_100 else 3000)

    for ent, std_bps, t1_bps in (("corporation", 1650, 825), ("unincorporated", 1500, 750)):
        for gross in (199_999_999, 200_000_000, 200_000_001, 250_000_000):
            r_std = _run(
                _base_s21a(
                    gross_royalty_cents=gross,
                    entity_type=ent,
                    recipient_is_associate=True,
                    ip_previously_owned_in_hk=True,
                    two_tiered_eligible=False,
                )
            )
            r_tt = _run(
                _base_s21a(
                    gross_royalty_cents=gross,
                    entity_type=ent,
                    recipient_is_associate=True,
                    ip_previously_owned_in_hk=True,
                    two_tiered_eligible=True,
                )
            )
            assert r_tt["tax_payable_cents"] <= r_std["tax_payable_cents"]
            assert r_tt["tax_payable_cents"] + r_tt["net_royalty_after_tax_cents"] == gross
            t1 = min(gross, 200_000_000)
            t2 = gross - t1
            assert r_tt["tax_payable_cents"] == (t1 * t1_bps) // 10000 + (t2 * std_bps) // 10000
            assert r_std["tax_payable_cents"] == (gross * std_bps) // 10000


def test_schedule_coverage_guard_both_bounds() -> None:
    before = _run(_base_s21a(governing_date="1998-03-31"))
    assert before["schedule_coverage_complete"] is False
    assert before["schedule_covered_from"] == "1998-04-01"
    assert before["schedule_covered_until"] == "2027-03-31"
    assert before["verification_tier"] == "tier1_official_vectors"
    assert "schedule_coverage_warning" in before

    lo = _run(_base_s21a(governing_date="1998-04-01"))
    assert lo["schedule_coverage_complete"] is True
    assert lo["verification_tier"] == "tier3_lean4_proved"
    assert "schedule_coverage_warning" not in lo

    hi = _run(_base_s21a(governing_date="2027-03-31"))
    assert hi["schedule_coverage_complete"] is True
    assert hi["verification_tier"] == "tier3_lean4_proved"
    assert "schedule_coverage_warning" not in hi

    after = _run(_base_s21a(governing_date="2027-04-01"))
    assert after["schedule_coverage_complete"] is False
    assert after["schedule_covered_until"] == "2027-03-31"
    assert after["verification_tier"] == "tier1_official_vectors"
    assert "schedule_coverage_warning" in after


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"mode": "ip_capital_deduction"},
        {"mode": "invalid_mode", "governing_date": "2026-06-15"},
        _base_ip(unexpected_key=1),
        _base_ip(governing_date=None),
        _base_ip(governing_date=" 2026-06-15"),
        _base_ip(governing_date="2026-06-15\t"),
        _base_ip(governing_date="\u00a02026-06-15"),
        _base_ip(governing_date="\u30002026-06-15"),
        _base_ip(ip_category=None),
        _base_ip(capital_expenditure_cents=None),
        _base_ip(chargeable_profits_use_bps=None),
        _base_ip(purchased_from_associate=None),
        _base_ip(gross_royalty_cents=None),
        _base_ip(gross_royalty_cents=100),
        _base_ip(capital_expenditure_cents=0, prior_deductions_allowed_cents=1),
        _base_ip(capital_expenditure_cents=100_000, chargeable_profits_use_bps=5000, prior_deductions_allowed_cents=50_001),
        _base_s21a(ip_category=None),
        _base_s21a(ip_category="patent_right"),
        _base_s21a(deeming_head=None),
        _base_s21a(gross_royalty_cents=None),
        _base_s21a(two_tiered_eligible=None),
        _base_ip(governing_date="2026-02-29"),
        _base_ip(governing_date="2026-13-01"),
        _base_ip(governing_date="1899-12-31"),
        _base_ip(governing_date="2101-01-01"),
        _base_ip(governing_date="2026-6-15"),
        _base_ip(capital_expenditure_cents=-1),
        _base_ip(capital_expenditure_cents=MAX_CENTS_BOUND + 1),
        _base_ip(capital_expenditure_cents=100.5),
        _base_ip(capital_expenditure_cents=True),
        _base_ip(chargeable_profits_use_bps=10001),
        _base_ip(remaining_protection_years=0),
        _base_ip(remaining_protection_years=101),
        _base_ip(purchased_from_associate="true"),
        _base_ip(ip_category="trade_secret"),
        _base_s21a(deeming_head="s15_1_c"),
        _base_s21a(entity_type="trust"),
        _base_s21a(gross_royalty_cents=-100),
        _base_s21a(gross_royalty_cents=100.0),
    ],
)
def test_http_422_flat_json_validation(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        with TestClient(app) as client:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
            assert resp.status_code == 422, (bad_payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
