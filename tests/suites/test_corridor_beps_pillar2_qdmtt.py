"""Boundary sweeps, FY 2023-2026 commencement/ETR/UTPR cliffs, and 422 validation for BEPS Pillar Two corridor."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules import corridor_beps_pillar2_qdmtt, load_fact_json


def _base_legs() -> dict[str, dict[str, int]]:
    return {
        "hk": {"net_globe_income_hkd_cents": 1_000_000_000, "adjusted_covered_taxes_hkd_cents": 100_000_000},
        "sg": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
        "uk": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
        "ie": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
    }


def test_pillar2_corridor_accounting_pack_and_tier_forward_compatibility() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert resp.status_code == 200
        names = {t["name"] for t in resp.json()["result"]["tools"]}
        assert {"hk_hkmtt_pillar2_eval", "hk_corridor_pillar2_qdmtt_eval"}.issubset(names)

        res = execute_tool(
            "hk_corridor_pillar2_qdmtt_eval",
            {
                "fiscal_year_start_date": "2025-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
                **_base_legs(),
            },
        )
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(corridor_beps_pillar2_qdmtt.LEAN_THEOREMS)
        assert len(res["lean_theorems"]) == 10
        assert res.get("lean_theorem_kinds")
        assert set(res["lean_theorem_kinds"].keys()) == set(res["lean_theorems"])
        assert all(v == "general_property" for v in res["lean_theorem_kinds"].values())
        for code in ("SG", "UK", "IE"):
            assert res["per_jurisdiction"][code]["verification_tier"] == "tier3_lean4_proved"
        # HK leg delegates directly to Lean-proved Cap. 112 HKMTT (tier3_lean4_proved, 5 theorems)
        assert res["per_jurisdiction"]["HK"]["verification_tier"] == "tier3_lean4_proved"
        assert len(res["per_jurisdiction"]["HK"]["lean_theorems"]) == 5
        assert res["per_jurisdiction"]["HK"].get("lean_theorem_kinds")
        direct_hk = execute_tool(
            "hk_hkmtt_pillar2_eval",
            {
                "fiscal_year_start_date": "2025-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
                **_base_legs()["hk"],
            },
        )
        assert res["per_jurisdiction"]["HK"]["lean_theorem_kinds"] == direct_hk["lean_theorem_kinds"]
        dom_res = execute_tool(
            "hk_corridor_pillar2_qdmtt_eval",
            {
                "fiscal_year_start_date": "2025-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
                "is_multinational_group": False,
                **_base_legs(),
            },
        )
        assert dom_res["verification_tier"] == "tier3_lean4_proved"
        assert dom_res["lean_theorems"] == list(corridor_beps_pillar2_qdmtt.LEAN_THEOREMS)
        assert dom_res.get("lean_theorem_kinds")
        assert dom_res["per_jurisdiction"]["HK"]["verification_tier"] == "tier2_boundary_swept"
        assert "lean_theorems" not in dom_res["per_jurisdiction"]["HK"]
        assert "lean_theorem_kinds" not in dom_res["per_jurisdiction"]["HK"]
        assert res["per_jurisdiction"]["HK"]["topup_tax_notification_due_months_after_fye"] == 6
        assert res["per_jurisdiction"]["SG"]["registration_or_notification_due_months_after_fye"] == 6
        assert res["per_jurisdiction"]["UK"]["registration_or_notification_due_months_after_fye"] == 6
        assert res["per_jurisdiction"]["IE"]["registration_or_notification_due_months_after_fye"] == 12
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize(
    ("fy_start", "expected_scope", "expected_utpr"),
    [
        ("2023-12-30", [], []),
        ("2023-12-31", ["UK", "IE"], []),
        ("2024-12-31", ["UK", "IE"], ["UK", "IE"]),
        ("2025-01-01", ["HK", "SG", "UK", "IE"], ["UK", "IE"]),
    ],
)
def test_pillar2_commencement_and_utpr_date_cliffs(
    fy_start: str, expected_scope: list[str], expected_utpr: list[str]
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": fy_start,
            "preceding_4yr_consolidated_revenues_eur_cents": [75_000_000_000, 75_000_000_000, 0, 0],
            **_base_legs(),
        },
    )
    assert res["in_qdmtt_scope_jurisdictions"] == expected_scope
    assert res["utpr_active_jurisdictions"] == expected_utpr


@pytest.mark.parametrize(
    ("rev_y2_eur_cents", "expected_count", "expected_utpr", "expected_iir", "expected_utpr_sh"),
    [
        (74_999_999_999, 0, [], False, False),
        (75_000_000_000, 4, ["UK", "IE"], True, True),
        (75_000_000_001, 4, ["UK", "IE"], True, True),
    ],
)
def test_pillar2_eur_750m_2_of_4_cent_cliff(
    rev_y2_eur_cents: int,
    expected_count: int,
    expected_utpr: list[str],
    expected_iir: bool,
    expected_utpr_sh: bool,
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [75_000_000_000, rev_y2_eur_cents, 0, 0],
            "upe_statutory_cit_rate_bps": 2100,
            **_base_legs(),
        },
    )
    assert res["in_qdmtt_scope_count"] == expected_count
    assert res["utpr_active_jurisdictions"] == expected_utpr
    assert res["transitional_utpr_safe_harbour_active"] is expected_utpr_sh
    assert res["per_jurisdiction"]["SG"]["iir_in_force"] is expected_iir
    assert res["per_jurisdiction"]["UK"]["iir_in_force"] is expected_iir
    assert res["per_jurisdiction"]["IE"]["iir_in_force"] is expected_iir
    assert res["per_jurisdiction"]["UK"]["utpr_in_force"] is expected_iir
    assert res["per_jurisdiction"]["IE"]["utpr_in_force"] is expected_iir
    assert res["per_jurisdiction"]["SG"]["utpr_in_force"] is False


def test_pillar2_exact_numeric_sbie_excess_qdmtt_and_fy2023_row() -> None:
    # FY2023 (2023-12-31): UK/IE commenced with 10.0% payroll / 8.0% tangible assets SBIE and 1500 bps CbCR ETR
    res_2023 = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2023-12-31",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "hk": {"net_globe_income_hkd_cents": 1_000_000_000, "adjusted_covered_taxes_hkd_cents": 100_000_000},
            "sg": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
            "uk": {
                "net_globe_income_cents": 10_000_000,
                "adjusted_covered_taxes_cents": 1_000_000,
                "eligible_payroll_cents": 10_000_000,
                "eligible_tangible_assets_cents": 5_000_000,
            },
            "ie": {
                "net_globe_income_cents": 10_000_000,
                "adjusted_covered_taxes_cents": 1_000_000,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": 5_000_000_000,
                "cbcr_profit_before_tax_eur_cents": 1_000_000_000,
                "cbcr_profit_before_tax_cents": 10_000_000,
                "cbcr_simplified_covered_taxes_cents": 1_500_000,
            },
        },
    )
    uk_23 = res_2023["per_jurisdiction"]["UK"]
    assert uk_23["sbie_payroll_rate_bps"] == 1000
    assert uk_23["sbie_tangible_asset_rate_bps"] == 800
    assert uk_23["sbie_total_cents"] == 1_400_000
    assert uk_23["excess_profit_cents"] == 8_600_000
    # ETR = 10%, shortfall = 5% of 8,600,000 = 430,000
    assert uk_23["qdmtt_topup_tax_cents"] == 430_000
    assert uk_23["safe_harbour_basis"] == "none"

    ie_23 = res_2023["per_jurisdiction"]["IE"]
    assert ie_23["cbcr_simplified_etr_threshold_bps"] == 1500
    assert ie_23["safe_harbour_qualified"] is True
    assert ie_23["safe_harbour_basis"] == "simplified_etr"
    assert ie_23["excess_profit_cents"] == 0
    assert ie_23["qdmtt_topup_tax_cents"] == 0

    # SG in FY2025: 9.6% payroll / 7.6% assets -> SBIE = 960,000 + 380,000 = 1,340,000
    res_2025 = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "hk": {"net_globe_income_hkd_cents": 1_000_000_000, "adjusted_covered_taxes_hkd_cents": 100_000_000},
            "sg": {
                "net_globe_income_cents": 10_000_000,
                "adjusted_covered_taxes_cents": 1_000_000,
                "eligible_payroll_cents": 10_000_000,
                "eligible_tangible_assets_cents": 5_000_000,
            },
            "uk": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 200_000_000},
            "ie": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 200_000_000},
        },
    )
    sg_25 = res_2025["per_jurisdiction"]["SG"]
    assert sg_25["sbie_payroll_rate_bps"] == 960
    assert sg_25["sbie_tangible_asset_rate_bps"] == 760
    assert sg_25["sbie_total_cents"] == 1_340_000
    assert sg_25["excess_profit_cents"] == 8_660_000
    # 5% of 8,660,000 = 433,000
    assert sg_25["qdmtt_topup_tax_cents"] == 433_000
    assert sg_25["safe_harbour_basis"] == "none"


@pytest.mark.parametrize(
    ("fy_start", "tax_cents", "expected_qualified", "expected_basis"),
    [
        ("2023-12-31", 1_499_999, False, "none"),
        ("2023-12-31", 1_500_000, True, "simplified_etr"),
        ("2024-01-01", 1_499_999, False, "none"),
        ("2024-01-01", 1_500_000, True, "simplified_etr"),
        ("2025-01-01", 1_599_999, False, "none"),
        ("2025-01-01", 1_600_000, True, "simplified_etr"),
        ("2026-01-01", 1_699_999, False, "none"),
        ("2026-01-01", 1_700_000, True, "simplified_etr"),
    ],
)
def test_pillar2_cbcr_simplified_etr_cliffs(
    fy_start: str, tax_cents: int, expected_qualified: bool, expected_basis: str
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": fy_start,
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            **_base_legs(),
            "uk": {
                "net_globe_income_cents": 10_000_000,
                "adjusted_covered_taxes_cents": tax_cents,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": 5_000_000_000,
                "cbcr_profit_before_tax_eur_cents": 1_000_000_000,
                "cbcr_profit_before_tax_cents": 10_000_000,
                "cbcr_simplified_covered_taxes_cents": tax_cents,
            },
        },
    )
    assert res["per_jurisdiction"]["UK"]["safe_harbour_qualified"] is expected_qualified
    assert res["per_jurisdiction"]["UK"]["safe_harbour_basis"] == expected_basis


@pytest.mark.parametrize(
    ("fy_start", "cit_bps", "expected_active"),
    [
        ("2025-12-31", 1999, False),
        ("2025-12-31", 2000, True),
        ("2025-12-31", 2001, True),
        ("2026-01-01", 2000, False),
        ("2026-01-01", 2500, False),
    ],
)
def test_pillar2_utpr_safe_harbour_rate_and_date_cliffs(
    fy_start: str, cit_bps: int, expected_active: bool
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": fy_start,
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "upe_jurisdiction": "OTHER",
            "upe_statutory_cit_rate_bps": cit_bps,
            **_base_legs(),
        },
    )
    assert res["transitional_utpr_safe_harbour_active"] is expected_active


def test_pillar2_sbie_monotonicity_2023_to_2034() -> None:
    prev_pay = 10_001
    prev_ast = 10_001
    for year in range(2023, 2035):
        fy = "2023-12-31" if year == 2023 else f"{year}-01-01"
        res = execute_tool(
            "hk_corridor_pillar2_qdmtt_eval",
            {
                "fiscal_year_start_date": fy,
                "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
                **_base_legs(),
            },
        )
        uk = res["per_jurisdiction"]["UK"]
        assert uk["sbie_payroll_rate_bps"] <= prev_pay
        assert uk["sbie_tangible_asset_rate_bps"] <= prev_ast
        prev_pay = uk["sbie_payroll_rate_bps"]
        prev_ast = uk["sbie_tangible_asset_rate_bps"]
    assert prev_pay == 500
    assert prev_ast == 500


def test_pillar2_unshielded_respects_utpr_sh_and_excess_profit() -> None:
    # FY2024 with OTHER UPE (no IIR): SG is pre-QDMTT low-tax (10%), UK/IE have UTPR active on 2024-12-31.
    # With 2000 bps UPE CIT, transitional UTPR safe harbour blocks UTPR exposure -> SG NOT exposed.
    # With 1999 bps UPE CIT, UTPR IS exposed -> SG exposed when excess profit > 0, excluded when SBIE >= income.
    legs_with_excess = _base_legs()
    legs_no_excess = {
        **_base_legs(),
        "sg": {
            "net_globe_income_cents": 100_000,
            "adjusted_covered_taxes_cents": 10_000,
            "eligible_payroll_cents": 2_000_000,  # 9.8% = 196,000 > 100,000 income
            "eligible_tangible_assets_cents": 0,
        },
    }
    sh_on = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2024-12-31",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "upe_jurisdiction": "OTHER",
            "upe_statutory_cit_rate_bps": 2000,
            **legs_with_excess,
        },
    )
    assert sh_on["transitional_utpr_safe_harbour_active"] is True
    assert sh_on["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"] == []

    sh_off = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2024-12-31",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "upe_jurisdiction": "OTHER",
            "upe_statutory_cit_rate_bps": 1999,
            **legs_with_excess,
        },
    )
    assert sh_off["transitional_utpr_safe_harbour_active"] is False
    assert sh_off["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"] == ["HK", "SG"]

    no_excess = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2024-12-31",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "upe_jurisdiction": "OTHER",
            "upe_statutory_cit_rate_bps": 1999,
            **legs_no_excess,
        },
    )
    assert no_excess["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"] == ["HK"]


def test_pillar2_wholly_domestic_group_scope_and_iir_utpr() -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2026-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "is_multinational_group": False,
            **_base_legs(),
        },
    )
    pj = res["per_jurisdiction"]
    assert pj["HK"]["in_pillar2_scope"] is False
    assert pj["SG"]["in_pillar2_scope"] is False
    assert pj["SG"]["iir_in_force"] is False
    assert pj["SG"]["utpr_in_force"] is False
    assert pj["UK"]["in_pillar2_scope"] is True
    assert pj["UK"]["iir_in_force"] is False
    assert pj["UK"]["utpr_in_force"] is False
    assert pj["IE"]["in_pillar2_scope"] is True
    assert pj["IE"]["iir_in_force"] is True
    assert pj["IE"]["utpr_in_force"] is False


def test_pillar2_missing_pre_2033_sbie_year_fails_closed() -> None:
    params = load_fact_json(corridor_beps_pillar2_qdmtt.FACT_FILE)
    params_missing = {
        **params,
        "sbie_transitional_bps_by_year": {
            k: v for k, v in params["sbie_transitional_bps_by_year"].items() if k != "2024"
        },
    }
    with pytest.raises(ValueError, match="Missing SBIE transitional rate for fiscal year 2024"):
        corridor_beps_pillar2_qdmtt._eval_foreign_qdmtt_leg(
            code="UK",
            leg_args={"net_globe_income_cents": 1_000_000, "adjusted_covered_taxes_cents": 100_000},
            fy_start_iso="2024-01-01",
            fiscal_year=2024,
            years_meeting_750m=2,
            is_mne=True,
            is_transition_year=False,
            params=params_missing,
        )
    with pytest.raises(ValueError, match="Missing SBIE transitional rate for fiscal year 2024 on exposure"):
        corridor_beps_pillar2_qdmtt._sbie_bps_for_year(2024, params_missing, "exposure")


def test_pillar2_pre_2023_no_exposure_does_not_fail_sbie_lookup() -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2022-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "upe_jurisdiction": "UK",
            **_base_legs(),
        },
    )
    assert res["in_qdmtt_scope_jurisdictions"] == []
    assert res["utpr_active_jurisdictions"] == []
    assert res["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"] == []


@pytest.mark.parametrize(
    ("fy_months", "expected_utpr_sh", "expected_exposed"),
    [
        (12, True, []),
        (13, False, ["HK", "SG"]),
    ],
)
def test_pillar2_utpr_safe_harbour_fy_months_cliff(
    fy_months: int, expected_utpr_sh: bool, expected_exposed: list[str]
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2024-12-31",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "fiscal_year_months": fy_months,
            "upe_jurisdiction": "OTHER",
            "upe_statutory_cit_rate_bps": 2000,
            **_base_legs(),
        },
    )
    assert res["transitional_utpr_safe_harbour_active"] is expected_utpr_sh
    assert res["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"] == expected_exposed


@pytest.mark.parametrize(
    ("is_transition_year", "expected_months"),
    [
        (False, 15),
        (True, 18),
    ],
)
def test_pillar2_transition_year_return_deadline(is_transition_year: bool, expected_months: int) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "is_transition_year": is_transition_year,
            **_base_legs(),
        },
    )
    for code in ("HK", "SG", "UK", "IE"):
        assert res["per_jurisdiction"][code]["topup_tax_return_due_months_after_fye"] == expected_months


@pytest.mark.parametrize(
    ("cbcr_rev_eur", "cbcr_pbt_eur", "expected_qualified", "expected_basis"),
    [
        (999_999_999, 99_999_999, True, "de_minimis"),
        (1_000_000_000, 99_999_999, False, "none"),
        (1_000_000_001, 99_999_999, False, "none"),
        (999_999_999, 100_000_000, False, "none"),
        (999_999_999, 100_000_001, False, "none"),
    ],
)
def test_pillar2_cbcr_de_minimis_revenue_and_pbt_cliffs(
    cbcr_rev_eur: int, cbcr_pbt_eur: int, expected_qualified: bool, expected_basis: str
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            **_base_legs(),
            "uk": {
                "net_globe_income_cents": 10_000_000,
                "adjusted_covered_taxes_cents": 1_000_000,
                "eligible_payroll_cents": 0,
                "eligible_tangible_assets_cents": 0,
                "cbcr_safe_harbour_elected": True,
                "cbcr_revenue_eur_cents": cbcr_rev_eur,
                "cbcr_profit_before_tax_eur_cents": cbcr_pbt_eur,
                "cbcr_profit_before_tax_cents": 10_000_000,
                "cbcr_simplified_covered_taxes_cents": 100_000,
            },
        },
    )
    assert res["per_jurisdiction"]["UK"]["safe_harbour_qualified"] is expected_qualified
    assert res["per_jurisdiction"]["UK"]["safe_harbour_basis"] == expected_basis


def test_pillar2_corridor_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        base_ok = {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            **_base_legs(),
        }
        bad_payloads = [
            {
                "fiscal_year_start_date": "2025-01-01",
                "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000],
                **_base_legs(),
            },
            {
                **base_ok,
                "sg": {
                    "net_globe_income_cents": 1_000_000_000,
                    "adjusted_covered_taxes_cents": 100_000_000,
                    "cbcr_safe_harbour_elected": True,
                },
            },
            {**base_ok, "is_multinational_group": None},
            {**base_ok, "is_transition_year": None},
            {**base_ok, "fiscal_year_months": None},
            {**base_ok, "upe_jurisdiction": None},
            {**base_ok, "upe_statutory_cit_rate_bps": None},
            {**base_ok, "sg": {**base_ok["sg"], "cbcr_safe_harbour_elected": None}},
            {**base_ok, "uk": {**base_ok["uk"], "eligible_payroll_cents": None}},
            {**base_ok, "ie": {**base_ok["ie"], "eligible_tangible_assets_cents": None}},
        ]
        for bad in bad_payloads:
            r = client.post("/v1/eval/hk_corridor_pillar2_qdmtt_eval", json=bad)
            assert r.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


@pytest.mark.parametrize("nested_flag", [False, None])
def test_pillar2_corridor_top_level_mne_flag_overrides_nested_hk(nested_flag: bool | None) -> None:
    legs = _base_legs()
    legs["hk"] = {**legs["hk"], "is_multinational_group": nested_flag}
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": "2025-01-01",
            "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
            "is_multinational_group": True,
            "upe_jurisdiction": "UK",
            **legs,
        },
    )
    hk = res["per_jurisdiction"]["HK"]
    assert res["is_multinational_group"] is True
    assert hk["in_pillar2_scope"] is True
    assert hk["hkmtt_topup_tax_hkd_cents"] > 0
    assert hk["wholly_domestic_mne_exclusion_applied"] is False
    assert "HK" in res["in_qdmtt_scope_jurisdictions"]
    assert "HK" not in res["unshielded_low_tax_foreign_iir_utpr_exposed_jurisdictions"]


@pytest.mark.parametrize(
    ("fy_start", "revenues"),
    [
        ("2024-01-01", [80_000_000_000, 80_000_000_000, 0, 0]),
        ("2025-01-01", [80_000_000_000, 0, 0, 0]),
    ],
)
def test_pillar2_corridor_wholly_domestic_pre_commencement_and_sub_threshold_tier(
    fy_start: str, revenues: list[int]
) -> None:
    res = execute_tool(
        "hk_corridor_pillar2_qdmtt_eval",
        {
            "fiscal_year_start_date": fy_start,
            "preceding_4yr_consolidated_revenues_eur_cents": revenues,
            "is_multinational_group": False,
            **_base_legs(),
        },
    )
    hk = res["per_jurisdiction"]["HK"]
    assert hk["in_pillar2_scope"] is False
    assert hk["wholly_domestic_mne_exclusion_applied"] is False
    assert hk["verification_tier"] == "tier2_boundary_swept"
    assert "lean_theorems" not in hk
    assert "lean_theorem_kinds" not in hk
