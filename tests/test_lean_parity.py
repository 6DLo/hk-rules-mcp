"""Differential parity oracle comparing pure-Python `hk_rules_mcp/engine.py` against compiled Lean 4 `hk-rules`.

- On fast Python-only runs (`--fast` / laptops without Lean installed), skips cleanly unless
  `HK_RULES_REQUIRE_LEAN=1` is set.
- Whenever `.lake/build/bin/hk-rules` is present (and in the Lean CI job), asserts cent-for-cent and
  boolean-for-boolean equivalence of the kernel-level `engine.*` functions exercised below.
- Receipts as returned by `execute_tool` (regime metadata, tiers, warnings, NAR1 band selection, QMAS,
  every lease band, flat-rate Profits Tax, ...) are compared in `tests/suites/test_lean_parity_tool_level.py`;
  published IRD / Labour Department worked examples are checked in `tests/suites/test_statute_oracle.py`.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp import engine  # noqa: E402


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    if sys.platform == "win32":
        try:
            with p.open("rb") as fh:
                if fh.read(4) == b"\x7fELF":
                    return False
        except OSError:
            return False
    return True


def resolve_binary() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if _is_runnable_binary(p):
            return p
    if sys.platform == "win32":
        exe_candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_candidate):
            return exe_candidate
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(candidate):
        return candidate
    raise FileNotFoundError(
        f"Compiled Lean binary not found at {candidate}. "
        "Run `python3 scripts/lean_audit.py --emit-generated && lake build HKRules HKRulesRegistry hk-rules` "
        "(or `bash scripts/check.sh`) first."
    )


def invoke_lean(args: list[str]) -> dict[str, Any]:
    binary = resolve_binary()
    proc = subprocess.run(
        [str(binary), *args],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return json.loads(proc.stdout)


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


def test_cap117_python_vs_lean_differential_parity() -> None:
    lean_grid = invoke_lean(["sample-grid"])["stamp_duty_grid"]
    py_grid = engine.emit_boundary_grid()
    assert py_grid == lean_grid

    probe_cents = [
        0, 100, 400_000_000, 400_000_001, 432_378_000, 432_378_001,
        460_000_000, 493_548_000, 664_286_000, 1_008_000_000,
        2_173_912_000, 10_000_000_000, 10_500_000_000, 10_957_447_000, 11_000_000_000,
    ]
    for c in probe_cents:
        for kind in ("residential", "non_residential", "stock", "lease"):
            py_res = engine.eval_stamp(kind, c, "2026-12-13", 2)
            ln_res = invoke_lean(["stamp", kind, str(c), "2026-12-13", "2"])
            assert py_res["duty_cents"] == ln_res["duty_cents"], f"Mismatch on {kind}@{c}"

    s1p2_thresholds = [
        200_000_000,
        217_647_000,
        300_000_000,
        329_033_000,
        400_000_000,
        442_858_000,
        600_000_000,
        672_000_000,
        2_000_000_000,
        2_173_913_000,
    ]
    s1p2_probes = [0, 100, 660_000, 660_001]
    for b in s1p2_thresholds:
        for delta in (-100, -1, 0, 1, 333, 334, 1_000):
            s1p2_probes.append(b + delta)
    s1p2_probes.append(3_000_000_000)

    for c in s1p2_probes:
        py_s1 = engine.eval_stamp("scale1_part2", c, "2026-12-13", 0)
        ln_s1 = invoke_lean(["stamp", "scale1_part2", str(c), "2026-12-13", "0"])
        assert py_s1["duty_cents"] == ln_s1["duty_cents"], f"Mismatch on scale1_part2@{c}"
        assert py_s1["scale3_duty_cents"] == ln_s1["scale3_duty_cents"]
        assert py_s1["band_explanation"] == ln_s1["band_explanation"]



def test_cap117_pre_2025_cutoff_python_vs_lean_parity() -> None:
    """Issue #112: both engines fail closed before 2025-02-26 and agree across both regime cutoffs."""
    for kind in ("residential", "non_residential", "stock", "lease"):
        for date in ("2022-06-01", "2024-06-01", "2025-02-25"):
            with pytest.raises(ValueError, match="on or after 2025-02-26"):
                engine.eval_stamp(kind, 350_000_000, date, 2)
            proc = subprocess.run(
                [str(resolve_binary()), "stamp", kind, "350000000", date, "2"],
                check=False,
                text=True,
                capture_output=True,
                timeout=10,
            )
            assert proc.returncode == 1, f"Expected exit code 1 for {kind}@{date}, got {proc.returncode}: {proc.stdout}"
            ln_res = json.loads(proc.stdout)
            assert ln_res["ok"] is False, f"Lean accepted {kind}@{date}"
            assert "on or after 2025-02-26" in ln_res["error"]

        for date in ("2025-02-26", "2026-02-25", "2026-02-26", "2026-12-13"):
            for c in (0, 350_000_000, 400_000_000, 400_000_001, 2_000_000_000, 11_000_000_000):
                py_res = engine.eval_stamp(kind, c, date, 2)
                ln_res = invoke_lean(["stamp", kind, str(c), date, "2"])
                assert py_res["duty_cents"] == ln_res["duty_cents"], f"Mismatch on {kind}@{c}@{date}"
                assert py_res["regime_applied"] == ln_res["regime_applied"], f"Regime mismatch on {kind}@{date}"

    # The historical Part 2 of Scale 1 schedule keeps accepting pre-2025 dates in both engines.
    py_s1 = engine.eval_stamp("scale1_part2", 200_000_000, "2019-06-01", 0)
    ln_s1 = invoke_lean(["stamp", "scale1_part2", "200000000", "2019-06-01", "0"])
    assert ln_s1["ok"] is True
    assert py_s1["duty_cents"] == ln_s1["duty_cents"]


def test_cap117_stock_and_lease_full_receipt_python_vs_lean_parity() -> None:
    """Issue #144: stock and lease receipts match field for field (tier and theorem names included),
    the pre-2025-02-26 refusal text is identical, and nothing changes across the 2026-02-26 cutoff."""
    # Amounts on both sides of every HK$100 rent step, HK$200 / HK$400 band point and HK$1,000 note
    # step at several magnitudes, plus a deterministic spread that hits 25 different residues mod
    # HK$1,000 (7_919_993_171 is coprime to 100_000).
    amounts = [0, 1, 99, 100, 9_999, 10_000, 10_001, 19_999, 20_000, 20_001, 39_999, 40_000, 40_001]
    for step in (100_000, 1_000_000, 12_345_600_000, 10**15):
        amounts += [step - 1, step, step + 1]
    amounts += [(i * 7_919_993_171) % 10**12 for i in range(1, 26)]

    def _assert_same_receipt(kind: str, cents: int, date: str, extra: int) -> None:
        py_res = engine.eval_stamp(kind, cents, date, extra)
        ln_res = invoke_lean(["stamp", kind, str(cents), date, str(extra)])
        assert py_res == ln_res, f"Receipt mismatch on {kind}@{cents}@{date}@{extra}"
        assert py_res["verification_tier"] == "tier3_lean4_proved"

    for c in amounts:
        for nav in (0, c // 2, c, c + 1):
            _assert_same_receipt("stock", c, "2026-03-01", nav)
        for band in (0, 1, 2, 3, 10**6):
            _assert_same_receipt("lease", c, "2026-03-01", band)

    for date in ("2025-02-26", "2025-12-31", "2026-02-25", "2026-02-26", "2026-12-13", "2031-01-01"):
        for kind, cents, extra in (
            ("stock", 123_456_789, 0),
            ("stock", 1, 100_000_001),
            ("lease", 12_345_678, 1),
            ("lease", 20_001, 2),
        ):
            _assert_same_receipt(kind, cents, date, extra)

    for kind in ("stock", "lease"):
        for date in ("1999-12-31", "2023-11-16", "2025-02-25"):
            with pytest.raises(ValueError) as exc_info:
                engine.eval_stamp(kind, 123_456_789, date, 2)
            proc = subprocess.run(
                [str(resolve_binary()), "stamp", kind, "123456789", date, "2"],
                check=False,
                text=True,
                capture_output=True,
                timeout=10,
            )
            assert proc.returncode == 1, f"Expected exit code 1 for {kind}@{date}, got {proc.returncode}: {proc.stdout}"
            ln_res = json.loads(proc.stdout)
            assert ln_res == {"ok": False, "error": str(exc_info.value)}, f"Refusal mismatch on {kind}@{date}"


def test_cap57_468_python_vs_lean_differential_parity() -> None:
    schedules = [
        ([("2026-01-31", 200), ("2026-02-07", 200), ("2026-02-14", 180), ("2026-02-21", 100)], 0),
        ([("2026-01-31", 100), ("2026-02-07", 100), ("2026-02-14", 500), ("2026-02-21", 200)], 0),
        ([("2026-01-31", 100), ("2026-02-07", 100), ("2026-02-14", 500), ("2026-02-21", 200)], 3),
        ([("2026-01-17", 175), ("2026-01-24", 175)], 0),
    ]
    for pairs, prior in schedules:
        recs = [{"week_end_date": d, "hours_tenths": t} for d, t in pairs]
        spec = ",".join(f"{d}:{t}" for d, t in pairs)
        py_res = engine.eval_emp468(recs, prior)
        ln_res = invoke_lean(["emp468", spec, str(prior)])
        assert py_res["week_verdicts"] == ln_res["week_verdicts"]
        assert py_res["is_continuous_contract"] == ln_res["is_continuous_contract"]

    # Issue #107: prior_week_hours_tenths feed the 68-hour window for the first 3 records.
    sub17 = [("2026-01-31", 100), ("2026-02-07", 100), ("2026-02-14", 200), ("2026-02-21", 200)]
    for prior, prior_hours in (
        (52, []),
        (52, [200]),
        (52, [200, 200]),
        (52, [200, 200, 180]),
        (52, [200, 200, 170]),
        (2, [300, 300]),
        (1, [400]),
        (3, [0, 0, 0]),
    ):
        recs = [{"week_end_date": d, "hours_tenths": t} for d, t in sub17]
        spec = ",".join(f"{d}:{t}" for d, t in sub17)
        py_res = engine.eval_emp468(recs, prior, prior_hours)
        ln_res = invoke_lean(["emp468", spec, str(prior), ",".join(str(h) for h in prior_hours)])
        assert py_res["week_verdicts"] == ln_res["week_verdicts"], (prior, prior_hours)
        assert py_res["is_continuous_contract"] == ln_res["is_continuous_contract"], (prior, prior_hours)


def test_cap117_stamping_rollover_python_vs_lean_differential_parity() -> None:
    from hk_rules_mcp.mcp_server import load_holidays

    gazetted_holidays = load_holidays()
    hol_csv_full = ",".join(sorted(gazetted_holidays.keys()))

    # 30 diverse scenarios across leap years, year boundaries, non-holiday Saturdays,
    # 1823 gazetted holiday clusters, and multi-day T8/Black Rainstorm streaks
    cases: list[tuple[str, str, dict[str, str], list[str]]] = [
        # Leap-year 2024 Feb 29 vs non-leap 2025/2026 Feb->Mar transitions
        ("2024-01-29", "2024-02-28", {}, []),
        ("2024-01-30", "2024-02-29", {}, []),
        ("2024-01-30", "2024-03-01", {}, []),
        ("2024-01-31", "2024-03-01", {}, []),
        ("2024-02-29", "2024-03-30", {}, []),
        ("2025-01-30", "2025-03-01", gazetted_holidays, []),
        ("2026-01-30", "2026-03-02", gazetted_holidays, []),  # 2026-03-01 is Sunday -> 2026-03-02
        ("2026-01-30", "2026-03-03", gazetted_holidays, []),
        # Non-holiday Saturdays (must NOT roll over to Monday)
        ("2026-05-07", "2026-06-06", gazetted_holidays, []),
        ("2026-05-07", "2026-06-08", gazetted_holidays, []),
        ("2026-07-09", "2026-08-08", gazetted_holidays, []),
        ("2026-07-09", "2026-08-10", gazetted_holidays, []),
        # Plain Sunday rollovers
        ("2026-05-08", "2026-06-08", gazetted_holidays, []),
        ("2026-05-08", "2026-06-09", gazetted_holidays, []),
        # Year-boundary & Friday holiday landing on non-holiday Saturday (2027-01-01 -> Sat 2027-01-02!)
        ("2025-12-02", "2026-01-02", gazetted_holidays, []),
        ("2026-12-02", "2027-01-02", gazetted_holidays, []),
        ("2026-12-02", "2027-01-04", gazetted_holidays, []),
        ("2026-12-15", "2027-01-14", gazetted_holidays, []),
        # Gazetted 1823 multi-day holiday clusters (LNY 2026, Easter/Ching Ming 5-day 2026, Xmas 2026, LNY 2027)
        ("2026-01-18", "2026-02-20", gazetted_holidays, []),
        ("2026-01-18", "2026-02-21", gazetted_holidays, []),
        ("2026-03-04", "2026-04-08", gazetted_holidays, []),  # 5-day Easter + Ching Ming streak
        ("2026-03-04", "2026-04-09", gazetted_holidays, []),
        ("2026-11-25", "2026-12-28", gazetted_holidays, []),
        ("2026-11-25", "2026-12-29", gazetted_holidays, []),
        ("2027-01-07", "2027-02-10", gazetted_holidays, []),  # 4-day LNY 2027 Sat..Tue -> Wed
        # IRD Circular No. 02/2024 severe weather (T8 / Black Rainstorm) streaks
        ("2026-11-25", "2026-12-29", gazetted_holidays, ["2026-12-28"]),
        ("2026-11-25", "2026-12-30", gazetted_holidays, ["2026-12-28"]),
        ("2026-11-25", "2026-12-31", gazetted_holidays, ["2026-12-28", "2026-12-29", "2026-12-30"]),
        ("2026-05-06", "2026-06-06", gazetted_holidays, ["2026-06-05"]),  # Fri T8 -> rolls onto Sat 06-06 and stops
        ("2026-05-07", "2026-06-08", gazetted_holidays, ["2026-06-06"]),  # Sat T8 -> Sun 06-07 -> Mon 06-08
        ("2026-08-05", "2026-09-07", gazetted_holidays, ["2026-09-04", "2026-09-05"]),
    ]
    assert len(cases) >= 25

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "anchor_date",
        "submission_date",
        "raw_30d_due_date",
        "effective_due_date",
        "rollover_days",
        "is_on_time",
        "lean_theorems",
    )
    for anchor_iso, sub_iso, hol_dict, weather_list in cases:
        hol_csv = hol_csv_full if hol_dict is gazetted_holidays else ",".join(sorted(hol_dict.keys()))
        weather_csv = ",".join(weather_list)
        py_res = engine.eval_stamping_30d(anchor_iso, sub_iso, hol_dict, weather_list)
        ln_res = invoke_lean(["stamping30d", anchor_iso, sub_iso, hol_csv, weather_csv])
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Parity mismatch on {k} for ({anchor_iso}, {sub_iso}, {weather_list}): py={py_res[k]!r} vs lean={ln_res[k]!r}"

    # Every execution date in 2026, stamped on the due date and on the day after in turn.
    for n in range(365):
        executed = dt.date(2026, 1, 1) + dt.timedelta(days=n)
        due = engine.eval_stamping_30d(executed.isoformat(), executed.isoformat(), gazetted_holidays, [])["effective_due_date"]
        stamped = (dt.date.fromisoformat(due) + dt.timedelta(days=n % 2)).isoformat()
        py_res = engine.eval_stamping_30d(executed.isoformat(), stamped, gazetted_holidays, [])
        ln_res = invoke_lean(["stamping30d", executed.isoformat(), stamped, hol_csv_full, ""])
        assert ln_res == {k: v for k, v in py_res.items() if k != "rollover_trace"}, (executed, stamped)


# Issue #143: every field of the `cap622_nar1` receipt that `hk-rules nar1-deadline` computes. Python alone adds
# `rollover_trace` (1823 holiday names), `fact_provenance` and the holiday-coverage fields, and steps
# `verification_tier` down outside the pinned holiday years (checked separately below).
NAR1_DEADLINE_PARITY_KEYS = (
    "ok",
    "rule_id",
    "regime_applied",
    "lean_theorems",
    "anchor_date",
    "submission_date",
    "raw_42d_due_date",
    "effective_on_time_due_date",
    "is_on_time",
    "delay_band_index",
    "fee_cents",
    "fee_hkd",
    "saturday_deadline_extends",
)


def test_cap622_nar1_deadline_python_vs_lean_differential_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    """Issue #143: the Form NAR1 calendar path of `hk_deadline_penalty_eval` (42-day due date, Saturday
    non-extension, Sunday / holiday / severe-weather rollover capped at 90 days, unrolled 3 / 6 / 9-month bands
    and the fee) against `hk-rules nar1-deadline`, on the pinned 1823 holidays and on synthetic holiday lists."""
    import datetime as dt
    import random

    from hk_rules_mcp import mcp_server

    gazetted = mcp_server.load_holidays()
    add_months = mcp_server.add_months_approx_calendar

    def check(cat: str, anchor: dt.date, sub: dt.date, weather: list[str], holidays: dict[str, str]) -> dict[str, Any]:
        args: dict[str, Any] = {
            "regime": "cap622_nar1",
            "company_category": cat,
            "anchor_date": anchor.isoformat(),
            "submission_date": sub.isoformat(),
        }
        if weather:
            args["severe_weather_dates"] = weather
        monkeypatch.setattr(mcp_server, "load_holidays", lambda: dict(holidays))
        ctx = (cat, anchor.isoformat(), sub.isoformat(), weather, len(holidays))
        lean_args = ["nar1-deadline", cat, anchor.isoformat(), sub.isoformat(), ",".join(sorted(holidays)), ",".join(weather)]
        try:
            py_res = mcp_server.execute_tool("hk_deadline_penalty_eval", args)
        except ValueError as exc:
            proc = subprocess.run([str(resolve_binary()), *lean_args], check=False, text=True, capture_output=True, timeout=10)
            assert proc.returncode == 1, ctx
            assert json.loads(proc.stdout) == {"ok": False, "error": str(exc)}, ctx
            return {"error": str(exc)}
        ln_res = invoke_lean(lean_args)
        for k in NAR1_DEADLINE_PARITY_KEYS:
            assert py_res[k] == ln_res[k], f"NAR1 parity mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ln_res["verification_tier"] == "tier3_lean4_proved", ctx
        expected_py_tier = "tier3_lean4_proved" if py_res["holiday_coverage_complete"] else "tier1_official_vectors"
        assert py_res["verification_tier"] == expected_py_tier, ctx
        return py_res

    d = dt.date.fromisoformat
    days = dt.timedelta

    # 1. Worked cases on the pinned 1823 holidays (2025-2027), every company category.
    worked: list[tuple[str, str, list[str], str, int]] = [
        # (return date, delivery date, severe-weather dates, effective due date, band)
        ("2026-05-02", "2026-06-13", [], "2026-06-13", 0),  # day 42 is a non-holiday Saturday: no extension
        ("2026-05-02", "2026-06-15", [], "2026-06-13", 1),  # ... so the Monday delivery is late
        ("2026-05-02", "2026-06-15", ["2026-06-13"], "2026-06-15", 0),  # unless that Saturday has severe weather
        ("2026-11-13", "2026-12-28", [], "2026-12-28", 0),  # Christmas Day, first weekday after it, Sunday
        ("2026-11-13", "2026-12-29", [], "2026-12-28", 1),
        ("2026-09-25", "2026-12-25", [], "2026-11-06", 1),  # 3-month cutoff on Christmas Day itself
        ("2026-09-25", "2026-12-28", [], "2026-11-06", 2),  # the cutoff is not rolled: HK$1,740, not HK$870
        ("2026-11-20", "2027-01-02", [], "2027-01-02", 0),  # 2027-01-01 rolls onto a non-holiday Saturday
        ("2026-11-20", "2027-01-04", [], "2027-01-02", 1),
        ("2026-02-20", "2026-04-08", [], "2026-04-08", 0),  # Easter + Ching Ming 2026: five blocked days
        ("2026-12-28", "2027-02-10", [], "2027-02-10", 0),  # Lunar New Year 2027
        ("2025-11-30", "2026-02-28", [], "2026-01-12", 1),  # Sunday day 42; month-end clamped 3-month cutoff
        ("2026-01-31", "2026-04-30", [], "2026-03-14", 1),  # Saturday day 42; 3-month cutoff 2026-04-30
        ("2026-03-10", "2026-04-22", ["2026-04-21"], "2026-04-22", 0),  # severe weather on day 42
        ("2026-03-10", "2026-06-11", ["2026-04-21", "2026-06-10"], "2026-04-22", 2),  # 3-month cutoff not moved
        ("2026-08-31", "2026-11-30", [], "2026-10-12", 1),  # month-end clamping: 2026-11-30
        ("2026-08-31", "2026-12-01", [], "2026-10-12", 2),
        ("2026-08-31", "2027-02-28", [], "2026-10-12", 2),  # 2027-02-28 is a Sunday and is not rolled
        ("2026-08-31", "2027-03-01", [], "2026-10-12", 3),
        ("2026-08-31", "2027-05-31", [], "2026-10-12", 3),
        ("2026-08-31", "2027-06-01", [], "2026-10-12", 4),
        ("2027-02-28", "2027-11-28", [], "2027-04-12", 3),
    ]
    for cat in ("private", "guarantee", "public"):
        for anchor_iso, sub_iso, weather, eff_iso, band in worked:
            res = check(cat, d(anchor_iso), d(sub_iso), weather, gazetted)
            assert (res["effective_on_time_due_date"], res["delay_band_index"]) == (eff_iso, band), (anchor_iso, sub_iso)

    # 2. Synthetic holiday lists: an empty calendar, a holiday on a day-42 Saturday, and the 90-day rollover cap
    #    (90 blocked days still resolve; a 91st consecutive blocked day is an error on both sides).
    assert check("private", d("2026-05-03"), d("2026-06-15"), [], {})["effective_on_time_due_date"] == "2026-06-15"
    sat_hol = check("private", d("2026-05-02"), d("2026-06-15"), [], {"2026-06-13": "Synthetic Saturday holiday"})
    assert (sat_hol["effective_on_time_due_date"], sat_hol["is_on_time"]) == ("2026-06-15", True)
    raw = d("2026-03-04") + days(42)  # Wednesday 2026-04-15; raw + 90 is Tuesday 2026-07-14
    ninety = {(raw + days(k)).isoformat(): "Synthetic" for k in range(90)}
    capped = check("public", d("2026-03-04"), d("2026-07-14"), [], ninety)
    assert (capped["effective_on_time_due_date"], capped["delay_band_index"]) == ("2026-07-14", 0)
    # A return delivered before its made-up date is rejected with the same message, even where the rollover would fail.
    early = {"error": "Form NAR1 cannot be delivered before the return date (anchor_date)."}
    for cat in ("private", "guarantee", "public"):
        assert check(cat, d("2026-05-02"), d("2026-05-01"), [], gazetted) == early
        assert check(cat, d("2026-05-02"), d("2026-05-02"), [], gazetted)["delay_band_index"] == 0
    ninety_one = {**ninety, (raw + days(90)).isoformat(): "Synthetic"}
    assert check("public", d("2026-03-04"), d("2026-07-14"), [], ninety_one) == {
        "error": "Deadline rollover exceeded 90 days."
    }
    assert check("public", d("2026-03-04"), d("2026-03-03"), [], ninety_one) == early

    # 3. Seeded random sweep: return dates 1900-2100 (mostly 2024-10 to 2028-03, so pinned and unpinned holiday
    #    years both occur), day-42 targets on weekends and holidays, delivery dates at the 42-day and 3 / 6 / 9-month
    #    boundaries, random severe-weather days, and synthetic holiday blocks up to past the 90-day cap.
    rng = random.Random(143)
    lo, hi = d("1900-01-01"), d("2100-12-31")
    targets = [
        x
        for x in (d("2025-01-01") + days(k) for k in range(1095))
        if x.weekday() >= 5 or x.isoformat() in gazetted
    ]
    bands_seen: set[int] = set()
    errors: set[str] = set()
    for _ in range(500):
        cat = rng.choice(("private", "guarantee", "public"))
        pick = rng.random()
        if pick < 0.4:
            anchor = rng.choice(targets) - days(42)
        elif pick < 0.8:
            anchor = d("2024-10-01") + days(rng.randrange(1278))
        else:
            anchor = lo + days(rng.randrange((hi - lo).days + 1))
        raw = anchor + days(42)
        holidays = gazetted
        if rng.random() < 0.2:
            start = raw + days(rng.choice((0, 0, -1, 2)))
            holidays = {(start + days(k)).isoformat(): "Synthetic" for k in range(rng.choice((1, 4, 30, 89, 90, 91, 95)))}
            holidays = {k: v for k, v in holidays.items() if k <= "2100-12-31"}
        weather: list[str] = []
        if rng.random() < 0.3:
            weather = sorted({(raw + days(rng.randrange(-2, 8))).isoformat() for _ in range(rng.randint(1, 5))})
            weather = [w for w in weather if w <= "2100-12-31"]
        cutoffs = [add_months(anchor, n) for n in (3, 6, 9)]
        s = rng.random()
        if s < 0.35:
            sub = raw + days(rng.randrange(-2, 9))
        elif s < 0.7:
            sub = rng.choice(cutoffs) + days(rng.choice((-1, 0, 1)))
        else:
            sub = anchor + days(rng.randrange(-20, 420))
        sub = min(max(sub, lo), hi)
        res = check(cat, anchor, sub, weather, holidays)
        assert (res == early) is (sub < anchor)
        if "error" in res:
            errors.add(res["error"])
        else:
            bands_seen.add(res["delay_band_index"])
    assert bands_seen == {0, 1, 2, 3, 4}
    assert errors == {early["error"], "Deadline rollover exceeded 90 days."}

    # 4. Invalid dates are rejected on both sides (Python and Lean word the errors differently).
    for anchor_iso, sub_iso in (("2026-02-30", "2026-06-15"), ("2026-05-02", "1899-12-31"), ("2101-01-01", "2026-06-15")):
        with pytest.raises(ValueError):
            mcp_server.execute_tool(
                "hk_deadline_penalty_eval",
                {"regime": "cap622_nar1", "anchor_date": anchor_iso, "submission_date": sub_iso},
            )
        proc = subprocess.run(
            [str(resolve_binary()), "nar1-deadline", "private", anchor_iso, sub_iso, "", ""],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode == 1 and json.loads(proc.stdout)["ok"] is False


def test_tax_nar1_visa_python_vs_lean_differential_parity() -> None:
    for inc in (20_000_000, 60_000_000, 150_000_000, 800_000_000):
        py_s = engine.eval_tax("salaries", inc, 1_800_000, 0, 13_200_000, True)
        ln_s = invoke_lean(["tax", "salaries", str(inc), "1800000", "0", "13200000", "1"])
        assert py_s["tax_payable_cents"] == ln_s["tax_payable_cents"]

        py_p = engine.eval_tax("profits", inc, two_tier=True)
        ln_p = invoke_lean(["tax", "profits", str(inc), "0", "0", "0", "1"])
        assert py_p["tax_payable_cents"] == ln_p["tax_payable_cents"]

    for cat in ("private", "guarantee", "public"):
        for b in range(5):
            assert engine.eval_nar1(cat, b)["fee_cents"] == invoke_lean(["nar1", cat, str(b)])["fee_cents"]

    assert engine.eval_visa("ttps", annual_income_cents=250_000_000)["initial_stay_months"] == invoke_lean(
        ["visa", "ttps", "250000000", "0", "0", "0"]
    )["initial_stay_months"]


def test_cap581_dps_python_vs_lean_differential_parity() -> None:
    scenarios: list[tuple[bool, str, list[dict[str, Any]]]] = [
        # HKMA/HKDPB personal + 2-holder joint combination exceeding HK$800,000 cap
        (
            True,
            "2026-12-13",
            [
                {"balance_cents": 60_000_000, "account_kind": "savings", "term_months": 0, "joint_holders": 1},
                {"balance_cents": 60_000_000, "account_kind": "current", "term_months": 0, "joint_holders": 2},
            ],
        ),
        # >60m time deposit + structured deposit + bearer/offshore excluded vs <=60m time deposit protected
        (
            True,
            "2024-10-01",
            [
                {"balance_cents": 40_000_000, "account_kind": "time_deposit", "term_months": 60, "joint_holders": 1},
                {"balance_cents": 50_000_000, "account_kind": "time_deposit", "term_months": 61, "joint_holders": 1},
                {"balance_cents": 30_000_000, "account_kind": "structured_deposit", "term_months": 0, "joint_holders": 1},
                {"balance_cents": 20_000_000, "account_kind": "bearer_or_offshore", "term_months": 0, "joint_holders": 2},
            ],
        ),
        # Odd-cent joint division across 3 and 7 holders (floor-cent conservation)
        (
            True,
            "2026-12-13",
            [
                {"balance_cents": 100_000_001, "account_kind": "savings", "term_months": 0, "joint_holders": 3},
                {"balance_cents": 100_000_003, "account_kind": "time_deposit", "term_months": 12, "joint_holders": 7},
            ],
        ),
        # Non-Scheme-member institution (restricted licence bank / DTC)
        (
            False,
            "2026-12-13",
            [
                {"balance_cents": 50_000_000, "account_kind": "savings", "term_months": 0, "joint_holders": 1},
                {"balance_cents": 40_000_000, "account_kind": "structured_deposit", "term_months": 0, "joint_holders": 2},
            ],
        ),
        (
            False,
            "2024-09-30",
            [
                {"balance_cents": 30_000_000, "account_kind": "current", "term_months": 0, "joint_holders": 1},
            ],
        ),
    ]

    # Boundary sweeps around HK$500,000 +/- 1 cent and HK$800,000 +/- 1 cent across Cap. 581 date regimes (>= 2011-01-01)
    for eval_date in ("2011-01-01", "2016-03-24", "2024-09-30", "2024-10-01", "2026-12-13"):
        for bal in (
            0,
            1,
            49_999_999,
            50_000_000,
            50_000_001,
            79_999_999,
            80_000_000,
            80_000_001,
        ):
            scenarios.append(
                (
                    True,
                    eval_date,
                    [{"balance_cents": bal, "account_kind": "savings", "term_months": 0, "joint_holders": 1}],
                )
            )

    parity_keys = (
        "rule_id",
        "regime_applied",
        "evaluation_date",
        "is_scheme_member_bank",
        "statutory_limit_cents",
        "statutory_limit_hkd",
        "total_eligible_cents",
        "excluded_deposit_cents",
        "protected_payout_cents",
        "protected_payout_hkd",
        "uninsured_excess_cents",
        "cap_binding",
        "lean_theorems",
    )

    for is_member, eval_date, accounts in scenarios:
        py_res = engine.eval_deposit_protection(accounts, eval_date, is_scheme_member_bank=is_member)
        spec = ",".join(
            f"{a['balance_cents']}:{a['account_kind']}:{a['term_months']}:{a['joint_holders']}"
            for a in accounts
        )
        ln_res = invoke_lean(["dps", "1" if is_member else "0", eval_date, spec])
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for ({is_member}, {eval_date}, {accounts}): {py_res[k]} != {ln_res[k]}"


def test_lean_cli_strict_rejection_and_rfc8259_control_escaping() -> None:
    binary = resolve_binary()
    invalid_cases = [
        ["stamp", "residential", "1000000", "2026-02-30", "0"],
        ["stamp", "residential", "1000000", "2025-02-29", "0"],
        ["stamp", "residential", "1000000", "2026-2-6", "0"],
        ["stamp", "residential", "abc", "2026-12-13", "0"],
        ["stamp", "bogus", "1000000", "2026-12-13", "0"],
        ["stamp", "lease", "1000000", "2026-12-13", "-1"],
        ["emp468", "2026-02-01:200,badtoken", "0"],
        ["emp468", "2026-01-31:200", "0", "200,bad"],
        ["carry2026", "0", "bogus_scope", "100", "0", "2026-03-31", "2", "200", "0", "0"],
        ["carry2026", "0", "pod", "--5", "0", "2026-03-31", "2", "200", "0", "0"],
        ["tax", "bogus", "100000", "0", "0", "0", "0"],
        ["tax", "salaries", "100000", "0", "0", "0", "2"],
        ["tax-joint", "2024/25", "100:0:0:0:0:0", "0:0:0:0:0:0"],
        ["tax-joint", "2026/27", "100:0:0:0:0:0", "0:0:0:0:0:0", "2"],
        ["nar1", "bogus", "0"],
        ["nar1", "private", "5"],
        ["stamping30d", "2026-11-13", "2026-12-13", "2026-02-30", ""],
        ["nar1-deadline", "bogus", "2026-05-02", "2026-06-15", "", ""],
        ["nar1-deadline", "private", "2026-02-30", "2026-06-15", "", ""],
        ["nar1-deadline", "private", "2026-05-02", "2026-06-15", "2026-12-25,bad", ""],
        ["nar1-deadline", "private", "2026-05-02", "2026-06-15", "", "2026-6-13"],
        ["visa", "bogus", "0", "0", "0", "0"],
        ["dps", "2", "2026-12-13", "none"],
        ["dps", "1", "2026-12-13", "1000:bogus_kind:0:1"],
        ["roundtrip2026", "bogus", "100", "0", "0", "0", "0"],
        ["roundtrip2026", "non_resident", "10001", "0", "0", "0", "0"],
        ["hkex-ch14", "bogus", "2026-10-15", "0", "1", "0", "1", "0", "0", "0", "0", "0", "0", "0", "0", "0", "0"],
        ["hkex-ch14", "acquisition", "2026-10-15", "0", "1", "0", "1", "0", "0", "0", "3", "0", "0", "0", "0", "0", "0"],
        ["cap622-sch3", "bogus", "none", "0", "0", "0", "12", "0", "0"],
        ["cap622-sch3", "private", "none", "0", "0", "0", "0", "0", "0"],
        ["br", "bogus", "1", "renewal_or_non_cr_new", "2026-05-01", "none"],
        ["br", "main", "2", "renewal_or_non_cr_new", "2026-05-01", "none"],
        ["br", "main", "1", "renewal_or_non_cr_new", "2023-03-31", "none"],
        ["br", "main", "1", "simultaneous_cr_incorporation", "2026-04-03", "none"],
        ["sdu", "500000", "-10001", "500000", "0", "0", "0", "none"],
        ["sdu", "500000", "420", "500000", "0", "0", "0", "2022-01-21"],
        ["sct", "0", "debt", "0", "0"],
        ["sct", "100000", "bogus_cause", "0", "0"],
        ["sct", "100000", "debt", "0", "101"],
        ["mpf", "1500000", "2026-01-15", "2026-02-01"],
        ["mpf", "-1", "2026-03-01", "none"],
        ["fund-transition-2026", "bogus", "2025/26", "2025-12-31", "0", "none", "2026-12-20", "2", "200000000"],
        ["fund-transition-2026", "ufe", "2025/27", "2025-12-31", "0", "none", "2026-12-20", "2", "200000000"],
        ["fund-transition-2026", "ufe", "2025/26", "2025-12-31", "2", "2026-12-01", "2026-12-20", "2", "200000000"],
        ["fund-transition-2026", "ufe", "2025/26", "2025-12-31", "3", "none", "2026-12-20", "2", "200000000"],
        ["fund-transition-2026", "ufe", "2025/26", "2025-12-31", "3", "2026-12-25", "2026-12-20", "2", "200000000"],
        ["depreciation", "pool_25pct", "0", "30", "0", "1000", "0"],
        ["depreciation", "s16g_prescribed_fixed_asset", "1", "15", "0", "1000", "0"],
        ["depreciation", "s16g_prescribed_fixed_asset", "0", "30", "100", "1000", "0"],
        ["fihv2026", "10001", "0", "1", "24000000000", "0", "0", "2", "200000000", "500000000", "0", "0", "0", "0"],
        ["fihv2026", "8000", "2500", "1", "24000000000", "0", "0", "2", "200000000", "500000000", "0", "0", "0", "0"],
        ["fihv2026", "9500", "0", "0", "24000000000", "0", "0", "2", "200000000", "500000000", "0", "0", "0", "0"],
        ["ufe2026", "family_trust", "2", "2025/26", "0", "0", "10000", "0", "0", "0", "0", "0", "0", "100000000", "0", "0", "0", "0", "0", "0"],
        ["ufe2026", "ofc", "2", "2024/25", "0", "0", "10000", "0", "0", "0", "0", "0", "0", "100000000", "0", "0", "0", "0", "0", "0"],
        ["ufe2026", "ofc", "2", "2025/26", "0", "0", "10001", "0", "0", "0", "0", "0", "0", "100000000", "0", "0", "0", "0", "0", "0"],
        ["ufe2026", "ofc", "2", "2025/26", "0", "0", "10000", "0", "0", "0", "0", "0", "0", "100000000", "0", "500", "400", "0", "0", "0"],
        # Control chars U+0000..U+001F (bell, backspace, form-feed) must be escaped per RFC 8259
        ["stamp", "bad\x07\x08\x0c", "100", "2026-12-13", "0"],
    ]
    for args in invalid_cases:
        proc = subprocess.run(
            [str(binary), *args],
            check=False,
            text=True,
            capture_output=True,
            timeout=10,
        )
        assert proc.returncode == 1, f"Expected exit code 1 for {args!r}, got {proc.returncode}: {proc.stdout}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False
        assert isinstance(parsed.get("error"), str) and parsed["error"]


def test_cap310_br_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap310_br import eval_business_reg

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "certificate_scope",
        "validity_years",
        "application_mode",
        "governing_date_used",
        "fee_cents",
        "pwif_levy_cents",
        "total_payable_cents",
        "total_payable_hkd",
        "lean_theorems",
    )

    def assert_br_parity(
        scope: str,
        years: int,
        mode: str,
        comm_iso: str,
        cr_sub_iso: str | None = None,
    ) -> dict[str, Any]:
        py_res = eval_business_reg(
            certificate_scope=scope,
            validity_years=years,
            application_mode=mode,
            commencement_date=comm_iso,
            cr_submission_date=cr_sub_iso,
        )
        ln_res = invoke_lean(
            [
                "br",
                scope,
                str(years),
                mode,
                comm_iso,
                cr_sub_iso if cr_sub_iso is not None else "none",
            ]
        )
        for k in parity_keys:
            assert py_res[k] == ln_res[k], (
                f"Cap. 310 parity mismatch on {k} for "
                f"({scope}, {years}, {mode}, {comm_iso}, {cr_sub_iso}): "
                f"py={py_res[k]!r} vs lean={ln_res[k]!r}"
            )
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return py_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap310_br.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        py_out = assert_br_parity(
            inp["certificate_scope"],
            int(inp["validity_years"]),
            inp.get("application_mode", "renewal_or_non_cr_new"),
            inp["commencement_date"],
            inp.get("cr_submission_date"),
        )
        for k, expected_val in vec["expect"].items():
            assert py_out[k] == expected_val, f"Vector {vec['id']} mismatch on {k}"

    boundary_dates = (
        "2023-04-01",
        "2024-03-31",
        "2024-04-01",
        "2025-03-31",
        "2025-04-01",
        "2026-03-31",
        "2026-04-01",
        "2026-12-14",
    )
    for d_iso in boundary_dates:
        for scope in ("main", "branch"):
            for years in (1, 3):
                assert_br_parity(scope, years, "renewal_or_non_cr_new", d_iso, None)
                assert_br_parity(scope, years, "simultaneous_cr_incorporation", d_iso, d_iso)

    cr_straddles = (
        ("2024-03-31", "2024-04-01"),
        ("2025-03-31", "2025-04-01"),
        ("2026-03-31", "2026-04-01"),
        ("2026-03-31", "2026-04-15"),
        ("2025-03-15", "2026-04-15"),
    )
    for sub_iso, comm_iso in cr_straddles:
        for scope in ("main", "branch"):
            for years in (1, 3):
                assert_br_parity(scope, years, "simultaneous_cr_incorporation", comm_iso, sub_iso)


def test_cap7_sdu_tenancy_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap7_tenancy import eval_sdu_tenancy

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "first_term_monthly_rent_cents",
        "rvd_rent_index_change_bps",
        "control_percentage_bps",
        "mandatory_reduction_applies",
        "max_permitted_second_term_rent_cents",
        "max_permitted_second_term_rent_hkd",
        "proposed_second_term_rent_cents",
        "is_rent_compliant",
        "rent_excess_cents",
        "is_utility_compliant",
        "utility_overcharge_cents",
        "ar2_notice_due_date",
        "lean_theorems",
    )

    def _assert_sdu_parity(
        first_rent: int,
        index_bps: int,
        proposed_rent: int,
        official_bill: int = 0,
        tenant_sum: int = 0,
        non_perm: int = 0,
        comm_iso: str | None = None,
    ) -> dict[str, Any]:
        py_res = eval_sdu_tenancy(
            first_term_monthly_rent_cents=first_rent,
            rvd_rent_index_change_bps=index_bps,
            proposed_second_term_rent_cents=proposed_rent,
            official_utility_bill_cents=official_bill,
            sum_apportioned_tenant_utility_cents=tenant_sum,
            non_permitted_charges_cents=non_perm,
            tenancy_commencement_date=comm_iso,
        )
        ln_res = invoke_lean(
            [
                "sdu",
                str(first_rent),
                str(index_bps),
                str(proposed_rent),
                str(official_bill),
                str(tenant_sum),
                str(non_perm),
                comm_iso if comm_iso is not None else "none",
            ]
        )
        ctx = (first_rent, index_bps, proposed_rent, official_bill, tenant_sum, non_perm, comm_iso)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap7_tenancy.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_sdu_parity(
            first_rent=inp["first_term_monthly_rent_cents"],
            index_bps=inp["rvd_rent_index_change_bps"],
            proposed_rent=inp["proposed_second_term_rent_cents"],
            official_bill=inp.get("official_utility_bill_cents", 0),
            tenant_sum=inp.get("sum_apportioned_tenant_utility_cents", 0),
            non_perm=inp.get("non_permitted_charges_cents", 0),
            comm_iso=inp.get("tenancy_commencement_date"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    for first_rent in (0, 1, 9999, 10001, 500000, 600003):
        flat_10pct = (first_rent * 11000) // 10000
        for index_bps in (-10000, -300, -1, 0, 1, 420, 999, 1000, 1001, 1350):
            ctrl_bps = min(index_bps, 1000)
            max_perm = (first_rent * max(0, 10000 + ctrl_bps)) // 10000
            for proposed_rent in sorted({max_perm, max_perm + 1, first_rent, flat_10pct + 1}):
                _assert_sdu_parity(first_rent, index_bps, proposed_rent)

    for official_bill, tenant_sum, non_perm in (
        (120000, 120000, 0),
        (120000, 120001, 0),
        (80000, 80000, 1),
        (100000, 125000, 5000),
    ):
        _assert_sdu_parity(500000, 420, 521000, official_bill, tenant_sum, non_perm)

    for comm_iso, due_iso in (
        ("2022-01-22", "2022-03-23"),
        ("2024-01-22", "2024-03-22"),
        ("2024-02-29", "2024-04-29"),
        ("2026-01-15", "2026-03-16"),
        (None, None),
    ):
        ln_ar2 = _assert_sdu_parity(500000, 420, 521000, comm_iso=comm_iso)
        assert ln_ar2["ar2_notice_due_date"] == due_iso


def test_cap338_sct_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap338_sct import ALL_CAUSES, eval_small_claims

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "within_jurisdiction",
        "disqualification_reason",
        "claim_amount_cents",
        "effective_claim_cents",
        "abandoned_excess_cents",
        "filing_fee_cents",
        "filing_fee_hkd",
        "witness_summons_fee_cents",
        "total_initial_fee_cents",
        "total_initial_fee_hkd",
        "legal_representation_permitted",
        "lean_theorems",
    )

    def _assert_sct_parity(
        claim_cents: int,
        cause: str,
        abandon: bool = False,
        split: bool = False,
        witnesses: int = 0,
    ) -> dict[str, Any]:
        py_res = eval_small_claims(
            claim_amount_cents=claim_cents,
            cause_of_action=cause,
            abandon_excess_to_75k=abandon,
            is_split_from_larger_cause=split,
            witness_summons_count=witnesses,
        )
        fmask = (1 if abandon else 0) | (2 if split else 0)
        ln_res = invoke_lean(["sct", str(claim_cents), cause, str(fmask), str(witnesses)])
        ctx = (claim_cents, cause, abandon, split, witnesses)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap338_sct.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_sct_parity(
            claim_cents=inp["claim_amount_cents"],
            cause=inp["cause_of_action"],
            abandon=inp.get("abandon_excess_to_75k", False),
            split=inp.get("is_split_from_larger_cause", False),
            witnesses=inp.get("witness_summons_count", 0),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    thresholds = (
        1,
        300_000,
        300_001,
        500_000,
        500_001,
        1_700_000,
        1_700_001,
        2_500_000,
        2_500_001,
        3_300_000,
        3_300_001,
        5_000_000,
        5_000_001,
        7_500_000,
        7_500_001,
        9_000_000,
    )
    for c in thresholds:
        for abandon in (False, True):
            for split in (False, True):
                _assert_sct_parity(c, "debt", abandon=abandon, split=split, witnesses=1)

    for cause in ALL_CAUSES:
        for abandon in (False, True):
            for split in (False, True):
                for witnesses in (0, 1, 3, 100):
                    _assert_sct_parity(7_500_001, cause, abandon=abandon, split=split, witnesses=witnesses)


def test_cap485_mpf_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap485_mpf import eval_mpf

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "relevant_income_cents",
        "employment_start_date",
        "contribution_period",
        "employee_contribution_holiday",
        "employee_contributions_resume",
        "employee_mandatory_contribution_cents",
        "employer_mandatory_contribution_cents",
        "total_mandatory_contribution_cents",
        "employee_mandatory_contribution_hkd",
        "employer_mandatory_contribution_hkd",
        "lean_theorems",
    )

    def _assert_mpf_parity(inc: int, period_iso: str, start_iso: str | None) -> dict[str, Any]:
        py_res = eval_mpf(
            monthly_relevant_income_cents=inc,
            contribution_period_start_date=period_iso,
            employment_start_date=start_iso,
        )
        ln_res = invoke_lean(["mpf", str(inc), period_iso, start_iso if start_iso is not None else "none"])
        ctx = (inc, period_iso, start_iso)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap485_mpf.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_mpf_parity(
            inp["monthly_relevant_income_cents"],
            inp["contribution_period_start_date"],
            inp.get("employment_start_date"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    for inc in (0, 9, 10, 709_999, 710_000, 710_001, 1_500_010, 2_999_999, 3_000_000, 3_000_001, 5_000_000):
        _assert_mpf_parity(inc, "2026-03-15", None)
        _assert_mpf_parity(inc, "2026-02-15", "2026-01-16")
        _assert_mpf_parity(inc, "2026-03-01", "2026-01-16")

    month_hire_matrix = (
        (("2026-02-01", "2026-02-02", "2026-02-03", "2026-02-16", "2026-02-28"), ("2026-02-28", "2026-03-01", "2026-04-01")),
        (("2024-02-01", "2024-02-02", "2024-02-03", "2024-02-16", "2024-02-29"), ("2024-02-29", "2024-03-01", "2024-04-01")),
        (("2026-04-01", "2026-04-02", "2026-04-03", "2026-04-16", "2026-04-30"), ("2026-04-30", "2026-05-01", "2026-06-01")),
        (("2026-01-01", "2026-01-02", "2026-01-03", "2026-01-16", "2026-01-31"), ("2026-01-31", "2026-02-01", "2026-03-01")),
    )
    for start_dates, eval_periods in month_hire_matrix:
        for start_iso in start_dates:
            for period_iso in eval_periods:
                _assert_mpf_parity(1_500_010, period_iso, start_iso)


def test_cap112_fund_transition_2026_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap112_fund_transition_2026 import eval_fund_2526_transition

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "regime",
        "year_of_assessment",
        "accrual_date",
        "evaluation_date",
        "pre_commencement_excluded",
        "substance_enforced_for_yoa",
        "substance_satisfied",
        "hk_qualified_employees",
        "hk_annual_opex_cents",
        "hk_annual_opex_hkd",
        "ird_reporting_required",
        "s64_objection_deadline_date",
        "within_s64_objection_window",
        "recommended_action",
        "lean_theorems",
    )

    def _assert_transition_parity(
        regime: str,
        yoa: str,
        accrual_iso: str,
        return_filed: bool,
        assessment_issued: bool,
        eval_iso: str,
        notice_iso: str | None = None,
        emps: int = 0,
        opex_cents: int = 0,
    ) -> dict[str, Any]:
        py_res = eval_fund_2526_transition(
            regime=regime,
            year_of_assessment=yoa,
            accrual_date=accrual_iso,
            return_filed=return_filed,
            assessment_issued=assessment_issued,
            assessment_notice_date=notice_iso,
            evaluation_date=eval_iso,
            hk_qualified_employees=emps,
            hk_annual_opex_cents=opex_cents,
        )
        fmask = (1 if return_filed else 0) | (2 if assessment_issued else 0)
        ln_res = invoke_lean(
            [
                "fund-transition-2026",
                regime,
                yoa,
                accrual_iso,
                str(fmask),
                notice_iso if notice_iso is not None else "none",
                eval_iso,
                str(emps),
                str(opex_cents),
            ]
        )
        ctx = (regime, yoa, accrual_iso, return_filed, assessment_issued, notice_iso, eval_iso, emps, opex_cents)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap112_fund_transition_2026.json").read_text(encoding="utf-8")
    )
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_transition_parity(
            regime=inp["regime"],
            yoa=inp["year_of_assessment"],
            accrual_iso=inp["accrual_date"],
            return_filed=inp["return_filed"],
            assessment_issued=inp["assessment_issued"],
            eval_iso=inp["evaluation_date"],
            notice_iso=inp.get("assessment_notice_date"),
            emps=inp.get("hk_qualified_employees", 0),
            opex_cents=inp.get("hk_annual_opex_cents", 0),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 1. Accrual cutoff cliff 2025-03-31 vs 2025-04-01 across all 3 regimes & 4 YoAs
    for regime in ("ufe", "carried_interest", "fihv"):
        for yoa in ("2024/25", "2025/26", "2026/27", "2027/28"):
            for accrual_iso in ("2025-03-31", "2025-04-01"):
                for filed, assessed in ((False, False), (True, False)):
                    _assert_transition_parity(
                        regime, yoa, accrual_iso, filed, assessed, "2026-12-20", None, 2, 200_000_000
                    )

    # 2. Month-end Cap. 112 s.64(1) 1-month clamping boundaries at deadline - 1d, deadline, deadline + 1d
    for notice_iso, eval_dates in (
        ("2026-01-31", ("2026-02-27", "2026-02-28", "2026-03-01")),
        ("2028-01-31", ("2028-02-28", "2028-02-29", "2028-03-01")),
        ("2026-03-31", ("2026-04-29", "2026-04-30", "2026-05-01")),
        ("2026-12-15", ("2027-01-14", "2027-01-15", "2027-01-16")),
    ):
        for eval_iso in eval_dates:
            _assert_transition_parity(
                "ufe", "2025/26", "2025-12-31", True, True, eval_iso, notice_iso, 2, 200_000_000
            )

    # 3. Substance boundary grid across regimes & YoAs
    for regime in ("ufe", "carried_interest", "fihv"):
        for yoa in ("2025/26", "2027/28"):
            for emps in (0, 1, 2, 3):
                for opex in (0, 199_999_999, 200_000_000, 200_000_001):
                    _assert_transition_parity(
                        regime, yoa, "2025-06-01", False, False, "2027-06-01", None, emps, opex
                    )


def test_cap112_depreciation_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap112_depreciation import ASSET_TREATMENTS, eval_depreciation

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "asset_treatment",
        "is_leased_out",
        "pool_rate_applied_pct",
        "immediate_writeoff_cents",
        "initial_allowance_cents",
        "annual_allowance_cents",
        "total_deductible_allowance_cents",
        "total_deductible_allowance_hkd",
        "balancing_charge_cents",
        "closing_wdv_cents",
        "closing_wdv_hkd",
        "lean_theorems",
    )

    def _assert_dep_parity(
        treatment: str,
        leased: bool,
        fb_rate: int,
        open_wdv: int,
        additions: int,
        disposal: int,
    ) -> dict[str, Any]:
        py_res = eval_depreciation(
            asset_treatment=treatment,
            is_leased_out=leased,
            fallback_pool_rate_pct=fb_rate,
            opening_wdv_cents=open_wdv,
            qualifying_additions_cents=additions,
            disposal_proceeds_cents=disposal,
        )
        ln_res = invoke_lean(
            [
                "depreciation",
                treatment,
                "1" if leased else "0",
                str(fb_rate),
                str(open_wdv),
                str(additions),
                str(disposal),
            ]
        )
        ctx = (treatment, leased, fb_rate, open_wdv, additions, disposal)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_depreciation.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_dep_parity(
            treatment=inp["asset_treatment"],
            leased=inp.get("is_leased_out", False),
            fb_rate=inp.get("fallback_pool_rate_pct", 30),
            open_wdv=inp.get("opening_wdv_cents", 0),
            additions=inp["qualifying_additions_cents"],
            disposal=inp.get("disposal_proceeds_cents", 0),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    for treatment in ASSET_TREATMENTS:
        for leased in (False, True):
            for fb_rate in (10, 20, 30):
                open_candidates = (0,) if (treatment in ("s16g_prescribed_fixed_asset", "s16i_environmental") and not leased) else (0, 2_000_000)
                for open_wdv in open_candidates:
                    for additions in (0, 1, 3, 99, 100, 10_000_007):
                        ia = (additions * 60) // 100
                        pool_after_ia = open_wdv + (additions - ia)
                        disposals = sorted({0, max(0, pool_after_ia - 1), pool_after_ia, pool_after_ia + 1})
                        for disp in disposals:
                            _assert_dep_parity(treatment, leased, fb_rate, open_wdv, additions, disp)


def test_cap112_fihv_2026_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap112_fihv_2026 import eval_fihv_family_office

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "ownership_test_passed",
        "savr_240m_passed",
        "savr_3yr_max_nav_cents",
        "sfo_substance_passed",
        "fihv_cap_50_passed",
        "eligible",
        "fihv_exempt_profit_cents",
        "fihv_exempt_profit_hkd",
        "overseas_non_exempt_sleeve_cents",
        "bullion_roundtrip_attributed_cents",
        "net_tax_free_profit_cents",
        "net_tax_free_profit_hkd",
        "corporate_tax_saved_at_16_5pct_cents",
        "corporate_tax_saved_at_16_5pct_hkd",
        "lean_theorems",
    )

    def _assert_fihv_parity(
        fam_bps: int = 9500,
        char_bps: int = 0,
        fihv_cnt: int = 1,
        curr_nav: int = 24_000_000_000,
        p1_nav: int = 0,
        p2_nav: int = 0,
        emps: int = 2,
        opex: int = 200_000_000,
        non_bul_prof: int = 600_000_000,
        bul_prof: int = 400_000_000,
        ov_prof: int = 100_000_000,
        bul_bps: int = 0,
        bul_assoc: bool = False,
    ) -> dict[str, Any]:
        py_res = eval_fihv_family_office(
            family_ownership_bps=fam_bps,
            s88_charity_ownership_bps=char_bps,
            fihv_count_under_sfo=fihv_cnt,
            current_nav_cents=curr_nav,
            prior_yr1_nav_cents=p1_nav,
            prior_yr2_nav_cents=p2_nav,
            sfo_hk_qualified_employees=emps,
            sfo_hk_opex_cents=opex,
            hk_managed_sch16c_non_bullion_profit_cents=non_bul_prof,
            hk_managed_precious_metals_profit_cents=bul_prof,
            overseas_managed_sleeve_profit_cents=ov_prof,
            hk_bullion_dealer_interest_bps=bul_bps,
            hk_bullion_dealer_is_associate_or_controller=bul_assoc,
        )
        ln_res = invoke_lean(
            [
                "fihv2026",
                str(fam_bps),
                str(char_bps),
                str(fihv_cnt),
                str(curr_nav),
                str(p1_nav),
                str(p2_nav),
                str(emps),
                str(opex),
                str(non_bul_prof),
                str(bul_prof),
                str(ov_prof),
                str(bul_bps),
                "1" if bul_assoc else "0",
            ]
        )
        ctx = (fam_bps, char_bps, fihv_cnt, curr_nav, p1_nav, p2_nav, emps, opex, bul_bps, bul_assoc)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_fihv_2026.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_fihv_parity(
            fam_bps=inp["family_ownership_bps"],
            char_bps=inp.get("s88_charity_ownership_bps", 0),
            fihv_cnt=inp.get("fihv_count_under_sfo", 1),
            curr_nav=inp["current_nav_cents"],
            p1_nav=inp.get("prior_yr1_nav_cents", 0),
            p2_nav=inp.get("prior_yr2_nav_cents", 0),
            emps=inp["sfo_hk_qualified_employees"],
            opex=inp["sfo_hk_opex_cents"],
            non_bul_prof=inp["hk_managed_sch16c_non_bullion_profit_cents"],
            bul_prof=inp.get("hk_managed_precious_metals_profit_cents", 0),
            ov_prof=inp.get("overseas_managed_sleeve_profit_cents", 0),
            bul_bps=inp.get("hk_bullion_dealer_interest_bps", 0),
            bul_assoc=inp.get("hk_bullion_dealer_is_associate_or_controller", False),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # Ownership cliffs
    for fam_bps, char_bps in (
        (7499, 2500),
        (7500, 1999),
        (7500, 2000),
        (7500, 2500),
        (7000, 2600),
        (9499, 0),
        (9500, 0),
        (9500, 500),
    ):
        _assert_fihv_parity(fam_bps=fam_bps, char_bps=char_bps)

    # SAVR HK$240M +/- 1 cent across all 3 lookback years
    for curr, p1, p2 in (
        (23_999_999_999, 0, 0),
        (24_000_000_000, 0, 0),
        (20_000_000_000, 23_999_999_999, 0),
        (20_000_000_000, 24_000_000_000, 0),
        (20_000_000_000, 0, 23_999_999_999),
        (20_000_000_000, 0, 24_000_000_000),
    ):
        _assert_fihv_parity(curr_nav=curr, p1_nav=p1, p2_nav=p2, bul_prof=0)

    # SFO substance & 50-FIHV cap cliffs
    for fihv_cnt in (1, 50, 51):
        for emps in (1, 2):
            for opex in (199_999_999, 200_000_000):
                _assert_fihv_parity(fihv_cnt=fihv_cnt, emps=emps, opex=opex)

    # Bullion round-tripping sweeps
    for bul_bps in (0, 1, 1999, 2000, 2500, 10000):
        for bul_assoc in (False, True):
            _assert_fihv_parity(bul_bps=bul_bps, bul_assoc=bul_assoc, bul_prof=400_000_003)


def test_cap112_ufe_2026_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap112_ufe_2026 import VEHICLE_TYPES, eval_ufe_fund

    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "regime_applied",
        "vehicle_type",
        "year_of_assessment",
        "is_valid_fund",
        "is_excepted_fund",
        "savr_effective_nav_cents",
        "savr_passed",
        "substance_required",
        "substance_passed",
        "incidental_commodity_15pct_passed",
        "ufe_eligible",
        "fund_exempt_profit_cents",
        "fund_exempt_profit_hkd",
        "spe_exempt_profit_cents",
        "spe_exempt_profit_hkd",
        "non_exempt_profit_cents",
        "disqualification_reason",
        "lean_theorems",
    )

    def _assert_ufe_parity(
        vehicle_type: str = "ofc",
        inv_ctrl: bool = False,
        sfo_mgr: bool = True,
        yoa: str = "2025/26",
        direct_nav: int = 0,
        spe_nav: int = 0,
        spe_bps: int = 10_000,
        prior2y_nav: int = 0,
        qif_inv: int = 0,
        qif_ext_bps: int = 0,
        orig_bps: int = 0,
        emps: int = 0,
        opex: int = 0,
        core_prof: int = 1_000_000_000,
        comm_prof: int = 0,
        comm_vol: int = 0,
        tot_comm_vol: int = 0,
        hk_prop_prof: int = 0,
        ov_prof: int = 0,
        spe_prof: int = 0,
        spe_ctrl: bool = False,
    ) -> dict[str, Any]:
        py_res = eval_ufe_fund(
            vehicle_type=vehicle_type,
            investors_have_day_to_day_control=inv_ctrl,
            managed_by_sfo_specified_person=sfo_mgr,
            year_of_assessment=yoa,
            direct_sch16c_nav_cents=direct_nav,
            spe_sch16c_nav_cents=spe_nav,
            fund_spe_ownership_bps=spe_bps,
            prior_2yr_max_savr_nav_cents=prior2y_nav,
            perpetual_24m_investor_count=qif_inv,
            perpetual_24m_external_commitment_bps=qif_ext_bps,
            originator_net_proceeds_bps=orig_bps,
            hk_qualified_employees=emps,
            hk_annual_opex_cents=opex,
            hk_managed_core_sch16c_profit_cents=core_prof,
            physical_commodity_profit_cents=comm_prof,
            physical_commodity_volume_cents=comm_vol,
            total_commodity_and_deriv_volume_cents=tot_comm_vol,
            hk_property_trading_profit_cents=hk_prop_prof,
            overseas_managed_sleeve_profit_cents=ov_prof,
            spe_hk_sch16c_profit_cents=spe_prof,
            spe_coinvestors_have_day_to_day_control=spe_ctrl,
        )
        fmask = (1 if inv_ctrl else 0) | (2 if sfo_mgr else 0) | (4 if spe_ctrl else 0)
        ln_res = invoke_lean(
            [
                "ufe2026",
                vehicle_type,
                str(fmask),
                yoa,
                str(direct_nav),
                str(spe_nav),
                str(spe_bps),
                str(prior2y_nav),
                str(qif_inv),
                str(qif_ext_bps),
                str(orig_bps),
                str(emps),
                str(opex),
                str(core_prof),
                str(comm_prof),
                str(comm_vol),
                str(tot_comm_vol),
                str(hk_prop_prof),
                str(ov_prof),
                str(spe_prof),
            ]
        )
        ctx = (vehicle_type, inv_ctrl, sfo_mgr, yoa, direct_nav, spe_nav, spe_bps, orig_bps, comm_vol)
        for k in parity_keys:
            assert py_res[k] == ln_res[k], f"Mismatch on {k} for {ctx}: py={py_res[k]!r} vs lean={ln_res[k]!r}"
        assert ("stale_weight_warning" in py_res) == ("stale_weight_warning" in ln_res)
        assert py_res.get("stale_weight_warning") == ln_res.get("stale_weight_warning")
        return ln_res

    suite_doc = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_ufe_2026.json").read_text(encoding="utf-8"))
    for vec in suite_doc["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_ufe_parity(
            vehicle_type=inp["vehicle_type"],
            inv_ctrl=inp["investors_have_day_to_day_control"],
            sfo_mgr=inp["managed_by_sfo_specified_person"],
            yoa=inp["year_of_assessment"],
            direct_nav=inp.get("direct_sch16c_nav_cents", 0),
            spe_nav=inp.get("spe_sch16c_nav_cents", 0),
            spe_bps=inp.get("fund_spe_ownership_bps", 10_000),
            prior2y_nav=inp.get("prior_2yr_max_savr_nav_cents", 0),
            qif_inv=inp.get("perpetual_24m_investor_count", 0),
            qif_ext_bps=inp.get("perpetual_24m_external_commitment_bps", 0),
            orig_bps=inp.get("originator_net_proceeds_bps", 0),
            emps=inp.get("hk_qualified_employees", 0),
            opex=inp.get("hk_annual_opex_cents", 0),
            core_prof=inp["hk_managed_core_sch16c_profit_cents"],
            comm_prof=inp.get("physical_commodity_profit_cents", 0),
            comm_vol=inp.get("physical_commodity_volume_cents", 0),
            tot_comm_vol=inp.get("total_commodity_and_deriv_volume_cents", 0),
            hk_prop_prof=inp.get("hk_property_trading_profit_cents", 0),
            ov_prof=inp.get("overseas_managed_sleeve_profit_cents", 0),
            spe_prof=inp.get("spe_hk_sch16c_profit_cents", 0),
            spe_ctrl=inp.get("spe_coinvestors_have_day_to_day_control", False),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # All 6 vehicle types across YoA 2025/26, 2026/27, 2027/28 & substance gates
    for vtype in VEHICLE_TYPES:
        for inv_ctrl in (False, True):
            for sfo_mgr in (False, True):
                for yoa, emps, opex in (("2025/26", 0, 0), ("2026/27", 1, 0), ("2027/28", 1, 200_000_000), ("2027/28", 2, 200_000_000)):
                    _assert_ufe_parity(vehicle_type=vtype, inv_ctrl=inv_ctrl, sfo_mgr=sfo_mgr, yoa=yoa, emps=emps, opex=opex)

    # SAVR HK$240M +/- 1 cent SPE look-through combinations on fund_of_one
    for direct_nav, spe_nav, spe_bps, prior2y in (
        (19_999_999_999, 10_000_000_000, 4000, 0),
        (20_000_000_000, 10_000_000_000, 4000, 0),
        (10_000_000_000, 0, 10000, 23_999_999_999),
        (10_000_000_000, 0, 10000, 24_000_000_000),
    ):
        _assert_ufe_parity(
            vehicle_type="fund_of_one",
            sfo_mgr=False,
            direct_nav=direct_nav,
            spe_nav=spe_nav,
            spe_bps=spe_bps,
            prior2y_nav=prior2y,
        )

    # Perpetual QIF s.20AN(6) 30% originator cap & investor/commitment boundaries
    for qif_inv in (4, 5):
        for qif_ext in (9000, 9001):
            for orig_bps in (2999, 3000, 3001):
                _assert_ufe_parity(
                    vehicle_type="perpetual_qif",
                    sfo_mgr=False,
                    qif_inv=qif_inv,
                    qif_ext_bps=qif_ext,
                    orig_bps=orig_bps,
                )

    # 15% physical commodity cross-multiplication & minority SPE co-investment 100% exemption
    for comm_vol in (1499, 1500, 1501):
        for spe_bps in (0, 1, 4000, 10000):
            for spe_ctrl in (False, True):
                _assert_ufe_parity(
                    vehicle_type="collective_investment_scheme",
                    sfo_mgr=True,
                    spe_bps=spe_bps,
                    comm_prof=200_000_000,
                    comm_vol=comm_vol,
                    tot_comm_vol=10000,
                    hk_prop_prof=50_000_000,
                    ov_prof=75_000_000,
                    spe_prof=300_000_000,
                    spe_ctrl=spe_ctrl,
                )


def test_cap622_agm_python_vs_lean_parity() -> None:
    import datetime as dt

    def _assert_agm(
        *,
        cat: str,
        arp: str,
        prop: str,
        inc: str | None = None,
        sub_pub: bool = False,
        first_arp: bool = False,
        single: bool = False,
        s613: bool = False,
        dormant: bool = False,
    ) -> dict[str, Any]:
        py = engine.eval_cap622_agm(
            company_category=cat,
            accounting_reference_end_date=arp,
            proposed_agm_or_circulation_date=prop,
            is_subsidiary_of_public_company=sub_pub,
            is_first_accounting_period=first_arp,
            incorporation_date=inc,
            is_single_member=single,
            has_s613_dispensation_resolution=s613,
            is_dormant=dormant,
        )
        flags = (
            (1 if sub_pub else 0)
            | (2 if first_arp else 0)
            | (4 if single else 0)
            | (8 if s613 else 0)
            | (16 if dormant else 0)
        )
        ln = invoke_lean(["agm", cat, arp, prop, inc or "none", str(flags)])
        assert py == ln, (cat, arp, prop, inc, flags)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 3 official suite vectors
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap622_agm.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_agm(
            cat=inp.get("company_category", "private"),
            arp=inp.get("accounting_reference_end_date", inp.get("anchor_date")),
            prop=inp.get("proposed_agm_or_circulation_date", inp.get("submission_date")),
            inc=inp.get("incorporation_date"),
            sub_pub=inp.get("is_subsidiary_of_public_company", False),
            first_arp=inp.get("is_first_accounting_period", False),
            single=inp.get("is_single_member", False),
            s613=inp.get("has_s613_dispensation_resolution", False),
            dormant=inp.get("is_dormant", False),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. Leap / non-leap month-end clamping across private, public, guarantee
    for cat in ("private", "public", "guarantee"):
        for arp, prop in (
            ("2025-05-31", "2026-02-28"),
            ("2027-05-31", "2028-02-29"),
            ("2026-08-31", "2027-02-28"),
            ("2025-12-31", "2026-09-30"),
        ):
            for sub_pub in (False, True):
                _assert_agm(cat=cat, arp=arp, prop=prop, inc="2024-03-15", sub_pub=sub_pub)

    # 3. First-ARP s.610(2) crossover (11m, 12m exact, 15m, 17m, 18m) & due-1d / due / due+1d across exemptions
    inc_iso = "2025-01-15"
    for arp_iso in ("2025-12-15", "2026-01-15", "2026-04-15", "2026-06-15", "2026-07-15"):
        base_probe = engine.eval_cap622_agm(
            company_category="private",
            accounting_reference_end_date=arp_iso,
            proposed_agm_or_circulation_date=arp_iso,
            is_first_accounting_period=True,
            incorporation_date=inc_iso,
        )
        due_dt = dt.date.fromisoformat(base_probe["agm_statutory_due_date"])
        for delta in (-1, 0, 1):
            prop_iso = (due_dt + dt.timedelta(days=delta)).isoformat()
            for single, s613, dormant in (
                (False, False, False),
                (True, False, False),
                (False, True, False),
                (False, False, True),
            ):
                _assert_agm(
                    cat="private",
                    arp=arp_iso,
                    prop=prop_iso,
                    inc=inc_iso,
                    first_arp=True,
                    single=single,
                    s613=s613,
                    dormant=dormant,
                )


def test_ha_housing_python_vs_lean_parity() -> None:
    def _assert_housing(
        *,
        scheme: str,
        household_size: int,
        unborn: int = 0,
        gross: int | None = None,
        mpf: int | None = None,
        earners: list[int] | None = None,
        assets: int | None = None,
        app_date: str = "2026-04-01",
        all_elderly: bool = False,
        nre: bool = False,
        owns_prop: bool = False,
        has_gf: bool = False,
    ) -> dict[str, Any]:
        py = engine.eval_housing(
            scheme=scheme,
            household_size=household_size,
            monthly_gross_income_cents=gross,
            mandatory_mpf_deduction_cents=mpf,
            earner_monthly_gross_incomes_cents=earners,
            net_asset_cents=assets,
            application_date=app_date,
            all_elderly_60_plus=all_elderly,
            is_non_related_elderly=nre,
            unborn_children_16w_plus=unborn,
            owns_hk_domestic_property=owns_prop,
            has_valid_green_form_or_prh_tenancy=has_gf,
        )
        flags = (
            (1 if all_elderly else 0)
            | (2 if nre else 0)
            | (4 if owns_prop else 0)
            | (8 if has_gf else 0)
        )
        earners_arg = "none" if earners is None else ",".join(str(x) for x in earners)
        ln = invoke_lean(
            [
                "housing",
                scheme,
                str(household_size),
                str(unborn),
                "none" if gross is None else str(gross),
                "none" if mpf is None else str(mpf),
                earners_arg,
                "none" if assets is None else str(assets),
                app_date,
                str(flags),
            ]
        )
        assert py == ln, (scheme, household_size, unborn, gross, mpf, earners, assets, flags)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 5 official HA vectors in vectors/official_test_vectors.json
    official = json.loads((REPO_ROOT / "vectors" / "official_test_vectors.json").read_text(encoding="utf-8"))
    ha_vecs = [v for v in official["vectors"] if v["tool"] == "hk_housing_eval"]
    assert len(ha_vecs) == 5
    for vec in ha_vecs:
        inp = vec["input"]
        ln_vec = _assert_housing(
            scheme=inp["scheme"],
            household_size=inp["household_size"],
            unborn=inp.get("unborn_children_16w_plus", 0),
            gross=inp.get("monthly_gross_income_cents"),
            mpf=inp.get("mandatory_mpf_deduction_cents"),
            earners=inp.get("earner_monthly_gross_incomes_cents"),
            assets=inp.get("net_asset_cents"),
            app_date=inp.get("application_date", "2026-04-01"),
            all_elderly=inp.get("all_elderly_60_plus", False),
            nre=inp.get("is_non_related_elderly", False),
            owns_prop=inp.get("owns_hk_domestic_property", False),
            has_gf=inp.get("has_valid_green_form_or_prh_tenancy", False),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. PRH 2026/27 sizes 1..12 (ordinary, Remark 2 2x elderly asset cap, and 2..12 NRE) at limit +/- 1 cent
    for size in range(1, 13):
        bucket = 10 if size >= 10 else size
        inc_lim, ast_lim = engine.HA_PRH_ORDINARY_2026_27[bucket]
        for inc_delta in (-1, 0, 1):
            _assert_housing(scheme="prh", household_size=size, gross=inc_lim + inc_delta, assets=ast_lim)
        for ast_delta in (-1, 0, 1):
            _assert_housing(scheme="prh", household_size=size, gross=inc_lim, assets=ast_lim + ast_delta)
            _assert_housing(
                scheme="prh",
                household_size=size,
                gross=inc_lim,
                assets=2 * ast_lim + ast_delta,
                all_elderly=True,
            )
        if size >= 2:
            nre_inc, nre_ast = engine.HA_PRH_NON_RELATED_ELDERLY_2026_27[bucket]
            for d in (-1, 0, 1):
                _assert_housing(scheme="prh", household_size=size, gross=nre_inc + d, assets=nre_ast, nre=True)
                _assert_housing(scheme="prh", household_size=size, gross=nre_inc, assets=nre_ast + d, nre=True)

    # 3. Per-earner MPF cliff & cap boundaries, White Form 1p + 1 unborn (16w+) -> 2p+, and Green Form exemptions
    for g in (0, 709_999, 710_000, 710_010, 1_392_600, 1_392_700, 3_000_000, 3_000_100):
        _assert_housing(scheme="prh", household_size=1, earners=[g], assets=10_000_000)
    _assert_housing(scheme="prh", household_size=2, earners=[710_000, 3_200_000], mpf=100_000, assets=20_000_000)
    _assert_housing(scheme="wsm_white_form", household_size=1, unborn=1, gross=5_900_000, assets=123_000_000)
    for gf_scheme in ("hos_green_form", "gsh_green_form"):
        for has_gf in (False, True):
            for owns in (False, True):
                _assert_housing(
                    scheme=gf_scheme,
                    household_size=4,
                    gross=99_000_000,
                    assets=999_000_000,
                    has_gf=has_gf,
                    owns_prop=owns,
                )


def test_cap57_severance_lsp_python_vs_lean_parity() -> None:
    def _assert_splsp(
        *,
        payment_type: str = "sp",
        term_date: str,
        comm_date: str | None = None,
        pre_wage: int | None = None,
        term_wage: int,
        pre_y: int | None = None,
        pre_d: int | None = None,
        post_y: int | None = None,
        post_d: int | None = None,
        ermc: int = 0,
        ervc: int = 0,
    ) -> dict[str, Any]:
        py = engine.eval_severance_lsp(
            termination_date=term_date,
            termination_monthly_wage_cents=term_wage,
            pre_transition_monthly_wage_cents=pre_wage,
            pre_transition_years=pre_y,
            pre_transition_days=pre_d,
            post_transition_years=post_y,
            post_transition_days=post_d,
            employer_mandatory_mpf_cents=ermc,
            employer_voluntary_mpf_or_gratuity_cents=ervc,
            commencement_date=comm_date,
            payment_type=payment_type,
            scheme_contributions_payable=True,  # What the Lean model covers (s.31ZEA). Omitted, only a note is added.
        )
        if pre_y is None and pre_d is None and post_y is None and post_d is None and comm_date is not None:
            split_spec = "auto"
        else:
            split_spec = f"{pre_y or 0}:{pre_d or 0}:{post_y or 0}:{post_d or 0}"
        ln = invoke_lean(
            [
                "splsp",
                payment_type,
                term_date,
                comm_date or "none",
                "none" if pre_wage is None else str(pre_wage),
                str(term_wage),
                split_spec,
                str(ermc),
                str(ervc),
            ]
        )
        assert py == ln, (payment_type, term_date, comm_date, pre_wage, term_wage, split_spec, ermc, ervc)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 4 Labour Department FAQ vectors
    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap57_sp_lsp_mpf_offset.json").read_text(encoding="utf-8")
    )
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_splsp(
            payment_type=inp.get("payment_type", "sp"),
            term_date=inp["termination_date"],
            comm_date=inp.get("commencement_date"),
            pre_wage=inp.get("pre_transition_monthly_wage_cents"),
            term_wage=inp["termination_monthly_wage_cents"],
            pre_y=inp.get("pre_transition_years"),
            pre_d=inp.get("pre_transition_days"),
            post_y=inp.get("post_transition_years"),
            post_d=inp.get("post_transition_days"),
            ermc=inp.get("employer_mandatory_mpf_cents", 0),
            ervc=inp.get("employer_voluntary_mpf_or_gratuity_cents", 0),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. 2025-04-30 vs 2025-05-01 cutoffs, leap-year 2024-02-29 splits, HK$22,500 +/- 1c, HK$390,000 +/- 1c, SP vs LSP
    _assert_splsp(term_date="2025-04-30", comm_date="2020-05-01", term_wage=2_250_000, ermc=5_000_000)
    _assert_splsp(
        term_date="2025-05-01",
        comm_date="2020-05-01",
        pre_wage=2_250_000,
        term_wage=2_250_000,
        ermc=10_000_000,
    )
    _assert_splsp(
        payment_type="sp",
        term_date="2026-03-15",
        comm_date="2024-02-29",
        pre_wage=2_100_000,
        term_wage=2_400_000,
        ermc=3_500_000,
        ervc=500_000,
    )
    for wage in (2_249_999, 2_250_000, 2_250_001, 5_000_000):
        _assert_splsp(term_date="2027-06-01", term_wage=wage, post_y=3, post_d=120, ermc=4_000_000)
    # Incomplete leap service years: the same employment entered as a date or as years + days gives one amount
    for comm, term, years, days in (
        ("2017-06-09", "2019-12-16", 2, 191),  # leap service year, remaining days before 29 Feb 2020
        ("2017-06-09", "2020-03-01", 2, 267),  # leap service year, remaining days include 29 Feb 2020
        ("2017-06-09", "2021-03-01", 3, 266),  # ordinary service year
        ("2025-06-09", "2027-12-16", 2, 191),  # post-transition, leap service year (29 Feb 2028)
        ("2025-06-09", "2026-12-16", 1, 191),  # post-transition, ordinary service year
    ):
        post = comm >= "2025-05-01"
        by_date = _assert_splsp(term_date=term, comm_date=comm, term_wage=2_250_000)
        by_days = _assert_splsp(
            term_date=term,
            term_wage=2_250_000,
            pre_y=0 if post else years,
            pre_d=0 if post else days,
            post_y=years if post else 0,
            post_d=days if post else 0,
        )
        assert by_date["total_sp_lsp_cents"] == by_days["total_sp_lsp_cents"], (comm, term)
        assert by_date["qualifying_service_met"] == by_days["qualifying_service_met"], (comm, term)
    # Straddling qualifying-service boundaries across 1 May 2025 (365 pre vs 366 post leap service year)
    for pt, comm, term, expected_qual in (
        ("lsp", "2022-05-02", "2027-05-01", True),
        ("lsp", "2023-02-28", "2028-02-27", True),
        ("lsp", "2023-03-01", "2028-02-28", False),
        ("lsp", "2023-03-01", "2028-02-29", True),
        ("lsp", "2023-05-01", "2028-04-29", False),
        ("sp", "2024-05-02", "2026-05-01", True),
    ):
        by_date = _assert_splsp(
            payment_type=pt,
            term_date=term,
            comm_date=comm,
            pre_wage=2_250_000,
            term_wage=2_250_000,
        )
        by_days = _assert_splsp(
            payment_type=pt,
            term_date=term,
            pre_wage=2_250_000,
            term_wage=2_250_000,
            pre_y=by_date["pre_transition_years"],
            pre_d=by_date["pre_transition_days"],
            post_y=by_date["post_transition_years"],
            post_d=by_date["post_transition_days"],
        )
        assert by_date["qualifying_service_met"] is expected_qual, (pt, comm, term)
        assert by_days["qualifying_service_met"] is expected_qual, (pt, comm, term)
        assert by_date["total_sp_lsp_cents"] == by_days["total_sp_lsp_cents"], (pt, comm, term)
    # HK$390,000 ceiling clamping (26 years @ HK$22,500 * 2/3 = HK$390,000 exact)
    for pre_y, post_y in ((20, 5), (20, 6), (20, 8), (26, 2), (27, 2)):
        _assert_splsp(
            payment_type="lsp",
            term_date="2028-05-01",
            pre_wage=2_250_000,
            term_wage=2_250_000,
            pre_y=pre_y,
            post_y=post_y,
            ermc=35_000_000,
            ervc=5_000_000,
        )
    for pt, yrs in (("sp", 1), ("sp", 2), ("lsp", 4), ("lsp", 5)):
        _assert_splsp(payment_type=pt, term_date="2027-05-01", term_wage=2_000_000, post_y=yrs)


def test_cap57_leave_smw_python_vs_lean_parity() -> None:
    def _assert_leave_smw(
        *,
        eval_date: str,
        service_years: int = 0,
        duty_tenths: int,
        meal_tenths: int = 0,
        meal_counted: bool = False,
        wages_cents: int,
        is_monthly: bool = True,
        wage_days: int | None = None,
        exemption_type: str = "none",
    ) -> dict[str, Any]:
        py = engine.eval_leave_smw(
            evaluation_date=eval_date,
            completed_years_of_service=service_years,
            duty_hours_tenths=duty_tenths,
            meal_break_hours_tenths=meal_tenths,
            meal_break_on_duty_or_contractual=meal_counted,
            wages_payable_for_period_cents=wages_cents,
            is_monthly_wage_period=is_monthly,
            wage_period_days=wage_days,
            exemption_type=exemption_type,
        )
        ln = invoke_lean(
            [
                "leave-smw",
                eval_date,
                str(service_years),
                str(duty_tenths),
                str(meal_tenths),
                "1" if meal_counted else "0",
                str(wages_cents),
                "1" if is_monthly else "0",
                "0" if wage_days is None else str(wage_days),
                exemption_type,
            ]
        )
        assert py == ln, (eval_date, service_years, duty_tenths, meal_tenths, meal_counted, wages_cents, is_monthly, wage_days, exemption_type)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. Official suite vectors
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap57_leave_smw.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_leave_smw(
            eval_date=inp["evaluation_date"],
            service_years=inp.get("completed_years_of_service", 0),
            duty_tenths=inp["duty_hours_tenths"],
            meal_tenths=inp.get("meal_break_hours_tenths", 0),
            meal_counted=inp.get("meal_break_on_duty_or_contractual", False),
            wages_cents=inp["wages_payable_for_period_cents"],
            is_monthly=inp.get("is_monthly_wage_period", True),
            wage_days=inp.get("wage_period_days"),
            exemption_type=inp.get("exemption_type", "none"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. SMW transition dates, statutory holiday years 2023..2031, service years 0..12
    for dt_iso in ("2025-04-30", "2025-05-01", "2026-04-30", "2026-05-01"):
        for tenths in (1, 3, 5, 7, 9, 1600):
            for meal_counted in (False, True):
                _assert_leave_smw(
                    eval_date=dt_iso,
                    duty_tenths=tenths,
                    meal_tenths=20,
                    meal_counted=meal_counted,
                    wages_cents=700_000,
                )
    for yr in range(2023, 2032):
        _assert_leave_smw(eval_date=f"{yr}-06-01", service_years=yr - 2023, duty_tenths=1600, wages_cents=1_800_000)
    for sy in range(0, 13):
        _assert_leave_smw(eval_date="2026-06-01", service_years=sy, duty_tenths=1600, wages_cents=1_760_000)

    # 3. Exemption modes & leap-Feb 29 vs 28/30/31-day s.49A(3A) cross-multiplied recording boundaries
    for ex in ("none", "live_in_domestic_worker", "specified_student_intern"):
        _assert_leave_smw(eval_date="2026-06-01", duty_tenths=2000, wages_cents=100_000, exemption_type=ex)
    for dt_iso, w_days, probe in (
        ("2028-02-15", 14, (1_760_000 * 14) // 29),
        ("2026-02-15", 14, (1_720_000 * 14) // 28),
        ("2026-06-15", 14, (1_760_000 * 14) // 30),
        ("2026-05-15", 14, (1_760_000 * 14) // 31),
    ):
        for delta in (-1, 0, 1):
            _assert_leave_smw(
                eval_date=dt_iso,
                duty_tenths=800,
                wages_cents=probe + delta,
                is_monthly=False,
                wage_days=w_days,
            )


def test_cap571n_sfc_frr_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap571n_sfc_frr import TYPE1_MODES, eval_sfc_frr_capital

    def _assert_frr(
        *,
        ras: list[int],
        holds_assets: bool,
        type1_mode: str = "standard",
        paid_up: int,
        liquid_cap: int,
        adj_liab: int,
        eval_date: str = "2026-12-14",
    ) -> dict[str, Any]:
        py = dict(
            eval_sfc_frr_capital(
                regulated_activities=ras,
                holds_client_assets=holds_assets,
                type1_mode=type1_mode,
                paid_up_share_capital_cents=paid_up,
                liquid_capital_cents=liquid_cap,
                adjusted_liabilities_cents=adj_liab,
                evaluation_date=eval_date,
            )
        )
        py.pop("fact_provenance", None)
        ln = invoke_lean(
            [
                "sfc-frr",
                ",".join(str(x) for x in ras),
                "1" if holds_assets else "0",
                type1_mode,
                str(paid_up),
                str(liquid_cap),
                str(adj_liab),
                eval_date,
            ]
        )
        assert py == ln, (ras, holds_assets, type1_mode, paid_up, liquid_cap, adj_liab)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. Official suite vectors
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap571n_sfc_frr.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_frr(
            ras=inp["regulated_activities"],
            holds_assets=inp["holds_client_assets"],
            type1_mode=inp.get("type1_mode", "standard"),
            paid_up=inp["paid_up_share_capital_cents"],
            liquid_cap=inp["liquid_capital_cents"],
            adj_liab=inp["adjusted_liabilities_cents"],
            eval_date=inp.get("evaluation_date", "2026-12-14"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. All RA combinations, unsorted/duplicate normalization, 5% variable RLC & 120% s.55 notification cliffs, deficits
    ra_combos = ([1], [4], [9], [1, 4], [1, 9], [4, 9], [9, 1, 4, 1])
    for ras in ra_combos:
        for holds in (False, True):
            for mode in TYPE1_MODES:
                if mode == "introducing_agent_or_trader_no_client_assets" and holds:
                    continue
                _assert_frr(
                    ras=ras,
                    holds_assets=holds,
                    type1_mode=mode,
                    paid_up=500_000_000,
                    liquid_cap=359_999_999,
                    adj_liab=6_000_000_001,
                )
    for lc in (-25_000_000, 0, 299_999_999, 300_000_000, 359_999_999, 360_000_000):
        _assert_frr(ras=[1, 9], holds_assets=True, paid_up=1_000_000_000, liquid_cap=lc, adj_liab=100)


def test_cap282_ec_caps_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules.cap282_ec_caps import CLAIM_TYPES, eval_employees_comp

    def _assert_ec(
        *,
        acc_date: str,
        claim_type: str,
        age: int,
        earnings: int,
        funeral: int = 0,
        attn: int = 0,
        bps: int = 0,
        post_earn: int = 0,
        sick_days: int = 0,
        headcount: int = 1,
    ) -> dict[str, Any]:
        py = dict(
            eval_employees_comp(
                accident_date=acc_date,
                claim_type=claim_type,
                age_at_accident=age,
                monthly_earnings_cents=earnings,
                funeral_expenses_claimed_cents=funeral,
                constant_attention_claimed_cents=attn,
                loss_of_earning_capacity_bps=bps,
                post_accident_earning_power_cents=post_earn,
                sick_leave_days=sick_days,
                employee_headcount=headcount,
            )
        )
        py.pop("fact_provenance", None)
        ln = invoke_lean(
            [
                "ec-caps",
                acc_date,
                claim_type,
                str(age),
                str(earnings),
                str(funeral),
                str(attn),
                str(bps),
                str(post_earn),
                str(sick_days),
                str(headcount),
            ]
        )
        assert py == ln, (acc_date, claim_type, age, earnings, funeral, attn, bps, post_earn, sick_days, headcount)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. Official suite vectors
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap282_ec_caps.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_ec(
            acc_date=inp["accident_date"],
            claim_type=inp["claim_type"],
            age=inp["age_at_accident"],
            earnings=inp["monthly_earnings_cents"],
            funeral=inp.get("funeral_expenses_claimed_cents", 0),
            attn=inp.get("constant_attention_claimed_cents", 0),
            bps=inp.get("loss_of_earning_capacity_bps", 0),
            post_earn=inp.get("post_accident_earning_power_cents", 0),
            sick_days=inp.get("sick_leave_days", 0),
            headcount=inp.get("employee_headcount", 1),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. 2025-04-16 vs 2025-04-17 schedule cutoff across age brackets (39, 40, 55, 56), claim types, s.10 uncapped, s.40 200/201
    for acc_date in ("2023-04-13", "2025-04-16", "2025-04-17", "2026-12-01"):
        for age in (39, 40, 55, 56):
            for ct in CLAIM_TYPES:
                for earn in (0, 571_000, 3_655_000, 3_867_000, 8_000_000):
                    _assert_ec(
                        acc_date=acc_date,
                        claim_type=ct,
                        age=age,
                        earnings=earn,
                        funeral=12_000_000,
                        attn=80_000_000,
                        bps=3500 if ct == "permanent_partial_incapacity" else 0,
                        post_earn=200_000,
                        sick_days=45,
                        headcount=200 if age < 50 else 201,
                    )


def test_cap571d_pi_private_placement_python_vs_lean_parity() -> None:
    import datetime as dt
    from hk_rules_mcp.rules.cap571d_pi_private_placement import INVESTOR_TYPES, eval_pi_private_placement

    def _assert_pi(
        *,
        date_iso: str = "2026-06-15",
        inv_type: str,
        own: int = 0,
        re_eq: int = 0,
        fam: int = 0,
        assoc: int = 0,
        holders: int = 2,
        has_written: bool = False,
        written_bps: int = 0,
        ihc: int = 0,
        assets: int = 0,
        is_ihc: bool = False,
        wholly_pi: bool = False,
        parent_sub_pi: bool = False,
        eval_pp: bool = True,
        non_pi_cnt: int = 0,
        min_sub: int = 0,
        total_offer: int = 0,
    ) -> dict[str, Any]:
        py = dict(
            eval_pi_private_placement(
                assessment_date=dt.date.fromisoformat(date_iso),
                investor_type=inv_type,
                own_portfolio_cents=own,
                real_estate_net_equity_cents=re_eq,
                family_joint_account_portfolio_cents=fam,
                associate_joint_account_portfolio_cents=assoc,
                associate_joint_holder_count=holders,
                has_associate_written_share_agreement=has_written,
                associate_written_share_bps=written_bps,
                wholly_owned_ihc_portfolio_cents=ihc,
                entity_total_assets_cents=assets,
                is_principal_investment_holding_corp=is_ihc,
                wholly_owned_by_qualified_pis=wholly_pi,
                wholly_owns_parent_or_sub_of_qualified_corp_pi=parent_sub_pi,
                evaluate_private_placement=eval_pp,
                non_pi_offerees_12m_count=non_pi_cnt,
                min_subscription_per_investor_cents=min_sub,
                total_offer_consideration_12m_cents=total_offer,
            )
        )
        py.pop("fact_provenance", None)
        flags = (
            (1 if has_written else 0)
            | (2 if is_ihc else 0)
            | (4 if wholly_pi else 0)
            | (8 if parent_sub_pi else 0)
            | (16 if eval_pp else 0)
        )
        ln = invoke_lean(
            [
                "pi-placement",
                date_iso,
                inv_type,
                str(own),
                str(re_eq),
                str(fam),
                str(assoc),
                str(holders),
                str(written_bps),
                str(ihc),
                str(assets),
                str(flags),
                str(non_pi_cnt),
                str(min_sub),
                str(total_offer),
            ]
        )
        assert py == ln, (inv_type, own, re_eq, fam, assoc, holders, flags, non_pi_cnt, min_sub, total_offer)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. Official suite vectors
    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap571d_pi_private_placement.json").read_text(encoding="utf-8")
    )
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_vec = _assert_pi(
            date_iso=inp["assessment_date"],
            inv_type=inp["investor_type"],
            own=inp.get("own_portfolio_cents", 0),
            re_eq=inp.get("real_estate_net_equity_cents", 0),
            fam=inp.get("family_joint_account_portfolio_cents", 0),
            assoc=inp.get("associate_joint_account_portfolio_cents", 0),
            holders=inp.get("associate_joint_holder_count", 2),
            has_written=inp.get("has_associate_written_share_agreement", False),
            written_bps=inp.get("associate_written_share_bps", 0),
            ihc=inp.get("wholly_owned_ihc_portfolio_cents", 0),
            assets=inp.get("entity_total_assets_cents", 0),
            is_ihc=inp.get("is_principal_investment_holding_corp", False),
            wholly_pi=inp.get("wholly_owned_by_qualified_pis", False),
            parent_sub_pi=inp.get("wholly_owns_parent_or_sub_of_qualified_corp_pi", False),
            eval_pp=inp.get("evaluate_private_placement", True),
            non_pi_cnt=inp.get("non_pi_offerees_12m_count", 0),
            min_sub=inp.get("min_subscription_per_investor_cents", 0),
            total_offer=inp.get("total_offer_consideration_12m_cents", 0),
        )
        for ek, ev in vec["expect"].items():
            assert ln_vec[ek] == ev, (vec["id"], ek)

    # 2. All 4 investor types across HK$8M / HK$40M +/- 1c boundaries, real-estate invariance, associate sharing, and Sch. 17 harbours
    for inv in INVESTOR_TYPES:
        for own in (0, 799_999_999, 800_000_000):
            for assets in (0, 3_999_999_999, 4_000_000_000):
                _assert_pi(inv_type=inv, own=own, re_eq=5_000_000_000, assets=assets)
    for holders, has_w, bps in ((2, False, 0), (3, False, 0), (3, True, 7500)):
        _assert_pi(
            inv_type="individual",
            own=200_000_000,
            fam=300_000_000,
            assoc=400_000_000,
            holders=holders,
            has_written=has_w,
            written_bps=bps,
            ihc=100_000_000,
        )
    for is_ihc, wholly_pi, psub in ((True, True, False), (True, False, False), (False, False, True)):
        _assert_pi(inv_type="corporation", is_ihc=is_ihc, wholly_pi=wholly_pi, parent_sub_pi=psub)
    for non_pi in (0, 1, 50, 51):
        for min_sub in (49_999_999, 50_000_000):
            for tot in (0, 1, 500_000_000, 500_000_001):
                _assert_pi(
                    inv_type="individual",
                    own=800_000_000,
                    non_pi_cnt=non_pi,
                    min_sub=min_sub,
                    total_offer=tot,
                )


def test_immd_unis_python_vs_lean_parity() -> None:
    facts_doc = json.loads((REPO_ROOT / "facts" / "immd_eligible_universities.json").read_text(encoding="utf-8"))

    def _assert_uni_visa(
        *,
        scheme: str,
        uni_name: str | None = None,
        unit: str | None = None,
        is_branch: bool = False,
        app_date: str = engine.IMMD_DEFAULT_APPLICATION_DATE,
        income: int = 0,
        has_uni_flag: bool = False,
        grad_5y: bool = False,
        work_exp: int = 4,
        qmas_prereqs: bool = True,
        qmas_flags: list[bool] | None = None,
    ) -> dict[str, Any]:
        flags = list(qmas_flags) if qmas_flags is not None else [True] * 6 + [False] * 6
        uni_res = engine.resolve_immd_university(
            facts_doc,
            university_name=uni_name,
            awarding_unit_or_campus=unit,
            is_continuing_ed_or_branch_arm=is_branch,
            application_date=app_date,
        )
        py = engine.eval_visa(
            scheme,
            annual_income_cents=income,
            has_eligible_uni=has_uni_flag,
            graduated_within_5y=grad_5y,
            work_exp_years=work_exp,
            qmas_prereqs_met=qmas_prereqs,
            qmas_flags=flags,
            university_resolution=uni_res,
        )
        py.pop("fact_provenance", None)

        uni_arg = uni_name if uni_name is not None else "none"
        unit_arg = unit if unit is not None else "none"
        br_arg = "1" if is_branch else "0"
        if scheme == "ttps":
            a_s, b_s, c_s, d_s = (
                str(income),
                "1" if has_uni_flag else "0",
                "1" if grad_5y else "0",
                str(work_exp),
            )
        else:
            mask = sum((1 << idx) for idx, bit in enumerate(flags[:12]) if bit)
            a_s, b_s, c_s, d_s = ("1" if qmas_prereqs else "0", str(mask), "0", "0")

        ln = invoke_lean(["visa-uni", scheme, uni_arg, unit_arg, br_arg, app_date, a_s, b_s, c_s, d_s])
        assert py == ln, (scheme, uni_name, unit, is_branch, app_date, income, flags)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 203 active institutions (English, optional Chinese, "The " prefix, and QMAS-only schools on both ttps & qmas)
    for idx, inst in enumerate(facts_doc["institutions"]):
        _assert_uni_visa(scheme="ttps", uni_name=inst["name_en"], work_exp=4)
        if inst.get("name_zh"):
            _assert_uni_visa(scheme="qmas", uni_name=inst["name_zh"])
        if idx < 12 or not inst["ttps_bachelor_eligible"]:
            _assert_uni_visa(scheme="ttps", uni_name=f"The {inst['name_en']}", grad_5y=True, work_exp=1)
            _assert_uni_visa(scheme="qmas", uni_name=inst["name_en"])

    # 2. Every canonical alias in engine.IMMD_CANONICAL_ALIASES
    for alias in sorted(engine.IMMD_CANONICAL_ALIASES.keys()):
        _assert_uni_visa(scheme="ttps", uni_name=alias, work_exp=3)

    # 3. All 10 delisted institutions on both sides of 2026-01-01 and 2027-01-01
    boundary_dates = ("2025-12-31", "2026-01-01", "2026-12-31", "2027-01-01")
    removed = [(d["name_en"], d["delisted_effective_date"]) for d in facts_doc["delisted_institutions"]]
    assert len(removed) == 10
    for name, cutoff in [*removed, ("UCSC", "2027-01-01"), ("The Dartmouth College", "2027-01-01")]:
        for app_dt in boundary_dates:
            ln_t = _assert_uni_visa(scheme="ttps", uni_name=name, app_date=app_dt, work_exp=4)
            ln_q = _assert_uni_visa(scheme="qmas", uni_name=name, app_date=app_dt)
            assert ln_t["eligible"] is ln_q["eligible"] is (app_dt < cutoff), (name, app_dt)

    # 3b. All 8 added institutions, by official name and by alias, on both sides of the same dates
    added = [(i["name_en"], i["added_effective_date"]) for i in facts_doc["institutions"] if "added_effective_date" in i]
    assert len(added) == 8
    aliases = [
        ("KIT", "2026-01-01"),
        ("The University of Vienna", "2026-01-01"),
        ("廈門大學", "2027-01-01"),
        ("厦门大学", "2027-01-01"),
        ("Pratt", "2027-01-01"),
    ]
    for name, start in [*added, *aliases]:
        for app_dt in ("2024-12-31", *boundary_dates):
            listed = app_dt >= start
            ln_t = _assert_uni_visa(scheme="ttps", uni_name=name, app_date=app_dt, work_exp=4)
            ln_q = _assert_uni_visa(scheme="qmas", uni_name=name, app_date=app_dt)
            assert ln_t["eligible"] is listed and ln_q["eligible"] is listed, (name, app_dt)

    # 4. All official university vectors in vectors/official_test_vectors.json
    off_doc = json.loads((REPO_ROOT / "vectors" / "official_test_vectors.json").read_text(encoding="utf-8"))
    for vec in off_doc["vectors"]:
        inp = vec["input"]
        if vec["tool"] == "hk_visa_eval" and (
            "university_name" in inp
            or "awarding_unit_or_campus" in inp
            or "is_continuing_ed_or_branch_arm" in inp
        ):
            ln_v = _assert_uni_visa(
                scheme=inp["scheme"],
                uni_name=inp.get("university_name"),
                unit=inp.get("awarding_unit_or_campus"),
                is_branch=inp.get("is_continuing_ed_or_branch_arm", False),
                app_date=inp.get("application_date", engine.IMMD_DEFAULT_APPLICATION_DATE),
                income=inp.get("annual_income_cents", 0),
                has_uni_flag=inp.get("has_eligible_uni_bachelor", False),
                grad_5y=inp.get("graduated_within_5_years", False),
                work_exp=inp.get("work_experience_years", 0),
                qmas_prereqs=inp.get("qmas_prerequisites_all_met", True),
                qmas_flags=inp.get("qmas_criteria_flags"),
            )
            for ek, ev in vec["expect"].items():
                assert ln_v[ek] == ev, (vec["id"], ek)

    # 5. Honorary vs branch-arm precedence, Cat A invariance, and QMAS c2/c3 score override (7->5 vs 8->6)
    for unit_trap in (
        "HKU SPACE",
        "CUSCS",
        "PolyU SPEED",
        "CityU SCOPE",
        "Harvard Extension School",
        "專業進修學院",
        "深圳分校",
        "函授學位",
        "Doctor of Laws honoris causa",
        "榮譽博士",
        "名誉硕士",
    ):
        _assert_uni_visa(scheme="ttps", uni_name="University of Hong Kong", unit=unit_trap, work_exp=5)
        _assert_uni_visa(
            scheme="ttps",
            uni_name="University of Hong Kong",
            unit=unit_trap,
            income=250_000_000,
            work_exp=0,
        )
    # QMAS c2 + c3 academic criteria overridden when institution is ineligible: 7->5 (ineligible) vs 8->6 (eligible)
    flags_7 = [True, True, True, True, True, True, True, False, False, False, False, False]
    flags_8 = [True, True, True, True, True, True, True, True, False, False, False, False]
    r7 = _assert_uni_visa(scheme="qmas", uni_name="Unlisted Metro College", qmas_flags=flags_7)
    assert r7["criteria_met"] == 5 and r7["eligible"] is False and r7["qmas_academic_criteria_overridden"] is True
    r8 = _assert_uni_visa(scheme="qmas", uni_name="Unlisted Metro College", qmas_flags=flags_8)
    assert r8["criteria_met"] == 6 and r8["eligible"] is True and r8["qmas_academic_criteria_overridden"] is True


def test_immd_pr_7yr_python_vs_lean_parity() -> None:
    def _assert_pr7yr(
        *,
        paragraph_mode: str = "para_2b_chinese_citizen",
        evaluation_date_iso: str,
        residence_periods: list[dict[str, str]],
        absence_periods: list[dict[str, str]] | None = None,
        expiry_iso: str | None = None,
    ) -> dict[str, Any]:
        abs_list = list(absence_periods) if absence_periods is not None else []
        py = engine.eval_pr_7yr(
            residence_periods=residence_periods,
            absence_periods=abs_list,
            evaluation_date=evaluation_date_iso,
            current_limit_of_stay_expiry=expiry_iso,
            paragraph_mode=paragraph_mode,
        )
        res_csv = ",".join(f"{p['start_date']}:{p['end_date']}:{p['stay_category']}" for p in residence_periods)
        abs_csv = ",".join(f"{a['departure_date']}:{a['return_date']}" for a in abs_list) if abs_list else "none"
        exp_arg = expiry_iso if expiry_iso is not None else "none"
        ln = invoke_lean(["pr7yr", paragraph_mode, evaluation_date_iso, res_csv, abs_csv, exp_arg])
        assert py == ln, (paragraph_mode, evaluation_date_iso, residence_periods, abs_list, expiry_iso)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 4 official vectors in vectors/suites/immd_pr_7yr.json
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "immd_pr_7yr.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_v = _assert_pr7yr(
            paragraph_mode=inp.get("paragraph_mode", "para_2d_non_chinese"),
            evaluation_date_iso=inp["evaluation_date"],
            residence_periods=inp["residence_periods"],
            absence_periods=inp.get("absence_periods"),
            expiry_iso=inp.get("current_limit_of_stay_expiry"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # 2. 2555 vs 2556 vs 2557 calendar-day leap-year cliffs (including Feb 29 -> Feb 28 clamping)
    for start_iso, end_dates in (
        ("2020-02-29", ("2027-02-27", "2027-02-28", "2027-03-01")),
        ("2019-03-01", ("2026-02-27", "2026-02-28", "2026-03-01")),
        ("2018-01-01", ("2024-12-30", "2024-12-31", "2025-01-01")),
    ):
        for eval_dt in end_dates:
            _assert_pr7yr(
                evaluation_date_iso=eval_dt,
                residence_periods=[{"start_date": start_iso, "end_date": eval_dt, "stay_category": "ttps"}],
            )

    # 3. Adjacent (+1d) vs gapped (+2d) vs s.2(4)-interrupted spans under Para 2(b) vs Para 2(d)
    for para in ("para_2b_chinese_citizen", "para_2d_non_chinese"):
        # Adjacent spans merge
        _assert_pr7yr(
            paragraph_mode=para,
            evaluation_date_iso="2026-06-01",
            residence_periods=[
                {"start_date": "2019-05-01", "end_date": "2022-05-01", "stay_category": "student"},
                {"start_date": "2022-05-02", "end_date": "2026-05-15", "stay_category": "iang"},
            ],
        )
        # 2-day gap bridged by s.2(4) visitor/FDH does NOT merge
        for s24_cat in ("foreign_domestic_helper", "imported_worker", "visitor", "consular"):
            _assert_pr7yr(
                paragraph_mode=para,
                evaluation_date_iso="2026-06-01",
                residence_periods=[
                    {"start_date": "2019-01-01", "end_date": "2022-05-01", "stay_category": "gep"},
                    {"start_date": "2022-05-02", "end_date": "2022-06-01", "stay_category": s24_cat},
                    {"start_date": "2022-06-02", "end_date": "2026-06-01", "stay_category": "qmas"},
                ],
            )

    # 4. ROP145 179d / 180d / 181d clamped absence boundaries & 3-month vs 28-day extension windows
    for ret_iso in ("2023-06-29", "2023-06-30", "2023-07-01"):  # from 2023-01-01: 179d, 180d, 181d
        _assert_pr7yr(
            evaluation_date_iso="2026-11-01",
            residence_periods=[{"start_date": "2019-11-01", "end_date": "2026-11-01", "stay_category": "ttps"}],
            absence_periods=[{"departure_date": "2023-01-01", "return_date": ret_iso}],
        )
    for cat in ("ttps", "qmas", "student", "dependant"):
        for eval_dt in ("2024-10-31", "2024-11-01", "2026-08-31", "2026-09-01", "2026-11-02", "2026-11-30", "2026-12-01"):
            _assert_pr7yr(
                evaluation_date_iso=eval_dt,
                residence_periods=[{"start_date": "2022-12-01", "end_date": "2026-11-30", "stay_category": cat}],
                expiry_iso="2026-11-30",
            )


def test_cap112_deductions_python_vs_lean_parity() -> None:
    def _assert_ded(
        *,
        gross: int,
        mpf: int = 0,
        ded: int = 0,
        allow: int = 13_200_000,
        qdap: int = 0,
        tvc: int = 0,
        vhis: list[int] | None = None,
        self_edu: int = 0,
        rent: int = 0,
        newborn: bool = False,
        cotenants: int = 1,
        ya: str = "2026/27",
    ) -> dict[str, Any]:
        vhis_list = list(vhis) if vhis is not None else []
        py = engine.eval_tax(
            "salaries",
            gross,
            mpf,
            ded,
            allow,
            True,
            qdap,
            tvc,
            vhis_list,
            self_edu,
            rent,
            newborn,
            cotenants,
            ya,
        )
        vhis_csv = ",".join(str(v) for v in vhis_list) if vhis_list else "none"
        ln = invoke_lean(
            [
                "tax-deductions",
                str(gross),
                str(mpf),
                str(ded),
                str(allow),
                str(qdap),
                str(tvc),
                vhis_csv,
                str(self_edu),
                str(rent),
                "1" if newborn else "0",
                str(cotenants),
                ya,
            ]
        )
        assert py == ln, (gross, mpf, ded, allow, qdap, tvc, vhis_list, self_edu, rent, newborn, cotenants, ya)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. Modular suite vectors
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_deductions.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_v = _assert_ded(
            gross=inp["gross_or_profits_cents"],
            mpf=inp.get("mpf_paid_cents", 0),
            ded=inp.get("other_deductions_cents", 0),
            allow=inp.get("allowances_cents", 0),
            qdap=inp.get("qdap_cents", 0),
            tvc=inp.get("tvc_cents", 0),
            vhis=inp.get("vhis_per_person_cents"),
            self_edu=inp.get("self_education_cents", 0),
            rent=inp.get("domestic_rent_cents", 0),
            newborn=inp.get("domestic_rent_newborn", False),
            cotenants=inp.get("domestic_rent_cotenants", 1),
            ya=inp.get("year_of_assessment", "2026/27"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # 2. Multi-person VHIS lists (no cross-subsidy), 6-person family, QDAP+TVC 60k +/- 1c, self-edu 100k +/- 1c
    for vhis_case in (
        [],
        [799_999],
        [800_000],
        [800_001],
        [900_000, 700_000],
        [1_200_000, 800_000, 400_000, 800_001, 0, 799_999],
    ):
        _assert_ded(gross=55_000_000, mpf=1_800_000, vhis=vhis_case, allow=14_500_000)

    for qdap, tvc in ((3_000_000, 2_999_999), (3_000_000, 3_000_000), (4_000_000, 2_000_001)):
        for self_edu in (0, 9_999_999, 10_000_000, 10_000_001):
            _assert_ded(gross=80_000_000, qdap=qdap, tvc=tvc, self_edu=self_edu, allow=13_200_000)

    # 3. s.26X / s.26Z(1) / s.26ZA domestic rent across 100k +/- 1c, 120k +/- 1c, and cotenants in {1, 2, 3, 4, 16}
    for newborn in (False, True):
        for cotenants in (1, 2, 3, 4, 16):
            base_cap = (12_000_000 if newborn else 10_000_000) // cotenants
            for rent in (0, base_cap - 1, base_cap, base_cap + 1, 15_000_000):
                _assert_ded(
                    gross=45_000_000,
                    mpf=1_800_000,
                    rent=rent,
                    newborn=newborn,
                    cotenants=cotenants,
                    allow=13_200_000,
                )

    # 4. YA 2025/26 one-off reduction: assessed tax 0, just below, at and above the HK$3,000 maximum
    #    (HK$3,000 of progressive tax = HK$83,333.33 net chargeable income), with and without deductions
    for ya in ("2025/26", "2026/27"):
        for nci in (0, 1, 50, 8_333_316, 8_333_317, 8_333_333, 8_333_334, 8_333_350, 36_800_000, 700_000_000):
            for rent in (0, 2_000_000):
                _assert_ded(gross=13_200_000 + nci, rent=rent, allow=13_200_000, ya=ya)


def test_cap112_property_tax_python_vs_lean_parity() -> None:
    facts_doc = json.loads((REPO_ROOT / "facts" / "cap112_property_tax.json").read_text(encoding="utf-8"))

    def _assert_prop_tax(
        *,
        ya: str = "2026/27",
        gross_rent: int,
        irrec_rent: int = 0,
        owner_rates: int = 0,
        mort_int: int = 0,
        sal_net: int = 0,
        allow: int | None = None,
    ) -> dict[str, Any]:
        py = engine.eval_property_tax(
            gross_rental_income_cents=gross_rent,
            irrecoverable_rent_cents=irrec_rent,
            owner_paid_rates_cents=owner_rates,
            rental_mortgage_interest_cents=mort_int,
            salaries_net_income_before_allowances_cents=sal_net,
            personal_allowances_cents=allow,
            year_of_assessment=ya,
            facts=facts_doc,
        )
        py.pop("fact_provenance", None)
        allow_arg = "default" if allow is None else str(allow)
        ln = invoke_lean(
            [
                "property-tax",
                ya,
                str(gross_rent),
                str(irrec_rent),
                str(owner_rates),
                str(mort_int),
                str(sal_net),
                allow_arg,
            ]
        )
        assert py == ln, (ya, gross_rent, irrec_rent, owner_rates, mort_int, sal_net, allow)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 4 official vectors in vectors/suites/cap112_property_tax.json
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_property_tax.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_v = _assert_prop_tax(
            ya=inp.get("year_of_assessment", "2026/27"),
            gross_rent=inp["gross_rental_income_cents"],
            irrec_rent=inp.get("irrecoverable_rent_cents", 0),
            owner_rates=inp.get("owner_paid_rates_cents", 0),
            mort_int=inp.get("rental_mortgage_interest_cents", 0),
            sal_net=inp.get("salaries_net_income_before_allowances_cents", 0),
            allow=inp.get("personal_allowances_cents"),
        )
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # 2. YoA 2025/26 (13.2M) vs 2026/27 (14.5M) default allowances & sub-dollar 20% repairs / 15% tax truncation
    for ya in ("2025/26", "2026/27"):
        for gross_rent in (0, 1, 5, 7, 99, 100, 101, 36_000_003):
            _assert_prop_tax(ya=ya, gross_rent=gross_rent, irrec_rent=2, owner_rates=1, allow=None)

    # The unused HK$2,000 of the Salaries Tax reduction cannot reduce standalone Property Tax.
    _assert_prop_tax(ya="2025/26", gross_rent=18_000_000, sal_net=18_200_000)

    # 3. Mortgage interest straddling NAV +/- 1c, progressive 17% crossover, and HK$5M +/- 1c 16% standard-rate cliff
    nav_sample = 28_800_000  # 80% of 36,000,000
    for mort_int in (0, nav_sample - 1, nav_sample, nav_sample + 1, 50_000_000):
        for sal_net in (0, 35_000_000, 120_000_000, 499_999_999, 500_000_000, 500_000_001, 600_000_000):
            for ya in ("2025/26", "2026/27"):
                _assert_prop_tax(
                    ya=ya,
                    gross_rent=36_000_000,
                    mort_int=mort_int,
                    sal_net=sal_net,
                    allow=None,
                )


def test_claim_audit_and_scenario_compare_python_vs_lean_parity() -> None:
    from benchmarks.run_trap_benchmark import (
        DEFAULT_BASELINE_PATH,
        load_benchmark,
        load_jsonl_responses,
        parse_llm_answer,
    )
    from hk_rules_mcp import mcp_server

    def _assert_claim_audit(specs: list[dict[str, Any]]) -> dict[str, Any]:
        py = engine.eval_claim_audit_batch(specs)
        encoded_items: list[str] = []
        for sp in specs:
            cid = str(sp["claim_id"])
            is_cent = "1" if sp["is_cent_field"] else "0"
            ckind = str(sp["claimed_kind"])
            cval_raw = sp["claimed_value"]
            if ckind == "bool":
                cval_str = "1" if cval_raw else "0"
            else:
                cval_str = str(cval_raw)
            if not sp["actual_found"]:
                akind = "missing"
                aval_str = "none"
            else:
                av = sp["actual_value"]
                if isinstance(av, bool):
                    akind = "bool"
                    aval_str = "1" if av else "0"
                elif isinstance(av, int):
                    akind = "int"
                    aval_str = str(av)
                elif isinstance(av, str):
                    akind = "str"
                    aval_str = av
                else:
                    akind = "other"
                    aval_str = ""
            tol_str = str(sp.get("tolerance_cents", 0))
            scale_str = str(sp.get("value_scale", 1))
            tier_str = str(sp.get("verification_tier", "tier3_lean4_proved"))
            encoded_items.append(
                f"{cid}|{is_cent}|{ckind}|{cval_str}|{akind}|{aval_str}|{tol_str}|{scale_str}|{tier_str}"
            )
        ln = invoke_lean(["claim-audit", ";".join(encoded_items)])
        assert py == ln, specs
        return ln

    def _assert_scenario_compare(
        tiers: list[str],
        metric_series: list[tuple[str, list[tuple[str, int]]]],
    ) -> dict[str, Any]:
        py = engine.eval_scenario_compare_summary(tiers, metric_series)
        if not metric_series:
            mspec = "none"
        else:
            parts = []
            for ckey, pairs in metric_series:
                rhs = ",".join(f"{lbl}:{val}" for lbl, val in pairs)
                parts.append(f"{ckey}={rhs}")
            mspec = ";".join(parts)
        ln = invoke_lean(["scenario-compare", ",".join(tiers), mspec])
        assert py == ln, (tiers, metric_series)
        return ln

    # 1. All 10 trap benchmark ground-truth claims & 9 stale baseline drift claims (HK$3,789,266 = 378,926,600c)
    bench = load_benchmark()
    prompts = bench["prompts"]
    stale_raw = load_jsonl_responses(DEFAULT_BASELINE_PATH)

    for mode, raw_map, exp_passed, exp_drift in (
        ("ground_truth", None, 10, 0),
        ("stale_baseline", stale_raw, 1, 378_926_600),
    ):
        batch_specs: list[dict[str, Any]] = []
        for item in prompts:
            receipt = mcp_server.execute_tool(item["mcp_tool"], item["mcp_args"])
            field_path = item["extract_receipt_field"]
            segs = field_path.split(".")
            cur: Any = receipt
            for seg in segs:
                cur = cur[seg]
            claimed_val = (
                item["expected_answer"]
                if raw_map is None
                else parse_llm_answer(raw_map[item["id"]], item["answer_type"])
            )
            ckind = "bool" if isinstance(claimed_val, bool) else ("int" if isinstance(claimed_val, int) else "str")
            batch_specs.append(
                {
                    "claim_id": f"{mode}_{item['id']}",
                    "is_cent_field": segs[-1].endswith("_cents"),
                    "claimed_kind": ckind,
                    "claimed_value": claimed_val,
                    "actual_found": True,
                    "actual_value": cur,
                    "tolerance_cents": 0,
                    "value_scale": int(item.get("receipt_divisor", 1)),
                    "verification_tier": receipt["verification_tier"],
                }
            )
        ln_res = _assert_claim_audit(batch_specs)
        assert ln_res["passed_count"] == exp_passed
        assert ln_res["total_abs_drift_cents"] == exp_drift
        # Issue #143: every benchmark receipt (the cap622_nar1 one included) is tier3, so the batch stays tier3.
        assert ln_res["verification_tier"] == "tier3_lean4_proved"

    # 2. Sub-dollar whole-HKD scale=100 remainder traps, non-cent drift_units isolation, missing fields & tier monotonicity
    edge_specs = [
        {
            "claim_id": "subdollar_rem_1c_fails_scale100",
            "is_cent_field": True,
            "claimed_kind": "int",
            "claimed_value": 1000,
            "actual_found": True,
            "actual_value": 100_001,
            "tolerance_cents": 0,
            "value_scale": 100,
            "verification_tier": "tier3_lean4_proved",
        },
        {
            "claim_id": "exact_whole_hkd_passes_scale100",
            "is_cent_field": True,
            "claimed_kind": "int",
            "claimed_value": 1000,
            "actual_found": True,
            "actual_value": 100_000,
            "tolerance_cents": 0,
            "value_scale": 100,
            "verification_tier": "tier3_lean4_proved",
        },
        {
            "claim_id": "tolerance_within_50c_passes_without_adding_drift",
            "is_cent_field": True,
            "claimed_kind": "int",
            "claimed_value": 100_040,
            "actual_found": True,
            "actual_value": 100_000,
            "tolerance_cents": 50,
            "value_scale": 1,
            "verification_tier": "tier3_lean4_proved",
        },
        {
            "claim_id": "non_cent_units_never_alias_into_cent_drift",
            "is_cent_field": False,
            "claimed_kind": "int",
            "claimed_value": 24,
            "actual_found": True,
            "actual_value": 36,
            "tolerance_cents": 0,
            "value_scale": 1,
            "verification_tier": "tier2_boundary_swept",
        },
        {
            "claim_id": "missing_nested_field",
            "is_cent_field": True,
            "claimed_kind": "str",
            "claimed_value": "Category A",
            "actual_found": False,
            "actual_value": None,
            "tolerance_cents": 0,
            "value_scale": 1,
            "verification_tier": "tier3_lean4_proved",
        },
        {
            "claim_id": "bool_and_str_exact_match",
            "is_cent_field": False,
            "claimed_kind": "bool",
            "claimed_value": True,
            "actual_found": True,
            "actual_value": True,
            "tolerance_cents": 0,
            "value_scale": 1,
            "verification_tier": "tier3_lean4_proved",
        },
        {
            "claim_id": "present_null_never_matches_str_none",
            "is_cent_field": False,
            "claimed_kind": "str",
            "claimed_value": "None",
            "actual_found": True,
            "actual_value": None,
            "tolerance_cents": 0,
            "value_scale": 1,
            "verification_tier": "tier3_lean4_proved",
        },
    ]
    edge_ln = _assert_claim_audit(edge_specs)
    assert edge_ln["verification_tier"] == "tier2_boundary_swept"
    assert edge_ln["total_abs_drift_cents"] == 1
    assert edge_ln["passed_count"] == 3 and edge_ln["failed_count"] == 4

    # 3. Scenario comparison delta, tie-breaking (first-seen stability), signed FRR excess cents, and tier monotonicity
    _assert_scenario_compare(
        ["tier3_lean4_proved", "tier3_lean4_proved", "tier3_lean4_proved"],
        [
            ("duty_cents", [("pre_2026", 446_250_000), ("post_2026", 575_000_000), ("tie_pre", 446_250_000)]),
            ("excess_liquid_capital_cents", [("breach", -50_000_000), ("buffer", 25_000_000), ("safe", 120_000_000)]),
        ],
    )
    _assert_scenario_compare(
        ["tier3_lean4_proved", "tier2_boundary_swept", "tier1_official_vectors"],
        [("tax_payable_cents", [("opt_a", 0), ("opt_b", 0)])],
    )
    _assert_scenario_compare(["tier3_lean4_proved", "tier2_boundary_swept"], [])


def test_demand_index_python_vs_lean_parity() -> None:
    from hk_rules_mcp import mcp_server
    from hk_rules_mcp.rules import demand_index

    roadmap_doc = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    roadmap_modules = tuple(roadmap_doc["modules"])
    known_names = mcp_server.KNOWN_TOOL_NAMES
    known_tools_csv = ",".join(sorted(known_names))

    def _chapters_spec(modules: tuple[dict[str, Any], ...]) -> str:
        # Issue #211: pass every candidate slug, so that Lean strips live tools from the caller's list itself.
        records: list[str] = []
        for mod in modules:
            cid = str(mod["id"])
            raw_slugs = mod.get("candidate_slugs")
            slugs = raw_slugs if isinstance(raw_slugs, list) else demand_index.CANDIDATE_SLUGS_BY_CHAPTER.get(cid, ())
            records.append(
                f"{cid}|{mod.get('pillar', '')}|{mod.get('cap', '')}|{mod.get('title_en', '')}"
                f"|{mod.get('status', 'unclaimed')}|{','.join(slugs) or 'none'}"
            )
        return "\n".join(records)

    def _assert_demand(
        *,
        pillar: str = "all",
        top_n: int = 10,
        include_live: bool = False,
        total_calls: int = 0,
        stale_fired: int = 0,
        unmapped_unknown_calls: int = 0,
        calls_by_tool: dict[str, int] | None = None,
        unknown_counts: dict[str, int] | None = None,
        auto_unmapped: bool = False,
        modules: tuple[dict[str, Any], ...] = roadmap_modules,
    ) -> dict[str, Any]:
        live_map = dict(calls_by_tool or {})
        unk_map = dict(unknown_counts or {})
        py = demand_index.eval_demand_index_snapshot(
            pillar=pillar,
            top_n=top_n,
            include_live=include_live,
            total_calls=total_calls,
            stale_fired=stale_fired,
            unmapped_unknown_calls=unmapped_unknown_calls,
            calls_by_tool=live_map,
            unknown_counts=unk_map,
            roadmap_modules=modules,
            known_tool_names=known_names,
        )
        live_csv = ",".join(f"{k}:{v}" for k, v in live_map.items()) if live_map else "none"
        unk_csv = ",".join(f"{k}:{v}" for k, v in unk_map.items()) if unk_map else "none"
        ln = invoke_lean(
            [
                "demand-index",
                pillar,
                str(top_n),
                "1" if include_live else "0",
                str(total_calls),
                str(stale_fired),
                "auto" if auto_unmapped else str(unmapped_unknown_calls),
                live_csv,
                unk_csv,
                _chapters_spec(modules),
                known_tools_csv,
            ]
        )
        assert py == ln, (pillar, top_n, include_live, total_calls, stale_fired, unmapped_unknown_calls)
        assert py["verification_tier"] == "tier3_lean4_proved"
        return ln

    # 1. All 3 vectors in vectors/suites/demand_index.json
    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "demand_index.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        inp = vec["input"]
        ln_v = _assert_demand(
            pillar=inp.get("pillar", "all"),
            top_n=inp.get("top_n", 10),
            include_live=inp.get("include_live", False),
        )
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # 2. All 10 PILLAR_FILTERS across include_live in (False, True) and top_n truncation boundaries {1, 2, 5, 10, 25}
    sample_live = {
        "hk_stamp_duty_eval": 4,
        "hk_tax_eval": 4,
        "hk_visa_eval": 2,
        "hk_employment_eval": 0,
    }
    sample_unk = {
        "hk_connected_tx_eval": 3,
        "hk_hkex_ch14a_eval": 2,
        "hk_distributable_profits_eval": 5,
        "hk_cies_30m_eval": 1,
        "hk_hkex_ch14_eval": 4,
        "hk_sme_frs_eval": 4,
    }
    for pil in demand_index.PILLAR_FILTERS:
        _assert_demand(
            pillar=pil,
            top_n=10,
            include_live=False,
            total_calls=29,
            stale_fired=3,
            unmapped_unknown_calls=0,
            calls_by_tool=sample_live,
            unknown_counts=sample_unk,
            auto_unmapped=True,
        )
        _assert_demand(
            pillar=pil,
            top_n=25,
            include_live=True,
            total_calls=35,
            stale_fired=5,
            unmapped_unknown_calls=6,
            calls_by_tool=sample_live,
            unknown_counts=sample_unk,
        )

    for tn in (1, 2, 5, 10, 25):
        _assert_demand(
            pillar="all",
            top_n=tn,
            include_live=True,
            total_calls=97,
            stale_fired=19,
            unmapped_unknown_calls=12,
            calls_by_tool=sample_live,
            unknown_counts=sample_unk,
        )

    # 3. Zero-call vs prime-denominator (7, 97, 10007) basis-point floor division & stale_fired boundaries
    _assert_demand(pillar="all", top_n=5, total_calls=0, stale_fired=0, auto_unmapped=True)
    for tot in (7, 97, 10_007):
        for sf in (0, 1, tot // 2, tot):
            _assert_demand(
                pillar="all",
                top_n=5,
                total_calls=tot,
                stale_fired=sf,
                calls_by_tool={"hk_stamp_duty_eval": 3, "hk_tax_eval": 2, "hk_visa_eval": 2},
                unknown_counts={"hk_cap380_pwif_eval": 1, "hk_unmapped_probe_eval": 1},
                unmapped_unknown_calls=1,
                auto_unmapped=True,
            )

    # 4. Lean strips the caller's live tools from candidate slugs (issue #211). No roadmap entry lists one today.
    probe = {
        "id": "probe",
        "pillar": "tax",
        "cap": "Cap. 0",
        "title_en": "Probe",
        "status": "unclaimed",
        "candidate_slugs": [*sorted(known_names), "hk_probe_eval"],
    }
    ln_probe = _assert_demand(
        pillar="tax",
        top_n=1,
        total_calls=9,
        unknown_counts={"hk_stamp_duty_eval": 5, "hk_probe_eval": 4},
        unmapped_unknown_calls=5,
        auto_unmapped=True,
        modules=(*roadmap_modules, probe),
    )
    assert ln_probe["roadmap_demand_ranking"][0]["chapter_id"] == "probe"
    assert ln_probe["roadmap_demand_ranking"][0]["candidate_slugs"] == ["hk_probe_eval"]
    assert ln_probe["roadmap_demand_ranking"][0]["observed_unfulfilled_calls"] == 4


def test_demand_index_lean_cli_requires_caller_supplied_lists() -> None:
    """Issue #211: Lean embeds no roadmap or tool list, so the old shortcuts must fail instead of using stale data."""
    counts = ["0", "0", "0", "none", "none"]
    chapter = "probe|tax|Cap. 0|Probe|unclaimed|hk_probe_eval"
    ok = invoke_lean(["demand-index", "all", "1", "0", *counts, chapter, "none"])
    assert ok["roadmap_demand_ranking"][0]["candidate_slugs"] == ["hk_probe_eval"]
    for args in (
        ["all", "1", "0", "0", "none", "none"],
        ["all", "1", "0", *counts, chapter],
        ["all", "1", "0", *counts, "default", "hk_tax_eval"],
        ["all", "1", "0", *counts, chapter, "hk_tax_eval,,hk_visa_eval"],
    ):
        proc = subprocess.run(
            [str(resolve_binary()), "demand-index", *args], text=True, capture_output=True, timeout=10
        )
        assert proc.returncode != 0, args


def test_hkex_ch14a_connected_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import hkex_ch14a_connected

    def _assert_ch14a(args: dict[str, Any]) -> dict[str, Any]:
        py = hkex_ch14a_connected.handle_hk_hkex_ch14a_connected_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        tx_date = args["transaction_date"]
        conn_level = args["connected_level"]
        is_normal = args["is_normal_commercial_terms_or_better"]
        is_cont = args.get("is_continuing", False)
        rev_na = args.get("revenue_not_applicable", False)
        new_iss = args.get("involves_issuer_new_securities_issue", False)
        board_ok = args.get("board_and_ined_fairness_confirmed", False)
        flags = (
            (1 if is_normal else 0)
            | (2 if is_cont else 0)
            | (4 if rev_na else 0)
            | (8 if new_iss else 0)
            | (16 if board_ok else 0)
        )
        s_prof = args.get("subject_profits_cents")
        i_prof = args.get("issuer_profits_cents")
        ln = invoke_lean(
            [
                "hkex-ch14a",
                tx_date,
                conn_level,
                str(flags),
                str(args["consideration_cents"]),
                str(args["issuer_market_cap_5d_avg_cents"]),
                str(args["subject_assets_cents"]),
                str(args["issuer_total_assets_cents"]),
                str(args.get("subject_revenue_cents", 0)),
                str(args.get("issuer_revenue_cents", 0)),
                "none" if s_prof is None else str(s_prof),
                "none" if i_prof is None else str(i_prof),
                str(args.get("treasury_shares_transferred", 0)),
                str(args.get("consideration_shares_acquired_or_referenced", 0)),
                str(args.get("issuer_issued_shares_excl_treasury", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "hkex_ch14a_connected.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        ln_v = _assert_ch14a(vec["input"])
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # Prime-denominator strict '<' cross-multiplication & HK$3M / HK$10M cliffs + LR 14A.76 profit-exclusion invariance
    den = 1_000_003
    for conn in ("issuer_level", "subsidiary_only"):
        for is_cont in (False, True):
            for board_ok in (False, True):
                for num in (0, 1000, 1001, 10_000, 10_001, 50_000, 50_001, 250_000, 250_001):
                    for cons in (299_999_999, 300_000_000, 999_999_999, 1_000_000_000):
                        if (conn, is_cont, board_ok) != ("issuer_level", False, False) and cons not in (299_999_999, 1_000_000_000):
                            continue
                        _assert_ch14a(
                            {
                                "transaction_date": "2026-07-01",
                                "connected_level": conn,
                                "is_normal_commercial_terms_or_better": True,
                                "is_continuing": is_cont,
                                "board_and_ined_fairness_confirmed": board_ok,
                                "consideration_cents": cons,
                                "issuer_market_cap_5d_avg_cents": 100_000_000_000,
                                "subject_assets_cents": num,
                                "issuer_total_assets_cents": den,
                                "revenue_not_applicable": True,
                                "subject_profits_cents": -50_000_000 if is_cont else 999_999_999_999,
                                "issuer_profits_cents": 10_000_000,
                            }
                        )

    # 2024-06-10 vs 2024-06-11 treasury-share & new-issue carve-out cliffs
    for tx_dt in ("2024-06-10", "2024-06-11"):
        for treas_sh, cons_sh, new_iss in ((0, 0, False), (100, 0, False), (0, 100, False), (0, 0, True)):
            if tx_dt < "2024-06-11" and treas_sh > 0:
                continue
            _assert_ch14a(
                {
                    "transaction_date": tx_dt,
                    "connected_level": "issuer_level",
                    "is_normal_commercial_terms_or_better": True,
                    "consideration_cents": 50_000_000,
                    "issuer_market_cap_5d_avg_cents": 100_000_000_000,
                    "subject_assets_cents": 10_000_000,
                    "issuer_total_assets_cents": 100_000_000_000,
                    "subject_revenue_cents": 5_000_000,
                    "issuer_revenue_cents": 50_000_000_000,
                    "treasury_shares_transferred": treas_sh,
                    "consideration_shares_acquired_or_referenced": cons_sh,
                    "involves_issuer_new_securities_issue": new_iss,
                    "issuer_issued_shares_excl_treasury": 1_000_000 if (treas_sh > 0 or cons_sh > 0) else 0,
                }
            )


def test_cap622_consolidation_distributable_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import cap622_consolidation_distributable

    def _assert_cap622_acc(args: dict[str, Any]) -> dict[str, Any]:
        py = cap622_consolidation_distributable.handle_hk_cap622_accounting_gates_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        flags = (
            (1 if args["is_listed_company"] else 0)
            | (2 if args.get("post_distribution_solvency_confirmed", True) else 0)
            | (4 if args.get("has_subsidiaries", False) else 0)
            | (8 if args.get("parent_is_body_corporate", False) else 0)
            | (16 if args.get("is_wholly_owned_subsidiary", False) else 0)
            | (32 if args.get("written_notice_at_least_6m_before_fye", False) else 0)
            | (64 if args.get("all_members_agreed_in_writing_on_or_before_fye", False) else 0)
            | (128 if args.get("dormant_special_resolution_delivered_to_cr", False) else 0)
            | (256 if args.get("is_s5_7_excluded_institution", False) else 0)
            | (512 if args.get("is_private_company_limited_by_shares", True) else 0)
        )
        ln = invoke_lean(
            [
                "cap622-accounting",
                args["financial_year_end_date"],
                str(flags),
                str(args["accumulated_realized_profits_cents"]),
                str(args["accumulated_realized_losses_cents"]),
                str(args.get("accumulated_unrealized_profits_cents", 0)),
                str(args.get("accumulated_unrealized_losses_cents", 0)),
                str(args["called_up_share_capital_cents"]),
                str(args.get("other_statutory_undistributable_reserves_cents", 0)),
                str(args["net_assets_cents"]),
                str(args.get("proposed_dividend_cents", 0)),
                str(args.get("member_consolidation_requests_at_3m_before_fye", 0)),
                str(args.get("non_exempt_accounting_transactions_count", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap622_consolidation_distributable.json").read_text(encoding="utf-8")
    )
    for vec in suite["vectors"]:
        ln_v = _assert_cap622_acc(vec["input"])
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # Listed vs unlisted s.297/s.298 haircut, signed negative net assets, solvency & s.447 dormancy sweep
    for listed in (False, True):
        for solvency in (False, True):
            for net_ast in (-200_000_000, 500_000_000, 1_400_000_000, 2_500_000_000):
                for prop_div in (0, 400_000_000, 400_000_001, 800_000_000):
                    _assert_cap622_acc(
                        {
                            "financial_year_end_date": "2026-12-31",
                            "is_listed_company": listed,
                            "accumulated_realized_profits_cents": 1_000_000_000,
                            "accumulated_realized_losses_cents": 200_000_000,
                            "accumulated_unrealized_profits_cents": 100_000_000,
                            "accumulated_unrealized_losses_cents": 500_000_000,
                            "called_up_share_capital_cents": 1_000_000_000,
                            "other_statutory_undistributable_reserves_cents": 0,
                            "net_assets_cents": net_ast,
                            "proposed_dividend_cents": prop_div,
                            "post_distribution_solvency_confirmed": solvency,
                            "dormant_special_resolution_delivered_to_cr": True,
                            "non_exempt_accounting_transactions_count": 0,
                            "is_s5_7_excluded_institution": False,
                            "is_private_company_limited_by_shares": not listed,
                        }
                    )

    # s.379(3)(a)/(b)/(c) 2019-01-31 vs 2019-02-01 cutoff & single-objection veto sweep
    for fye_dt in ("2014-03-03", "2019-01-31", "2019-02-01", "2026-03-31"):
        for wholly in (False, True):
            for notice_6m, req_3m, unan in (
                (False, 0, False),
                (True, 0, False),
                (True, 1, False),
                (False, 1, True),
            ):
                _assert_cap622_acc(
                    {
                        "financial_year_end_date": fye_dt,
                        "is_listed_company": False,
                        "accumulated_realized_profits_cents": 100_000_000,
                        "accumulated_realized_losses_cents": 0,
                        "called_up_share_capital_cents": 10_000_000,
                        "net_assets_cents": 110_000_000,
                        "has_subsidiaries": True,
                        "parent_is_body_corporate": True,
                        "is_wholly_owned_subsidiary": wholly,
                        "written_notice_at_least_6m_before_fye": notice_6m,
                        "member_consolidation_requests_at_3m_before_fye": req_3m,
                        "all_members_agreed_in_writing_on_or_before_fye": unan,
                    }
                )


def test_cap112_beps_hkmtt_2025_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import cap112_beps_hkmtt_2025

    def _assert_hkmtt(args: dict[str, Any]) -> dict[str, Any]:
        py = cap112_beps_hkmtt_2025.handle_hk_hkmtt_pillar2_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        rev4_csv = ",".join(str(x) for x in args["preceding_4yr_consolidated_revenues_eur_cents"])
        flags = (1 if args.get("is_transition_year", False) else 0) | (
            2 if args.get("cbcr_safe_harbour_elected", False) else 0
        )
        c_rev = args.get("cbcr_revenue_eur_cents")
        c_pbt_eur = args.get("cbcr_profit_before_tax_eur_cents")
        c_pbt_hkd = args.get("cbcr_profit_before_tax_hkd_cents")
        c_tax_hkd = args.get("cbcr_simplified_covered_taxes_hkd_cents")
        ln = invoke_lean(
            [
                "hkmtt-pillar2",
                args["fiscal_year_start_date"],
                rev4_csv,
                str(flags),
                "none" if c_rev is None else str(c_rev),
                "none" if c_pbt_eur is None else str(c_pbt_eur),
                "none" if c_pbt_hkd is None else str(c_pbt_hkd),
                "none" if c_tax_hkd is None else str(c_tax_hkd),
                str(args["net_globe_income_hkd_cents"]),
                str(args["adjusted_covered_taxes_hkd_cents"]),
                str(args.get("eligible_payroll_hkd_cents", 0)),
                str(args.get("eligible_tangible_assets_hkd_cents", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap112_beps_hkmtt_2025.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        if vec["input"].get("is_multinational_group") is False:
            # HkmttInput assumes an MNE. Check the Python-only receipt makes no Lean claim.
            receipt = cap112_beps_hkmtt_2025.handle_hk_hkmtt_pillar2_eval(vec["input"])
            assert receipt["verification_tier"] == "tier2_boundary_swept"
            assert receipt["lean_theorems"] == []
        else:
            receipt = _assert_hkmtt(vec["input"])
        for ek, ev in vec["expect"].items():
            assert receipt[ek] == ev, (vec["id"], ek)

    # Pre-2025 vs 2025..2034 SBIE transitional ladder & non-exact ceiling cent rounding
    in_scope_revs = [80_000_000_000, 75_000_000_000, 74_999_999_999, 60_000_000_000]
    for yr in range(2024, 2035):
        for trans in (False, True):
            _assert_hkmtt(
                {
                    "fiscal_year_start_date": f"{yr}-01-01",
                    "preceding_4yr_consolidated_revenues_eur_cents": in_scope_revs,
                    "is_transition_year": trans,
                    "cbcr_safe_harbour_elected": False,
                    "net_globe_income_hkd_cents": 1_000_000_007,
                    "adjusted_covered_taxes_hkd_cents": 100_000_003,
                    "eligible_payroll_hkd_cents": 200_000_011,
                    "eligible_tangible_assets_hkd_cents": 300_000_013,
                }
            )

    # CbCR Safe Harbour 2025 (16%) vs 2026 (17%) step-up on HK 16.5% tax rate + De Minimis + Routine Profits
    for yr in (2025, 2026):
        for cbcr_rev, cbcr_pbt_eur, cbcr_pbt_hkd, cbcr_tax in (
            (999_999_999, 99_999_999, 800_000_000, 50_000_000),  # de_minimis
            (2_000_000_000, 500_000_000, 4_000_000_000, 660_000_000),  # 16.5% ETR
            (2_000_000_000, -10_000_000, -80_000_000, 0),  # negative PBT -> routine_profits
            (2_000_000_000, 500_000_000, 4_000_000_000, 400_000_000),  # fails ETR, tests routine_profits vs full GloBE
        ):
            _assert_hkmtt(
                {
                    "fiscal_year_start_date": f"{yr}-04-01",
                    "preceding_4yr_consolidated_revenues_eur_cents": in_scope_revs,
                    "cbcr_safe_harbour_elected": True,
                    "cbcr_revenue_eur_cents": cbcr_rev,
                    "cbcr_profit_before_tax_eur_cents": cbcr_pbt_eur,
                    "cbcr_profit_before_tax_hkd_cents": cbcr_pbt_hkd,
                    "cbcr_simplified_covered_taxes_hkd_cents": cbcr_tax,
                    "net_globe_income_hkd_cents": 4_000_000_000,
                    "adjusted_covered_taxes_hkd_cents": 400_000_000,
                    "eligible_payroll_hkd_cents": 1_000_000_000,
                    "eligible_tangible_assets_hkd_cents": 1_000_000_000,
                }
            )


def test_cap380_pwif_exgratia_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import cap380_pwif_exgratia

    def _assert_pwif(args: dict[str, Any]) -> dict[str, Any]:
        py = cap380_pwif_exgratia.handle_hk_pwif_insolvency_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        term_arg = args.get("termination_date")
        ln = invoke_lean(
            [
                "pwif",
                args["last_day_of_service"],
                "none" if term_arg is None else term_arg,
                args["application_date"],
                str(args["one_month_wages_cents"]),
                str(args.get("arrears_within_4m_prior_last_day_cents", 0)),
                str(args.get("arrears_older_than_4m_cents", 0)),
                str(args.get("wilon_owed_cents", 0)),
                args.get("termination_entitlement_type", "none"),
                str(args.get("termination_entitlement_owed_cents", 0)),
                str(args.get("eligible_untaken_annual_leave_cents", 0)),
                str(args.get("untaken_statutory_holidays_within_4m_cents", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "cap380_pwif_exgratia.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        ln_v = _assert_pwif(vec["input"])
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # 3 schedule regimes across odd-cent severance excess & entitlement types
    for term_dt, app_dt in (
        ("2022-06-16", "2022-12-16"),
        ("2022-06-17", "2022-12-17"),
        ("2025-03-20", "2025-09-20"),
        ("2025-03-21", "2025-09-21"),
    ):
        for ent_type in ("severance_payment", "long_service_payment", "none"):
            owed_grid = (0,) if ent_type == "none" else (0, 5_000_001, 10_000_001, 20_000_001, 39_000_000, 45_000_000)
            for sp_owed in owed_grid:
                _assert_pwif(
                    {
                        "last_day_of_service": term_dt,
                        "termination_date": term_dt,
                        "application_date": app_dt,
                        "one_month_wages_cents": 3_000_000,
                        "arrears_within_4m_prior_last_day_cents": 9_500_000,
                        "arrears_older_than_4m_cents": 2_000_000,
                        "wilon_owed_cents": 4_800_000,
                        "termination_entitlement_type": ent_type,
                        "termination_entitlement_owed_cents": sp_owed,
                        "eligible_untaken_annual_leave_cents": 1_800_000,
                        "untaken_statutory_holidays_within_4m_cents": 1_200_000,
                    }
                )

    # Split 6-month leap/non-leap month-end clamping (Aug 31 -> Feb 28 / Feb 29, split last_day vs termination_date)
    for last_iso, term_iso, app_dates in (
        ("2025-08-31", "2025-09-15", ("2026-02-28", "2026-03-01", "2026-03-15", "2026-03-16")),
        ("2027-08-31", "2027-09-10", ("2028-02-29", "2028-03-01", "2028-03-10", "2028-03-11")),
    ):
        for app_iso in app_dates:
            _assert_pwif(
                {
                    "last_day_of_service": last_iso,
                    "termination_date": term_iso,
                    "application_date": app_iso,
                    "one_month_wages_cents": 5_000_000,
                    "arrears_within_4m_prior_last_day_cents": 4_000_000,
                    "wilon_owed_cents": 4_500_000,
                    "termination_entitlement_type": "severance_payment",
                    "termination_entitlement_owed_cents": 25_000_001,
                    "eligible_untaken_annual_leave_cents": 1_500_000,
                    "untaken_statutory_holidays_within_4m_cents": 1_500_000,
                }
            )


def test_hkma_mortgage_ltv_dsr_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import hkma_mortgage_ltv_dsr

    def _assert_ltv(args: dict[str, Any]) -> dict[str, Any]:
        py = hkma_mortgage_ltv_dsr.handle_hk_mortgage_ltv_dsr_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        flags = (
            (1 if args["is_self_occupied"] else 0)
            | (2 if args.get("is_mip_requested", False) else 0)
            | (4 if args.get("is_first_time_hk_owner", False) else 0)
            | (8 if args.get("has_regular_salaried_income", False) else 0)
        )
        ln = invoke_lean(
            [
                "mortgage-ltv",
                args["application_date"],
                args["property_type"],
                args.get("assessment_basis", "income_dsr"),
                str(flags),
                str(args["property_value_cents"]),
                str(args["requested_loan_cents"]),
                str(args.get("requested_tenor_months", 360)),
                str(args.get("existing_or_guaranteed_mortgages_count", 0)),
                str(args.get("gross_monthly_income_cents", 0)),
                str(args.get("new_mortgage_monthly_payment_cents", 0)),
                str(args.get("other_monthly_debt_service_cents", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "hkma_mortgage_ltv_dsr.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        ln_v = _assert_ltv(vec["input"])
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # Pre-uniform (2024-10-15) vs uniform (2024-10-16) across property types, assessment bases, & multi-mortgage haircuts
    for app_dt in ("2024-02-28", "2024-10-15", "2024-10-16", "2026-06-01"):
        for ptype in hkma_mortgage_ltv_dsr.PROPERTY_TYPES:
            for basis in ("income_dsr", "net_worth"):
                for self_occ, exist_cnt in ((True, 0), (True, 1), (False, 0), (False, 2)):
                    _assert_ltv(
                        {
                            "application_date": app_dt,
                            "property_type": ptype,
                            "property_value_cents": 3_200_000_007,
                            "requested_loan_cents": 2_100_000_000,
                            "requested_tenor_months": 180 if ptype == "standalone_car_park" else 360,
                            "is_self_occupied": self_occ,
                            "assessment_basis": basis,
                            "existing_or_guaranteed_mortgages_count": exist_cnt,
                            "gross_monthly_income_cents": 20_000_003 if basis == "income_dsr" else 0,
                            "new_mortgage_monthly_payment_cents": 8_000_001,
                            "other_monthly_debt_service_cents": 2_000_001,
                        }
                    )

    # HKMC MIP 90% / HK$9M notch / 80% / HK$12M notch valuation cliffs & DSR +/- 1 cent
    for val in (
        1_000_000_000,
        1_000_000_001,
        1_125_000_000,
        1_125_000_001,
        1_500_000_000,
        1_500_000_001,
        1_714_285_714,
        1_714_285_715,
        1_715_000_000,
        1_715_000_001,
    ):
        for first_time, salaried in ((True, True), (True, False), (False, True)):
            for pmt in (5_000_000, 5_000_001):
                _assert_ltv(
                    {
                        "application_date": "2026-08-01",
                        "property_type": "residential_completed",
                        "property_value_cents": val,
                        "requested_loan_cents": 900_000_000,
                        "requested_tenor_months": 360,
                        "is_self_occupied": True,
                        "assessment_basis": "income_dsr",
                        "existing_or_guaranteed_mortgages_count": 0,
                        "is_mip_requested": True,
                        "is_first_time_hk_owner": first_time,
                        "has_regular_salaried_income": salaried,
                        "gross_monthly_income_cents": 10_000_000,
                        "new_mortgage_monthly_payment_cents": pmt,
                    }
                )


def test_new_cies_2026_python_vs_lean_parity() -> None:
    from hk_rules_mcp.rules import new_cies_2026

    def _assert_cies(args: dict[str, Any]) -> dict[str, Any]:
        py = new_cies_2026.handle_hk_new_cies_eval(args)
        py_clean = {k: v for k, v in py.items() if k != "fact_provenance"}
        ln = invoke_lean(
            [
                "new-cies",
                args["application_date"],
                args.get("holding_mode", "personal"),
                "1" if args.get("fihv_wholly_owned_by_applicant", True) else "0",
                str(args["own_net_assets_cents"]),
                str(args.get("family_joint_personal_share_net_assets_cents", 0)),
                str(args["net_assets_holding_months"]),
                str(args["permissible_financial_assets_excl_cies_portfolio_cents"]),
                str(args["cies_portfolio_cents"]),
                str(args.get("residential_property_price_cents", 0)),
                str(args.get("residential_mortgage_debt_cents", 0)),
                str(args.get("non_residential_net_equity_cents", 0)),
                str(args.get("fihv_incorporation_months", 0)),
                str(args.get("fihv_hk_full_time_employees", 0)),
                str(args.get("fihv_annual_hk_opex_cents", 0)),
            ]
        )
        assert py_clean == ln, args
        assert ln["verification_tier"] == "tier3_lean4_proved"
        return ln

    suite = json.loads((REPO_ROOT / "vectors" / "suites" / "new_cies_2026.json").read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        ln_v = _assert_cies(vec["input"])
        for ek, ev in vec["expect"].items():
            assert ln_v[ek] == ev, (vec["id"], ek)

    # All 5 effective-date regimes across residential price floors (excluded / HK$50M / HK$30M) & RE sub-caps
    regime_dates = (
        "2024-03-01",
        "2024-10-15",
        "2024-10-16",
        "2025-02-28",
        "2025-03-01",
        "2025-09-16",
        "2025-09-17",
        "2026-02-28",
        "2026-03-01",
    )
    for app_dt in regime_dates:
        for res_price in (0, 2_999_999_999, 3_000_000_000, 4_999_999_999, 5_000_000_000):
            for cies_port in (299_999_999, 300_000_000):
                _assert_cies(
                    {
                        "application_date": app_dt,
                        "own_net_assets_cents": 2_500_000_000,
                        "family_joint_personal_share_net_assets_cents": 500_000_000,
                        "net_assets_holding_months": 6 if app_dt >= "2025-03-01" else 23,
                        "permissible_financial_assets_excl_cies_portfolio_cents": 1_500_000_000,
                        "cies_portfolio_cents": cies_port,
                        "residential_property_price_cents": res_price,
                        "residential_mortgage_debt_cents": 1_800_000_000,
                        "non_residential_net_equity_cents": 800_000_000,
                    }
                )

    # FIHV failure-reason precedence ladder across pre-2025-03-01, 2025-03-01..2026-02-28 (6m age), and >=2026-03-01 (0m age)
    for app_dt in ("2025-02-28", "2025-06-01", "2026-03-01"):
        for wholly, age_m, ftes, opex in (
            (False, 0, 0, 0),
            (True, 5, 0, 0),
            (True, 6, 1, 0),
            (True, 0, 2, 199_999_999),
            (True, 0, 2, 200_000_000),
            (True, 6, 2, 200_000_000),
        ):
            _assert_cies(
                {
                    "application_date": app_dt,
                    "holding_mode": "fihv_holding_company",
                    "fihv_wholly_owned_by_applicant": wholly,
                    "own_net_assets_cents": 3_000_000_000,
                    "net_assets_holding_months": 24,
                    "permissible_financial_assets_excl_cies_portfolio_cents": 2_700_000_000,
                    "cies_portfolio_cents": 300_000_000,
                    "fihv_incorporation_months": age_m,
                    "fihv_hk_full_time_employees": ftes,
                    "fihv_annual_hk_opex_cents": opex,
                }
            )


def test_batch_protocol_and_direct_cli_smoke(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exercise the persistent `hk-rules batch` protocol directly and verify standalone CLI launch."""
    from tests._lean_batch import ORIG_SUBPROCESS_RUN

    binary = resolve_binary()

    direct = ORIG_SUBPROCESS_RUN(
        [str(binary), "version"],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert json.loads(direct.stdout)["lean"] == "4.36.0"

    nonce = "testbatchnonce0123456789abcdef"
    requests = [
        ["version"],
        ["stamp", "residential", "400000000", "2026-06-15", "0"],
        ["stamp", "residential", "400000000", "2024-06-01", "0"],
        [],
        ["batch"],
        "not-a-json-array",
        ["stamp", "residential", "bad\nquote\"中", "2026-06-15", "0"],
        ["stamp", "residential", "bad\U0001f600ok", "2026-06-15", "0"],
        '["stamp","residential","\\ud83d","2026-06-15","0"]',
        '["stamp","residential","\\ud83d\\u0041","2026-06-15","0"]',
        '["stamp","residential","\\ude00","2026-06-15","0"]',
        ["version"],
    ]
    lines = [r if isinstance(r, str) else json.dumps(r, ensure_ascii=True) for r in requests]
    proc = ORIG_SUBPROCESS_RUN(
        [str(binary), "batch", nonce],
        input="\n".join(lines) + "\n",
        check=True,
        text=True,
        encoding="utf-8",
        capture_output=True,
        timeout=15,
    )

    out_frames: list[tuple[int, str]] = []
    buf: list[str] = []
    prefix = f"{nonce}:OUT:"
    for ln in proc.stdout.splitlines():
        if ln.startswith(prefix):
            out_frames.append((int(ln[len(prefix) :]), "\n".join(buf)))
            buf = []
        else:
            buf.append(ln)
    assert buf == []
    assert len(out_frames) == len(requests)

    err_frames = [ln for ln in proc.stderr.splitlines() if ln == f"{nonce}:ERR"]
    assert len(err_frames) == len(requests)

    assert out_frames[0][0] == 0 and json.loads(out_frames[0][1])["lean"] == "4.36.0"
    assert out_frames[1][0] == 0 and json.loads(out_frames[1][1])["duty_cents"] == 10_000
    assert out_frames[2][0] == 1 and json.loads(out_frames[2][1])["ok"] is False
    assert out_frames[3][0] == 1
    assert out_frames[4][0] == 1 and "Nested batch" in json.loads(out_frames[4][1])["error"]
    assert out_frames[5][0] == 1 and json.loads(out_frames[5][1])["ok"] is False
    assert out_frames[6][0] == 1
    bad_err = json.loads(out_frames[6][1])["error"]
    assert "\n" in bad_err and '"' in bad_err and "中" in bad_err
    assert out_frames[7][0] == 1 and "bad\U0001f600ok" in json.loads(out_frames[7][1])["error"]
    assert out_frames[8][0] == 1 and "Unpaired high surrogate" in json.loads(out_frames[8][1])["error"]
    assert out_frames[9][0] == 1 and "Invalid low surrogate" in json.loads(out_frames[9][1])["error"]
    assert out_frames[10][0] == 1 and "Unpaired low surrogate" in json.loads(out_frames[10][1])["error"]
    assert out_frames[11][0] == 0 and json.loads(out_frames[11][1])["lean"] == "4.36.0"

    # Verify the patched subprocess.run actually reuses one persistent worker PID and bypasses lone surrogates.
    from tests._lean_batch import _get_worker, _is_batch_eligible, run_lean_or_passthrough

    assert subprocess.run is run_lean_or_passthrough
    monkeypatch.delenv("HK_RULES_NO_BATCH", raising=False)
    assert _is_batch_eligible([str(binary), "stamp", "residential", "\ud800", "2026-06-15", "0"], {"text": True, "capture_output": True}) is None
    assert _is_batch_eligible([str(binary), "stamp", "residential", "\U0001f600", "2026-06-15", "0"], {"text": True, "capture_output": True}) is not None
    r1 = subprocess.run([str(binary), "version"], check=True, text=True, capture_output=True, timeout=10)
    worker = _get_worker(binary)
    assert worker._proc is not None
    pid1 = worker._proc.pid
    r2 = subprocess.run([str(binary), "version"], check=True, text=True, capture_output=True, timeout=10)
    assert worker._proc is not None and worker._proc.pid == pid1
    assert json.loads(r1.stdout)["lean"] == json.loads(r2.stdout)["lean"] == "4.36.0"
    monkeypatch.setenv("HK_RULES_NO_BATCH", "1")
    assert _is_batch_eligible([str(binary), "version"], {"text": True, "capture_output": True}) is None
