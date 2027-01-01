"""Python-vs-Lean 4.36.0 differential parity for HKEX MB LR Ch. 37 debt issues plugin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool
from hk_rules_mcp.rules.hkex_ch37_debt_issues_pi_only import (
    ENTITY_TYPES,
    ISSUE_KINDS,
    LEAN_THEOREMS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}
SUITE_PATH = REPO_ROOT / "vectors" / "suites" / "hkex_ch37_debt_issues_pi_only.json"


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    candidates = (
        [REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe", REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"]
        if sys.platform == "win32"
        else [REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"]
    )
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError("Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing.")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(val: bool) -> str:
    return "true" if val else "false"


def _opt_b(val: Any) -> str:
    return "-" if val is None else _b(bool(val))


def _opt(val: Any) -> str:
    return "-" if val is None else str(val)


def _cli_args(args: dict[str, Any]) -> list[str]:
    return [
        args["listing_date"],
        args["entity_type"],
        args["issue_structure"],
        args["issue_kind"],
        str(args["issue_size_cents"]),
        str(args["min_denomination_cents"]),
        _b(args["freely_transferable"]),
        _b(args["duly_authorized"]),
        _b(args["professional_investors_only"]),
        _opt(args.get("latest_audited_fy_end_date")),
        _opt(args.get("issuer_net_assets_cents")),
        _opt(args.get("issuer_audited_years")),
        _opt(args.get("guarantor_entity_type")),
        _opt_b(args.get("guarantor_wholly_owns_issuer")),
        _opt_b(args.get("guarantor_unconditional_guarantee")),
        _opt(args.get("guarantor_net_assets_cents")),
        _opt(args.get("guarantor_audited_years")),
    ]


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "hkex-ch37-debt", *args],
        check=False,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, args


def test_ch37_tier3_metadata() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        res = execute_tool(
            TOOL,
            {
                "listing_date": "2026-06-15",
                "entity_type": "state",
                "issue_structure": "standalone",
                "issue_kind": "standard_listed",
                "issue_size_cents": 10_000_000_000,
                "min_denomination_cents": 50_000_000,
                "freely_transferable": True,
                "duly_authorized": True,
                "professional_investors_only": True,
            },
        )
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert len(res["lean_theorem_kinds"]) == len(LEAN_THEOREMS)
        assert all(v == "general_property" for v in res["lean_theorem_kinds"].values())
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_ch37_parity_vectors_and_boundaries(lean_bin: Path) -> None:
    suite = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = [v["input"] for v in suite["vectors"]]

    # All entity types across cutoff date and issue kinds.
    for d in ("2020-10-31", "2020-11-01"):
        for ent in ENTITY_TYPES:
            for kind in ISSUE_KINDS:
                case: dict[str, Any] = {
                    "listing_date": d,
                    "entity_type": ent,
                    "issue_structure": "standalone",
                    "issue_kind": kind,
                    "issue_size_cents": 9_999_999_999,
                    "min_denomination_cents": 50_000_000,
                    "freely_transferable": True,
                    "duly_authorized": True,
                    "professional_investors_only": True,
                }
                if ent == "corporate" or (ent == "regional_state_corp" and d == "2020-11-01"):
                    case["issuer_net_assets_cents"] = 100_000_000_000
                    case["issuer_audited_years"] = 2
                cases.append(case)

    # Boundary cliffs for net assets, issue size, denomination, audited years.
    for sz in (9_999_999_999, 10_000_000_000, 10_000_000_001):
        for denom in (49_999_999, 50_000_000, 50_000_001):
            cases.append(
                {
                    "listing_date": "2020-11-01",
                    "entity_type": "corporate",
                    "issue_structure": "standalone",
                    "issue_kind": "standard_listed",
                    "issue_size_cents": sz,
                    "min_denomination_cents": denom,
                    "freely_transferable": True,
                    "duly_authorized": True,
                    "professional_investors_only": True,
                    "issuer_net_assets_cents": 100_000_000_000,
                    "issuer_audited_years": 2,
                }
            )

    # Guaranteed mode boundaries (including regional_state_corp guarantor across cutoff).
    for d in ("2020-10-31", "2020-11-01"):
        g_case: dict[str, Any] = {
            "listing_date": d,
            "entity_type": "corporate",
            "issue_structure": "guaranteed",
            "issue_kind": "standard_listed",
            "issue_size_cents": 10_000_000_000,
            "min_denomination_cents": 50_000_000,
            "freely_transferable": True,
            "duly_authorized": True,
            "professional_investors_only": True,
            "guarantor_entity_type": "regional_state_corp",
            "guarantor_wholly_owns_issuer": True,
            "guarantor_unconditional_guarantee": True,
        }
        if d == "2020-11-01":
            g_case["guarantor_net_assets_cents"] = 99_999_999_999
            g_case["guarantor_audited_years"] = 1
        cases.append(g_case)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_ch37_lean_cli_rejects_bad_args(lean_bin: Path) -> None:
    base = [
        "2026-06-15", "corporate", "standalone", "standard_listed",
        "10000000000", "50000000", "true", "true", "true",
        "-", "100000000000", "2", "-", "-", "-", "-", "-",
    ]
    bad_cases = [
        ["2026-06-15"],  # wrong arity
        ["2026-02-30", *base[1:]],  # invalid calendar date
        [" 2026-06-15", *base[1:]],  # leading whitespace
        ["2026-06-15 ", *base[1:]],  # trailing whitespace
        ["2026-06-15\n", *base[1:]],  # trailing newline
        [*base[:4], "0100", *base[5:]],  # leading zero in Nat
        [*base[:5], "00", *base[6:]],  # leading zero zero
        [*base[:9], "2026-06-16", *base[10:]],  # FY end after listing date
        [*base[:12], "state", *base[13:]],  # cross-mode guarantor key in standalone
        [
            "2026-06-15", "state", "guaranteed", "standard_listed",
            "10000000000", "50000000", "true", "true", "true",
            "-", "-", "-", "state", "true", "true", "-", "-",
        ],  # sovereign issuer in guaranteed mode
        [
            "2026-06-15", "corporate", "guaranteed", "standard_listed",
            "10000000000", "50000000", "true", "true", "true",
            "-", "-", "-", "abs_spv", "true", "true", "-", "-",
        ],  # abs_spv guarantor disallowed
        [
            "2026-06-15", "corporate", "guaranteed", "standard_listed",
            "10000000000", "50000000", "true", "true", "true",
            "-", "100000000000", "-", "state", "true", "true", "-", "-",
        ],  # issuer financials in guaranteed mode
        [
            "2026-06-15", "corporate", "guaranteed", "standard_listed",
            "10000000000", "50000000", "true", "true", "true",
            "-", "-", "-", "corporate", "true", "true", "-", "2",
        ],  # missing guarantor net assets
        [
            "2026-06-15", "corporate", "guaranteed", "standard_listed",
            "10000000000", "50000000", "true", "true", "true",
            "-", "-", "-", "corporate", "true", "true", "100000000000", "-",
        ],  # missing guarantor audited years
        [*base[:4], "10000000000000001", *base[5:]],  # maxAmountCents + 1
        [*base[:4], "-1", *base[5:]],  # negative issue size
        [*base[:5], "-50000000", *base[6:]],  # negative denomination
        ["1899-12-31", *base[1:]],  # below year 1900
        ["2101-01-01", *base[1:]],  # above year 2100
        [*base[:1], "reit_recourse", *base[2:]],  # un-scoped enum rejected
    ]
    for bad in bad_cases:
        code, payload = _run_lean(lean_bin, bad)
        assert code == 1, (bad, payload)
        assert payload["ok"] is False
