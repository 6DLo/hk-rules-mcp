"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap29-trustee`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap29_trustee_ordinance_2013_powers.json"
TOOL_NAME = "hk_cap29_trustee_ordinance_eval"


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    try:
        with p.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if sys.platform == "win32":
        return magic != b"\x7fELF"
    return not magic.startswith(b"MZ") and os.access(p, os.X_OK)


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not _is_runnable_binary(p):
            raise FileNotFoundError(f"HK_RULES_BIN={override!r} is missing or not runnable on {sys.platform}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _opt_b(v: Any) -> str:
    if v is None:
        return ""
    return "true" if bool(v) else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    if mode == "exemption_clause_s41w":
        return [
            "cap29-trustee",
            mode,
            _s(payload.get("trust_created_date")),
            _s(payload.get("breach_or_action_date")),
            _b(bool(payload.get("trustee_professional_capacity"))),
            _b(bool(payload.get("trustee_remunerated"))),
            _b(bool(payload.get("is_mpf_registered_scheme", False))),
            _s(payload.get("breach_fault_level")),
            _s(payload.get("clause_type")),
        ]
    if mode == "duty_of_care_s3a_sch2":
        check_sch2 = bool(payload.get("check_schedule2_listed_equity", False))
        return [
            "cap29-trustee",
            mode,
            _s(payload.get("trust_created_date")),
            _s(payload.get("action_date")),
            _s(payload.get("power_category")),
            _b(bool(payload.get("acting_in_course_of_business_or_profession"))),
            _b(bool(payload.get("has_or_holds_out_special_knowledge", False))),
            _b(bool(payload.get("excluded_by_trust_instrument_or_enactment", False))),
            _b(bool(payload.get("excluded_by_s3a4_deed", False))),
            _b(check_sch2),
            _s(payload.get("issuer_market_cap_cents")) if check_sch2 else "",
            _s(payload.get("dividend_years_in_last_5")) if check_sch2 else "",
            _opt_b(payload.get("dividends_all_cash")) if check_sch2 else "",
            _opt_b(payload.get("listed_on_recognized_or_specified_exchange")) if check_sch2 else "",
            _opt_b(payload.get("is_structured_product_cap571")) if check_sch2 else "",
        ]
    if mode == "reserved_powers_forced_heirship_s41x_s41y":
        eval_y = bool(payload.get("evaluate_s41y_forced_heirship", False))
        return [
            "cap29-trustee",
            mode,
            _s(payload.get("trust_created_date")),
            _s(payload.get("evaluation_date")),
            _s(payload.get("settlor_reserved_power_scope")),
            _b(bool(payload.get("declared_invalid_by_court_pre_2013", False))),
            _b(bool(payload.get("trustee_acted_in_accordance_with_reserved_power", False))),
            _b(eval_y),
            _opt_b(payload.get("expressly_governed_by_hk_law")) if eval_y else "",
            _s(payload.get("all_trustees_qualifying_status")) if eval_y else "",
            _s(payload.get("transfer_timing")) if eval_y else "",
            _s(payload.get("property_kind")) if eval_y else "",
            _opt_b(payload.get("capacity_under_hk_law")) if eval_y else "",
            _opt_b(payload.get("capacity_under_domicile_or_nationality_law")) if eval_y else "",
            _opt_b(payload.get("capacity_under_proper_law_of_transfer")) if eval_y else "",
        ]
    # perpetuities_accumulations_cap257
    has_accum = bool(payload.get("has_income_accumulation_clause", False))
    return [
        "cap29-trustee",
        mode,
        _s(payload.get("instrument_effective_date")),
        _s(payload.get("instrument_kind")),
        _s(payload.get("will_execution_date")),
        _s(payload.get("power_creating_instrument_effective_date")),
        _s(payload.get("trust_category")),
        _s(payload.get("specified_perpetuity_years")),
        _s(payload.get("creating_instrument_perpetuity_years")),
        _b(has_accum),
        _s(payload.get("accumulation_start_date")) if has_accum else "",
        _s(payload.get("proposed_accumulation_years")) if has_accum else "",
        _b(bool(payload.get("accumulation_ceases_on_settlor_death", False))) if has_accum else "false",
        _b(bool(payload.get("accumulation_by_court_order", False))) if has_accum else "false",
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    py_res = dict(execute_tool(TOOL_NAME, payload))
    py_res.pop("fact_provenance", None)
    kinds = py_res.pop("lean_theorem_kinds", None)
    if py_res.get("mpf_s26b_recklessness_unparameterized", False):
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert kinds is None
    else:
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert isinstance(kinds, dict) and kinds
        assert all(v == "general_property" for v in kinds.values())
    proc = _run_lean(binary, _to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean exited {proc.returncode}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label}: Lean vs Python mismatch:\nLean={lean_res}\nPy  ={py_res}"


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            _assert_parity(binary, vec["input"], vec["id"])
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    cases: list[tuple[str, dict[str, Any]]] = [
        # s. 41W pre-commencement, grace-period boundary, and post-grace
        (
            "s41w_pre_commencement_fraud",
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2012-01-01",
                "breach_or_action_date": "2013-11-30",
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "breach_fault_level": "fraud",
                "clause_type": "exemption_exoneration",
            },
        ),
        (
            "s41w_pre2013_trust_first_day_grace",
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2013-11-30",
                "breach_or_action_date": "2013-12-01",
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "breach_fault_level": "wilful_misconduct",
                "clause_type": "both_exemption_and_indemnity",
            },
        ),
        (
            "s41w_lay_remunerated_outside_scope",
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2020-01-01",
                "breach_or_action_date": "2026-01-01",
                "trustee_professional_capacity": False,
                "trustee_remunerated": True,
                "breach_fault_level": "gross_negligence",
                "clause_type": "exemption_exoneration",
            },
        ),
        # s. 3A & Sch. 2 market cap ± 1 and dividend years 2/3/5
        (
            "s3a_sch2_mcap_5b_minus_1",
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2020-01-01",
                "action_date": "2025-01-01",
                "power_category": "investment_s4_s5_s7_s11_s12_s41i",
                "acting_in_course_of_business_or_profession": False,
                "check_schedule2_listed_equity": True,
                "issuer_market_cap_cents": 499_999_999_999,
                "dividend_years_in_last_5": 5,
                "dividends_all_cash": True,
                "listed_on_recognized_or_specified_exchange": True,
                "is_structured_product_cap571": False,
            },
        ),
        (
            "s3a_excluded_by_instrument",
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2020-01-01",
                "action_date": "2025-01-01",
                "power_category": "insurance_s21",
                "acting_in_course_of_business_or_profession": True,
                "excluded_by_trust_instrument_or_enactment": True,
            },
        ),
        (
            "s3a_non_schedule3_power",
            {
                "mode": "duty_of_care_s3a_sch2",
                "trust_created_date": "2020-01-01",
                "action_date": "2025-01-01",
                "power_category": "other_non_schedule3_power",
                "acting_in_course_of_business_or_profession": False,
            },
        ),
        # Part 4D s. 41X / s. 41Y pre-commencement and CMC trustee
        (
            "part4d_pre2013_eval",
            {
                "mode": "reserved_powers_forced_heirship_s41x_s41y",
                "trust_created_date": "2010-01-01",
                "evaluation_date": "2013-11-30",
                "settlor_reserved_power_scope": "investment_or_asset_management_only",
                "evaluate_s41y_forced_heirship": True,
                "expressly_governed_by_hk_law": True,
                "all_trustees_qualifying_status": "non_hk_body_corporate_cmc_in_hk",
                "transfer_timing": "lifetime_inter_vivos",
                "property_kind": "movable",
                "capacity_under_hk_law": True,
                "capacity_under_domicile_or_nationality_law": False,
                "capacity_under_proper_law_of_transfer": False,
            },
        ),
        (
            "s41x_only_no_s41y",
            {
                "mode": "reserved_powers_forced_heirship_s41x_s41y",
                "trust_created_date": "2015-01-01",
                "evaluation_date": "2025-06-01",
                "settlor_reserved_power_scope": "beyond_investment_or_asset_management",
                "trustee_acted_in_accordance_with_reserved_power": True,
                "evaluate_s41y_forced_heirship": False,
            },
        ),
        # Cap. 257 leap-day 21y charitable clamp, s. 6(1) exact 80y, special power pre-1970 creating instrument
        (
            "cap257_leap_day_charitable_21y",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2016-02-29",
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "charitable_trust",
                "has_income_accumulation_clause": True,
                "accumulation_start_date": "2016-02-29",
                "proposed_accumulation_years": 22,
            },
        ),
        (
            "cap257_part3_exact_80y",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2000-01-01",
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "non_charitable_beneficiary_trust",
                "specified_perpetuity_years": 80,
                "has_income_accumulation_clause": True,
                "proposed_accumulation_years": 25,
            },
        ),
        (
            "cap257_special_power_fresh_s6_rejected",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2020-01-01",
                "instrument_kind": "special_power_appointment",
                "power_creating_instrument_effective_date": "2005-01-01",
                "trust_category": "non_charitable_beneficiary_trust",
                "specified_perpetuity_years": 50,
            },
        ),
        (
            "cap257_pre1970_special_power_inherited_21y",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "1969-06-01",
                "instrument_kind": "special_power_appointment",
                "power_creating_instrument_effective_date": "1965-01-01",
                "trust_category": "non_charitable_beneficiary_trust",
                "creating_instrument_perpetuity_years": 21,
            },
        ),
        (
            "cap257_charitable_court_order_exempt",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2025-01-01",
                "instrument_kind": "will",
                "will_execution_date": "2013-12-01",
                "trust_category": "charitable_trust",
                "has_income_accumulation_clause": True,
                "proposed_accumulation_years": 40,
                "accumulation_by_court_order": True,
            },
        ),
        (
            "s41w_mpf_fraud_void_cap485_s26a",
            {
                "mode": "exemption_clause_s41w",
                "trust_created_date": "2020-01-01",
                "breach_or_action_date": "2026-01-01",
                "trustee_professional_capacity": True,
                "trustee_remunerated": True,
                "is_mpf_registered_scheme": True,
                "breach_fault_level": "fraud",
                "clause_type": "both_exemption_and_indemnity",
            },
        ),
        (
            "cap257_pre1970_charitable_settlor_life",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "1968-01-01",
                "instrument_kind": "inter_vivos_trust_instrument",
                "trust_category": "charitable_trust",
                "specified_perpetuity_years": 150,
                "has_income_accumulation_clause": True,
                "accumulation_ceases_on_settlor_death": True,
            },
        ),
        (
            "cap257_pre2013_will_charitable_unlimited_duration",
            {
                "mode": "perpetuities_accumulations_cap257",
                "instrument_effective_date": "2025-01-01",
                "instrument_kind": "will",
                "will_execution_date": "2010-01-01",
                "trust_category": "charitable_trust",
                "specified_perpetuity_years": 100,
            },
        ),
    ]
    try:
        for label, payload in cases:
            _assert_parity(binary, payload, label)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_malformed_inputs_nonzero() -> None:
    binary = _require_binary()
    bad_arg_lists = [
        ["cap29-trustee", "unknown"],
        # Whitespace ISO date
        [
            "cap29-trustee",
            "exemption_clause_s41w",
            " 2020-01-01",
            "2025-01-01",
            "true",
            "true",
            "false",
            "fraud",
            "exemption_exoneration",
        ],
        # Chronological violation: breach < created
        [
            "cap29-trustee",
            "exemption_clause_s41w",
            "2020-01-02",
            "2020-01-01",
            "true",
            "true",
            "false",
            "gross_negligence",
            "exemption_exoneration",
        ],
        # Sch2 equity on non-investment power
        [
            "cap29-trustee",
            "duty_of_care_s3a_sch2",
            "2020-01-01",
            "2025-01-01",
            "insurance_s21",
            "true",
            "false",
            "false",
            "false",
            "true",
            "500000000000",
            "3",
            "true",
            "true",
            "false",
        ],
        # Impossible pre-2013 court invalidity on post-2013 trust
        [
            "cap29-trustee",
            "reserved_powers_forced_heirship_s41x_s41y",
            "2014-01-01",
            "2020-01-01",
            "investment_or_asset_management_only",
            "true",
            "false",
            "false",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
        ],
        # Will executed after effective date
        [
            "cap29-trustee",
            "perpetuities_accumulations_cap257",
            "2020-01-01",
            "will",
            "2020-01-02",
            "",
            "non_charitable_beneficiary_trust",
            "",
            "",
            "false",
            "",
            "",
            "false",
            "false",
        ],
        # Accumulation start before effective date
        [
            "cap29-trustee",
            "perpetuities_accumulations_cap257",
            "2020-05-01",
            "inter_vivos_trust_instrument",
            "",
            "",
            "charitable_trust",
            "",
            "",
            "true",
            "2020-04-30",
            "25",
            "false",
            "false",
        ],
        # Testamentary will with accumulation_ceases_on_settlor_death=true
        [
            "cap29-trustee",
            "perpetuities_accumulations_cap257",
            "2024-05-01",
            "will",
            "2020-01-01",
            "",
            "charitable_trust",
            "",
            "",
            "true",
            "",
            "",
            "true",
            "false",
        ],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(binary, args)
        assert proc.returncode != 0, f"Expected non-zero exit for {args}, got 0: {proc.stdout!r}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False
