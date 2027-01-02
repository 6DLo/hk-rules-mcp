"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap319-foreign-judgments`."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap319_foreign_judgments_reciprocal.json"
TOOL = "hk_cap319_foreign_judgment_eval"


def _find_lean_binary() -> Path | None:
    for name in ("hk-rules", "hk-rules.exe"):
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if candidate.is_file():
            return candidate
    return None


def _b(v: bool | None) -> str:
    if v is None:
        return ""
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "cap319-foreign-judgments",
        _s(payload.get("origin_jurisdiction")),
        _s(payload.get("judgment_date")),
        _s(payload.get("last_appeal_judgment_date")),
        _s(payload.get("application_date")),
        _b(payload.get("is_designated_superior_court")),
        _b(payload.get("is_final_and_conclusive")),
        _b(payload.get("is_civil_or_criminal_compensation")),
        _b(payload.get("is_excluded_in_personam_category")),
        _b(payload.get("is_tax_fine_or_penalty")),
        _b(payload.get("is_monetary_sum")),
        _b(payload.get("wholly_satisfied")),
        _b(payload.get("enforceable_by_execution_in_origin")),
        _b(payload.get("appeal_pending_or_intended")),
        _s(payload.get("original_amount_cents")),
        _s(payload.get("tax_or_penalty_component_cents")),
        _s(payload.get("already_satisfied_cents")),
        _s(payload.get("foreign_accrued_interest_cents")),
        _s(payload.get("registration_costs_cents")),
        _b(payload.get("s6_not_applicable_or_contravened")),
        _s(payload.get("s6_jurisdiction_basis")),
        _s(payload.get("s6_3_exception")),
        _b(payload.get("s6_no_timely_notice_did_not_appear")),
        _b(payload.get("s6_obtained_by_fraud")),
        _b(payload.get("s6_contrary_to_public_policy")),
        _b(payload.get("s6_rights_not_vested_in_applicant")),
        _b(payload.get("s6_prior_final_judgment_same_matter")),
        _s(payload.get("notice_served_date")),
        _s(payload.get("setting_aside_period_days")),
        _s(payload.get("as_of_date")),
        _b(payload.get("setting_aside_application_pending")),
    ]


def _run_lean(binary: Path, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = dict(execute_tool(TOOL, vec["input"]))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs_and_all_jurisdictions() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Pre/post Ord. 11 of 2026 boundary
        {
            "origin_jurisdiction": "sri_lanka",
            "judgment_date": "2025-11-26",
            "application_date": "2026-11-26",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "original_amount_cents": 10000,
            "tax_or_penalty_component_cents": 10000,
        },
        {
            "origin_jurisdiction": "brunei",
            "judgment_date": "2025-11-26",
            "application_date": "2026-11-27",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "s6_jurisdiction_basis": "none",
        },
        # Israel Sch. 2 with s. 6(3)(c) sovereign immunity override
        {
            "origin_jurisdiction": "israel",
            "judgment_date": "2024-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "s6_jurisdiction_basis": "s6_2a_v_office_transaction",
            "s6_3_exception": "s6_3c_sovereign_diplomatic_immunity",
            "original_amount_cents": 500000,
            "foreign_accrued_interest_cents": 10000,
            "registration_costs_cents": 5000,
        },
        # Japan non-designated common law
        {
            "origin_jurisdiction": "japan",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
        },
        # s. 6(3)(b) does NOT override voluntary appearance; s. 6(3)(c) does NOT override prior agreement
        {
            "origin_jurisdiction": "singapore",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "s6_jurisdiction_basis": "s6_2a_i_voluntary_appearance",
            "s6_3_exception": "s6_3b_contrary_to_dispute_agreement",
        },
        {
            "origin_jurisdiction": "singapore",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "s6_jurisdiction_basis": "s6_2a_iii_prior_agreement",
            "s6_3_exception": "s6_3c_sovereign_diplomatic_immunity",
        },
        # s. 6(3)(b) DOES override office transaction
        {
            "origin_jurisdiction": "singapore",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "s6_jurisdiction_basis": "s6_2a_v_office_transaction",
            "s6_3_exception": "s6_3b_contrary_to_dispute_agreement",
        },
        # 100%-paid without wholly_satisfied flag + registration costs > 0 -> barred
        {
            "origin_jurisdiction": "australia",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "original_amount_cents": 10000,
            "already_satisfied_cents": 10000,
            "registration_costs_cents": 500,
        },
        # 100%-paid principal with unpaid interest -> remains eligible
        {
            "origin_jurisdiction": "australia",
            "judgment_date": "2025-01-01",
            "application_date": "2026-01-01",
            "is_designated_superior_court": True,
            "is_final_and_conclusive": True,
            "is_civil_or_criminal_compensation": True,
            "is_excluded_in_personam_category": False,
            "is_tax_fine_or_penalty": False,
            "is_monetary_sum": True,
            "original_amount_cents": 10000,
            "already_satisfied_cents": 10000,
            "foreign_accrued_interest_cents": 250,
            "registration_costs_cents": 500,
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = dict(execute_tool(TOOL, payload))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, payload)
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            assert json.loads(proc.stdout) == py_res, f"case {idx} mismatch"
        # Invalid date rejected by Lean CLI
        bad = dict(cases[0])
        bad["judgment_date"] = "1960-05-05"
        proc_bad = _run_lean(binary, bad)
        assert proc_bad.returncode != 0
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
