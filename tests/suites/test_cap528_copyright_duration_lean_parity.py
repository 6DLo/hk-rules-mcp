"""Python-vs-Lean 4.36.0 differential parity for Cap. 528 copyright duration (#375)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap528_copyright_duration import (
    AUTHORSHIPS,
    COPYRIGHT_CLASSES,
    LEAN_THEOREMS,
    NOTES,
    REASONS,
    RULE_BASIS,
    TRANSMISSION_TYPES,
    WORK_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap528_copyright_eval"
# Prose looked up from the codes that both sides must agree on, and Python-side provenance.
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds", "notes", "not_determined_explanation"}
CLI_ORDER = (
    "work_type",
    "as_of_date",
    "made_date",
    "copyright_class",
    "authorship",
    "last_known_death_date",
    "identity_first_known_date",
    "first_made_available_date",
    "first_act_unlisted",
    "first_published_date",
    "film_arranger_dead_at_commencement",
    "original_transmission_type",
    "original_transmission_date",
)
CLI_DEFAULTS = {"copyright_class": "ordinary", "first_act_unlisted": False}


# Same-day and same-year boundaries that random dates rarely hit.
EDGE_CASES: list[dict[str, Any]] = [
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "1950-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1970-06-01",
        "first_made_available_date": "1970-06-01",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "1930-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1990-01-01",
        "identity_first_known_date": "1981-12-31",
        "first_made_available_date": "1931-01-01",
        "first_published_date": "1931-01-01",
    },
    {
        "work_type": "engraving",
        "as_of_date": "2026-12-26",
        "made_date": "1950-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1970-06-01",
        "first_published_date": "1970-06-01",
    },
    {
        "work_type": "film",
        "as_of_date": "2026-12-26",
        "made_date": "1979-01-01",
        "authorship": "unknown",
        "first_published_date": "1980-01-01",
    },
    {
        "work_type": "broadcast",
        "as_of_date": "2030-12-31",
        "made_date": "2030-12-31",
        "original_transmission_type": "broadcast",
        "original_transmission_date": "1980-01-01",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "1940-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1950-01-01",
        "identity_first_known_date": "1997-06-26",
        "first_made_available_date": "1980-01-01",
        "first_published_date": "1980-01-01",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "2010-01-01",
        "authorship": "all_known",
        "last_known_death_date": "2010-01-01",
    },
    {
        "work_type": "film",
        "as_of_date": "2026-12-26",
        "made_date": "1974-01-01",
        "authorship": "all_known",
        "last_known_death_date": "2000-01-01",
        "identity_first_known_date": "2024-12-31",
        "first_published_date": "1974-05-01",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "1970-01-01",
        "authorship": "unknown",
        "first_made_available_date": "never",
        "first_published_date": "never",
    },
    {
        "work_type": "film",
        "as_of_date": "2026-12-26",
        "made_date": "1974-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1985-01-01",
        "identity_first_known_date": "1997-06-26",
        "first_published_date": "1980-05-01",
    },
    {
        "work_type": "film",
        "as_of_date": "2026-12-26",
        "made_date": "1974-01-01",
        "authorship": "all_known",
        "last_known_death_date": "1985-01-01",
        "identity_first_known_date": "2025-01-01",
        "first_published_date": "1974-05-01",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "1955-01-01",
        "authorship": "unknown",
        "first_made_available_date": "2005-01-01",
        "first_published_date": "never",
    },
    {
        "work_type": "literary_dramatic_musical",
        "as_of_date": "2026-12-26",
        "made_date": "2000-01-01",
        "authorship": "unknown",
        "first_made_available_date": "2023-06-01",
        "first_act_unlisted": True,
    },
    {
        "work_type": "sound_recording",
        "as_of_date": "2026-12-26",
        "made_date": "2005-01-01",
        "first_made_available_date": "2023-06-01",
        "first_act_unlisted": True,
    },
]


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    bin_dir = REPO_ROOT / ".lake" / "build" / "bin"
    for cand in (bin_dir / "hk-rules.exe", bin_dir / "hk-rules"):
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


def _cli_args(case: dict[str, Any]) -> list[str]:
    assert set(case) <= set(CLI_ORDER)
    values = [case.get(key, CLI_DEFAULTS.get(key)) for key in CLI_ORDER]
    return ["-" if v is None else str(int(v)) if isinstance(v, bool) else str(v) for v in values]


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap528-copyright", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, case: dict[str, Any]) -> dict[str, Any] | None:
    """Same receipt, or both sides reject. Returns the Python receipt."""
    code, lean = _run_lean(binary, _cli_args(case))
    try:
        py = execute_tool(TOOL, case)
    except ValueError as exc:
        assert (code, lean["ok"]) == (1, False), (case, str(exc), lean)
        return None
    assert code == 0, (case, lean)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case
    return py


def test_cited_theorems_are_general_properties() -> None:
    assert len(LEAN_THEOREMS) == len(set(LEAN_THEOREMS)) == 20
    assert {LEAN_THEOREM_KINDS[name] for name in LEAN_THEOREMS} == {GENERAL_PROPERTY}


def test_vectors_and_random_cases_lean_parity(lean_bin: Path) -> None:
    """Dates cluster on both sides of every cut-off day; each rule, reason and note must occur."""
    rng = random.Random(528)
    made_days = (
        "1912-06-30 1912-07-01 1930-05-05 1946-03-03 1965-01-01 1972-12-11 1972-12-12 1972-12-31 1973-01-01 "
        "1980-06-06 1994-03-10 1994-03-11 1997-06-26 1997-06-27 1998-01-01 2010-10-10 2061-01-01"
    ).split()
    later_days = (
        "1931-01-01 1946-12-31 1947-01-01 1972-12-11 1972-12-12 1980-06-06 1985-01-01 1994-03-10 1994-03-11 "
        "1997-06-26 1997-06-27 2005-01-01 2023-04-30 2023-05-01 2047-12-31 2048-01-01 2061-01-01"
    ).split()

    def maybe(*values: Any, missing: int = 1) -> Any:
        return rng.choice([*values, *[None] * missing])

    doc = json.loads((REPO_ROOT / "vectors/suites/cap528_copyright_duration.json").read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = [vec["input"] for vec in doc["vectors"]] + EDGE_CASES
    for _ in range(3000):
        work_type = rng.choice(WORK_TYPES)
        made = rng.choice(made_days)
        after = [d for d in later_days if d >= made]
        case = {
            "work_type": work_type,
            "as_of_date": rng.choice(["2026-12-26", "2062-01-01", "2062-01-01", "2097-12-31", "2098-01-01"]),
            "made_date": made if rng.random() < 0.97 else None,
            "copyright_class": rng.choice(COPYRIGHT_CLASSES) if rng.random() < 0.03 else "ordinary",
            "authorship": maybe(*AUTHORSHIPS, "all_known"),
            "last_known_death_date": maybe("alive", *rng.sample(later_days, 6)),
            "identity_first_known_date": rng.choice(after) if rng.random() < 0.25 else None,
            "first_made_available_date": maybe("never", *rng.sample(after, min(5, len(after)))),
            "first_act_unlisted": rng.random() < 0.2,
            "first_published_date": maybe("never", "never", *rng.sample(after, min(3, len(after)))),
            "film_arranger_dead_at_commencement": maybe(True, False),
        }
        # Most cases should be answered, so usually put the first release no later than publication.
        published, available = case["first_published_date"], case["first_made_available_date"]
        if published not in (None, "never") and (available == "never" or (available or "") > published):
            case["first_made_available_date"] = published if rng.random() < 0.95 else available
        if work_type in TRANSMISSION_TYPES and rng.random() < 0.7:
            case["original_transmission_type"] = rng.choice(TRANSMISSION_TYPES)
            case["original_transmission_date"] = rng.choice(
                [d for d in later_days if d <= made] or ["1912-01-01"]
            )
        cases.append({k: v for k, v in case.items() if v is not None})
    with ThreadPoolExecutor(max_workers=6) as pool:
        receipts = [res for res in pool.map(lambda case: _assert_parity(lean_bin, case), cases) if res is not None]
    seen = {code for res in receipts for code in (res["rule_applied"], res["not_determined_reason"], *res["note_codes"])}
    missing_codes = (set(RULE_BASIS) | set(REASONS) | set(NOTES)) - seen
    assert not missing_codes
    assert len(cases) // 2 < len(receipts) < len(cases)


@pytest.mark.parametrize(
    ("index", "bad"),
    [
        (0, "song"),
        (0, "-"),
        (1, "1997-06-26"),
        (1, " 2026-12-26"),
        (2, "2005-02-29"),
        (2, "2005-1-01"),
        (2, "2005_01-01"),
        (2, "2027-01-01"),
        (3, "-"),
        (4, "None"),
        (5, "never"),
        (7, "alive"),
        (8, "true"),
        (9, "2004-12-31"),
        (10, "2"),
        (11, "broadcast"),
        (12, "2004-01-01"),
    ],
)
def test_cli_rejects_malformed_arguments(lean_bin: Path, index: int, bad: str) -> None:
    args = _cli_args(
        {
            "work_type": "literary_dramatic_musical",
            "as_of_date": "2026-12-26",
            "made_date": "2005-01-01",
            "authorship": "all_known",
            "last_known_death_date": "2020-01-01",
        }
    )
    assert _run_lean(lean_bin, args)[0] == 0
    args[index] = bad
    assert _run_lean(lean_bin, args) == (1, {"ok": False, "error": _run_lean(lean_bin, args)[1]["error"]})
    assert _run_lean(lean_bin, args[:-1])[0] == 1
