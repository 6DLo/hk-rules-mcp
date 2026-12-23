"""Python-vs-Lean 4.36.0 differential parity for the Cap. 91 / 91B legal aid means test (#147).

Compares the whole `hk_legal_aid_means_eval` output (every field except the Python-only
`fact_provenance`, `lean_theorem_kinds`, and `schedule_*` coverage fields, #166) with `hk-rules legal-aid ...`.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
from itertools import product
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap91_legal_aid_means import FORUMS, LEAN_THEOREMS, MAX_CAPITAL_BOUND, SIGNED_INCOME_BOUND

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOL = "hk_legal_aid_means_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
COVERED_UNTIL = "2027-12-03"

# CLI argument order, with the value used when a case does not set the field.
DEFAULTS: dict[str, Any] = {
    "application_date": "2026-12-04",
    "applicant_age": 40,
    "forum": "district_court",
    "is_slas_covered_proceeding": True,
    "is_hk_resident": True,
    "primary_dwelling_equity_cents": 0,
    "applicant_monthly_disposable_income_cents": 0,
    "applicant_disposable_capital_excl_primary_home_cents": 0,
    "has_spouse": False,
    "spouse_has_contrary_interest": False,
    "living_separate_and_apart": False,
    "spouse_monthly_disposable_income_cents": 0,
    "spouse_disposable_capital_excl_primary_home_cents": 0,
}
SCHEDULES = {
    "2026-03-27": (45_232_000, 226_160_000),
    "2026-12-03": (45_232_000, 226_160_000),
    "2026-12-04": (46_137_000, 230_683_000),
    "2100-12-31": (46_137_000, 230_683_000),
}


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
        [str(binary), "legal-aid", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **case}
    assert merged.keys() == DEFAULTS.keys(), f"unknown field in {case}"
    return [str(int(v)) if isinstance(v, bool) else str(v) for v in merged.values()]


def _assert_parity(binary: Path, **case: Any) -> dict[str, Any]:
    merged = {**DEFAULTS, **case}
    py = execute_tool(TOOL, merged)
    code, lean = _run_lean(binary, _cli_args(case))
    assert code == 0, (case, lean)
    # The coverage guard runs in the Python tool layer. Past `covered_until` it lowers the tier, and that is the
    # only modelled field allowed to differ from Lean: every amount and regime field must still match.
    covered = merged["application_date"] <= COVERED_UNTIL
    assert py["schedule_covered_until"] == COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    assert ("schedule_coverage_warning" in py) is (not covered)
    assert py["verification_tier"] == ("tier3_lean4_proved" if covered else "tier1_official_vectors")
    expected = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    expected["verification_tier"] = "tier3_lean4_proved"
    assert lean == expected, case
    return py


def test_cap91_tier3_metadata() -> None:
    res = execute_tool(TOOL, DEFAULTS)
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in LEAN_THEOREMS)


def test_cap91_parity_on_vectors_and_published_examples(lean_bin: Path) -> None:
    vectors = REPO_ROOT / "vectors"
    cases = json.loads((vectors / "suites/cap91_legal_aid_means.json").read_text(encoding="utf-8"))["vectors"]
    for name in ("lad_means_test_examples.json", "lad_contribution_table.json"):
        cases += json.loads((vectors / "statute_oracle" / name).read_text(encoding="utf-8"))["examples"]
    for vec in cases:
        # The vectors rely on the tool's own default for this flag, which is False.
        _assert_parity(lean_bin, **{"is_slas_covered_proceeding": False, **vec["input"]})


def test_cap91_parity_at_every_limit_and_band_edge(lean_bin: Path) -> None:
    for date, (olas, slas) in SCHEDULES.items():
        edges = {olas * k // 8 for k in range(9)} | {slas}
        for resources in sorted({e + d for e in edges for d in (-1, 0, 1) if e + d >= 0}):
            # All capital; mostly income; and an applicant aged 60 whose disregard is fully used.
            _assert_parity(
                lean_bin, application_date=date, applicant_disposable_capital_excl_primary_home_cents=resources
            )
            _assert_parity(
                lean_bin,
                application_date=date,
                applicant_monthly_disposable_income_cents=resources // 12,
                applicant_disposable_capital_excl_primary_home_cents=resources % 12,
            )
            _assert_parity(
                lean_bin,
                application_date=date,
                applicant_age=60,
                applicant_disposable_capital_excl_primary_home_cents=resources + olas,
            )


def test_cap91_parity_age_disregard_edges(lean_bin: Path) -> None:
    for date, (olas, _) in SCHEDULES.items():
        for age in (0, 59, 60, 61, 150):
            for capital in (0, olas - 1, olas, olas + 1, 2 * olas, 2 * olas + 1):
                _assert_parity(
                    lean_bin,
                    application_date=date,
                    applicant_age=age,
                    applicant_monthly_disposable_income_cents=1,
                    applicant_disposable_capital_excl_primary_home_cents=capital,
                )


def test_cap91_parity_spouse_rules_and_negative_income(lean_bin: Path) -> None:
    for spouse, contrary, apart in product((False, True), repeat=3):
        for own, other in product((-500_000, 0, 1_500_000), repeat=2):
            _assert_parity(
                lean_bin,
                applicant_monthly_disposable_income_cents=own,
                applicant_disposable_capital_excl_primary_home_cents=2_000_000,
                has_spouse=spouse,
                spouse_has_contrary_interest=contrary,
                living_separate_and_apart=apart,
                spouse_monthly_disposable_income_cents=other,
                spouse_disposable_capital_excl_primary_home_cents=30_000_000,
            )


def test_cap91_parity_forums_and_slas_coverage(lean_bin: Path) -> None:
    for forum, covered, capital in product(FORUMS, (False, True), (5_000_000, 46_137_001, 230_683_001)):
        _assert_parity(
            lean_bin,
            forum=forum,
            is_slas_covered_proceeding=covered,
            applicant_disposable_capital_excl_primary_home_cents=capital,
        )


def test_cap91_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(91)
    incomes = (0, 1, 3_000_000, 20_000_000, SIGNED_INCOME_BOUND)
    capitals = (0, 6_000_000, 60_000_000, 300_000_000, MAX_CAPITAL_BOUND)
    schemes: set[str] = set()
    for _ in range(400):
        case = {
            "application_date": rng.choice(("2026-03-27", "2026-08-15", "2026-12-03", "2026-12-04", "2027-02-28")),
            "applicant_age": rng.choice((rng.randint(0, 150), 59, 60)),
            "forum": rng.choice(FORUMS),
            "primary_dwelling_equity_cents": rng.randint(0, rng.choice(capitals)),
        }
        for flag in (
            "is_slas_covered_proceeding",
            "is_hk_resident",
            "has_spouse",
            "spouse_has_contrary_interest",
            "living_separate_and_apart",
        ):
            case[flag] = rng.random() < 0.5
        for who in ("applicant", "spouse"):
            bound = rng.choice(incomes)
            case[f"{who}_monthly_disposable_income_cents"] = rng.randint(-bound, bound)
            case[f"{who}_disposable_capital_excl_primary_home_cents"] = rng.randint(0, rng.choice(capitals))
        schemes.add(_assert_parity(lean_bin, **case)["eligible_scheme"])
    assert schemes == {"olas", "slas", "ineligible"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("application_date", "2026-03-26"),  # before the first pinned schedule
        ("application_date", "2027-02-29"),  # not a calendar date
        ("application_date", "2101-01-01"),  # year out of range
        ("applicant_age", "151"),
        ("applicant_age", "-1"),
        ("applicant_age", "6_0"),
        ("forum", "magistrates_court"),
        ("is_slas_covered_proceeding", "true"),
        ("has_spouse", "2"),
        ("primary_dwelling_equity_cents", "-1"),
        ("applicant_monthly_disposable_income_cents", str(-SIGNED_INCOME_BOUND - 1)),
        ("applicant_monthly_disposable_income_cents", "--1"),
        ("applicant_disposable_capital_excl_primary_home_cents", str(MAX_CAPITAL_BOUND + 1)),
        ("spouse_monthly_disposable_income_cents", "1.5"),
        ("spouse_disposable_capital_excl_primary_home_cents", ""),
    ],
)
def test_cap91_lean_cli_fails_closed(lean_bin: Path, field: str, value: str) -> None:
    args = _cli_args({})
    args[list(DEFAULTS).index(field)] = value
    code, out = _run_lean(lean_bin, args)
    assert code == 1
    assert out["ok"] is False
    assert out["error"]


@pytest.mark.parametrize("date", ["2026-03-26", "2027-02-29", "2101-01-01"])
def test_cap91_python_rejects_the_same_dates(date: str) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, {**DEFAULTS, "application_date": date})
