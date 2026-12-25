"""Python-vs-Lean 4.36.0 differential parity for Cap. 112 provisional tax, surcharges and additional tax (#324)."""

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
from hk_rules_mcp.mcp_server import execute_tool, load_holiday_coverage_years, load_holidays
from hk_rules_mcp.rules.cap112_provisional_surcharge import (
    ADDITIONAL_TAX_LEAN_THEOREMS,
    GROUNDS,
    HOLDOVER_LEAN_THEOREMS,
    MAX_CENTS,
    MAX_PAYMENTS,
    MAX_WEATHER_DATES,
    SURCHARGE_LEAN_THEOREMS,
    TAX_TYPES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_provisional_tax_holdover_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap112_provisional_surcharge.json"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))
BREACHES = (
    "incorrect_return_or_information",
    "refund_not_notified",
    "return_not_filed_in_time",
    "chargeability_not_notified",
    "foreign_tax_change_not_notified",
    "mutual_agreement_information",
    "transfer_pricing_adjustment",
    "corresponding_relief_or_advance_pricing",
    "section_15j_or_schedules_17fc_17fd",
    "top_up_tax_return",
)
BREACH_STARTS: dict[str, list[str]] = {
    "incorrect_return_or_information": ["2010-03-12"],
    "refund_not_notified": ["2019-04-01", "2024-05-31", "2025-02-28"],
    "return_not_filed_in_time": ["2010-03-12"],
    "chargeability_not_notified": ["2010-03-12"],
    "foreign_tax_change_not_notified": ["2018-07-13"],
    "mutual_agreement_information": ["2018-07-13"],
    "transfer_pricing_adjustment": ["2018-07-13", "2019-04-01"],
    "corresponding_relief_or_advance_pricing": ["2018-07-13"],
    "section_15j_or_schedules_17fc_17fd": ["2023-01-01", "2024-07-05"],
    "top_up_tax_return": ["2025-06-06"],
}

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "stale_weight_warning",
    "notes",
    "deadline_note",
    "effect_note",
    "severe_weather_note",
    "discretion_note",
    "due_date_note",
    "objection_note",
    "limits_note",
    "breach_date_note",
    "ceiling_note",
    "several_breaches_note",
    "law_note",
    "assumption_note",
    "procedure_note",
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


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _opt_b(payload: dict[str, Any], key: str) -> str:
    if key not in payload:
        return "-"
    return "true" if payload[key] else "false"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "holdover":
        args = [
            "cap112-provisional-surcharge",
            "holdover",
            payload["tax_type"],
            payload["ground"],
            payload["notice_date"],
            payload["due_date"],
            _opt_s(payload, "second_due_date"),
            _opt_s(payload, "application_date"),
            _opt_s(payload, "current_year_cents"),
            _opt_s(payload, "prior_year_cents"),
            _opt_s(payload, "estimated_sum_cents"),
            HOLIDAYS_CSV if HOLIDAYS_CSV else "-",
            COVERAGE_YEARS_CSV if COVERAGE_YEARS_CSV else "-",
        ]
        if "severe_weather_dates" in payload:
            ws = payload["severe_weather_dates"]
            args.append(str(len(ws)))
            args.extend(ws)
        else:
            args.append("-")
        return args
    if mode == "surcharge":
        payments = payload.get("payments", [])
        args = [
            "cap112-provisional-surcharge",
            "surcharge",
            payload["due_date"],
            str(payload["amount_due_cents"]),
            payload["as_of_date"],
            _opt_s(payload, "second_due_date"),
            _opt_s(payload, "second_amount_cents"),
            str(len(payments)),
        ]
        for p in payments:
            args.extend([p["date"], str(p["amount_cents"])])
        return args
    if mode == "additional_tax":
        return [
            "cap112-provisional-surcharge",
            "additional_tax",
            payload["breach"],
            str(payload["undercharged_tax_cents"]),
            _opt_s(payload, "breach_date"),
            _opt_b(payload, "reasonable_excuse"),
            _opt_b(payload, "prosecuted"),
            _opt_b(payload, "reasonable_efforts"),
        ]
    raise ValueError(f"Unknown mode: {mode}")


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=15,
    )


def _strip_py_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_py_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_py_only(v) for v in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> tuple[dict[str, Any], dict[str, Any]]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"[{label}] Lean failed: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_py_only(py_res)
    assert lean_res == py_cmp, f"[{label}] mismatch\n  payload={payload}\n  lean={lean_res}\n  py={py_cmp}"
    if py_res["verification_tier"] == "tier3_lean4_proved":
        assert py_res["lean_theorems"], label
        assert py_res["lean_theorem_kinds"], label
        assert set(py_res["lean_theorem_kinds"]) == set(py_res["lean_theorems"]), label
    else:
        assert py_res["verification_tier"] == "tier1_official_vectors", label
        assert py_res["lean_theorems"] == [], label
        assert not py_res.get("lean_theorem_kinds"), label
        assert lean_res["verification_tier"] == "tier1_official_vectors", label
        assert lean_res["lean_theorems"] == [], label
    return py_res, lean_res


def _assert_lean_rejects(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"[{label}] expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    parsed = json.loads(proc.stdout)
    assert parsed["ok"] is False, f"[{label}] expected ok=false, got {parsed}"


def test_theorem_kinds_registered() -> None:
    all_thms = (
        *HOLDOVER_LEAN_THEOREMS,
        *SURCHARGE_LEAN_THEOREMS,
        *ADDITIONAL_TAX_LEAN_THEOREMS,
    )
    assert len(all_thms) == 20
    assert len(set(all_thms)) == 20
    for fq in all_thms:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Missing/wrong kind for {fq}"


def test_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 17
    for v in vectors:
        py_res, lean_res = _assert_parity(lean_bin, v["input"], v["id"])
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"


def test_holdover_boundaries_and_stepdown(lean_bin: Path) -> None:
    # 90% threshold cliffs across tax types and bases
    for prior in (1, 10, 99, 100, 101, 30_000_000, MAX_CENTS):
        limit = -(-prior * 90 // 100)
        for cur in {0, max(0, limit - 1), limit, min(MAX_CENTS, limit + 1)}:
            _assert_parity(
                lean_bin,
                {
                    "mode": "holdover",
                    "tax_type": "salaries",
                    "ground": "reduced_income",
                    "notice_date": "2026-08-05",
                    "due_date": "2027-01-04",
                    "current_year_cents": cur,
                    "prior_year_cents": prior,
                },
                f"holdover-90-{prior}-{cur}",
            )
    # Dual bases and ceased grounds
    for tax in ("profits", "property"):
        for cur in (99, 100, 101):
            _assert_parity(
                lean_bin,
                {
                    "mode": "holdover",
                    "tax_type": tax,
                    "ground": "ceased",
                    "notice_date": "2026-08-05",
                    "due_date": "2027-01-04",
                    "current_year_cents": cur,
                    "prior_year_cents": 100,
                    "estimated_sum_cents": 101,
                },
                f"holdover-ceased-{tax}-{cur}",
            )
    # Every valid ground/tax pair
    for ground, sections in GROUNDS.items():
        for tax in sections:
            compares = ground == "reduced_income" or (ground == "ceased" and tax != "salaries")
            payload: dict[str, Any] = {
                "mode": "holdover",
                "tax_type": tax,
                "ground": ground,
                "notice_date": "2025-02-28",
                "due_date": "2025-02-28",
                "application_date": "2025-03-14",
            }
            if compares:
                payload["current_year_cents"] = 50
                payload["prior_year_cents"] = 100
            _assert_parity(lean_bin, payload, f"holdover-pair-{tax}-{ground}")

    # Weather omitted vs empty vs 60 dates + Christmas rollover chain
    for weather in (None, [], ["2026-09-25"], ["2026-05-04"] * MAX_WEATHER_DATES):
        payload = {
            "mode": "holdover",
            "tax_type": "salaries",
            "ground": "new_allowance",
            "notice_date": "2026-09-11",
            "due_date": "2026-10-02",
        }
        if weather is not None:
            payload["severe_weather_dates"] = weather
        _assert_parity(lean_bin, payload, f"holdover-weather-{len(weather) if weather is not None else 'omit'}")

    # Holiday coverage step-down cases (must drop to tier1, clear lean_theorems and lean_theorem_kinds, emit stale_weight_warning)
    stepdown_cases = [
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2027-12-20", "due_date": "2028-02-15"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2027-09-01", "due_date": "2028-02-23"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2027-12-17", "due_date": "2028-01-05"},
        {
            "mode": "holdover",
            "tax_type": "salaries",
            "ground": "new_allowance",
            "notice_date": "2027-12-17",
            "due_date": "2028-01-05",
            "severe_weather_dates": ["2027-12-31"],
        },
    ]
    for i, case in enumerate(stepdown_cases):
        py_res, lean_res = _assert_parity(lean_bin, case, f"holdover-stepdown-{i}")
        assert py_res["holiday_coverage_complete"] is False
        assert lean_res["holiday_coverage_complete"] is False
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert not py_res.get("lean_theorem_kinds")
        assert "stale_weight_warning" in py_res

    # Explicit empty weather list on 2027-12-17 prevents next-year assumption -> stays Tier 3!
    py_ok, lean_ok = _assert_parity(
        lean_bin,
        {
            "mode": "holdover",
            "tax_type": "salaries",
            "ground": "new_allowance",
            "notice_date": "2027-12-17",
            "due_date": "2028-01-05",
            "severe_weather_dates": [],
        },
        "holdover-explicit-empty-weather-tier3",
    )
    assert py_ok["holiday_coverage_complete"] is True
    assert py_ok["verification_tier"] == "tier3_lean4_proved"
    assert lean_ok["verification_tier"] == "tier3_lean4_proved"


def test_surcharge_and_additional_tax_boundaries(lean_bin: Path) -> None:
    # Six-month month-end clamping and due_date cutoff
    for due, ends in (
        ("2012-02-09", "2012-08-09"),
        ("2025-08-29", "2026-02-28"),
        ("2025-08-30", "2026-02-28"),
        ("2026-08-31", "2027-02-28"),
    ):
        for offset in (-1, 0, 1):
            as_of = (date.fromisoformat(ends) + timedelta(days=offset)).isoformat()
            _assert_parity(
                lean_bin,
                {"mode": "surcharge", "due_date": due, "amount_due_cents": 10_000_001, "as_of_date": as_of},
                f"surcharge-clamp-{due}-{as_of}",
            )
    # 60 payments boundary
    _assert_parity(
        lean_bin,
        {
            "mode": "surcharge",
            "due_date": "2026-01-05",
            "amount_due_cents": 100,
            "as_of_date": "2026-08-01",
            "payments": [{"date": "2026-01-05", "amount_cents": 1}] * MAX_PAYMENTS,
        },
        "surcharge-60-payments",
    )
    # All 10 breaches across start-1/start/start+1 and bar flags
    for breach in BREACHES:
        starts = BREACH_STARTS[breach]
        earliest = min(starts)
        for tax in (0, 1, MAX_CENTS):
            _assert_parity(
                lean_bin,
                {"mode": "additional_tax", "breach": breach, "undercharged_tax_cents": tax},
                f"addtax-{breach}-{tax}",
            )
        for st in starts:
            for d_off in (-1, 0, 1):
                day = (date.fromisoformat(st) + timedelta(days=d_off)).isoformat()
                if day < earliest:
                    continue
                _assert_parity(
                    lean_bin,
                    {"mode": "additional_tax", "breach": breach, "undercharged_tax_cents": 5_000_000, "breach_date": day},
                    f"addtax-date-{breach}-{day}",
                )
        if breach == "transfer_pricing_adjustment":
            for eff in (False, True):
                _assert_parity(
                    lean_bin,
                    {"mode": "additional_tax", "breach": breach, "undercharged_tax_cents": 5_000_000, "reasonable_efforts": eff},
                    f"addtax-tp-{eff}",
                )
        else:
            for exc in (False, True):
                for pros in (False, True):
                    _assert_parity(
                        lean_bin,
                        {
                            "mode": "additional_tax",
                            "breach": breach,
                            "undercharged_tax_cents": 5_000_000,
                            "breach_date": earliest,
                            "reasonable_excuse": exc,
                            "prosecuted": pros,
                        },
                        f"addtax-bar-{breach}-{exc}-{pros}",
                    )


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(3242026)

    # Holdover fuzz
    for i in range(60):
        ground = rng.choice(list(GROUNDS))
        tax = rng.choice(list(GROUNDS[ground]))
        notice_d = date(2025, 2, 28) + timedelta(days=rng.randint(0, 1200))
        due_d = notice_d + timedelta(days=rng.randint(0, 220))
        payload: dict[str, Any] = {
            "mode": "holdover",
            "tax_type": tax,
            "ground": ground,
            "notice_date": notice_d.isoformat(),
            "due_date": due_d.isoformat(),
        }
        if rng.random() < 0.5:
            payload["second_due_date"] = (due_d + timedelta(days=rng.randint(1, 120))).isoformat()
        if rng.random() < 0.6:
            payload["application_date"] = (notice_d + timedelta(days=rng.randint(0, 260))).isoformat()
        if ground == "reduced_income" or (ground == "ceased" and tax != "salaries"):
            payload["current_year_cents"] = rng.randint(0, 50_000_000)
            choice = rng.choice(("prior", "est", "both"))
            if choice in ("prior", "both"):
                payload["prior_year_cents"] = rng.randint(1, 50_000_000)
            if choice in ("est", "both"):
                payload["estimated_sum_cents"] = rng.randint(1, 50_000_000)
        w_choice = rng.choice(("omit", "empty", "some"))
        if w_choice == "empty":
            payload["severe_weather_dates"] = []
        elif w_choice == "some":
            k = rng.randint(1, 4)
            payload["severe_weather_dates"] = [
                (notice_d + timedelta(days=rng.randint(10, 30))).isoformat() for _ in range(k)
            ]
        _assert_parity(lean_bin, payload, f"fuzz-holdover-{i}")

    # Surcharge fuzz
    for i in range(80):
        due_d = date(2012, 2, 9) + timedelta(days=rng.randint(0, 6000))
        as_of_d = due_d + timedelta(days=rng.randint(-30, 300))
        payload = {
            "mode": "surcharge",
            "due_date": due_d.isoformat(),
            "amount_due_cents": rng.randint(1, 20_000_000),
            "as_of_date": as_of_d.isoformat(),
        }
        if rng.random() < 0.5:
            payload["second_due_date"] = (due_d + timedelta(days=rng.randint(1, 120))).isoformat()
            payload["second_amount_cents"] = rng.randint(1, 20_000_000)
        p_count = rng.randint(0, 5)
        if p_count:
            payments = []
            for _ in range(p_count):
                pd = as_of_d - timedelta(days=rng.randint(0, 260))
                payments.append({"date": pd.isoformat(), "amount_cents": rng.randint(1, 15_000_000)})
            rng.shuffle(payments)
            payload["payments"] = payments
        _assert_parity(lean_bin, payload, f"fuzz-surcharge-{i}")

    # Additional tax fuzz
    for i in range(60):
        breach = rng.choice(BREACHES)
        payload = {
            "mode": "additional_tax",
            "breach": breach,
            "undercharged_tax_cents": rng.randint(0, 100_000_000),
        }
        if rng.random() < 0.65:
            earliest = date.fromisoformat(min(BREACH_STARTS[breach]))
            payload["breach_date"] = (earliest + timedelta(days=rng.randint(0, 3000))).isoformat()
        if breach == "transfer_pricing_adjustment":
            if rng.random() < 0.6:
                payload["reasonable_efforts"] = rng.choice((False, True))
        else:
            if rng.random() < 0.5:
                payload["reasonable_excuse"] = rng.choice((False, True))
            if rng.random() < 0.5:
                payload["prosecuted"] = rng.choice((False, True))
        _assert_parity(lean_bin, payload, f"fuzz-addtax-{i}")


def test_strict_negative_parity(lean_bin: Path) -> None:
    # Bad mode & arity
    _assert_lean_rejects(lean_bin, ["cap112-provisional-surcharge"], "no-mode")
    _assert_lean_rejects(lean_bin, ["cap112-provisional-surcharge", "bad"], "bad-mode")
    _assert_lean_rejects(lean_bin, ["cap112-provisional-surcharge", "holdover"], "holdover-short")
    _assert_lean_rejects(lean_bin, ["cap112-provisional-surcharge", "surcharge", "2026-01-05"], "surcharge-short")
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "additional_tax", "incorrect_return_or_information", "100", "-", "-", "-"],
        "addtax-short",
    )
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "additional_tax", "incorrect_return_or_information", "100", "-", "-", "-", "-", "extra"],
        "addtax-extra",
    )

    # Whitespace-padded & malformed dates (required and optional) + "none" sentinel
    for bad_date in (" 2026-06-01", "2026-06-01 ", "2026-6-1", "2026-02-30", "2100-01-01", "none", " -", "- ", ""):
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "surcharge", bad_date, "100", "2026-07-01", "-", "-", "0"],
            f"bad-surcharge-due-{bad_date!r}",
        )
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "surcharge", "2026-01-05", "100", "2026-07-01", bad_date, "10", "0"],
            f"bad-surcharge-second-due-{bad_date!r}",
        )
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "additional_tax", "incorrect_return_or_information", "100", bad_date, "-", "-", "-"],
            f"bad-addtax-date-{bad_date!r}",
        )

    # Whitespace-padded & leading-zero ints, bools, enums & "none" sentinel
    for bad_int in (" 100", "100 ", "+100", "-1", "0", "00100", str(MAX_CENTS + 1), "1.0", "none", ""):
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "surcharge", "2026-01-05", bad_int, "2026-07-01", "-", "-", "0"],
            f"bad-amt-{bad_int!r}",
        )
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "holdover", "salaries", "new_allowance", "2026-08-05", "2027-01-04", "-", "-", "-", "-", "-", "-", "002026", "-"],
        "bad-cov-year-leading-zero",
    )
    for bad_bool in (" true", "false ", "True", "1", "0", "yes", "none", " -", "- ", ""):
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "additional_tax", "incorrect_return_or_information", "100", "-", bad_bool, "-", "-"],
            f"bad-bool-{bad_bool!r}",
        )
    for bad_tax in (" salaries", "salaries ", "other", "none"):
        _assert_lean_rejects(
            lean_bin,
            ["cap112-provisional-surcharge", "holdover", bad_tax, "new_allowance", "2026-08-05", "2027-01-04", "-", "-", "-", "-", "-", "-", "-", "-"],
            f"bad-tax-{bad_tax!r}",
        )

    # List maxItems + 1 & sentinel/count mismatches
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "holdover", "salaries", "new_allowance", "2026-08-05", "2027-01-04", "-", "-", "-", "-", "-", "-", "-", "-", "2026-08-20"],
        "weather-after-omit-sentinel",
    )
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "holdover", "salaries", "new_allowance", "2026-08-05", "2027-01-04", "-", "-", "-", "-", "-", "-", "-", str(MAX_WEATHER_DATES + 1), *(["2026-08-20"] * (MAX_WEATHER_DATES + 1))],
        "weather-61",
    )
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "surcharge", "2026-01-05", "100", "2026-07-01", "-", "-", str(MAX_PAYMENTS + 1), *(["2026-01-05", "1"] * (MAX_PAYMENTS + 1))],
        "payments-61",
    )
    _assert_lean_rejects(
        lean_bin,
        ["cap112-provisional-surcharge", "surcharge", "2026-01-05", "100", "2026-07-01", "-", "-", "1", "2026-01-05"],
        "payments-truncated",
    )

    # Matching Python ValueError + Lean exit 1 / ok=false for domain errors
    domain_cases: list[dict[str, Any]] = [
        {"mode": "holdover", "tax_type": "property", "ground": "new_allowance", "notice_date": "2026-08-05", "due_date": "2027-01-04"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2025-02-27", "due_date": "2027-01-04"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2026-08-05", "due_date": "2026-08-04"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2026-08-05", "due_date": "2027-01-04", "second_due_date": "2027-01-04"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "new_allowance", "notice_date": "2026-08-05", "due_date": "2027-01-04", "application_date": "2026-08-04"},
        {"mode": "holdover", "tax_type": "salaries", "ground": "ceased", "notice_date": "2026-08-05", "due_date": "2027-01-04", "current_year_cents": 100},
        {"mode": "holdover", "tax_type": "salaries", "ground": "reduced_income", "notice_date": "2026-08-05", "due_date": "2027-01-04", "current_year_cents": 100},
        {"mode": "surcharge", "due_date": "2012-02-08", "amount_due_cents": 100, "as_of_date": "2012-08-09"},
        {"mode": "surcharge", "due_date": "2026-01-05", "amount_due_cents": 100, "as_of_date": "2026-07-06", "second_due_date": "2026-04-08"},
        {"mode": "surcharge", "due_date": "2026-01-05", "amount_due_cents": 100, "as_of_date": "2026-07-06", "second_amount_cents": 50},
        {"mode": "surcharge", "due_date": "2026-01-05", "amount_due_cents": 100, "as_of_date": "2026-07-06", "payments": [{"date": "2026-07-07", "amount_cents": 1}]},
        {"mode": "additional_tax", "breach": "incorrect_return_or_information", "undercharged_tax_cents": 100, "breach_date": "2010-03-11"},
        {"mode": "additional_tax", "breach": "top_up_tax_return", "undercharged_tax_cents": 100, "breach_date": "2025-06-05"},
        {"mode": "additional_tax", "breach": "transfer_pricing_adjustment", "undercharged_tax_cents": 100, "prosecuted": True},
        {"mode": "additional_tax", "breach": "incorrect_return_or_information", "undercharged_tax_cents": 100, "reasonable_efforts": True},
    ]
    for i, case in enumerate(domain_cases):
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        _assert_lean_rejects(lean_bin, _payload_to_cli_args(case), f"domain-{i}")
