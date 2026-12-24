"""Python-vs-Lean 4.36.0 differential parity for welfare_oala_wfa_cliff_2026 (#170)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.welfare_oala_wfa_cliff_2026 import (
    CLIFF_LEAN_THEOREMS,
    OALA_LEAN_THEOREMS,
    TOOL_CLIFF,
    TOOL_OALA_WFA,
    WFA_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_from",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
        binary = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, command: str, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), command, *args],
        check=False,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )
    return proc.returncode, json.loads(proc.stdout)


def _fmt_opt(val: Any) -> str:
    if val is None:
        return "none"
    if isinstance(val, bool):
        return "1" if val else "0"
    return str(val)


def _strip_py_only(receipt: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in receipt.items() if k not in PYTHON_ONLY_KEYS}


def _check_oala(binary: Path, payload: dict[str, Any], *, expect_uncovered: bool = False) -> dict[str, Any]:
    py = execute_tool(TOOL_OALA_WFA, {"scheme": "oala", **payload})
    assert py["ok"] is True
    args = [
        payload["assessment_date"],
        str(payload["applicant_age"]),
        payload["marital_status"],
        str(payload["base_monthly_income_cents"]),
        str(payload["gross_assets_cents"]),
        _fmt_opt(payload.get("spouse_age")),
        _fmt_opt(payload.get("spouse_also_eligible_oala", False)),
        str(payload.get("annuity_lump_sum_premium_cents", 0)),
        str(payload.get("annuity_monthly_payout_cents", 0)),
        str(payload.get("annuity_surrender_value_cents", 0)),
        str(payload.get("spouse_under_65_mpf_tvc_accrued_cents", 0)),
        str(payload.get("spouse_under_65_mandatory_mpf_monthly_cents", 0)),
        str(payload.get("co_residing_children_income_cents", 0)),
        str(payload.get("co_residing_children_assets_cents", 0)),
    ]
    code, lean = _run_lean(binary, "oala-eval", args)
    assert code == 0, (payload, lean)
    py_cmp = _strip_py_only(py)
    if expect_uncovered:
        assert py["schedule_coverage_complete"] is False
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == []
        py_cmp.pop("verification_tier", None)
        py_cmp.pop("lean_theorems", None)
        lean.pop("verification_tier", None)
        lean.pop("lean_theorems", None)
    assert py_cmp == lean, (payload, py, lean)
    return py


def _check_wfa(binary: Path, payload: dict[str, Any], *, expect_uncovered: bool = False) -> dict[str, Any]:
    py = execute_tool(TOOL_OALA_WFA, {"scheme": "wfa", **payload})
    assert py["ok"] is True
    args = [
        payload["assessment_date"],
        str(payload["household_size"]),
        str(payload["eligible_children"]),
        str(payload["working_hours_tenths"]),
        str(payload["monthly_income_cents"]),
        str(payload["household_assets_cents"]),
        _fmt_opt(payload.get("is_single_parent", False)),
        _fmt_opt(payload.get("receiving_cssa", False)),
    ]
    code, lean = _run_lean(binary, "wfa-eval", args)
    assert code == 0, (payload, lean)
    py_cmp = _strip_py_only(py)
    if expect_uncovered:
        assert py["schedule_coverage_complete"] is False
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == []
        py_cmp.pop("verification_tier", None)
        py_cmp.pop("lean_theorems", None)
        lean.pop("verification_tier", None)
        lean.pop("lean_theorems", None)
    assert py_cmp == lean, (payload, py, lean)
    return py


def _check_cliff(binary: Path, payload: dict[str, Any], *, expect_uncovered: bool = False) -> dict[str, Any]:
    py = execute_tool(TOOL_CLIFF, payload)
    assert py["ok"] is True
    args = [
        payload["assessment_date"],
        str(payload["household_size"]),
        str(payload["eligible_children"]),
        str(payload["working_hours_tenths"]),
        str(payload["household_assets_cents"]),
        str(payload["base_monthly_income_cents"]),
        str(payload["new_monthly_income_cents"]),
        _fmt_opt(payload.get("is_single_parent", False)),
        _fmt_opt(payload.get("receiving_cssa", False)),
        _fmt_opt(payload.get("include_oala", False)),
        str(payload.get("oala_applicant_age", 65)),
        str(payload.get("oala_marital_status", "single")),
        _fmt_opt(payload.get("oala_base_monthly_income_cents")),
        _fmt_opt(payload.get("oala_new_monthly_income_cents")),
        _fmt_opt(payload.get("oala_gross_assets_cents")),
        str(payload.get("oala_annuity_lump_sum_premium_cents", 0)),
        str(payload.get("oala_annuity_monthly_payout_cents", 0)),
        str(payload.get("oala_annuity_surrender_value_cents", 0)),
        _fmt_opt(payload.get("oala_spouse_age")),
        _fmt_opt(payload.get("oala_spouse_also_eligible", False)),
        str(payload.get("oala_spouse_under_65_mpf_tvc_accrued_cents", 0)),
        str(payload.get("oala_spouse_under_65_mandatory_mpf_monthly_cents", 0)),
        _fmt_opt(payload.get("include_prh_gate", False)),
        _fmt_opt(payload.get("include_legal_aid_gate", False)),
        _fmt_opt(payload.get("legal_aid_disposable_capital_cents")),
        str(payload.get("legal_aid_applicant_age", 40)),
    ]
    code, lean = _run_lean(binary, "benefit-cliff-eval", args)
    assert code == 0, (payload, lean)
    py_cmp = _strip_py_only(py)
    if expect_uncovered:
        assert py["schedule_coverage_complete"] is False
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == []
        py_cmp.pop("verification_tier", None)
        py_cmp.pop("lean_theorems", None)
        lean.pop("verification_tier", None)
        lean.pop("lean_theorems", None)
    assert py_cmp == lean, (payload, py, lean)
    return py


def test_exported_theorems_are_general_property() -> None:
    all_theorems = set(OALA_LEAN_THEOREMS) | set(WFA_LEAN_THEOREMS) | set(CLIFF_LEAN_THEOREMS)
    for name in sorted(all_theorems):
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, f"{name} missing or not general_property"


def test_oala_and_wfa_boundary_and_randomized_parity(lean_bin: Path) -> None:
    rng = random.Random(20261225)
    # Deterministic boundaries & step-down checks
    _check_oala(
        lean_bin,
        {
            "assessment_date": "2025-03-31",
            "applicant_age": 65,
            "marital_status": "single",
            "base_monthly_income_cents": 100000,
            "gross_assets_cents": 20000000,
        },
        expect_uncovered=True,
    )
    _check_oala(
        lean_bin,
        {
            "assessment_date": "2027-04-01",
            "applicant_age": 65,
            "marital_status": "married",
            "spouse_age": 64,
            "base_monthly_income_cents": 1700000,
            "gross_assets_cents": 70000000,
            "spouse_under_65_mpf_tvc_accrued_cents": 20000000,
            "spouse_under_65_mandatory_mpf_monthly_cents": 150000,
        },
        expect_uncovered=True,
    )
    _check_wfa(
        lean_bin,
        {
            "assessment_date": "2026-04-01",
            "household_size": 5,
            "eligible_children": 2,
            "working_hours_tenths": 1920,
            "monthly_income_cents": 2650000,
            "household_assets_cents": 67500000,
        },
    )
    for _ in range(40):
        d = rng.choice(["2025-06-15", "2026-01-31", "2026-02-01", "2026-03-31", "2026-04-01", "2026-12-04", "2027-03-31"])
        mar = rng.choice(["single", "married"])
        sp_age = rng.choice([None, 55, 64, 65, 72])
        _check_oala(
            lean_bin,
            {
                "assessment_date": d,
                "applicant_age": rng.choice([60, 64, 65, 70, 85]),
                "marital_status": mar,
                "spouse_age": sp_age,
                "spouse_also_eligible_oala": rng.choice([False, True]),
                "base_monthly_income_cents": rng.randint(0, 2_000_000),
                "gross_assets_cents": rng.randint(0, 100_000_000),
                "annuity_lump_sum_premium_cents": rng.randint(0, 60_000_000),
                "annuity_monthly_payout_cents": rng.randint(0, 500_000),
                "annuity_surrender_value_cents": rng.randint(0, 50_000_000),
                "spouse_under_65_mpf_tvc_accrued_cents": rng.randint(0, 50_000_000),
                "spouse_under_65_mandatory_mpf_monthly_cents": rng.randint(0, 200_000),
                "co_residing_children_income_cents": rng.randint(0, 5_000_000),
                "co_residing_children_assets_cents": rng.randint(0, 100_000_000),
            },
        )
    for _ in range(40):
        d = rng.choice(["2025-04-01", "2026-03-31", "2026-04-01", "2026-11-15", "2027-03-31"])
        sz = rng.randint(1, 14)
        ch = rng.randint(0, sz - 1)
        sp = rng.choice([False, True]) if ch >= 1 else False
        _check_wfa(
            lean_bin,
            {
                "assessment_date": d,
                "household_size": sz,
                "eligible_children": ch,
                "working_hours_tenths": rng.choice([0, 359, 360, 539, 540, 719, 720, 1439, 1440, 1679, 1680, 1919, 1920, 2400]),
                "monthly_income_cents": rng.randint(0, 4_200_000),
                "household_assets_cents": rng.randint(0, 100_000_000),
                "is_single_parent": sp,
                "receiving_cssa": rng.choice([False, False, False, True]),
            },
        )


def test_benefit_cliff_randomized_parity(lean_bin: Path) -> None:
    rng = random.Random(1702026)
    for _ in range(40):
        d = rng.choice(["2026-04-01", "2026-06-15", "2026-12-03", "2026-12-04", "2027-03-31"])
        sz = rng.randint(1, 12)
        ch = rng.randint(0, sz - 1)
        sp = rng.choice([False, True]) if ch >= 1 else False
        base_inc = rng.randint(0, 4_000_000)
        new_inc = base_inc + rng.choice([0, 1, 100, 5000, 500000])
        _check_cliff(
            lean_bin,
            {
                "assessment_date": d,
                "household_size": sz,
                "eligible_children": ch,
                "working_hours_tenths": rng.choice([360, 720, 1440, 1680, 1920]),
                "household_assets_cents": rng.randint(0, 90_000_000),
                "base_monthly_income_cents": base_inc,
                "new_monthly_income_cents": new_inc,
                "is_single_parent": sp,
                "receiving_cssa": rng.choice([False, False, True]),
                "include_oala": rng.choice([False, True]),
                "oala_applicant_age": rng.choice([64, 65, 70]),
                "oala_marital_status": rng.choice(["single", "married"]),
                "oala_base_monthly_income_cents": rng.randint(0, 1_800_000),
                "oala_new_monthly_income_cents": rng.randint(0, 1_800_000),
                "oala_gross_assets_cents": rng.randint(0, 80_000_000),
                "oala_spouse_age": rng.choice([None, 63, 66]),
                "oala_spouse_also_eligible": rng.choice([False, True]),
                "include_prh_gate": rng.choice([False, True]),
                "include_legal_aid_gate": rng.choice([False, True]),
                "legal_aid_disposable_capital_cents": rng.randint(0, 60_000_000),
                "legal_aid_applicant_age": rng.choice([35, 59, 60, 70]),
            },
        )


def test_lean_cli_invalid_inputs_rejected(lean_bin: Path) -> None:
    bad_calls = [
        ("oala-eval", ["2026-05-01"]),
        ("oala-eval", ["2026-5-1", "65", "single", "0", "0", "none", "0", "0", "0", "0", "0", "0", "0", "0"]),
        ("oala-eval", ["2026-05-01", "131", "single", "0", "0", "none", "0", "0", "0", "0", "0", "0", "0", "0"]),
        ("wfa-eval", ["2026-05-01", "0", "0", "1920", "100000", "100000", "0", "0"]),
        ("wfa-eval", ["2026-05-01", "2", "2", "1920", "100000", "100000", "0", "0"]),
        ("wfa-eval", ["2026-05-01", "2", "0", "400", "100000", "100000", "1", "0"]),
        ("wfa-eval", ["2026-05-01", "2", "0", "20001", "100000", "100000", "0", "0"]),
        (
            "benefit-cliff-eval",
            [
                "2026-05-01", "4", "1", "1920", "100000", "200000", "199999", "0", "0",
                "0", "65", "single", "none", "none", "none", "0", "0", "0", "none", "0", "0", "0",
                "0", "0", "none", "40",
            ],
        ),
        (
            "benefit-cliff-eval",
            [
                "2026-03-31", "4", "1", "1920", "100000", "200000", "210000", "0", "0",
                "0", "65", "single", "none", "none", "none", "0", "0", "0", "none", "0", "0", "0",
                "1", "0", "none", "40",
            ],
        ),
        (
            "benefit-cliff-eval",
            [
                "2026-03-26", "4", "1", "1920", "100000", "200000", "210000", "0", "0",
                "0", "65", "single", "none", "none", "none", "0", "0", "0", "none", "0", "0", "0",
                "0", "1", "none", "40",
            ],
        ),
    ]
    for cmd, args in bad_calls:
        code, data = _run_lean(lean_bin, cmd, args)
        assert code == 1, (cmd, args, code, data)
        assert data["ok"] is False
