"""Python-vs-Lean 4.36.0 differential parity for Cap. 117 s. 45 / REIT relief (#476)."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holidays
from hk_rules_mcp.rules.cap117_s45_reit_relief_2026 import (
    LEAN_THEOREMS,
    REIT_LEAN_THEOREMS,
    S45_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap117_s45_reit_relief_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_coverage_warning",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    bin_dir = REPO_ROOT / ".lake" / "build" / "bin"
    candidates = (bin_dir / "hk-rules.exe", bin_dir / "hk-rules") if os.name == "nt" else (bin_dir / "hk-rules",)
    for cand in candidates:
        if cand.is_file():
            return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing in {bin_dir}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _opt_bool(v: Any) -> str:
    return "NONE" if v is None else ("1" if v else "0")


def _opt_val(v: Any) -> str:
    return "NONE" if v is None else str(v)


def _cli_args(case: dict[str, Any]) -> list[str]:
    return [
        str(case["mode"]),
        str(case["execution_date"]),
        str(case.get("stamp_duty_payable_cents", 0)),
        _opt_bool(case.get("has_issued_share_capital")),
        _opt_bool(case.get("has_separate_legal_personality")),
        _opt_val(case.get("issued_share_capital_bps")),
        _opt_val(case.get("beneficial_interest_bps")),
        _opt_val(case.get("voting_rights_bps")),
        _opt_bool(case.get("no_third_party_arrangement")),
        _opt_val(case.get("cessation_date")),
        _opt_val(case.get("notification_date")),
        _opt_bool(case.get("is_prospective_sehk_listing_reit")),
        _opt_val(case.get("asset_kind")),
        _opt_val(case.get("spv_non_residential_asset_bps")),
        _opt_val(case.get("listing_date")),
        _opt_bool(case.get("remains_listed_2yr")),
        _opt_bool(case.get("holds_assets_2yr")),
        ",".join(sorted(load_holidays().keys())) or "-",
    ]


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap117-s45-reit-relief-2026", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, case: dict[str, Any]) -> None:
    py = execute_tool(TOOL, case)
    code, lean = _run_lean(binary, _cli_args(case))
    assert code == 0, (case, lean)
    py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    if py.get("schedule_coverage_complete", True) and not py.get("holiday_coverage_complete", True):
        assert py["verification_tier"] == "tier1_official_vectors"
        assert py["lean_theorems"] == []
        assert "outside pinned 1823 Gazette public-holiday coverage" in py["stale_weight_warning"]
        py_cmp["verification_tier"] = lean["verification_tier"]
        py_cmp["lean_theorems"] = lean["lean_theorems"]
    assert lean == py_cmp, case


def test_cap117_s45_reit_tier3_metadata() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        res_s45 = execute_tool(
            TOOL,
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100_000_000,
                "has_issued_share_capital": False,
                "has_separate_legal_personality": True,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
            },
        )
        assert res_s45["verification_tier"] == "tier3_lean4_proved"
        assert len(S45_LEAN_THEOREMS) == 14
        assert len(REIT_LEAN_THEOREMS) == 9
        assert LEAN_THEOREMS == S45_LEAN_THEOREMS + REIT_LEAN_THEOREMS
        assert res_s45["lean_theorems"] == list(S45_LEAN_THEOREMS)

        res_reit = execute_tool(
            TOOL,
            {
                "mode": "reit_listing_waiver",
                "execution_date": "2026-11-06",
                "stamp_duty_payable_cents": 200_000_000,
                "is_prospective_sehk_listing_reit": True,
                "asset_kind": "direct_non_residential_property",
                "listing_date": "2027-05-06",
                "remains_listed_2yr": True,
                "holds_assets_2yr": True,
            },
        )
        assert res_reit["verification_tier"] == "tier3_lean4_proved"
        assert res_reit["lean_theorems"] == list(REIT_LEAN_THEOREMS)

        for fq in LEAN_THEOREMS:
            assert LEAN_THEOREM_KINDS[fq] == GENERAL_PROPERTY
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap117_s45_reit_vectors_lean_parity(lean_bin: Path) -> None:
    vec_path = REPO_ROOT / "vectors" / "suites" / "cap117_s45_reit_relief_2026.json"
    vectors = json.loads(vec_path.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, vec["input"])


def test_cap117_s45_reit_boundary_cliff_lean_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        # Legacy 90% cliff
        *[
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-24",
                "stamp_duty_payable_cents": 99_999_999,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": bps,
                "no_third_party_arrangement": True,
            }
            for bps in (8999, 9000, 9001)
        ],
        # Divergent post-2026-02-25: enacted 90% met while Bill 3 (<75% ben/vote) not met
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-02-25",
            "stamp_duty_payable_cents": 100_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 9500,
            "beneficial_interest_bps": 5000,
            "voting_rights_bps": 0,
            "no_third_party_arrangement": True,
        },
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-02-25",
            "stamp_duty_payable_cents": 100_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 9500,
            "beneficial_interest_bps": 5000,
            "voting_rights_bps": 0,
            "no_third_party_arrangement": True,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-08-01",
        },
        # Legacy separate legal personality check
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-02-24",
            "stamp_duty_payable_cents": 50_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": False,
            "issued_share_capital_bps": 10000,
            "no_third_party_arrangement": True,
        },
        # Bill 3 75% cliff (voting only)
        *[
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 99_999_999,
                "has_issued_share_capital": False,
                "has_separate_legal_personality": True,
                "voting_rights_bps": bps,
                "no_third_party_arrangement": True,
            }
            for bps in (7499, 7500, 7501)
        ],
        # Easter multi-day holiday chain: 2026-03-04 + 30d = 2026-04-03 -> 2026-04-08
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-03-04",
            "stamp_duty_payable_cents": 150_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "no_third_party_arrangement": True,
        },
        # HKSAR Establishment Day (2026-07-01) rolls notification due to 2026-07-02 (timely)
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-02-25",
            "stamp_duty_payable_cents": 100_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 9500,
            "beneficial_interest_bps": 5000,
            "voting_rights_bps": 0,
            "no_third_party_arrangement": True,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-07-02",
        },
        # Post-2026-02-25 LLP late notice: enacted fine 0 vs projected fine 500_000
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-02-25",
            "stamp_duty_payable_cents": 100_000_000,
            "has_issued_share_capital": False,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 0,
            "beneficial_interest_bps": 7500,
            "voting_rights_bps": 0,
            "no_third_party_arrangement": True,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-08-01",
        },
        # Sunday rollover (2026-04-03 + 30d = 2026-05-03 Sun -> 2026-05-04 Mon)
        {
            "mode": "s45_intra_group",
            "execution_date": "2026-04-03",
            "stamp_duty_payable_cents": 150_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "no_third_party_arrangement": True,
            "cessation_date": "2026-04-03",
            "notification_date": "2026-05-04",
        },
        # REIT SPV 95% cliff
        *[
            {
                "mode": "reit_listing_waiver",
                "execution_date": "2026-11-06",
                "stamp_duty_payable_cents": 250_000_000,
                "is_prospective_sehk_listing_reit": True,
                "asset_kind": "spv_shares",
                "spv_non_residential_asset_bps": bps,
                "listing_date": "2027-05-06",
                "remains_listed_2yr": True,
                "holds_assets_2yr": True,
            }
            for bps in (9499, 9500, 9501)
        ],
        # REIT pre-briefing excluded
        {
            "mode": "reit_listing_waiver",
            "execution_date": "2026-11-05",
            "stamp_duty_payable_cents": 250_000_000,
            "is_prospective_sehk_listing_reit": True,
            "asset_kind": "direct_non_residential_property",
            "listing_date": "2027-04-01",
            "remains_listed_2yr": True,
            "holds_assets_2yr": True,
        },
        # REIT omitted listing_date (even with remains_listed_2yr=False) -> zero projected relief, no clawback
        {
            "mode": "reit_listing_waiver",
            "execution_date": "2026-11-06",
            "stamp_duty_payable_cents": 250_000_000,
            "is_prospective_sehk_listing_reit": True,
            "asset_kind": "direct_non_residential_property",
            "remains_listed_2yr": False,
            "holds_assets_2yr": True,
        },
        # REIT delisted within 2 years after valid listing -> clawback, both 2-year end dates null
        {
            "mode": "reit_listing_waiver",
            "execution_date": "2026-11-06",
            "stamp_duty_payable_cents": 250_000_000,
            "is_prospective_sehk_listing_reit": True,
            "asset_kind": "direct_non_residential_property",
            "listing_date": "2027-05-06",
            "remains_listed_2yr": False,
            "holds_assets_2yr": True,
        },
        # Post-2027-06-30 schedule coverage step-down (s45 and reit)
        {
            "mode": "s45_intra_group",
            "execution_date": "2027-07-01",
            "stamp_duty_payable_cents": 100_000_000,
            "has_issued_share_capital": True,
            "has_separate_legal_personality": True,
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "no_third_party_arrangement": True,
        },
        {
            "mode": "reit_listing_waiver",
            "execution_date": "2027-07-01",
            "stamp_duty_payable_cents": 200_000_000,
            "is_prospective_sehk_listing_reit": True,
            "asset_kind": "direct_non_residential_property",
            "listing_date": "2027-12-01",
            "remains_listed_2yr": True,
            "holds_assets_2yr": True,
        },
        # Cessation notification day 30 vs day 31
        *[
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-03-01",
                "stamp_duty_payable_cents": 150_000_000,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": 10000,
                "beneficial_interest_bps": 10000,
                "no_third_party_arrangement": True,
                "cessation_date": "2027-03-01",
                "notification_date": nd,
            }
            for nd in ("2027-03-31", "2027-04-01")
        ],
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_cap117_s45_reit_bad_cli_args_rejected(lean_bin: Path) -> None:
    bad_args_list: list[list[str]] = [
        # Leading zero in bps
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": "07500",
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
            }
        ),
        # Trailing newline in date
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25\n",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": 7500,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
            }
        ),
        # Invalid calendar day
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-29",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": 7500,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
            }
        ),
        # Omitted issued_share_capital_bps when has_cap=1
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
            }
        ),
        # Omitted both Bill 3 bps
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": False,
                "has_separate_legal_personality": True,
                "no_third_party_arrangement": True,
            }
        ),
        # Cessation before execution
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": 7500,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
                "cessation_date": "2026-02-24",
            }
        ),
        # Notification before cessation
        _cli_args(
            {
                "mode": "s45_intra_group",
                "execution_date": "2026-02-25",
                "stamp_duty_payable_cents": 100,
                "has_issued_share_capital": True,
                "has_separate_legal_personality": True,
                "issued_share_capital_bps": 7500,
                "beneficial_interest_bps": 7500,
                "no_third_party_arrangement": True,
                "cessation_date": "2026-05-01",
                "notification_date": "2026-04-30",
            }
        ),
    ]
    for args in bad_args_list:
        code, payload = _run_lean(lean_bin, args)
        assert code != 0, (args, payload)
        assert payload.get("ok") is False, payload
