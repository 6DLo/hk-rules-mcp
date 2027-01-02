"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules env-penalties`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap311_cap354_cap400_environmental_penalties.json"
TOOL_NAME = "hk_environmental_penalties_eval"

_TIME_GATED_NOISE = frozenset(
    {
        "s6_1_pme_construction",
        "s6_2_pcw_designated_area",
        "s6_3_4_percussive_piling",
        "s4_domestic_night_holiday",
    }
)


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    try:
        with p.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if sys.platform == "win32":
        return magic != b"\x7fELF"
    return not magic.startswith(b"MZ") and os.access(p, os.X_OK)


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not _is_runnable_binary(p):
            raise FileNotFoundError(f"HK_RULES_BIN={override!r} is missing or not runnable on {sys.platform}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _b(v: bool | None) -> str:
    if v is None:
        return ""
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _holidays_arg(payload: dict[str, Any]) -> str:
    if payload.get("mode") != "cap400_noise_control" or payload.get("noise_offence") not in _TIME_GATED_NOISE:
        return ""
    locked = set(mcp_server.load_holidays().keys())
    extra = payload.get("holiday_dates") or []
    merged = sorted(locked | set(extra))
    return ",".join(merged) if merged else "[]"


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = _s(payload.get("mode"))
    if mode == "cap603_plastics_ban":
        date1 = _s(payload.get("contravention_date"))
        offence = _s(payload.get("plastics_offence"))
    elif mode == "cap354_waste_disposal":
        date1 = _s(payload.get("offence_date"))
        offence = _s(payload.get("waste_offence"))
    elif mode == "cap311_air_pollution":
        date1 = ""
        offence = _s(payload.get("air_offence"))
    else:
        date1 = _s(payload.get("activity_date"))
        offence = _s(payload.get("noise_offence"))
    return [
        "env-penalties",
        mode,
        date1,
        offence,
        _s(payload.get("enforcement_stage")),
        _b(payload.get("medical_or_disability_exception")),
        _b(payload.get("is_subsequent_conviction")),
        _s(payload.get("continuing_days")),
        _s(payload.get("deposited_area_sqm")),
        _b(payload.get("emergency_public_danger_notified")),
        _s(payload.get("excess_emission_tonnes")),
        _s(payload.get("verbal_notice_unconfirmed_days")),
        _s(payload.get("local_minute_of_day")),
        _b(payload.get("has_valid_cnp")),
        _b(payload.get("in_designated_area")),
        _b(payload.get("domestic_diy_single_handheld_pme")),
        _s(payload.get("notice_lead_days")),
        _holidays_arg(payload),
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _compare_receipts(label: str, py_raw: dict[str, Any], lean_raw: dict[str, Any]) -> None:
    py_res = dict(py_raw)
    lean_res = dict(lean_raw)
    py_res.pop("fact_provenance", None)
    py_res.pop("lean_theorem_kinds", None)
    cov_complete = py_res.pop("holiday_coverage_complete", None)
    py_res.pop("holiday_coverage_years", None)
    py_res.pop("stale_weight_warning", None)
    if cov_complete is False:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"
        py_res.pop("verification_tier")
        lean_res.pop("verification_tier")
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = execute_tool(TOOL_NAME, vec["input"])
            proc = _run_lean(binary, _to_cli_args(vec["input"]))
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            _compare_receipts(vec["id"], py_res, lean_res)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_sweeps() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = []

    # Cap. 603 date & offence matrix
    for d in ("2024-04-21", "2024-04-22", "2024-10-21", "2024-10-22", "2026-06-15"):
        for off in (
            "s73_tableware_supply_display",
            "s77_other_plastic_supply_display",
            "s80_free_supply_or_promo_tissue",
            "s82_hotel_guesthouse_charge",
            "s67_prohibited_manufacture",
            "s77_oxo_degradable_supply_display",
        ):
            for stage in ("penalty_notice", "demand_notice", "magistrate_recovery_order", "court_prosecution"):
                cases.append(
                    {
                        "mode": "cap603_plastics_ban",
                        "contravention_date": d,
                        "plastics_offence": off,
                        "enforcement_stage": stage,
                        "medical_or_disability_exception": (stage == "penalty_notice" and d == "2026-06-15"),
                    }
                )

    # Cap. 354 s. 16B date & area cliffs + all waste offences
    for d in ("2014-08-03", "2014-08-04", "2026-01-01"):
        for area in (0, 20, 21, 500):
            cases.append(
                {
                    "mode": "cap354_waste_disposal",
                    "offence_date": d,
                    "waste_offence": "s16b_private_lot_construction_waste",
                    "deposited_area_sqm": area,
                    "is_subsequent_conviction": area == 500,
                    "continuing_days": 4,
                    "emergency_public_danger_notified": area == 500,
                }
            )
    for off in ("s16_unlicensed_waste_disposal", "s16a_unlawful_waste_deposition", "s17_chemical_waste_notice", "s20e_unpermitted_import_export"):
        for is_sub in (False, True):
            for emg in (False, True):
                cases.append(
                    {
                        "mode": "cap354_waste_disposal",
                        "offence_date": "2026-01-01",
                        "waste_offence": off,
                        "is_subsequent_conviction": is_sub,
                        "continuing_days": 7,
                        "emergency_public_danger_notified": emg,
                    }
                )

    # Cap. 311 all air offences & verbal confirmation cliffs
    for off in (
        "s10_abatement_notice_cease_operation",
        "s10_abatement_notice_other",
        "s12_best_practicable_means",
        "s13_unlicensed_specified_process",
        "s30_chimney_plant_notice",
        "s30a_licence_condition_breach",
    ):
        for is_sub in (False, True):
            p: dict[str, Any] = {
                "mode": "cap311_air_pollution",
                "air_offence": off,
                "is_subsequent_conviction": is_sub,
                "continuing_days": 3,
            }
            if off.startswith("s10_"):
                p["verbal_notice_unconfirmed_days"] = 8 if is_sub else 7
            cases.append(p)
    for is_sub in (False, True):
        cases.append(
            {
                "mode": "cap311_air_pollution",
                "air_offence": "s30b_power_plant_excess_emission",
                "is_subsequent_conviction": is_sub,
                "excess_emission_tonnes": 42,
            }
        )

    # Cap. 400 time/day/holiday/CNP/DIY/NAN cliffs (incl. out-of-coverage 2029 year)
    for d in ("2026-07-01", "2026-07-02", "2026-07-05", "2029-05-01"):
        for minute in (0, 419, 420, 720, 1139, 1140, 1379, 1380, 1439):
            cases.append(
                {
                    "mode": "cap400_noise_control",
                    "noise_offence": "s6_1_pme_construction",
                    "activity_date": d,
                    "local_minute_of_day": minute,
                    "has_valid_cnp": minute == 1140,
                    "domestic_diy_single_handheld_pme": minute == 0,
                    "is_subsequent_conviction": minute == 419,
                    "continuing_days": 2,
                }
            )
            cases.append(
                {
                    "mode": "cap400_noise_control",
                    "noise_offence": "s4_domestic_night_holiday",
                    "activity_date": d,
                    "local_minute_of_day": minute,
                }
            )
    for in_desig in (False, True):
        cases.append(
            {
                "mode": "cap400_noise_control",
                "noise_offence": "s6_2_pcw_designated_area",
                "activity_date": "2026-07-02",
                "local_minute_of_day": 1200,
                "in_designated_area": in_desig,
                "has_valid_cnp": False,
                "holiday_dates": ["2026-07-02"],
            }
        )
    for lead in (20, 21, 22):
        cases.append(
            {
                "mode": "cap400_noise_control",
                "noise_offence": "s13_noise_abatement_notice",
                "notice_lead_days": lead,
                "is_subsequent_conviction": lead == 22,
                "continuing_days": 3,
            }
        )
    cases.append({"mode": "cap400_noise_control", "noise_offence": "s5_domestic_any_time"})

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = execute_tool(TOOL_NAME, payload)
            proc = _run_lean(binary, _to_cli_args(payload))
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            _compare_receipts(f"case-{idx}", py_res, lean_res)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs_with_json_error() -> None:
    binary = _require_binary()
    bad_arg_lists: list[list[str]] = [
        ["env-penalties", "too_few_args"],
        ["env-penalties", "bad_mode", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
        ["env-penalties", "cap603_plastics_ban", " 2024-04-22", "s73_tableware_supply_display", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
        ["env-penalties", "cap603_plastics_ban", "2024-04-22 ", "s73_tableware_supply_display", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
        ["env-penalties", "cap603_plastics_ban", "2024-02-30", "s73_tableware_supply_display", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
        ["env-penalties", "cap354_waste_disposal", "2026-01-01", "s16b_private_lot_construction_waste", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
        ["env-penalties", "cap311_air_pollution", "", "s30b_power_plant_excess_emission", "", "", "", "1", "", "", "5", "", "", "", "", "", "", ""],
        ["env-penalties", "cap311_air_pollution", "", "s30b_power_plant_excess_emission", "", "", "", "", "", "", "0", "", "", "", "", "", "", ""],
        ["env-penalties", "cap400_noise_control", "2026-07-02", "s6_1_pme_construction", "", "", "", "", "", "", "", "", "1440", "", "", "", "", ""],
        ["env-penalties", "cap400_noise_control", "2026-07-02", "s5_domestic_any_time", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(binary, args)
        assert proc.returncode == 1, f"Expected exit 1 for {args}, got {proc.returncode}: {proc.stdout}"
        err_doc = json.loads(proc.stdout)
        assert err_doc.get("ok") is False
        assert isinstance(err_doc.get("error"), str) and err_doc["error"]


def test_explicit_missing_hk_rules_bin_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist-hk-rules"
    monkeypatch.setenv("HK_RULES_BIN", str(missing))
    with pytest.raises(FileNotFoundError, match="HK_RULES_BIN"):
        _find_lean_binary()
