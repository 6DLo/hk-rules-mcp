"""Python-vs-Lean 4.36.0 differential parity for Cap. 123 Pt. 2A & Cap. 572 (#306)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap123_mbis_mwis_cap572 import (
    FIRE_SAFETY_LEAN_THEOREMS,
    INSPECTION_LEAN_THEOREMS,
    NOTICE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_building_safety_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap123_mbis_mwis_cap572.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "verification_scope_note",
    "schedule_coverage_warning",
    "no_exemption_note",
    "duty_note",
    "previous_notice_note",
    "scope_note",
    "time_limit_note",
    "penalty_note",
    "default_works_note",
    "fixed_penalty_note",
    "fixed_penalty_date_note",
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


def _opt_b(payload: dict[str, Any], key: str) -> str:
    return _b(payload[key]) if key in payload else "-"


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "inspection":
        return [
            "cap123-safety",
            "inspection",
            payload["assessment_date"],
            payload["building_use"],
            str(payload["storeys"]),
            payload["completed_date"],
            _b(payload["has_occupation_permit"]),
            _opt_s(payload, "exemption"),
            _opt_s(payload, "last_building_notice_date"),
            _opt_b(payload, "last_building_notice_complied"),
            _opt_s(payload, "last_window_notice_date"),
            _opt_b(payload, "last_window_notice_complied"),
        ]
    if mode == "notice":
        return [
            "cap123-safety",
            "notice",
            payload["notice_kind"],
            payload["notice_date"],
            _opt_s(payload, "offence_days"),
            _opt_s(payload, "offence_start_date"),
            _opt_s(payload, "penalty_notice_date"),
        ]
    if mode == "fire_safety":
        return [
            "cap123-safety",
            "fire_safety",
            payload["building_use"],
            _opt_s(payload, "domestic_storeys"),
            _opt_b(payload, "non_domestic_part_all_industrial"),
            _b(payload["built_under_cap121"]),
            _opt_s(payload, "plans_first_submitted_date"),
            _opt_s(payload, "constructed_date"),
            _opt_s(payload, "breach"),
            _opt_s(payload, "failure_start_date"),
            _opt_s(payload, "failure_days"),
        ]
    raise AssertionError(f"Unsupported mode: {mode}")


def _run_lean_raw(lean_bin: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.stdout.strip(), f"Empty stdout (rc={proc.returncode}, stderr={proc.stderr!r}) for {args}"
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    rc, lean_res = _run_lean_raw(lean_bin, _payload_to_cli_args(payload))
    assert rc == 0, f"{label}: Lean exited {rc}: {lean_res}"
    py_core = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_core, (
        f"{label}: mismatch\npayload={payload}\nlean={lean_res}\npy={py_core}"
    )
    if py_res["verification_tier"] == "tier3_lean4_proved":
        assert py_res["lean_theorems"], f"{label}: missing lean_theorems on tier3"
        assert "lean_theorem_kinds" in py_res, f"{label}: missing lean_theorem_kinds on tier3"
    else:
        assert py_res["verification_tier"] == "tier1_official_vectors", f"{label}: {py_res}"
        assert py_res["lean_theorems"] == [], f"{label}: non-empty lean_theorems on tier1"
        assert "lean_theorem_kinds" not in py_res, f"{label}: unexpected lean_theorem_kinds on tier1"
    return py_res


def _assert_rejected(
    lean_bin: Path,
    args: list[str],
    payload: dict[str, Any] | None,
    label: str,
) -> None:
    if payload is not None:
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
    rc, lean_res = _run_lean_raw(lean_bin, args)
    assert rc == 1, f"{label}: expected rc=1, got {rc}: {lean_res}"
    assert lean_res.get("ok") is False, f"{label}: expected ok=false, got {lean_res}"


def test_theorem_kinds_registered() -> None:
    all_theorems = INSPECTION_LEAN_THEOREMS + NOTICE_LEAN_THEOREMS + FIRE_SAFETY_LEAN_THEOREMS
    assert len(all_theorems) == 16
    assert len(set(all_theorems)) == 16
    for name in all_theorems:
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, f"Bad kind for {name}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 13
    for vec in vectors:
        assert vec["tool"] == TOOL
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_inspection_boundaries_and_stepdowns(lean_bin: Path) -> None:
    base = {
        "mode": "inspection",
        "assessment_date": "2026-12-23",
        "building_use": "domestic",
        "storeys": 20,
        "completed_date": "1990-07-10",
        "has_occupation_permit": True,
    }
    # Age threshold -1 / 0 / +1 for both MBIS (30y) and MWIS (10y).
    for completed, turns30, turns10 in (
        ("1996-12-23", "2026-12-23", "2006-12-23"),
        ("2016-07-10", "2046-07-10", "2026-07-10"),
        ("1982-06-30", "2012-06-30", "1992-06-30"),
        ("1982-07-01", "2012-07-01", "1992-07-01"),
    ):
        for target in (turns30, turns10):
            if target < "2012-06-30":
                continue
            for shift in (-1, 0, 1):
                day = (date.fromisoformat(target) + timedelta(days=shift)).isoformat()
                if day < "2012-06-30":
                    continue
                _assert_parity(
                    lean_bin,
                    {**base, "completed_date": completed, "assessment_date": day},
                    f"age:{completed}:{day}",
                )

    # Storeys cliff (1..5) across all uses.
    for use in ("domestic", "composite", "non_domestic"):
        for storeys in (1, 2, 3, 4, 5):
            _assert_parity(
                lean_bin,
                {**base, "building_use": use, "storeys": storeys},
                f"storey:{use}:{storeys}",
            )

    # All four statutory exemptions.
    for ex in ("nt_certificate_of_exemption", "government", "housing_authority_unsold", "hong_kong_garrison"):
        res = _assert_parity(
            lean_bin,
            {**base, "storeys": 3, "has_occupation_permit": False, "exemption": ex},
            f"exempt:{ex}",
        )
        assert res["exempt"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"

    # Step-down: non-exempt without occupation permit.
    no_op = _assert_parity(
        lean_bin,
        {**base, "has_occupation_permit": False},
        "stepdown:no_op",
    )
    assert no_op["verification_tier"] == "tier1_official_vectors"
    assert no_op["lean_theorems"] == []
    assert "30B(2)(b)" in no_op["verification_scope_note"]

    # Step-down: non-exempt completed on leap day 29 Feb.
    leap = _assert_parity(
        lean_bin,
        {**base, "completed_date": "1996-02-29", "assessment_date": "2026-03-01"},
        "stepdown:leap_day",
    )
    assert leap["verification_tier"] == "tier1_official_vectors"
    assert leap["lean_theorems"] == []
    assert "29 February" in leap["verification_scope_note"]

    # Previous notice cycles (complied vs outstanding, including 2016-02-29 leap day).
    for kind, last_dt, target in (
        ("building", "2016-02-29", "2026-03-01"),
        ("window", "2016-02-29", "2021-03-01"),
        ("building", "2013-01-01", "2023-01-02"),
        ("window", "2014-12-31", "2020-01-01"),
    ):
        for complied in (True, False):
            for shift in (-1, 0, 1):
                day = (date.fromisoformat(target) + timedelta(days=shift)).isoformat()
                _assert_parity(
                    lean_bin,
                    {
                        **base,
                        "completed_date": "1970-01-01",
                        "assessment_date": day,
                        f"last_{kind}_notice_date": last_dt,
                        f"last_{kind}_notice_complied": complied,
                    },
                    f"cycle:{kind}:{last_dt}:{complied}:{day}",
                )


def test_notice_boundaries_and_stepdowns(lean_bin: Path) -> None:
    # All 4 notice kinds + month-end clamping.
    for kind in (
        "building_common_parts",
        "building_individual_premises",
        "window_individual_premises",
        "window_common_parts",
    ):
        for n_date in ("2024-09-30", "2025-08-31", "2026-05-31", "2024-07-31", "2026-06-15"):
            _assert_parity(
                lean_bin,
                {"mode": "notice", "notice_kind": kind, "notice_date": n_date},
                f"notice:{kind}:{n_date}",
            )

    # Pre-2024-06-01 step-down vs 2024-06-01 Tier 3.
    early = _assert_parity(
        lean_bin,
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2024-05-31"},
        "notice:pre2024",
    )
    assert early["verification_tier"] == "tier1_official_vectors"
    assert early["lean_theorems"] == []
    assert "1 June 2024" in early["verification_scope_note"]

    on_check = _assert_parity(
        lean_bin,
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2024-06-01"},
        "notice:on2024",
    )
    assert on_check["verification_tier"] == "tier3_lean4_proved"

    # Coverage boundary around 2027-03-31 (notice_date, offence end, penalty_notice_date).
    past_notice = _assert_parity(
        lean_bin,
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2027-04-01"},
        "notice:past_coverage",
    )
    assert past_notice["schedule_coverage_complete"] is False
    assert past_notice["verification_tier"] == "tier1_official_vectors"
    assert past_notice["lean_theorems"] == []
    assert "schedule_coverage_warning" in past_notice

    for start, days, expected_cov in (
        ("2027-03-31", 0, True),
        ("2027-03-31", 1, True),
        ("2027-03-31", 2, False),
        ("2027-04-01", 0, False),
    ):
        res = _assert_parity(
            lean_bin,
            {
                "mode": "notice",
                "notice_kind": "building_common_parts",
                "notice_date": "2027-03-01",
                "offence_start_date": start,
                "offence_days": days,
            },
            f"notice:offence_cov:{start}:{days}",
        )
        assert res["schedule_coverage_complete"] is expected_cov

    for served, expected_cov in (("2027-03-31", True), ("2027-04-01", False)):
        res = _assert_parity(
            lean_bin,
            {
                "mode": "notice",
                "notice_kind": "window_individual_premises",
                "notice_date": "2026-06-15",
                "penalty_notice_date": served,
            },
            f"notice:pen_cov:{served}",
        )
        assert res["schedule_coverage_complete"] is expected_cov

    # Combined max(offence_end, penalty_notice_date) coverage check.
    for off_start, pen_date in (("2027-04-01", "2026-12-01"), ("2026-12-01", "2027-04-01")):
        res = _assert_parity(
            lean_bin,
            {
                "mode": "notice",
                "notice_kind": "window_common_parts",
                "notice_date": "2026-06-15",
                "offence_start_date": off_start,
                "offence_days": 1,
                "penalty_notice_date": pen_date,
            },
            f"notice:max_cov:{off_start}:{pen_date}",
        )
        assert res["schedule_coverage_complete"] is False
        assert res["verification_tier"] == "tier1_official_vectors"
        assert res["lean_theorems"] == []

    # Offence day upper bound at LAST_DATE (2099-12-31).
    _assert_parity(
        lean_bin,
        {
            "mode": "notice",
            "notice_kind": "building_common_parts",
            "notice_date": "2012-06-30",
            "offence_start_date": "2012-07-01",
            "offence_days": 31960,
        },
        "notice:max_offence_days_last_date",
    )


def test_fire_safety_boundaries_and_stepdowns(lean_bin: Path) -> None:
    shops = {
        "mode": "fire_safety",
        "building_use": "composite",
        "non_domestic_part_all_industrial": False,
        "built_under_cap121": False,
    }
    flats = {
        "mode": "fire_safety",
        "building_use": "domestic",
        "domestic_storeys": 4,
        "built_under_cap121": False,
    }
    # Cutoff matrix around 1987-03-01.
    for label, base in (("shops", shops), ("flats", flats)):
        for plans, built in (
            ("1987-02-28", None),
            ("1987-03-01", None),
            ("1987-03-01", "1990-01-01"),
            ("1987-03-02", "1990-01-01"),
            ("1987-03-02", "1987-03-01"),
            (None, "1987-03-01"),
            (None, "1987-02-28"),
            (None, "1987-03-02"),
        ):
            case = dict(base)
            if plans is not None:
                case["plans_first_submitted_date"] = plans
            if built is not None:
                case["constructed_date"] = built
            _assert_parity(lean_bin, case, f"fire:{label}:{plans}:{built}")

    # Exclusions.
    _assert_parity(
        lean_bin,
        {"mode": "fire_safety", "building_use": "non_domestic", "built_under_cap121": False},
        "fire:non_domestic",
    )
    for st in (0, 3, 4, 200):
        _assert_parity(
            lean_bin,
            {**flats, "domestic_storeys": st, "constructed_date": "1970-01-01"},
            f"fire:dom_storeys:{st}",
        )
    _assert_parity(
        lean_bin,
        {**shops, "non_domestic_part_all_industrial": True, "constructed_date": "1970-01-01"},
        "fire:all_industrial",
    )
    _assert_parity(
        lean_bin,
        {**shops, "built_under_cap121": True, "constructed_date": "1970-01-01"},
        "fire:cap121",
    )

    # Penalty regimes around 2024-12-13 & coverage guard around 2027-03-31.
    for breach in ("direction", "compliance_order"):
        for start, days, expected_tier, expected_cov in (
            ("2024-11-13", 30, "tier3_lean4_proved", True),
            ("2024-12-12", 1, "tier3_lean4_proved", True),
            ("2024-12-13", 1, "tier3_lean4_proved", True),
            ("2024-12-12", 2, "tier1_official_vectors", True),
            ("2024-12-10", 10, "tier1_official_vectors", True),
            ("2027-03-31", 1, "tier3_lean4_proved", True),
            ("2027-03-31", 2, "tier1_official_vectors", False),
            ("2007-07-01", 33787, "tier1_official_vectors", False),
        ):
            res = _assert_parity(
                lean_bin,
                {
                    **shops,
                    "constructed_date": "1970-01-01",
                    "breach": breach,
                    "failure_start_date": start,
                    "failure_days": days,
                },
                f"fire:{breach}:{start}:{days}",
            )
            assert res["verification_tier"] == expected_tier
            assert res["schedule_coverage_complete"] is expected_cov
            if not expected_cov:
                assert "schedule_coverage_warning" in res
            if expected_tier == "tier1_official_vectors" and expected_cov:
                assert "transitional rule" in res["verification_scope_note"]


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(20261225)
    uses = ("domestic", "composite", "non_domestic")
    exemptions = ("nt_certificate_of_exemption", "government", "housing_authority_unsold", "hong_kong_garrison")
    notice_kinds = (
        "building_common_parts",
        "building_individual_premises",
        "window_individual_premises",
        "window_common_parts",
    )
    breaches = ("direction", "compliance_order")

    # 45 inspection cases
    for i in range(45):
        assess = date(2012, 6, 30) + timedelta(days=rng.randint(0, 7000))
        comp = date(1920, 1, 1) + timedelta(days=rng.randint(0, (assess - date(1920, 1, 1)).days))
        use = rng.choice(uses)
        storeys = rng.randint(1, 80)
        has_op = rng.choice([True, False])
        payload: dict[str, Any] = {
            "mode": "inspection",
            "assessment_date": assess.isoformat(),
            "building_use": use,
            "storeys": storeys,
            "completed_date": comp.isoformat(),
            "has_occupation_permit": has_op,
        }
        if rng.random() < 0.25:
            ex = rng.choice(exemptions)
            if ex == "nt_certificate_of_exemption" and storeys > 3:
                payload["storeys"] = rng.randint(1, 3)
            payload["exemption"] = ex
        is_exempt = ("exemption" in payload) or (use == "domestic" and payload["storeys"] <= 3)
        if not is_exempt:
            for kind, min_age in (("building", 30), ("window", 10)):
                if rng.random() < 0.45:
                    lo = date(2012, 6, 30)
                    if has_op:
                        age_yr = comp.year + min_age
                        m, d = (3, 1) if (comp.month, comp.day) == (2, 29) and not (
                            (age_yr % 4 == 0 and age_yr % 100 != 0) or age_yr % 400 == 0
                        ) else (comp.month, comp.day)
                        lo = max(lo, date(age_yr, m, d))
                    if lo <= assess:
                        last_d = lo + timedelta(days=rng.randint(0, (assess - lo).days))
                        payload[f"last_{kind}_notice_date"] = last_d.isoformat()
                        payload[f"last_{kind}_notice_complied"] = rng.choice([True, False])
        _assert_parity(lean_bin, payload, f"fuzz_insp_{i}")

    # 45 notice cases
    for i in range(45):
        kind = rng.choice(notice_kinds)
        n_date = date(2012, 6, 30) + timedelta(days=rng.randint(0, 8000))
        payload = {"mode": "notice", "notice_kind": kind, "notice_date": n_date.isoformat()}
        if rng.random() < 0.65:
            off_start = n_date + timedelta(days=rng.randint(1, 500))
            off_days = rng.choice([0, 1, rng.randint(2, 1000)])
            if (off_start + timedelta(days=max(off_days, 1) - 1)).isoformat() <= "2099-12-31":
                payload["offence_start_date"] = off_start.isoformat()
                payload["offence_days"] = off_days
        if kind.startswith("window") and rng.random() < 0.6:
            pen_date = n_date + timedelta(days=rng.randint(1, 600))
            if pen_date.isoformat() <= "2099-12-31":
                payload["penalty_notice_date"] = pen_date.isoformat()
        _assert_parity(lean_bin, payload, f"fuzz_notice_{i}")

    # 45 fire_safety cases
    for i in range(45):
        use = rng.choice(uses)
        cap121 = rng.random() < 0.15
        payload = {"mode": "fire_safety", "building_use": use, "built_under_cap121": cap121}
        if use == "domestic":
            payload["domestic_storeys"] = rng.randint(0, 50)
        elif use == "composite":
            payload["non_domestic_part_all_industrial"] = rng.random() < 0.25
        if rng.random() < 0.7:
            plans = date(1950, 1, 1) + timedelta(days=rng.randint(0, 20000))
            payload["plans_first_submitted_date"] = plans.isoformat()
        built = date(1950, 1, 1) + timedelta(days=rng.randint(0, 20000))
        payload["constructed_date"] = built.isoformat()
        in_scope = (
            use != "non_domestic"
            and not cap121
            and not (use == "domestic" and payload["domestic_storeys"] <= 3)
            and not (use == "composite" and payload.get("non_domestic_part_all_industrial", False))
            and (
                ("plans_first_submitted_date" in payload and payload["plans_first_submitted_date"] <= "1987-03-01")
                or payload["constructed_date"] <= "1987-03-01"
            )
        )
        if in_scope and rng.random() < 0.6:
            f_start = date(2007, 7, 1) + timedelta(days=rng.randint(0, 8000))
            f_days = rng.randint(1, 2000)
            if (f_start + timedelta(days=f_days - 1)).isoformat() <= "2099-12-31":
                payload["breach"] = rng.choice(breaches)
                payload["failure_start_date"] = f_start.isoformat()
                payload["failure_days"] = f_days
        _assert_parity(lean_bin, payload, f"fuzz_fire_{i}")


def test_strict_negative_parity(lean_bin: Path) -> None:
    # Wrong arity & unknown subcommand (CLI-only).
    for label, args in (
        ("unknown_subcmd", ["cap123-safety", "bogus"]),
        ("no_subcmd", ["cap123-safety"]),
        ("insp_short_arity", ["cap123-safety", "inspection", "2026-12-23"]),
        ("notice_short_arity", ["cap123-safety", "notice", "building_common_parts"]),
        ("fire_short_arity", ["cap123-safety", "fire_safety", "composite"]),
    ):
        _assert_rejected(lean_bin, args, None, label)

    insp = {
        "mode": "inspection",
        "assessment_date": "2026-12-23",
        "building_use": "domestic",
        "storeys": 20,
        "completed_date": "1990-07-10",
        "has_occupation_permit": True,
    }
    notice = {
        "mode": "notice",
        "notice_kind": "window_individual_premises",
        "notice_date": "2026-06-15",
    }
    shops = {
        "mode": "fire_safety",
        "building_use": "composite",
        "non_domestic_part_all_industrial": False,
        "built_under_cap121": False,
        "constructed_date": "1970-01-01",
    }

    # Whitespace-padded & malformed required/optional dates.
    for bad_date in (" 2026-06-01", "2026-06-01 ", "2026-6-1", "2026-02-30", "2100-01-01", "none"):
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "inspection", bad_date, "domestic", "20", "1990-07-10", "1", "-", "-", "-", "-", "-"],
            {**insp, "assessment_date": bad_date},
            f"bad_assess_date:{bad_date!r}",
        )
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "notice", "window_individual_premises", "2026-06-15", "-", "-", bad_date],
            {**notice, "penalty_notice_date": bad_date},
            f"bad_pen_date:{bad_date!r}",
        )
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "fire_safety", "composite", "-", "0", "0", bad_date, "1970-01-01", "-", "-", "-"],
            {**shops, "plans_first_submitted_date": bad_date},
            f"bad_plans_date:{bad_date!r}",
        )

    # Whitespace-padded ints, bools, enums, "none" sentinel, and out-of-range bounds.
    for bad_int in (" 20", "20 ", "0", "201", "-1", "1.0", "none"):
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "inspection", "2026-12-23", "domestic", bad_int, "1990-07-10", "1", "-", "-", "-", "-", "-"],
            {**insp, "storeys": bad_int if not bad_int.lstrip("-").isdigit() else int(bad_int)},
            f"bad_storeys:{bad_int!r}",
        )
    for bad_bool in (" 1", "1 ", "true ", "yes", "2", "none"):
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "inspection", "2026-12-23", "domestic", "20", "1990-07-10", bad_bool, "-", "-", "-", "-", "-"],
            {**insp, "has_occupation_permit": bad_bool},
            f"bad_permit:{bad_bool!r}",
        )
    for bad_enum in (" domestic", "domestic ", "other", "none"):
        _assert_rejected(
            lean_bin,
            ["cap123-safety", "inspection", "2026-12-23", bad_enum, "20", "1990-07-10", "1", "-", "-", "-", "-", "-"],
            {**insp, "building_use": bad_enum},
            f"bad_use:{bad_enum!r}",
        )
    # "none" sentinel rejected for optional exemption & optional breach.
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "inspection", "2026-12-23", "domestic", "20", "1990-07-10", "1", "none", "-", "-", "-", "-"],
        {**insp, "exemption": "none"},
        "sentinel_none_exemption",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "0", "-", "1970-01-01", "none", "-", "-"],
        {**shops, "breach": "none"},
        "sentinel_none_breach",
    )

    # Cross-field domain rejections.
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "inspection", "2026-12-23", "domestic", "4", "1990-07-10", "1", "nt_certificate_of_exemption", "-", "-", "-", "-"],
        {**insp, "storeys": 4, "exemption": "nt_certificate_of_exemption"},
        "nt_cert_over_3_storeys",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "inspection", "2026-12-23", "domestic", "20", "1990-07-10", "1", "-", "2022-01-01", "-", "-", "-"],
        {**insp, "last_building_notice_date": "2022-01-01"},
        "unpaired_last_building_notice",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "notice", "building_common_parts", "2026-06-15", "-", "-", "2026-12-01"],
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2026-06-15", "penalty_notice_date": "2026-12-01"},
        "penalty_notice_on_building_notice",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "notice", "building_common_parts", "2026-06-15", "2", "2099-12-31", "-"],
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2026-06-15", "offence_days": 2, "offence_start_date": "2099-12-31"},
        "offence_past_last_date",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "notice", "building_common_parts", "2026-06-15", "36501", "2026-06-16", "-"],
        {"mode": "notice", "notice_kind": "building_common_parts", "notice_date": "2026-06-15", "offence_days": 36501, "offence_start_date": "2026-06-16"},
        "offence_days_over_max",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "0", "1990-01-01", "-", "-", "-", "-"],
        {"mode": "fire_safety", "building_use": "composite", "non_domestic_part_all_industrial": False, "built_under_cap121": False, "plans_first_submitted_date": "1990-01-01"},
        "missing_constructed_date_after_cutoff",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "1", "-", "1970-01-01", "direction", "2026-06-01", "1"],
        {**shops, "non_domestic_part_all_industrial": True, "breach": "direction", "failure_start_date": "2026-06-01", "failure_days": 1},
        "breach_on_out_of_scope",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "0", "-", "1970-01-01", "direction", "2007-06-30", "1"],
        {**shops, "breach": "direction", "failure_start_date": "2007-06-30", "failure_days": 1},
        "failure_start_before_2007",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "0", "-", "1970-01-01", "direction", "2026-06-01", "0"],
        {**shops, "breach": "direction", "failure_start_date": "2026-06-01", "failure_days": 0},
        "failure_days_zero",
    )
    _assert_rejected(
        lean_bin,
        ["cap123-safety", "fire_safety", "composite", "-", "0", "0", "-", "1970-01-01", "direction", "2026-06-01", "36501"],
        {**shops, "breach": "direction", "failure_start_date": "2026-06-01", "failure_days": 36501},
        "failure_days_over_max",
    )
