"""Python-vs-Lean 4.36.0 differential parity for Cap. 109 dutiable commodities (#302)."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap109_dutiable_commodities import (
    LEAN_THEOREMS_BY_MODE,
    OILS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_customs_duty_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap109_dutiable_commodities.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "rounding",
    "notes",
    "schedule_coverage_warning",
}
TIER1 = "tier1_official_vectors"
TIER3 = "tier3_lean4_proved"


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


def _opt_bool(payload: dict[str, Any], key: str) -> str:
    if key not in payload:
        return "-"
    return "1" if payload[key] else "0"


def _opt_int(payload: dict[str, Any], key: str) -> str:
    if key not in payload:
        return "-"
    return str(payload[key])


def _fmt_liquor_items(items: list[dict[str, Any]]) -> str:
    parts = []
    for item in items:
        val = str(item["value_cents"]) if "value_cents" in item else "-"
        qty = str(item["quantity"]) if "quantity" in item else "-"
        parts.append(f"{item['volume_ml']}:{item['strength_bps']}:{val}:{qty}")
    return ",".join(parts)


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    day = payload["duty_date"]
    b11 = _opt_bool(payload, "before_11am")
    if mode == "liquor":
        return ["cap109-dutiable", "liquor", day, b11, _fmt_liquor_items(payload["liquor_items"])]
    if mode == "tobacco":
        return [
            "cap109-dutiable",
            "tobacco",
            day,
            b11,
            _opt_int(payload, "cigarettes"),
            _opt_int(payload, "cigarette_length_tenths_mm"),
            _opt_int(payload, "cigars_mg"),
            _opt_int(payload, "chinese_prepared_tobacco_mg"),
            _opt_int(payload, "other_tobacco_mg"),
        ]
    if mode == "oil":
        return ["cap109-dutiable", "oil", day, b11, payload["oil_type"], str(payload["volume_ml"])]
    if mode == "methyl_alcohol":
        return [
            "cap109-dutiable",
            "methyl_alcohol",
            day,
            b11,
            str(payload["volume_ml"]),
            str(payload["strength_bps"]),
        ]
    liq = _fmt_liquor_items(payload["liquor_items"]) if "liquor_items" in payload else "-"
    return [
        "cap109-dutiable",
        "passenger",
        day,
        b11,
        str(payload["age_years"]),
        "1" if payload["holds_hkid"] else "0",
        _opt_int(payload, "hours_outside_hong_kong"),
        _opt_bool(payload, "cross_boundary_driver"),
        _opt_bool(payload, "not_for_own_use"),
        _opt_int(payload, "heaviest_cigar_mg"),
        liq,
        _opt_int(payload, "cigarettes"),
        _opt_int(payload, "cigarette_length_tenths_mm"),
        _opt_int(payload, "cigars_mg"),
        _opt_int(payload, "chinese_prepared_tobacco_mg"),
        _opt_int(payload, "other_tobacco_mg"),
    ]


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=15,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_clean = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_clean, f"Mismatch for {payload}\nLEAN={lean_res}\nPY={py_clean}"
    return py_res


def _assert_step_down(lean_bin: Path, payload: dict[str, Any], *, expect_coverage_warning: bool = False) -> None:
    res = _assert_parity(lean_bin, payload)
    assert res["verification_tier"] == TIER1, payload
    assert res["lean_theorems"] == [], payload
    if expect_coverage_warning:
        assert res["schedule_coverage_complete"] is False
        assert "schedule_coverage_warning" in res
    else:
        assert res["schedule_coverage_complete"] is True


def test_all_exported_theorems_are_general_property() -> None:
    unique_theorems = {fqn for thms in LEAN_THEOREMS_BY_MODE.values() for fqn in thms}
    assert len(unique_theorems) >= 20
    for fqn in sorted(unique_theorems):
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_boundary_cliffs_and_step_downs_parity(lean_bin: Path) -> None:
    # Liquor strength, 1L normalization, 11am cutoff, and multi-item cliffs
    for payload in (
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 2999, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 3000, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 3001, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 999, "strength_bps": 4000, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 1001, "strength_bps": 4000, "value_cents": 50000}]},
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 0, "quantity": 5}]},
        {"mode": "liquor", "duty_date": "2014-02-27", "liquor_items": [{"volume_ml": 1500, "strength_bps": 4000, "value_cents": 225000}]},
        {"mode": "liquor", "duty_date": "2024-10-15", "liquor_items": [{"volume_ml": 1500, "strength_bps": 4000, "value_cents": 225000}]},
        {"mode": "liquor", "duty_date": "2024-10-16", "before_11am": True, "liquor_items": [{"volume_ml": 1500, "strength_bps": 4000, "value_cents": 225000}]},
        {"mode": "liquor", "duty_date": "2024-10-16", "before_11am": False, "liquor_items": [{"volume_ml": 1500, "strength_bps": 4000, "value_cents": 225000}]},
        {"mode": "liquor", "duty_date": "2024-10-17", "before_11am": True, "liquor_items": [{"volume_ml": 1500, "strength_bps": 4000, "value_cents": 225000}]},
        {"mode": "liquor", "duty_date": "2027-01-31", "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 30600}]},
    ):
        res = _assert_parity(lean_bin, payload)
        assert res["verification_tier"] == TIER3 and res["lean_theorems"]

    # Liquor Tier 1 step-downs: unknown value & past covered_until
    _assert_step_down(
        lean_bin,
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 11999, "strength_bps": 4000}]},
    )
    _assert_step_down(
        lean_bin,
        {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 20000, "strength_bps": 3000}, {"volume_ml": 1000, "strength_bps": 4000}]},
    )
    _assert_step_down(
        lean_bin,
        {"mode": "liquor", "duty_date": "2027-02-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 30600}]},
        expect_coverage_warning=True,
    )

    # Tobacco cutoffs, stick lengths, explicit zero, and coverage cliff
    for payload in (
        {"mode": "tobacco", "duty_date": "2014-02-27", "cigarettes": 1000, "cigars_mg": 1000000, "chinese_prepared_tobacco_mg": 1000000, "other_tobacco_mg": 1000000},
        {"mode": "tobacco", "duty_date": "2023-02-21", "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2023-02-22", "before_11am": True, "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2023-02-22", "before_11am": False, "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2024-02-27", "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2024-02-28", "before_11am": True, "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2024-02-28", "before_11am": False, "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 0},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 1},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 900},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 901},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 1800},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 1801},
        {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1000, "cigarette_length_tenths_mm": 10000},
        {"mode": "tobacco", "duty_date": "2024-10-16", "cigarettes": 1000},
        {"mode": "tobacco", "duty_date": "2027-01-31", "cigarettes": 1},
    ):
        res = _assert_parity(lean_bin, payload)
        assert res["verification_tier"] == TIER3 and res["lean_theorems"]
    _assert_step_down(
        lean_bin,
        {"mode": "tobacco", "duty_date": "2027-02-01", "cigarettes": 1},
        expect_coverage_warning=True,
    )

    # Oil: all types + rounding + coverage cliff
    for oil in OILS:
        for vol in (0, 1, 500, 999, 1000, 40000):
            res = _assert_parity(lean_bin, {"mode": "oil", "duty_date": "2026-06-01", "oil_type": oil, "volume_ml": vol})
            assert res["verification_tier"] == TIER3 and res["lean_theorems"]
    _assert_step_down(
        lean_bin,
        {"mode": "oil", "duty_date": "2027-02-01", "oil_type": "unleaded_petrol", "volume_ml": 1000},
        expect_coverage_warning=True,
    )

    # Methyl alcohol: base, exact integer points, fractional Tier 1 step-downs, coverage cliff
    for strength in (0, 2999, 3000, 3100, 10000):
        res = _assert_parity(lean_bin, {"mode": "methyl_alcohol", "duty_date": "2026-06-01", "volume_ml": 100000, "strength_bps": strength})
        assert res["verification_tier"] == TIER3 and res["lean_theorems"]
    for strength in (3001, 3099, 9985):
        _assert_step_down(lean_bin, {"mode": "methyl_alcohol", "duty_date": "2026-06-01", "volume_ml": 100000, "strength_bps": strength})
    _assert_step_down(
        lean_bin,
        {"mode": "methyl_alcohol", "duty_date": "2027-02-01", "volume_ml": 100000, "strength_bps": 10000},
        expect_coverage_warning=True,
    )

    # Passenger: Tier 3 paths
    base_vis = {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 18, "holds_hkid": False}
    for payload in (
        {**base_vis, "cigarettes": 0},
        {**base_vis, "cigarettes": 19},
        {**base_vis, "cigarettes": 20, "cigarette_length_tenths_mm": 1000},
        {**base_vis, "age_years": 17, "cross_boundary_driver": True, "not_for_own_use": True, "cigarettes": 19, "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 50000}]},
        {**base_vis, "holds_hkid": True, "hours_outside_hong_kong": 23, "cigarettes": 19, "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 50000}]},
        {**base_vis, "holds_hkid": True, "hours_outside_hong_kong": 24, "cigarettes": 19, "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 50000}]},
        {**base_vis, "cigars_mg": 40000, "heaviest_cigar_mg": 40000},
        {**base_vis, "cigars_mg": 50000, "heaviest_cigar_mg": 40000},
        {**base_vis, "cigars_mg": 60000, "heaviest_cigar_mg": 25000},
        {**base_vis, "other_tobacco_mg": 20000, "chinese_prepared_tobacco_mg": 20000},
        {**base_vis, "cigarettes": 19, "other_tobacco_mg": 25000, "cigars_mg": 25000},
        {**base_vis, "cigarettes": 19, "chinese_prepared_tobacco_mg": 25000},
        {**base_vis, "duty_date": "2025-09-18", "cigarettes": 219},
        {**base_vis, "duty_date": "2025-09-19", "cigarettes": 219},
        {**base_vis, "cigarettes": 3043},
        {**base_vis, "cigarettes": 3044},
        {**base_vis, "cross_boundary_driver": True, "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 9820000}]},
        {**base_vis, "cross_boundary_driver": True, "liquor_items": [{"volume_ml": 1000, "strength_bps": 4000, "value_cents": 9820010}]},
        # Transition day requiring before_11am only for liquor vs only for tobacco
        {**base_vis, "duty_date": "2024-10-16", "cigarettes": 19},
        {**base_vis, "duty_date": "2024-10-16", "before_11am": True, "liquor_items": [{"volume_ml": 700, "strength_bps": 3000, "value_cents": 50000}]},
        {**base_vis, "duty_date": "2023-02-22", "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 50000}]},
        # Unknown value liquor under 1L allowance -> excess_ml == 0, stays Tier 3 per Python contract
        {**base_vis, "liquor_items": [{"volume_ml": 700, "strength_bps": 4000}]},
        {**base_vis, "duty_date": "2027-01-31", "cigarettes": 20},
    ):
        res = _assert_parity(lean_bin, payload)
        assert res["verification_tier"] == TIER3 and res["lean_theorems"]

    # Passenger Tier 1 step-downs: >1L liquor range, unknown liquor excess, cigar EN/ZH range, coverage cliff
    for payload in (
        {**base_vis, "liquor_items": [{"volume_ml": 1001, "strength_bps": 4000, "value_cents": 50000}]},
        {**base_vis, "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 30000}, {"volume_ml": 700, "strength_bps": 4000, "value_cents": 100000}]},
        {**base_vis, "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 20000000}, {"volume_ml": 1000, "strength_bps": 4000, "value_cents": 20000}]},
        {**base_vis, "age_years": 17, "liquor_items": [{"volume_ml": 700, "strength_bps": 4000}]},
        {**base_vis, "cigars_mg": 60000, "heaviest_cigar_mg": 20000},
        {**base_vis, "liquor_items": [{"volume_ml": 500, "strength_bps": 4000, "value_cents": 20000}, {"volume_ml": 500, "strength_bps": 4000, "value_cents": 20000}, {"volume_ml": 500, "strength_bps": 4000, "value_cents": 20000}]},
    ):
        _assert_step_down(lean_bin, payload)
    _assert_step_down(
        lean_bin,
        {**base_vis, "duty_date": "2027-02-01", "cigarettes": 20},
        expect_coverage_warning=True,
    )


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(109_2026)
    base_day = dt.date(2014, 2, 27)
    max_span = (dt.date(2027, 6, 30) - base_day).days

    def rand_day() -> str:
        return (base_day + dt.timedelta(days=rng.randint(0, max_span))).isoformat()

    def rand_liquor_items(max_n: int = 5, allow_unknown: bool = True) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        unk_total = 0
        for _ in range(rng.randint(1, max_n)):
            vol = rng.choice([1, 50, 350, 500, 700, 999, 1000, 1001, 1500, rng.randint(10, 5000)])
            strength = rng.choice([0, 2999, 3000, 3001, 4000, 5300, 10000, rng.randint(0, 10000)])
            qty = rng.choice([1, 1, 2, 3, rng.randint(1, 5)])
            item: dict[str, Any] = {"volume_ml": vol, "strength_bps": strength}
            if rng.random() < 0.5:
                item["quantity"] = qty
            else:
                qty = 1
            use_unknown = allow_unknown and strength > 3000 and rng.random() < 0.15 and unk_total + vol * qty < 12000
            if use_unknown:
                unk_total += vol * qty
            else:
                item["value_cents"] = rng.choice([0, 1, 19999, 20000, 20001, 50000, rng.randint(0, 2_000_000)])
            items.append(item)
        return items

    # 1. Liquor fuzz (35 cases)
    for _ in range(35):
        day = rand_day()
        payload: dict[str, Any] = {"mode": "liquor", "duty_date": day, "liquor_items": rand_liquor_items()}
        if day == "2024-10-16" or rng.random() < 0.3:
            payload["before_11am"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload)

    # 2. Tobacco fuzz (35 cases)
    for _ in range(35):
        day = rand_day()
        payload = {"mode": "tobacco", "duty_date": day}
        cigs = rng.choice([0, 1, 19, 20, 200, rng.randint(0, 10_000)])
        if rng.random() < 0.8:
            payload["cigarettes"] = cigs
            if cigs > 0 and rng.random() < 0.5:
                payload["cigarette_length_tenths_mm"] = rng.choice([1, 899, 900, 901, 1800, 1801, rng.randint(1, 5000)])
        for k in ("cigars_mg", "chinese_prepared_tobacco_mg", "other_tobacco_mg"):
            if rng.random() < 0.5 or not any(g in payload for g in ("cigarettes", "cigars_mg", "chinese_prepared_tobacco_mg", "other_tobacco_mg")):
                payload[k] = rng.choice([0, 1, 25000, rng.randint(0, 2_000_000)])
        if day in ("2023-02-22", "2024-02-28") or rng.random() < 0.3:
            payload["before_11am"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload)

    # 3. Oil fuzz (25 cases)
    for _ in range(25):
        payload = {
            "mode": "oil",
            "duty_date": rand_day(),
            "oil_type": rng.choice(OILS),
            "volume_ml": rng.choice([0, 1, 500, 999, 1000, rng.randint(0, 500_000)]),
        }
        if rng.random() < 0.2:
            payload["before_11am"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload)

    # 4. Methyl alcohol fuzz (25 cases)
    for _ in range(25):
        payload = {
            "mode": "methyl_alcohol",
            "duty_date": rand_day(),
            "volume_ml": rng.choice([0, 1, 1000, 100000, rng.randint(0, 500_000)]),
            "strength_bps": rng.choice([0, 2999, 3000, 3001, 3099, 3100, 9985, 10000, rng.randint(0, 10000)]),
        }
        _assert_parity(lean_bin, payload)

    # 5. Passenger fuzz (60 cases)
    for _ in range(60):
        day = rand_day()
        hkid = rng.choice([True, False])
        age = rng.choice([17, 18, 30, rng.randint(0, 100)])
        payload = {
            "mode": "passenger",
            "duty_date": day,
            "age_years": age,
            "holds_hkid": hkid,
        }
        if hkid:
            payload["hours_outside_hong_kong"] = rng.choice([0, 23, 24, 25, rng.randint(0, 200)])
        elif rng.random() < 0.2:
            payload["hours_outside_hong_kong"] = rng.randint(0, 100)
        if rng.random() < 0.4:
            payload["cross_boundary_driver"] = rng.choice([True, False])
        if rng.random() < 0.4:
            payload["not_for_own_use"] = rng.choice([True, False])
        refused = age < 18 or payload.get("cross_boundary_driver", False) or payload.get("not_for_own_use", False)
        has_liq = rng.random() < 0.65
        if has_liq:
            payload["liquor_items"] = rand_liquor_items(max_n=4)
        has_tob = rng.random() < 0.65 or not has_liq
        if has_tob:
            cigs = rng.choice([0, 19, 20, 219, 3043, 3044, rng.randint(0, 500)])
            payload["cigarettes"] = cigs
            if cigs > 0 and rng.random() < 0.35:
                payload["cigarette_length_tenths_mm"] = rng.choice([899, 900, 901, 1800, 1801])
            cigars = rng.choice([0, 10000, 25000, 25001, 30000, 60000, rng.randint(0, 80000)])
            if rng.random() < 0.6:
                payload["cigars_mg"] = cigars
                if cigars > 25000 and (not refused or rng.random() < 0.5):
                    payload["heaviest_cigar_mg"] = rng.choice([1, cigars // 2, min(25000, cigars), cigars])
                elif cigars > 0 and rng.random() < 0.3:
                    payload["heaviest_cigar_mg"] = rng.randint(1, cigars)
            for k in ("chinese_prepared_tobacco_mg", "other_tobacco_mg"):
                if rng.random() < 0.45:
                    payload[k] = rng.choice([0, 10000, 25000, 30000, rng.randint(0, 60000)])
        if day in ("2023-02-22", "2024-02-28", "2024-10-16") or rng.random() < 0.25:
            payload["before_11am"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload)


@pytest.mark.parametrize(
    ("cli_args", "py_payload"),
    [
        # Invalid mode / arity
        (["cap109-dutiable", "wine"], {"mode": "wine", "duty_date": "2026-06-01"}),
        (["cap109-dutiable", "liquor", "2026-06-01"], {"mode": "liquor", "duty_date": "2026-06-01"}),
        (["cap109-dutiable", "tobacco", "2026-06-01", "-"], {"mode": "tobacco", "duty_date": "2026-06-01"}),
        (["cap109-dutiable", "oil", "2026-06-01", "-", "unleaded_petrol"], {"mode": "oil", "duty_date": "2026-06-01", "oil_type": "unleaded_petrol"}),
        (["cap109-dutiable", "methyl_alcohol", "2026-06-01", "-", "1000"], {"mode": "methyl_alcohol", "duty_date": "2026-06-01", "volume_ml": 1000}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30}),
        # Whitespace-padded & malformed dates
        (["cap109-dutiable", "oil", " 2026-06-01", "-", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": " 2026-06-01", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-06-01 ", "-", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-06-01 ", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-6-1", "-", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-6-1", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-02-30", "-", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-02-30", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2014-02-26", "-", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2014-02-26", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        # Whitespace-padded ints, bools, enums, and "none" / " -" sentinels
        (["cap109-dutiable", "oil", "2026-06-01", " -", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-06-01", "before_11am": " -", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-06-01", "none", "unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-06-01", "before_11am": "none", "oil_type": "unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-06-01", "-", " unleaded_petrol", "1000"], {"mode": "oil", "duty_date": "2026-06-01", "oil_type": " unleaded_petrol", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-06-01", "-", "kerosene", "1000"], {"mode": "oil", "duty_date": "2026-06-01", "oil_type": "kerosene", "volume_ml": 1000}),
        (["cap109-dutiable", "oil", "2026-06-01", "-", "unleaded_petrol", " 1000"], {"mode": "oil", "duty_date": "2026-06-01", "oil_type": "unleaded_petrol", "volume_ml": " 1000"}),
        (["cap109-dutiable", "oil", "2026-06-01", "-", "unleaded_petrol", "-1"], {"mode": "oil", "duty_date": "2026-06-01", "oil_type": "unleaded_petrol", "volume_ml": -1}),
        (["cap109-dutiable", "tobacco", "2026-06-01", "-", "100", "none", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 100, "cigarette_length_tenths_mm": "none"}),
        (["cap109-dutiable", "tobacco", "2026-06-01", " 1", "100", "-", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2026-06-01", "before_11am": " 1", "cigarettes": 100}),
        # Liquor domain & bounds
        (["cap109-dutiable", "liquor", "2024-10-16", "-", "700:4000:30000:-"], {"mode": "liquor", "duty_date": "2024-10-16", "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 30000}]}),
        (["cap109-dutiable", "liquor", "2026-06-01", "-", "12000:4000:-:-"], {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 12000, "strength_bps": 4000}]}),
        (["cap109-dutiable", "liquor", "2026-06-01", "-", "0:4000:100:-"], {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 0, "strength_bps": 4000, "value_cents": 100}]}),
        (["cap109-dutiable", "liquor", "2026-06-01", "-", "700:10001:100:-"], {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 10001, "value_cents": 100}]}),
        (["cap109-dutiable", "liquor", "2026-06-01", "-", "700:4000:100:0"], {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 100, "quantity": 0}]}),
        (["cap109-dutiable", "liquor", "2026-06-01", "-", ",".join(["1:4000:1:1"] * 51)], {"mode": "liquor", "duty_date": "2026-06-01", "liquor_items": [{"volume_ml": 1, "strength_bps": 4000, "value_cents": 1, "quantity": 1}] * 51}),
        # Tobacco & methyl alcohol bounds
        (["cap109-dutiable", "tobacco", "2026-06-01", "-", "-", "-", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2026-06-01"}),
        (["cap109-dutiable", "tobacco", "2023-02-22", "-", "1", "-", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2023-02-22", "cigarettes": 1}),
        (["cap109-dutiable", "tobacco", "2024-02-28", "-", "1", "-", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2024-02-28", "cigarettes": 1}),
        (["cap109-dutiable", "tobacco", "2026-06-01", "-", "-", "900", "1", "-", "-"], {"mode": "tobacco", "duty_date": "2026-06-01", "cigars_mg": 1, "cigarette_length_tenths_mm": 900}),
        (["cap109-dutiable", "tobacco", "2026-06-01", "-", "1", "0", "-", "-", "-"], {"mode": "tobacco", "duty_date": "2026-06-01", "cigarettes": 1, "cigarette_length_tenths_mm": 0}),
        (["cap109-dutiable", "methyl_alcohol", "2026-06-01", "-", "1000", "10001"], {"mode": "methyl_alcohol", "duty_date": "2026-06-01", "volume_ml": 1000, "strength_bps": 10001}),
        # Passenger domain & bounds
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "1", "-", "-", "-", "-", "-", "1", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": True, "cigarettes": 1}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "131", "0", "-", "-", "-", "-", "-", "1", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 131, "holds_hkid": False, "cigarettes": 1}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", " 0", "-", "-", "-", "-", "-", "1", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": " 0", "cigarettes": 1}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "-", "-", "-", "-", "25001", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False, "cigars_mg": 25001}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "1", "-", "1", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False, "cigarettes": 1, "heaviest_cigar_mg": 1}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "2", "-", "-", "-", "1", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False, "cigars_mg": 1, "heaviest_cigar_mg": 2}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "0", "-", "-", "-", "30000", "-", "-"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False, "cigars_mg": 30000, "heaviest_cigar_mg": 0}),
        (["cap109-dutiable", "passenger", "2026-06-01", "-", "30", "0", "-", "-", "-", "-", "700:4000:30000:-", "-", "-", "-", "-", "-"] + ["extra"], {"mode": "passenger", "duty_date": "2026-06-01", "age_years": 30, "holds_hkid": False, "extra_bad": 1}),
        (["cap109-dutiable", "passenger", "2024-10-16", "-", "30", "0", "-", "-", "-", "-", "700:4000:30000:-", "-", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2024-10-16", "age_years": 30, "holds_hkid": False, "liquor_items": [{"volume_ml": 700, "strength_bps": 4000, "value_cents": 30000}]}),
        (["cap109-dutiable", "passenger", "2024-02-28", "-", "30", "0", "-", "-", "-", "-", "-", "1", "-", "-", "-", "-"], {"mode": "passenger", "duty_date": "2024-02-28", "age_years": 30, "holds_hkid": False, "cigarettes": 1}),
    ],
)
def test_invalid_cli_inputs_rejected_parity(
    lean_bin: Path, cli_args: list[str], py_payload: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, py_payload)
    proc = subprocess.run([str(lean_bin), *cli_args], capture_output=True, encoding="utf-8", check=False, timeout=15)
    assert proc.returncode == 1, f"Expected rc=1 for {cli_args}, got {proc.returncode}: {proc.stdout} {proc.stderr}"
    err_doc = json.loads(proc.stdout)
    assert err_doc["ok"] is False
