"""Python-vs-Lean 4.36.0 differential parity for Cap. 609 & RHC/RDC Order 22 (#365)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap609_arbitration_o22_costs import (
    ACTION_TYPES,
    ARB_LEAN_THEOREMS,
    COURTS,
    O22_LEAN_THEOREMS,
    OFFERORS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap609_arbitration_o22_costs.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "notes"}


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
    mode = payload["mode"]
    if mode == "arbitration_deadlines":
        hol_list = sorted(load_holidays())
        hol_csv = ",".join(hol_list) if hol_list else "-"
        return [
            "cap609-arb-o22",
            "arbitration_deadlines",
            payload["action_type"],
            payload["event_date"],
            payload.get("filing_date", "-"),
            _b(payload["sch2_opted_in"]) if "sch2_opted_in" in payload else "-",
            payload.get("art33_disposal_date", "-"),
            hol_csv,
        ]
    if mode == "sanctioned_offer_o22":
        return [
            "cap609-arb-o22",
            "sanctioned_offer_o22",
            payload["offeror"],
            payload.get("court", "-"),
            payload["offer_date"],
            str(payload["offer_cents"]),
            str(payload["judgment_cents"]),
            str(payload["days_before_trial"]),
            str(payload["judgment_rate_bps"]) if "judgment_rate_bps" in payload else "-",
            str(payload["days_post_expiry"]) if "days_post_expiry" in payload else "-",
            str(payload["costs_principal_cents"]) if "costs_principal_cents" in payload else "-",
            str(payload["judgment_interest_cents"]) if "judgment_interest_cents" in payload else "-",
        ]
    raise ValueError(f"Unsupported mode: {mode}")


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _strip_python_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_python_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_python_only(x) for x in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    assert _strip_python_only(lean_res) == _strip_python_only(py_res), (
        f"{label}: mismatch\nLean:   {lean_res}\nPython: {py_res}"
    )


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False


def test_theorem_kinds_registered() -> None:
    all_theorems = (*ARB_LEAN_THEOREMS, *O22_LEAN_THEOREMS)
    assert len(all_theorems) == 19
    kernel_examples = {
        "HKRules.Rules.Litigation.ArbitrationO22.cap609_cutoff_order",
        "HKRules.Rules.Litigation.ArbitrationO22.cap609_limit_values_exact",
    }
    for fq in all_theorems:
        expected = KERNEL_CHECKED_EXAMPLE if fq in kernel_examples else GENERAL_PROPERTY
        assert LEAN_THEOREM_KINDS.get(fq) == expected, f"Expected {expected} for {fq}"
    for fq in kernel_examples:
        assert LEAN_THEOREM_KINDS.get(fq) == KERNEL_CHECKED_EXAMPLE


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    for v in vectors:
        _assert_parity(lean_bin, v["input"], v["id"])


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(609022)
    base_arb = date(2024, 6, 1)
    for i in range(25):
        action = rng.choice(ACTION_TYPES)
        ev = base_arb + timedelta(days=rng.randint(0, 1200))
        payload: dict[str, Any] = {
            "mode": "arbitration_deadlines",
            "action_type": action,
            "event_date": ev.isoformat(),
        }
        if rng.random() < 0.8:
            payload["filing_date"] = (ev + timedelta(days=rng.randint(0, 120))).isoformat()
        if action == "set_aside_award" and rng.random() < 0.5:
            payload["art33_disposal_date"] = (ev + timedelta(days=rng.randint(0, 40))).isoformat()
        if rng.random() < 0.5:
            payload["sch2_opted_in"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload, f"arb_fuzz_{i}")

    base_o22 = date(2010, 1, 1)
    for i in range(25):
        offer = rng.randint(0, 10**12)
        judg = offer if rng.random() < 0.25 else rng.randint(0, 10**12)
        payload = {
            "mode": "sanctioned_offer_o22",
            "offeror": rng.choice(OFFERORS),
            "court": rng.choice(COURTS),
            "offer_date": (base_o22 + timedelta(days=rng.randint(0, 6000))).isoformat(),
            "offer_cents": offer,
            "judgment_cents": judg,
            "judgment_interest_cents": 0 if rng.random() < 0.5 else rng.randint(0, 10**10),
            "days_before_trial": rng.randint(0, 120),
            "judgment_rate_bps": rng.randint(0, 2000),
            "days_post_expiry": rng.randint(0, 1000),
            "costs_principal_cents": rng.randint(0, 10**10),
        }
        _assert_parity(lean_bin, payload, f"o22_fuzz_{i}")


def test_lean_cli_strict_rejections(lean_bin: Path) -> None:
    bad_cases = [
        (["cap609-arb-o22", "bad_mode"], "bad_mode"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2026-03-01"], "missing_args"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", " 2026-03-01", "-", "-", "-", "-"], "leading_ws_date"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2026-03-01 ", "-", "-", "-", "-"], "trailing_ws_date"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2011-05-31", "-", "-", "-", "-"], "pre_cutoff"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2026-03-05", "2026-03-04", "-", "-", "-"], "filing_before_event"),
        (["cap609-arb-o22", "arbitration_deadlines", "challenge_arbitrator_court", "2026-03-05", "-", "-", "2026-03-10", "-"], "art33_wrong_action"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2026-03-05", "-", "-", "2026-03-04", "-"], "art33_before_event"),
        (["cap609-arb-o22", "arbitration_deadlines", "set_aside_award", "2026-03-05", "-", "-", "-", "bad-date"], "bad_holiday_csv"),
        (
            ["cap609-arb-o22", "sanctioned_offer_o22", "plaintiff_offer", "-", "2026-01-01", "0100", "100", "30", "-", "-", "-", "-"],
            "leading_zero_offer_cents",
        ),
        (
            ["cap609-arb-o22", "sanctioned_offer_o22", "plaintiff_offer", "-", "2026-01-01", "-0", "100", "30", "-", "-", "-", "-"],
            "negative_zero",
        ),
        (
            ["cap609-arb-o22", "sanctioned_offer_o22", "plaintiff_offer", "-", "2026-01-01", "100", "100", " 30", "-", "-", "-", "-"],
            "whitespace_int",
        ),
        (
            ["cap609-arb-o22", "sanctioned_offer_o22", "plaintiff_offer", "-", "2026-01-01", "100", "100", "30", "-", "-", "-", "01"],
            "leading_zero_interest",
        ),
        (
            ["cap609-arb-o22", "sanctioned_offer_o22", "plaintiff_offer", "-", "2026-01-01", "100", "100", "30", "-", "-", "-", "-", "extra"],
            "trailing_arg",
        ),
    ]
    for args, label in bad_cases:
        _assert_lean_reject(lean_bin, args, label)

    py_bad_cases = [
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": " 2026-03-01"},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": "2026-03-01 "},
        {"mode": "arbitration_deadlines", "action_type": "set_aside_award", "event_date": "2011-05-31"},
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-05",
            "filing_date": "2026-03-04",
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "challenge_arbitrator_court",
            "event_date": "2026-03-05",
            "art33_disposal_date": "2026-03-10",
        },
        {
            "mode": "arbitration_deadlines",
            "action_type": "set_aside_award",
            "event_date": "2026-03-05",
            "art33_disposal_date": "2026-03-04",
        },
        {
            "mode": "sanctioned_offer_o22",
            "offeror": "plaintiff_offer",
            "offer_date": "2026-01-01 ",
            "offer_cents": 100,
            "judgment_cents": 100,
            "days_before_trial": 30,
        },
    ]
    for payload in py_bad_cases:
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
