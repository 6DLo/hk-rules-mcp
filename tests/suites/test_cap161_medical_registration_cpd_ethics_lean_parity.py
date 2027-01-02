"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap161-medical`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holiday_coverage_years, load_holidays

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap161_medical_registration_cpd_ethics.json"
TOOL_NAME = "hk_cap161_medical_registration_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))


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
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    if mode == "special_registration_pathway":
        return [
            "cap161-medical",
            mode,
            _s(payload.get("evaluation_date")),
            _s(payload.get("applicant_pathway")),
            _s(payload.get("employing_institution")),
            _b(bool(payload.get("is_hk_permanent_resident", True))),
            _b(bool(payload.get("holds_recognized_medical_qualification", False))),
            _b(bool(payload.get("registered_in_qualifying_place", False))),
            _b(bool(payload.get("holds_hkam_specialist_or_comparable", False))),
            _b(bool(payload.get("hkam_cme_compliant", False))),
            _s(payload.get("limited_reg_full_time_months", 0)),
            _s(payload.get("special_reg_post_specialist_months", 0)),
            _s(payload.get("special_reg_pre_specialist_months", 0)),
            _b(bool(payload.get("satisfactory_and_competent_certified", False))),
        ]
    if mode == "cme_cycle_compliance":
        return [
            "cap161-medical",
            mode,
            _s(payload.get("evaluation_date")),
            _s(payload.get("cme_track")),
            _b(bool(payload.get("is_first_time_pc_applicant", False))),
            _s(payload.get("year1_active_points", 0)),
            _s(payload.get("year1_passive_points", 0)),
            _s(payload.get("year1_self_study_points", 0)),
            _s(payload.get("year2_active_points", 0)),
            _s(payload.get("year2_passive_points", 0)),
            _s(payload.get("year2_self_study_points", 0)),
            _s(payload.get("year3_active_points", 0)),
            _s(payload.get("year3_passive_points", 0)),
            _s(payload.get("year3_self_study_points", 0)),
            _s(payload.get("prior_cycle_excess_points", 0)),
        ]
    if mode == "disciplinary_and_appeal":
        return [
            "cap161-medical",
            mode,
            _s(payload.get("order_date")),
            _s(payload.get("review_determination_date")),
            _s(payload.get("proposed_order_kind")),
            _s(payload.get("proposed_fine_cents", 0)),
            _s(payload.get("suspension_period_months", 0)),
            _s(payload.get("appellant_role", "registered_medical_practitioner")),
            _b(bool(payload.get("council_considers_insufficient_for_public_protection", False))),
            _s(payload.get("appeal_filing_date")),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
        ]
    return [
        "cap161-medical",
        mode,
        _s(payload.get("offence_kind")),
        _s(payload.get("conviction_mode")),
        _b(bool(payload.get("exempt_under_s28_3", False))),
        _s(payload.get("proposed_fine_cents", 0)),
        _s(payload.get("proposed_imprisonment_months", 0)),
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
    sched_warn = py_res.pop("schedule_coverage_warning", None)
    hol_warn = py_res.pop("stale_weight_warning", None)

    stepped_down = (
        py_res.get("schedule_coverage_complete") is False
        or py_res.get("holiday_coverage_complete") is False
        or py_res.get("hkam_college_self_study_stepdown_applied") is True
    )
    if stepped_down:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
    else:
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert isinstance(kinds, dict) and kinds
        assert all(v == "general_property" for v in kinds.values())
    if py_res.get("schedule_coverage_complete") is False:
        assert isinstance(sched_warn, str) and sched_warn
    else:
        assert sched_warn is None
    if py_res.get("holiday_coverage_complete") is False:
        assert isinstance(hol_warn, str) and hol_warn
    else:
        assert hol_warn is None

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
        (
            "cutoff_2018_day_before",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2018-04-05",
                "applicant_pathway": "limited_registration_only",
                "employing_institution": "hospital_authority",
            },
        ),
        (
            "cutoff_2018_day_of",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2018-04-06",
                "applicant_pathway": "limited_registration_only",
                "employing_institution": "hospital_authority",
            },
        ),
        (
            "hkust_day_before_2026",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2026-12-17",
                "applicant_pathway": "rmq_direct",
                "employing_institution": "hkust",
                "is_hk_permanent_resident": True,
                "holds_recognized_medical_qualification": True,
                "registered_in_qualifying_place": True,
            },
        ),
        (
            "hkust_day_of_2026",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2026-12-18",
                "applicant_pathway": "rmq_direct",
                "employing_institution": "hkust",
                "is_hk_permanent_resident": False,
                "holds_recognized_medical_qualification": True,
                "registered_in_qualifying_place": True,
            },
        ),
        (
            "s14c_10_b_non_hkpr_retained_2026",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2026-12-18",
                "applicant_pathway": "licensing_exam_assessment",
                "employing_institution": "department_of_health",
                "is_hk_permanent_resident": False,
                "holds_recognized_medical_qualification": True,
            },
        ),
        (
            "s14c_10_b_hkpr_allowed_2026",
            {
                "mode": "special_registration_pathway",
                "evaluation_date": "2026-12-18",
                "applicant_pathway": "licensing_exam_assessment",
                "employing_institution": "department_of_health",
                "is_hk_permanent_resident": True,
                "holds_recognized_medical_qualification": True,
            },
        ),
        (
            "cme_mchk_voluntary_pre_2026",
            {
                "mode": "cme_cycle_compliance",
                "evaluation_date": "2026-12-17",
                "cme_track": "non_specialist_mchk",
                "year1_active_points": 10,
            },
        ),
        (
            "cme_mchk_first_time_pc_2028_stepdown",
            {
                "mode": "cme_cycle_compliance",
                "evaluation_date": "2028-01-01",
                "cme_track": "non_specialist_mchk",
                "is_first_time_pc_applicant": True,
                "year1_active_points": 0,
            },
        ),
        (
            "cme_hkam_passive_75_covered_tier3",
            {
                "mode": "cme_cycle_compliance",
                "evaluation_date": "2027-12-31",
                "cme_track": "specialist_hkam",
                "year1_active_points": 15,
                "year1_passive_points": 75,
            },
        ),
        (
            "cme_hkam_self_study_stepdown_tier1",
            {
                "mode": "cme_cycle_compliance",
                "evaluation_date": "2027-06-01",
                "cme_track": "specialist_hkam",
                "year1_active_points": 10,
                "year1_passive_points": 75,
                "year3_self_study_points": 5,
            },
        ),
        (
            "disc_sfh_without_council_finding_no_standing",
            {
                "mode": "disciplinary_and_appeal",
                "order_date": "2026-12-18",
                "proposed_order_kind": "no_s21_order_decision",
                "appellant_role": "secretary_for_health",
                "council_considers_insufficient_for_public_protection": False,
                "appeal_filing_date": "2027-01-18",
            },
        ),
        (
            "disc_labour_day_holiday_rollover",
            {
                "mode": "disciplinary_and_appeal",
                "order_date": "2026-04-01",
                "proposed_order_kind": "suspended_order",
                "suspension_period_months": 36,
                "appellant_role": "registered_medical_practitioner",
                "appeal_filing_date": "2026-05-04",
            },
        ),
        (
            "disc_pre_2018_out_of_coverage_stepdown",
            {
                "mode": "disciplinary_and_appeal",
                "order_date": "2018-04-05",
                "proposed_order_kind": "complainant_compensation",
                "appellant_role": "registered_medical_practitioner",
            },
        ),
        (
            "s28_1_indictment_invalid",
            {
                "mode": "criminal_offence_s28",
                "offence_kind": "unlawful_use_of_title_s28_1",
                "conviction_mode": "indictment",
                "exempt_under_s28_3": False,
                "proposed_fine_cents": 0,
                "proposed_imprisonment_months": 12,
            },
        ),
        (
            "s28_2_a_indictment_61m",
            {
                "mode": "criminal_offence_s28",
                "offence_kind": "unlicensed_practice_s28_2_a",
                "conviction_mode": "indictment",
                "exempt_under_s28_3": False,
                "proposed_fine_cents": 0,
                "proposed_imprisonment_months": 61,
            },
        ),
        (
            "s28_2_b_exempt_zero",
            {
                "mode": "criminal_offence_s28",
                "offence_kind": "unlicensed_practice_personal_injury_s28_2_b",
                "conviction_mode": "summary",
                "exempt_under_s28_3": True,
                "proposed_fine_cents": 0,
                "proposed_imprisonment_months": 0,
            },
        ),
    ]
    try:
        for label, payload in cases:
            _assert_parity(binary, payload, label)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs() -> None:
    binary = _require_binary()
    bad_cli_cases = [
        ["cap161-medical"],
        ["cap161-medical", "bogus"],
        ["cap161-medical", "special_registration_pathway", " 2026-12-18", "rmq_direct", "hospital_authority", "true", "true", "true", "false", "false", "0", "0", "0", "false"],
        ["cap161-medical", "special_registration_pathway", "2026-02-29", "rmq_direct", "hospital_authority", "true", "true", "true", "false", "false", "0", "0", "0", "false"],
        ["cap161-medical", "cme_cycle_compliance", "2028-01-01", "non_specialist_mchk", "false", "1001", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
        ["cap161-medical", "disciplinary_and_appeal", "2026-12-18", "2026-12-17", "reprimand", "0", "0", "registered_medical_practitioner", "false", "", HOLIDAYS_CSV, COVERAGE_YEARS_CSV],
        ["cap161-medical", "disciplinary_and_appeal", "2026-12-10", "2026-12-18", "reprimand", "0", "0", "registered_medical_practitioner", "false", "2026-12-17", HOLIDAYS_CSV, COVERAGE_YEARS_CSV],
        ["cap161-medical", "criminal_offence_s28", "unlawful_use_of_title_s28_1", "bad_mode", "false", "0", "0"],
    ]
    for args in bad_cli_cases:
        proc = _run_lean(binary, args)
        assert proc.returncode != 0, f"Expected non-zero for {args!r}: stdout={proc.stdout!r}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False
