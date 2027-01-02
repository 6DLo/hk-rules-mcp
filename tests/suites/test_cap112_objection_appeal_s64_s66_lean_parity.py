"""Differential parity tests between Python plugin and Lean 4.36.0 `cap112-objection-appeal` CLI."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holiday_coverage_years, load_holidays
from hk_rules_mcp.rules.cap112_objection_appeal_s64_s66 import (
    ERROR_KINDS,
    S64_LEAN_THEOREMS,
    S66_LEAN_THEOREMS,
    S70A_LEAN_THEOREMS,
    S82B_LEAN_THEOREMS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_objection_appeal_s64_s66.json"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "stale_weight_warning"}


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


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not p.is_file():
            raise FileNotFoundError(f"HK_RULES_BIN does not exist: {p}")
        if not _is_runnable_binary(p):
            raise RuntimeError(f"Refusing non-runnable/ELF HK_RULES_BIN on {sys.platform}: {p}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules", "hk-rules.exe")
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError("HK_RULES_REQUIRE_LEAN=1 but no runnable hk-rules binary found.")
        pytest.skip("No runnable Lean binary built for this platform (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _opt_b(payload: dict[str, Any], key: str) -> str:
    return _b(payload[key]) if key in payload else "-"


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _weather_args(payload: dict[str, Any]) -> list[str]:
    dates = payload.get("severe_weather_dates", [])
    return [str(len(dates)), *dates]


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "s64_objection":
        return [
            "cap112-objection-appeal",
            mode,
            payload["notice_date"],
            payload["filing_date"],
            _b(payload["is_estimated_s59_3"]),
            _b(payload["return_enclosed"]),
            _b(payload["grounds_stated_precisely"]),
            _b(payload["reasonable_cause"]),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            *_weather_args(payload),
        ]
    if mode == "s66_bor_appeal":
        return [
            "cap112-objection-appeal",
            mode,
            payload["determination_date"],
            payload["appeal_date"],
            _b(payload["has_determination_copy"]),
            _b(payload["has_reasons_and_facts"]),
            _b(payload["has_grounds_statement"]),
            _b(payload["served_on_commissioner"]),
            _b(payload["reasonable_cause"]),
            _opt_s(payload, "bor_decision_date"),
            _opt_b(payload, "case_stated_applied_before_2016_04_01"),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            *_weather_args(payload),
        ]
    if mode == "s70a_error_claim":
        return [
            "cap112-objection-appeal",
            mode,
            payload["year_of_assessment"],
            payload["notice_served_date"],
            payload["claim_date"],
            payload["error_kind"],
            _b(payload["matches_prevailing_practice"]),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            *_weather_args(payload),
        ]
    if mode == "s82b_penalty_appeal":
        return [
            "cap112-objection-appeal",
            mode,
            _b(payload["imminent_departure_s82a_4a"]),
            _opt_s(payload, "notice_of_intention_date"),
            _opt_s(payload, "representation_due_date"),
            _opt_b(payload, "has_intention_notice_copy"),
            _b(payload["submitted_representations"]),
            _opt_b(payload, "has_written_reps_copy"),
            payload["additional_tax_notice_date"],
            payload["appeal_date"],
            _b(payload["has_assessment_notice_copy"]),
            _b(payload["has_grounds_statement"]),
            _b(payload["served_on_commissioner"]),
            _b(payload["reasonable_cause"]),
            _opt_s(payload, "bor_decision_date"),
            _opt_b(payload, "case_stated_applied_before_2016_04_01"),
            HOLIDAYS_CSV,
            COVERAGE_YEARS_CSV,
            *_weather_args(payload),
        ]
    raise AssertionError(f"Unknown mode: {mode}")


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    py_res = {k: v for k, v in execute_tool(TOOL, payload).items() if k not in PYTHON_ONLY_KEYS}
    proc = subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )
    assert proc.returncode == 0, f"{label} Lean exited {proc.returncode}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"


def test_cited_theorems_are_all_general_property() -> None:
    for group in (S64_LEAN_THEOREMS, S66_LEAN_THEOREMS, S70A_LEAN_THEOREMS, S82B_LEAN_THEOREMS):
        for thm in group:
            assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, f"{thm} not classified as general_property"


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            _assert_parity(lean_bin, vec["input"], vec["id"])
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_randomized_cross_checks(lean_bin: Path) -> None:
    rng = random.Random(4492)
    base = date(2025, 1, 1)
    for i in range(40):
        mode = i % 4
        d0 = base + timedelta(days=rng.randint(0, 500))
        d1 = d0 + timedelta(days=rng.randint(0, 90))
        if mode == 0:
            p: dict[str, Any] = {
                "mode": "s64_objection",
                "notice_date": d0.isoformat(),
                "filing_date": d1.isoformat(),
                "is_estimated_s59_3": rng.choice([True, False]),
                "return_enclosed": rng.choice([True, False]),
                "grounds_stated_precisely": rng.choice([True, False]),
                "reasonable_cause": rng.choice([True, False]),
            }
        elif mode == 1:
            if i < 16:
                det = date(2015, 10, 1) + timedelta(days=i * 15)
                app = det + timedelta(days=rng.randint(5, 45))
            else:
                det, app = d0, d1
            p = {
                "mode": "s66_bor_appeal",
                "determination_date": det.isoformat(),
                "appeal_date": app.isoformat(),
                "has_determination_copy": rng.choice([True, False]),
                "has_reasons_and_facts": rng.choice([True, False]),
                "has_grounds_statement": rng.choice([True, False]),
                "served_on_commissioner": rng.choice([True, False]),
                "reasonable_cause": rng.choice([True, False]),
            }
            if rng.choice([True, False]):
                dec = app + timedelta(days=rng.randint(0, 120))
                p["bor_decision_date"] = dec.isoformat()
                if dec.isoformat() < "2016-04-01" and rng.choice([True, False]):
                    p["case_stated_applied_before_2016_04_01"] = rng.choice([True, False])
        elif mode == 2:
            sy = rng.randint(2018, 2023)
            served = date(sy, 4, 1) + timedelta(days=rng.randint(0, 2200))
            claim = served + timedelta(days=rng.randint(0, 500))
            p = {
                "mode": "s70a_error_claim",
                "year_of_assessment": f"{sy}/{(sy + 1) % 100:02d}",
                "notice_served_date": served.isoformat(),
                "claim_date": claim.isoformat(),
                "error_kind": rng.choice(ERROR_KINDS),
                "matches_prevailing_practice": rng.choice([True, False]),
            }
        else:
            imm = rng.choice([True, False])
            sub_reps = rng.choice([True, False])
            noi = d0
            at = noi + timedelta(days=rng.randint(25, 60))
            app = at + timedelta(days=rng.randint(0, 45))
            p = {
                "mode": "s82b_penalty_appeal",
                "imminent_departure_s82a_4a": imm,
                "submitted_representations": sub_reps,
                "additional_tax_notice_date": at.isoformat(),
                "appeal_date": app.isoformat(),
                "has_assessment_notice_copy": rng.choice([True, False]),
                "has_grounds_statement": rng.choice([True, False]),
                "served_on_commissioner": rng.choice([True, False]),
                "reasonable_cause": rng.choice([True, False]),
            }
            if not imm:
                p["notice_of_intention_date"] = noi.isoformat()
                p["representation_due_date"] = (noi + timedelta(days=rng.randint(18, 28))).isoformat()
                p["has_intention_notice_copy"] = rng.choice([True, False])
            if sub_reps:
                p["has_written_reps_copy"] = rng.choice([True, False])
        _assert_parity(lean_bin, p, f"rand_{i}")


def test_lean_cli_rejects_bad_inputs(lean_bin: Path) -> None:
    bad_argvs = [
        ["cap112-objection-appeal", "s71_surcharge"],
        ["cap112-objection-appeal", "s64_objection", " 2026-03-04 ", "2026-04-08", "false", "false", "true", "false", "-", "-", "0"],
        ["cap112-objection-appeal", "s70a_error_claim", "2019/20", "2019-03-31", "2022-01-01", "arithmetical_error", "false", "-", "-", "0"],
        ["cap112-objection-appeal", "s66_bor_appeal", "2016-03-01", "2016-03-20", "true", "true", "true", "true", "false", "-", "true", "-", "-", "0"],
    ]
    for argv in bad_argvs:
        proc = subprocess.run([str(lean_bin), *argv], capture_output=True, text=True, timeout=15, check=False)
        assert proc.returncode == 1, f"Expected exit 1 for {argv}, got {proc.returncode}: {proc.stdout}"
        err = json.loads(proc.stdout)
        assert err["ok"] is False and isinstance(err["error"], str) and err["error"]
