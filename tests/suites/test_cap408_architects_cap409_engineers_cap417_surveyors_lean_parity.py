"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap408-builtenv`."""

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
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap408_architects_cap409_engineers_cap417_surveyors.json"
TOOL_NAME = "hk_cap408_built_env_professions_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "stale_weight_warning",
}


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


def _b(v: bool | None, default: bool = False) -> str:
    val = default if v is None else v
    return "true" if val else "false"


def _s(v: Any, default: str = "") -> str:
    return default if v is None else str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = str(payload["mode"])
    weather_csv = ",".join(payload.get("severe_weather_dates", []))
    if mode == "registration_eligibility":
        return [
            "cap408-builtenv",
            mode,
            _s(payload.get("ordinance")),
            _s(payload.get("application_date")),
            _s(payload.get("qualification_pathway")),
            _s(payload.get("hk_relevant_experience_months")),
            _b(payload.get("ordinarily_resident_hk"), False),
            _s(payload.get("continuous_absence_from_hk_months"), "0"),
            _b(payload.get("precluded_by_inquiry_or_disciplinary_order"), False),
            _b(payload.get("written_competence_declaration_signed"), False),
            _b(payload.get("fit_and_proper"), False),
            _b(payload.get("disrepute_conviction_with_imprisonment"), False),
            _b(payload.get("prior_professional_misconduct_or_neglect"), False),
            _b(payload.get("disclosed_adverse_history_in_application"), False),
            _b(payload.get("discipline_or_division_specified"), True),
        ]
    if mode == "renewal_lapse_and_removal":
        return [
            "cap408-builtenv",
            mode,
            _s(payload.get("ordinance")),
            _s(payload.get("registration_start_date")),
            _s(payload.get("evaluation_date")),
            _s(payload.get("renewal_application_date"), ""),
            _b(payload.get("renewal_fee_paid"), True),
            _b(payload.get("extension_granted_by_board"), False),
            _s(payload.get("continuous_absence_from_hk_months"), "0"),
            _s(payload.get("particulars_change_date"), ""),
            _s(payload.get("particulars_notified_date"), ""),
            _s(payload.get("removal_notice_posted_date"), ""),
            _b(payload.get("defect_remedied_before_removal"), False),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            weather_csv,
        ]
    if mode == "disciplinary_inquiry_and_appeal":
        return [
            "cap408-builtenv",
            mode,
            _s(payload.get("ordinance")),
            _s(payload.get("action_kind")),
            _s(payload.get("order_type"), ""),
            _s(payload.get("notice_or_service_date")),
            _s(payload.get("hearing_notice_date"), ""),
            _s(payload.get("hearing_date"), ""),
            _s(payload.get("inquiry_committee_size"), "3"),
            _b(payload.get("review_committee_overlaps_inquiry"), False),
            _s(payload.get("suspension_period_months"), "0"),
            _b(payload.get("unjust_and_inequitable_finding"), False),
            _s(payload.get("appeal_notice_date"), ""),
            _s(payload.get("ca_judgment_date"), ""),
            _s(payload.get("cfa_leave_application_date"), ""),
            _s(payload.get("cfa_leave_extension_days"), "0"),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            weather_csv,
        ]
    return [
        "cap408-builtenv",
        mode,
        _s(payload.get("ordinance")),
        _s(payload.get("conduct_date")),
        _s(payload.get("offence_conduct")),
        _b(payload.get("currently_on_register"), False),
        _b(payload.get("registered_in_claimed_branch"), True),
        _b(payload.get("qualifying_branch_included_in_title"), True),
        _b(payload.get("related_to_buildings_design_construction_fitting_out"), True),
        _b(payload.get("overseas_institute_member_non_misleading"), False),
        _b(payload.get("is_multidisciplinary_practice"), False),
        _b(payload.get("supervised_at_each_place_of_business"), False),
        _b(payload.get("full_time_control_and_management"), False),
        _b(payload.get("supervisor_acts_concurrently_unrelated_entity"), False),
        _b(payload.get("has_reasonable_or_lawful_excuse"), False),
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _compare_case(binary: Path, label: str, payload: dict[str, Any]) -> dict[str, Any]:
    raw_py = dict(execute_tool(TOOL_NAME, payload))
    py_res = {k: v for k, v in raw_py.items() if k not in PYTHON_ONLY_KEYS}
    proc = _run_lean(binary, _to_cli_args(payload))
    assert proc.returncode == 0, f"{label} lean failed: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    return lean_res


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            res = _compare_case(binary, vec["id"], vec["input"])
            if vec["id"] in (
                "cap408_m2_future_2030_particulars_holiday_coverage_stepdown",
                "cap408_m3_pre_1997_costs_unauthorized_and_pre_2005_no_cfa_stepdown",
                "cap409_m3_ord10_2005_straddle_appeal_cfa_available_on_ca_judgment",
            ):
                assert res["holiday_coverage_complete"] is False
                assert res["verification_tier"] == "tier1_official_vectors"
                assert res["lean_theorems"] == []
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = []

    # Mode 1: all 3 ordinances x commencement boundaries x pathways x 11/12/13m exp x 23/24/25m absence
    for ord_slug in ("cap408_arb", "cap409_erb", "cap417_srb"):
        for app_d in ("1990-05-03", "1990-05-04", "1991-07-18", "1991-07-19", "2026-06-01"):
            for pathway in ("hk_institute_member", "accepted_equivalent_body", "accepted_exam_training_experience", "unqualified"):
                cases.append(
                    {
                        "mode": "registration_eligibility",
                        "ordinance": ord_slug,
                        "application_date": app_d,
                        "qualification_pathway": pathway,
                        "hk_relevant_experience_months": 12,
                        "ordinarily_resident_hk": True,
                        "continuous_absence_from_hk_months": 24 if pathway == "unqualified" else 0,
                        "written_competence_declaration_signed": True,
                        "fit_and_proper": True,
                        "discipline_or_division_specified": pathway != "accepted_exam_training_experience",
                    }
                )

    # Mode 2: all 3 ordinances x renewal window edges x particulars & removal rollovers & step-down
    for ord_slug in ("cap408_arb", "cap409_erb", "cap417_srb"):
        for app_d in ("2026-03-14", "2026-03-15", "2026-05-18", "2026-05-19", "2026-06-15"):
            cases.append(
                {
                    "mode": "renewal_lapse_and_removal",
                    "ordinance": ord_slug,
                    "registration_start_date": "2025-06-15",
                    "evaluation_date": "2026-06-15" if app_d == "2026-06-15" else app_d,
                    "renewal_application_date": app_d,
                    "renewal_fee_paid": app_d != "2026-03-15",
                    "continuous_absence_from_hk_months": 7 if app_d == "2026-05-19" else 6,
                }
            )
        for ext in (False, True):
            for fee in (False, True):
                cases.append(
                    {
                        "mode": "renewal_lapse_and_removal",
                        "ordinance": ord_slug,
                        "registration_start_date": "2025-06-15",
                        "evaluation_date": "2026-06-20",
                        "renewal_application_date": "2026-06-01",
                        "renewal_fee_paid": fee,
                        "extension_granted_by_board": ext,
                    }
                )
        cases.append(
            {
                "mode": "renewal_lapse_and_removal",
                "ordinance": ord_slug,
                "registration_start_date": "1989-01-01",
                "evaluation_date": "1990-01-01",
            }
        )

    # Mode 3: all 3 ordinances x all 8 order_types x cutoffs (1997/2005/2008/2026) x refusals
    for ord_slug in ("cap408_arb", "cap409_erb", "cap417_srb"):
        for ot in (
            "remove_permanent",
            "remove_fixed_period",
            "written_reprimand",
            "suspended_order",
            "reapplication_bar",
            "oral_admonition",
            "costs_order",
            "monetary_fine",
        ):
            cases.append(
                {
                    "mode": "disciplinary_inquiry_and_appeal",
                    "ordinance": ord_slug,
                    "action_kind": "disciplinary_order",
                    "order_type": ot,
                    "notice_or_service_date": "2026-01-03",
                    "hearing_notice_date": "2025-11-01",
                    "hearing_date": "2025-11-29",
                    "inquiry_committee_size": 3,
                    "suspension_period_months": 24,
                    "unjust_and_inequitable_finding": True,
                    "appeal_notice_date": "2026-04-08",
                    "ca_judgment_date": "2026-06-03",
                    "cfa_leave_application_date": "2026-07-02",
                    "cfa_leave_extension_days": 7,
                }
            )
        for act in ("refusal_of_registration", "refusal_of_renewal"):
            cases.append(
                {
                    "mode": "disciplinary_inquiry_and_appeal",
                    "ordinance": ord_slug,
                    "action_kind": act,
                    "notice_or_service_date": "2026-01-31",
                    "appeal_notice_date": "2026-05-01",
                }
            )

    # Mode 4: all 3 ordinances x all 9 conducts x key flag combinations
    for ord_slug in ("cap408_arb", "cap409_erb", "cap417_srb"):
        for cond in (
            "use_bare_generic_title",
            "use_registered_title_or_initials",
            "use_registered_title_missing_or_wrong_branch",
            "firm_or_company_title_use",
            "advertising_as_registered",
            "fraudulent_or_false_registration",
            "falsification_or_impersonation",
            "false_hk_ordinary_residence_claim",
            "inquiry_witness_default_or_refusal",
        ):
            for on_reg in (False, True):
                cases.append(
                    {
                        "mode": "title_and_criminal_offence",
                        "ordinance": ord_slug,
                        "conduct_date": "2026-06-01",
                        "offence_conduct": cond,
                        "currently_on_register": on_reg,
                        "registered_in_claimed_branch": False if cond == "use_registered_title_missing_or_wrong_branch" else True,
                        "qualifying_branch_included_in_title": on_reg,
                        "related_to_buildings_design_construction_fitting_out": not on_reg,
                        "overseas_institute_member_non_misleading": cond in (
                            "advertising_as_registered",
                            "use_registered_title_or_initials",
                        ),
                        "is_multidisciplinary_practice": cond == "firm_or_company_title_use",
                        "supervised_at_each_place_of_business": on_reg,
                        "full_time_control_and_management": False,
                        "supervisor_acts_concurrently_unrelated_entity": False,
                        "has_reasonable_or_lawful_excuse": on_reg,
                    }
                )

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            _compare_case(binary, f"sweep_{idx}_{payload['mode']}_{payload['ordinance']}", payload)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_malformed_inputs_with_nonzero_exit() -> None:
    binary = _require_binary()
    bad_invocations = [
        ["cap408-builtenv"],
        ["cap408-builtenv", "bad_mode"],
        ["cap408-builtenv", "registration_eligibility", "cap408_arb"],
        ["cap408-builtenv", "registration_eligibility", " cap408_arb ", "2026-06-01", "hk_institute_member", "12", "true", "0", "false", "true", "true", "false", "false", "false", "true"],
        ["cap408-builtenv", "registration_eligibility", "cap408_arb", " 2026-06-01", "hk_institute_member", "12", "true", "0", "false", "true", "true", "false", "false", "false", "true"],
        ["cap408-builtenv", "registration_eligibility", "cap408_arb", "2026-02-29", "hk_institute_member", "12", "true", "0", "false", "true", "true", "false", "false", "false", "true"],
        ["cap408-builtenv", "disciplinary_inquiry_and_appeal", "cap408_arb", "disciplinary_order", "", "2026-01-10", "", "", "3", "false", "0", "false", "", "", "", "0", "", "", ""],
        ["cap408-builtenv", "renewal_lapse_and_removal", "cap408_arb", "2025-06-01", "2026-01-01", "", "true", "false", "0", "2025-05-31", "", "", "false", "", "", ""],
        ["cap408-builtenv", "renewal_lapse_and_removal", "cap408_arb", "2025-06-01", "2026-01-01", "", "true", "false", "0", "2026-01-02", "", "", "false", "", "", ""],
        ["cap408-builtenv", "renewal_lapse_and_removal", "cap408_arb", "2025-06-01", "2026-01-01", "", "true", "false", "0", "", "", "2025-05-31", "false", "", "", ""],
        ["cap408-builtenv", "renewal_lapse_and_removal", "cap408_arb", "2025-06-01", "2026-01-01", "", "true", "false", "0", "", "", "2026-01-02", "false", "", "", ""],
        ["cap408-builtenv", "title_and_criminal_offence", "cap408_arb", "2026-06-01", "bogus_conduct", "false", "true", "true", "true", "false", "false", "false", "false", "false", "false"],
    ]
    for args in bad_invocations:
        proc = _run_lean(binary, args)
        assert proc.returncode == 1, f"Expected exit 1 for {args!r}, got {proc.returncode}: {proc.stdout}"
        body = json.loads(proc.stdout)
        assert body["ok"] is False
