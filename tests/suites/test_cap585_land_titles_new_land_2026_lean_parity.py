"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap585-land-titles`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap585_land_titles_new_land_2026.json"
TOOL_NAME = "hk_cap585_land_titles_eval"


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    try:
        with p.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if sys.platform == "win32":
        return magic != b"\x7fELF"
    return not magic.startswith(b"MZ") and os.access(p, os.X_OK)


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not _is_runnable_binary(p):
            raise FileNotFoundError(f"HK_RULES_BIN={override!r} is missing or not runnable on {sys.platform}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    if mode == "regime_routing":
        return [
            "cap585-land-titles",
            mode,
            _s(payload.get("lease_grant_date")),
            _s(payload.get("grant_kind")),
            _s(payload.get("lease_term_years")),
            _s(payload.get("gazetted_commencement_date")),
        ]
    if mode == "indefeasibility_rectification":
        return [
            "cap585-land-titles",
            mode,
            _s(payload.get("entry_date")),
            _s(payload.get("application_date")),
            _s(payload.get("defect_cause")),
            _b(bool(payload.get("current_owner_bona_fide"))),
            _b(bool(payload.get("valuable_consideration_given"))),
            _b(bool(payload.get("current_owner_in_possession"))),
            _b(bool(payload.get("claimant_innocent", True))),
        ]
    if mode == "indemnity_claim":
        return [
            "cap585-land-titles",
            mode,
            _s(payload.get("claim_cause")),
            _s(payload.get("procedural_trigger")),
            _s(payload.get("trigger_date")),
            _s(payload.get("application_date")),
            _s(payload.get("verified_loss_cents")),
            _s(payload.get("other_recovery_cents", 0)),
            _b(bool(payload.get("claimant_fraud_or_lack_of_proper_care", False))),
            _b(bool(payload.get("registrar_extension_granted", False))),
        ]
    # indemnity_levy
    kind = _s(payload.get("consideration_kind"))
    val = (
        payload.get("consideration_cents")
        if kind == "monetary_consideration"
        else payload.get("registrar_determined_value_cents")
    )
    return ["cap585-land-titles", mode, kind, _s(val)]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    py_res = dict(execute_tool(TOOL_NAME, payload))
    py_res.pop("fact_provenance", None)
    kinds = py_res.pop("lean_theorem_kinds", None)
    warn = py_res.pop("schedule_coverage_warning", None)
    if py_res.get("schedule_coverage_complete", True):
        assert warn is None
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert isinstance(kinds, dict) and kinds
        assert all(v == "general_property" for v in kinds.values())
    else:
        assert isinstance(warn, str) and warn
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
    proc = _run_lean(binary, _to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean exited {proc.returncode}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label}: Lean vs Python mismatch:\nLean={lean_res}\nPy  ={py_res}"


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            _assert_parity(binary, vec["input"], vec["id"])
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    cases: list[tuple[str, dict[str, Any]]] = [
        # Term 6/7/8
        (
            "term_6",
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-06-01",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": 6,
                "gazetted_commencement_date": "2027-06-01",
            },
        ),
        (
            "term_7",
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-06-01",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": 7,
                "gazetted_commencement_date": "2027-06-01",
            },
        ),
        (
            "term_8",
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-06-01",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": 8,
                "gazetted_commencement_date": "2027-06-01",
            },
        ),
        # Schedule coverage horizon boundary: 2027-06-30 vs 2027-07-01 across dated modes
        (
            "routing_horizon_last_ok",
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-06-30",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": 50,
                "gazetted_commencement_date": "2027-03-01",
            },
        ),
        (
            "routing_horizon_first_gap",
            {
                "mode": "regime_routing",
                "lease_grant_date": "2027-07-01",
                "grant_kind": "new_government_lease_sale",
                "lease_term_years": 50,
                "gazetted_commencement_date": "2027-03-01",
            },
        ),
        # Rectification: displaced non-possessing BFP + culpable former owner vs fraudster + post-horizon leap-day
        (
            "rect_displaced_non_possessing_bfp_mo",
            {
                "mode": "indefeasibility_rectification",
                "entry_date": "2026-06-01",
                "application_date": "2027-06-30",
                "defect_cause": "land_registry_mistake_or_omission",
                "current_owner_bona_fide": True,
                "valuable_consideration_given": True,
                "current_owner_in_possession": False,
                "claimant_innocent": False,
            },
        ),
        (
            "rect_culpable_former_owner_vs_fraudster",
            {
                "mode": "indefeasibility_rectification",
                "entry_date": "2026-06-01",
                "application_date": "2027-06-30",
                "defect_cause": "third_party_fraud",
                "current_owner_bona_fide": False,
                "valuable_consideration_given": False,
                "current_owner_in_possession": True,
                "claimant_innocent": False,
            },
        ),
        (
            "rect_leap_post_horizon_ok",
            {
                "mode": "indefeasibility_rectification",
                "entry_date": "2028-02-29",
                "application_date": "2040-02-29",
                "defect_cause": "land_registry_mistake_or_omission",
                "current_owner_bona_fide": True,
                "valuable_consideration_given": True,
                "current_owner_in_possession": True,
            },
        ),
        (
            "rect_leap_post_horizon_late",
            {
                "mode": "indefeasibility_rectification",
                "entry_date": "2028-02-29",
                "application_date": "2040-03-01",
                "defect_cause": "land_registry_mistake_or_omission",
                "current_owner_bona_fide": False,
                "valuable_consideration_given": False,
                "current_owner_in_possession": False,
            },
        ),
        # Fraud cap 50M - 1 / 50M / 50M + 1 + zero net loss s. 86D gating
        (
            "fraud_cap_minus1",
            {
                "mode": "indemnity_claim",
                "claim_cause": "fraud_s84a",
                "procedural_trigger": "court_rectification_order_s82",
                "trigger_date": "2026-07-01",
                "application_date": "2027-06-30",
                "verified_loss_cents": 4_999_999_999,
            },
        ),
        (
            "fraud_cap_exact",
            {
                "mode": "indemnity_claim",
                "claim_cause": "fraud_s84a",
                "procedural_trigger": "court_rectification_order_s82",
                "trigger_date": "2026-07-01",
                "application_date": "2027-06-30",
                "verified_loss_cents": 5_000_000_000,
            },
        ),
        (
            "fraud_cap_plus1_post_horizon",
            {
                "mode": "indemnity_claim",
                "claim_cause": "fraud_s84a",
                "procedural_trigger": "court_rectification_order_s82",
                "trigger_date": "2028-02-29",
                "application_date": "2029-03-01",
                "verified_loss_cents": 5_000_000_001,
                "registrar_extension_granted": True,
            },
        ),
        (
            "indemnity_zero_net_loss_no_s86d",
            {
                "mode": "indemnity_claim",
                "claim_cause": "mistake_or_omission_s84b",
                "procedural_trigger": "registrar_rectification_s81_or_general_mo",
                "trigger_date": "2027-01-01",
                "application_date": "2027-06-30",
                "verified_loss_cents": 100_000_000,
                "other_recovery_cents": 100_000_000,
            },
        ),
        # Levy threshold 50M - 1 / 50M / 50M + 1 + s. 10 zero valuation
        (
            "levy_minus1",
            {
                "mode": "indemnity_levy",
                "consideration_kind": "monetary_consideration",
                "consideration_cents": 4_999_999_999,
            },
        ),
        (
            "levy_exact",
            {
                "mode": "indemnity_levy",
                "consideration_kind": "monetary_consideration",
                "consideration_cents": 5_000_000_000,
            },
        ),
        (
            "levy_plus1",
            {
                "mode": "indemnity_levy",
                "consideration_kind": "monetary_consideration",
                "consideration_cents": 5_000_000_001,
            },
        ),
        (
            "levy_s10_zero_valuation",
            {
                "mode": "indemnity_levy",
                "consideration_kind": "no_nominal_or_unascertainable_consideration",
                "registrar_determined_value_cents": 0,
            },
        ),
    ]
    try:
        for label, payload in cases:
            _assert_parity(binary, payload, label)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_malformed_inputs_nonzero() -> None:
    binary = _require_binary()
    bad_arg_lists = [
        ["cap585-land-titles", "unknown"],
        ["cap585-land-titles", "regime_routing", " 2027-04-01", "new_government_lease_sale", "50", ""],
        ["cap585-land-titles", "regime_routing", "2027-04-01", "new_government_lease_sale", "0", ""],
        ["cap585-land-titles", "regime_routing", "2027-04-01", "new_government_lease_sale", "50", "2026-10-15"],
        [
            "cap585-land-titles",
            "indefeasibility_rectification",
            "2027-06-01",
            "2027-05-31",
            "third_party_fraud",
            "true",
            "true",
            "true",
            "true",
        ],
        [
            "cap585-land-titles",
            "indemnity_claim",
            "fraud_s84a",
            "registrar_rectification_s81_or_general_mo",
            "2027-01-01",
            "2027-06-01",
            "1000",
            "0",
            "false",
            "false",
        ],
        ["cap585-land-titles", "indemnity_levy", "monetary_consideration", ""],
        ["cap585-land-titles", "indemnity_levy", "monetary_consideration", "0"],
        ["cap585-land-titles", "indemnity_levy", "monetary_consideration", "-5"],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(binary, args)
        assert proc.returncode != 0, f"Expected non-zero exit for {args}, got 0: {proc.stdout!r}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False
