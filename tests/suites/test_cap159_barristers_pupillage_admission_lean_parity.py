"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap159-barristers`."""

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
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap159_barristers_pupillage_admission.json"
TOOL_NAME = "hk_cap159_barristers_pupillage_eval"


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


def _s(v: Any) -> str:
    return "" if v is None else str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    if mode == "admission_eligibility":
        route = _s(payload.get("admission_route"))
        app_d = _s(payload.get("application_date"))
        act_sol = _b(bool(payload.get("currently_practising_as_hk_solicitor", False)))
        if route == "ad_hoc_overseas":
            return [
                "cap159-barristers",
                mode,
                route,
                app_d,
                act_sol,
                _b(bool(payload.get("equivalent_overseas_advocacy_qualification"))),
                _b(bool(payload.get("substantial_court_advocacy_experience"))),
                _b(bool(payload.get("case_concerns_national_security", False))),
                _b(bool(payload.get("ce_notice_of_permission_to_proceed", False))),
                _b(bool(payload.get("ce_art47_certificate_granted", False))),
            ]
        common = [
            app_d,
            act_sol,
            _s(payload.get("completed_approved_pupillage_months", 0)),
            _s(payload.get("cj_pupillage_reduction_months", 0)),
            _s(payload.get("hk_consecutive_residence_months", 0)),
            _s(payload.get("hk_ordinary_residence_years", 0)),
            _s(payload.get("hk_180d_presence_years_in_last_10", 0)),
            _s(payload.get("hk_min_days_per_qualifying_year", 180)),
        ]
        if route == "pcll":
            return ["cap159-barristers", mode, route, *common, _b(bool(payload.get("holds_pcll")))]
        if route == "hk_solicitor_transfer":
            return [
                "cap159-barristers",
                mode,
                route,
                *common,
                _s(payload.get("hk_solicitor_admitted_months")),
                _s(payload.get("hk_solicitor_active_practice_or_doj_months")),
                _s(payload.get("months_since_last_solicitor_practice_or_doj", 0)),
            ]
        common_law = bool(payload.get("is_common_law_jurisdiction", False))
        exempt = payload.get("bqe_exempt_papers", 1 if common_law else 0)
        return [
            "cap159-barristers",
            mode,
            route,
            *common,
            _b(bool(payload.get("valid_overseas_admission_certificate"))),
            _s(payload.get("overseas_practice_months")),
            _b(bool(payload.get("overseas_good_standing"))),
            _s(exempt),
            _s(payload.get("bqe_passed_papers")),
            _s(payload.get("bqe_failed_papers_in_single_sitting", 0)),
            _s(payload.get("bqe_elapsed_months_since_first_sitting", 0)),
        ]

    if mode == "pupillage_compliance":
        ch_m = int(payload.get("chambers_months", 0))
        doj_m = int(payload.get("doj_months", 0))
        mar_m = int(payload.get("judges_marshall_months", 0))
        total_raw = ch_m + doj_m + mar_m
        def_single = min(3, ch_m)
        def_civ = min(3, total_raw // 2)
        def_crim = min(3, total_raw - def_civ)
        return [
            "cap159-barristers",
            mode,
            _s(payload.get("pupillage_track")),
            _s(payload.get("application_date")),
            _s(payload.get("pupillage_start_date")),
            _b(bool(payload.get("holds_valid_pupillage_eligibility_cert", True))),
            _b(bool(payload.get("bar_council_approved_pupil_master", True))),
            _s(payload.get("pupil_master_standing_months")),
            _s(ch_m),
            _s(doj_m),
            _s(payload.get("lad_secondment_months", 0)),
            _s(mar_m),
            _b(bool(payload.get("marshall_bar_council_approved", True))),
            _s(payload.get("cj_pupillage_reduction_months", 0)),
            _b(bool(payload.get("s14_disqualified", False))),
            _b(bool(payload.get("pupil_master_certificates_obtained", True))),
            _s(payload.get("senior_counsel_pupillage_months", 0)),
            _s(payload.get("min_single_master_months", def_single)),
            _s(payload.get("civil_work_months", def_civ)),
            _s(payload.get("criminal_work_months", def_crim)),
            _s(payload.get("pupillage_fee_charged_cents", 0)),
            _s(payload.get("monthly_honorarium_cents", 600000)),
            _b(bool(payload.get("bar_council_intake_exemption", False))),
        ]

    if mode == "practising_certificate":
        ctype = _s(payload.get("certificate_type"))
        base = [
            "cap159-barristers",
            mode,
            ctype,
            _s(payload.get("application_date")),
            _b(bool(payload.get("admitted_as_barrister", True))),
            _b(bool(payload.get("membership_subscription_paid_or_exempt", True))),
        ]
        if ctype == "employed_barrister":
            return [
                *base,
                _b(bool(payload.get("suspended_under_s37", False))),
                _b(bool(payload.get("on_roll_of_solicitors", False))),
                _b(bool(payload.get("for_next_calendar_year", False))),
                _b(bool(payload.get("previously_held_s30_pc", False))),
                _b(bool(payload.get("completed_approved_pupillage", False))),
                _s(payload.get("employed_barrister_hk_months", 0)),
            ]
        base_pii = [
            *base,
            _b(bool(payload.get("pii_master_policy_paid_or_exempt", True))),
            _b(bool(payload.get("suspended_under_s37", False))),
            _b(bool(payload.get("on_roll_of_solicitors", False))),
            _b(bool(payload.get("for_next_calendar_year", False))),
        ]
        if ctype == "ad_hoc_case":
            return [
                *base_pii,
                _b(bool(payload.get("case_concerns_national_security", False))),
                _b(bool(payload.get("ce_art47_certificate_in_effect", False))),
            ]
        pup_args = [
            _s(payload.get("completed_approved_pupillage_months")),
            _s(payload.get("cj_pupillage_reduction_months", 0)),
            _s(payload.get("ale_points_earned", 0)),
            _b(bool(payload.get("ale_exempted_by_bar_council", False))),
            _b(bool(payload.get("is_employed_barrister", False))),
        ]
        if ctype == "full_practice":
            return [*base_pii, *pup_args]
        return [*base_pii, *pup_args, _b(bool(payload.get("has_pupil_master_consent", True)))]

    # senior_counsel
    kind = _s(payload.get("appointment_kind", "substantive_sc"))
    if kind == "honorary_sc":
        return [
            "cap159-barristers",
            mode,
            kind,
            _s(payload.get("appointment_date")),
            _s(payload.get("applicant_category")),
            _s(payload.get("honorary_qualifying_office")),
            _b(bool(payload.get("distinguished_service_satisfied", True))),
        ]
    return [
        "cap159-barristers",
        mode,
        kind,
        _s(payload.get("appointment_date")),
        _s(payload.get("applicant_category")),
        _s(payload.get("hk_bar_practice_months", 0)),
        _s(payload.get("cap87_legal_officer_advocate_months", 0)),
        _b(bool(payload.get("currently_practising_hk_bar_or_legal_officer_advocate"))),
        _b(bool(payload.get("cj_ability_standing_knowledge_satisfied", True))),
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    py_res = dict(execute_tool(TOOL_NAME, payload))
    py_res.pop("fact_provenance", None)
    kinds = py_res.pop("lean_theorem_kinds", None)
    if py_res["verification_tier"] == "tier3_lean4_proved":
        assert isinstance(kinds, dict) and kinds
        assert all(v == "general_property" for v in kinds.values())
    else:
        assert py_res["lean_theorems"] == []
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


def test_lean_parity_boundary_sweeps_and_rejection_parity() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    cases: list[tuple[str, dict[str, Any]]] = [
        (
            "adm_ln168_2005_12_08_general_30d",
            {
                "mode": "admission_eligibility",
                "admission_route": "pcll",
                "application_date": "2005-12-08",
                "holds_pcll": True,
                "completed_approved_pupillage_months": 6,
                "hk_consecutive_residence_months": 3,
            },
        ),
        (
            "adm_ln168_2005_12_09_general_14d",
            {
                "mode": "admission_eligibility",
                "admission_route": "pcll",
                "application_date": "2005-12-09",
                "holds_pcll": True,
                "completed_approved_pupillage_months": 6,
                "hk_consecutive_residence_months": 3,
            },
        ),
        (
            "adm_ln168_2005_12_08_adhoc_14d",
            {
                "mode": "admission_eligibility",
                "admission_route": "ad_hoc_overseas",
                "application_date": "2005-12-08",
                "equivalent_overseas_advocacy_qualification": True,
                "substantial_court_advocacy_experience": True,
            },
        ),
        (
            "adm_bqe_all_passed_but_elapsed_37m_afresh",
            {
                "mode": "admission_eligibility",
                "admission_route": "overseas_lawyer",
                "application_date": "2026-06-01",
                "valid_overseas_admission_certificate": True,
                "overseas_practice_months": 36,
                "overseas_good_standing": True,
                "is_common_law_jurisdiction": True,
                "bqe_passed_papers": 4,
                "bqe_elapsed_months_since_first_sitting": 37,
                "completed_approved_pupillage_months": 6,
                "hk_consecutive_residence_months": 3,
            },
        ),
        (
            "pup_private_cj_reduced_4m_tier1_stepdown",
            {
                "mode": "pupillage_compliance",
                "pupillage_track": "private_chambers",
                "application_date": "2026-08-01",
                "pupillage_start_date": "2026-09-01",
                "pupil_master_standing_months": 60,
                "chambers_months": 4,
                "cj_pupillage_reduction_months": 8,
            },
        ),
        (
            "pup_nonstandard_intake_no_exemption_tier3_fail",
            {
                "mode": "pupillage_compliance",
                "pupillage_track": "private_chambers",
                "application_date": "2026-07-01",
                "pupillage_start_date": "2026-08-15",
                "pupil_master_standing_months": 60,
                "chambers_months": 12,
                "monthly_honorarium_cents": 600000,
            },
        ),
        (
            "pup_pre_2018_11_15_intake_rule_not_applied",
            {
                "mode": "pupillage_compliance",
                "pupillage_track": "private_chambers",
                "application_date": "2018-10-01",
                "pupillage_start_date": "2018-11-14",
                "pupil_master_standing_months": 60,
                "chambers_months": 12,
                "monthly_honorarium_cents": 0,
            },
        ),
        (
            "pup_honorarium_pre_2019_09_01",
            {
                "mode": "pupillage_compliance",
                "pupillage_track": "private_chambers",
                "application_date": "2019-08-01",
                "pupillage_start_date": "2019-08-31",
                "pupil_master_standing_months": 60,
                "chambers_months": 12,
                "monthly_honorarium_cents": 0,
            },
        ),
        (
            "pup_honorarium_on_2019_09_01",
            {
                "mode": "pupillage_compliance",
                "pupillage_track": "private_chambers",
                "application_date": "2019-08-01",
                "pupillage_start_date": "2019-09-01",
                "pupil_master_standing_months": 60,
                "chambers_months": 12,
                "monthly_honorarium_cents": 0,
            },
        ),
        (
            "sc_cutoff_2021_09_02",
            {
                "mode": "senior_counsel",
                "appointment_date": "2021-09-02",
                "applicant_category": "non_barrister_cap87_legal_officer",
                "cap87_legal_officer_advocate_months": 120,
                "currently_practising_hk_bar_or_legal_officer_advocate": True,
            },
        ),
        (
            "sc_cutoff_2021_09_03",
            {
                "mode": "senior_counsel",
                "appointment_date": "2021-09-03",
                "applicant_category": "non_barrister_cap87_legal_officer",
                "cap87_legal_officer_advocate_months": 120,
                "currently_practising_hk_bar_or_legal_officer_advocate": True,
            },
        ),
        (
            "pc_ad_hoc_ns_2023_05_12_no_ce",
            {
                "mode": "practising_certificate",
                "certificate_type": "ad_hoc_case",
                "application_date": "2023-05-12",
                "case_concerns_national_security": True,
                "ce_art47_certificate_in_effect": False,
            },
        ),
        (
            "pc_ad_hoc_ns_2023_05_12_with_ce",
            {
                "mode": "practising_certificate",
                "certificate_type": "ad_hoc_case",
                "application_date": "2023-05-12",
                "case_concerns_national_security": True,
                "ce_art47_certificate_in_effect": True,
            },
        ),
    ]
    bad_cli_cases: list[tuple[str, list[str]]] = [
        # Whitespace-padded ISO date
        (
            "whitespace_date",
            ["cap159-barristers", "senior_counsel", "substantive_sc", " 2026-05-01 ", "barrister", "120", "0", "true", "true"],
        ),
        # private_chambers with non-zero doj_months
        (
            "private_chambers_nonzero_doj",
            [
                "cap159-barristers", "pupillage_compliance", "private_chambers",
                "2026-08-01", "2026-09-01", "true", "true", "60", "12", "1", "0",
                "0", "true", "0", "false", "true", "0", "3", "3", "3", "0", "600000", "false",
            ],
        ),
        # private_chambers with non-zero lad_secondment_months
        (
            "private_chambers_nonzero_lad",
            [
                "cap159-barristers", "pupillage_compliance", "private_chambers",
                "2026-08-01", "2026-09-01", "true", "true", "60", "12", "0", "1",
                "0", "true", "0", "false", "true", "0", "3", "3", "3", "0", "600000", "false",
            ],
        ),
        # Impossible sub-duration: chambers=0, civil=12
        (
            "impossible_civil_exceeds_total",
            [
                "cap159-barristers", "pupillage_compliance", "private_chambers",
                "2026-08-01", "2026-09-01", "true", "true", "60", "0", "0", "0",
                "0", "true", "0", "false", "true", "0", "0", "12", "0", "0", "600000", "false",
            ],
        ),
        # Impossible solicitor chronology: active(36) + gap(12) > admitted(36)
        (
            "impossible_solicitor_chronology",
            [
                "cap159-barristers", "admission_eligibility", "hk_solicitor_transfer",
                "2026-06-01", "false", "6", "0", "3", "0", "0", "180", "36", "36", "12",
            ],
        ),
        # Impossible BQE failed(5) > papers_req(4)
        (
            "impossible_bqe_failed_gt_req",
            [
                "cap159-barristers", "admission_eligibility", "overseas_lawyer",
                "2026-06-01", "false", "6", "0", "3", "0", "0", "180", "true", "36", "true", "1", "0", "5", "0",
            ],
        ),
    ]
    try:
        for label, payload in cases:
            _assert_parity(binary, payload, label)

        for label, cli_args in bad_cli_cases:
            proc = _run_lean(binary, cli_args)
            assert proc.returncode == 1, f"{label}: expected exit 1, got {proc.returncode}: {proc.stdout!r}"
            assert json.loads(proc.stdout)["ok"] is False, f"{label}: expected ok=false: {proc.stdout!r}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
