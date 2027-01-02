"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap112-double-tax-credit`."""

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
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_double_tax_credit_s50.json"
TOOL = "hk_cap112_double_tax_credit_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
    "s50_5_gross_down_note",
    "s50aaad_note",
    "s82a_7_note",
}


def _is_elf(path: Path) -> bool:
    with path.open("rb") as fh:
        return fh.read(4) == b"\x7fELF"


def _find_lean_binary() -> Path | None:
    env_bin = os.environ.get("HK_RULES_BIN")
    if env_bin:
        candidate = Path(env_bin)
        if not candidate.is_file():
            return None
        if sys.platform == "win32" and _is_elf(candidate):
            if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
                raise RuntimeError(f"HK_RULES_BIN points to an ELF binary on Windows: {candidate}")
            return None
        return candidate
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if candidate.is_file():
            if sys.platform == "win32" and _is_elf(candidate):
                continue
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but usable hk-rules binary was not found")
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
    if mode == "credit_cap_and_deduction":
        return [
            "cap112-double-tax-credit",
            mode,
            _s(payload.get("arrangement_type")),
            _s(payload.get("income_class")),
            _s(payload.get("ya_start_year")),
            _s(payload.get("income_date")),
            _s(payload.get("fiscal_year_start_date"), ""),
            _b(payload.get("is_hk_resident"), default=True),
            _s(payload.get("foreign_tax_paid_cents")),
            _s(payload.get("underlying_foreign_tax_cents"), "0"),
            _s(payload.get("dividend_equity_holding_bps"), "0"),
            _s(payload.get("cdta_underlying_min_holding_bps"), ""),
            _s(payload.get("minimized_foreign_tax_cents"), ""),
            _s(payload.get("hk_tax_attributable_cents")),
            _s(payload.get("foreign_top_up_tax_kind"), "none"),
            _s(payload.get("foreign_top_up_tax_cents"), "0"),
            _b(payload.get("is_pe_income"), default=False),
            _s(payload.get("gross_foreign_income_cents"), ""),
            _s(payload.get("hk_effective_rate_bps"), ""),
        ]
    if mode == "claim_window_s50_9":
        return [
            "cap112-double-tax-credit",
            mode,
            _s(payload.get("arrangement_type"), "cdta_s50"),
            _s(payload.get("ya_start_year")),
            _s(payload.get("hk_assessment_notice_date"), ""),
            _s(payload.get("claim_date")),
            HOLIDAYS_CSV,
            weather_csv,
        ]
    return [
        "cap112-double-tax-credit",
        mode,
        _s(payload.get("adjustment_direction")),
        _s(payload.get("ya_start_year")),
        _s(payload.get("adjustment_date")),
        _s(payload.get("action_date")),
        _s(payload.get("excess_relief_cents"), "0"),
        _b(payload.get("has_reasonable_excuse"), default=False),
        _b(payload.get("prosecuted"), default=False),
        HOLIDAYS_CSV,
        weather_csv,
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _strip_py_only(py_res: dict[str, Any]) -> dict[str, Any]:
    out = dict(py_res)
    for k in PYTHON_ONLY_KEYS:
        out.pop(k, None)
    return out


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = _strip_py_only(execute_tool(TOOL, vec["input"]))
            proc = _run_lean(binary, _to_cli_args(vec["input"]))
            assert proc.returncode == 0, f"{vec['id']} failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            if py_res.get("holiday_coverage_complete") is False or (
                vec["input"]["mode"] != "credit_cap_and_deduction"
                and execute_tool(TOOL, vec["input"]).get("holiday_coverage_complete") is False
            ):
                # Python steps down verification_tier & clears lean_theorems outside pinned holiday years
                py_res["verification_tier"] = lean_res["verification_tier"]
                py_res["lean_theorems"] = lean_res["lean_theorems"]
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "interest",
            "income_date": "2025-07-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 0,
            "foreign_top_up_tax_kind": "foreign_qdmtt_investee_dividend",
            "foreign_top_up_tax_cents": 150000,
            "hk_tax_attributable_cents": 500000,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "interest",
            "income_date": "2024-09-01",
            "foreign_tax_paid_cents": 120000,
            "gross_foreign_income_cents": 100000,
            "hk_effective_rate_bps": 1650,
            "hk_tax_attributable_cents": 16500,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "business_profits",
            "income_date": "2025-02-01",
            "fiscal_year_start_date": "2024-04-01",
            "foreign_tax_paid_cents": 100000,
            "foreign_top_up_tax_kind": "foreign_qdmtt_pe",
            "foreign_top_up_tax_cents": 200000,
            "hk_tax_attributable_cents": 500000,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "dividend",
            "income_date": "2025-07-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 100000,
            "underlying_foreign_tax_cents": 200000,
            "dividend_equity_holding_bps": 1000,
            "foreign_top_up_tax_kind": "foreign_qdmtt_investee_dividend",
            "foreign_top_up_tax_cents": 50000,
            "hk_tax_attributable_cents": 165000,
            "gross_foreign_income_cents": 1000000,
            "hk_effective_rate_bps": 1650,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "non_cdta_fsie_s50aaa",
            "income_class": "dividend",
            "income_date": "2024-06-01",
            "foreign_tax_paid_cents": 100000,
            "underlying_foreign_tax_cents": 500000,
            "dividend_equity_holding_bps": 999,
            "hk_tax_attributable_cents": 1000000,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "interest",
            "income_date": "2025-06-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 0,
            "foreign_top_up_tax_kind": "foreign_dmtt_non_qualified",
            "foreign_top_up_tax_cents": 100000,
            "hk_tax_attributable_cents": 200000,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "non_cdta_general",
            "income_class": "interest",
            "income_date": "2024-06-01",
            "foreign_tax_paid_cents": 100000,
            "hk_tax_attributable_cents": 200000,
        },
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "employment_services",
            "income_date": "2025-06-01",
            "is_pe_income": True,
            "foreign_tax_paid_cents": 100000,
            "foreign_top_up_tax_kind": "foreign_qdmtt_pe",
            "foreign_top_up_tax_cents": 50000,
            "hk_tax_attributable_cents": 200000,
        },
        {
            "mode": "claim_window_s50_9",
            "ya_start_year": 2019,
            "arrangement_type": "cdta_s50",
            "hk_assessment_notice_date": "2025-10-15",
            "claim_date": "2026-04-15",
        },
        {
            "mode": "foreign_tax_adjustment_s50_10_s50aa_5",
            "ya_start_year": 2023,
            "adjustment_direction": "credit_insufficient_foreign_tax_increased",
            "adjustment_date": "2024-02-29",
            "action_date": "2026-03-02",
            "excess_relief_cents": 0,
            "has_reasonable_excuse": False,
            "prosecuted": False,
            "severe_weather_dates": ["2026-02-28"],
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, case in enumerate(cases):
            raw_py = execute_tool(TOOL, case)
            py_res = _strip_py_only(raw_py)
            proc = _run_lean(binary, _to_cli_args(case))
            assert proc.returncode == 0, f"case {idx} failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            if raw_py.get("holiday_coverage_complete") is False:
                py_res["verification_tier"] = lean_res["verification_tier"]
                py_res["lean_theorems"] = lean_res["lean_theorems"]
            assert lean_res == py_res, f"case {idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs_with_json_error() -> None:
    binary = _require_binary()
    bad_arg_lists = [
        ["cap112-double-tax-credit"],
        ["cap112-double-tax-credit", "bogus_mode"],
        ["cap112-double-tax-credit", "claim_window_s50_9", "cdta_s50", "2024", "", " 2026-01-01", HOLIDAYS_CSV, ""],
        ["cap112-double-tax-credit", "claim_window_s50_9", "cdta_s50", "2024", "", "2026-01-01 ", HOLIDAYS_CSV, ""],
        ["cap112-double-tax-credit", "claim_window_s50_9", "cdta_s50", "2024", "", "2025-02-29", HOLIDAYS_CSV, ""],
        ["cap112-double-tax-credit", "claim_window_s50_9", "non_cdta_general", "2024", "", "2026-01-01", HOLIDAYS_CSV, ""],
        ["cap112-double-tax-credit", "claim_window_s50_9", "non_cdta_fsie_s50aaa", "2021", "", "2022-01-01", HOLIDAYS_CSV, ""],
        ["cap112-double-tax-credit", "claim_window_s50_9", "cdta_s50", "2024", "", "2024-03-31", HOLIDAYS_CSV, ""],
        [
            "cap112-double-tax-credit",
            "credit_cap_and_deduction",
            "cdta_s50",
            "interest",
            "2024",
            "2025-04-01",
            "",
            "true",
            "100",
            "0",
            "0",
            "",
            "",
            "200",
            "none",
            "0",
            "false",
            "",
            "",
        ],
        [
            "cap112-double-tax-credit",
            "credit_cap_and_deduction",
            "cdta_s50",
            "interest",
            "2024",
            "2024-06-01",
            "",
            "true",
            "100",
            "0",
            "0",
            "",
            "",
            "200",
            "none",
            "50",
            "false",
            "",
            "",
        ],
        [
            "cap112-double-tax-credit",
            "credit_cap_and_deduction",
            "cdta_s50",
            "interest",
            "2024",
            "2024-06-01",
            "",
            "true",
            "100",
            "0",
            "0",
            "",
            "",
            "1000",
            "none",
            "0",
            "false",
            "1000",
            "10000",
        ],
        [
            "cap112-double-tax-credit",
            "credit_cap_and_deduction",
            "cdta_s50",
            "interest",
            "2024",
            "2024-06-01",
            "",
            "true",
            "25000",
            "0",
            "0",
            "",
            "",
            "20000",
            "none",
            "0",
            "false",
            "100000",
            "1650",
        ],
        [
            "cap112-double-tax-credit",
            "claim_window_s50_9",
            "cdta_s50",
            "2024",
            "2024-03-31",
            "2026-01-01",
            HOLIDAYS_CSV,
            "",
        ],
        [
            "cap112-double-tax-credit",
            "foreign_tax_adjustment_s50_10_s50aa_5",
            "credit_excessive_foreign_tax_reduced",
            "2024",
            "2025-02-01",
            "2025-01-31",
            "0",
            "false",
            "false",
            HOLIDAYS_CSV,
            "",
        ],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(binary, args)
        assert proc.returncode == 1, f"Expected exit 1 for {args!r}, got {proc.returncode}: {proc.stdout}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False
        assert isinstance(parsed["error"], str) and parsed["error"]
