"""Python-vs-Lean 4.36.0 differential parity for Cap. 485 Part IVA MPF Intermediary Registration (#437)."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap485_mpfa_intermediary_registration import (
    ACTIVITY_CONDUCTS,
    APPLICANT_ROLES,
    CPD_QUARTERS,
    DISCIPLINARY_BASES,
    LEAN_THEOREMS,
    REGULATORS,
    STATUTORY_EXEMPTIONS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap485_mpfa_intermediary_registration.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "scope_note"}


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


@pytest.fixture(scope="module")
def lean_bin() -> Path:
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
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(
            f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing under {REPO_ROOT / '.lake' / 'build' / 'bin'}"
        )
    pytest.skip("Lean binary not built (--fast mode)")


def _b(v: bool) -> str:
    return "true" if v else "false"


def _cli_args(args: dict[str, Any]) -> list[str]:
    default_ind = args["applicant_role"] != "principal_intermediary"
    return [
        str(args["evaluation_date"]),
        str(args["applicant_role"]),
        _b(args.get("type_a_hkma", False)),
        _b(args.get("type_a_ia", False)),
        _b(args.get("type_a_sfc", False)),
        str(args.get("majority_business_regulator", "none")),
        _b(args.get("type_b_hkma", False)),
        _b(args.get("type_b_ia", False)),
        _b(args.get("type_b_sfc", False)),
        _b(args.get("is_individual", default_ind)),
        _b(args.get("is_licensed_insurance_agency", False)),
        str(args.get("approved_ro_count", 0)),
        _b(args.get("attached_to_active_pi", False)),
        str(args.get("pi_frontline_regulator", "none")),
        _b(args.get("industry_qual_revoked_within_1y", False)),
        _b(args.get("industry_qual_suspended", False)),
        _b(args.get("mpf_reg_or_ro_revoked_within_1y", False)),
        _b(args.get("mpf_disqualified", False)),
        _b(args.get("exam_passed_within_1y", False)),
        _b(args.get("prior_si_revoked_within_3y", False)),
        _b(args.get("prior_revocation_under_s34zp_cpd", False)),
        _b(args.get("ro_has_sufficient_authority_and_resources", False)),
        _b(args.get("registration_or_attachment_suspended", False)),
        str(args.get("activity_conduct", "none")),
        str(args.get("statutory_exemption", "none")),
        _b(args.get("acting_as_employee_agent_or_rep", False)),
        str(args.get("continuing_offence_days", 0)),
        _b(args.get("evaluate_cpd", False)),
        str(args.get("cpd_registration_quarter", "existing_or_q1")),
        str(args.get("cpd_core_hours_tenths", 0)),
        str(args.get("cpd_non_core_hours_tenths", 0)),
        str(args.get("cpd_prior_year_remedial_core_tenths", 0)),
        str(args.get("cpd_prior_year_remedial_non_core_tenths", 0)),
        str(args.get("disciplinary_basis", "none")),
        str(args.get("profit_gained_or_loss_avoided_cents", 0)),
        str(args.get("proposed_pecuniary_penalty_cents", 0)),
        _b(args.get("frontline_regulator_investigated_s34zu", True)),
        _b(args.get("s34zz_notice_and_representation_given", True)),
        str(args["decision_notice_date"]) if args.get("decision_notice_date") is not None else "none",
        _b(args.get("annual_fee_late", False)),
    ]


def _run_lean(binary: Path, args: dict[str, Any]) -> dict[str, Any]:
    proc = subprocess.run(
        [str(binary), "cap485-mpfa-intermediary", *_cli_args(args)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean CLI failed ({proc.returncode}): {proc.stdout} {proc.stderr}"
    return json.loads(proc.stdout)


def _assert_parity(py_res: dict[str, Any], lean_res: dict[str, Any], label: str) -> None:
    assert py_res["verification_tier"] == "tier3_lean4_proved", label
    assert py_res["lean_theorems"] == list(LEAN_THEOREMS), label
    py_cmp = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    lean_cmp = {k: v for k, v in lean_res.items() if k not in PYTHON_ONLY_KEYS}
    assert py_cmp == lean_cmp, f"Parity mismatch on {label}:\nPY:   {py_cmp}\nLEAN: {lean_cmp}"


def test_cap485_mpfa_intermediary_vector_lean_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py_res = execute_tool(vec["tool"], vec["input"])
        lean_res = _run_lean(lean_bin, vec["input"])
        _assert_parity(py_res, lean_res, vec["id"])


def test_cap485_mpfa_intermediary_randomized_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(485_437)
    sample_dates = (
        "2012-10-31",
        "2012-11-01",
        "2012-12-31",
        "2013-01-01",
        "2017-06-25",
        "2017-06-26",
        "2017-12-31",
        "2018-01-01",
        "2019-09-22",
        "2019-09-23",
        "2023-12-31",
        "2024-01-01",
        "2026-06-15",
    )
    sample_notices = (None, "2012-11-01", "2017-06-26", "2023-12-31", "2024-01-31", "2026-06-15")

    for idx in range(60):
        eval_date = rng.choice(sample_dates)
        role = rng.choice(APPLICANT_ROLES)
        type_a_hkma = rng.choice((False, True))
        type_a_ia = rng.choice((False, True))
        type_a_sfc = rng.choice((False, True))
        has_any_type_a = type_a_hkma or type_a_ia or type_a_sfc
        is_ind = False if (role == "principal_intermediary" or has_any_type_a) else rng.choice((False, True))
        held_a = [
            reg
            for reg, ok in (("hkma", type_a_hkma), ("ia", type_a_ia), ("sfc", type_a_sfc))
            if ok
        ]
        if role == "principal_intermediary" and held_a and rng.choice((False, True)):
            maj_reg = rng.choice(held_a)
        else:
            maj_reg = "none"
        pi_fr = "none" if role == "principal_intermediary" else rng.choice(REGULATORS)
        prior_3y = rng.choice((False, True))
        prior_cpd = rng.choice((False, True)) if prior_3y else False
        cpd_core = rng.choice((0, 15, 20, 35, 40, 60))
        cpd_non_core = rng.choice((0, 40, 80, 110, 150))
        rem_core = rng.randint(0, cpd_core) if rng.choice((False, True)) else 0
        rem_non_core = rng.randint(0, cpd_non_core) if rng.choice((False, True)) else 0

        payload: dict[str, Any] = {
            "evaluation_date": eval_date,
            "applicant_role": role,
            "type_a_hkma": type_a_hkma,
            "type_a_ia": type_a_ia,
            "type_a_sfc": type_a_sfc,
            "majority_business_regulator": maj_reg,
            "type_b_hkma": rng.choice((False, True)),
            "type_b_ia": rng.choice((False, True)),
            "type_b_sfc": rng.choice((False, True)),
            "is_individual": is_ind,
            "is_licensed_insurance_agency": rng.choice((False, True)),
            "approved_ro_count": rng.choice((0, 1, 2, 5)),
            "attached_to_active_pi": rng.choice((False, True)),
            "pi_frontline_regulator": pi_fr,
            "industry_qual_revoked_within_1y": rng.choice((False, True)),
            "industry_qual_suspended": rng.choice((False, True)),
            "mpf_reg_or_ro_revoked_within_1y": rng.choice((False, True)),
            "mpf_disqualified": rng.choice((False, True)),
            "exam_passed_within_1y": rng.choice((False, True)),
            "prior_si_revoked_within_3y": prior_3y,
            "prior_revocation_under_s34zp_cpd": prior_cpd,
            "ro_has_sufficient_authority_and_resources": rng.choice((False, True)),
            "registration_or_attachment_suspended": rng.choice((False, True)),
            "activity_conduct": rng.choice(ACTIVITY_CONDUCTS),
            "statutory_exemption": rng.choice(STATUTORY_EXEMPTIONS),
            "acting_as_employee_agent_or_rep": rng.choice((False, True)),
            "continuing_offence_days": rng.choice((0, 1, 7, 30)),
            "evaluate_cpd": rng.choice((False, True)),
            "cpd_registration_quarter": rng.choice(CPD_QUARTERS),
            "cpd_core_hours_tenths": cpd_core,
            "cpd_non_core_hours_tenths": cpd_non_core,
            "cpd_prior_year_remedial_core_tenths": rem_core,
            "cpd_prior_year_remedial_non_core_tenths": rem_non_core,
            "disciplinary_basis": rng.choice(DISCIPLINARY_BASES),
            "profit_gained_or_loss_avoided_cents": rng.choice(
                (0, 100_000_000, 333_333_333, 333_333_334, 800_000_000)
            ),
            "proposed_pecuniary_penalty_cents": rng.choice(
                (0, 500_000_000, 1_000_000_000, 1_000_000_003, 3_000_000_000)
            ),
            "frontline_regulator_investigated_s34zu": rng.choice((False, True)),
            "s34zz_notice_and_representation_given": rng.choice((False, True)),
            "annual_fee_late": rng.choice((False, True)),
        }
        valid_notices = [n for n in sample_notices if n is None or n <= eval_date]
        notice = rng.choice(valid_notices)
        if notice is not None:
            payload["decision_notice_date"] = notice

        py_res = execute_tool(TOOL, payload)
        lean_res = _run_lean(lean_bin, payload)
        _assert_parity(py_res, lean_res, f"rand_{idx}")


def test_cap485_mpfa_intermediary_strict_rejection_parity(lean_bin: Path) -> None:
    bad_cases: list[dict[str, Any]] = [
        {"evaluation_date": " 2026-06-01", "applicant_role": "principal_intermediary", "is_individual": False},
        {"evaluation_date": "2026-06-01 ", "applicant_role": "principal_intermediary", "is_individual": False},
        {"evaluation_date": "2026-02-29", "applicant_role": "principal_intermediary", "is_individual": False},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": False, "decision_notice_date": " 2026-05-01"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": False, "decision_notice_date": "2012-10-31"},
        {"evaluation_date": "2026-06-15", "applicant_role": "principal_intermediary", "is_individual": False, "decision_notice_date": "2026-12-31"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "is_individual": True, "type_a_hkma": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "unregistered_person", "is_individual": True, "type_a_sfc": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": False, "majority_business_regulator": "sfc"},
        {"evaluation_date": "2026-06-01", "applicant_role": "principal_intermediary", "is_individual": False, "pi_frontline_regulator": "hkma"},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "prior_revocation_under_s34zp_cpd": True},
        {"evaluation_date": "2026-06-01", "applicant_role": "subsidiary_intermediary", "cpd_core_hours_tenths": 10, "cpd_prior_year_remedial_core_tenths": 11},
    ]
    for case in bad_cases:
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        proc = subprocess.run(
            [str(lean_bin), "cap485-mpfa-intermediary", *_cli_args(case)],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode == 1, f"Expected Lean CLI error for {case}, got rc={proc.returncode}: {proc.stdout}"
        assert json.loads(proc.stdout)["ok"] is False
