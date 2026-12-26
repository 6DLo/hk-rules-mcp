"""Tests for HK + US Banking AML & Sanctions Corridor (`hk_corridor_aml_sanctions_eval`, Issue #198)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_us_aml.json"


def test_corridor_hk_us_aml_worked_vectors() -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) == 7
    for vec in vectors:
        res = execute_tool(vec["tool"], vec["input"])
        for k, expected_val in vec["expect"].items():
            assert res[k] == expected_val, f"{vec['id']}: field {k!r} got {res[k]!r}, expected {expected_val!r}"
        if res["verification_tier"] == "tier3_lean4_proved":
            assert res["lean_theorems"], vec["id"]
            assert res.get("lean_theorem_kinds"), vec["id"]
        else:
            assert res["lean_theorems"] == [], vec["id"]
            assert not res.get("lean_theorem_kinds"), vec["id"]


def test_corridor_tier3_and_tier1_stepdown_receipts() -> None:
    tier3_res = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-12-01", "equity_holders_bps": [2500, 2500, 2500, 2500]},
            "us": {"assessment_date": "2026-12-01", "non_us_ubo_bps": [2500, 2500, 2500, 2500]},
        },
    )
    assert tier3_res["verification_tier"] == "tier3_lean4_proved"
    assert len(tier3_res["lean_theorems"]) == 10
    assert len(tier3_res["lean_theorem_kinds"]) == 10
    assert "verification_scope_note" not in tier3_res

    for hk_ov, us_ov in (
        ("va_bill_20261120_preview", "enacted_only"),
        ("enacted_only", "fincen_cdd_20261119_nprm_preview"),
        ("va_bill_20261120_preview", "fincen_cdd_20261119_nprm_preview"),
    ):
        step_res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {
                    "assessment_date": "2026-12-01",
                    "regulatory_overlay": hk_ov,
                    "va_service_activity": "va_custody",
                },
                "us": {
                    "assessment_date": "2026-12-01",
                    "us_regulatory_overlay": us_ov,
                },
            },
        )
        assert step_res["verification_tier"] == "tier1_official_vectors"
        assert step_res["lean_theorems"] == []
        assert not step_res.get("lean_theorem_kinds")
        assert isinstance(step_res.get("verification_scope_note"), str) and step_res["verification_scope_note"]


def test_corridor_ubo_retention_ofac_50pct_and_travel_rule_sweeps() -> None:
    # 1. 2499 / 2500 / 2501 bps strict-vs-inclusive UBO asymmetry
    for bps, exp_hk, exp_us in ((2499, 0, 0), (2500, 0, 1), (2501, 1, 1)):
        res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [bps, 2000]},
                "us": {"assessment_date": "2026-09-15", "non_us_ubo_bps": [bps, 2000]},
            },
        )
        assert res["hk_equity_ubo_count"] == exp_hk
        assert res["us_fincen_equity_ubo_count"] == exp_us
        assert res["delta_equity_ubo_count"] == exp_us - exp_hk

    # 2. OFAC 50% Rule 4999 vs 5000 vs 5001 bps aggregation
    for sdn2, exp_blocked in ((2499, False), (2500, True), (2501, True)):
        res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [2500, sdn2]},
                "us": {
                    "assessment_date": "2026-09-15",
                    "non_us_ubo_bps": [2500, sdn2],
                    "ofac_non_un_sdn_holdings_bps": [2500, sdn2],
                },
            },
        )
        assert res["us_ofac_blocked_by_50pct_rule"] is exp_blocked
        assert res["usd_correspondent_prohibited"] is exp_blocked
        assert res["hk_domestic_un_freeze_triggered"] is False

    # 3. Basic HK information is required on both sides of the US$3,000 threshold.
    for usd_c, exp_us_tr in ((299_999, False), (300_000, True), (300_001, True)):
        res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {
                    "assessment_date": "2026-09-15",
                    "transaction_kind": "wire_transfer",
                    "transaction_amount_cents": 799_999,
                    "is_occasional_transaction": True,
                },
                "us": {"assessment_date": "2026-09-15", "usd_amount_cents": usd_c},
            },
        )
        assert res["assessment_date"] == "2026-09-15"
        assert res["hk_domestic_receipt"]["full_cdd_triggered"] is False
        assert res["hk_transfer_information_level"] == "basic"
        assert res["hk_travel_rule_triggered"] is True
        assert res["us_travel_rule_triggered"] is exp_us_tr
        assert res["reconciled_travel_rule_required"] is True


def test_corridor_transfer_information_at_va_commencement() -> None:
    for date, kind, hkd_cents, usd_cents, level, us_required, combined in (
        ("2023-05-31", "va_transfer", 799_999, 100_000, "none", False, False),
        ("2023-05-31", "va_transfer", 2_340_000, 300_000, "none", True, True),
        ("2023-06-01", "va_transfer", 799_999, 100_000, "basic", False, True),
        ("2023-06-01", "va_transfer", 800_000, 100_000, "full", False, True),
        ("2023-06-01", "standard_occasional", 800_000, 0, "none", False, False),
    ):
        res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {
                    "assessment_date": date,
                    "institution_type": "sfc_vatp",
                    "transaction_kind": kind,
                    "transaction_amount_cents": hkd_cents,
                    "is_occasional_transaction": True,
                },
                "us": {"assessment_date": date, "usd_amount_cents": usd_cents},
            },
        )
        assert res["hk_transfer_information_level"] == res["hk_domestic_receipt"]["transfer_information_level"] == level
        assert res["hk_travel_rule_triggered"] is (level != "none")
        assert res["us_travel_rule_triggered"] is us_required
        assert res["reconciled_travel_rule_required"] is combined
        if kind == "standard_occasional":
            assert res["hk_domestic_receipt"]["full_cdd_triggered"] is True


def test_corridor_cta_date_cliffs_and_deadlines() -> None:
    # Pre-launch (2023-12-31) vs launch (2024-01-01)
    pre_launch = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2023-12-31"},
            "us": {"assessment_date": "2023-12-31", "entity_formation_jurisdiction": "US"},
        },
    )
    assert pre_launch["us_cta_boi_filing_required"] is False
    assert pre_launch["us_cta_boi_regime"] == "pre_cta_launch"
    assert pre_launch["us_cta_boi_deadline_date"] is None
    assert pre_launch["us_cta_deadline_requires_formation_date"] is False

    at_launch = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2024-01-01"},
            "us": {"assessment_date": "2024-01-01", "entity_formation_jurisdiction": "US"},
        },
    )
    assert at_launch["us_cta_boi_filing_required"] is True
    assert at_launch["us_cta_boi_deadline_days"] == 90
    assert at_launch["us_cta_boi_deadline_date"] is None
    assert at_launch["us_cta_deadline_requires_formation_date"] is True

    # 2024-12-31 vs 2025-01-01 assessment year default (omitted formation date)
    dec_2024 = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2024-12-31"},
            "us": {"assessment_date": "2024-12-31", "entity_formation_jurisdiction": "US"},
        },
    )
    assert dec_2024["us_cta_boi_deadline_days"] == 90
    assert dec_2024["us_cta_boi_deadline_date"] is None
    assert dec_2024["us_cta_deadline_requires_formation_date"] is True

    jan_2025 = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-01-01"},
            "us": {"assessment_date": "2025-01-01", "entity_formation_jurisdiction": "US"},
        },
    )
    assert jan_2025["us_cta_boi_deadline_days"] == 30
    assert jan_2025["us_cta_boi_deadline_date"] is None
    assert jan_2025["us_cta_deadline_requires_formation_date"] is True

    # Exact formation date deadlines under pre-IFR rules
    pre_2024_formed = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-01-01"},
            "us": {
                "assessment_date": "2025-01-01",
                "entity_formation_jurisdiction": "US",
                "entity_formation_or_registration_date": "2023-12-31",
            },
        },
    )
    assert pre_2024_formed["us_cta_boi_deadline_days"] == 0
    assert pre_2024_formed["us_cta_boi_deadline_date"] == "2025-01-01"
    assert pre_2024_formed["us_cta_deadline_requires_formation_date"] is False

    formed_2024_last_day = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-01-01"},
            "us": {
                "assessment_date": "2025-01-01",
                "entity_formation_jurisdiction": "US",
                "entity_formation_or_registration_date": "2024-12-31",
            },
        },
    )
    assert formed_2024_last_day["us_cta_boi_deadline_days"] == 90
    assert formed_2024_last_day["us_cta_boi_deadline_date"] == "2025-03-31"

    formed_2025_first_day = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-01-01"},
            "us": {
                "assessment_date": "2025-01-01",
                "entity_formation_jurisdiction": "US",
                "entity_formation_or_registration_date": "2025-01-01",
            },
        },
    )
    assert formed_2025_first_day["us_cta_boi_deadline_days"] == 30
    assert formed_2025_first_day["us_cta_boi_deadline_date"] == "2025-01-31"

    # 2025-03-20 (pre-IFR) vs 2025-03-21 (foreign-only IFR) cliff for US entity
    pre_ifr = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-03-20"},
            "us": {"assessment_date": "2025-03-20", "entity_formation_jurisdiction": "US"},
        },
    )
    assert pre_ifr["us_cta_boi_filing_required"] is True
    assert pre_ifr["us_cta_boi_regime"] == "pre_ifr_all_reporting_companies"

    at_ifr = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2025-03-21"},
            "us": {"assessment_date": "2025-03-21", "entity_formation_jurisdiction": "US"},
        },
    )
    assert at_ifr["us_cta_boi_filing_required"] is False
    assert at_ifr["us_cta_boi_regime"] == "foreign_only_ifr"
    assert "us_ofac_10y_cta_foreign_only_ifr" in at_ifr["regime_applied"]

    # Foreign entity IFR deadline rules (before vs on/after FR effective 2025-03-26) + final rule 2026-08-14
    foreign_pre_ifr_eff = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-08-13"},
            "us": {
                "assessment_date": "2026-08-13",
                "entity_formation_jurisdiction": "HK",
                "registered_to_do_business_in_us_state": True,
                "entity_formation_or_registration_date": "2025-03-25",
            },
        },
    )
    assert foreign_pre_ifr_eff["us_cta_boi_regime"] == "foreign_only_ifr"
    assert foreign_pre_ifr_eff["us_cta_boi_deadline_date"] == "2025-04-25"
    assert foreign_pre_ifr_eff["us_cta_boi_deadline_days"] == 30

    foreign_at_ifr_eff = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-08-13"},
            "us": {
                "assessment_date": "2026-08-13",
                "entity_formation_jurisdiction": "HK",
                "registered_to_do_business_in_us_state": True,
                "entity_formation_or_registration_date": "2025-03-26",
            },
        },
    )
    assert foreign_at_ifr_eff["us_cta_boi_regime"] == "foreign_only_ifr"
    assert foreign_at_ifr_eff["us_cta_boi_deadline_date"] == "2025-04-25"
    assert foreign_at_ifr_eff["us_cta_boi_deadline_days"] == 30

    foreign_post_ifr_eff = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-08-14"},
            "us": {
                "assessment_date": "2026-08-14",
                "entity_formation_jurisdiction": "HK",
                "registered_to_do_business_in_us_state": True,
                "entity_formation_or_registration_date": "2025-03-27",
            },
        },
    )
    assert foreign_post_ifr_eff["us_cta_boi_regime"] == "foreign_only_final"
    assert "us_ofac_10y_cta_foreign_only_final" in foreign_post_ifr_eff["regime_applied"]
    assert foreign_post_ifr_eff["us_cta_boi_deadline_date"] == "2025-04-26"
    assert foreign_post_ifr_eff["us_cta_boi_deadline_days"] == 30


def test_corridor_un_gazetted_control_only_ofac_no_nexus_and_retention_over_10y() -> None:
    # Non-empty UN-gazetted holdings: 4999 vs 5000 bps and combined OFAC + UN = 5000
    for un_b, ofac_b, exp_hk_freeze, exp_us_50 in (
        ([4999], [], False, False),
        ([5000], [], True, True),
        ([2500], [2500], False, True),
    ):
        res = execute_tool(
            "hk_corridor_aml_sanctions_eval",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [5000, 5000]},
                "us": {
                    "assessment_date": "2026-09-15",
                    "non_us_ubo_bps": [5000, 5000],
                    "un_gazetted_holdings_bps": un_b,
                    "ofac_non_un_sdn_holdings_bps": ofac_b,
                },
            },
        )
        assert res["aggregate_un_gazetted_bps"] == sum(un_b)
        assert res["aggregate_ofac_sdn_bps"] == sum(un_b) + sum(ofac_b)
        assert res["hk_domestic_un_freeze_triggered"] is exp_hk_freeze
        assert res["us_ofac_blocked_by_50pct_rule"] is exp_us_50
        assert res["usd_correspondent_prohibited"] is exp_us_50

    # Control-only OFAC SDN (<50% ownership): 50% rule is False, control flag + warning True,
    # USD prohibited follows explicit block_on_sdn_control_policy flag.
    ctrl_warn = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [4900, 5100]},
            "us": {
                "assessment_date": "2026-09-15",
                "non_us_ubo_bps": [4900, 5100],
                "ofac_non_un_sdn_holdings_bps": [4900],
                "ofac_sdn_controls_entity": True,
                "block_on_sdn_control_policy": False,
            },
        },
    )
    assert ctrl_warn["us_ofac_blocked_by_50pct_rule"] is False
    assert ctrl_warn["us_ofac_sdn_control_flag"] is True
    assert isinstance(ctrl_warn["us_ofac_sdn_control_risk_warning"], str)
    assert "ownership only" in ctrl_warn["us_ofac_sdn_control_risk_warning"].lower()
    assert ctrl_warn["usd_correspondent_prohibited"] is False

    ctrl_blocked = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [4900, 5100]},
            "us": {
                "assessment_date": "2026-09-15",
                "non_us_ubo_bps": [4900, 5100],
                "ofac_non_un_sdn_holdings_bps": [4900],
                "ofac_sdn_controls_entity": True,
                "block_on_sdn_control_policy": True,
            },
        },
    )
    assert ctrl_blocked["us_ofac_blocked_by_50pct_rule"] is False
    assert ctrl_blocked["us_ofac_sdn_control_flag"] is True
    assert ctrl_blocked["usd_correspondent_prohibited"] is True

    # has_usd_clearing_or_us_nexus=False suppresses US CDD, NPRM ITIN check, refresh, OFAC retention, blocking, Travel Rule
    no_nexus = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {
                "assessment_date": "2026-12-01",
                "equity_holders_bps": [5000, 5000],
                "transaction_kind": "wire_transfer",
                "transaction_amount_cents": 500_000,
                "is_occasional_transaction": True,
            },
            "us": {
                "assessment_date": "2026-12-01",
                "us_regulatory_overlay": "fincen_cdd_20261119_nprm_preview",
                "has_usd_clearing_or_us_nexus": False,
                "non_us_ubo_bps": [5000, 5000],
                "ofac_non_un_sdn_holdings_bps": [5000],
                "ofac_sdn_controls_entity": True,
                "block_on_sdn_control_policy": True,
                "usd_amount_cents": 500_000,
                "submitted_id_type": "itin",
            },
        },
    )
    assert no_nexus["us_fincen_equity_ubo_count"] == 0
    assert no_nexus["us_fincen_control_person_count"] == 0
    assert no_nexus["us_ofac_retention_years"] == 0
    assert no_nexus["reconciled_retention_years"] == 5
    assert no_nexus["usd_correspondent_prohibited"] is False
    assert no_nexus["us_travel_rule_triggered"] is False
    assert no_nexus["hk_transfer_information_level"] == "basic"
    assert no_nexus["reconciled_travel_rule_required"] is True
    assert no_nexus["us_repeat_account_bo_cert_required"] is False
    assert no_nexus["us_submitted_owner_id_valid"] is True
    assert no_nexus["reconciled_material_trigger_refresh_required"] is False

    # Individual customer under NPRM + ITIN: corporate CDD does not apply
    ind_nprm = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-12-01", "customer_type": "individual"},
            "us": {
                "assessment_date": "2026-12-01",
                "us_regulatory_overlay": "fincen_cdd_20261119_nprm_preview",
                "submitted_id_type": "itin",
            },
        },
    )
    assert ind_nprm["us_submitted_owner_id_valid"] is True
    assert ind_nprm["reconciled_material_trigger_refresh_required"] is False
    assert ind_nprm["us_repeat_account_bo_cert_required"] is False

    # HK retention > 10 years wins reconciled retention
    ret_12y = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-09-15", "authority_written_retention_years": 12},
            "us": {"assessment_date": "2026-09-15"},
        },
    )
    assert ret_12y["hk_retention_years"] == 12
    assert ret_12y["us_ofac_retention_years"] == 10
    assert ret_12y["reconciled_retention_years"] == 12
    assert ret_12y["retention_gap_years"] == 0

    # Explicit null accepted for all 4 US bps arrays when hk.equity_holders_bps is empty
    from hk_rules_mcp.rules.corridor_hk_us_aml import TOOLS

    us_props = TOOLS[0]["inputSchema"]["properties"]["us"]["properties"]
    for field in (
        "non_us_ubo_bps",
        "us_person_ubo_bps",
        "ofac_non_un_sdn_holdings_bps",
        "un_gazetted_holdings_bps",
    ):
        assert us_props[field]["type"] == ["array", "null"], f"{field} schema type mismatch"

    null_arrays = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {"assessment_date": "2026-09-15"},
            "us": {
                "assessment_date": "2026-09-15",
                "non_us_ubo_bps": None,
                "us_person_ubo_bps": None,
                "ofac_non_un_sdn_holdings_bps": None,
                "un_gazetted_holdings_bps": None,
            },
        },
    )
    assert null_arrays["ok"] is True
    assert null_arrays["aggregate_ofac_sdn_bps"] == 0


def test_corridor_compare_and_audit_draft_sop_gap_detection() -> None:
    cmp_res = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {
                    "label": "pre_2025_03_12_ofac_5y",
                    "rule_id": "hk_corridor_aml_sanctions_eval",
                    "arguments": {
                        "hk": {"assessment_date": "2025-03-11"},
                        "us": {"assessment_date": "2025-03-11"},
                    },
                },
                {
                    "label": "post_2025_03_12_ofac_10y",
                    "rule_id": "hk_corridor_aml_sanctions_eval",
                    "arguments": {
                        "hk": {"assessment_date": "2025-03-12"},
                        "us": {"assessment_date": "2025-03-12"},
                    },
                },
            ]
        },
    )
    assert cmp_res["scenarios_compared"] == 2
    assert cmp_res["scenarios"][0]["receipt"]["reconciled_retention_years"] == 5
    assert cmp_res["scenarios"][1]["receipt"]["reconciled_retention_years"] == 10

    audit_res = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "stale_5yr_sop_on_usd_account",
                    "rule_id": "hk_corridor_aml_sanctions_eval",
                    "arguments": {
                        "hk": {"assessment_date": "2026-12-19"},
                        "us": {"assessment_date": "2026-12-19", "has_usd_clearing_or_us_nexus": True},
                    },
                    "asserted_field": "reconciled_retention_years",
                    "claimed_value": 5,
                },
                {
                    "claim_id": "verified_10yr_ofac_floor",
                    "rule_id": "hk_corridor_aml_sanctions_eval",
                    "arguments": {
                        "hk": {"assessment_date": "2026-12-19"},
                        "us": {"assessment_date": "2026-12-19", "has_usd_clearing_or_us_nexus": True},
                    },
                    "asserted_field": "reconciled_retention_years",
                    "claimed_value": 10,
                },
            ]
        },
    )
    assert audit_res["all_passed"] is False
    assert audit_res["failed_count"] == 1
    assert audit_res["findings"][0]["actual_value"] == 10


def test_corridor_trust_independent_us_ubos() -> None:
    trust_res = execute_tool(
        "hk_corridor_aml_sanctions_eval",
        {
            "hk": {
                "assessment_date": "2026-12-19",
                "customer_type": "trust",
                "equity_holders_bps": [],
                "beneficial_owners_verified": True,
            },
            "us": {
                "assessment_date": "2026-12-19",
                "non_us_ubo_bps": [5000, 5000],
            },
        },
    )
    assert trust_res["us_fincen_equity_ubo_count"] == 2
    assert trust_res["hk_domestic_receipt"]["ubo_verification_satisfied"] is True


def _corridor(hk: dict[str, Any], us: dict[str, Any] | None = None) -> dict[str, Any]:
    date = "2026-12-19"
    args = {"hk": {"assessment_date": date, **hk}, "us": {"assessment_date": date, **(us or {})}}
    res = execute_tool("hk_corridor_aml_sanctions_eval", args)
    # The HK leg must never disagree with the domestic tool for the same facts.
    direct = execute_tool("hk_cap615_amlo_eval", args["hk"])
    assert set(res["hk_domestic_receipt"].keys()) == set(direct.keys()), args
    assert ("lean_theorem_kinds" in res["hk_domestic_receipt"]) == bool(direct["lean_theorems"]), args
    for key, value in res["hk_domestic_receipt"].items():
        assert direct[key] == value, (args, key)
    return res


def test_corridor_hk_leg_needs_owner_evidence_and_assessed_pep_risk() -> None:
    # (customer type, HK holdings, US holdings, evidence that counts, evidence that does not)
    owners, official = "beneficial_owners_verified", "has_senior_managing_official_verified"
    for customer, shares, us_shares, counts, ignored in (
        ("corporation", [2501], [2501], owners, official),
        ("corporation", [2500] * 4, [2500] * 4, official, owners),
        ("trust", [], [2501], owners, official),
    ):
        for flags, satisfied in (({}, False), ({ignored: True}, False), ({counts: True}, True)):
            hk = {"customer_type": customer, "equity_holders_bps": shares, **flags}
            leg = _corridor(hk, {"non_us_ubo_bps": us_shares})["hk_domestic_receipt"]
            assert leg["ubo_verification_satisfied"] is satisfied, hk
            assert leg["ubo_senior_managing_official_fallback_applied"] is (counts == official)

    # A former non-HK PEP is relieved only by an explicit non-high assessment.
    for risk, approval in (({}, True), ({"pep_residual_risk_high": None}, True),
                           ({"pep_residual_risk_high": True}, True), ({"pep_residual_risk_high": False}, False)):
        leg = _corridor({"pep_category": "former_non_hk_pep", **risk})["hk_domestic_receipt"]
        assert leg["pep_mandatory_senior_mgmt_approval"] is approval, risk


def test_corridor_occasional_pep_and_retention_scope() -> None:
    for overlay in ("enacted_only", "va_bill_20261120_preview"):
        for risk, mode in ((True, "s15_risk_based_occasional_tx"), (False, "not_applicable_occasional_tx")):
            leg = _corridor(
                {
                    "regulatory_overlay": overlay,
                    "transaction_kind": "standard_occasional",
                    "transaction_amount_cents": 1,
                    "pep_category": "non_hk_pep",
                    "pep_residual_risk_high": risk,
                }
            )["hk_domestic_receipt"]
            assert leg["full_cdd_triggered"] is False
            assert leg["pep_mandatory_senior_mgmt_approval"] is False
            assert leg["pep_edd_mode"] == mode

    # HK keeps the longer of 5 years and the written notice; the corridor keeps the longer of the two legs.
    for notice, hk_years, reconciled in ((0, 5, 10), (10, 10, 10), (11, 11, 11), (100, 100, 100)):
        res = _corridor({"authority_written_retention_years": notice})
        assert (res["hk_retention_years"], res["reconciled_retention_years"]) == (hk_years, reconciled)


def test_corridor_trust_us_holdings_do_not_change_the_hk_leg() -> None:
    trust = {"customer_type": "trust", "beneficial_owners_verified": True}
    without_us = _corridor(trust)
    assert without_us["us_fincen_equity_ubo_count"] == 0
    for non_us, us_person, count in (([2499], [], 0), ([2500], [], 1), ([], [2500], 1), ([5000], [2500, 2499], 2)):
        res = _corridor(trust, {"non_us_ubo_bps": non_us, "us_person_ubo_bps": us_person})
        assert res["us_fincen_equity_ubo_count"] == count
        assert res["hk_equity_ubo_count"] == 0
        assert res["hk_domestic_receipt"] == without_us["hk_domestic_receipt"]


def test_corridor_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid = {
            "hk": {"assessment_date": "2026-12-19"},
            "us": {"assessment_date": "2026-12-19"},
        }
        assert client.post("/v1/eval/hk_corridor_aml_sanctions_eval", json=valid).status_code == 200
        # Effective minimum date cliff: 2018-05-11 succeeds
        assert (
            client.post(
                "/v1/eval/hk_corridor_aml_sanctions_eval",
                json={"hk": {"assessment_date": "2018-05-11"}, "us": {"assessment_date": "2018-05-11"}},
            ).status_code
            == 200
        )

        bad_payloads: list[dict[str, Any]] = [
            {},
            {"hk": {"assessment_date": "2026-12-19"}},
            # HK-leg limits and trust holdings are enforced through the corridor too.
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "trust", "equity_holders_bps": [1]},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [1]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "trust"},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [5000], "us_person_ubo_bps": [5001]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "authority_written_retention_years": 101},
                "us": {"assessment_date": "2026-12-19"},
            },
            {
                "hk": {
                    "assessment_date": "2026-12-19",
                    "transaction_kind": "standard_occasional",
                    "is_occasional_transaction": False,
                },
                "us": {"assessment_date": "2026-12-19"},
            },
            {"hk": {"assessment_date": "2026-12-19"}, "us": {"assessment_date": "2026-12-19"}, "extra": 1},
            {"hk": {"assessment_date": "2026-12-19"}, "us": {"assessment_date": "2026-12-19", "bad": 1}},
            # US FinCEN CDD 2018-05-11 minimum date cliff
            {"hk": {"assessment_date": "2018-05-10"}, "us": {"assessment_date": "2018-05-10"}},
            # Mismatched assessment_date across HK and US legs
            {"hk": {"assessment_date": "2026-12-18"}, "us": {"assessment_date": "2026-12-19"}},
            # Non-empty hk.equity_holders_bps with both US arrays omitted or null
            {"hk": {"assessment_date": "2026-12-19", "equity_holders_bps": [5000]}, "us": {"assessment_date": "2026-12-19"}},
            {
                "hk": {"assessment_date": "2026-12-19", "equity_holders_bps": [5000]},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": None, "us_person_ubo_bps": None},
            },
            # Multiset mismatch between hk.equity_holders_bps and US arrays
            {
                "hk": {"assessment_date": "2026-12-19", "equity_holders_bps": [2500, 2500]},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [5000]},
            },
            {
                "hk": {"assessment_date": "2026-12-19"},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [5000]},
            },
            # Positive USD transfer amount with non-wire / non-VA transaction kind
            {
                "hk": {"assessment_date": "2026-12-19", "transaction_kind": "account_relationship"},
                "us": {"assessment_date": "2026-12-19", "usd_amount_cents": 100},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "transaction_kind": "standard_occasional"},
                "us": {"assessment_date": "2026-12-19", "usd_amount_cents": 100},
            },
            # Formation date after assessment_date
            {
                "hk": {"assessment_date": "2026-12-19"},
                "us": {
                    "assessment_date": "2026-12-19",
                    "entity_formation_or_registration_date": "2026-12-20",
                },
            },
            {
                "hk": {"assessment_date": "2026-11-18"},
                "us": {
                    "assessment_date": "2026-11-18",
                    "us_regulatory_overlay": "fincen_cdd_20261119_nprm_preview",
                },
            },
            {
                "hk": {"assessment_date": "2026-12-19"},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [6000], "us_person_ubo_bps": [5000]},
            },
            {
                "hk": {"assessment_date": "2026-12-19"},
                "us": {
                    "assessment_date": "2026-12-19",
                    "ofac_non_un_sdn_holdings_bps": [6000],
                    "un_gazetted_holdings_bps": [5000],
                },
            },
            {
                "hk": {"assessment_date": "2026-12-19"},
                "us": {"assessment_date": "2026-12-19", "usd_amount_cents": 100.5},
            },
            # Entity-only sanctions holdings and control flags rejected for individuals
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "individual"},
                "us": {"assessment_date": "2026-12-19", "non_us_ubo_bps": [5000]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "individual"},
                "us": {"assessment_date": "2026-12-19", "us_person_ubo_bps": [5000]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "individual"},
                "us": {"assessment_date": "2026-12-19", "ofac_non_un_sdn_holdings_bps": [2500]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "individual"},
                "us": {"assessment_date": "2026-12-19", "un_gazetted_holdings_bps": [5000]},
            },
            {
                "hk": {"assessment_date": "2026-12-19", "customer_type": "individual"},
                "us": {"assessment_date": "2026-12-19", "ofac_sdn_controls_entity": True},
            },
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_corridor_aml_sanctions_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
