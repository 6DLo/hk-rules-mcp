"""Boundary, HTTP 422, and Python-vs-Lean 4.36.0 differential parity tests for Cap. 112 Schedule 16D carry (#48)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_carried_interest_2026 import eval_carried_interest_2026

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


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
    if override and _is_runnable_binary(Path(override)):
        return Path(override)
    if sys.platform == "win32":
        exe_cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_cand):
            return exe_cand
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(cand):
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


def _encode_carry_flags(inp: dict[str, Any]) -> int:
    bits = [
        bool(inp.get("is_qualifying_fund", True)),
        bool(inp.get("is_qualifying_payer", True)),
        bool(inp.get("has_non_discretionary_specified_right", True)),
        bool(inp.get("has_significant_non_accrual_risk", True)),
        bool(inp.get("is_attributable_to_capital_or_mgmt_fee_pool", False)),
        bool(inp.get("manager_is_qualifying_person", True)),
        bool(inp.get("manager_claims_profits_tax_concession", True)),
        bool(inp.get("employee_performs_hk_im_services", True)),
        bool(inp.get("paid_via_employee_owned_entity", False)),
    ]
    mask = 0
    for idx, val in enumerate(bits):
        if val:
            mask |= 1 << idx
    return mask


def test_cap112_carried_interest_pod_vs_whole_fund_and_disqualifiers() -> None:
    # Whole-fund waterfall fails when sibling losses push aggregate fund profit <= 0, whereas pod waterfall passes
    base = {
        "target_pod_profit_cents": 5_000_000_000,
        "other_pods_net_cents": -5_000_000_000,
        "accrual_date": "2025-04-01",
        "manager_hk_qualified_employees": 2,
        "manager_hk_opex_cents": 200_000_000,
        "manager_carry_allocation_cents": 300_000_000,
        "employee_carry_allocation_cents": 700_000_000,
    }
    pod_ok = execute_tool("hk_carried_interest_eval", {**base, "waterfall_scope": "pod"})
    assert pod_ok["eligible_carried_interest"] is True
    assert pod_ok["employee_salaries_tax_excluded_cents"] == 700_000_000

    whole_fail = execute_tool("hk_carried_interest_eval", {**base, "waterfall_scope": "whole_fund"})
    assert whole_fail["eligible_carried_interest"] is False
    assert whole_fail["disqualification_reason"] == "non_positive_reference_portfolio_profit"

    # Back-office employee does not get Salaries Tax exclusion even when manager gets 0% Profits Tax
    backoffice = execute_tool(
        "hk_carried_interest_eval",
        {**base, "waterfall_scope": "pod", "employee_performs_hk_im_services": False},
    )
    assert backoffice["eligible_carried_interest"] is True
    assert backoffice["manager_profits_tax_exempt_cents"] == 300_000_000
    assert backoffice["employee_qualifies_for_salaries_concession"] is False
    assert backoffice["employee_salaries_tax_excluded_cents"] == 0
    assert backoffice["employee_taxable_salaries_cents"] == 700_000_000


def test_cap112_carried_interest_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        valid = {
            "target_pod_profit_cents": 1_000_000_000,
            "accrual_date": "2025-04-01",
            "manager_hk_qualified_employees": 2,
            "manager_hk_opex_cents": 200_000_000,
        }
        for bad_patch in (
            {"waterfall_scope": "sleeve_average"},
            {"accrual_date": "2025-02-30"},
            {"manager_hk_qualified_employees": -1},
            {"manager_hk_opex_cents": 2000000.0},
            {"employee_carry_allocation_cents": True},
        ):
            resp = client.post("/v1/eval/hk_carried_interest_eval", json={**valid, **bad_patch})
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap112_carried_interest_python_vs_lean_differential_parity() -> None:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")

    scenarios: list[dict[str, Any]] = []
    # Sweep across pod vs whole_fund, signed pod & sibling P&L, date cutoffs, substance boundaries, and GMT flags
    for scope in ("pod", "whole_fund"):
        for target_pnl in (-100_000, 0, 1, 8_000_000_000):
            for other_pnl in (-12_000_000_000, 0, 4_000_000_000):
                for date_iso in ("2025-03-31", "2025-04-01", "2026-03-31"):
                    scenarios.append(
                        {
                            "waterfall_scope": scope,
                            "target_pod_profit_cents": target_pnl,
                            "other_pods_net_cents": other_pnl,
                            "accrual_date": date_iso,
                            "manager_hk_qualified_employees": 2,
                            "manager_hk_opex_cents": 200_000_000,
                            "manager_claims_profits_tax_concession": True,
                            "employee_performs_hk_im_services": True,
                            "paid_via_employee_owned_entity": False,
                            "manager_carry_allocation_cents": 400_000_000,
                            "employee_carry_allocation_cents": 600_000_000,
                        }
                    )

    # Disqualifier & GMT delinking matrix
    for extra in (
        {"is_qualifying_fund": False},
        {"is_qualifying_payer": False},
        {"is_attributable_to_capital_or_mgmt_fee_pool": True},
        {"has_non_discretionary_specified_right": False},
        {"has_significant_non_accrual_risk": False},
        {"manager_is_qualifying_person": False},
        {"manager_hk_qualified_employees": 1},
        {"manager_hk_opex_cents": 199_999_999},
        {"manager_claims_profits_tax_concession": False, "paid_via_employee_owned_entity": True},
        {"employee_performs_hk_im_services": False},
    ):
        scenarios.append(
            {
                "waterfall_scope": "pod",
                "target_pod_profit_cents": 8_000_000_000,
                "other_pods_net_cents": -12_000_000_000,
                "accrual_date": "2026-03-31",
                "manager_hk_qualified_employees": 5,
                "manager_hk_opex_cents": 1_000_000_000,
                "manager_carry_allocation_cents": 800_000_000,
                "employee_carry_allocation_cents": 800_000_000,
                **extra,
            }
        )

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "accrual_date",
        "waterfall_scope",
        "eligible_carried_interest",
        "relevant_reference_profit_cents",
        "umbrella_fund_net_profit_cents",
        "manager_substance_passed",
        "employee_qualifies_for_salaries_concession",
        "manager_profits_tax_exempt_cents",
        "manager_taxable_carry_cents",
        "employee_salaries_tax_excluded_cents",
        "employee_taxable_salaries_cents",
        "disqualification_reason",
        "lean_theorems",
    )

    for inp in scenarios:
        py_res = eval_carried_interest_2026(**inp)
        mask = _encode_carry_flags(inp)
        proc = subprocess.run(
            [
                str(binary),
                "carry2026",
                str(mask),
                inp.get("waterfall_scope", "pod"),
                str(inp["target_pod_profit_cents"]),
                str(inp.get("other_pods_net_cents", 0)),
                inp["accrual_date"],
                str(inp["manager_hk_qualified_employees"]),
                str(inp["manager_hk_opex_cents"]),
                str(inp.get("manager_carry_allocation_cents", 0)),
                str(inp.get("employee_carry_allocation_cents", 0)),
            ],
            check=True,
            text=True,
            capture_output=True,
            timeout=10,
        )
        ln_res = json.loads(proc.stdout)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {inp}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
