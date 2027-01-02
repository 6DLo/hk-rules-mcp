"""Python-vs-Lean 4.36.0 differential parity for Cap. 112 ss. 16E-16EC & s. 21A."""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
import sys
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap112_ip_deductions_s16e_s21a import (
    DEEMING_HEADS,
    ENTITY_TYPES,
    IP_CATEGORIES,
    IP_DEDUCTION_LEAN_THEOREMS,
    S21A_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_ip_deductions_s16e_s21a.json"
TOOL = "hk_cap112_ip_deductions_eval"
SUBCOMMAND = "cap112-ip-s16e-s21a"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_from",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
FIRST_COVERED_DATE = "1998-04-01"
LAST_COVERED_DATE = "2027-03-31"


def _is_native_binary(path: Path) -> bool:
    if not path.is_file():
        return False
    if sys.platform == "win32":
        with path.open("rb") as fh:
            if fh.read(4) == b"\x7fELF":
                return False
    return True


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        cand = Path(override)
        if _is_native_binary(cand):
            return cand
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"HK_RULES_BIN invalid or non-native for {sys.platform}: {cand}")
        return None
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        cand = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_native_binary(cand):
            return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Native Lean binary required by HK_RULES_REQUIRE_LEAN=1 under {REPO_ROOT / '.lake' / 'build' / 'bin'}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Native Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "1" if v else "0"


def _cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    gov = str(payload["governing_date"])
    if mode == "ip_capital_deduction":
        return [
            SUBCOMMAND,
            "ip_capital_deduction",
            gov,
            str(payload["ip_category"]),
            str(payload["capital_expenditure_cents"]),
            str(payload.get("chargeable_profits_use_bps", 10000)),
            str(payload.get("remaining_protection_years", 5)),
            _b(bool(payload.get("purchased_from_associate", False))),
            _b(bool(payload.get("sale_and_leaseback", False))),
            _b(bool(payload.get("s16ec5_end_user_safe_harbour_met", False))),
            _b(bool(payload.get("used_principally_outside_hk_by_other", False))),
            str(payload.get("subsequent_disposal_proceeds_cents", 0)),
            str(payload.get("prior_deductions_allowed_cents", 0)),
        ]
    return [
        SUBCOMMAND,
        "s21a_royalty_deeming",
        gov,
        str(payload["deeming_head"]),
        str(payload["gross_royalty_cents"]),
        str(payload.get("entity_type", "corporation")),
        _b(bool(payload.get("recipient_is_associate", False))),
        _b(bool(payload.get("ip_previously_owned_in_hk", False))),
        _b(bool(payload.get("two_tiered_eligible", False))),
    ]


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run([str(binary), *args], check=False, text=True, capture_output=True, timeout=15, encoding="utf-8")
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, payload: dict[str, Any]) -> None:
    py = execute_tool(TOOL, payload)
    code, lean = _run_lean(binary, _cli_args(payload))
    assert code == 0, (payload, lean)
    gov = str(payload["governing_date"])
    covered = FIRST_COVERED_DATE <= gov <= LAST_COVERED_DATE
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, (payload, lean, py)


def test_theorem_kinds_registered() -> None:
    for t in (*IP_DEDUCTION_LEAN_THEOREMS, *S21A_LEAN_THEOREMS):
        assert LEAN_THEOREM_KINDS.get(t) == GENERAL_PROPERTY


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_lean_parity_boundaries_and_coverage(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {"mode": "ip_capital_deduction", "governing_date": "2026-06-15", "ip_category": "registered_trade_mark", "capital_expenditure_cents": 100000000, "remaining_protection_years": 2},
        {"mode": "ip_capital_deduction", "governing_date": "2011-12-15", "ip_category": "copyright", "capital_expenditure_cents": 100000003},
        {"mode": "ip_capital_deduction", "governing_date": "2011-12-16", "ip_category": "copyright", "capital_expenditure_cents": 100000003},
        {"mode": "ip_capital_deduction", "governing_date": "2011-12-15", "ip_category": "patent_right", "capital_expenditure_cents": 100000000, "subsequent_disposal_proceeds_cents": 180000000, "prior_deductions_allowed_cents": 100000000},
        {"mode": "ip_capital_deduction", "governing_date": "2026-06-15", "ip_category": "copyright", "capital_expenditure_cents": 100000000, "subsequent_disposal_proceeds_cents": 25000000, "prior_deductions_allowed_cents": 40000000},
        {"mode": "ip_capital_deduction", "governing_date": "2018-06-28", "ip_category": "protected_layout_design", "capital_expenditure_cents": 99999999},
        {"mode": "ip_capital_deduction", "governing_date": "2018-06-29", "ip_category": "protected_layout_design", "capital_expenditure_cents": 99999999, "remaining_protection_years": 3},
        {"mode": "ip_capital_deduction", "governing_date": "2027-03-31", "ip_category": "know_how", "capital_expenditure_cents": 50000},
        {"mode": "ip_capital_deduction", "governing_date": "2027-04-01", "ip_category": "know_how", "capital_expenditure_cents": 50000},
        {"mode": "s21a_royalty_deeming", "governing_date": "1998-03-31", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003},
        {"mode": "s21a_royalty_deeming", "governing_date": "1998-04-01", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003},
        {"mode": "s21a_royalty_deeming", "governing_date": "2003-03-31", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003},
        {"mode": "s21a_royalty_deeming", "governing_date": "2003-04-01", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003, "entity_type": "unincorporated"},
        {"mode": "s21a_royalty_deeming", "governing_date": "2004-04-01", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003, "entity_type": "unincorporated"},
        {"mode": "s21a_royalty_deeming", "governing_date": "2004-06-24", "deeming_head": "s15_1_ba_ip_used_outside_hk_deductible", "gross_royalty_cents": 100000003},
        {"mode": "s21a_royalty_deeming", "governing_date": "2004-06-25", "deeming_head": "s15_1_ba_ip_used_outside_hk_deductible", "gross_royalty_cents": 100000003},
        {"mode": "s21a_royalty_deeming", "governing_date": "2008-04-01", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 100000003, "entity_type": "unincorporated"},
        {"mode": "s21a_royalty_deeming", "governing_date": "2018-03-31", "deeming_head": "s15_1_a_film_broadcast", "gross_royalty_cents": 200000001, "two_tiered_eligible": True},
        {"mode": "s21a_royalty_deeming", "governing_date": "2018-04-01", "deeming_head": "s15_1_a_film_broadcast", "gross_royalty_cents": 200000001, "two_tiered_eligible": True},
        {"mode": "s21a_royalty_deeming", "governing_date": "2018-06-28", "deeming_head": "s15_1_bb_performers_right_hk", "gross_royalty_cents": 100000000},
        {"mode": "s21a_royalty_deeming", "governing_date": "2018-06-29", "deeming_head": "s15_1_bb_performers_right_hk", "gross_royalty_cents": 100000000, "recipient_is_associate": True, "ip_previously_owned_in_hk": True},
        {"mode": "s21a_royalty_deeming", "governing_date": "2027-04-01", "deeming_head": "s15_1_b_ip_used_in_hk", "gross_royalty_cents": 0, "entity_type": "unincorporated"},
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_lean_parity_randomized(lean_bin: Path) -> None:
    rng = random.Random(451021)
    dates = [
        "1998-03-31",
        "1998-04-01",
        "2003-03-31",
        "2003-04-01",
        "2004-03-31",
        "2004-04-01",
        "2004-06-24",
        "2004-06-25",
        "2008-03-31",
        "2008-04-01",
        "2011-12-15",
        "2011-12-16",
        "2018-03-31",
        "2018-04-01",
        "2018-06-28",
        "2018-06-29",
        "2026-06-15",
        "2027-04-01",
    ]
    for _ in range(25):
        cat = rng.choice(IP_CATEGORIES)
        date = rng.choice(dates)
        cap_exp = rng.choice([0, 1, 999999, 100000003, rng.randint(1, 5 * 10**10)])
        use_bps = rng.choice([0, 3333, 5000, 7500, 10000])
        from_assoc = rng.choice([False, True])
        slb = rng.choice([False, True])
        safe = rng.choice([False, True])
        off = rng.choice([False, True])
        in_force = (
            cat in ("patent_right", "know_how")
            or (cat in ("copyright", "registered_design", "registered_trade_mark") and date >= "2011-12-16")
            or date >= "2018-06-29"
        )
        allowed = in_force and not (from_assoc or (slb and not safe) or off)
        qual = (cap_exp * use_bps) // 10000 if allowed else 0
        prior = rng.randint(0, qual) if qual > 0 else 0
        _assert_parity(
            lean_bin,
            {
                "mode": "ip_capital_deduction",
                "governing_date": date,
                "ip_category": cat,
                "capital_expenditure_cents": cap_exp,
                "chargeable_profits_use_bps": use_bps,
                "remaining_protection_years": rng.randint(1, 10),
                "purchased_from_associate": from_assoc,
                "sale_and_leaseback": slb,
                "s16ec5_end_user_safe_harbour_met": safe,
                "used_principally_outside_hk_by_other": off,
                "subsequent_disposal_proceeds_cents": rng.choice([0, rng.randint(1, 10**9)]),
                "prior_deductions_allowed_cents": prior,
            },
        )
        _assert_parity(
            lean_bin,
            {
                "mode": "s21a_royalty_deeming",
                "governing_date": date,
                "deeming_head": rng.choice(DEEMING_HEADS),
                "gross_royalty_cents": rng.choice([0, 1, 199999999, 200000000, 200000001, rng.randint(1, 5 * 10**10)]),
                "entity_type": rng.choice(ENTITY_TYPES),
                "recipient_is_associate": rng.choice([False, True]),
                "ip_previously_owned_in_hk": rng.choice([False, True]),
                "two_tiered_eligible": rng.choice([False, True]),
            },
        )


@pytest.mark.parametrize(
    "bad_args",
    [
        [SUBCOMMAND],
        [SUBCOMMAND, "unknown_mode"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-06-15"],
        [SUBCOMMAND, "ip_capital_deduction", " 2026-06-15", "patent_right", "100", "10000", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "ip_capital_deduction", "\u00a02026-06-15", "patent_right", "100", "10000", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-02-29", "patent_right", "100", "10000", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-06-15", "patent_right", "1_000", "10000", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-06-15", "patent_right", "100", "10000", "5", "0", "0", "0", "0", "100", "101"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-06-15", "trade_secret", "100", "10000", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "ip_capital_deduction", "2026-06-15", "patent_right", "100", "10001", "5", "0", "0", "0", "0", "0", "0"],
        [SUBCOMMAND, "s21a_royalty_deeming", "2026-06-15", "bad_head", "100", "corporation", "0", "0", "0"],
        [SUBCOMMAND, "s21a_royalty_deeming", "2026-06-15", "s15_1_b_ip_used_in_hk", "100", "trust", "0", "0", "0"],
        [SUBCOMMAND, "s21a_royalty_deeming", "2026-06-15", "s15_1_b_ip_used_in_hk", "100", "corporation", "yes", "0", "0"],
    ],
)
def test_lean_cli_rejects_bad_inputs_with_json_error(lean_bin: Path, bad_args: list[str]) -> None:
    code, body = _run_lean(lean_bin, bad_args)
    assert code == 1
    assert body["ok"] is False
    assert isinstance(body["error"], str) and body["error"]
