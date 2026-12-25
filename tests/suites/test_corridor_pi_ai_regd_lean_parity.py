"""Python-vs-Lean 4.36.0 differential parity for HK + SG + US private placement corridor."""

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
from hk_rules_mcp.mcp_server import MAX_INT_BOUND, execute_tool
from hk_rules_mcp.rules.corridor_pi_ai_regd import (
    CORRIDOR_LEAN_THEOREMS,
    SG_INVESTOR_TYPES,
    US_CREDENTIALS,
    US_INVESTOR_TYPES,
    US_VERIFICATION_METHODS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_corridor_private_placement_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_pi_ai_regd.json"
BENCHMARK_PATH = REPO_ROOT / "benchmarks" / "corridor_2026_trap_prompts.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}
HK_INVESTOR_TYPES = ("individual", "corporation", "partnership", "trust_corporation")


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


def _b(d: dict[str, Any], key: str, default: bool = False) -> str:
    val = default if key not in d or d[key] is None else d[key]
    return "true" if val else "false"


def _n(d: dict[str, Any], key: str, default: int = 0) -> str:
    val = default if key not in d or d[key] is None else d[key]
    return str(val)


def _opt_n(d: dict[str, Any], key: str) -> str:
    return str(d[key]) if key in d and d[key] is not None else "-"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    hk = payload["hk"]
    sg = payload["sg"]
    us = payload["us"]
    return [
        "corridor-private-placement",
        # HK (18 args)
        str(hk["assessment_date"]),
        str(hk["investor_type"]),
        _n(hk, "own_portfolio_cents"),
        _n(hk, "real_estate_net_equity_cents"),
        _n(hk, "family_joint_account_portfolio_cents"),
        _n(hk, "associate_joint_account_portfolio_cents"),
        _n(hk, "associate_joint_holder_count", 2),
        _b(hk, "has_associate_written_share_agreement"),
        _n(hk, "associate_written_share_bps"),
        _n(hk, "wholly_owned_ihc_portfolio_cents"),
        _n(hk, "entity_total_assets_cents"),
        _b(hk, "is_principal_investment_holding_corp"),
        _b(hk, "wholly_owned_by_qualified_pis"),
        _b(hk, "wholly_owns_parent_or_sub_of_qualified_corp_pi"),
        _b(hk, "evaluate_private_placement", True),
        _n(hk, "non_pi_offerees_12m_count"),
        _n(hk, "min_subscription_per_investor_cents"),
        _n(hk, "total_offer_consideration_12m_cents"),
        # SG (18 args)
        str(sg["assessment_date"]),
        str(sg["investor_type"]),
        _n(sg, "net_financial_assets_cents"),
        _n(sg, "other_non_financial_net_assets_cents"),
        _n(sg, "primary_residence_net_equity_cents"),
        _n(sg, "dpt_market_value_cents"),
        _n(sg, "mas_regulated_stablecoin_cents"),
        _n(sg, "annual_income_12m_cents"),
        _n(sg, "entity_or_trust_net_assets_cents"),
        _b(sg, "opted_in"),
        _b(sg, "is_joint_account"),
        _b(sg, "all_joint_holders_opted_in"),
        _opt_n(sg, "total_offerees_12m"),
        _opt_n(sg, "total_purchasers_12m"),
        _b(sg, "all_other_offerees_effective_ai"),
        _n(sg, "total_offer_size_12m_cents"),
        _b(sg, "is_personal_preidentified_offer"),
        _b(sg, "has_public_advertisement"),
        # US (21 args)
        str(us["investor_type"]),
        _n(us, "non_residence_assets_cents"),
        _n(us, "non_residence_liabilities_cents"),
        _n(us, "primary_residence_fmv_cents"),
        _n(us, "primary_residence_mortgage_cents"),
        _n(us, "mortgage_incurred_within_60d_non_acquisition_cents"),
        _n(us, "income_year1_cents"),
        _n(us, "income_year2_cents"),
        _b(us, "is_joint_income_with_spouse_both_years"),
        _b(us, "expects_current_year_income_threshold"),
        str(us.get("credential", "none") if us.get("credential") is not None else "none"),
        _b(us, "credential_in_good_standing"),
        _b(us, "is_knowledgeable_employee_of_private_fund"),
        _n(us, "entity_or_trust_assets_cents"),
        _b(us, "formed_for_specific_offering"),
        _b(us, "all_equity_owners_accredited"),
        _b(us, "trust_directed_by_sophisticated_person"),
        _b(us, "uses_general_solicitation"),
        _n(us, "other_non_accredited_purchasers_90d"),
        _b(us, "all_non_accredited_purchasers_sophisticated"),
        str(
            us.get("verification_method", "self_certification_only")
            if us.get("verification_method") is not None
            else "self_certification_only"
        ),
    ]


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


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"[{label}] Lean failed: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_py_only(py_res)
    assert lean_res == py_cmp, f"[{label}] mismatch\n  payload={payload}\n  lean={lean_res}\n  py={py_cmp}"
    assert py_res["verification_tier"] == "tier3_lean4_proved", label
    assert py_res["lean_theorems"] == list(CORRIDOR_LEAN_THEOREMS), label
    assert py_res["lean_theorem_kinds"], label
    assert set(py_res["lean_theorem_kinds"]) == set(py_res["lean_theorems"]), label
    assert lean_res["verification_tier"] == "tier3_lean4_proved", label


def _assert_lean_rejects(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"[{label}] expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    parsed = json.loads(proc.stdout)
    assert parsed["ok"] is False, f"[{label}] expected ok=false, got {parsed}"


def _base_payload() -> dict[str, Any]:
    return {
        "hk": {"assessment_date": "2026-09-01", "investor_type": "individual"},
        "sg": {"assessment_date": "2026-09-01", "investor_type": "individual"},
        "us": {"investor_type": "individual"},
    }


def test_theorem_kinds_registered() -> None:
    assert len(CORRIDOR_LEAN_THEOREMS) == 12
    assert len(set(CORRIDOR_LEAN_THEOREMS)) == 12
    for fq in CORRIDOR_LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(fq) == GENERAL_PROPERTY, f"Missing/wrong kind for {fq}"


def test_suite_vectors_and_benchmark_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 3
    for v in vectors:
        _assert_parity(lean_bin, v["input"], v["id"])

    prompts = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))["prompts"]
    pp_prompts = [p for p in prompts if p["corridor"] == "private_placement"]
    assert len(pp_prompts) == 10
    for p in pp_prompts:
        _assert_parity(lean_bin, p["mcp_args"], p["id"])


def test_boundary_sweeps_parity(lean_bin: Path) -> None:
    # SG DPT haircut cutoff cliff & cap
    for eval_date in ("2024-10-03", "2024-10-04", "2024-10-05"):
        for dpt in (0, 39_999_999, 40_000_000, 40_000_001, 60_000_000):
            p = _base_payload()
            p["sg"]["assessment_date"] = eval_date
            p["sg"]["dpt_market_value_cents"] = dpt
            _assert_parity(lean_bin, p, f"sg-dpt-{eval_date}-{dpt}")

    # SG NPA / NFA / income / residence cap / entity / s272b / s272a / ad cliffs
    for res_eq in (99_999_999, 100_000_000, 100_000_001):
        for nfa in (99_999_999, 100_000_000, 100_000_001):
            p = _base_payload()
            p["sg"].update(
                primary_residence_net_equity_cents=res_eq,
                net_financial_assets_cents=nfa,
                annual_income_12m_cents=30_000_000,
                opted_in=True,
                is_joint_account=True,
                all_joint_holders_opted_in=(nfa % 2 == 0),
                all_other_offerees_effective_ai=True,
            )
            _assert_parity(lean_bin, p, f"sg-res-nfa-{res_eq}-{nfa}")

    for inv in ("corporation", "trust", "other_entity"):
        for ent in (999_999_999, 1_000_000_000, 1_000_000_001):
            p = _base_payload()
            p["sg"].update(investor_type=inv, entity_or_trust_net_assets_cents=ent, opted_in=True)
            _assert_parity(lean_bin, p, f"sg-ent-{inv}-{ent}")

    for off, pur in ((50, 0), (50, 50), (51, 50), (51, 51)):
        for has_ad in (False, True):
            p = _base_payload()
            p["sg"].update(
                total_offerees_12m=off,
                total_purchasers_12m=pur,
                has_public_advertisement=has_ad,
                is_personal_preidentified_offer=True,
                total_offer_size_12m_cents=500_000_000,
            )
            _assert_parity(lean_bin, p, f"sg-off-{off}-{pur}-{has_ad}")

    for offer_size in (0, 1, 500_000_000, 500_000_001):
        p = _base_payload()
        p["sg"].update(is_personal_preidentified_offer=True, total_offer_size_12m_cents=offer_size)
        _assert_parity(lean_bin, p, f"sg-s272a-{offer_size}")

    # US negative net worth, 60d clawback cases, credentials, 506(b)/506(c)
    for assets, liabs, fmv, mtg, inc60 in (
        (0, 50_000_000, 0, 0, 0),
        (100_000_000, 0, 150_000_000, 90_000_000, 30_000_000),
        (100_000_001, 0, 150_000_000, 90_000_000, 0),
        (200_000_000, 0, 150_000_000, 180_000_000, 50_000_000),
        (200_000_000, 0, 150_000_000, 180_000_000, 20_000_000),
    ):
        p = _base_payload()
        p["us"].update(
            non_residence_assets_cents=assets,
            non_residence_liabilities_cents=liabs,
            primary_residence_fmv_cents=fmv,
            primary_residence_mortgage_cents=mtg,
            mortgage_incurred_within_60d_non_acquisition_cents=inc60,
        )
        _assert_parity(lean_bin, p, f"us-nw-{assets}-{liabs}-{mtg}-{inc60}")

    for cred in US_CREDENTIALS:
        for good in (False, True):
            p = _base_payload()
            p["us"].update(credential=cred, credential_in_good_standing=good)
            _assert_parity(lean_bin, p, f"us-cred-{cred}-{good}")

    for inv in US_INVESTOR_TYPES:
        for verif in US_VERIFICATION_METHODS:
            p = _base_payload()
            p["us"].update(
                investor_type=inv,
                non_residence_assets_cents=200_000_000,
                entity_or_trust_assets_cents=600_000_000,
                trust_directed_by_sophisticated_person=True,
                uses_general_solicitation=True,
                verification_method=verif,
            )
            _assert_parity(lean_bin, p, f"us-506c-{inv}-{verif}")

    for other_non_acc in (0, 34, 35, 36):
        p = _base_payload()
        p["us"].update(
            other_non_accredited_purchasers_90d=other_non_acc,
            all_non_accredited_purchasers_sophisticated=True,
        )
        _assert_parity(lean_bin, p, f"us-506b-{other_non_acc}")


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(20261225)
    for i in range(150):
        hk_d = date(2018, 7, 13) + timedelta(days=rng.randint(0, 4000))
        sg_d = date(2023, 1, 1) + timedelta(days=rng.randint(0, 1500))
        hk: dict[str, Any] = {
            "assessment_date": hk_d.isoformat(),
            "investor_type": rng.choice(HK_INVESTOR_TYPES),
            "own_portfolio_cents": rng.randint(0, 1_500_000_000),
            "real_estate_net_equity_cents": rng.randint(0, 2_000_000_000),
            "family_joint_account_portfolio_cents": rng.randint(0, 500_000_000),
            "associate_joint_account_portfolio_cents": rng.randint(0, 500_000_000),
            "associate_joint_holder_count": rng.randint(2, 6),
            "has_associate_written_share_agreement": rng.choice((False, True)),
            "associate_written_share_bps": rng.randint(0, 10_000),
            "wholly_owned_ihc_portfolio_cents": rng.randint(0, 500_000_000),
            "entity_total_assets_cents": rng.randint(0, 5_000_000_000),
            "is_principal_investment_holding_corp": rng.choice((False, True)),
            "wholly_owned_by_qualified_pis": rng.choice((False, True)),
            "wholly_owns_parent_or_sub_of_qualified_corp_pi": rng.choice((False, True)),
            "evaluate_private_placement": rng.choice((False, True)),
            "non_pi_offerees_12m_count": rng.choice((0, rng.randint(1, 70))),
            "min_subscription_per_investor_cents": rng.randint(0, 100_000_000),
            "total_offer_consideration_12m_cents": rng.choice((0, rng.randint(1, 800_000_000))),
        }
        sg: dict[str, Any] = {
            "assessment_date": sg_d.isoformat(),
            "investor_type": rng.choice(SG_INVESTOR_TYPES),
            "net_financial_assets_cents": rng.randint(0, 150_000_000),
            "other_non_financial_net_assets_cents": rng.randint(0, 150_000_000),
            "primary_residence_net_equity_cents": rng.randint(0, 150_000_000),
            "dpt_market_value_cents": rng.randint(0, 80_000_000),
            "mas_regulated_stablecoin_cents": rng.randint(0, 50_000_000),
            "annual_income_12m_cents": rng.randint(0, 45_000_000),
            "entity_or_trust_net_assets_cents": rng.randint(0, 1_500_000_000),
            "opted_in": rng.choice((False, True)),
            "is_joint_account": rng.choice((False, True)),
            "all_joint_holders_opted_in": rng.choice((False, True)),
            "all_other_offerees_effective_ai": rng.choice((False, True)),
            "total_offer_size_12m_cents": rng.choice((0, rng.randint(1, 700_000_000))),
            "is_personal_preidentified_offer": rng.choice((False, True)),
            "has_public_advertisement": rng.choice((False, True)),
        }
        if rng.random() < 0.7:
            off = rng.randint(1, 120)
            sg["total_offerees_12m"] = off
            sg["total_purchasers_12m"] = rng.randint(0, off)
        mtg = rng.randint(0, 250_000_000)
        us: dict[str, Any] = {
            "investor_type": rng.choice(US_INVESTOR_TYPES),
            "non_residence_assets_cents": rng.randint(0, 200_000_000),
            "non_residence_liabilities_cents": rng.randint(0, 200_000_000),
            "primary_residence_fmv_cents": rng.randint(0, 250_000_000),
            "primary_residence_mortgage_cents": mtg,
            "mortgage_incurred_within_60d_non_acquisition_cents": rng.randint(0, mtg),
            "income_year1_cents": rng.randint(0, 40_000_000),
            "income_year2_cents": rng.randint(0, 40_000_000),
            "is_joint_income_with_spouse_both_years": rng.choice((False, True)),
            "expects_current_year_income_threshold": rng.choice((False, True)),
            "credential": rng.choice(US_CREDENTIALS),
            "credential_in_good_standing": rng.choice((False, True)),
            "is_knowledgeable_employee_of_private_fund": rng.choice((False, True)),
            "entity_or_trust_assets_cents": rng.randint(0, 700_000_000),
            "formed_for_specific_offering": rng.choice((False, True)),
            "all_equity_owners_accredited": rng.choice((False, True)),
            "trust_directed_by_sophisticated_person": rng.choice((False, True)),
            "uses_general_solicitation": rng.choice((False, True)),
            "other_non_accredited_purchasers_90d": rng.randint(0, 40),
            "all_non_accredited_purchasers_sophisticated": rng.choice((False, True)),
            "verification_method": rng.choice(US_VERIFICATION_METHODS),
        }
        _assert_parity(lean_bin, {"hk": hk, "sg": sg, "us": us}, f"fuzz-{i}")


def test_strict_negative_parity(lean_bin: Path) -> None:
    base_args = _payload_to_cli_args(_base_payload())
    assert len(base_args) == 1 + 18 + 18 + 21

    # Wrong arity
    _assert_lean_rejects(lean_bin, ["corridor-private-placement"], "empty-args")
    _assert_lean_rejects(lean_bin, base_args[:-1], "short-args")
    _assert_lean_rejects(lean_bin, [*base_args, "extra"], "extra-args")

    def _mutate(idx: int, val: str, label: str) -> None:
        args = list(base_args)
        args[idx] = val
        _assert_lean_rejects(lean_bin, args, label)

    # Whitespace-padded & malformed dates (HK index 1, SG index 19)
    for bad_date in (" 2026-09-01", "2026-09-01 ", "2026-9-1", "2026-02-30", "2101-01-01", "none", " -", "- ", ""):
        _mutate(1, bad_date, f"bad-hk-date-{bad_date!r}")
        _mutate(19, bad_date, f"bad-sg-date-{bad_date!r}")

    # Leading-zero, whitespace-padded, signed, float, and out-of-range ints
    for bad_int in ("00", "010", "00100", " 100", "100 ", "+100", "-1", "1.0", "none", " -", "- ", "", str(MAX_INT_BOUND + 1)):
        _mutate(3, bad_int, f"bad-hk-own-{bad_int!r}")
        _mutate(21, bad_int, f"bad-sg-nfa-{bad_int!r}")
        _mutate(38, bad_int, f"bad-us-assets-{bad_int!r}")

    # Out-of-range bounds on constrained fields
    _mutate(7, "1", "hk-holders-lt-2")
    _mutate(9, "10001", "hk-bps-gt-10000")
    _mutate(55, "100001", "us-other-non-acc-gt-100k")

    # Optional SG offerees/purchasers pair sentinels & bounds (indices 31, 32)
    for bad_opt in (" -", "- ", "none", "0", "010", "1000001", " 50", "50 ", ""):
        args = list(base_args)
        args[31] = bad_opt
        args[32] = "0"
        _assert_lean_rejects(lean_bin, args, f"bad-sg-offerees-{bad_opt!r}")
    for bad_pur in (" -", "- ", "none", "00", "01", "1000001", " 1", "1 ", ""):
        args = list(base_args)
        args[31] = "50"
        args[32] = bad_pur
        _assert_lean_rejects(lean_bin, args, f"bad-sg-purchasers-{bad_pur!r}")
    # Pair mismatch
    args_off_only = list(base_args)
    args_off_only[31] = "50"
    _assert_lean_rejects(lean_bin, args_off_only, "sg-offerees-only")
    args_pur_only = list(base_args)
    args_pur_only[32] = "10"
    _assert_lean_rejects(lean_bin, args_pur_only, "sg-purchasers-only")
    # purchasers > offerees
    args_gt = list(base_args)
    args_gt[31] = "10"
    args_gt[32] = "11"
    _assert_lean_rejects(lean_bin, args_gt, "sg-purchasers-gt-offerees")

    # Whitespace-padded & invalid bools (HK idx 8, SG idx 28, US idx 45)
    for bad_bool in (" true", "false ", "True", "False", "1", "0", "yes", "none", " -", "- ", ""):
        _mutate(8, bad_bool, f"bad-hk-bool-{bad_bool!r}")
        _mutate(28, bad_bool, f"bad-sg-bool-{bad_bool!r}")
        _mutate(45, bad_bool, f"bad-us-bool-{bad_bool!r}")

    # Whitespace-padded & invalid enums
    for bad_hk_inv in (" individual", "individual ", "other", "none", ""):
        _mutate(2, bad_hk_inv, f"bad-hk-inv-{bad_hk_inv!r}")
    for bad_sg_inv in (" individual", "corporation ", "other", "none", ""):
        _mutate(20, bad_sg_inv, f"bad-sg-inv-{bad_sg_inv!r}")
    for bad_us_inv in (" individual", "entity ", "other", "none", ""):
        _mutate(37, bad_us_inv, f"bad-us-inv-{bad_us_inv!r}")
    for bad_cred in (" none", "series_7 ", "cpa", ""):
        _mutate(47, bad_cred, f"bad-us-cred-{bad_cred!r}")
    for bad_verif in (" self_certification_only", "self_certification_only ", "none", ""):
        _mutate(57, bad_verif, f"bad-us-verif-{bad_verif!r}")

    # Domain errors: Python ValueError AND Lean exit 1 / ok=false
    domain_cases: list[dict[str, Any]] = []
    c1 = _base_payload()
    c1["hk"]["assessment_date"] = "2018-07-12"
    domain_cases.append(c1)
    c2 = _base_payload()
    c2["hk"]["associate_joint_holder_count"] = 1
    domain_cases.append(c2)
    c3 = _base_payload()
    c3["hk"]["associate_written_share_bps"] = 10_001
    domain_cases.append(c3)
    c4 = _base_payload()
    c4["sg"]["total_offerees_12m"] = 50
    domain_cases.append(c4)
    c5 = _base_payload()
    c5["sg"]["total_purchasers_12m"] = 10
    domain_cases.append(c5)
    c6 = _base_payload()
    c6["sg"]["total_offerees_12m"] = 10
    c6["sg"]["total_purchasers_12m"] = 11
    domain_cases.append(c6)
    c7 = _base_payload()
    c7["us"]["primary_residence_mortgage_cents"] = 10_000_000
    c7["us"]["mortgage_incurred_within_60d_non_acquisition_cents"] = 10_000_001
    domain_cases.append(c7)

    for i, case in enumerate(domain_cases):
        with pytest.raises(ValueError):
            execute_tool(TOOL, case)
        _assert_lean_rejects(lean_bin, _payload_to_cli_args(case), f"domain-{i}")
