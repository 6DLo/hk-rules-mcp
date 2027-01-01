"""Python-vs-Lean 4.36.0 differential parity for Cap. 480/487/527/602 EOC discrimination claims (#418)."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap480_cap487_eoc_discrimination_claims import (
    CLAIM_BASES,
    EXEMPTIONS,
    LEAN_THEOREMS,
    ORDINANCES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_eoc_discrimination_claims_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base if base.is_file() else base.with_suffix(".exe")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap480-eoc", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["ordinance"],
        args["claim_basis"],
        args["assessment_date"],
        args["act_date"],
        args.get("act_end_date", "-"),
        str(args["employee_count"]),
        args.get("exemption_claimed", "none"),
        _b(args["eoc_complaint_filed"]),
        args.get("eoc_complaint_date", "-"),
        _b(args.get("eoc_disposed", False)),
        args.get("eoc_disposal_date", "-"),
        _b(args["court_proceedings_filed"]),
        args.get("court_filing_date", "-"),
        _b(args["acted_in_course_of_employment"]),
        _b(args["has_written_policy"]),
        _b(args["has_staff_training"]),
        _b(args["has_grievance_mechanism"]),
        _b(args["took_prompt_remedial_action"]),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args
    assert py["lean_theorems"] == list(LEAN_THEOREMS)


def test_eoc_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap480_cap487_eoc_discrimination_claims.json").read_text(
            encoding="utf-8"
        )
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_eoc_strict_cli_rejections(lean_bin: Path) -> None:
    base = [
        "sdo_cap480",
        "direct_discrimination",
        "2026-01-15",
        "2025-06-15",
        "-",
        "10",
        "none",
        "false",
        "-",
        "false",
        "-",
        "false",
        "-",
        "true",
        "true",
        "true",
        "true",
        "true",
    ]
    bad_mutations = [
        (5, "05"),  # leading zero rejected
        (5, "00"),  # double-zero rejected
        (5, "10000001"),  # above MAX_EMPLOYEES rejected
        (5, "-1"),
        (2, "2026-01-15 "),  # trailing whitespace rejected
        (3, " 2025-06-15"),  # leading whitespace rejected
        (3, "2025-02-29"),  # invalid leap day rejected
        (3, "2025-6-15"),  # non-padded date rejected
        (3, "2026-01-16"),  # act after assessment
    ]
    for idx, val in bad_mutations:
        mut = list(base)
        mut[idx] = val
        code, payload = _run_lean(lean_bin, mut)
        assert code == 1 and payload["ok"] is False, (idx, val, payload)

    # eoc_complaint_date > court_filing_date rejected
    post_filing_complaint = list(base)
    post_filing_complaint[7] = "true"
    post_filing_complaint[8] = "2025-09-01"
    post_filing_complaint[11] = "true"
    post_filing_complaint[12] = "2025-08-01"
    code, payload = _run_lean(lean_bin, post_filing_complaint)
    assert code == 1 and payload["ok"] is False, payload

    # Wrong arg count rejected
    proc = subprocess.run(
        [str(lean_bin), "cap480-eoc", "sdo_cap480"],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 1


def _rand_valid_date(rng: random.Random, lo: dt.date, hi: dt.date) -> dt.date:
    span = (hi - lo).days
    return lo + dt.timedelta(days=rng.randint(0, span))


def test_eoc_fuzz_parity(lean_bin: Path) -> None:
    rng = random.Random(418)
    cases: list[dict[str, Any]] = []
    for _ in range(60):
        year = rng.choice([1996, 1997, 2008, 2009, 2011, 2012, 2019, 2020, 2021, 2023, 2024, 2025])
        month = rng.choice([1, 2, 6, 7, 10, 11, 12])
        day = rng.choice([1, 10, 19, 28, 29, 30, 31])
        while True:
            try:
                act_dt = dt.date(year, month, day)
                break
            except ValueError:
                day -= 1
        assess_dt = min(dt.date(2100, 12, 31), act_dt + dt.timedelta(days=rng.randint(0, 1400)))
        continuing = rng.choice([True, False])
        act_end_dt = _rand_valid_date(rng, act_dt, assess_dt) if continuing else act_dt
        eoc_filed = rng.choice([True, False])
        eoc_disp = eoc_filed and rng.choice([True, False])
        court_filed = rng.choice([True, False])
        c: dict[str, Any] = {
            "ordinance": rng.choice(ORDINANCES),
            "claim_basis": rng.choice(CLAIM_BASES),
            "assessment_date": assess_dt.isoformat(),
            "act_date": act_dt.isoformat(),
            "employee_count": rng.choice([0, 4, 5, 6, 50, 1000]),
            "exemption_claimed": rng.choice(EXEMPTIONS),
            "eoc_complaint_filed": eoc_filed,
            "eoc_disposed": eoc_disp,
            "court_proceedings_filed": court_filed,
            "acted_in_course_of_employment": rng.choice([True, False]),
            "has_written_policy": rng.choice([True, False]),
            "has_staff_training": rng.choice([True, False]),
            "has_grievance_mechanism": rng.choice([True, False]),
            "took_prompt_remedial_action": rng.choice([True, False]),
        }
        if continuing:
            c["act_end_date"] = act_end_dt.isoformat()
        if eoc_filed:
            eoc_dt = _rand_valid_date(rng, act_end_dt, assess_dt)
            c["eoc_complaint_date"] = eoc_dt.isoformat()
            if eoc_disp:
                disp_dt = _rand_valid_date(rng, eoc_dt, assess_dt)
                c["eoc_disposal_date"] = disp_dt.isoformat()
            if court_filed:
                court_dt = _rand_valid_date(rng, eoc_dt, assess_dt)
                c["court_filing_date"] = court_dt.isoformat()
        elif court_filed:
            court_dt = _rand_valid_date(rng, act_end_dt, assess_dt)
            c["court_filing_date"] = court_dt.isoformat()
        cases.append(c)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))
