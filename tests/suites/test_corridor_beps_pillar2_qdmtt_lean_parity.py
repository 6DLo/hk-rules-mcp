"""Differential parity oracle comparing Python `corridor_beps_pillar2_qdmtt` against Lean 4 `hk-rules`."""

from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402
from hk_rules_mcp.rules import corridor_beps_pillar2_qdmtt  # noqa: E402
from tests.test_lean_parity import invoke_lean, resolve_binary  # noqa: E402


def _has_lean_binary() -> bool:
    try:
        resolve_binary()
        return True
    except FileNotFoundError:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise
        return False


pytestmark = pytest.mark.skipif(
    not _has_lean_binary(),
    reason="Lean binary not built (fast Python-only mode); set HK_RULES_REQUIRE_LEAN=1 in Lean CI.",
)


def _opt_arg(val: Any) -> str:
    return "-" if val is None else str(val)


def _bool_arg(val: bool) -> str:
    return "true" if val else "false"


def _leg_to_cli(leg: dict[str, Any], *, is_hk: bool) -> list[str]:
    if is_hk:
        inc = leg["net_globe_income_hkd_cents"]
        tax = leg["adjusted_covered_taxes_hkd_cents"]
        pay = leg.get("eligible_payroll_hkd_cents", 0)
        ast = leg.get("eligible_tangible_assets_hkd_cents", 0)
        pbt_loc = leg.get("cbcr_profit_before_tax_hkd_cents")
        simp_tax = leg.get("cbcr_simplified_covered_taxes_hkd_cents")
    else:
        inc = leg["net_globe_income_cents"]
        tax = leg["adjusted_covered_taxes_cents"]
        pay = leg.get("eligible_payroll_cents", 0)
        ast = leg.get("eligible_tangible_assets_cents", 0)
        pbt_loc = leg.get("cbcr_profit_before_tax_cents")
        simp_tax = leg.get("cbcr_simplified_covered_taxes_cents")
    return [
        str(inc),
        str(tax),
        str(pay),
        str(ast),
        _bool_arg(bool(leg.get("cbcr_safe_harbour_elected", False))),
        _opt_arg(leg.get("cbcr_revenue_eur_cents")),
        _opt_arg(leg.get("cbcr_profit_before_tax_eur_cents")),
        _opt_arg(pbt_loc),
        _opt_arg(simp_tax),
    ]


def _payload_to_cli(payload: dict[str, Any]) -> list[str]:
    revs = ",".join(str(x) for x in payload["preceding_4yr_consolidated_revenues_eur_cents"])
    return [
        "corridor-beps-pillar2-qdmtt",
        str(payload["fiscal_year_start_date"]),
        revs,
        _bool_arg(bool(payload.get("is_multinational_group", True))),
        _bool_arg(bool(payload.get("is_transition_year", False))),
        str(payload.get("fiscal_year_months", 12)),
        str(payload.get("upe_jurisdiction", "OTHER")),
        str(payload.get("upe_statutory_cit_rate_bps", 0)),
        *_leg_to_cli(payload["hk"], is_hk=True),
        *_leg_to_cli(payload["sg"], is_hk=False),
        *_leg_to_cli(payload["uk"], is_hk=False),
        *_leg_to_cli(payload["ie"], is_hk=False),
    ]


def _strip_python_only(receipt: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in receipt.items() if k not in {"fact_provenance", "lean_theorem_kinds"}}
    pj = {}
    for code, leg in receipt["per_jurisdiction"].items():
        pj[code] = {k: v for k, v in leg.items() if k not in {"fact_provenance", "lean_theorem_kinds"}}
    out["per_jurisdiction"] = pj
    return out


def _assert_parity(payload: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool("hk_corridor_pillar2_qdmtt_eval", payload)
    lean_res = invoke_lean(_payload_to_cli(payload))
    assert _strip_python_only(py_res) == lean_res
    assert py_res["verification_tier"] == "tier3_lean4_proved"
    assert py_res["lean_theorems"] == list(corridor_beps_pillar2_qdmtt.LEAN_THEOREMS)
    assert py_res.get("lean_theorem_kinds")
    if payload.get("is_multinational_group", True):
        assert py_res["per_jurisdiction"]["HK"]["verification_tier"] == "tier3_lean4_proved"
        assert py_res["per_jurisdiction"]["HK"].get("lean_theorems")
        assert py_res["per_jurisdiction"]["HK"].get("lean_theorem_kinds")
    else:
        assert py_res["per_jurisdiction"]["HK"]["verification_tier"] == "tier2_boundary_swept"
        assert "lean_theorems" not in py_res["per_jurisdiction"]["HK"]
        assert "lean_theorem_kinds" not in py_res["per_jurisdiction"]["HK"]
    return py_res


def _base_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "fiscal_year_start_date": "2025-01-01",
        "preceding_4yr_consolidated_revenues_eur_cents": [80_000_000_000, 80_000_000_000, 0, 0],
        "is_multinational_group": True,
        "is_transition_year": False,
        "fiscal_year_months": 12,
        "upe_jurisdiction": "OTHER",
        "upe_statutory_cit_rate_bps": 0,
        "hk": {"net_globe_income_hkd_cents": 1_000_000_000, "adjusted_covered_taxes_hkd_cents": 100_000_000},
        "sg": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
        "uk": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
        "ie": {"net_globe_income_cents": 1_000_000_000, "adjusted_covered_taxes_cents": 100_000_000},
    }
    payload.update(overrides)
    return payload


def _invoke_lean_raw(args: list[str]) -> subprocess.CompletedProcess[str]:
    binary = resolve_binary()
    return subprocess.run(
        [str(binary), *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )


def _assert_lean_rejected(args: list[str]) -> None:
    proc = _invoke_lean_raw(args)
    assert proc.returncode == 1, f"Expected rc=1 for {args}, got {proc.returncode}: {proc.stdout}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False


def test_suite_vectors_parity() -> None:
    suite_path = REPO_ROOT / "vectors" / "suites" / "corridor_beps_pillar2_qdmtt.json"
    suite = json.loads(suite_path.read_text(encoding="utf-8"))
    assert len(suite["vectors"]) >= 4
    for vec in suite["vectors"]:
        _assert_parity(vec["input"])


@pytest.mark.parametrize(
    "fy_start",
    [
        "2022-12-31",
        "2023-12-30",
        "2023-12-31",
        "2024-01-01",
        "2024-12-30",
        "2024-12-31",
        "2025-01-01",
        "2025-12-31",
        "2026-01-01",
        "2027-01-01",
        "2032-01-01",
        "2033-01-01",
        "2040-06-15",
    ],
)
def test_commencement_sbie_and_utpr_cliffs_parity(fy_start: str) -> None:
    for is_mne in (True, False):
        for is_trans in (False, True):
            _assert_parity(
                _base_payload(
                    fiscal_year_start_date=fy_start,
                    is_multinational_group=is_mne,
                    is_transition_year=is_trans,
                    upe_jurisdiction="UK",
                    upe_statutory_cit_rate_bps=2000,
                )
            )


def test_revenue_cbcr_utpr_and_domestic_cliffs_parity() -> None:
    # EUR 750M 2-of-4 cliff
    for rev2 in (74_999_999_999, 75_000_000_000, 75_000_000_001):
        _assert_parity(
            _base_payload(preceding_4yr_consolidated_revenues_eur_cents=[75_000_000_000, rev2, 0, 0])
        )

    # UTPR safe harbour rate/months cliffs across all UPE jurisdictions
    for upe in ("HK", "SG", "UK", "IE", "OTHER"):
        for fy_months in (1, 12, 13, 18):
            for cit_bps in (0, 1999, 2000, 2001, 10000):
                _assert_parity(
                    _base_payload(
                        fiscal_year_start_date="2025-12-31",
                        fiscal_year_months=fy_months,
                        upe_jurisdiction=upe,
                        upe_statutory_cit_rate_bps=cit_bps,
                    )
                )

    # CbCR De Minimis, Simplified ETR (15%/16%/17%), and Routine Profits cliffs
    for fy_start, tax_vals in (
        ("2023-12-31", (1_499_999, 1_500_000, 1_500_001)),
        ("2024-01-01", (1_499_999, 1_500_000, 1_500_001)),
        ("2025-01-01", (1_599_999, 1_600_000, 1_600_001)),
        ("2026-01-01", (1_699_999, 1_700_000, 1_700_001)),
    ):
        for tax in tax_vals:
            _assert_parity(
                _base_payload(
                    fiscal_year_start_date=fy_start,
                    uk={
                        "net_globe_income_cents": 10_000_000,
                        "adjusted_covered_taxes_cents": tax,
                        "cbcr_safe_harbour_elected": True,
                        "cbcr_revenue_eur_cents": 1_000_000_000,
                        "cbcr_profit_before_tax_eur_cents": 99_999_999,
                        "cbcr_profit_before_tax_cents": 10_000_000,
                        "cbcr_simplified_covered_taxes_cents": tax,
                    },
                )
            )


def test_randomized_differential_fuzz_parity() -> None:
    rng = random.Random(20261225)
    years = [2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, 2038]
    upes = ["HK", "SG", "UK", "IE", "OTHER"]

    def rand_leg(*, is_hk: bool) -> dict[str, Any]:
        inc = rng.choice([-5_000_000, 0, 1, 10_000_000, 50_000_000_000, rng.randint(-10**12, 10**12)])
        tax = rng.choice([0, 1, 1_500_000, rng.randint(0, 10**11)])
        pay = rng.choice([0, 10_000_000, rng.randint(0, 10**11)])
        ast = rng.choice([0, 5_000_000, rng.randint(0, 10**11)])
        elected = rng.choice([False, True])
        if is_hk:
            d: dict[str, Any] = {
                "net_globe_income_hkd_cents": inc,
                "adjusted_covered_taxes_hkd_cents": tax,
                "eligible_payroll_hkd_cents": pay,
                "eligible_tangible_assets_hkd_cents": ast,
                "cbcr_safe_harbour_elected": elected,
            }
            if elected:
                d.update(
                    {
                        "cbcr_revenue_eur_cents": rng.choice([0, 999_999_999, 1_000_000_000, 5_000_000_000]),
                        "cbcr_profit_before_tax_eur_cents": rng.choice([-100, 99_999_999, 100_000_000, 500_000_000]),
                        "cbcr_profit_before_tax_hkd_cents": rng.choice([-100, 0, 1_000_000, 10_000_000]),
                        "cbcr_simplified_covered_taxes_hkd_cents": rng.choice([0, 160_000, 1_700_000, 5_000_000]),
                    }
                )
            return d
        d = {
            "net_globe_income_cents": inc,
            "adjusted_covered_taxes_cents": tax,
            "eligible_payroll_cents": pay,
            "eligible_tangible_assets_cents": ast,
            "cbcr_safe_harbour_elected": elected,
        }
        if elected:
            d.update(
                {
                    "cbcr_revenue_eur_cents": rng.choice([0, 999_999_999, 1_000_000_000, 5_000_000_000]),
                    "cbcr_profit_before_tax_eur_cents": rng.choice([-100, 99_999_999, 100_000_000, 500_000_000]),
                    "cbcr_profit_before_tax_cents": rng.choice([-100, 0, 1_000_000, 10_000_000]),
                    "cbcr_simplified_covered_taxes_cents": rng.choice([0, 160_000, 1_700_000, 5_000_000]),
                }
            )
        return d

    for _ in range(120):
        y = rng.choice(years)
        fy_start = f"{y}-12-31" if y == 2023 and rng.random() < 0.7 else f"{y}-{rng.randint(1,12):02d}-{rng.randint(1,28):02d}"
        revs = [
            rng.choice([0, 74_999_999_999, 75_000_000_000, 90_000_000_000, rng.randint(0, 10**12)])
            for _ in range(4)
        ]
        payload = {
            "fiscal_year_start_date": fy_start,
            "preceding_4yr_consolidated_revenues_eur_cents": revs,
            "is_multinational_group": rng.choice([True, False]),
            "is_transition_year": rng.choice([True, False]),
            "fiscal_year_months": rng.randint(1, 18),
            "upe_jurisdiction": rng.choice(upes),
            "upe_statutory_cit_rate_bps": rng.choice([0, 1500, 1999, 2000, 2100, 10000]),
            "hk": rand_leg(is_hk=True),
            "sg": rand_leg(is_hk=False),
            "uk": rand_leg(is_hk=False),
            "ie": rand_leg(is_hk=False),
        }
        _assert_parity(payload)


def test_negative_parity_strict_cli_and_python_validation() -> None:
    good = _payload_to_cli(_base_payload())

    # Wrong arity
    _assert_lean_rejected(good[:-1])
    _assert_lean_rejected([*good, "extra"])
    _assert_lean_rejected(["corridor-beps-pillar2-qdmtt"])

    # Whitespace-padded & malformed dates (Lean strictly rejects whitespace-padded dates too)
    for bad_date in (" 2025-01-01", "2025-01-01 ", "2025-1-1", "2025-02-30", "1899-12-31", "2101-01-01", "not-a-date"):
        bad = list(good)
        bad[1] = bad_date
        _assert_lean_rejected(bad)
    for bad_date in ("2025-1-1", "2025-02-30", "1899-12-31", "2101-01-01", "not-a-date"):
        with pytest.raises(ValueError):
            execute_tool("hk_corridor_pillar2_qdmtt_eval", _base_payload(fiscal_year_start_date=bad_date))

    # Wrong rev4 list length & leading zeros & whitespace
    for bad_rev in ("80000000000", "0,0,0", "0,0,0,0,0", "00,0,0,0", "010,0,0,0", " 0,0,0,0", "0,0,0,1000000000000001"):
        bad = list(good)
        bad[2] = bad_rev
        _assert_lean_rejected(bad)
    for bad_rev_list in ([80_000_000_000], [0, 0, 0], [0, 0, 0, 0, 0], [0, 0, 0, 10**15 + 1]):
        with pytest.raises(ValueError):
            execute_tool(
                "hk_corridor_pillar2_qdmtt_eval",
                _base_payload(preceding_4yr_consolidated_revenues_eur_cents=bad_rev_list),
            )

    # Whitespace-padded bools, enums, ints, leading-zero ints, out-of-range bounds
    for idx, bad_vals in (
        (3, (" true", "true ", "1", "yes", "True")),
        (4, (" false", "false ", "0", "False")),
        (5, ("0", "19", "012", " 12", "12 ", "00")),
        (6, (" UK", "UK ", "US", "hk", "")),
        (7, ("10001", "00", "010", " 0", "0 ", "-1")),
        # HK leg start at index 8 (inc, tax, pay, ast, cbcrEl, cbcrRev, cbcrPbtEur, cbcrPbtLoc, cbcrTax)
        (8, ("-0", "-01", "00", "010", "+10", " 10", "10 ", str(10**15 + 1), str(-(10**15 + 1)))),
        (9, ("-1", "00", "010", " 0", str(10**15 + 1))),
        (12, (" true", "false ", "1")),
        # Optional CbCR sentinel: reject padded "-", "none"
        (13, (" -", "- ", "none", "None", "null", "00", "010")),
        (14, (" -", "- ", "none", "-0", "-01")),
    ):
        for val in bad_vals:
            bad = list(good)
            bad[idx] = val
            _assert_lean_rejected(bad)

    # Out-of-range bounds in Python
    for bad_payload in (
        _base_payload(fiscal_year_months=0),
        _base_payload(fiscal_year_months=19),
        _base_payload(upe_jurisdiction="US"),
        _base_payload(upe_statutory_cit_rate_bps=10_001),
        _base_payload(
            hk={
                "net_globe_income_hkd_cents": 1_000_000,
                "adjusted_covered_taxes_hkd_cents": 100_000,
                "cbcr_safe_harbour_elected": True,
            }
        ),
        _base_payload(
            sg={
                "net_globe_income_cents": 1_000_000,
                "adjusted_covered_taxes_cents": 100_000,
                "cbcr_safe_harbour_elected": True,
            }
        ),
    ):
        with pytest.raises(ValueError):
            execute_tool("hk_corridor_pillar2_qdmtt_eval", bad_payload)

    # Missing CbCR fields when elected in active window must fail in Lean too
    for leg_offset, cbcr_flag_idx in ((8, 12), (17, 21), (26, 30), (35, 39)):
        bad = list(good)
        bad[cbcr_flag_idx] = "true"
        _assert_lean_rejected(bad)
        assert bad[leg_offset] == "1000000000"

    # 2023-12-31 / 2024-01-01 commencement split for missing CbCR fields:
    # UK/IE commenced 2023-12-31 (reject missing), HK/SG pre-commencement until 2025-01-01 (accept)
    for fy_split in ("2023-12-31", "2024-01-01"):
        split_base = _payload_to_cli(_base_payload(fiscal_year_start_date=fy_split))
        for cbcr_flag_idx in (12, 21):  # HK, SG
            ok_args = list(split_base)
            ok_args[cbcr_flag_idx] = "true"
            assert invoke_lean(ok_args)["ok"] is True
        for cbcr_flag_idx in (30, 39):  # UK, IE
            bad_args = list(split_base)
            bad_args[cbcr_flag_idx] = "true"
            _assert_lean_rejected(bad_args)
    pre_2023 = _payload_to_cli(_base_payload(fiscal_year_start_date="2023-12-30"))
    for cbcr_flag_idx in (12, 21, 30, 39):
        ok_args = list(pre_2023)
        ok_args[cbcr_flag_idx] = "true"
        assert invoke_lean(ok_args)["ok"] is True
