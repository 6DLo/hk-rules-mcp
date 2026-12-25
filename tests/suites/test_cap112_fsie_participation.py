"""Tests for Cap. 112 Part 4 Div. 3A ss. 15H-15T FSIE Regime & Participation Exemption plugin (hk_cap112_fsie_eval)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap112_fsie_eval"
FACT_NAME = "cap112_fsie_participation.json"


def _eval(payload: dict) -> dict:
    res = execute_tool(TOOL, payload)
    assert res["ok"] is True
    assert res["verification_tier"] == "tier2_boundary_swept"
    assert res["exempt_cents"] + res["taxable_cents"] == res["gross_income_cents"]
    assert res["ftc_credited_cents"] + res["net_hk_tax_payable_cents"] == res["hk_gross_profits_tax_cents"]
    assert res["fact_provenance"][0]["file"] == f"facts/{FACT_NAME}"
    return res


def test_pin_and_worked_vectors() -> None:
    raw = (ROOT / "facts" / FACT_NAME).read_bytes()
    pin = json.loads((ROOT / "facts" / "pins" / FACT_NAME).read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap112"

    fact_doc = json.loads(raw.decode("utf-8"))
    assert "profits_tax_reference" not in fact_doc
    assert "Part 4 Div. 3A" in fact_doc["references"][0]

    vectors = json.loads((ROOT / "vectors" / "suites" / FACT_NAME).read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = _eval(vec["input"])
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']}: {k} expected {expected!r}, got {res[k]!r}"


def test_effective_date_cutoff_sweeps_2023_and_2024_and_dual_transitional() -> None:
    # 2023-01-01 initial FSIE commencement cutoff
    pre23 = _eval({"receipt_date": "2022-12-31", "income_type": "interest", "gross_income_cents": 100_000})
    on23 = _eval({"receipt_date": "2023-01-01", "income_type": "interest", "gross_income_cents": 100_000})
    after23 = _eval({"receipt_date": "2023-01-02", "income_type": "interest", "gross_income_cents": 100_000})
    assert pre23["regime_applied"] == "cap112_pre_2023_territorial"
    assert pre23["in_fsie_scope"] is False and pre23["fsie_exempt"] is True
    assert on23["regime_applied"] == "cap112_fsie_2023_regime"
    assert on23["in_fsie_scope"] is True and on23["fsie_exempt"] is False
    assert after23["regime_applied"] == "cap112_fsie_2023_regime"
    assert after23["in_fsie_scope"] is True and after23["fsie_exempt"] is False

    # Dual accrued-and-received transitional rule on 2023-01-01 for equity_disposal_gain
    eq_split_23 = _eval({
        "disposal_date": "2022-12-31",
        "receipt_date": "2023-01-01",
        "income_type": "equity_disposal_gain",
        "gross_income_cents": 100_000,
    })
    assert eq_split_23["regime_applied"] == "cap112_pre_2023_territorial"
    assert eq_split_23["in_fsie_scope"] is False and eq_split_23["fsie_exempt"] is True

    eq_2023 = _eval({
        "disposal_date": "2023-01-01",
        "receipt_date": "2023-12-31",
        "income_type": "equity_disposal_gain",
        "gross_income_cents": 100_000,
    })
    assert eq_2023["in_fsie_scope"] is True and eq_2023["fsie_exempt"] is False

    # Dual accrued-and-received transitional rule on 2024-01-01 for IP and non-IP disposal gains
    for inc in ("non_ip_disposal_gain", "ip_disposal_gain"):
        pre = _eval({"receipt_date": "2023-12-31", "income_type": inc, "gross_income_cents": 100_000})
        split = _eval({
            "disposal_date": "2023-12-31",
            "receipt_date": "2024-01-01",
            "income_type": inc,
            "gross_income_cents": 100_000,
        })
        on24 = _eval({
            "disposal_date": "2024-01-01",
            "receipt_date": "2024-01-01",
            "income_type": inc,
            "gross_income_cents": 100_000,
        })
        post24 = _eval({
            "disposal_date": "2024-01-01",
            "receipt_date": "2024-01-02",
            "income_type": inc,
            "gross_income_cents": 100_000,
        })
        assert pre["in_fsie_scope"] is False and pre["fsie_exempt"] is True
        assert split["regime_applied"] == "cap112_fsie_2023_regime"
        assert split["in_fsie_scope"] is False and split["fsie_exempt"] is True
        assert split["exemption_basis"] == "pre_2024_disposal_gain_excluded_by_transitional_rule"
        assert on24["regime_applied"] == "cap112_fsie_2024_expanded_regime"
        assert on24["in_fsie_scope"] is True and on24["fsie_exempt"] is False
        assert "Part 4 Div. 3A" in on24["stale_weight_warning"]
        assert post24["in_fsie_scope"] is True and post24["fsie_exempt"] is False


def test_mne_and_receipt_scope_gates() -> None:
    non_mne = _eval({"receipt_date": "2025-01-10", "income_type": "non_ip_disposal_gain", "gross_income_cents": 500_000, "is_mne_entity": False})
    assert non_mne["in_fsie_scope"] is False and non_mne["exemption_basis"] == "non_mne_excluded_from_fsie"

    unremitted = _eval({"receipt_date": "2025-01-10", "income_type": "dividend", "gross_income_cents": 500_000, "received_in_hk": False})
    assert unremitted["in_fsie_scope"] is False and unremitted["exemption_basis"] == "not_received_in_hk"


def test_economic_substance_pure_vs_non_pure() -> None:
    # Pure equity-holding gets reduced test ONLY for dividend & equity_disposal_gain
    for inc in ("dividend", "equity_disposal_gain"):
        ok = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "is_pure_equity_holding_entity": True,
            "meets_reduced_economic_substance": True,
        })
        assert ok["fsie_exempt"] is True
        assert ok["exemption_basis"] == "fsie_s15k_reduced_economic_substance"

        fail = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "is_pure_equity_holding_entity": True,
            "meets_reduced_economic_substance": False,
        })
        assert fail["fsie_exempt"] is False

    # Pure equity-holding flag on non-equity class evaluates meets_full_economic_substance honestly
    for inc in ("interest", "non_ip_disposal_gain"):
        reduced_only = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "is_pure_equity_holding_entity": True,
            "meets_reduced_economic_substance": True,
            "meets_full_economic_substance": False,
        })
        assert reduced_only["fsie_exempt"] is False
        assert reduced_only["economic_substance_test"] == "full_required_for_non_equity_class"
        assert reduced_only["economic_substance_satisfied"] is False

        full_met = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "is_pure_equity_holding_entity": True,
            "meets_reduced_economic_substance": True,
            "meets_full_economic_substance": True,
        })
        assert full_met["fsie_exempt"] is True
        assert full_met["economic_substance_test"] == "full_required_for_non_equity_class"
        assert full_met["economic_substance_satisfied"] is True
        assert full_met["exemption_basis"] == "fsie_s15k_full_economic_substance"

        non_pure_ok = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "is_pure_equity_holding_entity": False,
            "meets_full_economic_substance": True,
        })
        assert non_pure_ok["fsie_exempt"] is True
        assert non_pure_ok["exemption_basis"] == "fsie_s15k_full_economic_substance"

    # Economic substance never exempts IP income or IP disposal gains
    for inc in ("ip_income", "ip_disposal_gain"):
        ip_sub = _eval({
            "receipt_date": "2025-02-01",
            "income_type": inc,
            "gross_income_cents": 1_000_000,
            "meets_full_economic_substance": True,
            "ip_asset_type": "patent",
        })
        assert ip_sub["fsie_exempt"] is False and ip_sub["exemption_basis"] == "fsie_ip_nexus_zero_expenditure"


def test_participation_exemption_boundary_sweeps() -> None:
    base = {
        "receipt_date": "2025-03-01",
        "income_type": "dividend",
        "gross_income_cents": 100_000_000,
        "is_hk_resident_or_hk_pe": True,
        "equity_holding_bps": 500,
        "holding_months_prior": 12,
        "foreign_headline_cit_bps": 1500,
        "subject_to_tax": True,
        "passes_anti_abuse_main_purpose": True,
        "has_hybrid_dividend_deduction": False,
    }

    # Equity holding cliff: 499 / 500 / 501 bps
    for eq, expected in ((499, False), (500, True), (501, True)):
        r = _eval({**base, "equity_holding_bps": eq})
        assert r["fsie_exempt"] is expected, eq

    # Holding period cliff: 11 / 12 / 13 months
    for months, expected in ((11, False), (12, True), (13, True)):
        r = _eval({**base, "holding_months_prior": months})
        assert r["fsie_exempt"] is expected, months

    # Headline CIT rate cliff: 1499 / 1500 / 1501 bps
    for rate, expected in ((1499, False), (1500, True), (1501, True)):
        r = _eval({**base, "foreign_headline_cit_bps": rate})
        assert r["fsie_exempt"] is expected, rate
        if not expected:
            assert r["exemption_basis"] == "fsie_s15n_low_headline_rate_switchover"
            assert r["statutory_basis"] == "Cap. 112 ss. 15M-15N"

    # Subject-to-tax, HK resident/PE, anti-abuse, hybrid mismatch switches (s. 15N)
    assert _eval({**base, "subject_to_tax": False})["exemption_basis"] == "fsie_s15n_subject_to_tax_failed"
    assert _eval({**base, "is_hk_resident_or_hk_pe": False})["exemption_basis"] == "fsie_taxable_not_hk_resident_or_pe"
    assert _eval({**base, "passes_anti_abuse_main_purpose": False})["exemption_basis"] == "fsie_s15n_anti_abuse_main_purpose_failed"
    assert _eval({**base, "has_hybrid_dividend_deduction": True})["exemption_basis"] == "fsie_s15n_hybrid_mismatch_failed"

    # Equity disposal gain eligible under s. 15M; hybrid dividend switch does not affect disposal gain
    eq_gain = _eval({**base, "income_type": "equity_disposal_gain", "has_hybrid_dividend_deduction": True})
    assert eq_gain["fsie_exempt"] is True
    assert eq_gain["exemption_basis"] == "fsie_s15m_participation_exemption"

    # Interest & non-IP disposal gain NOT eligible for participation exemption
    for inc in ("interest", "non_ip_disposal_gain"):
        r = _eval({**base, "income_type": inc})
        assert r["fsie_exempt"] is False and r["participation_detail"] is None


def test_ip_nexus_uplift_cliff_monotonicity_and_prorata_ftc() -> None:
    base = {
        "receipt_date": "2025-04-01",
        "income_type": "ip_income",
        "gross_income_cents": 100_000_000,
        "ip_asset_type": "patent",
    }

    # EE=1000, NE cliff at 299 / 300 / 301
    ne299 = _eval({**base, "nexus_qualifying_expenditure_cents": 1000, "nexus_non_qualifying_expenditure_cents": 299})
    ne300 = _eval({**base, "nexus_qualifying_expenditure_cents": 1000, "nexus_non_qualifying_expenditure_cents": 300})
    ne301 = _eval({**base, "nexus_qualifying_expenditure_cents": 1000, "nexus_non_qualifying_expenditure_cents": 301})
    assert ne299["nexus_detail"]["nexus_uplift_capped_at_100pct"] is True and ne299["taxable_cents"] == 0
    assert ne300["nexus_detail"]["nexus_uplift_capped_at_100pct"] is True and ne300["taxable_cents"] == 0
    assert ne301["nexus_detail"]["nexus_uplift_capped_at_100pct"] is False and ne301["taxable_cents"] > 0

    # Monotonicity: raising EE never increases taxable amount
    prev_taxable = 100_000_000
    for ee in (0, 100, 300, 500, 769, 770, 1000):
        r = _eval({**base, "nexus_qualifying_expenditure_cents": ee, "nexus_non_qualifying_expenditure_cents": 1000 - ee})
        assert r["taxable_cents"] <= prev_taxable
        prev_taxable = r["taxable_cents"]

    # Pro-rata FTC on partial IP nexus receipt (EE=500, NE=500 -> 65% exempt, 35% taxable)
    partial_ftc = _eval({
        **base,
        "income_type": "ip_disposal_gain",
        "nexus_qualifying_expenditure_cents": 500,
        "nexus_non_qualifying_expenditure_cents": 500,
        "foreign_tax_paid_cents": 10_000_000,
    })
    assert partial_ftc["exempt_cents"] == 65_000_000
    assert partial_ftc["taxable_cents"] == 35_000_000
    assert partial_ftc["hk_gross_profits_tax_cents"] == 5_775_000
    assert partial_ftc["ftc_eligible_cents"] == 3_500_000
    assert partial_ftc["ftc_credited_cents"] == 3_500_000
    assert partial_ftc["net_hk_tax_payable_cents"] == 2_275_000

    # Qualifying asset types vs marketing/trademark exclusion
    for q_asset in ("patent", "copyrighted_software", "plant_variety_right"):
        r = _eval({**base, "ip_asset_type": q_asset, "nexus_qualifying_expenditure_cents": 1000})
        assert r["fsie_exempt"] is True
    for bad_asset in ("trademark", "other_ineligible_ip"):
        r = _eval({**base, "ip_asset_type": bad_asset, "nexus_qualifying_expenditure_cents": 1000})
        assert r["fsie_exempt"] is False and r["exempt_cents"] == 0
    flagged = _eval({**base, "ip_asset_type": "patent", "is_marketing_or_trademark_ip": True, "nexus_qualifying_expenditure_cents": 1000})
    assert flagged["fsie_exempt"] is False and flagged["exempt_cents"] == 0


def test_intra_group_transfer_relief_cliffs_and_s15ob_clawback() -> None:
    base = {
        "receipt_date": "2025-05-01",
        "income_type": "non_ip_disposal_gain",
        "gross_income_cents": 200_000_000,
        "is_intra_group_transfer": True,
        "transfer_association_bps": 7500,
        "both_entities_chargeable_to_hk_tax": True,
        "post_transfer_holding_months": 24,
    }

    # Association cliff: 7499 / 7500 / 7501
    assert _eval({**base, "transfer_association_bps": 7499})["intra_group_relief_applied"] is False
    assert _eval({**base, "transfer_association_bps": 7500})["intra_group_relief_applied"] is True
    assert _eval({**base, "transfer_association_bps": 7501})["intra_group_relief_applied"] is True

    # s. 15OB 24-month holding / clawback cliff: 23 / 24 / 25
    cb23 = _eval({**base, "post_transfer_holding_months": 23})
    assert cb23["intra_group_relief_applied"] is False
    assert cb23["intra_group_relief_clawed_back"] is True
    assert cb23["exemption_basis"] == "fsie_s15ob_intra_group_relief_clawback"
    assert cb23["statutory_basis"] == "Cap. 112 s. 15OB (24-month clawback)"
    assert cb23["taxable_cents"] == 200_000_000

    # Clawback MUST NOT short-circuit Exception 1 (economic substance)
    cb23_with_sub = _eval({**base, "post_transfer_holding_months": 23, "meets_full_economic_substance": True})
    assert cb23_with_sub["intra_group_relief_clawed_back"] is True
    assert cb23_with_sub["fsie_exempt"] is True
    assert cb23_with_sub["exemption_basis"] == "fsie_s15k_full_economic_substance"

    # ip_disposal_gain eligible under s. 15OA, and clawback MUST NOT short-circuit Exception 2 (IP nexus)
    ip_ig_ok = _eval({**base, "income_type": "ip_disposal_gain"})
    assert ip_ig_ok["intra_group_relief_applied"] is True and ip_ig_ok["fsie_exempt"] is True
    ip_cb_nexus = _eval({
        **base,
        "income_type": "ip_disposal_gain",
        "post_transfer_holding_months": 23,
        "ip_asset_type": "patent",
        "nexus_qualifying_expenditure_cents": 500,
        "nexus_non_qualifying_expenditure_cents": 500,
    })
    assert ip_cb_nexus["intra_group_relief_clawed_back"] is True
    assert ip_cb_nexus["exempt_cents"] == 130_000_000
    assert ip_cb_nexus["taxable_cents"] == 70_000_000
    assert ip_cb_nexus["exemption_basis"] == "fsie_s15l_ip_nexus_partial_exemption"

    for m in (24, 25):
        ok = _eval({**base, "post_transfer_holding_months": m})
        assert ok["intra_group_relief_applied"] is True and ok["intra_group_relief_clawed_back"] is False

    # Pre-2024 intra-group relief s. 15OA did not apply
    pre24 = _eval({**base, "receipt_date": "2023-12-31", "income_type": "equity_disposal_gain"})
    assert pre24["intra_group_relief_applied"] is False and pre24["taxable_cents"] == 200_000_000


def test_two_tier_ftc_cap_and_zero_income_ftc() -> None:
    # First HK$2M at 8.25% = HK$165,000 (16,500,000 cents)
    r = _eval({
        "receipt_date": "2025-06-01",
        "income_type": "interest",
        "gross_income_cents": 200_000_000,
        "two_tier_elected": True,
        "foreign_tax_paid_cents": 20_000_000,
    })
    assert r["hk_gross_profits_tax_cents"] == 16_500_000
    assert r["ftc_credited_cents"] == 16_500_000
    assert r["net_hk_tax_payable_cents"] == 0

    # Zero-income FTC must yield 0 credit without dividing by zero
    zero = _eval({
        "receipt_date": "2025-06-01",
        "income_type": "interest",
        "gross_income_cents": 0,
        "foreign_tax_paid_cents": 500_000,
    })
    assert zero["hk_gross_profits_tax_cents"] == 0
    assert zero["ftc_eligible_cents"] == 0
    assert zero["ftc_credited_cents"] == 0
    assert zero["net_hk_tax_payable_cents"] == 0


def test_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        with TestClient(app) as client:
            for bad in (
                {},
                {"receipt_date": "2024-01-01", "income_type": "interest"},
                {"receipt_date": "2024-13-01", "income_type": "interest", "gross_income_cents": 100},
                {"receipt_date": "2024-01-01", "disposal_date": "2024-01-02", "income_type": "non_ip_disposal_gain", "gross_income_cents": 100},
                {"receipt_date": "2024-01-01", "income_type": "bogus", "gross_income_cents": 100},
                {"receipt_date": "2024-01-01", "income_type": "interest", "gross_income_cents": -1},
                {"receipt_date": "2024-01-01", "income_type": "interest", "gross_income_cents": True},
                {"receipt_date": "2024-01-01", "income_type": "interest", "gross_income_cents": 1.5},
                {"receipt_date": "2024-01-01", "income_type": "dividend", "gross_income_cents": 100, "equity_holding_bps": 10001},
                {"receipt_date": "2024-01-01", "income_type": "dividend", "gross_income_cents": 100, "is_mne_entity": "yes"},
                {"receipt_date": "2024-01-01", "income_type": "dividend", "gross_income_cents": 100, "unexpected_key": 1},
                {"receipt_date": "2024-01-01", "income_type": "dividend", "gross_income_cents": 100, "subject_to_tax": None},
                # Fail-closed: is_intra_group_transfer=True without post_transfer_holding_months
                {"receipt_date": "2024-06-01", "income_type": "non_ip_disposal_gain", "gross_income_cents": 100, "is_intra_group_transfer": True, "transfer_association_bps": 7500},
            ):
                resp = client.post(f"/v1/eval/{TOOL}", json=bad)
                assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
