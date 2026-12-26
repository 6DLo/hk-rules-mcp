"""Differential parity tests between Python hk_cap622_charges_nonhk_eval and Lean CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holidays

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_nonhk_charges_deadlines.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "mode",
    "form",
    "statutory_section",
    "anchor_date",
    "filing_date",
    "raw_deadline_date",
    "deadline_date",
    "rollover_days",
    "raw_due_is_non_holiday_saturday",
    "month3_cutoff_date",
    "month6_cutoff_date",
    "month9_cutoff_date",
    "days_from_anchor",
    "days_late",
    "is_on_time",
    "delay_band_index",
    "fee_band",
    "fee_cents",
    "void_against_liquidator_and_creditors",
    "debt_immediately_payable_lender_option",
    "court_extension_required_s346",
    "registrar_waiver_permitted",
    "max_fine_cents",
    "daily_default_fine_cents",
    "lean_theorems",
)


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand_name = "hk-rules.exe" if sys.platform == "win32" else "hk-rules"
    cand = REPO_ROOT / ".lake" / "build" / "bin" / cand_name
    if cand.is_file():
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    return binary


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    mode = str(inp["mode"])
    if mode == "charge_registration_nm1":
        anchor = str(inp["creation_date"])
    elif mode == "nonhk_initial_registration_nn1":
        anchor = str(inp["place_of_business_established_date"])
    elif mode == "nonhk_annual_return_nn3":
        anchor = str(inp["anniversary_date"])
    else:
        anchor = str(inp["change_date"])
    channel = str(inp["delivery_channel"]) if "delivery_channel" in inp else "-"
    change_form = str(inp["change_form"]) if "change_form" in inp else "-"
    holidays_csv = ",".join(sorted(load_holidays().keys())) or "-"
    weather = inp.get("severe_weather_dates") or []
    weather_csv = ",".join(str(x) for x in weather) if weather else "-"
    return [
        "cap622-charges-nonhk",
        mode,
        anchor,
        str(inp["filing_date"]),
        channel,
        change_form,
        holidays_csv,
        weather_csv,
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py = execute_tool("hk_cap622_charges_nonhk_eval", inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, f"Lean failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    ln = json.loads(proc.stdout)
    for field in PARITY_FIELDS:
        if field == "verification_tier" and not py.get("holiday_coverage_complete", True):
            assert py["verification_tier"] == "tier1_official_vectors"
            assert ln["verification_tier"] == "tier3_lean4_proved"
            continue
        assert ln[field] == py[field], f"Mismatch on {field!r} for {inp!r}: lean={ln[field]!r} vs py={py[field]!r}"
    if py.get("holiday_coverage_complete", True):
        assert ln.get("stale_weight_warning") == py.get("stale_weight_warning")
    else:
        py_warn = py.get("stale_weight_warning") or ""
        assert "outside pinned 1823 Gazette public-holiday coverage" in py_warn
        if ln.get("stale_weight_warning"):
            assert py_warn.startswith(ln["stale_weight_warning"])


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_edge_cases_and_rollover(lean_bin: Path) -> None:
    cases = [
        {
            "mode": "charge_registration_nm1",
            "creation_date": "2024-01-31",
            "filing_date": "2024-03-01",
        },
        {
            "mode": "nonhk_initial_registration_nn1",
            "place_of_business_established_date": "2026-03-31",
            "filing_date": "2026-04-30",
        },
        {
            "mode": "nonhk_initial_registration_nn1",
            "place_of_business_established_date": "2026-05-10",
            "filing_date": "2026-06-11",
            "severe_weather_dates": ["2026-06-10"],
        },
        {
            "mode": "nonhk_annual_return_nn3",
            "anniversary_date": "2026-01-31",
            "filing_date": "2026-05-01",
        },
        {
            "mode": "nonhk_change_notice",
            "change_date": "2026-05-10",
            "filing_date": "2026-06-10",
            "change_form": "NN7",
        },
        {
            "mode": "nonhk_change_notice",
            "change_date": "2026-05-10",
            "filing_date": "2026-06-11",
            "change_form": "NN8",
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_python_and_lean_reject_padded_iso_dates_identically(lean_bin: Path) -> None:
    padded_cases = [
        (" 2026-01-01", "2026-01-10"),
        ("2026-01-01 ", "2026-01-10"),
        ("2026-01-01", " 2026-01-10"),
        ("2026-01-01", "2026-01-10 "),
    ]
    for anchor, filing in padded_cases:
        with pytest.raises(ValueError):
            execute_tool(
                "hk_cap622_charges_nonhk_eval",
                {
                    "mode": "charge_registration_nm1",
                    "creation_date": anchor,
                    "filing_date": filing,
                },
            )
        proc = subprocess.run(
            [str(lean_bin), "cap622-charges-nonhk", "charge_registration_nm1", anchor, filing, "-", "-", "-", "-"],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode != 0


@pytest.mark.parametrize(
    "bad_args",
    [
        ["cap622-charges-nonhk", " charge_registration_nm1", "2026-01-01", "2026-01-10", "-", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-1-01", "2026-01-10", "-", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-02-30", "2026-03-01", "-", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2014-03-02", "2014-03-10", "-", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-03-10", "2026-03-09", "-", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-01-01", "2026-01-10", "electronic", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-01-01", "2026-01-10", "-", "NN6", "-", "-"],
        ["cap622-charges-nonhk", "nonhk_initial_registration_nn1", "2026-01-01", "2026-01-10", "-0", "-", "-", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-01-01", "2026-01-10", "-", "-", " 2026-05-01", "-"],
        ["cap622-charges-nonhk", "charge_registration_nm1", "2026-01-01", "2026-01-10", "-", "-", "-", "2026-02-30"],
    ],
)
def test_lean_cli_strict_rejection(lean_bin: Path, bad_args: list[str]) -> None:
    proc = subprocess.run(
        [str(lean_bin), *bad_args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode != 0, f"Expected non-zero exit for {bad_args!r}, got stdout={proc.stdout!r}"
