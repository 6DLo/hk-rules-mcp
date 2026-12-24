"""Python-vs-Lean 4.36.0 differential parity for Cap. 73 Intestacy & Cap. 10 Small Estate (#298)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap73_intestacy_probate_gates import (
    DISTRIBUTION_LEAN_THEOREMS,
    SMALL_ESTATE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_intestacy_probate_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap73_intestacy_probate_gates.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}

SPOUSE_BASE: dict[str, Any] = {
    "mode": "distribution",
    "death_date": "2026-06-01",
    "residuary_estate_cents": 300_000_000,
    "inherits_under_law_outside_hong_kong": False,
    "spouse_or_issue_takes_under_will": False,
    "surviving_spouse": True,
    "personal_chattels_cents": 0,
    "surviving_parents": 0,
    "relatives": [],
}
SINGLE_BASE: dict[str, Any] = {
    k: v for k, v in SPOUSE_BASE.items() if k != "personal_chattels_cents"
} | {"surviving_spouse": False}
SMALL_BASE: dict[str, Any] = {
    "mode": "small_estate",
    "death_date": "2026-06-01",
    "estate_value_cents": 5_000_000,
    "money_only": True,
    "held_property_for_others": False,
}


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "1" if v else "0"


def _encode_relatives(relatives: list[dict[str, Any]]) -> str:
    if not relatives:
        return "-"
    parts: list[str] = []
    for r in relatives:
        if "relation" in r:
            kind, link = "r", r["relation"]
        else:
            kind, link = "p", str(r["child_of"])
        adult = _b(r["adult_or_married"]) if r["survived"] else "-"
        adv = str(r["advancement_cents"]) if "advancement_cents" in r else "-"
        parts.append(f"{r['id']}:{kind}:{link}:{_b(r['survived'])}:{adult}:{adv}")
    return ";".join(parts)


def _run_lean(binary: Path, case: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    if case["mode"] == "distribution":
        cmd = "cap73-distribution"
        chattels = str(case["personal_chattels_cents"]) if "personal_chattels_cents" in case else "-"
        gp = str(case["surviving_grandparents"]) if "surviving_grandparents" in case else "-"
        args = [
            case["death_date"],
            str(case["residuary_estate_cents"]),
            _b(case["inherits_under_law_outside_hong_kong"]),
            _b(case["spouse_or_issue_takes_under_will"]),
            _b(case["surviving_spouse"]),
            chattels,
            str(case["surviving_parents"]),
            gp,
            _encode_relatives(case["relatives"]),
        ]
    else:
        cmd = "cap10-small-estate"
        args = [
            case["death_date"],
            str(case["estate_value_cents"]),
            _b(case["money_only"]),
            _b(case["held_property_for_others"]),
        ]
    proc = subprocess.run(
        [str(binary), cmd, *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, case: dict[str, Any], label: str = "") -> dict[str, Any]:
    try:
        py_res = execute_tool(TOOL, case)
        py_ok = True
    except ValueError as exc:
        py_res = {"ok": False, "error": str(exc)}
        py_ok = False

    code, lean_res = _run_lean(binary, case)
    if py_ok:
        assert code == 0, f"Lean rejected valid case ({label}): {lean_res}"
        py_cmp = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
        lean_cmp = {k: v for k, v in lean_res.items() if k not in PYTHON_ONLY_KEYS}
        assert py_cmp == lean_cmp, f"Parity mismatch ({label}):\nPY={py_cmp}\nLN={lean_cmp}"
        if "verification_scope_note" in py_res:
            assert py_res["verification_tier"] == "tier1_official_vectors", label
            assert "lean_theorems" not in py_res, label
        else:
            assert py_res["verification_tier"] == "tier3_lean4_proved", label
            assert py_res["lean_theorems"], label
    else:
        assert code == 1 and lean_res.get("ok") is False and lean_res.get("error"), (
            f"Lean accepted invalid case ({label}): py={py_res}, ln={lean_res}"
        )
    return py_res


def _person(key: int, link: str | int, survived: bool = True, adult: bool = True, **more: Any) -> dict[str, Any]:
    rel = {"child_of": link} if isinstance(link, int) else {"relation": link}
    return {"id": key, **rel, "survived": survived, **({"adult_or_married": adult} if survived else {}), **more}


def test_cap73_theorems_are_all_general_properties() -> None:
    all_theorems = (*DISTRIBUTION_LEAN_THEOREMS, *SMALL_ESTATE_LEAN_THEOREMS)
    assert len(all_theorems) == len(set(all_theorems))
    for name in all_theorems:
        assert LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY, name


def test_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 13
    for v in vectors:
        _assert_parity(lean_bin, v["input"], label=v["id"])


@pytest.mark.parametrize(
    ("family", "net_sum"),
    [
        ({"relatives": [_person(1, "child")]}, 50_000_000),
        ({"surviving_parents": 1}, 100_000_000),
        ({"relatives": [_person(1, "whole_blood_sibling")]}, 100_000_000),
    ],
)
def test_net_sum_boundaries_parity(lean_bin: Path, family: dict[str, Any], net_sum: int) -> None:
    for chattels in (0, 1, 7_000_000):
        for extra in (-net_sum, 1 - net_sum, -1, 0, 1, 2, 3, 1_000_001):
            case = {
                **SPOUSE_BASE,
                **family,
                "personal_chattels_cents": chattels,
                "residuary_estate_cents": chattels + net_sum + extra,
            }
            _assert_parity(lean_bin, case, label=f"net={net_sum},ch={chattels},ex={extra}")


def test_hotchpot_and_unvested_step_down_parity(lean_bin: Path) -> None:
    cases = [
        # Exact equal share (no over-advance -> Tier 3)
        {**SINGLE_BASE, "residuary_estate_cents": 90_000_000,
         "relatives": [_person(1, "child", advancement_cents=45_000_000), _person(2, "child"), _person(3, "child")]},
        # Over-advanced single child (Tier 1 step-down)
        {**SINGLE_BASE, "residuary_estate_cents": 90_000_000,
         "relatives": [_person(1, "child", advancement_cents=45_000_002), _person(2, "child"), _person(3, "child")]},
        # Cascading hotchpot exclusion (2 children dropped -> Tier 1 step-down)
        {**SINGLE_BASE, "residuary_estate_cents": 90_000_000,
         "relatives": [
             _person(1, "child", advancement_cents=200_000_000),
             _person(2, "child", advancement_cents=100_000_000),
             _person(3, "child"),
         ]},
        # Fund exhausted by spouse net sum (gift makes no difference -> Tier 3)
        {**SPOUSE_BASE, "residuary_estate_cents": 50_000_000,
         "relatives": [_person(1, "child", advancement_cents=25_000_000), _person(2, "child")]},
        # Out-of-order minors to verify DFS order [20, 5, 30] vs input shares order [20, 30, 5] (Tier 1 step-down)
        {**SINGLE_BASE, "residuary_estate_cents": 100_000_000,
         "relatives": [
             _person(20, 10, adult=False),
             _person(10, "child", survived=False),
             _person(30, "child", adult=False),
             _person(5, 10, adult=False),
         ]},
        # Both over-advanced AND minor
        {**SINGLE_BASE, "residuary_estate_cents": 90_000_000,
         "relatives": [
             _person(1, "child", advancement_cents=200_000_000),
             _person(2, "child", adult=False),
             _person(3, "child"),
         ]},
        # Predeceased child with gift and multiple issue
        {**SINGLE_BASE, "residuary_estate_cents": 90_000_000,
         "relatives": [
             _person(1, "child", survived=False, advancement_cents=30_000_000),
             _person(2, 1),
             _person(3, 1),
             _person(4, "child"),
         ]},
    ]
    for idx, case in enumerate(cases):
        res = _assert_parity(lean_bin, case, label=f"hotchpot_{idx}")
        if idx == 4:
            share_ids = [s["id"] for s in res["shares"]]
            assert share_ids == [20, 30, 5], share_ids
            assert "): 20, 5, 30." in res["verification_scope_note"], res["verification_scope_note"]


def test_small_estate_boundaries_parity(lean_bin: Path) -> None:
    values = (0, 1, 4_999_999, 5_000_000, 5_000_001, 14_999_999, 15_000_000, 15_000_001, 10**15)
    dates = ("1997-06-29", "1997-06-30", "2006-02-10", "2006-02-11", "2026-06-01")
    for d in dates:
        for v in values:
            for m in (True, False):
                for h in (True, False):
                    case = {**SMALL_BASE, "death_date": d, "estate_value_cents": v,
                            "money_only": m, "held_property_for_others": h}
                    _assert_parity(lean_bin, case, label=f"se_{d}_{v}_{m}_{h}")


def test_distribution_random_families_parity(lean_bin: Path) -> None:
    rng = random.Random(298)
    relations = ("child", "whole_blood_sibling", "half_blood_sibling", "whole_blood_uncle_aunt", "half_blood_uncle_aunt")
    seen_results: set[str] = set()
    seen_tiers: set[str] = set()
    for idx in range(250):
        relatives: list[dict[str, Any]] = []
        kinds = rng.sample(relations, rng.randint(0, 3))
        for key in range(1, rng.randint(0, 10) + 1 if kinds else 1):
            link = rng.choice(relatives)["id"] if relatives and rng.random() < 0.5 else rng.choice(kinds)
            gift = {"advancement_cents": rng.randint(0, 10**8)} if link == "child" and rng.random() < 0.35 else {}
            relatives.append(_person(key, link, rng.random() < 0.5, rng.random() < 0.8, **gift))
        ids = rng.sample(range(1, 1000), len(relatives))
        for p in relatives:
            p["id"] = ids[p["id"] - 1]
            if "child_of" in p:
                p["child_of"] = ids[p["child_of"] - 1]
        rng.shuffle(relatives)
        spouse = rng.random() < 0.5
        estate = rng.choice((rng.randint(0, 200), rng.randint(0, 4 * 10**8)))
        case: dict[str, Any] = {
            **SINGLE_BASE,
            "surviving_spouse": spouse,
            "residuary_estate_cents": estate,
            "relatives": relatives,
            "surviving_parents": rng.choice((0, 0, 1, 2)),
            "surviving_grandparents": rng.choice((0, 0, 1, 2, 3, 4)),
        }
        if spouse:
            case["personal_chattels_cents"] = rng.randint(0, estate // 4)
        res = _assert_parity(lean_bin, case, label=f"rand_{idx}")
        if res.get("ok"):
            seen_results.add(res["result"])
            seen_tiers.add(res["verification_tier"])
    assert len(seen_results) == 12, seen_results
    assert seen_tiers == {"tier1_official_vectors", "tier3_lean4_proved"}, seen_tiers


def test_refusal_cases_parity(lean_bin: Path) -> None:
    cases = [
        {**SPOUSE_BASE, "death_date": "1997-06-29"},
        {**SPOUSE_BASE, "inherits_under_law_outside_hong_kong": True},
        {**SPOUSE_BASE, "spouse_or_issue_takes_under_will": True},
        {**SPOUSE_BASE, "personal_chattels_cents": 300_000_001},
        {**SINGLE_BASE, "surviving_parents": 0, "relatives": []},  # missing grandparents
        {**SINGLE_BASE, "relatives": [_person(1, 2), _person(2, 1)]},  # cycle
        {**SINGLE_BASE, "relatives": [_person(1, "child"), _person(1, "child")]},  # dup id
        {**SINGLE_BASE, "relatives": [_person(1, "whole_blood_sibling", advancement_cents=1)]},
        {**SINGLE_BASE, "relatives": [_person(1, "whole_blood_sibling", advancement_cents=0)]},
        {**SINGLE_BASE, "relatives": [_person(1, "whole_blood_uncle_aunt", advancement_cents=0)]},
        {**SINGLE_BASE, "relatives": [_person(1, "child"), _person(2, 1, advancement_cents=1)]},
        {**SINGLE_BASE, "relatives": [_person(1, "child"), _person(2, 1, advancement_cents=0)]},
    ]
    for idx, case in enumerate(cases):
        _assert_parity(lean_bin, case, label=f"refuse_{idx}")
