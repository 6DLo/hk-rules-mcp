"""Differential parity oracle comparing pure-Python `server/engine.py` against compiled Lean 4 `hk-rules`.

- On fast Python-only runs (`--fast` / laptops without Lean installed), skips cleanly unless
  `HK_RULES_REQUIRE_LEAN=1` is set.
- Whenever `.lake/build/bin/hk-rules` is present (and in the Lean CI job), asserts cent-for-cent and
  boolean-for-boolean equivalence of the kernel-level `engine.*` functions exercised below.
- Receipts as returned by `execute_tool` (regime metadata, tiers, warnings, NAR1 band selection, QMAS,
  every lease band, flat-rate Profits Tax, ...) are compared in `tests/suites/test_lean_parity_tool_level.py`;
  published IRD / Labour Department worked examples are checked in `tests/suites/test_statute_oracle.py`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server import engine  # noqa: E402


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
        f"Compiled Lean binary not found at {candidate}. Run `lake build` first."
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
            ln_res = invoke_lean(["stamp", kind, "350000000", date, "2"])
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
    from server.mcp_server import load_holidays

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
    from server.rules.cap310_br import eval_business_reg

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
    from server.rules.cap7_tenancy import eval_sdu_tenancy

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
    from server.rules.cap338_sct import ALL_CAUSES, eval_small_claims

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
    from server.rules.cap485_mpf import eval_mpf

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
