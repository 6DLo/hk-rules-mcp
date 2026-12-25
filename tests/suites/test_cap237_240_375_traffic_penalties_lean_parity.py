"""Python-vs-Lean 4.36.0 differential parity for Cap. 237/240/375/374B traffic penalties (#293)."""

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
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap237_240_375_traffic_penalties import (
    CAP240_ITEMS,
    DRIVING_POINTS_LEAN_THEOREMS,
    FIXED_PENALTY_LEAN_THEOREMS,
    PROBATIONARY_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_traffic_penalty_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap237_240_375_traffic_penalties.json"
CLI_CMD = "cap237-240-375-traffic-penalties"

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "offence",
    "payment_note",
    "severe_weather_note",
    "probationary_note",
    "court_note",
    "disqualification_note",
    "compulsory_course_note",
    "scope_note",
    "result_note",
    "verification_scope_note",
    "holiday_coverage_complete",
    "holiday_coverage_years",
    "stale_weight_warning",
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


def _holidays_arg() -> str:
    days = sorted(load_holidays().keys())
    return ",".join(days) if days else "-"


def _payload_to_cli_args(payload: dict[str, Any], holidays_arg: str) -> list[str]:
    mode = payload["mode"]
    if mode == "fixed_penalty":
        item = payload.get("item", "-")
        speed = str(payload["speed_over_limit_kmh"]) if "speed_over_limit_kmh" in payload else "-"
        notice = payload.get("notice_date", "-")
        if "severe_weather_dates" in payload:
            raw_w = payload["severe_weather_dates"]
            weather = "none" if not raw_w else ",".join(raw_w)
        else:
            weather = "-"
        return [
            CLI_CMD,
            "fixed_penalty",
            payload["contravention_date"],
            item,
            speed,
            notice,
            weather,
            holidays_arg,
        ]
    if mode == "driving_points":
        encoded_rows = []
        for row in payload["offences"]:
            act = str(row["act"]) if "act" in row else "-"
            ordered = _b(bool(row.get("court_ordered_course", False)))
            encoded_rows.append(f"{row['date']},{row['points']},{act},{ordered}")
        course = payload.get("points_deducted_on", "-")
        completed = payload.get("course_completed_on", "-")
        return [
            CLI_CMD,
            "driving_points",
            ";".join(encoded_rows),
            _b(payload["previously_disqualified_under_cap375"]),
            course,
            completed,
        ]
    return [
        CLI_CMD,
        "probationary_licence",
        str(payload.get("minor_convictions", 0)),
        str(payload.get("serious_convictions", 0)),
        str(payload.get("minor_fixed_penalties_paid", 0)),
        str(payload.get("serious_fixed_penalties_paid", 0)),
        _b(payload["full_licence_issued"]),
        payload.get("licence_issue_date", "-"),
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _assert_parity(lean_bin: Path, payload: dict[str, Any], holidays_arg: str) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload, holidays_arg))
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_clean = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    if py_res.get("holiday_coverage_complete") is False:
        assert py_clean["verification_tier"] == "tier1_official_vectors"
        assert "lean_theorems" not in py_clean
        py_clean = {k: v for k, v in py_clean.items() if k not in {"verification_tier", "lean_theorems"}}
        lean_res = {k: v for k, v in lean_res.items() if k not in {"verification_tier", "lean_theorems"}}
    assert lean_res == py_clean, f"Mismatch for {payload}\nLean: {lean_res}\nPy:   {py_clean}"


def test_all_exported_theorems_are_general_property() -> None:
    all_theorems = (
        FIXED_PENALTY_LEAN_THEOREMS
        + DRIVING_POINTS_LEAN_THEOREMS
        + PROBATIONARY_LEAN_THEOREMS
    )
    assert len(all_theorems) == 17
    for fqn in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    hol = _holidays_arg()
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"], hol)


def test_fixed_penalty_all_items_and_speeding_parity(lean_bin: Path) -> None:
    hol = _holidays_arg()
    for item in ("parking", "housing_estate_parking", *CAP240_ITEMS):
        for day in ("2018-06-01", "2025-12-31", "2026-01-01", "2026-06-15"):
            _assert_parity(
                lean_bin,
                {"mode": "fixed_penalty", "contravention_date": day, "item": item},
                hol,
            )
    for over in (1, 15, 16, 30, 31, 45, 46, 400):
        for day in ("2025-12-31", "2026-01-01"):
            _assert_parity(
                lean_bin,
                {"mode": "fixed_penalty", "contravention_date": day, "speed_over_limit_kmh": over},
                hol,
            )
    for notice in ("2026-03-14", "2026-09-27", "2026-10-04", "2026-12-11"):
        _assert_parity(
            lean_bin,
            {
                "mode": "fixed_penalty",
                "contravention_date": "2026-03-12",
                "item": "14",
                "notice_date": notice,
                "severe_weather_dates": [],
            },
            hol,
        )
    _assert_parity(
        lean_bin,
        {
            "mode": "fixed_penalty",
            "contravention_date": "2026-06-01",
            "item": "14",
            "notice_date": "2026-06-01",
            "severe_weather_dates": ["2026-06-22", "2026-06-23", "2026-06-25"],
        },
        hol,
    )


def test_holiday_coverage_step_down_honesty() -> None:
    for case in (
        {"mode": "fixed_penalty", "contravention_date": "2020-05-04", "item": "parking"},
        {"mode": "fixed_penalty", "contravention_date": "2027-12-20", "item": "14", "notice_date": "2027-12-20"},
    ):
        py_res = execute_tool(TOOL, case)
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["holiday_coverage_complete"] is False
        assert "lean_theorems" not in py_res


def test_driving_points_cliffs_and_random_parity(lean_bin: Path) -> None:
    hol = _holidays_arg()
    cases: list[dict[str, Any]] = [
        {
            "mode": "driving_points",
            "offences": [{"date": "2024-02-29", "points": 10}, {"date": "2026-02-28", "points": 5}],
            "previously_disqualified_under_cap375": False,
        },
        {
            "mode": "driving_points",
            "offences": [{"date": "2024-02-29", "points": 10}, {"date": "2026-03-01", "points": 5}],
            "previously_disqualified_under_cap375": False,
        },
        {
            "mode": "driving_points",
            "offences": [{"date": "2022-03-01", "points": 10}, {"date": "2024-02-29", "points": 5}],
            "previously_disqualified_under_cap375": True,
        },
        {
            "mode": "driving_points",
            "offences": [{"date": "2025-01-01", "points": 5}, {"date": "2025-06-01", "points": 5}, {"date": "2026-01-01", "points": 5}],
            "previously_disqualified_under_cap375": False,
            "points_deducted_on": "2025-08-01",
        },
        {
            "mode": "driving_points",
            "offences": [{"date": "2026-01-10", "points": 3}, {"date": "2026-03-10", "points": 5}, {"date": "2026-04-10", "points": 5}],
            "previously_disqualified_under_cap375": False,
            "points_deducted_on": "2026-02-01",
            "course_completed_on": "2026-06-15",
        },
        {
            "mode": "driving_points",
            "offences": [
                {"date": "2026-01-10", "points": 5, "act": 1, "court_ordered_course": True},
                {"date": "2026-01-10", "points": 3, "act": 1, "court_ordered_course": True},
                {"date": "2026-02-10", "points": 5},
                {"date": "2026-03-10", "points": 5},
            ],
            "previously_disqualified_under_cap375": True,
        },
        {
            "mode": "driving_points",
            "offences": [
                {"date": "2026-01-10", "points": 3, "act": 1},
                {"date": "2026-01-10", "points": 5, "act": 1},
                {"date": "2026-02-10", "points": 3, "act": 2},
                {"date": "2026-02-10", "points": 10, "act": 2},
                {"date": "2026-03-10", "points": 3, "act": 3},
            ],
            "previously_disqualified_under_cap375": False,
        },
    ]
    rng = random.Random(293)
    for _ in range(40):
        start = date(2020, 1, 1) + timedelta(days=rng.randint(0, 1800))
        rows: list[dict[str, Any]] = []
        act_meta: dict[int, tuple[str, bool]] = {}
        for _ in range(rng.randint(1, 6)):
            use_act = rng.random() < 0.45
            if use_act:
                act = rng.randint(1, 3)
                if act not in act_meta:
                    act_day = (start + timedelta(days=rng.choice((0, 100, 729, 730, 731, rng.randint(0, 1200))))).isoformat()
                    act_meta[act] = (act_day, rng.random() < 0.25)
                day_iso, ordered = act_meta[act]
                row: dict[str, Any] = {"date": day_iso, "points": rng.choice((3, 5, 10)), "act": act}
                if ordered:
                    row["court_ordered_course"] = True
            else:
                row = {
                    "date": (start + timedelta(days=rng.choice((0, 100, 729, 730, 731, rng.randint(0, 1200))))).isoformat(),
                    "points": rng.choice((3, 5, 10)),
                    **({"court_ordered_course": True} if rng.random() < 0.25 else {}),
                }
            rows.append(row)
        case: dict[str, Any] = {
            "mode": "driving_points",
            "offences": rows,
            "previously_disqualified_under_cap375": rng.random() < 0.5,
        }
        earliest = min(r["date"] for r in rows)
        if rng.random() < 0.35:
            case["points_deducted_on"] = (date.fromisoformat(earliest) + timedelta(days=rng.randint(0, 400))).isoformat()
        if rng.random() < 0.35:
            case["course_completed_on"] = (date.fromisoformat(earliest) + timedelta(days=rng.randint(0, 400))).isoformat()
        cases.append(case)
    for case in cases:
        _assert_parity(lean_bin, case, hol)


def test_probationary_licence_matrix_parity(lean_bin: Path) -> None:
    hol = _holidays_arg()
    for minor in (0, 1, 2):
        for serious in (0, 1):
            for minor_fp in (0, 1, 2):
                for serious_fp in (0, 1):
                    for full in (False, True):
                        _assert_parity(
                            lean_bin,
                            {
                                "mode": "probationary_licence",
                                "minor_convictions": minor,
                                "serious_convictions": serious,
                                "minor_fixed_penalties_paid": minor_fp,
                                "serious_fixed_penalties_paid": serious_fp,
                                "full_licence_issued": full,
                                "licence_issue_date": "2024-02-29",
                            },
                            hol,
                        )


def test_negative_invalid_cli_inputs_rejected(lean_bin: Path) -> None:
    hol = _holidays_arg()
    invalid_py_and_cli: list[tuple[dict[str, Any], list[str]]] = [
        (
            {"mode": "fixed_penalty", "contravention_date": "2018-05-31", "item": "14"},
            [CLI_CMD, "fixed_penalty", "2018-05-31", "14", "-", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-02-30", "item": "14"},
            [CLI_CMD, "fixed_penalty", "2026-02-30", "14", "-", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-3-02", "item": "14"},
            [CLI_CMD, "fixed_penalty", "2026-3-02", "14", "-", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "14", "speed_over_limit_kmh": 20},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "14", "20", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02"},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "-", "-", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "57"},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "57", "-", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "speed_over_limit_kmh": 0},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "-", "0", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "speed_over_limit_kmh": 401},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "-", "401", "-", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "parking", "notice_date": "2026-03-03"},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "parking", "-", "2026-03-03", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "14", "notice_date": "2026-03-01"},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "14", "-", "2026-03-01", "-", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "14", "severe_weather_dates": []},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "14", "-", "-", "none", hol],
        ),
        (
            {"mode": "fixed_penalty", "contravention_date": "2026-03-02", "item": "parking", "severe_weather_dates": ["2026-03-05"] * 32},
            [CLI_CMD, "fixed_penalty", "2026-03-02", "parking", "-", "-", ",".join(["2026-03-05"] * 32), hol],
        ),
        (
            {"mode": "driving_points", "offences": [], "previously_disqualified_under_cap375": False},
            [CLI_CMD, "driving_points", "-", "0", "-", "-"],
        ),
        (
            {"mode": "driving_points", "offences": [{"date": "2026-01-10", "points": 4}], "previously_disqualified_under_cap375": False},
            [CLI_CMD, "driving_points", "2026-01-10,4,-,0", "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5, "act": 1}, {"date": "2026-01-11", "points": 5, "act": 1}],
                "previously_disqualified_under_cap375": False,
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,1,0;2026-01-11,5,1,0", "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5, "act": 1, "court_ordered_course": True}, {"date": "2026-01-10", "points": 5, "act": 1, "court_ordered_course": False}],
                "previously_disqualified_under_cap375": False,
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,1,1;2026-01-10,5,1,0", "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5}],
                "previously_disqualified_under_cap375": False,
                "points_deducted_on": "2026-01-09",
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,-,0", "0", "2026-01-09", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5}] * 101,
                "previously_disqualified_under_cap375": False,
            },
            [CLI_CMD, "driving_points", ";".join(["2026-01-10,5,-,0"] * 101), "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5, "act": 0}],
                "previously_disqualified_under_cap375": False,
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,0,0", "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5, "act": 101}],
                "previously_disqualified_under_cap375": False,
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,101,0", "0", "-", "-"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5}],
                "previously_disqualified_under_cap375": False,
                "course_completed_on": "2018-05-31",
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,-,0", "0", "-", "2018-05-31"],
        ),
        (
            {
                "mode": "driving_points",
                "offences": [{"date": "2026-01-10", "points": 5}],
                "previously_disqualified_under_cap375": False,
                "course_completed_on": "2026-02-30",
            },
            [CLI_CMD, "driving_points", "2026-01-10,5,-,0", "0", "-", "2026-02-30"],
        ),
        (
            {
                "mode": "probationary_licence",
                "minor_convictions": 101,
                "serious_convictions": 0,
                "full_licence_issued": False,
            },
            [CLI_CMD, "probationary_licence", "101", "0", "0", "0", "0", "-"],
        ),
        (
            {
                "mode": "probationary_licence",
                "minor_convictions": 0,
                "serious_convictions": 0,
                "full_licence_issued": False,
                "licence_issue_date": "2009-02-08",
            },
            [CLI_CMD, "probationary_licence", "0", "0", "0", "0", "0", "2009-02-08"],
        ),
    ]
    for payload, cli_args in invalid_py_and_cli:
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
        proc = _run_lean(lean_bin, cli_args)
        assert proc.returncode == 1, f"Lean CLI unexpectedly accepted invalid args {cli_args}: {proc.stdout}"
        assert json.loads(proc.stdout)["ok"] is False, f"Expected ok=false JSON for {cli_args}: {proc.stdout}"
    # Also verify raw CLI malformed integers/flags are rejected
    for bad_cli in (
        [CLI_CMD, "probationary_licence", "-1", "0", "0", "0", "0", "-"],
        [CLI_CMD, "probationary_licence", "0", "0", "0", "0", "2", "-"],
        [CLI_CMD, "fixed_penalty", "2026-03-02", "-", "+10", "-", "-", hol],
        [CLI_CMD, "unknown_mode"],
    ):
        proc = _run_lean(lean_bin, bad_cli)
        assert proc.returncode == 1, f"Lean CLI unexpectedly accepted {bad_cli}: {proc.stdout}"
        assert json.loads(proc.stdout)["ok"] is False, f"Expected ok=false JSON for {bad_cli}: {proc.stdout}"
