"""Differential parity tests between Python and Lean 4.36.0 for `hk_corridor_aml_sanctions_eval`."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap615_amlo_cdd_gates import (
    INSTITUTION_TYPES,
    ONBOARDING_CHANNELS,
    PEP_CATEGORIES,
    TRANSACTION_KINDS,
    VA_SERVICE_ACTIVITIES,
)
from hk_rules_mcp.rules.corridor_hk_us_aml import (
    BPS_DENOMINATOR,
    FORMATION_JURISDICTIONS,
    MAX_HOLDERS,
    MAX_SAFE_CENTS,
    SUBMITTED_ID_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BIN = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
if not BIN.exists() and BIN.with_suffix(".exe").exists():
    BIN = BIN.with_suffix(".exe")
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_us_aml.json"

REQUIRE_LEAN = os.environ.get("HK_RULES_REQUIRE_LEAN") == "1"

HK_RECEIPT_COMPARE_KEYS = (
    "ok",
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

TOP_COMPARE_KEYS = (
    "ok",
    "rule_id",
    "verification_tier",
    "lean_theorems",
    "assessment_date",
    "regime_applied",
    "hk_equity_ubo_count",
    "us_fincen_equity_ubo_count",
    "us_fincen_control_person_count",
    "delta_equity_ubo_count",
    "hk_retention_years",
    "us_ofac_retention_years",
    "reconciled_retention_years",
    "retention_gap_years",
    "us_cta_boi_regime",
    "us_cta_boi_filing_required",
    "us_cta_boi_deadline_days",
    "us_cta_boi_deadline_date",
    "us_cta_deadline_requires_formation_date",
    "us_cta_reportable_beneficial_owner_count",
    "aggregate_un_gazetted_bps",
    "aggregate_ofac_sdn_bps",
    "hk_domestic_un_freeze_triggered",
    "us_ofac_blocked_by_50pct_rule",
    "us_ofac_sdn_control_flag",
    "us_ofac_sdn_control_risk_warning",
    "usd_correspondent_prohibited",
    "hk_transfer_information_level",
    "hk_travel_rule_triggered",
    "us_travel_rule_triggered",
    "reconciled_travel_rule_required",
    "us_repeat_account_bo_cert_required",
    "us_submitted_owner_id_valid",
    "reconciled_material_trigger_refresh_required",
)


def _require_bin() -> Path:
    if BIN.exists():
        return BIN
    if REQUIRE_LEAN:
        pytest.fail(f"HK_RULES_REQUIRE_LEAN=1 but Lean binary not found at {BIN}")
    pytest.skip(f"Lean binary not built at {BIN}")


def _fmt_bool(val: bool) -> str:
    return "true" if val else "false"


def _fmt_opt_bool(val: bool | None) -> str:
    if val is None:
        return "-"
    return "true" if val else "false"


def _fmt_csv(vals: list[int] | None) -> str:
    if not vals:
        return "-"
    return ",".join(str(v) for v in vals)


def _build_args(payload: dict[str, Any]) -> list[str]:
    hk = payload["hk"]
    us = payload["us"]
    return [
        # 16 HK args
        str(hk["assessment_date"]),
        str(hk.get("regulatory_overlay", "enacted_only")),
        str(hk.get("institution_type", "hkma_ai")),
        str(hk.get("customer_type", "corporation")),
        _fmt_csv(hk.get("equity_holders_bps")),
        str(hk.get("controlling_natural_person_count", 0)),
        _fmt_bool(hk.get("beneficial_owners_verified", False)),
        _fmt_bool(hk.get("has_senior_managing_official_verified", False)),
        str(hk.get("pep_category", "none")),
        _fmt_opt_bool(hk.get("pep_residual_risk_high")),
        str(hk.get("onboarding_channel", "in_person")),
        str(hk.get("transaction_kind", "account_relationship")),
        str(hk.get("transaction_amount_cents", 0)),
        _fmt_opt_bool(hk.get("is_occasional_transaction")),
        str(hk.get("va_service_activity", "none")),
        str(hk.get("authority_written_retention_years", 0)),
        # 15 US args
        str(us["assessment_date"]),
        str(us.get("us_regulatory_overlay", "enacted_only")),
        _fmt_bool(us.get("has_usd_clearing_or_us_nexus", True)),
        str(us.get("entity_formation_jurisdiction", "HK")),
        "-"
        if us.get("entity_formation_or_registration_date") is None
        else str(us["entity_formation_or_registration_date"]),
        _fmt_bool(us.get("registered_to_do_business_in_us_state", False)),
        _fmt_csv(us.get("non_us_ubo_bps")),
        _fmt_csv(us.get("us_person_ubo_bps")),
        _fmt_csv(us.get("ofac_non_un_sdn_holdings_bps")),
        _fmt_csv(us.get("un_gazetted_holdings_bps")),
        _fmt_bool(us.get("ofac_sdn_controls_entity", False)),
        _fmt_bool(us.get("block_on_sdn_control_policy", False)),
        str(us.get("usd_amount_cents", 0)),
        str(us.get("submitted_id_type", "passport")),
        _fmt_bool(us.get("is_repeat_subaccount_opening", False)),
    ]


def _run_lean(args: list[str]) -> subprocess.CompletedProcess[str]:
    binary = _require_bin()
    return subprocess.run(
        [str(binary), "corridor-hk-us-aml", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _assert_parity(payload: dict[str, Any], label: str = "") -> None:
    py_res = execute_tool("hk_corridor_aml_sanctions_eval", payload)
    assert py_res["verification_tier"] == "tier3_lean4_proved", label
    assert py_res["lean_theorems"], label
    assert py_res.get("lean_theorem_kinds"), label

    proc = _run_lean(_build_args(payload))
    assert proc.returncode == 0, f"{label}: rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    for k in TOP_COMPARE_KEYS:
        assert lean_res[k] == py_res[k], f"{label}: top field {k!r} lean={lean_res[k]!r} py={py_res[k]!r}"
    for k in HK_RECEIPT_COMPARE_KEYS:
        assert lean_res["hk_domestic_receipt"][k] == py_res["hk_domestic_receipt"][k], (
            f"{label}: hk field {k!r} lean={lean_res['hk_domestic_receipt'][k]!r} "
            f"py={py_res['hk_domestic_receipt'][k]!r}"
        )


def _assert_lean_rejected(args: list[str], label: str) -> None:
    proc = _run_lean(args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body.get("ok") is False, f"{label}: expected ok=false, got {body!r}"


def test_corridor_aml_suite_vectors_lean_parity() -> None:
    _require_bin()
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        hk_ov = inp["hk"].get("regulatory_overlay", "enacted_only")
        us_ov = inp["us"].get("us_regulatory_overlay", "enacted_only")
        if hk_ov == "enacted_only" and us_ov == "enacted_only":
            _assert_parity(inp, label=vec["id"])
        else:
            py_res = execute_tool("hk_corridor_aml_sanctions_eval", inp)
            assert py_res["verification_tier"] == "tier1_official_vectors"
            assert py_res["lean_theorems"] == []
            assert not py_res.get("lean_theorem_kinds")
            assert isinstance(py_res.get("verification_scope_note"), str) and py_res["verification_scope_note"]
            _assert_lean_rejected(_build_args(inp), label=vec["id"])


def test_corridor_aml_boundary_and_cutoff_parity() -> None:
    _require_bin()
    # UBO 2499 / 2500 / 2501 bps
    for bps in (2499, 2500, 2501):
        _assert_parity(
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [bps, 2000]},
                "us": {"assessment_date": "2026-09-15", "non_us_ubo_bps": [bps, 2000]},
            },
            f"ubo_{bps}",
        )

    # OFAC 50% Rule 4999 / 5000 / 5001 + UN freeze + SDN control policy matrix
    for un_b, ofac_b in (([], [2500, 2499]), ([], [2500, 2500]), ([4999], []), ([5000], []), ([2500], [2500])):
        for sdn_ctrl in (False, True):
            for block_pol in (False, True):
                for nexus in (False, True):
                    _assert_parity(
                        {
                            "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [6000, 4000]},
                            "us": {
                                "assessment_date": "2026-09-15",
                                "has_usd_clearing_or_us_nexus": nexus,
                                "non_us_ubo_bps": [6000],
                                "us_person_ubo_bps": [4000],
                                "ofac_non_un_sdn_holdings_bps": ofac_b,
                                "un_gazetted_holdings_bps": un_b,
                                "ofac_sdn_controls_entity": sdn_ctrl,
                                "block_on_sdn_control_policy": block_pol,
                            },
                        },
                        f"sanctions_{un_b}_{ofac_b}_{sdn_ctrl}_{block_pol}_{nexus}",
                    )

    # All statutory date cliffs including leap-year and CTA/OFAC transitions
    for date_iso in (
        "2018-05-11",
        "2023-05-31",
        "2023-06-01",
        "2023-12-31",
        "2024-01-01",
        "2024-02-29",
        "2024-05-31",
        "2024-06-01",
        "2024-12-31",
        "2025-01-01",
        "2025-03-11",
        "2025-03-12",
        "2025-03-20",
        "2025-03-21",
        "2025-03-25",
        "2025-03-26",
        "2025-03-27",
        "2025-08-01",
        "2026-08-13",
        "2026-08-14",
    ):
        for formation in FORMATION_JURISDICTIONS:
            for us_reg in (False, True):
                _assert_parity(
                    {
                        "hk": {"assessment_date": date_iso, "equity_holders_bps": [3000, 2500]},
                        "us": {
                            "assessment_date": date_iso,
                            "entity_formation_jurisdiction": formation,
                            "registered_to_do_business_in_us_state": us_reg,
                            "non_us_ubo_bps": [3000],
                            "us_person_ubo_bps": [2500],
                        },
                    },
                    f"cta_{date_iso}_{formation}_{us_reg}",
                )

    # Formation date deadline cliffs (pre-2024, 2024, 2025, pre-IFR eff, IFR eff, post-IFR eff)
    for assess_iso, form_iso in (
        ("2025-01-01", "2023-12-31"),
        ("2025-01-01", "2024-01-01"),
        ("2025-01-01", "2024-12-31"),
        ("2025-01-01", "2025-01-01"),
        ("2026-08-13", "2025-03-25"),
        ("2026-08-13", "2025-03-26"),
        ("2026-08-14", "2025-03-27"),
    ):
        for formation in FORMATION_JURISDICTIONS:
            _assert_parity(
                {
                    "hk": {"assessment_date": assess_iso},
                    "us": {
                        "assessment_date": assess_iso,
                        "entity_formation_jurisdiction": formation,
                        "registered_to_do_business_in_us_state": True,
                        "entity_formation_or_registration_date": form_iso,
                    },
                },
                f"deadline_{assess_iso}_{form_iso}_{formation}",
            )

    # Travel Rule cliffs (HK$8k, HK$120k, US$3k)
    for kind in ("wire_transfer", "va_transfer"):
        for hkd_c in (0, 799_999, 800_000, 11_999_999, 12_000_000):
            for usd_c in (0, 299_999, 300_000, 300_001):
                _assert_parity(
                    {
                        "hk": {
                            "assessment_date": "2026-09-15",
                            "transaction_kind": kind,
                            "transaction_amount_cents": hkd_c,
                            "is_occasional_transaction": True,
                        },
                        "us": {
                            "assessment_date": "2026-09-15",
                            "usd_amount_cents": usd_c,
                        },
                    },
                    f"travel_{kind}_{hkd_c}_{usd_c}",
                )

    # Retention extension cliffs + negative delta_equity_ubo_count
    for ext in (0, 5, 10, 11, 100):
        _assert_parity(
            {
                "hk": {
                    "assessment_date": "2026-09-15",
                    "equity_holders_bps": [6000, 4000],
                    "authority_written_retention_years": ext,
                },
                "us": {
                    "assessment_date": "2026-09-15",
                    "has_usd_clearing_or_us_nexus": False,
                    "non_us_ubo_bps": [6000, 4000],
                },
            },
            f"neg_delta_ret_{ext}",
        )


def test_corridor_aml_randomized_differential_fuzz() -> None:
    _require_bin()
    rng = random.Random(20261225)
    start_ord = dt.date(2018, 5, 11).toordinal()
    end_ord = dt.date(2030, 12, 31).toordinal()

    for idx in range(200):
        assess_dt = dt.date.fromordinal(rng.randint(start_ord, end_ord))
        assess_iso = assess_dt.isoformat()
        cust = rng.choice(("individual", "corporation", "trust"))
        tx_kind = rng.choice(TRANSACTION_KINDS)
        is_occ = True if tx_kind == "standard_occasional" else (False if tx_kind == "account_relationship" else rng.choice((None, False, True)))

        hk_eq: list[int] = []
        non_us: list[int] = []
        us_person: list[int] = []
        ofac_non_un: list[int] = []
        un_gaz: list[int] = []
        sdn_ctrl = False

        if cust == "corporation":
            rem = BPS_DENOMINATOR
            n_holders = rng.randint(0, 6)
            for _ in range(n_holders):
                share = rng.randint(0, rem)
                hk_eq.append(share)
                rem -= share
                if rng.random() < 0.6:
                    non_us.append(share)
                else:
                    us_person.append(share)
        elif cust == "trust":
            rem = BPS_DENOMINATOR
            for _ in range(rng.randint(0, 4)):
                share = rng.randint(0, rem)
                rem -= share
                if rng.random() < 0.5:
                    non_us.append(share)
                else:
                    us_person.append(share)

        if cust != "individual":
            rem = BPS_DENOMINATOR
            for _ in range(rng.randint(0, 4)):
                share = rng.randint(0, rem)
                rem -= share
                if rng.random() < 0.5:
                    ofac_non_un.append(share)
                else:
                    un_gaz.append(share)
            sdn_ctrl = rng.choice((False, True))

        form_date: str | None = None
        if rng.random() < 0.6:
            f_ord = rng.randint(dt.date(2015, 1, 1).toordinal(), assess_dt.toordinal())
            form_date = dt.date.fromordinal(f_ord).isoformat()

        usd_amt = 0
        if tx_kind in ("wire_transfer", "va_transfer") and rng.random() < 0.7:
            usd_amt = rng.choice((0, 299_999, 300_000, 300_001, rng.randint(1, 50_000_000)))

        hk_payload: dict[str, Any] = {
            "assessment_date": assess_iso,
            "institution_type": rng.choice(INSTITUTION_TYPES),
            "customer_type": cust,
            "equity_holders_bps": hk_eq,
            "controlling_natural_person_count": rng.randint(0, 3),
            "beneficial_owners_verified": rng.choice((False, True)),
            "has_senior_managing_official_verified": rng.choice((False, True)),
            "pep_category": rng.choice(PEP_CATEGORIES),
            "pep_residual_risk_high": rng.choice((None, False, True)),
            "onboarding_channel": rng.choice(ONBOARDING_CHANNELS),
            "transaction_kind": tx_kind,
            "transaction_amount_cents": rng.choice((0, 799_999, 800_000, 11_999_999, 12_000_000, rng.randint(1, 10**9))),
            "va_service_activity": rng.choice(VA_SERVICE_ACTIVITIES),
            "authority_written_retention_years": rng.choice((0, 5, 7, 10, 15, 100)),
        }
        if is_occ is not None:
            hk_payload["is_occasional_transaction"] = is_occ

        payload = {
            "hk": hk_payload,
            "us": {
                "assessment_date": assess_iso,
                "has_usd_clearing_or_us_nexus": rng.choice((False, True)),
                "entity_formation_jurisdiction": rng.choice(FORMATION_JURISDICTIONS),
                "registered_to_do_business_in_us_state": rng.choice((False, True)),
                "non_us_ubo_bps": non_us,
                "us_person_ubo_bps": us_person,
                "ofac_non_un_sdn_holdings_bps": ofac_non_un,
                "un_gazetted_holdings_bps": un_gaz,
                "ofac_sdn_controls_entity": sdn_ctrl,
                "block_on_sdn_control_policy": rng.choice((False, True)),
                "usd_amount_cents": usd_amt,
                "submitted_id_type": rng.choice(SUBMITTED_ID_TYPES),
                "is_repeat_subaccount_opening": rng.choice((False, True)),
            },
        }
        if form_date is not None:
            payload["us"]["entity_formation_or_registration_date"] = form_date
        _assert_parity(payload, label=f"fuzz_{idx}")


def test_corridor_aml_stepdown_paths() -> None:
    _require_bin()
    stepdown_cases = (
        ("hk_va_bill_preview", "va_bill_20261120_preview", "enacted_only"),
        ("us_fincen_nprm_preview", "enacted_only", "fincen_cdd_20261119_nprm_preview"),
        ("both_previews", "va_bill_20261120_preview", "fincen_cdd_20261119_nprm_preview"),
    )
    for label, hk_ov, us_ov in stepdown_cases:
        payload = {
            "hk": {
                "assessment_date": "2026-12-01",
                "regulatory_overlay": hk_ov,
                "equity_holders_bps": [10000],
                "va_service_activity": "va_custody",
            },
            "us": {
                "assessment_date": "2026-12-01",
                "us_regulatory_overlay": us_ov,
                "non_us_ubo_bps": [10000],
                "submitted_id_type": "itin",
                "is_repeat_subaccount_opening": True,
            },
        }
        res = execute_tool("hk_corridor_aml_sanctions_eval", payload)
        assert res["verification_tier"] == "tier1_official_vectors", label
        assert res["lean_theorems"] == [], label
        assert not res.get("lean_theorem_kinds"), label
        assert isinstance(res.get("verification_scope_note"), str) and res["verification_scope_note"], label
        _assert_lean_rejected(_build_args(payload), label=f"cli_reject_{label}")


def test_corridor_aml_strict_negative_parity() -> None:
    _require_bin()
    base = {
        "hk": {"assessment_date": "2026-09-15"},
        "us": {"assessment_date": "2026-09-15"},
    }
    base_args = _build_args(base)

    # 1. Domain validation parity (Python ValueError AND Lean rc=1, ok=false)
    bad_domain_cases: list[tuple[str, dict[str, Any]]] = [
        ("below_min_date", {"hk": {"assessment_date": "2018-05-10"}, "us": {"assessment_date": "2018-05-10"}}),
        ("mismatched_dates", {"hk": {"assessment_date": "2026-09-14"}, "us": {"assessment_date": "2026-09-15"}}),
        (
            "formation_after_assess",
            {
                "hk": {"assessment_date": "2026-09-15"},
                "us": {"assessment_date": "2026-09-15", "entity_formation_or_registration_date": "2026-09-16"},
            },
        ),
        (
            "multiset_mismatch",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [2500, 2500]},
                "us": {"assessment_date": "2026-09-15", "non_us_ubo_bps": [5000]},
            },
        ),
        (
            "corp_missing_us_ubos",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [5000]},
                "us": {"assessment_date": "2026-09-15"},
            },
        ),
        (
            "individual_with_ofac",
            {
                "hk": {"assessment_date": "2026-09-15", "customer_type": "individual"},
                "us": {"assessment_date": "2026-09-15", "ofac_non_un_sdn_holdings_bps": [2500]},
            },
        ),
        (
            "individual_with_sdn_ctrl",
            {
                "hk": {"assessment_date": "2026-09-15", "customer_type": "individual"},
                "us": {"assessment_date": "2026-09-15", "ofac_sdn_controls_entity": True},
            },
        ),
        (
            "usd_on_non_wire",
            {
                "hk": {"assessment_date": "2026-09-15", "transaction_kind": "account_relationship"},
                "us": {"assessment_date": "2026-09-15", "usd_amount_cents": 100},
            },
        ),
        (
            "combined_ubo_over_10000",
            {
                "hk": {"assessment_date": "2026-09-15", "customer_type": "trust"},
                "us": {"assessment_date": "2026-09-15", "non_us_ubo_bps": [6000], "us_person_ubo_bps": [5000]},
            },
        ),
        (
            "combined_ofac_over_10000",
            {
                "hk": {"assessment_date": "2026-09-15"},
                "us": {"assessment_date": "2026-09-15", "ofac_non_un_sdn_holdings_bps": [6000], "un_gazetted_holdings_bps": [5000]},
            },
        ),
        (
            "max_items_plus_one",
            {
                "hk": {"assessment_date": "2026-09-15", "equity_holders_bps": [100] * (MAX_HOLDERS + 1)},
                "us": {"assessment_date": "2026-09-15", "non_us_ubo_bps": [100] * (MAX_HOLDERS + 1)},
            },
        ),
    ]
    for label, bad in bad_domain_cases:
        with pytest.raises(ValueError):
            execute_tool("hk_corridor_aml_sanctions_eval", bad)
        _assert_lean_rejected(_build_args(bad), label=f"domain_{label}")

    # 2. Strict CLI syntax rejections (no trimming, no leading zeros, exact '-' sentinel only)
    def mut(idx: int, val: str) -> list[str]:
        out = list(base_args)
        out[idx] = val
        return out

    csv_33 = ",".join(["1"] * (MAX_HOLDERS + 1))
    cli_bad_cases: list[tuple[str, list[str]]] = [
        ("arity_30", base_args[:-1]),
        ("arity_32", [*base_args, "extra"]),
        ("hk_date_leading_space", mut(0, " 2026-09-15")),
        ("hk_date_trailing_space", mut(0, "2026-09-15 ")),
        ("hk_date_malformed", mut(0, "2026-9-15")),
        ("us_date_leading_space", mut(16, " 2026-09-15")),
        ("form_date_leading_space", mut(20, " 2025-01-01")),
        ("form_date_trailing_space", mut(20, "2025-01-01 ")),
        ("form_date_none_sentinel", mut(20, "none")),
        ("form_date_padded_dash_left", mut(20, " -")),
        ("form_date_padded_dash_right", mut(20, "- ")),
        ("pep_high_none_sentinel", mut(9, "none")),
        ("pep_high_padded_dash", mut(9, " -")),
        ("is_occ_none_sentinel", mut(13, "none")),
        ("hk_eq_none_sentinel", mut(4, "none")),
        ("non_us_none_sentinel", mut(22, "none")),
        ("hk_eq_padded_dash", mut(4, " -")),
        ("leading_zero_ctrl_00", mut(5, "00")),
        ("leading_zero_ctrl_010", mut(5, "010")),
        ("leading_zero_ret_05", mut(15, "05")),
        ("leading_zero_usd_00", mut(28, "00")),
        ("padded_int", mut(5, " 0")),
        ("padded_bool", mut(6, "true ")),
        ("padded_enum_inst", mut(2, " hkma_ai")),
        ("padded_enum_form", mut(19, "HK ")),
        ("padded_enum_id", mut(29, " passport")),
        ("ctrl_out_of_range", mut(5, str(MAX_HOLDERS + 1))),
        ("ret_out_of_range", mut(15, "101")),
        ("usd_out_of_range", mut(28, str(MAX_SAFE_CENTS + 1))),
        ("hk_eq_bps_10001", mut(4, "10001")),
        ("non_us_33_items", mut(22, csv_33)),
        ("us_person_33_items", mut(23, csv_33)),
        ("ofac_non_un_33_items", mut(24, csv_33)),
        ("un_gaz_33_items", mut(25, csv_33)),
        ("hk_eq_empty_str", mut(4, "")),
        ("non_us_empty_str", mut(22, "")),
    ]
    for label, bad_args in cli_bad_cases:
        _assert_lean_rejected(bad_args, label=f"cli_{label}")
