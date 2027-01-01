"""Python-vs-Lean 4.36.0 differential parity for Cap. 571 licensing/CPT/RO."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap571_sfc_licensing_cpt_ro import (
    CAP571_LICENSING_LEAN_THEOREMS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap571_sfc_licensing_cpt_ro.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "scope_note",
}


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    grp = payload.get("cpt_competence_group_count")
    return [
        "cap571-licensing-cpt-ro",
        payload["evaluation_date"],
        str(payload["regulated_activity_type"]),
        payload["entity_type"],
        _b(bool(payload.get("has_sfc_licence_or_registration", True))),
        _b(bool(payload.get("active_marketing_from_outside_hk", False))),
        str(payload.get("ro_count", 0)),
        str(payload.get("executive_director_ro_count", 0)),
        str(payload.get("unapproved_executive_director_count", 0)),
        str(payload.get("hk_resident_ro_count", 0)),
        str(payload.get("profit_gained_or_loss_avoided_cents", 0)),
        str(payload.get("proposed_penalty_cents", 0)),
        payload.get("individual_role", "none"),
        str(payload.get("licensed_ra_count", 1)),
        "-" if grp is None else str(grp),
        _b(bool(payload.get("is_new_joiner", False))),
        str(payload.get("cpt_total_hours_tenths", 0)),
        str(payload.get("cpt_directly_relevant_hours_tenths", 0)),
        str(payload.get("cpt_ethics_hours_tenths", 0)),
        str(payload.get("cpt_regulatory_compliance_hours_tenths", 0)),
    ]


def _run_lean(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    return json.loads(proc.stdout)


def test_theorem_kinds_all_general_property() -> None:
    assert len(CAP571_LICENSING_LEAN_THEOREMS) == 19
    for thm in CAP571_LICENSING_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, f"Theorem {thm} not general_property"


def test_vectors_match_lean_exactly(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py_res = execute_tool(TOOL, vec["input"])
        lean_res = _run_lean(lean_bin, vec["input"])
        py_cmp = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
        assert py_cmp == lean_res, f"Mismatch on {vec['id']}:\nPY={py_cmp}\nLEAN={lean_res}"


def test_differential_sweeps_match_lean(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {"evaluation_date": "2003-03-31", "regulated_activity_type": 1, "entity_type": "licensed_corporation", "proposed_penalty_cents": 2_000_000_000},
        {"evaluation_date": "2003-04-01", "regulated_activity_type": 9, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1},
        {"evaluation_date": "2011-06-01", "regulated_activity_type": 10, "entity_type": "registered_institution", "has_sfc_licence_or_registration": False},
        {"evaluation_date": "2021-12-31", "regulated_activity_type": 1, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "individual_role": "responsible_officer", "licensed_ra_count": 3, "cpt_total_hours_tenths": 150},
        {"evaluation_date": "2021-12-31", "regulated_activity_type": 1, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "individual_role": "licensed_representative", "licensed_ra_count": 2, "cpt_competence_group_count": 1, "cpt_total_hours_tenths": 50},
        {"evaluation_date": "2021-12-31", "regulated_activity_type": 7, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "individual_role": "licensed_representative", "cpt_total_hours_tenths": 0},
        {"evaluation_date": "2021-12-31", "regulated_activity_type": 7, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "individual_role": "licensed_representative", "licensed_ra_count": 3, "cpt_total_hours_tenths": 0},
        {"evaluation_date": "2026-12-26", "regulated_activity_type": 11, "entity_type": "licensed_corporation", "individual_role": "responsible_officer", "cpt_total_hours_tenths": 0},
        {"evaluation_date": "2022-01-01", "regulated_activity_type": 1, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "individual_role": "responsible_officer", "is_new_joiner": True, "cpt_total_hours_tenths": 120, "cpt_directly_relevant_hours_tenths": 50, "cpt_ethics_hours_tenths": 20, "cpt_regulatory_compliance_hours_tenths": 20},
        {"evaluation_date": "2024-10-02", "regulated_activity_type": 13, "entity_type": "licensed_corporation", "ro_count": 2, "executive_director_ro_count": 1, "hk_resident_ro_count": 1, "profit_gained_or_loss_avoided_cents": 333_333_334, "proposed_penalty_cents": 1_000_000_003},
        {"evaluation_date": "2026-06-01", "regulated_activity_type": 2, "entity_type": "licensed_corporation", "has_sfc_licence_or_registration": False, "active_marketing_from_outside_hk": True, "ro_count": 1, "executive_director_ro_count": 0, "unapproved_executive_director_count": 1, "hk_resident_ro_count": 0, "individual_role": "licensed_representative", "is_new_joiner": True, "cpt_total_hours_tenths": 80, "cpt_directly_relevant_hours_tenths": 40, "cpt_ethics_hours_tenths": 10, "cpt_regulatory_compliance_hours_tenths": 10},
    ]
    for payload in cases:
        py_res = execute_tool(TOOL, payload)
        lean_res = _run_lean(lean_bin, payload)
        py_cmp = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
        assert py_cmp == lean_res, f"Mismatch on {payload}:\nPY={py_cmp}\nLEAN={lean_res}"


@pytest.mark.parametrize(
    "bad_args",
    [
        [" 2026-06-01", "1", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01 ", "1", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01\u00a0", "1", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-02-30", "1", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01", "01", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01", "1", "licensed_corporation", "true", "false", "00", "0", "0", "0", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01", "1", "licensed_corporation", "true", "false", "02", "1", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
        ["2026-06-01", "1", "licensed_corporation", "true", "false", "2", "1", "0", "1", "0", "0", "none", "1", "01", "false", "0", "0", "0", "0"],
        ["2026-06-01", "1", "licensed_corporation", "true", "false", "1", "2", "0", "1", "0", "0", "none", "1", "-", "false", "0", "0", "0", "0"],
    ],
)
def test_lean_cli_rejects_whitespace_and_leading_zeros(lean_bin: Path, bad_args: list[str]) -> None:
    proc = subprocess.run(
        [str(lean_bin), "cap571-licensing-cpt-ro", *bad_args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode != 0, f"Expected non-zero exit for {bad_args}, got stdout={proc.stdout}"
