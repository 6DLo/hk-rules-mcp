"""Python-vs-Lean 4.36.0 differential parity for Cap. 112 Special Corporate Regimes (#189 & #450)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
import sys
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap112_special_regimes import (
    LEAN_THEOREMS,
    LEASE_TYPES,
    QCTC_TRACKS,
    REGIMES,
)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = "hk_corporate_concession_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}

LEGACY_FIELD_ORDER = (
    "regime",
    "year_of_assessment_start",
    "qualifying_profits_cents",
    "hk_fte_count",
    "hk_opex_cents",
    "election_made",
    "elect_15pct_rate",
    "is_financial_institution",
    "central_mgmt_control_in_hk",
    "qctc_track",
    "qctc_ctp_cents",
    "qctc_total_profits_cents",
    "qctc_cta_cents",
    "qctc_total_assets_cents",
    "lease_type",
    "acquired_before_ya_2023_24",
    "used_in_qualifying_before_ya_2023_24",
    "elected_actual_basis",
    "connected_person_unclawedback_foreign_allowance",
    "acquisition_cost_cents",
    "notional_allowance_cents",
    "prior_s14r2_years",
    "disposal_consideration_cents",
    "s14r2_completed_months",
    "s14ra_completed_months",
    "prior_da_granted_cents",
    "is_associated_management",
    "associated_interest_paid_cents",
    "lender_is_non_hk_associate",
    "lender_overseas_tax_rate_bps",
    "lender_tax_actually_paid",
    "lender_is_beneficial_owner",
    "lender_deferred_by_loss",
)

EXT_FIELD_ORDER = (
    "governing_date",
    "lease_term_months",
    "is_sublease",
    "years_in_hk_business",
    "sh_qp_y0_cents",
    "sh_tp_y0_cents",
    "sh_qa_y0_cents",
    "sh_ta_y0_cents",
    "sh_qp_y1_cents",
    "sh_tp_y1_cents",
    "sh_qa_y1_cents",
    "sh_ta_y1_cents",
    "sh_qp_y2_cents",
    "sh_tp_y2_cents",
    "sh_qa_y2_cents",
    "sh_ta_y2_cents",
)

DEFAULTS: dict[str, Any] = {
    "regime": "qctc",
    "year_of_assessment_start": 2025,
    "qualifying_profits_cents": 0,
    "hk_fte_count": 0,
    "hk_opex_cents": 0,
    "election_made": True,
    "elect_15pct_rate": False,
    "is_financial_institution": False,
    "central_mgmt_control_in_hk": True,
    "qctc_track": "dedicated",
    "qctc_ctp_cents": 0,
    "qctc_total_profits_cents": 0,
    "qctc_cta_cents": 0,
    "qctc_total_assets_cents": 0,
    "lease_type": "operating_lease",
    "acquired_before_ya_2023_24": False,
    "used_in_qualifying_before_ya_2023_24": False,
    "elected_actual_basis": False,
    "connected_person_unclawedback_foreign_allowance": False,
    "acquisition_cost_cents": 0,
    "notional_allowance_cents": 0,
    "prior_s14r2_years": 0,
    "disposal_consideration_cents": 0,
    "s14r2_completed_months": 0,
    "s14ra_completed_months": 0,
    "prior_da_granted_cents": 0,
    "is_associated_management": True,
    "associated_interest_paid_cents": 0,
    "lender_is_non_hk_associate": False,
    "lender_overseas_tax_rate_bps": 0,
    "lender_tax_actually_paid": False,
    "lender_is_beneficial_owner": True,
    "lender_deferred_by_loss": False,
    "governing_date": "",
    "lease_term_months": "",
    "is_sublease": False,
    "years_in_hk_business": 0,
    "sh_qp_y0_cents": 0,
    "sh_tp_y0_cents": 0,
    "sh_qa_y0_cents": 0,
    "sh_ta_y0_cents": 0,
    "sh_qp_y1_cents": 0,
    "sh_tp_y1_cents": 0,
    "sh_qa_y1_cents": 0,
    "sh_ta_y1_cents": 0,
    "sh_qp_y2_cents": 0,
    "sh_tp_y2_cents": 0,
    "sh_qa_y2_cents": 0,
    "sh_ta_y2_cents": 0,
}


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
        exe_cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_cand):
            return exe_cand
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(cand):
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing/unrunnable at {cand}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _fmt_arg(v: Any) -> str:
    if isinstance(v, bool):
        return str(int(v))
    return str(v)


def _run_lean(binary: Path, case: dict[str, Any], *, extended: bool = True) -> tuple[int, dict[str, Any]]:
    merged = {**DEFAULTS, **case}
    fields = LEGACY_FIELD_ORDER + EXT_FIELD_ORDER if extended else LEGACY_FIELD_ORDER
    args = [_fmt_arg(merged[k]) for k in fields]
    proc = subprocess.run(
        [str(binary), "cap112-special-regimes", *args],
        check=False,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def test_theorem_kinds_registered() -> None:
    for thm in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, thm


def test_vector_suite_lean_parity(lean_bin: Path) -> None:
    doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_special_regimes.json").read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        py = execute_tool(TOOL, vec["input"])
        rc, lean = _run_lean(lean_bin, vec["input"], extended=True)
        assert rc == 0, (vec["id"], lean)
        py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
        assert lean == py_cmp, vec["id"]


def test_legacy_33_arg_cli_backwards_compatible(lean_bin: Path) -> None:
    case = {"regime": "qctc", "year_of_assessment_start": 2025, "qualifying_profits_cents": 100_000_000}
    py = execute_tool(TOOL, case)
    rc, lean = _run_lean(lean_bin, case, extended=False)
    assert rc == 0, lean
    py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    assert lean == py_cmp


def test_fuzz_differential_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(189)
    for _ in range(120):
        yrs = rng.choice((0, 0, 1, 2, 3, 5))
        tp0 = rng.choice((0, 100_000_000))
        ta0 = rng.choice((0, 100_000_000))
        tp1 = rng.choice((0, 100_000_000))
        ta1 = rng.choice((0, 100_000_000))
        tp2 = rng.choice((0, 100_000_000))
        ta2 = rng.choice((0, 100_000_000))
        case: dict[str, Any] = {
            "regime": rng.choice(REGIMES),
            "year_of_assessment_start": rng.choice((2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025, 2026, 2027)),
            "qualifying_profits_cents": rng.randint(0, 5_000_000_000),
            "hk_fte_count": rng.randint(0, 5),
            "hk_opex_cents": rng.choice((0, 49_999_999, 50_000_000, 99_999_999, 100_000_000, 200_000_000, 390_000_000, 780_000_000, 900_000_000)),
            "election_made": rng.choice((True, False)),
            "elect_15pct_rate": rng.choice((True, False)),
            "is_financial_institution": rng.choice((True, False)),
            "central_mgmt_control_in_hk": rng.choice((True, False)),
            "qctc_track": rng.choice(QCTC_TRACKS),
            "qctc_ctp_cents": rng.randint(0, 100_000_000),
            "qctc_total_profits_cents": rng.choice((0, 100_000_000)),
            "qctc_cta_cents": rng.randint(0, 100_000_000),
            "qctc_total_assets_cents": rng.choice((0, 100_000_000)),
            "lease_type": rng.choice(LEASE_TYPES),
            "acquired_before_ya_2023_24": rng.choice((True, False)),
            "used_in_qualifying_before_ya_2023_24": rng.choice((True, False)),
            "elected_actual_basis": rng.choice((True, False)),
            "connected_person_unclawedback_foreign_allowance": rng.choice((True, False)),
            "acquisition_cost_cents": rng.randint(0, 2_000_000_000),
            "notional_allowance_cents": rng.randint(0, 500_000_000),
            "prior_s14r2_years": rng.randint(0, 10),
            "disposal_consideration_cents": rng.choice((0, 2_000_000_000)),
            "s14r2_completed_months": rng.randint(0, 60),
            "s14ra_completed_months": rng.randint(0, 60),
            "prior_da_granted_cents": rng.randint(0, 1_500_000_000),
            "is_associated_management": rng.choice((True, False)),
            "associated_interest_paid_cents": rng.choice((0, 50_000_000, 250_000_000)),
            "lender_is_non_hk_associate": rng.choice((True, False)),
            "lender_overseas_tax_rate_bps": rng.choice((0, 500, 824, 825, 1500, 1650)),
            "lender_tax_actually_paid": rng.choice((True, False)),
            "lender_is_beneficial_owner": rng.choice((True, False)),
            "lender_deferred_by_loss": rng.choice((True, False)),
            "is_sublease": rng.choice((True, False)),
            "years_in_hk_business": yrs,
            "sh_qp_y0_cents": rng.randint(0, tp0),
            "sh_tp_y0_cents": tp0,
            "sh_qa_y0_cents": rng.randint(0, ta0),
            "sh_ta_y0_cents": ta0,
            "sh_qp_y1_cents": rng.randint(0, tp1),
            "sh_tp_y1_cents": tp1,
            "sh_qa_y1_cents": rng.randint(0, ta1),
            "sh_ta_y1_cents": ta1,
            "sh_qp_y2_cents": rng.randint(0, tp2),
            "sh_tp_y2_cents": tp2,
            "sh_qa_y2_cents": rng.randint(0, ta2),
            "sh_ta_y2_cents": ta2,
        }
        if rng.random() < 0.5:
            case["governing_date"] = rng.choice(("2016-03-31", "2016-04-01", "2017-03-31", "2017-04-01", "2017-07-07", "2020-03-31", "2020-04-01", "2026-12-04"))
        if rng.random() < 0.5:
            case["lease_term_months"] = rng.choice((6, 12, 13, 24))
        if case["regime"] == "qctc" and yrs >= 1 and case["qctc_track"] == "dedicated":
            case["qctc_track"] = "safe_harbour_3yr"
        py = execute_tool(TOOL, case)
        rc, lean = _run_lean(lean_bin, case, extended=True)
        assert rc == 0, (case, lean)
        py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
        assert lean == py_cmp, case


def test_blind_review_regressions_lean_parity(lean_bin: Path) -> None:
    cases = [
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "funding_lease",
            "acquisition_cost_cents": 1_000_000_000,
        },
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "wet_lease",
            "acquisition_cost_cents": 1_000_000_000,
        },
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "funding_lease",
            "acquisition_cost_cents": 600_000_000,
        },
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2022,
            "qualifying_profits_cents": 1_000_000_000,
            "lease_type": "operating_lease",
        },
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "associated_interest_paid_cents": 100_000_000,
            "lender_is_non_hk_associate": True,
            "lender_overseas_tax_rate_bps": 0,
            "lender_tax_actually_paid": False,
            "lender_is_beneficial_owner": True,
        },
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "qualifying_profits_cents": 500_000_000,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "associated_interest_paid_cents": 100_000_000,
            "lender_is_non_hk_associate": True,
            "lender_overseas_tax_rate_bps": 0,
            "lender_tax_actually_paid": False,
            "lender_is_beneficial_owner": False,
        },
        # PR #526 review fixes: sub-lease exclusions (2a/2b/2c), aircraft 2017-04-01 cutoff, QCTC s.14E
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2017,
            "governing_date": "2017-04-01",
            "qualifying_profits_cents": 100_000_000,
        },
        {
            "regime": "aircraft_lessor",
            "year_of_assessment_start": 2024,
            "qualifying_profits_cents": 1_000_000_000,
            "hk_fte_count": 1,
            "hk_opex_cents": 200_000_000,
            "lease_type": "operating_lease",
            "is_sublease": True,
            "acquisition_cost_cents": 600_000_000,
            "prior_da_granted_cents": 50_000_000,
        },
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2024,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "funding_lease",
            "lease_term_months": 12,
            "is_sublease": True,
        },
        {
            "regime": "ship_lessor",
            "year_of_assessment_start": 2025,
            "hk_fte_count": 2,
            "hk_opex_cents": 780_000_000,
            "lease_type": "operating_lease",
            "is_sublease": True,
            "acquisition_cost_cents": 1_000_000_000,
        },
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "qctc_track": "commissioner_determination",
            "years_in_hk_business": 1,
            "sh_qp_y0_cents": 50,
            "sh_tp_y0_cents": 100,
            "sh_qa_y0_cents": 50,
            "sh_ta_y0_cents": 100,
        },
        {
            "regime": "qctc",
            "year_of_assessment_start": 2025,
            "years_in_hk_business": 1,
        },
    ]
    for case in cases:
        py = execute_tool(TOOL, case)
        rc, lean = _run_lean(lean_bin, case, extended=True)
        assert rc == 0, (case, lean)
        py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
        assert lean == py_cmp, case


def test_lean_cli_rejects_bad_inputs(lean_bin: Path) -> None:
    bad_cases: list[list[str]] = [
        ["cap112-special-regimes", "qctc"],
        [_fmt_arg(DEFAULTS[k]) for k in LEGACY_FIELD_ORDER]
        + [" 2025-06-01", "", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
        [_fmt_arg(DEFAULTS[k]) for k in LEGACY_FIELD_ORDER]
        + ["2025-02-29", "", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
        [_fmt_arg(DEFAULTS[k]) for k in LEGACY_FIELD_ORDER]
        + ["2025-06-01", "", "0", "1", "101", "100", "50", "100", "0", "0", "0", "0", "0", "0", "0", "0"],
        [_fmt_arg(DEFAULTS[k]) for k in LEGACY_FIELD_ORDER]
        + ["2025-06-01", "+12", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
        [_fmt_arg(DEFAULTS[k]) for k in LEGACY_FIELD_ORDER]
        + ["2025-06-01", "", "0", "1", "70", "100", "100", "100", "0", "0", "0", "0", "0", "0", "0", "0"],
    ]
    for args in bad_cases:
        cmd = args if args[0] == "cap112-special-regimes" else ["cap112-special-regimes", *args]
        proc = subprocess.run(
            [str(lean_bin), *cmd],
            check=False,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode == 1, (cmd, proc.returncode, proc.stdout)
        body = json.loads(proc.stdout)
        assert body.get("ok") is False
        assert isinstance(body.get("error"), str) and body["error"]
