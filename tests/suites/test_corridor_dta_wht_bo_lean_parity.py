"""Python-vs-Lean 4.36.0 differential parity for HK + Mainland + SG DTA WHT / BO / FSIE corridor."""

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
from hk_rules_mcp.rules.corridor_dta_wht_bo import (
    APPLICANT_TYPES,
    INCOME_TYPES,
    JURISDICTIONS,
    LEAN_THEOREMS,
    MAX_CENTS_BOUND,
    ROYALTY_CATEGORIES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_corridor_dta_wht_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_dta_wht_bo.json"

PYTHON_ONLY_TOP_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_coverage_warning",
    "stale_weight_warning",
}
PYTHON_ONLY_HK_DOM_KEYS = {
    "ok",
    "rule_id",
    "verification_tier",
    "regime_applied",
    "tax_payable_hkd",
    "lean_theorems",
    "lean_theorem_kinds",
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
    return "true" if v else "false"


def _route_to_cli_args(cfg: dict[str, Any] | None) -> list[str]:
    d = cfg or {}
    return [
        str(d.get("applicant_type", "unlisted_company")),
        _b(bool(d.get("has_tax_residence_certificate", True))),
        _b(bool(d.get("passes_principal_purpose_test", True))),
        str(d.get("direct_equity_holding_bps", 10000)),
        str(d.get("continuous_holding_months_prior", 12)),
        _b(bool(d.get("has_substantive_operating_activities", True))),
        _b(bool(d.get("obligated_to_distribute_50pct_within_12m", False))),
        _b(bool(d.get("wholly_owned_by_same_jurisdiction_listed_or_gov", False))),
        _b(bool(d.get("same_jurisdiction_100pct_bo_parent", False))),
        _b(bool(d.get("qualified_same_or_lower_treaty_100pct_bo_parent", False))),
        _b(bool(d.get("remitted_or_received_in_destination", True))),
        _b(bool(d.get("is_mne_entity", True))),
        _b(bool(d.get("meets_fsie_economic_substance", True))),
        str(d.get("ip_nexus_qualified_ratio_bps", 10000)),
        _b(bool(d.get("is_marketing_or_trademark_ip", False))),
        _b(bool(d.get("leasing_profits_hk_sourced", False))),
        _b(bool(d.get("hk_two_tier_elected", False))),
    ]


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    headline = (
        str(payload["source_headline_cit_rate_bps"])
        if "source_headline_cit_rate_bps" in payload
        else "-"
    )
    return [
        "corridor-dta-wht",
        payload["payment_date"],
        payload["source_jurisdiction"],
        payload["income_type"],
        str(payload["gross_payment_cents"]),
        payload.get("royalty_category", "general_ip"),
        _b(bool(payload.get("hk_payer_associated_with_recipient", False))),
        _b(bool(payload.get("hk_ip_previously_owned_in_hk", False))),
        _b(bool(payload.get("hk_non_resident_two_tier_elected", False))),
        headline,
        _b(bool(payload.get("underlying_profits_subject_to_tax", True))),
        *_route_to_cli_args(payload.get("hk_route")),
        *_route_to_cli_args(payload.get("sg_route")),
        *_route_to_cli_args(payload.get("cn_route")),
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> tuple[subprocess.CompletedProcess[str], dict[str, Any]]:
    proc = subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    data = json.loads(proc.stdout)
    return proc, data


def _strip_py_only(receipt: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in receipt.items() if k not in PYTHON_ONLY_TOP_KEYS}
    pj = dict(out["per_jurisdiction"])
    if "HK_DOMESTIC_PROFITS_TAX" in pj:
        pj["HK_DOMESTIC_PROFITS_TAX"] = {
            k: v for k, v in pj["HK_DOMESTIC_PROFITS_TAX"].items() if k not in PYTHON_ONLY_HK_DOM_KEYS
        }
    out["per_jurisdiction"] = pj
    return out


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc, lean_res = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"Lean failed ({proc.returncode}): {proc.stdout} {proc.stderr}"
    assert lean_res["ok"] is True
    assert _strip_py_only(py_res) == lean_res, f"Mismatch for payload={payload}"
    if py_res["schedule_coverage_complete"]:
        assert py_res["verification_tier"] == "tier3_lean4_proved"
        assert py_res["lean_theorems"] == list(LEAN_THEOREMS)
        assert py_res["lean_theorem_kinds"]
        assert "schedule_coverage_warning" not in py_res
        assert "stale_weight_warning" not in py_res
    else:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert not py_res.get("lean_theorem_kinds")
        assert "schedule_coverage_warning" in py_res
        assert "stale_weight_warning" not in py_res
        for r in py_res["evaluated_recipient_routes"]:
            assert py_res["per_jurisdiction"][r]["verification_tier"] == "tier1_official_vectors"
    return py_res


def test_all_exported_theorems_classified_general_property() -> None:
    assert len(LEAN_THEOREMS) == 16
    for thm in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY


def test_suite_vectors_lean_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_boundary_cliffs_and_stepdown_lean_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        # CN dividend 25% / 12m / corporate cliffs
        {
            "payment_date": "2026-06-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "hk_route": {"direct_equity_holding_bps": eq, "continuous_holding_months_prior": mo, "applicant_type": app},
        }
        for eq, mo, app in (
            (2499, 12, "unlisted_company"),
            (2500, 11, "unlisted_company"),
            (2500, 12, "unlisted_company"),
            (2500, 12, "individual"),
        )
    ] + [
        # Fourth protocol cliff
        {
            "payment_date": d,
            "source_jurisdiction": "CN",
            "income_type": "royalty",
            "royalty_category": "aircraft_or_ship_leasing",
            "gross_payment_cents": 100_000_000,
        }
        for d in ("2015-12-28", "2015-12-29")
    ] + [
        # SAT PN 9 commencement cliff
        {
            "payment_date": d,
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "hk_route": {
                "applicant_type": "listed_company",
                "has_substantive_operating_activities": False,
                "obligated_to_distribute_50pct_within_12m": True,
            },
        }
        for d in ("2018-03-31", "2018-04-01")
    ] + [
        # FSIE commencement, headline 1499/1500, equity 499/500, horizon 2027-03-31/2027-04-01
        {
            "payment_date": d,
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 100_000_000,
            "source_headline_cit_rate_bps": hl,
            "hk_route": {
                "is_mne_entity": True,
                "meets_fsie_economic_substance": False,
                "direct_equity_holding_bps": eq,
                "continuous_holding_months_prior": 12,
            },
        }
        for d, hl, eq in (
            ("2022-12-31", 1000, 499),
            ("2023-01-01", 1499, 500),
            ("2023-01-01", 1500, 499),
            ("2023-01-01", 1500, 500),
            ("2027-03-31", 2500, 10000),
            ("2027-04-01", 2500, 10000),
        )
    ] + [
        # Gross 0 and max bound
        {
            "payment_date": "2026-09-15",
            "source_jurisdiction": "HK",
            "income_type": "royalty",
            "gross_payment_cents": gross,
            "hk_payer_associated_with_recipient": assoc,
            "hk_ip_previously_owned_in_hk": assoc,
            "hk_non_resident_two_tier_elected": two_tier,
        }
        for gross in (0, 1, 200_000_000, 200_000_001, MAX_CENTS_BOUND)
        for assoc in (False, True)
        for two_tier in (False, True)
    ] + [
        # Earliest supported date
        {
            "payment_date": "2008-01-01",
            "source_jurisdiction": "CN",
            "income_type": "dividend",
            "gross_payment_cents": 50_000_000,
        },
        # Max supported year date (past horizon step-down)
        {
            "payment_date": "2100-12-31",
            "source_jurisdiction": "SG",
            "income_type": "royalty",
            "gross_payment_cents": 50_000_000,
        },
    ]

    for case in cases:
        _assert_parity(lean_bin, case)


def _rand_route(rng: random.Random) -> dict[str, Any]:
    return {
        "applicant_type": rng.choice(APPLICANT_TYPES),
        "has_tax_residence_certificate": rng.choice((True, False)),
        "passes_principal_purpose_test": rng.choice((True, False)),
        "direct_equity_holding_bps": rng.choice((0, 499, 500, 1000, 2499, 2500, 5000, 10000, rng.randint(0, 10000))),
        "continuous_holding_months_prior": rng.choice((0, 11, 12, 24, 1200, rng.randint(0, 1200))),
        "has_substantive_operating_activities": rng.choice((True, False)),
        "obligated_to_distribute_50pct_within_12m": rng.choice((True, False)),
        "wholly_owned_by_same_jurisdiction_listed_or_gov": rng.choice((True, False)),
        "same_jurisdiction_100pct_bo_parent": rng.choice((True, False)),
        "qualified_same_or_lower_treaty_100pct_bo_parent": rng.choice((True, False)),
        "remitted_or_received_in_destination": rng.choice((True, False)),
        "is_mne_entity": rng.choice((True, False)),
        "meets_fsie_economic_substance": rng.choice((True, False)),
        "ip_nexus_qualified_ratio_bps": rng.choice((0, 1, 5000, 6000, 9999, 10000, rng.randint(0, 10000))),
        "is_marketing_or_trademark_ip": rng.choice((True, False)),
        "leasing_profits_hk_sourced": rng.choice((True, False)),
        "hk_two_tier_elected": rng.choice((True, False)),
    }


def test_randomized_differential_fuzz_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(20261225)
    start = date(2008, 1, 1)
    span_days = (date(2030, 12, 31) - start).days
    for _ in range(120):
        pay_date = (start + timedelta(days=rng.randint(0, span_days))).isoformat()
        payload: dict[str, Any] = {
            "payment_date": pay_date,
            "source_jurisdiction": rng.choice(JURISDICTIONS),
            "income_type": rng.choice(INCOME_TYPES),
            "gross_payment_cents": rng.choice((0, 1, 9999, 200_000_000, rng.randint(0, 10**12))),
            "royalty_category": rng.choice(ROYALTY_CATEGORIES),
            "hk_payer_associated_with_recipient": rng.choice((True, False)),
            "hk_ip_previously_owned_in_hk": rng.choice((True, False)),
            "hk_non_resident_two_tier_elected": rng.choice((True, False)),
            "underlying_profits_subject_to_tax": rng.choice((True, False)),
            "hk_route": _rand_route(rng),
            "sg_route": _rand_route(rng),
            "cn_route": _rand_route(rng),
        }
        if rng.choice((True, False)):
            payload["source_headline_cit_rate_bps"] = rng.choice((0, 1499, 1500, 1700, 2500, 10000, rng.randint(0, 10000)))
        _assert_parity(lean_bin, payload)


def test_strict_negative_cli_parity(lean_bin: Path) -> None:
    base_payload: dict[str, Any] = {
        "payment_date": "2026-06-01",
        "source_jurisdiction": "CN",
        "income_type": "dividend",
        "gross_payment_cents": 100_000_000,
    }
    base_args = _payload_to_cli_args(base_payload)

    # Pairs where Lean CLI rejects (returncode == 1 and ok is False);
    # also assert Python ValueError where Python's own schema rejects the input.
    bad_mutations: list[tuple[int, str, dict[str, Any] | None]] = [
        # Dates: whitespace-padded, malformed, out-of-range
        (1, " 2026-06-01", None),
        (1, "2026-06-01 ", None),
        (1, "2026-6-1", {**base_payload, "payment_date": "2026-6-1"}),
        (1, "2026-02-29", {**base_payload, "payment_date": "2026-02-29"}),
        (1, "not-a-date", {**base_payload, "payment_date": "not-a-date"}),
        (1, "2007-12-31", {**base_payload, "payment_date": "2007-12-31"}),
        (1, "2101-01-01", {**base_payload, "payment_date": "2101-01-01"}),
        # Enums & whitespace-padded enums
        (2, "US", {**base_payload, "source_jurisdiction": "US"}),
        (2, " CN", {**base_payload, "source_jurisdiction": " CN"}),
        (2, "CN ", {**base_payload, "source_jurisdiction": "CN "}),
        (3, "interest", {**base_payload, "income_type": "interest"}),
        (3, "dividend ", {**base_payload, "income_type": "dividend "}),
        (5, "patent", {**base_payload, "royalty_category": "patent"}),
        (5, " general_ip", {**base_payload, "royalty_category": " general_ip"}),
        # Leading zeros, padded ints, negative & out-of-range ints
        (4, "00", None),
        (4, "010", None),
        (4, " 100", None),
        (4, "100 ", None),
        (4, "-1", {**base_payload, "gross_payment_cents": -1}),
        (4, str(MAX_CENTS_BOUND + 1), {**base_payload, "gross_payment_cents": MAX_CENTS_BOUND + 1}),
        # Optional sentinel strictness: only exact "-" allowed
        (9, "none", None),
        (9, " -", None),
        (9, "- ", None),
        (9, "0500", None),
        (9, "10001", {**base_payload, "source_headline_cit_rate_bps": 10001}),
        # Bools & whitespace-padded bools
        (6, " true", None),
        (6, "true ", None),
        (6, "1", {**base_payload, "hk_payer_associated_with_recipient": "1"}),
        (10, "yes", {**base_payload, "underlying_profits_subject_to_tax": "yes"}),
        # Nested route bounds & leading zeros
        (11, "trust", {**base_payload, "hk_route": {"applicant_type": "trust"}}),
        (14, "0100", None),
        (14, "10001", {**base_payload, "hk_route": {"direct_equity_holding_bps": 10001}}),
        (15, "1201", {**base_payload, "hk_route": {"continuous_holding_months_prior": 1201}}),
        (24, "10001", {**base_payload, "hk_route": {"ip_nexus_qualified_ratio_bps": 10001}}),
        (24, "00", None),
    ]

    for idx, bad_val, py_payload in bad_mutations:
        mutated = list(base_args)
        mutated[idx] = bad_val
        proc, data = _run_lean(lean_bin, mutated)
        assert proc.returncode == 1, f"Expected exit 1 for idx={idx} val={bad_val!r}, got {proc.returncode}"
        assert data["ok"] is False, f"Expected ok=false for idx={idx} val={bad_val!r}, got {data}"
        if py_payload is not None:
            with pytest.raises(ValueError):
                execute_tool(TOOL, py_payload)

    # Wrong arity checks (too few, too many)
    for bad_args in (base_args[:-1], base_args + ["extra"]):
        proc, data = _run_lean(lean_bin, bad_args)
        assert proc.returncode == 1
        assert data["ok"] is False
