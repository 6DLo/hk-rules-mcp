"""Python-vs-Lean 4.36.0 differential parity for HKEX MB LR Ch. 13 & App. C3 blackout periods (#428)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import (
    GENERAL_PROPERTY,
    KERNEL_CHECKED_EXAMPLE,
    LEAN_THEOREM_KINDS,
)
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.hkex_ch13_results_blackout_deadlines import (
    BLACKOUT_WINDOW_THEOREMS,
    CYCLE_KINDS,
    FILING_KINDS,
    ISSUER_DOMICILES,
    REPORTING_DEADLINE_THEOREMS,
    RESULT_KINDS,
    RESULTS_CALENDAR_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_hkex_ch13_results_blackout_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "hkex_ch13_results_blackout_deadlines.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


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


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "reporting_deadline":
        return [
            "hkex-ch13-results-blackout",
            "reporting_deadline",
            payload["filing_kind"],
            payload["issuer_domicile"],
            payload["period_end_date"],
            payload["action_date"],
        ]
    if mode == "blackout_window":
        return [
            "hkex-ch13-results-blackout",
            "blackout_window",
            payload["result_kind"],
            payload["period_end_date"],
            payload["publication_date"],
            payload["dealing_date"],
        ]
    return [
        "hkex-ch13-results-blackout",
        "results_calendar",
        payload["cycle_kind"],
        payload["issuer_domicile"],
        payload["period_end_date"],
    ]


def _run_lean(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        check=False,
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    return json.loads(proc.stdout)


def _strip_py_only(doc: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in doc.items() if k not in PYTHON_ONLY_KEYS}


def test_theorem_kinds_classified() -> None:
    examples = {
        "HKRules.Rules.HKEX.Ch13ResultsBlackout.ch13_statutory_constants_verified",
        "HKRules.Rules.HKEX.Ch13ResultsBlackout.reportingDeadlineMonths_report_gt_results",
        "HKRules.Rules.HKEX.Ch13ResultsBlackout.blackoutWindowDays_annual_eq_double_interim",
    }
    all_thms = set(REPORTING_DEADLINE_THEOREMS) | set(BLACKOUT_WINDOW_THEOREMS) | set(RESULTS_CALENDAR_THEOREMS)
    for thm in all_thms:
        assert thm in LEAN_THEOREM_KINDS, f"Unclassified Lean theorem: {thm}"
        expected = KERNEL_CHECKED_EXAMPLE if thm in examples else GENERAL_PROPERTY
        assert LEAN_THEOREM_KINDS[thm] == expected, f"{thm}: expected {expected}, got {LEAN_THEOREM_KINDS[thm]}"


def test_vectors_exact_python_lean_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    for v in vectors:
        py_res = _strip_py_only(execute_tool(v["tool"], v["input"]))
        lean_res = _run_lean(lean_bin, v["input"])
        assert py_res == lean_res, f"Mismatch on vector {v['id']}:\nPY={py_res}\nLEAN={lean_res}"


def test_random_fuzz_python_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(428)
    for _ in range(40):
        mode = rng.choice(["reporting_deadline", "blackout_window", "results_calendar"])
        base = date(2020 + rng.randint(0, 12), rng.randint(1, 12), rng.randint(1, 28))
        if rng.random() < 0.5:
            # Force month-end dates to stress EOM calendar rule
            next_m = date(base.year + (1 if base.month == 12 else 0), 1 if base.month == 12 else base.month + 1, 1)
            base = next_m - timedelta(days=1)

        if mode == "reporting_deadline":
            act = base + timedelta(days=rng.randint(0, 160))
            payload = {
                "mode": "reporting_deadline",
                "filing_kind": rng.choice(FILING_KINDS),
                "issuer_domicile": rng.choice(ISSUER_DOMICILES),
                "period_end_date": base.isoformat(),
                "action_date": act.isoformat(),
            }
        elif mode == "blackout_window":
            pub = base + timedelta(days=rng.randint(0, 120))
            deal = base + timedelta(days=rng.randint(-15, 135))
            payload = {
                "mode": "blackout_window",
                "result_kind": rng.choice(RESULT_KINDS),
                "period_end_date": base.isoformat(),
                "publication_date": pub.isoformat(),
                "dealing_date": deal.isoformat(),
            }
        else:
            payload = {
                "mode": "results_calendar",
                "cycle_kind": rng.choice(CYCLE_KINDS),
                "issuer_domicile": rng.choice(ISSUER_DOMICILES),
                "period_end_date": base.isoformat(),
            }

        py_res = _strip_py_only(execute_tool(TOOL, payload))
        lean_res = _run_lean(lean_bin, payload)
        assert py_res == lean_res, f"Fuzz mismatch for {payload}:\nPY={py_res}\nLEAN={lean_res}"


def test_lean_cli_rejects_bad_dates_and_whitespace(lean_bin: Path) -> None:
    bad_args = [
        ["hkex-ch13-results-blackout", "reporting_deadline", "annual_results", "hong_kong", " 2026-12-31", "2027-03-31"],
        ["hkex-ch13-results-blackout", "reporting_deadline", "annual_results", "hong_kong", "2026-12-31 ", "2027-03-31"],
        ["hkex-ch13-results-blackout", "blackout_window", "annual", "2026-12-31", "2026-12-30", "2026-12-30"],
        ["hkex-ch13-results-blackout", "results_calendar", "annual", "hong_kong", "2027-02-29"],
    ]
    for argv in bad_args:
        proc = subprocess.run([str(lean_bin), *argv], check=False, capture_output=True, text=True, timeout=15)
        assert proc.returncode != 0, f"Expected non-zero exit for {argv}, got {proc.stdout}"
