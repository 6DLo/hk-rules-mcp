"""Python-vs-Lean 4.36.0 differential parity for Cap. 155 Ord. No. 12 of 2026 two-tier banking reform (#474)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool
from hk_rules_mcp.rules.cap155_two_tier_banking_reform import (
    INSTITUTION_TIERS,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_MONTHS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap155_two_tier_banking_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base.with_suffix(".exe") if (not base.is_file() and base.with_suffix(".exe").is_file()) else base
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap155-two-tier-banking", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _b(v: bool) -> str:
    return "true" if v else "false"


def _d(v: str | None) -> str:
    return "null" if v is None else v


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["assessment_date"],
        args["institution_tier"],
        _b(args["is_authorization_suspended"]),
        str(args.get("paid_up_capital_cents", 0)),
        _b(args.get("is_existing_pre_2027_dtc", False)),
        _b(args.get("is_converted_rlb", False)),
        _b(args.get("has_given_transition_notice", False)),
        _d(args.get("transition_notice_date")),
        _d(args.get("transition_effective_date")),
        str(args.get("deposit_amount_cents", 0)),
        str(args.get("deposit_maturity_months", 0)),
        _b(args.get("is_legacy_pre_transition_deposit", False)),
        _b(args.get("is_renewal_or_rollover", False)),
        _d(args.get("deposit_maturity_date")),
        _b(args.get("is_designated_suspense_account", False)),
    ]


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args
    assert set(LEAN_THEOREMS) == set(lean["lean_theorems"])


def test_vectors_parity(lean_bin: Path) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        vec_doc = json.loads(
            (REPO_ROOT / "vectors" / "suites" / "cap155_two_tier_banking_reform.json").read_text(encoding="utf-8")
        )
        cases = [v["input"] for v in vec_doc["vectors"]]
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_boundary_and_fuzz_parity(lean_bin: Path) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        cases: list[dict[str, Any]] = [
            {
                "assessment_date": "1900-01-01",
                "institution_tier": "deposit_taking_company",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 0,
                "deposit_amount_cents": 0,
                "deposit_maturity_months": 0,
            },
            {
                "assessment_date": "2100-12-31",
                "institution_tier": "licensed_bank",
                "is_authorization_suspended": True,
                "paid_up_capital_cents": MAX_AMOUNT_CENTS,
                "deposit_amount_cents": MAX_AMOUNT_CENTS,
                "deposit_maturity_months": MAX_MONTHS,
            },
        ]
        rng = random.Random(474_2026)
        dates = [
            "2026-11-18",
            "2026-11-27",
            "2026-12-31",
            "2027-01-01",
            "2028-02-29",
            "2030-06-15",
            "2031-12-31",
            "2032-01-01",
            "2035-07-01",
        ]
        caps = [0, 2_499_999_999, 2_500_000_000, 9_999_999_999, 10_000_000_000, 29_999_999_999, 30_000_000_000]
        deps = [0, 9_999_999, 10_000_000, 49_999_999, 50_000_000, 100_000_000]
        mats = [0, 2, 3, 4, 12]

        for _ in range(40):
            ad = rng.choice(dates)
            tier = rng.choice(INSTITUTION_TIERS)
            susp = rng.choice([False, True])
            cap = rng.choice(caps)
            dep = rng.choice(deps)
            mat = rng.choice(mats)
            case: dict[str, Any] = {
                "assessment_date": ad,
                "institution_tier": tier,
                "is_authorization_suspended": susp,
                "paid_up_capital_cents": cap,
                "deposit_amount_cents": dep,
                "deposit_maturity_months": mat,
            }
            if tier == "deposit_taking_company":
                case["is_existing_pre_2027_dtc"] = rng.choice([False, True])
                if rng.choice([False, True]):
                    case["has_given_transition_notice"] = True
                    case["transition_notice_date"] = rng.choice([d for d in dates if d <= ad])
            elif tier == "restricted_licence_bank" and ad >= "2027-01-01" and rng.choice([False, True]):
                eff_candidates = [d for d in dates if "2027-01-01" <= d < "2032-01-01" and d <= ad]
                if eff_candidates:
                    eff = rng.choice(eff_candidates)
                    case["is_converted_rlb"] = True
                    case["transition_effective_date"] = eff
                    case["is_existing_pre_2027_dtc"] = rng.choice([False, True])
                    if rng.choice([False, True]):
                        case["is_legacy_pre_transition_deposit"] = True
                        mode = rng.choice(["hold", "renew", "suspense"])
                        if mode == "suspense":
                            case["is_designated_suspense_account"] = True
                        elif mode == "renew":
                            mat_candidates = [d for d in dates if d >= ad]
                            if mat_candidates:
                                case["is_renewal_or_rollover"] = True
                                case["deposit_maturity_date"] = rng.choice(mat_candidates)
            cases.append(case)

        # Boundary: converted RLB renewing HK$500k-1c vs HK$500k maturing on 2032-01-01
        cases.extend([
            {
                "assessment_date": "2031-10-15",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 10_000_000_000,
                "is_existing_pre_2027_dtc": True,
                "is_converted_rlb": True,
                "transition_effective_date": "2028-06-01",
                "deposit_amount_cents": 49_999_999,
                "deposit_maturity_months": 3,
                "is_legacy_pre_transition_deposit": True,
                "is_renewal_or_rollover": True,
                "deposit_maturity_date": "2032-01-01",
            },
            {
                "assessment_date": "2031-10-15",
                "institution_tier": "restricted_licence_bank",
                "is_authorization_suspended": False,
                "paid_up_capital_cents": 10_000_000_000,
                "is_existing_pre_2027_dtc": True,
                "is_converted_rlb": True,
                "transition_effective_date": "2028-06-01",
                "deposit_amount_cents": 50_000_000,
                "deposit_maturity_months": 3,
                "is_legacy_pre_transition_deposit": True,
                "is_renewal_or_rollover": True,
                "deposit_maturity_date": "2032-01-01",
            },
        ])
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_bad_cli_args_rejected(lean_bin: Path) -> None:
    bad_cases = [
        # Leading zero on Nat
        ["2027-01-01", "deposit_taking_company", "false", "0100", "false", "false", "false", "null", "null", "0", "0", "false", "false", "null", "false"],
        # Trailing newline / bad ISO date
        ["2027-01-01\n", "licensed_bank", "false", "0", "false", "false", "false", "null", "null", "0", "0", "false", "false", "null", "false"],
        # Invalid calendar date
        ["2027-02-29", "licensed_bank", "false", "0", "false", "false", "false", "null", "null", "0", "0", "false", "false", "null", "false"],
        # Cross-field mismatch: renewal without legacy flag
        ["2029-06-01", "restricted_licence_bank", "false", "0", "false", "true", "false", "null", "2028-01-01", "0", "0", "false", "true", "2030-01-01", "false"],
        # Cross-field mismatch: deposit_maturity_date set when is_renewal_or_rollover=false
        ["2029-06-01", "licensed_bank", "false", "0", "false", "false", "false", "null", "null", "0", "0", "false", "false", "2030-01-01", "false"],
        # Cross-field mismatch: pre-2027 transition_notice_date for converted RLB
        ["2028-06-01", "restricted_licence_bank", "false", "0", "true", "true", "true", "2026-12-31", "2028-05-01", "0", "0", "false", "false", "null", "false"],
    ]
    for args in bad_cases:
        code, body = _run_lean(lean_bin, args)
        assert code == 1, (args, code, body)
        assert body["ok"] is False
