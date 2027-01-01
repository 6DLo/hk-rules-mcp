"""Python-vs-Lean 4.36.0 differential parity for Cap. 628 FIRO / Cap. 628B LAC / Cap. 628C Stay (#420)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap628_fi_resolution_lac_stay import ENTITY_ROLES, LEAN_THEOREMS

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap628_fi_resolution_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}
_SORTED_HOLIDAYS = sorted(load_holidays())
_HOLIDAY_CSV = ",".join(_SORTED_HOLIDAYS) if _SORTED_HOLIDAYS else "-"


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        binary = Path(override)
    else:
        base = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        binary = base if base.is_file() else base.with_suffix(".exe")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "true" if v else "false"


def _opt_b(v: bool | None) -> str:
    return "-" if v is None else _b(v)


def _opt_i(v: int | None) -> str:
    return "-" if v is None else str(v)


def _to_cli_args(args: dict[str, Any]) -> list[str]:
    weath = args.get("severe_weather_dates", [])
    weath_csv = ",".join(weath) if weath else "-"
    return [
        args["assessment_date"],
        args["entity_role"],
        _b(args["is_gsib"]),
        str(args["capital_component_bps"]),
        str(args["resolution_component_bps"]),
        str(args["leverage_capital_component_bps"]),
        str(args["leverage_resolution_component_bps"]),
        str(args["eligible_lac_cents"]),
        str(args["rwa_cents"]),
        str(args["leverage_exposure_cents"]),
        _b(args.get("parent_in_hong_kong", False)),
        _opt_i(args.get("internal_lac_scalar_bps")),
        _opt_i(args.get("debt_remaining_maturity_months")),
        _opt_i(args.get("debt_denomination_cents")),
        args.get("stay_publication_date", "-"),
        weath_csv,
        _HOLIDAY_CSV,
        _opt_b(args.get("contract_governed_by_foreign_law")),
        _opt_b(args.get("contractual_stay_clause_included")),
        str(args.get("actual_resolution_recovery_cents", 0)),
        str(args.get("hypothetical_liquidation_recovery_cents", 0)),
        args.get("ncwol_notice_date", "-"),
        args.get("rct_review_application_date", "-"),
        _b(args.get("rct_extension_granted", False)),
    ]


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap628-firo", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _assert_parity(binary: Path, args: dict[str, Any]) -> None:
    code, lean = _run_lean(binary, _to_cli_args(args))
    assert code == 0, (args, lean)
    py = execute_tool(TOOL, args)
    py_cmp = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    lean_cmp = dict(lean)
    if py.get("holiday_coverage_complete") is False:
        assert py["verification_tier"] == "tier1_official_vectors"
        assert lean["verification_tier"] == "tier3_lean4_proved"
        py_cmp.pop("verification_tier", None)
        lean_cmp.pop("verification_tier", None)
    assert lean_cmp == py_cmp, args


def test_cap628_vectors_parity(lean_bin: Path) -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap628_fi_resolution_lac_stay.json").read_text(encoding="utf-8")
    )
    cases = [v["input"] for v in vec_doc["vectors"]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))


def test_cap628_fuzz_uncovered_tier_and_strict_cli(lean_bin: Path) -> None:
    rng = random.Random(628)
    dates = [
        "2017-07-06",
        "2017-07-07",
        "2018-12-13",
        "2018-12-14",
        "2019-01-01",
        "2021-08-26",
        "2021-08-27",
        "2021-12-31",
        "2022-01-01",
        "2026-04-02",
        "2027-06-01",
        "2028-03-15",
    ]
    cases: list[dict[str, Any]] = [
        # Explicit uncovered holiday years (2024 & 2028) verifying tier step-down parity
        {
            "assessment_date": "2026-06-15",
            "entity_role": "resolution_entity",
            "is_gsib": True,
            "capital_component_bps": 800,
            "resolution_component_bps": 800,
            "leverage_capital_component_bps": 300,
            "leverage_resolution_component_bps": 300,
            "eligible_lac_cents": 20_000_000_000,
            "rwa_cents": 100_000_000_000,
            "leverage_exposure_cents": 100_000_000_000,
            "debt_remaining_maturity_months": 12,
            "debt_denomination_cents": 200_000_000,
            "stay_publication_date": "2024-01-01",
        },
        {
            "assessment_date": "2026-06-15",
            "entity_role": "resolution_entity",
            "is_gsib": False,
            "capital_component_bps": 800,
            "resolution_component_bps": 800,
            "leverage_capital_component_bps": 300,
            "leverage_resolution_component_bps": 300,
            "eligible_lac_cents": 20_000_000_000,
            "rwa_cents": 100_000_000_000,
            "leverage_exposure_cents": 100_000_000_000,
            "debt_remaining_maturity_months": 12,
            "debt_denomination_cents": 200_000_000,
            "stay_publication_date": "2028-01-01",
        },
    ]
    for _ in range(30):
        a_date = rng.choice(dates)
        lac_on = a_date >= "2018-12-14"
        stay_on = a_date >= "2021-08-27"
        role = rng.choice(ENTITY_ROLES)
        payload: dict[str, Any] = {
            "assessment_date": a_date,
            "entity_role": role,
            "is_gsib": rng.choice([True, False]),
            "capital_component_bps": rng.randint(0, 2000),
            "resolution_component_bps": rng.randint(0, 2000),
            "leverage_capital_component_bps": rng.randint(0, 1000),
            "leverage_resolution_component_bps": rng.randint(0, 1000),
            "eligible_lac_cents": rng.randint(0, 50_000_000_000),
            "rwa_cents": rng.randint(0, 200_000_000_000),
            "leverage_exposure_cents": rng.randint(0, 400_000_000_000),
            "parent_in_hong_kong": rng.choice([True, False]),
            "actual_resolution_recovery_cents": rng.randint(0, 10_000_000_000),
            "hypothetical_liquidation_recovery_cents": rng.randint(0, 10_000_000_000),
            "rct_extension_granted": rng.choice([True, False]),
        }
        if role == "material_subsidiary" and lac_on:
            payload["internal_lac_scalar_bps"] = rng.choice([7499, 7500, 8250, 9000, 9001, 10000])
        elif role == "resolution_entity" and lac_on:
            payload["debt_remaining_maturity_months"] = rng.choice([0, 11, 12, 60])
            payload["debt_denomination_cents"] = rng.choice([199_999_999, 200_000_000, 500_000_000])

        if rng.random() < 0.7:
            fl = rng.choice([True, False])
            payload["contract_governed_by_foreign_law"] = fl
            if stay_on and fl:
                payload["contractual_stay_clause_included"] = rng.choice([True, False])

        if rng.random() < 0.5:
            payload["stay_publication_date"] = rng.choice(["2026-04-02", "2026-05-12", "2026-12-24", "2026-12-31"])
            if rng.random() < 0.5:
                payload["severe_weather_dates"] = ["2026-05-13"]

        if a_date >= "2027-06-01" and rng.random() < 0.6:
            notice = rng.choice(["2026-11-30", "2027-01-31"])
            payload["ncwol_notice_date"] = notice
            if rng.random() < 0.6:
                app = rng.choice(["2027-02-28", "2027-03-01", "2027-04-30", "2027-05-01"])
                if app >= notice:
                    payload["rct_review_application_date"] = app
        cases.append(payload)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda c: _assert_parity(lean_bin, c), cases))

    # Strict leading-zero rejection in parseNatStrict
    bad_lz = _to_cli_args(cases[0])
    bad_lz[3] = "0800"
    code, res = _run_lean(lean_bin, bad_lz)
    assert code == 1 and res["ok"] is False and "Leading zeros" in res["error"]

    # Strict empty-string rejection in parseOptIsoStrict / parseDateListStrict / parseOptNatStrict / parseOptBoolStrict
    for idx in (11, 14, 15, 17):
        bad_empty = _to_cli_args(cases[0])
        bad_empty[idx] = ""
        code, res = _run_lean(lean_bin, bad_empty)
        assert code == 1 and res["ok"] is False, (idx, res)

    # Reject severe_weather_dates without stay_publication_date
    bad_weather = _to_cli_args(cases[0])
    bad_weather[14] = "-"
    bad_weather[15] = "2026-05-13"
    code, res = _run_lean(lean_bin, bad_weather)
    assert code == 1 and res["ok"] is False

    # Reject ncwol_notice_date > assessment_date
    bad_notice = _to_cli_args(cases[0])
    bad_notice[0] = "2026-06-15"
    bad_notice[21] = "2026-06-16"
    code, res = _run_lean(lean_bin, bad_notice)
    assert code == 1 and res["ok"] is False

    # Theorem metadata sanity
    assert len(LEAN_THEOREMS) == 9
    assert all(t.startswith("HKRules.Rules.Cap628.FiResolutionLacStay.") for t in LEAN_THEOREMS)
