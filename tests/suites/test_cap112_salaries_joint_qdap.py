"""Boundary, YA routing, s.12B(2)(b), HTTP 422, and Python-vs-Lean parity tests for IRD joint QDAP+TVC."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp import engine
from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap112_salaries_joint_qdap import YEARS_OF_ASSESSMENT, eval_salaries_joint_qdap

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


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


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and _is_runnable_binary(Path(override)):
        return Path(override)
    if sys.platform == "win32":
        exe_cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules.exe"
        if _is_runnable_binary(exe_cand):
            return exe_cand
    cand = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if _is_runnable_binary(cand):
        return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {cand}")
    return None


def test_ird_ya_2025_26_vs_2026_27_allowance_routing() -> None:
    # Default year_of_assessment routes to 2026/27 (HK$145k basic / HK$290k married)
    res_default = execute_tool(
        "hk_salaries_joint_qdap_eval",
        {
            "spouse1_gross_income_cents": 30_000_000,
            "spouse2_gross_income_cents": 0,
        },
    )
    res_2026 = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
    )
    res_2025 = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
    )

    assert res_default["year_of_assessment"] == "2026/27"
    assert res_default["basic_allowance_cents"] == 14_500_000
    assert res_default["married_allowance_cents"] == 29_000_000
    assert res_default["joint_total_tax_cents"] == res_2026["joint_total_tax_cents"] == 20_000  # (300k - 290k) * 2%
    # Issue #106: spouse 2 has no income, so spouse 1 claims the married person's allowance under
    # separate taxation too (NCI 10k -> 2%).
    assert res_2026["spouse1_separate_allowance_cents"] == 29_000_000
    assert res_2026["spouse1_separate_tax_cents"] == 20_000
    assert res_2026["joint_assessment_recommended"] is False
    assert res_2026["election_savings_cents"] == 0

    assert res_2025["year_of_assessment"] == "2025/26"
    assert res_2025["basic_allowance_cents"] == 13_200_000
    assert res_2025["married_allowance_cents"] == 26_400_000
    assert res_2025["joint_total_tax_cents"] == 72_000  # (300k - 264k) * 2%
    assert res_2025["spouse1_separate_tax_cents"] == 72_000  # married person's allowance (issue #106)

    # If the non-earning spouse elects personal assessment separately, spouse 1 only gets the basic allowance.
    pa_2026 = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
        spouse_separate_personal_assessment=True,
    )
    assert pa_2026["spouse1_separate_allowance_cents"] == 14_500_000
    assert pa_2026["spouse1_separate_tax_cents"] == 970_000  # NCI 155k: 100k + 300k + 500k + 70k
    pa_2025 = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
        spouse_separate_personal_assessment=True,
    )
    assert pa_2025["spouse1_separate_tax_cents"] == 1_152_000  # NCI 168k: 900k + 18k*14%


def test_ird_s12b_unabsorbed_deductions_aggregation() -> None:
    # Spouse 2 has HK$20,000 gross income and HK$60,000 QDAP -> HK$40,000 unabsorbed deduction
    # Separate assessment floors net2 at 0; s.12B(2)(b) joint assessment offsets spouse 1 income.
    res = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=60_000_000,
        spouse1_mpf_paid_cents=1_800_000,
        spouse1_qdap_cents=6_000_000,
        spouse2_gross_income_cents=2_000_000,
        spouse2_qdap_cents=6_000_000,
    )
    assert res["joint_net_income_cents"] == 48_200_000
    assert res["joint_total_tax_cents"] == 1_488_000
    assert res["separate_total_tax_cents"] == 4_609_000
    assert res["joint_assessment_recommended"] is True
    assert res["election_savings_cents"] == 3_121_000

    # Combined gross <= combined deductions floors joint_net_income_cents cleanly at 0
    zero_res = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=5_000_000,
        spouse1_qdap_cents=6_000_000,
        spouse2_gross_income_cents=3_000_000,
        spouse2_tvc_cents=6_000_000,
    )
    assert zero_res["joint_net_income_cents"] == 0
    assert zero_res["optimal_tax_cents"] == 0


def test_ird_shared_cap_qdap_tvc_and_rest_422() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        for bad in (
            {"spouse1_gross_income_cents": -1, "spouse2_gross_income_cents": 0},
            {"spouse1_gross_income_cents": 100.5, "spouse2_gross_income_cents": 0},
            {"spouse1_gross_income_cents": 100_000, "spouse2_gross_income_cents": 0, "spouse1_qdap_cents": True},
            {"spouse1_gross_income_cents": 100_000, "spouse2_gross_income_cents": 0, "year_of_assessment": "2024/25"},
        ):
            resp = client.post("/v1/eval/hk_salaries_joint_qdap_eval", json=bad)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_ird_shared_cap_and_married_election_python_vs_lean_differential_parity() -> None:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")

    # 1. Single-taxpayer engine.eval_tax("salaries", ..., qdap=q, tvc=t) vs Lean tax-joint (with zero spouse 2).
    #    The trailing "1" (spouse elects personal assessment separately) keeps spouse 1 on the basic allowance;
    #    without it a zero-income spouse now gives spouse 1 the married person's allowance (issue #106).
    for ya, basic_allow in (("2025/26", 13_200_000), ("2026/27", 14_500_000)):
        for qdap in (0, 3_000_000, 5_999_999, 6_000_000, 7_000_000):
            for tvc in (0, 3_000_000, 6_000_001):
                py_single = engine.eval_tax(
                    "salaries", 50_000_000, mpf=2_000_000, allow=basic_allow, qdap=qdap, tvc=tvc,
                    year_of_assessment=ya,
                )
                proc = subprocess.run(
                    [
                        str(binary),
                        "tax-joint",
                        ya,
                        f"50000000:2000000:{qdap}:{tvc}:0:0",
                        "0:0:0:0:0:0",
                        "1",
                    ],
                    check=True,
                    text=True,
                    capture_output=True,
                    timeout=10,
                )
                ln_single = json.loads(proc.stdout)
                assert py_single["year_of_assessment"] == ln_single["year_of_assessment"] == ya
                assert ln_single["basic_allowance_cents"] == basic_allow
                assert py_single["capped_qdap_tvc_cents"] == ln_single["spouse1_capped_qdap_tvc_cents"]
                assert py_single["tax_before_reduction_cents"] == ln_single["spouse1_separate_tax_cents"]
                assert py_single["tax_reduction_cents"] == ln_single["spouse1_tax_reduction_cents"]
                # Spouse 2 has zero income, so the separate payable total is spouse 1's final tax.
                assert py_single["tax_payable_cents"] == ln_single["separate_total_tax_payable_cents"]

    # 2. Married couple separate vs. joint election parity across YA 2025/26 & 2026/27,
    #    s.12B(2)(b) unabsorbed-deduction profiles, dual-earner, and standard-rate >HK$5M caps
    spouse_profiles = [
        (0, 0, 0, 0, 0, 0),
        (2_000_000, 0, 6_000_000, 0, 0, 0),
        (8_000_000, 400_000, 0, 0, 0, 0),
        (45_000_000, 1_800_000, 4_000_000, 3_500_000, 1_000_000, 13_000_000),
        (90_000_000, 3_000_000, 6_000_000, 2_000_000, 0, 0),
        (600_000_000, 1_800_000, 6_000_000, 0, 0, 0),
    ]
    parity_keys = (
        "ok",
        "rule_id",
        "verification_tier",
        "year_of_assessment",
        "basic_allowance_cents",
        "married_allowance_cents",
        "spouse1_capped_qdap_tvc_cents",
        "spouse2_capped_qdap_tvc_cents",
        "spouse1_separate_tax_cents",
        "spouse2_separate_tax_cents",
        "separate_total_tax_cents",
        "joint_net_income_cents",
        "joint_progressive_tax_cents",
        "joint_standard_tax_cents",
        "joint_total_tax_cents",
        "tax_reduction_maximum_per_case_cents",
        "spouse1_tax_reduction_cents",
        "spouse2_tax_reduction_cents",
        "joint_tax_reduction_cents",
        "separate_total_tax_payable_cents",
        "joint_total_tax_payable_cents",
        "tax_reduction_cents",
        "optimal_tax_cents",
        "joint_assessment_recommended",
        "election_savings_cents",
        "lean_theorems",
    )
    for ya in YEARS_OF_ASSESSMENT:
        for s1 in spouse_profiles:
            for s2 in spouse_profiles:
                py_res = eval_salaries_joint_qdap(
                    year_of_assessment=ya,
                    spouse1_gross_income_cents=s1[0],
                    spouse1_mpf_paid_cents=s1[1],
                    spouse1_qdap_cents=s1[2],
                    spouse1_tvc_cents=s1[3],
                    spouse1_other_deductions_cents=s1[4],
                    spouse1_extra_allowances_cents=s1[5],
                    spouse2_gross_income_cents=s2[0],
                    spouse2_mpf_paid_cents=s2[1],
                    spouse2_qdap_cents=s2[2],
                    spouse2_tvc_cents=s2[3],
                    spouse2_other_deductions_cents=s2[4],
                    spouse2_extra_allowances_cents=s2[5],
                )
                proc = subprocess.run(
                    [
                        str(binary),
                        "tax-joint",
                        ya,
                        ":".join(str(x) for x in s1),
                        ":".join(str(x) for x in s2),
                    ],
                    check=True,
                    text=True,
                    capture_output=True,
                    timeout=10,
                )
                ln_res = json.loads(proc.stdout)
                for k in parity_keys:
                    assert py_res[k] == ln_res[k], f"Mismatch on {k} for ({ya}, {s1}, {s2})"
                assert py_res["optimal_tax_cents"] <= py_res["separate_total_tax_cents"]
                assert py_res["optimal_tax_cents"] <= py_res["joint_total_tax_cents"]

                # Issue #106: non-earning spouse electing personal assessment separately (CLI 5th arg).
                py_pa = eval_salaries_joint_qdap(
                    year_of_assessment=ya,
                    spouse1_gross_income_cents=s1[0],
                    spouse1_mpf_paid_cents=s1[1],
                    spouse1_qdap_cents=s1[2],
                    spouse1_tvc_cents=s1[3],
                    spouse1_other_deductions_cents=s1[4],
                    spouse1_extra_allowances_cents=s1[5],
                    spouse2_gross_income_cents=s2[0],
                    spouse2_mpf_paid_cents=s2[1],
                    spouse2_qdap_cents=s2[2],
                    spouse2_tvc_cents=s2[3],
                    spouse2_other_deductions_cents=s2[4],
                    spouse2_extra_allowances_cents=s2[5],
                    spouse_separate_personal_assessment=True,
                )
                proc_pa = subprocess.run(
                    [str(binary), "tax-joint", ya, ":".join(str(x) for x in s1), ":".join(str(x) for x in s2), "1"],
                    check=True,
                    text=True,
                    capture_output=True,
                    timeout=10,
                )
                ln_pa = json.loads(proc_pa.stdout)
                for k in parity_keys:
                    assert py_pa[k] == ln_pa[k], f"Mismatch on {k} for PA ({ya}, {s1}, {s2})"

    # 3. 2-arg CLI fallback defaults to YA 2026/27
    proc_def = subprocess.run(
        [
            str(binary),
            "tax-joint",
            "60000000:1800000:4000000:4000000:0:0",
            "5000000:0:0:0:0:0",
        ],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    ln_def = json.loads(proc_def.stdout)
    assert ln_def["year_of_assessment"] == "2026/27"
    assert ln_def["basic_allowance_cents"] == 14_500_000
    assert ln_def["optimal_tax_cents"] == 2_994_000


def test_issue_106_single_earner_separate_taxation_gets_married_allowance() -> None:
    res = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=60_000_000,
        spouse2_gross_income_cents=0,
    )
    assert res["separate_total_tax_cents"] == 3_470_000  # was HK$59,350 with the basic allowance only
    assert res["joint_total_tax_cents"] == 3_470_000
    assert res["joint_assessment_recommended"] is False
    assert res["election_savings_cents"] == 0

    # Symmetric when spouse 2 is the earner.
    mirrored = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=0,
        spouse2_gross_income_cents=60_000_000,
    )
    assert mirrored["spouse2_separate_allowance_cents"] == 29_000_000
    assert mirrored["separate_total_tax_cents"] == 3_470_000

    # Both spouses with income: each keeps the basic allowance.
    dual = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=60_000_000,
        spouse2_gross_income_cents=1,
    )
    assert dual["spouse1_separate_allowance_cents"] == dual["spouse2_separate_allowance_cents"] == 14_500_000

    pa = execute_tool(
        "hk_salaries_joint_qdap_eval",
        {
            "spouse1_gross_income_cents": 60_000_000,
            "spouse2_gross_income_cents": 0,
            "spouse_separate_personal_assessment": True,
        },
    )
    assert pa["separate_total_tax_cents"] == 5_935_000
    assert pa["joint_assessment_recommended"] is True
    assert pa["election_savings_cents"] == 2_465_000


def test_ya_2025_26_one_off_tax_reduction_per_case() -> None:
    """Issue #108: YA 2025/26 100% reduction capped at HK$3,000 per case (gov.hk salaries tax rates page)."""
    # Dual earners: one HK$3,000 case each under separate assessment, a single case under joint assessment.
    res = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=45_000_000,
        spouse1_mpf_paid_cents=1_800_000,
        spouse1_qdap_cents=6_000_000,
        spouse2_gross_income_cents=45_000_000,
        spouse2_mpf_paid_cents=1_800_000,
        spouse2_tvc_cents=6_000_000,
    )
    assert res["tax_reduction_maximum_per_case_cents"] == 300_000
    assert res["separate_total_tax_cents"] == 4_560_000  # assessed tax before the reduction
    assert res["spouse1_tax_reduction_cents"] == res["spouse2_tax_reduction_cents"] == 300_000
    assert res["joint_tax_reduction_cents"] == 300_000
    assert res["separate_total_tax_payable_cents"] == 3_960_000
    assert res["joint_total_tax_payable_cents"] == 6_060_000
    assert res["optimal_tax_cents"] == 3_960_000
    assert res["joint_assessment_recommended"] is False
    assert res["election_savings_cents"] == 2_100_000
    assert res["tax_reduction_cents"] == 600_000

    # Tax below the cap is reduced to zero, never below.
    small = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=20_700_000,
        spouse2_gross_income_cents=5_000_000,
    )
    assert small["spouse1_separate_tax_cents"] == 250_000
    assert small["spouse1_tax_reduction_cents"] == 250_000
    assert small["separate_total_tax_payable_cents"] == 0
    # Before the reduction joint assessment saved HK$2,500; after it both routes pay HK$0.
    assert small["joint_total_tax_cents"] == 0
    assert small["joint_assessment_recommended"] is False
    assert small["election_savings_cents"] == 0


def test_ya_2025_26_single_earner_reduction_with_and_without_separate_personal_assessment() -> None:
    """Issues #106 + #108: the HK$3,000 reduction applies on top of the married person's allowance routing."""
    # Married person's allowance under separate taxation: HK$720 assessed on both routes, fully reduced.
    res = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
    )
    assert res["separate_total_tax_cents"] == res["joint_total_tax_cents"] == 72_000
    assert res["separate_total_tax_payable_cents"] == res["joint_total_tax_payable_cents"] == 0
    assert res["joint_assessment_recommended"] is False
    assert res["election_savings_cents"] == 0

    # Spouse 2 elects personal assessment separately: HK$11,520 assessed, HK$8,520 after the reduction.
    pa = eval_salaries_joint_qdap(
        year_of_assessment="2025/26",
        spouse1_gross_income_cents=30_000_000,
        spouse2_gross_income_cents=0,
        spouse_separate_personal_assessment=True,
    )
    assert pa["separate_total_tax_cents"] == 1_152_000
    assert pa["separate_total_tax_payable_cents"] == 852_000
    assert pa["joint_total_tax_payable_cents"] == 0
    assert pa["optimal_tax_cents"] == 0
    assert pa["joint_assessment_recommended"] is True
    assert pa["election_savings_cents"] == 852_000
    assert pa["tax_reduction_cents"] == 72_000


def test_ya_2026_27_has_no_one_off_tax_reduction() -> None:
    res = eval_salaries_joint_qdap(
        year_of_assessment="2026/27",
        spouse1_gross_income_cents=45_000_000,
        spouse2_gross_income_cents=45_000_000,
    )
    assert res["tax_reduction_maximum_per_case_cents"] == 0
    assert res["spouse1_tax_reduction_cents"] == res["spouse2_tax_reduction_cents"] == 0
    assert res["joint_tax_reduction_cents"] == 0
    assert res["tax_reduction_cents"] == 0
    assert res["separate_total_tax_payable_cents"] == res["separate_total_tax_cents"]
    assert res["joint_total_tax_payable_cents"] == res["joint_total_tax_cents"]
