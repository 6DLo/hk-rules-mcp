"""Python-vs-Lean 4.36.0 differential parity for Cap. 116 progressive rates (#78).

Compares the whole `hk_property_rates_eval` output (every field except the Python-only
`fact_provenance`, `lean_theorem_kinds` and `schedule_*` coverage fields, #142) with `hk-rules rates ...` across the band
boundaries, odd-cent remainders, every tenement / exemption combination, both Government-rent
settings, and the first and last day of every pinned concession row in `facts/cap116_rates.json`.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap116_rates import DOMESTIC_EXEMPTIONS, LEAN_THEOREMS, TENEMENT_TYPES

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = "hk_property_rates_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
COVERED_UNTIL = "2027-03-31"


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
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
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "rates", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, tenement: str, rv: int, q_date: str, exemption: str, gov: bool) -> None:
    py = execute_tool(
        TOOL,
        {
            "tenement_type": tenement,
            "annual_rateable_value_cents": rv,
            "quarter_start_date": q_date,
            "domestic_exemption_category": exemption,
            "include_government_rent_3pct": gov,
        },
    )
    code, lean = _run_lean(binary, [tenement, str(rv), q_date, exemption, "1" if gov else "0"])
    assert code == 0, lean
    # The coverage guard runs in the Python tool layer. Past `covered_until` it lowers the tier, and that is the
    # only modelled field allowed to differ from Lean: every amount and regime field must still match.
    covered = q_date <= COVERED_UNTIL
    assert py["schedule_covered_until"] == COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in py) is (not covered)
    assert py["verification_tier"] == ("tier3_lean4_proved" if covered else "tier1_official_vectors")
    expected = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    expected["verification_tier"] = "tier3_lean4_proved"
    assert lean == expected, (tenement, rv, q_date, exemption, gov)


def _schedule_probe_dates() -> list[str]:
    facts = json.loads((REPO_ROOT / "facts" / "cap116_rates.json").read_text(encoding="utf-8"))
    dates: set[str] = {"2024-12-31", "2025-01-01"}
    for row in facts["quarterly_concessions"]:
        start = dt.date.fromisoformat(row["start_date"])
        end = dt.date.fromisoformat(row["end_date"])
        dates.update({start.isoformat(), end.isoformat(), (end + dt.timedelta(days=1)).isoformat()})
    dates.add("2030-01-01")
    return sorted(dates)


RV_SWEEP = sorted(
    {
        base + rem
        for base in (0, 1_000_000, 55_000_000, 80_000_000, 120_000_000)
        for rem in (0, 1, 19, 50, 99)
    }
    | {1, 54_999_999, 55_000_001, 79_999_999, 80_000_001, 2_400_000, 10_000_000_000}
)


def test_cap116_tier3_metadata() -> None:
    res = execute_tool(
        TOOL,
        {"tenement_type": "domestic", "annual_rateable_value_cents": 80_000_000, "quarter_start_date": "2026-07-01"},
    )
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    import sys

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import lean_audit  # noqa: E402

    checks = lean_audit.render_checks_lean()
    for name in LEAN_THEOREMS:
        assert f"#print axioms {name}\n" in checks


def test_cap116_rates_parity_rv_sweep(lean_bin: Path) -> None:
    for rv in RV_SWEEP:
        for tenement in TENEMENT_TYPES:
            for gov in (False, True):
                for q_date in ("2024-12-31", "2025-01-01", "2026-04-01", "2026-10-01"):
                    _assert_parity(lean_bin, tenement, rv, q_date, "none", gov)


def test_cap116_rates_parity_schedule_and_exemptions(lean_bin: Path) -> None:
    for q_date in _schedule_probe_dates():
        for tenement in TENEMENT_TYPES:
            for exemption in DOMESTIC_EXEMPTIONS:
                for gov in (False, True):
                    for rv in (2_400_000, 55_000_019, 120_000_099):
                        _assert_parity(lean_bin, tenement, rv, q_date, exemption, gov)


@pytest.mark.parametrize(
    "args",
    [
        ["domestic", "100", "2024-03-31", "none", "0"],  # before the pinned schedule
        ["domestic", "100", "2026-02-29", "none", "0"],  # not a calendar date
        ["domestic", "100", "2026-4-01", "none", "0"],  # not zero-padded
        ["domestic", "100", "2101-01-01", "none", "0"],  # year out of range
        ["office", "100", "2026-04-01", "none", "0"],  # unknown tenement type
        ["domestic", "100", "2026-04-01", "village_house", "0"],  # unknown exemption
        ["domestic", "-1", "2026-04-01", "none", "0"],  # negative RV
        ["domestic", "1_000", "2026-04-01", "none", "0"],  # non-digit RV
        ["domestic", "100", "2026-04-01", "none", "yes"],  # non-binary Government-rent flag
    ],
)
def test_cap116_rates_lean_fails_closed(lean_bin: Path, args: list[str]) -> None:
    code, out = _run_lean(lean_bin, args)
    assert code == 1
    assert out["ok"] is False
    assert out["error"]


@pytest.mark.parametrize(
    "q_date",
    ["2024-03-31", "2026-02-29", "2026-4-01", "2101-01-01"],
)
def test_cap116_rates_python_rejects_same_dates(q_date: str) -> None:
    with pytest.raises(ValueError):
        execute_tool(
            TOOL,
            {"tenement_type": "domestic", "annual_rateable_value_cents": 100, "quarter_start_date": q_date},
        )
