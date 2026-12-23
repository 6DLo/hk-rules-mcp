"""Tests for Cap. 615 AMLO Schedule 2 CDD & Part 5B VA gates (`hk_cap615_amlo_eval`, Issue #197)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap615_amlo_cdd_gates.json"

PARITY_KEYS: tuple[str, ...] = (
    "rule_id",
    "verification_tier",
    "assessment_date",
    "regulatory_overlay",
    "regime_applied",
    "institution_type",
    "customer_type",
    "ubo_statutory_threshold_bps",
    "ubo_threshold_is_strict_gt",
    "ubo_equity_qualifying_count",
    "ubo_senior_managing_official_fallback_applied",
    "ubo_verification_satisfied",
    "s13a_va_travel_rule_in_force",
    "occasional_cdd_floor_cents",
    "full_cdd_triggered",
    "transfer_information_level",
    "travel_rule_triggered",
    "pep_mandatory_senior_mgmt_approval",
    "pep_edd_mode",
    "remote_s9_additional_measures_required",
    "va_authorization_required",
    "va_authorization_route",
    "va_bank_blanket_exemption_available",
    "va_transitional_window_days",
    "va_min_paid_up_capital_cents",
    "max_unlicensed_va_fine_cents",
    "max_unlicensed_va_imprisonment_months",
    "min_record_retention_years",
    "lean_theorems",
)


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        try:
            with p.open("rb") as fh:
                if fh.read(4) == b"\x7fELF":
                    return False
        except OSError:
            return False
    return True


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if _is_runnable_binary(p):
            return p
    if sys.platform == "win32":
        exe_candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_candidate):
            return exe_candidate
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(candidate):
        return candidate
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(
            f"Compiled Lean binary not found at {candidate}. "
            "Run `python3 scripts/lean_audit.py --emit-generated && lake build HKRules HKRulesRegistry hk-rules` "
            "(or `bash scripts/check.sh`) first."
        )
    return None


def test_cap615_worked_vectors() -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = suite["vectors"]
    assert len(vectors) == 13
    for vec in vectors:
        res = execute_tool(vec["tool"], vec["input"])
        for k, expected_val in vec["expect"].items():
            assert res[k] == expected_val, f"{vec['id']}: field {k!r} got {res[k]!r}, expected {expected_val!r}"


def test_cap615_ubo_strict_gt_2500_bps_boundary_sweep() -> None:
    for bps, expected_cnt, expected_fallback in (
        (2499, 0, True),
        (2500, 0, True),
        (2501, 1, False),
    ):
        unverified = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": "2026-06-01",
                "customer_type": "corporation",
                "equity_holders_bps": [bps, 2000],
                "beneficial_owners_verified": False,
                "has_senior_managing_official_verified": False,
            },
        )
        assert unverified["ubo_equity_qualifying_count"] == expected_cnt
        assert unverified["ubo_senior_managing_official_fallback_applied"] is expected_fallback
        assert unverified["ubo_verification_satisfied"] is False

        bo_only = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": "2026-06-01",
                "customer_type": "corporation",
                "equity_holders_bps": [bps, 2000],
                "beneficial_owners_verified": True,
                "has_senior_managing_official_verified": False,
            },
        )
        assert bo_only["ubo_verification_satisfied"] is (expected_cnt > 0)

        smo_only = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": "2026-06-01",
                "customer_type": "corporation",
                "equity_holders_bps": [bps, 2000],
                "beneficial_owners_verified": False,
                "has_senior_managing_official_verified": True,
            },
        )
        assert smo_only["ubo_verification_satisfied"] is expected_fallback


def test_cap615_ubo_verification_and_trust_roles() -> None:
    # Corporation with controlling person bypasses SMO fallback and requires beneficial_owners_verified.
    ctrl_unverified = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "customer_type": "corporation",
            "equity_holders_bps": [2500, 2500],
            "controlling_natural_person_count": 1,
            "beneficial_owners_verified": False,
            "has_senior_managing_official_verified": True,
        },
    )
    assert ctrl_unverified["ubo_senior_managing_official_fallback_applied"] is False
    assert ctrl_unverified["ubo_verification_satisfied"] is False

    ctrl_verified = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "customer_type": "corporation",
            "equity_holders_bps": [2500, 2500],
            "controlling_natural_person_count": 1,
            "beneficial_owners_verified": True,
            "has_senior_managing_official_verified": False,
        },
    )
    assert ctrl_verified["ubo_senior_managing_official_fallback_applied"] is False
    assert ctrl_verified["ubo_verification_satisfied"] is True

    # Trusts have no 25% equity threshold; verification relies solely on beneficial_owners_verified.
    for bo_flag in (False, True):
        trust_res = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": "2026-12-19",
                "customer_type": "trust",
                "equity_holders_bps": [],
                "controlling_natural_person_count": 1,
                "beneficial_owners_verified": bo_flag,
                "has_senior_managing_official_verified": not bo_flag,
            },
        )
        assert trust_res["ubo_equity_qualifying_count"] == 0
        assert trust_res["ubo_senior_managing_official_fallback_applied"] is False
        assert trust_res["ubo_verification_satisfied"] is bo_flag


def test_cap615_pep_fail_closed_and_occasional_tx_scope() -> None:
    # Former non-HK PEP: pre-2023 always mandatory s. 10 EDD; post-2023 requires explicit False for relief.
    for risk_val, exp_pre_appr, exp_pre_mode, exp_post_appr, exp_post_mode in (
        (None, True, "mandatory_s10_edd", True, "mandatory_s10_edd"),
        (True, True, "mandatory_s10_edd", True, "mandatory_s10_edd"),
        (False, True, "mandatory_s10_edd", False, "risk_based_former_pep_s10_3"),
    ):
        for assess_date, exp_appr, exp_mode in (
            ("2023-05-31", exp_pre_appr, exp_pre_mode),
            ("2023-06-01", exp_post_appr, exp_post_mode),
        ):
            payload: dict[str, Any] = {
                "assessment_date": assess_date,
                "customer_type": "individual",
                "pep_category": "former_non_hk_pep",
                "transaction_kind": "account_relationship",
                "is_occasional_transaction": False,
            }
            if risk_val is not None:
                payload["pep_residual_risk_high"] = risk_val
            res = execute_tool("hk_cap615_amlo_eval", payload)
            assert res["pep_mandatory_senior_mgmt_approval"] is exp_appr, (assess_date, risk_val)
            assert res["pep_edd_mode"] == exp_mode, (assess_date, risk_val)

            # Explicit null matches omitted.
            payload["pep_residual_risk_high"] = risk_val
            res_null = execute_tool("hk_cap615_amlo_eval", payload)
            assert res_null["pep_mandatory_senior_mgmt_approval"] is exp_appr
            assert res_null["pep_edd_mode"] == exp_mode

    # Domestic & intl-org PEPs stay risk-based when risk is False or unassessed.
    for pep_cat in ("hk_domestic_pep", "intl_org_pep"):
        for risk_val, exp_appr, exp_mode in (
            (None, False, "risk_based_domestic_or_intl_org_pep"),
            (False, False, "risk_based_domestic_or_intl_org_pep"),
            (True, True, "mandatory_s10_edd"),
        ):
            res = execute_tool(
                "hk_cap615_amlo_eval",
                {
                    "assessment_date": "2026-12-19",
                    "customer_type": "individual",
                    "pep_category": pep_cat,
                    "pep_residual_risk_high": risk_val,
                    "transaction_kind": "account_relationship",
                },
            )
            assert res["pep_mandatory_senior_mgmt_approval"] is exp_appr
            assert res["pep_edd_mode"] == exp_mode

    # Former HK/intl PEP uses s. 10(3) slug post-2023 when not high risk.
    for assess_date, exp_non_high_mode in (
        ("2023-05-31", "risk_based_domestic_or_intl_org_pep"),
        ("2023-06-01", "risk_based_former_pep_s10_3"),
    ):
        for risk_val, exp_appr, exp_mode in (
            (None, False, exp_non_high_mode),
            (False, False, exp_non_high_mode),
            (True, True, "mandatory_s10_edd"),
        ):
            res = execute_tool(
                "hk_cap615_amlo_eval",
                {
                    "assessment_date": assess_date,
                    "customer_type": "individual",
                    "pep_category": "former_hk_or_intl_pep",
                    "pep_residual_risk_high": risk_val,
                    "transaction_kind": "account_relationship",
                },
            )
            assert res["pep_mandatory_senior_mgmt_approval"] is exp_appr
            assert res["pep_edd_mode"] == exp_mode

    # Occasional transactions bypass s. 10(1)-(2) mandatory approval.
    for pep_cat in ("non_hk_pep", "former_non_hk_pep", "hk_domestic_pep", "intl_org_pep", "former_hk_or_intl_pep"):
        for risk_val, exp_mode in (
            (None, "not_applicable_occasional_tx"),
            (False, "not_applicable_occasional_tx"),
            (True, "s15_risk_based_occasional_tx"),
        ):
            res = execute_tool(
                "hk_cap615_amlo_eval",
                {
                    "assessment_date": "2026-12-19",
                    "customer_type": "individual",
                    "pep_category": pep_cat,
                    "pep_residual_risk_high": risk_val,
                    "transaction_kind": "standard_occasional",
                    "transaction_amount_cents": 1,
                },
            )
            assert res["pep_mandatory_senior_mgmt_approval"] is False
            assert res["pep_edd_mode"] == exp_mode


def test_cap615_standard_occasional_default_and_retention_cap() -> None:
    res = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "customer_type": "individual",
            "transaction_kind": "standard_occasional",
            "transaction_amount_cents": 1,
            "authority_written_retention_years": 16,
        },
    )
    assert res["occasional_cdd_floor_cents"] == 12_000_000
    assert res["full_cdd_triggered"] is False
    assert res["min_record_retention_years"] == 16

    res_100 = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "customer_type": "individual",
            "authority_written_retention_years": 100,
        },
    )
    assert res_100["min_record_retention_years"] == 100


def _sch2_boundary_cases() -> Iterator[tuple[dict[str, Any], int, str]]:
    # Independent Sch. 2 s. 3 CDD floors and ss. 12, 13A information duties.
    for date, institution, kind, floor, covered in (
        ("2023-05-31", "hkma_ai", "wire_transfer", 800_000, True),
        ("2023-06-01", "hkma_ai", "wire_transfer", 800_000, True),
        ("2023-05-31", "sfc_vatp", "va_transfer", 12_000_000, False),
        ("2023-06-01", "sfc_vatp", "va_transfer", 800_000, True),
        ("2026-12-19", "hkma_ai", "va_transfer", 800_000, True),
        ("2023-05-31", "sfc_vatp", "standard_occasional", 12_000_000, False),
        ("2023-06-01", "sfc_vatp", "standard_occasional", 800_000, False),
        ("2026-12-19", "sfc_vatp", "standard_occasional", 800_000, False),
        ("2026-12-19", "hkma_ai", "standard_occasional", 12_000_000, False),
        ("2026-12-19", "sfc_lc", "standard_occasional", 12_000_000, False),
    ):
        for amount, transfer_level in (
            (799_999, "basic"), (800_000, "full"), (800_001, "full"),
            (11_999_999, "full"), (12_000_000, "full"), (12_000_001, "full"),
        ):
            case = {
                "assessment_date": date,
                "institution_type": institution,
                "customer_type": "individual",
                "equity_holders_bps": [],
                "controlling_natural_person_count": 0,
                "beneficial_owners_verified": False,
                "has_senior_managing_official_verified": False,
                "pep_category": "none",
                "pep_residual_risk_high": False,
                "onboarding_channel": "in_person",
                "transaction_kind": kind,
                "transaction_amount_cents": amount,
                "is_occasional_transaction": True,
                "va_service_activity": "none",
                "authority_written_retention_years": 0,
            }
            yield case, floor, transfer_level if covered else "none"


def test_cap615_occasional_cdd_and_transfer_information_boundaries() -> None:
    for case, floor, level in _sch2_boundary_cases():
        res = execute_tool("hk_cap615_amlo_eval", case)
        assert res["occasional_cdd_floor_cents"] == floor, case
        assert res["full_cdd_triggered"] is (case["transaction_amount_cents"] >= floor), case
        assert res["transfer_information_level"] == level, case
        assert res["travel_rule_triggered"] is (level != "none"), case


def test_cap615_non_occasional_transfer_still_uses_per_transfer_amount() -> None:
    for kind in ("wire_transfer", "va_transfer"):
        res = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": "2023-06-01",
                "transaction_kind": kind,
                "transaction_amount_cents": 799_999,
                "is_occasional_transaction": False,
            },
        )
        assert res["full_cdd_triggered"] is True
        assert res["transfer_information_level"] == "basic"
        assert res["travel_rule_triggered"] is True


def test_cap615_va_transitional_window_boundary_sweep() -> None:
    for assess_date, expected_days in (
        ("2023-06-01", 366),
        ("2024-05-31", 366),
        ("2024-06-01", 0),
    ):
        res = execute_tool(
            "hk_cap615_amlo_eval",
            {
                "assessment_date": assess_date,
                "institution_type": "sfc_vatp",
                "customer_type": "individual",
                "va_service_activity": "vatp_exchange",
            },
        )
        assert res["va_transitional_window_days"] == expected_days


def test_cap615_tier_step_down_honesty_and_theorem_classification() -> None:
    enacted = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "regulatory_overlay": "enacted_only",
            "institution_type": "hkma_ai",
            "va_service_activity": "va_custody",
        },
    )
    assert enacted["verification_tier"] == "tier3_lean4_proved"
    assert len(enacted["lean_theorems"]) == 8
    assert all(v == GENERAL_PROPERTY for v in enacted["lean_theorem_kinds"].values())
    assert "verification_scope_note" not in enacted

    preview = execute_tool(
        "hk_cap615_amlo_eval",
        {
            "assessment_date": "2026-12-19",
            "regulatory_overlay": "va_bill_20261120_preview",
            "institution_type": "sfc_lc",
            "va_service_activity": "va_custody",
        },
    )
    assert preview["verification_tier"] == "tier2_boundary_swept"
    assert preview["lean_theorems"] == []
    assert "lean_theorem_kinds" not in preview
    assert "Python-only" in preview["verification_scope_note"]
    assert preview["va_authorization_route"] == "sfc_licensed_va_provider"
    assert preview["va_min_paid_up_capital_cents"] == 1_000_000_000


def test_cap615_regime_diff_via_compare_and_sop_audit_draft() -> None:
    cmp_res = execute_tool(
        "hk_rules_compare",
        {
            "scenarios": [
                {
                    "label": "pre_2023_amlo",
                    "rule_id": "hk_cap615_amlo_eval",
                    "arguments": {
                        "assessment_date": "2023-05-31",
                        "customer_type": "individual",
                        "pep_category": "former_non_hk_pep",
                        "pep_residual_risk_high": False,
                        "onboarding_channel": "remote_recognized_digital_id",
                        "transaction_kind": "va_transfer",
                        "transaction_amount_cents": 800_000,
                        "is_occasional_transaction": False,
                    },
                },
                {
                    "label": "post_2023_amlo",
                    "rule_id": "hk_cap615_amlo_eval",
                    "arguments": {
                        "assessment_date": "2023-06-01",
                        "customer_type": "individual",
                        "pep_category": "former_non_hk_pep",
                        "pep_residual_risk_high": False,
                        "onboarding_channel": "remote_recognized_digital_id",
                        "transaction_kind": "va_transfer",
                        "transaction_amount_cents": 800_000,
                        "is_occasional_transaction": False,
                    },
                },
            ],
        },
    )
    assert cmp_res["scenarios_compared"] == 2
    s0, s1 = cmp_res["scenarios"][0]["receipt"], cmp_res["scenarios"][1]["receipt"]
    assert s0["pep_mandatory_senior_mgmt_approval"] is True
    assert s1["pep_mandatory_senior_mgmt_approval"] is False
    assert s0["remote_s9_additional_measures_required"] is True
    assert s1["remote_s9_additional_measures_required"] is False
    assert s0["travel_rule_triggered"] is False
    assert s1["travel_rule_triggered"] is True
    assert s0["transfer_information_level"] == "none"
    assert s1["transfer_information_level"] == "full"

    audit_res = execute_tool(
        "hk_rules_audit_draft",
        {
            "claims": [
                {
                    "claim_id": "stale_bank_sop_ubo_4_way_25pct",
                    "rule_id": "hk_cap615_amlo_eval",
                    "arguments": {
                        "assessment_date": "2026-12-19",
                        "customer_type": "corporation",
                        "equity_holders_bps": [2500, 2500, 2500, 2500],
                    },
                    "asserted_field": "ubo_equity_qualifying_count",
                    "claimed_value": 4,
                },
                {
                    "claim_id": "correct_amlo_5yr_retention",
                    "rule_id": "hk_cap615_amlo_eval",
                    "arguments": {"assessment_date": "2026-12-19"},
                    "asserted_field": "min_record_retention_years",
                    "claimed_value": 5,
                },
            ]
        },
    )
    assert audit_res["all_passed"] is False
    assert audit_res["failed_count"] == 1
    assert audit_res["passed_count"] == 1
    assert audit_res["findings"][0]["status"] == "mismatch"
    assert audit_res["findings"][0]["actual_value"] == 0
    assert audit_res["findings"][1]["status"] == "pass"


def test_cap615_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        ok_resp = client.post(
            "/v1/eval/hk_cap615_amlo_eval",
            json={
                "assessment_date": "2026-12-19",
                "equity_holders_bps": [2500, 2500],
                "pep_residual_risk_high": None,
                "authority_written_retention_years": 16,
            },
        )
        assert ok_resp.status_code == 200
        ok_100 = client.post(
            "/v1/eval/hk_cap615_amlo_eval",
            json={"assessment_date": "2026-12-19", "authority_written_retention_years": 100},
        )
        assert ok_100.status_code == 200

        bad_payloads: list[dict[str, Any]] = [
            {},
            {"assessment_date": "2018-02-28"},
            {"assessment_date": "2026-11-19", "regulatory_overlay": "va_bill_20261120_preview"},
            {"assessment_date": "2026-12-19", "unknown_field": 1},
            {"assessment_date": "2026-12-19", "equity_holders_bps": [5000, 5001]},
            {"assessment_date": "2026-12-19", "equity_holders_bps": [100] * 33},
            {"assessment_date": "2026-12-19", "equity_holders_bps": [2500.5]},
            {"assessment_date": "2026-12-19", "equity_holders_bps": [True]},
            {"assessment_date": "2026-12-19", "customer_type": "individual", "equity_holders_bps": [3000]},
            {"assessment_date": "2026-12-19", "customer_type": "trust", "equity_holders_bps": [3000]},
            {"assessment_date": "2026-12-19", "controlling_natural_person_count": 33},
            {"assessment_date": "2026-12-19", "beneficial_owners_verified": "true"},
            {"assessment_date": "2026-12-19", "pep_residual_risk_high": "false"},
            {"assessment_date": "2026-12-19", "pep_residual_risk_high": 0},
            {
                "assessment_date": "2026-12-19",
                "transaction_kind": "account_relationship",
                "is_occasional_transaction": True,
            },
            {
                "assessment_date": "2026-12-19",
                "transaction_kind": "standard_occasional",
                "is_occasional_transaction": False,
            },
            {"assessment_date": "2026-12-19", "authority_written_retention_years": -1},
            {"assessment_date": "2026-12-19", "authority_written_retention_years": 101},
            {"assessment_date": "2026-12-19", "transaction_amount_cents": -1},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_cap615_amlo_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad!r}, got {resp.status_code}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap615_python_vs_lean_cli_differential_parity() -> None:
    lean_bin = _resolve_lean_bin()
    if lean_bin is None:
        pytest.skip("Lean binary not built (--fast mode)")

    cases: list[dict[str, Any]] = [
        {
            "assessment_date": "2018-03-01",
            "institution_type": "cr_tcsp",
            "customer_type": "corporation",
            "equity_holders_bps": [2500, 2500, 2500, 2500],
            "controlling_natural_person_count": 0,
            "beneficial_owners_verified": False,
            "has_senior_managing_official_verified": True,
            "pep_category": "former_non_hk_pep",
            "pep_residual_risk_high": False,
            "onboarding_channel": "remote_recognized_digital_id",
            "transaction_kind": "va_transfer",
            "transaction_amount_cents": 800_000,
            "is_occasional_transaction": False,
            "va_service_activity": "vatp_exchange",
            "authority_written_retention_years": 0,
        },
        {
            "assessment_date": "2023-06-01",
            "institution_type": "sfc_vatp",
            "customer_type": "corporation",
            "equity_holders_bps": [2501, 2499, 5000],
            "controlling_natural_person_count": 0,
            "beneficial_owners_verified": True,
            "has_senior_managing_official_verified": False,
            "pep_category": "former_non_hk_pep",
            "pep_residual_risk_high": False,
            "onboarding_channel": "remote_recognized_digital_id",
            "transaction_kind": "va_transfer",
            "transaction_amount_cents": 800_000,
            "is_occasional_transaction": False,
            "va_service_activity": "vatp_exchange",
            "authority_written_retention_years": 7,
        },
        {
            "assessment_date": "2024-06-01",
            "institution_type": "sfc_vatp",
            "customer_type": "trust",
            "equity_holders_bps": [],
            "controlling_natural_person_count": 1,
            "beneficial_owners_verified": True,
            "has_senior_managing_official_verified": False,
            "pep_category": "hk_domestic_pep",
            "pep_residual_risk_high": True,
            "onboarding_channel": "remote_unrecognized_id",
            "transaction_kind": "wire_transfer",
            "transaction_amount_cents": 799_999,
            "is_occasional_transaction": True,
            "va_service_activity": "vatp_exchange",
            "authority_written_retention_years": 3,
        },
        {
            "assessment_date": "2026-12-19",
            "institution_type": "hkma_ai",
            "customer_type": "individual",
            "equity_holders_bps": [],
            "controlling_natural_person_count": 0,
            "beneficial_owners_verified": False,
            "has_senior_managing_official_verified": False,
            "pep_category": "non_hk_pep",
            "pep_residual_risk_high": None,
            "onboarding_channel": "in_person",
            "transaction_kind": "standard_occasional",
            "transaction_amount_cents": 12_000_000,
            "is_occasional_transaction": True,
            "va_service_activity": "va_custody",
            "authority_written_retention_years": 16,
        },
        {
            "assessment_date": "2026-12-19",
            "institution_type": "hkma_ai",
            "customer_type": "corporation",
            "equity_holders_bps": [3000, 7000],
            "controlling_natural_person_count": 0,
            "beneficial_owners_verified": False,
            "has_senior_managing_official_verified": True,
            "pep_category": "former_non_hk_pep",
            "pep_residual_risk_high": None,
            "onboarding_channel": "in_person",
            "transaction_kind": "account_relationship",
            "transaction_amount_cents": 0,
            "is_occasional_transaction": False,
            "va_service_activity": "none",
            "authority_written_retention_years": 100,
        },
        {
            "assessment_date": "2026-12-19",
            "institution_type": "hkma_ai",
            "customer_type": "trust",
            "equity_holders_bps": [],
            "controlling_natural_person_count": 0,
            "beneficial_owners_verified": False,
            "has_senior_managing_official_verified": True,
            "pep_category": "former_hk_or_intl_pep",
            "pep_residual_risk_high": None,
            "onboarding_channel": "in_person",
            "transaction_kind": "account_relationship",
            "transaction_amount_cents": 0,
            "is_occasional_transaction": False,
            "va_service_activity": "none",
            "authority_written_retention_years": 0,
        },
    ]

    cases.extend(case for case, _, _ in _sch2_boundary_cases())
    for case in cases:
        py_res = execute_tool("hk_cap615_amlo_eval", case)
        holders_csv = ",".join(str(x) for x in case["equity_holders_bps"]) if case["equity_holders_bps"] else "none"
        pep_high_raw = case.get("pep_residual_risk_high")
        pep_high_cli = "none" if pep_high_raw is None else ("1" if pep_high_raw else "0")
        cli_args = [
            str(lean_bin),
            "cap615-amlo",
            case["assessment_date"],
            case["institution_type"],
            case["customer_type"],
            holders_csv,
            str(case["controlling_natural_person_count"]),
            "1" if case.get("beneficial_owners_verified", False) else "0",
            "1" if case["has_senior_managing_official_verified"] else "0",
            case["pep_category"],
            pep_high_cli,
            case["onboarding_channel"],
            case["transaction_kind"],
            str(case["transaction_amount_cents"]),
            "1" if case["is_occasional_transaction"] else "0",
            case["va_service_activity"],
            str(case["authority_written_retention_years"]),
        ]
        proc = subprocess.run(cli_args, check=True, text=True, capture_output=True, timeout=10)
        ln_res = json.loads(proc.stdout)
        for k in PARITY_KEYS:
            assert py_res[k] == ln_res[k], f"{case} {k}: py={py_res[k]!r} lean={ln_res[k]!r}"
