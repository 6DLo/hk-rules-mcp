"""Python-vs-Lean 4.36.0 differential parity for Cap. 615 Part 5B SFC VATP (#379)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap615_vatp_licensing_custody import (
    INVESTOR_CLASSES,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_COUNT,
    MAX_DAYS,
    MAX_MONTHS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap615_vatp_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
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
        base = REPO_ROOT / ".lake" / "build" / "bin"
        exe = base / "hk-rules.exe"
        plain = base / "hk-rules"
        binary = exe if exe.is_file() else plain
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap615-vatp", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["assessment_date"],
        _b(args["carries_on_va_service_in_hk"]),
        _b(args.get("actively_markets_to_hk", False)),
        _b(args.get("is_sfc_licensed_vatp", False)),
        _b(args.get("is_pre_existing_transitional_applicant", False)),
        _b(args.get("applied_by_2024_02_29_sch3g_pending", False)),
        str(args.get("paid_up_share_capital_cents", 0)),
        str(args.get("liquid_capital_cents", 0)),
        str(args.get("variable_required_liquid_capital_cents", 0)),
        str(args.get("monthly_operating_expenses_cents", 0)),
        str(args.get("hk_liquid_assets_ex_va_cents", 0)),
        str(args.get("cold_storage_client_va_cents", 0)),
        str(args.get("hot_storage_client_va_cents", 0)),
        str(args.get("compensation_coverage_cents", 0)),
        args.get("token_investor_class", "retail"),
        _b(args.get("token_is_security", False)),
        str(args.get("token_track_record_months", 0)),
        str(args.get("token_acceptable_indices_count", 0)),
        str(args.get("token_independent_index_providers_count", 0)),
        _b(args.get("unauthorized_advertising", False)),
        str(args.get("continuing_offence_days", 0)),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_cap615_vatp_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap615_vatp_licensing_custody.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap615_vatp_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "assessment_date": "1900-01-01",
            "carries_on_va_service_in_hk": True,
            "actively_markets_to_hk": True,
            "unauthorized_advertising": True,
            "continuing_offence_days": MAX_DAYS,
        },
        {
            "assessment_date": "2023-05-31",
            "carries_on_va_service_in_hk": True,
            "is_pre_existing_transitional_applicant": True,
        },
        {
            "assessment_date": "2023-06-01",
            "carries_on_va_service_in_hk": True,
            "is_pre_existing_transitional_applicant": True,
        },
        {
            "assessment_date": "2024-05-31",
            "carries_on_va_service_in_hk": True,
            "is_pre_existing_transitional_applicant": True,
        },
        {
            "assessment_date": "2024-06-01",
            "carries_on_va_service_in_hk": True,
            "is_pre_existing_transitional_applicant": True,
        },
        {
            "assessment_date": "2027-03-31",
            "carries_on_va_service_in_hk": True,
            "is_sfc_licensed_vatp": True,
            "paid_up_share_capital_cents": 500_000_000,
            "liquid_capital_cents": 300_000_000,
        },
        {
            "assessment_date": "2027-04-01",
            "carries_on_va_service_in_hk": True,
            "is_sfc_licensed_vatp": True,
            "paid_up_share_capital_cents": 500_000_000,
            "liquid_capital_cents": 300_000_000,
        },
        {
            "assessment_date": "2100-12-31",
            "carries_on_va_service_in_hk": True,
            "is_sfc_licensed_vatp": True,
            "paid_up_share_capital_cents": MAX_AMOUNT_CENTS,
            "liquid_capital_cents": MAX_AMOUNT_CENTS,
            "variable_required_liquid_capital_cents": MAX_AMOUNT_CENTS,
            "monthly_operating_expenses_cents": MAX_AMOUNT_CENTS,
            "hk_liquid_assets_ex_va_cents": MAX_AMOUNT_CENTS,
            "cold_storage_client_va_cents": MAX_AMOUNT_CENTS,
            "hot_storage_client_va_cents": MAX_AMOUNT_CENTS,
            "compensation_coverage_cents": MAX_AMOUNT_CENTS,
            "token_track_record_months": MAX_MONTHS,
            "token_acceptable_indices_count": MAX_COUNT,
            "token_independent_index_providers_count": MAX_COUNT,
            "continuing_offence_days": MAX_DAYS,
        },
    ]

    rng = random.Random(615_5_2026)
    dates = [
        "2023-05-31",
        "2023-06-01",
        "2024-05-31",
        "2024-06-01",
        "2025-11-02",
        "2025-11-03",
        "2026-12-26",
        "2027-03-31",
        "2027-04-01",
    ]
    for _ in range(40):
        indices = rng.choice([0, 1, 2, 3, rng.randint(0, MAX_COUNT)])
        providers = rng.randint(0, indices)
        cases.append(
            {
                "assessment_date": rng.choice(dates),
                "carries_on_va_service_in_hk": rng.choice([True, False]),
                "actively_markets_to_hk": rng.choice([True, False]),
                "is_sfc_licensed_vatp": rng.choice([True, False]),
                "is_pre_existing_transitional_applicant": rng.choice([True, False]),
                "applied_by_2024_02_29_sch3g_pending": rng.choice([True, False]),
                "paid_up_share_capital_cents": rng.choice([0, 499_999_999, 500_000_000, rng.randint(0, 10**9)]),
                "liquid_capital_cents": rng.choice([0, 299_999_999, 300_000_000, rng.randint(0, 10**9)]),
                "variable_required_liquid_capital_cents": rng.choice([0, 300_000_000, rng.randint(0, 10**9)]),
                "monthly_operating_expenses_cents": rng.choice([0, 1, rng.randint(0, 10**8)]),
                "hk_liquid_assets_ex_va_cents": rng.choice([0, 12, rng.randint(0, 10**9)]),
                "cold_storage_client_va_cents": rng.choice([0, 1, 97, 98, rng.randint(0, 10**9)]),
                "hot_storage_client_va_cents": rng.choice([0, 1, 2, 3, rng.randint(0, 10**8)]),
                "compensation_coverage_cents": rng.choice([0, 1, 50, 51, rng.randint(0, 10**9)]),
                "token_investor_class": rng.choice(list(INVESTOR_CLASSES)),
                "token_is_security": rng.choice([True, False]),
                "token_track_record_months": rng.choice([0, 11, 12, 13, rng.randint(0, MAX_MONTHS)]),
                "token_acceptable_indices_count": indices,
                "token_independent_index_providers_count": providers,
                "unauthorized_advertising": rng.choice([True, False]),
                "continuing_offence_days": rng.choice([0, 1, 7, rng.randint(0, MAX_DAYS)]),
            }
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap615_vatp_lean_rejects_bad_dates(lean_bin: Path) -> None:
    base = _to_cli_args({"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True})
    for bad_date in (" 2026-12-26", "2026-12-26 ", "2026-2-05", "1899-12-31", "2101-01-01", "2026-02-29"):
        args = [bad_date, *base[1:]]
        code, payload = _run_lean(lean_bin, args)
        assert code == 1
        assert payload["ok"] is False

    bad_prov = _to_cli_args(
        {
            "assessment_date": "2026-12-26",
            "carries_on_va_service_in_hk": True,
            "token_acceptable_indices_count": 1,
            "token_independent_index_providers_count": 2,
        }
    )
    code, payload = _run_lean(lean_bin, bad_prov)
    assert code == 1
    assert payload["ok"] is False


def test_cap615_vatp_lean_theorem_list_exact() -> None:
    assert len(LEAN_THEOREMS) == 12
