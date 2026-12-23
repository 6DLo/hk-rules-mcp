"""Issue #168: Static + runtime Lean CLI subcommand coverage meta-test and adversarial fuzz gate.

Enforces:
1. Every subcommand registered in `HKRules/Main.lean` (`coreCommands`) AND every auto-discovered
   drop-in `def cliCommands` module under `HKRules/Rules/**/*.lean` is globally unique and exercised
   by `tests/test_lean_parity.py` or `tests/suites/*lean_parity*.py`.
2. Zero Lean CLI paths emit `{"ok": false, ...}` with exit code `0` (including `evalStampCli`
   pre-`2025-02-26` refusals).
3. Utility subcommands (`version`, unknown command, wrong arity) behave deterministically.
4. Deterministic adversarial boundary fuzzing across CLI and `execute_tool` around `0`, `1`,
   `threshold ± 1`, negative values, malformed inputs / RFC 8259 control characters, and
   `MAX_INT_BOUND` (`10**15` and `10**16` ± 1).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import lean_audit  # noqa: E402
from hk_rules_mcp import engine  # noqa: E402
from hk_rules_mcp.mcp_server import MAX_INT_BOUND, RATE_LIMITER, execute_tool  # noqa: E402


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    cand_name = "hk-rules.exe" if sys.platform == "win32" else "hk-rules"
    cand = REPO_ROOT / ".lake" / "build" / "bin" / cand_name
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
    RATE_LIMITER.configure(limit_rpm=None)
    return binary


def _run_raw(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run([str(binary), *args], check=False, text=True, capture_output=True, timeout=10)


def _parity_test_files() -> list[Path]:
    files = [REPO_ROOT / "tests" / "test_lean_parity.py"]
    files.extend(sorted((REPO_ROOT / "tests" / "suites").glob("*lean_parity*.py")))
    return [p for p in files if p.is_file()]


# --- 1. Static coverage & exit-code hygiene meta-tests (always run, even in --fast) ----------------


def test_every_registered_lean_cli_command_is_covered_by_parity_tests() -> None:
    core_cmds = lean_audit.extract_core_commands()
    assert core_cmds, "Failed to extract coreCommands from HKRules/Main.lean"
    plugins = lean_audit.discover_cli_plugins()
    plugin_cmds = [cmd for _mod, _sym, cmds in plugins for cmd in cmds]
    all_cmds = [*core_cmds, *plugin_cmds]

    assert len(all_cmds) == len(set(all_cmds)), f"Duplicate CLI commands detected: {all_cmds}"

    corpus = "\n".join(p.read_text(encoding="utf-8") for p in _parity_test_files())
    missing: list[str] = []
    for cmd in all_cmds:
        if not re.search(r"""["']""" + re.escape(cmd) + r"""["']""", corpus):
            missing.append(cmd)
    assert not missing, (
        "Registered Lean CLI subcommands lack parity coverage in tests/test_lean_parity.py "
        f"or tests/suites/*lean_parity*.py: {missing}"
    )


def test_no_lean_cli_returns_ok_with_json_ok_false() -> None:
    targets = [REPO_ROOT / "HKRules" / "Main.lean", *sorted((REPO_ROOT / "HKRules" / "Rules").rglob("*.lean"))]
    bad: list[str] = []
    for path in targets:
        text = lean_audit.strip_comments_preserve_strings(path.read_text(encoding="utf-8"))
        if re.search(r"\.ok\s*\([^)]*stampPre2025Refusal(?:Msg)?\b", text):
            bad.append(str(path.relative_to(REPO_ROOT)))
        for m in re.finditer(r'\.ok\s*\(\s*jObj\s*\[[^\]]*"ok",\s*jBool\s+false', text):
            line_no = text.count("\n", 0, m.start()) + 1
            bad.append(f"{path.relative_to(REPO_ROOT)}:{line_no}")
    assert not bad, f"Lean CLI validation refusal returned `.ok` (exit code 0): {bad}"


# --- 2. Runtime CLI utility & exit-code unification checks -----------------------------------------


def test_version_and_invalid_dispatch_runtime_semantics(lean_bin: Path) -> None:
    ver = _run_raw(lean_bin, ["version"])
    assert ver.returncode == 0, ver.stderr
    ver_json = json.loads(ver.stdout)
    assert ver_json == {"name": "hk-rules-mcp", "version": "0.1.0", "lean": "4.36.0"}

    # Wrong arity & unknown command & empty args must fail with exit code 1.
    for bad_args in ([], ["nonexistent-subcmd"], ["version", "extra"], ["sample-grid", "extra"], ["stamp", "only-one"]):
        proc = _run_raw(lean_bin, bad_args)
        assert proc.returncode == 1, f"Expected rc=1 for {bad_args!r}, got {proc.returncode}"
        assert proc.stderr.strip(), f"Expected usage message on stderr for {bad_args!r}"


@pytest.mark.parametrize("kind", ("residential", "non_residential", "stock", "lease"))
@pytest.mark.parametrize("date", ("1999-12-31", "2024-12-31", "2025-02-25"))
def test_stamp_pre_2025_refusal_exits_nonzero_with_ok_false(lean_bin: Path, kind: str, date: str) -> None:
    proc = _run_raw(lean_bin, ["stamp", kind, "350000000", date, "2"])
    assert proc.returncode == 1, f"Expected exit code 1 for {kind}@{date}, got {proc.returncode}: {proc.stdout}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False
    assert "on or after 2025-02-26" in body["error"]
    with pytest.raises(ValueError, match="on or after 2025-02-26"):
        execute_tool(
            "hk_stamp_duty_eval",
            {"instrument_type": kind, "consideration_cents": 350_000_000, "execution_date": date, "secondary_cents_or_band": 2},
        )


def test_stamp_scale1_part2_historical_date_still_exits_zero(lean_bin: Path) -> None:
    proc = _run_raw(lean_bin, ["stamp", "scale1_part2", "200000000", "2019-06-01", "0"])
    assert proc.returncode == 0, proc.stdout
    body = json.loads(proc.stdout)
    assert body["ok"] is True
    py = execute_tool(
        "hk_stamp_duty_eval",
        {"instrument_type": "scale1_part2", "consideration_cents": 200_000_000, "execution_date": "2019-06-01"},
    )
    assert body["duty_cents"] == py["duty_cents"]


# --- 3. Deterministic adversarial boundary fuzzing (0, 1, threshold ± 1, negatives, malformed, 10^15/10^16) ---


def test_adversarial_zero_one_and_threshold_pm1_parity(lean_bin: Path) -> None:
    # Cap. 117 residential around HK$4M / HK$4,323,780 / HK$10,957,447
    for c in (0, 1, 399_999_999, 400_000_000, 400_000_001, 432_377_999, 432_378_000, 432_378_001, 1_095_744_699, 1_095_744_700, 1_095_744_701):
        py = execute_tool("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": c, "execution_date": "2026-03-01"})
        ln_p = _run_raw(lean_bin, ["stamp", "residential", str(c), "2026-03-01", "0"])
        assert ln_p.returncode == 0, (c, ln_p.stdout)
        assert py["duty_cents"] == json.loads(ln_p.stdout)["duty_cents"], c

    # Cap. 112 two-tier corporate profits around HK$2M
    for p in (0, 1, 199_999_999, 200_000_000, 200_000_001):
        py = execute_tool("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": p, "two_tier_elected": True, "year_of_assessment": "2026/27"})
        ln_p = _run_raw(lean_bin, ["tax", "profits", str(p), "0", "0", "0", "1", "2026/27"])
        assert ln_p.returncode == 0
        assert py["tax_payable_cents"] == json.loads(ln_p.stdout)["tax_payable_cents"], p

    # Cap. 485 MPF around HK$7,100 and HK$30,000
    for inc in (0, 1, 709_999, 710_000, 710_001, 2_999_999, 3_000_000, 3_000_001):
        py = execute_tool("hk_mpf_eval", {"monthly_relevant_income_cents": inc, "contribution_period_start_date": "2026-03-01"})
        ln_p = _run_raw(lean_bin, ["mpf", str(inc), "2026-03-01", "none"])
        assert ln_p.returncode == 0
        ln = json.loads(ln_p.stdout)
        assert py["employee_mandatory_contribution_cents"] == ln["employee_mandatory_contribution_cents"], inc
        assert py["employer_mandatory_contribution_cents"] == ln["employer_mandatory_contribution_cents"], inc

    # Cap. 581 DPS around HK$500k (pre-2024-10-01) and HK$800k (post-2024-10-01)
    for dt_iso, thr in (("2024-09-30", 50_000_000), ("2024-10-01", 80_000_000)):
        for bal in (0, 1, thr - 1, thr, thr + 1):
            py = execute_tool(
                "hk_deposit_protection_eval",
                {"accounts": [{"balance_cents": bal, "account_kind": "savings"}], "evaluation_date": dt_iso, "is_scheme_member_bank": True},
            )
            ln_p = _run_raw(lean_bin, ["dps", "1", dt_iso, f"{bal}:savings:0:1"])
            assert ln_p.returncode == 0
            assert py["protected_payout_cents"] == json.loads(ln_p.stdout)["protected_payout_cents"], (dt_iso, bal)

    # Cap. 338 Small Claims Tribunal around HK$75,000
    for claim in (1, 7_499_999, 7_500_000, 7_500_001):
        py = execute_tool("hk_small_claims_eval", {"claim_amount_cents": claim, "cause_of_action": "debt"})
        ln_p = _run_raw(lean_bin, ["sct", str(claim), "debt", "0", "0"])
        assert ln_p.returncode == 0
        ln = json.loads(ln_p.stdout)
        assert py["within_jurisdiction"] == ln["within_jurisdiction"], claim
        assert py["filing_fee_cents"] == ln["filing_fee_cents"], claim

    # Cap. 615 AMLO around HK$120,000 occasional threshold
    for amt in (0, 1, 11_999_999, 12_000_000, 12_000_001):
        py = execute_tool(
            "hk_cap615_amlo_eval",
            {"assessment_date": "2026-06-01", "transaction_kind": "standard_occasional", "transaction_amount_cents": amt},
        )
        ln_p = _run_raw(
            lean_bin,
            ["cap615-amlo", "2026-06-01", "hkma_ai", "individual", "none", "0", "0", "0", "none", "none", "in_person", "standard_occasional", str(amt), "1", "none", "0"],
        )
        assert ln_p.returncode == 0, (amt, ln_p.stdout)
        assert py["full_cdd_triggered"] == json.loads(ln_p.stdout)["full_cdd_triggered"], amt

    # Cap. 619 Competition around HK$200M turnover exclusion
    for turn in (0, 1, 19_999_999_999, 20_000_000_000, 20_000_000_001):
        py = execute_tool(
            "hk_cap619_competition_eval",
            {"conduct_date": "2026-06-01", "undertaking_global_turnovers_cents": [turn]},
        )
        ln_p = _run_raw(lean_bin, ["cap619-competition", "2026-06-01", "both", "none", str(turn), "none"])
        assert ln_p.returncode == 0, (turn, ln_p.stdout)
        assert py["fcr_excluded_by_sch1_s5"] == json.loads(ln_p.stdout)["fcr_excluded_by_sch1_s5"], turn


def test_adversarial_negative_and_malformed_inputs_fail_closed_symmetrically(lean_bin: Path) -> None:
    # Negative values must fail closed in BOTH Python and Lean.
    negative_pairs: list[tuple[str, dict[str, Any], list[str]]] = [
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": -1, "execution_date": "2026-03-01"}, ["stamp", "residential", "-1", "2026-03-01", "0"]),
        ("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": -100, "year_of_assessment": "2026/27"}, ["tax", "profits", "-100", "0", "0", "0", "1", "2026/27"]),
        ("hk_mpf_eval", {"monthly_relevant_income_cents": -1, "contribution_period_start_date": "2026-03-01"}, ["mpf", "-1", "2026-03-01", "none"]),
        ("hk_small_claims_eval", {"claim_amount_cents": -1, "cause_of_action": "debt"}, ["sct", "-1", "debt", "0", "0"]),
        ("hk_deposit_protection_eval", {"accounts": [{"balance_cents": -1, "account_kind": "savings"}], "evaluation_date": "2026-03-01"}, ["dps", "1", "2026-03-01", "-1:savings:0:1"]),
        ("hk_cap615_amlo_eval", {"assessment_date": "2026-06-01", "transaction_kind": "standard_occasional", "transaction_amount_cents": -1}, ["cap615-amlo", "2026-06-01", "hkma_ai", "individual", "none", "0", "0", "0", "none", "none", "in_person", "standard_occasional", "-1", "1", "none", "0"]),
        ("hk_cap619_competition_eval", {"conduct_date": "2026-06-01", "undertaking_global_turnovers_cents": [-1]}, ["cap619-competition", "2026-06-01", "both", "none", "-1", "none"]),
    ]
    for tool_name, py_args, cli_args in negative_pairs:
        with pytest.raises(ValueError):
            execute_tool(tool_name, py_args)
        proc = _run_raw(lean_bin, cli_args)
        assert proc.returncode == 1, f"Lean accepted negative input {cli_args!r}: {proc.stdout}"
        body = json.loads(proc.stdout)
        assert body["ok"] is False

    # Malformed types / JSON / control chars / whitespace in Python execute_tool
    for bad_py in (
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": True, "execution_date": "2026-03-01"}),
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 1.5, "execution_date": "2026-03-01"}),
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": "100", "execution_date": "2026-03-01"}),
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 100, "execution_date": "2026-02-30"}),
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 100, "execution_date": "2026-3-1"}),
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": 100, "execution_date": "2026/03/01"}),
        ("hk_tax_eval", "not-a-dict"),
    ):
        with pytest.raises(ValueError):
            execute_tool(bad_py[0], bad_py[1])  # type: ignore[arg-type]

    # Symmetrical ASCII whitespace trimming between Python `parse_ymd_key` and Lean `EffectiveDate.parseISO`
    ws_py = execute_tool(
        "hk_stamp_duty_eval",
        {"instrument_type": "residential", "consideration_cents": 400_000_000, "execution_date": " 2026-03-01 "},
    )
    ws_ln_proc = _run_raw(lean_bin, ["stamp", "residential", "400000000", " 2026-03-01 ", "0"])
    assert ws_ln_proc.returncode == 0
    assert ws_py["duty_cents"] == json.loads(ws_ln_proc.stdout)["duty_cents"]
    assert ws_py["effective_date_used"] == json.loads(ws_ln_proc.stdout)["effective_date_used"] == "2026-03-01"

    # Malformed tokens / RFC 8259 control chars in Lean CLI must return exit 1 and valid JSON
    for cli_args in (
        ["stamp", "residential", "1.5", "2026-03-01", "0"],
        ["stamp", "residential", "1e5", "2026-03-01", "0"],
        ["stamp", "residential", "true", "2026-03-01", "0"],
        ["stamp", "bad\x01\x07\x1f", "100", "2026-03-01", "0"],
        ["tax", "salaries", "NaN", "0", "0", "0", "1", "2026/27"],
        ["mpf", "100x", "2026-03-01", "none"],
        ["mpf", "100 200", "2026-03-01", "none"],
        ["cap615-amlo", "2026-02-30", "hkma_ai", "individual", "none", "0", "0", "0", "none", "none", "in_person", "account_relationship", "0", "0", "none", "0"],
        ["cap619-competition", "2026-06-01", "both", "none", "1e9", "none"],
    ):
        proc = _run_raw(lean_bin, cli_args)
        assert proc.returncode == 1, f"Lean accepted malformed {cli_args!r}: {proc.stdout}"
        body = json.loads(proc.stdout)
        assert body["ok"] is False


def test_adversarial_max_int_bound_1e15_and_1e16_parity(lean_bin: Path) -> None:
    b15 = 10**15
    b16 = 10**16
    assert MAX_INT_BOUND == b15

    # 1. Exact acceptance & cent-for-cent parity at MAX_INT_BOUND = 10**15
    for kind in ("residential", "non_residential", "stock", "lease"):
        py = execute_tool("hk_stamp_duty_eval", {"instrument_type": kind, "consideration_cents": b15, "execution_date": "2026-03-01", "secondary_cents_or_band": 2})
        ln_p = _run_raw(lean_bin, ["stamp", kind, str(b15), "2026-03-01", "2"])
        assert ln_p.returncode == 0, (kind, ln_p.stdout)
        assert py["duty_cents"] == json.loads(ln_p.stdout)["duty_cents"], kind

    py_tax = execute_tool("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": b15, "two_tier_elected": True, "year_of_assessment": "2026/27"})
    ln_tax_p = _run_raw(lean_bin, ["tax", "profits", str(b15), "0", "0", "0", "1", "2026/27"])
    assert ln_tax_p.returncode == 0, ln_tax_p.stdout
    ln_tax = json.loads(ln_tax_p.stdout)
    assert py_tax["tax_payable_cents"] == ln_tax["tax_payable_cents"]

    py_mpf = execute_tool("hk_mpf_eval", {"monthly_relevant_income_cents": b15, "contribution_period_start_date": "2026-03-01"})
    ln_mpf_p = _run_raw(lean_bin, ["mpf", str(b15), "2026-03-01", "none"])
    assert ln_mpf_p.returncode == 0, ln_mpf_p.stdout
    ln_mpf = json.loads(ln_mpf_p.stdout)
    assert py_mpf["total_mandatory_contribution_cents"] == ln_mpf["total_mandatory_contribution_cents"] == 300_000

    py_amlo = execute_tool(
        "hk_cap615_amlo_eval",
        {"assessment_date": "2026-06-01", "transaction_kind": "standard_occasional", "transaction_amount_cents": b15},
    )
    ln_amlo_p = _run_raw(lean_bin, ["cap615-amlo", "2026-06-01", "hkma_ai", "individual", "none", "0", "0", "0", "none", "none", "in_person", "standard_occasional", str(b15), "1", "none", "0"])
    assert ln_amlo_p.returncode == 0
    assert py_amlo["full_cdd_triggered"] == json.loads(ln_amlo_p.stdout)["full_cdd_triggered"] is True

    # 2. Above 10**15: Python rejects; bounded Lean plugins reject symmetrically; unbounded Lean keeps exact Nat arithmetic
    for tool_name, py_args in (
        ("hk_stamp_duty_eval", {"instrument_type": "residential", "consideration_cents": b15 + 1, "execution_date": "2026-03-01"}),
        ("hk_tax_eval", {"tax_type": "profits_corp", "gross_or_profits_cents": b15 + 1, "year_of_assessment": "2026/27"}),
        ("hk_mpf_eval", {"monthly_relevant_income_cents": b15 + 1, "contribution_period_start_date": "2026-03-01"}),
        ("hk_cap615_amlo_eval", {"assessment_date": "2026-06-01", "transaction_kind": "standard_occasional", "transaction_amount_cents": b15 + 1}),
    ):
        with pytest.raises(ValueError):
            execute_tool(tool_name, py_args)

    # Symmetrical exit-1 rejection on bounded plugins at bound + 1
    amlo_over = _run_raw(lean_bin, ["cap615-amlo", "2026-06-01", "hkma_ai", "individual", "none", "0", "0", "0", "none", "none", "in_person", "standard_occasional", str(b15 + 1), "1", "none", "0"])
    assert amlo_over.returncode == 1 and json.loads(amlo_over.stdout)["ok"] is False

    # Unbounded Lean core arithmetic at 10**15 + 1 and 10**16 matches pure-Python arbitrary-precision engine
    for huge in (b15 + 1, b16, b16 + 1):
        ln_st_p = _run_raw(lean_bin, ["stamp", "residential", str(huge), "2026-03-01", "0"])
        assert ln_st_p.returncode == 0
        assert json.loads(ln_st_p.stdout)["duty_cents"] == engine.eval_stamp("residential", huge, "2026-03-01", 0)["duty_cents"]

    # 3. Tools explicitly bounded at 10**16 (Cap. 619 competition & RD/Patent Box) accept 10**16 and reject 10**16 + 1
    py_c619 = execute_tool(
        "hk_cap619_competition_eval",
        {"conduct_date": "2026-06-01", "undertaking_global_turnovers_cents": [b16]},
    )
    ln_c619_p = _run_raw(lean_bin, ["cap619-competition", "2026-06-01", "both", "none", str(b16), "none"])
    assert ln_c619_p.returncode == 0
    assert py_c619["fcr_excluded_by_sch1_s5"] == json.loads(ln_c619_p.stdout)["fcr_excluded_by_sch1_s5"] is False

    with pytest.raises(ValueError):
        execute_tool(
            "hk_cap619_competition_eval",
            {"conduct_date": "2026-06-01", "undertaking_global_turnovers_cents": [b16 + 1]},
        )
    ln_c619_over = _run_raw(lean_bin, ["cap619-competition", "2026-06-01", "both", "none", str(b16 + 1), "none"])
    assert ln_c619_over.returncode == 1 and json.loads(ln_c619_over.stdout)["ok"] is False

    with pytest.raises(ValueError):
        execute_tool(
            "hk_rd_patent_box_eval",
            {"year_of_assessment": "2026/27", "eligible_ip_assessable_profits_cents": b16 + 1},
        )
