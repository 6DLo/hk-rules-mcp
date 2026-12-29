"""Differential parity tests between Python hk_cap622_directors_loans_fair_dealing_eval and Lean CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL_NAME = "hk_cap622_directors_loans_fair_dealing_eval"
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap622_directors_loans_fair_dealing.json"

PARITY_FIELDS: tuple[str, ...] = (
    "ok",
    "rule_id",
    "verification_tier",
    "mode",
    "regime",
    "transaction_date",
    "company_type",
    "transaction_kind",
    "recipient_kind",
    "exception_type",
    "statutory_section",
    "prohibited_without_exception",
    "reference_base_cents",
    "aggregate_amount_cents",
    "threshold_bps",
    "threshold_pct",
    "max_exempt_cents",
    "property_value_cap_applies",
    "property_value_cap_cents",
    "within_property_value_cap",
    "early_renewal_aggregation_applied",
    "effective_guaranteed_months",
    "max_exempt_months",
    "within_exemption",
    "member_approval_required",
    "compliant",
    "civil_consequence",
    "criminal_offence",
    "lean_theorems",
)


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
def lean_bin():
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        yield binary
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def _bool_str(val: bool) -> str:
    return "true" if val else "false"


def _to_cli_args(inp: dict[str, Any]) -> list[str]:
    return [
        "cap622-directors-loans-fair-dealing",
        str(inp["mode"]),
        str(inp["transaction_date"]),
        str(inp.get("company_type", "specified")),
        str(inp.get("transaction_kind", "loan")),
        str(inp.get("recipient_kind", "director")),
        str(inp.get("exception_type", "home_loan_s509")),
        str(inp.get("transaction_amount_cents", 0)),
        str(inp.get("existing_relevant_cents", 0)),
        _bool_str(bool(inp.get("has_relevant_financial_statements", True))),
        str(inp.get("net_assets_cents", 0)),
        str(inp.get("called_up_share_capital_cents", 0)),
        str(inp.get("property_value_cents", 0)),
        str(inp.get("guaranteed_term_months", 0)),
        _bool_str(bool(inp.get("is_further_contract", False))),
        str(inp.get("existing_unexpired_months", 0)),
        str(inp.get("months_before_expiry", 0)),
        _bool_str(bool(inp.get("pursuant_to_existing_right", False))),
        _bool_str(bool(inp.get("prior_member_approval", False))),
    ]


def _assert_parity(lean_bin: Path, inp: dict[str, Any]) -> None:
    py_res = execute_tool(TOOL_NAME, inp)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(inp)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {inp!r}: stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    for field in PARITY_FIELDS:
        assert py_res[field] == lean_res[field], (
            f"Parity mismatch on {field!r} for {inp!r}: python={py_res[field]!r}, lean={lean_res[field]!r}"
        )


def test_lean_parity_all_vectors(lean_bin: Path) -> None:
    data = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    for vec in data["vectors"]:
        _assert_parity(lean_bin, vec["input"])


@pytest.mark.parametrize(
    "inp",
    [
        # Pre-Cap. 622 legacy s. 505 breach (criminal offence = true).
        {
            "mode": "director_loan_de_minimis_s505",
            "transaction_date": "2014-03-02",
            "company_type": "specified",
            "transaction_kind": "loan",
            "recipient_kind": "director",
            "transaction_amount_cents": 500_001,
            "net_assets_cents": 10_000_000,
        },
        # Legacy Cap. 32 home loan failing 80% cap via aggregate (tx < 80%, tx + existing > 80%).
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2014-03-02",
            "company_type": "specified",
            "exception_type": "home_loan_s509",
            "transaction_amount_cents": 500_000,
            "existing_relevant_cents": 300_001,
            "net_assets_cents": 50_000_000,
            "property_value_cents": 1_000_000,
        },
        # Legacy private company outside scope (must NOT cite Cap. 622 sections).
        {
            "mode": "director_loan_de_minimis_s505",
            "transaction_date": "2014-03-02",
            "company_type": "private",
            "transaction_kind": "quasi_loan",
            "recipient_kind": "connected_entity",
            "transaction_amount_cents": 90_000_000,
            "net_assets_cents": 100_000_000,
        },
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2014-03-02",
            "company_type": "private",
            "exception_type": "leasing_s510",
            "transaction_amount_cents": 90_000_000,
            "net_assets_cents": 100_000_000,
        },
        # Legacy Cap. 32 home loan at exactly 80% property value & 5% net assets (exempt).
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2014-03-02",
            "company_type": "private",
            "exception_type": "home_loan_s509",
            "transaction_amount_cents": 800_000,
            "net_assets_cents": 16_000_000,
            "property_value_cents": 1_000_000,
        },
        # Current Cap. 622 private company s. 510 leasing (outside s. 503).
        {
            "mode": "home_loan_or_lease_s509_s510",
            "transaction_date": "2026-06-01",
            "company_type": "private",
            "exception_type": "leasing_s510",
            "transaction_amount_cents": 99_999_999,
            "net_assets_cents": 10_000_000,
        },
        # Loss of office > HK$100k with prior approval (compliant).
        {
            "mode": "loss_of_office_s521_s525",
            "transaction_date": "2026-06-01",
            "transaction_amount_cents": 20_000_000,
            "prior_member_approval": True,
        },
        # Service contract > 36m with early renewal suppressed by pursuant_to_existing_right.
        {
            "mode": "service_contract_s534_s535",
            "transaction_date": "2026-06-01",
            "guaranteed_term_months": 36,
            "is_further_contract": True,
            "existing_unexpired_months": 10,
            "months_before_expiry": 10,
            "pursuant_to_existing_right": True,
        },
    ],
)
def test_lean_parity_edge_cases(lean_bin: Path, inp: dict[str, Any]) -> None:
    _assert_parity(lean_bin, inp)


@pytest.mark.parametrize(
    "bad_date",
    [
        " 2026-06-01",
        "2026-06-01 ",
        "2026-6-1",
        "2026-02-30",
        "1899-12-31",
        "2101-01-01",
        "2026/06/01",
    ],
)
def test_lean_and_python_reject_noncanonical_dates(lean_bin: Path, bad_date: str) -> None:
    payload = {
        "mode": "loss_of_office_s521_s525",
        "transaction_date": bad_date,
        "transaction_amount_cents": 1000,
    }
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, payload)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode != 0
    err = json.loads(proc.stdout)
    assert err["ok"] is False


@pytest.mark.parametrize(
    "mode",
    ["loss_of_office_s521_s525", "service_contract_s534_s535"],
)
def test_lean_and_python_reject_pre_cap622_div3_div4(lean_bin: Path, mode: str) -> None:
    payload: dict[str, Any] = {
        "mode": mode,
        "transaction_date": "2014-03-02",
    }
    if mode == "loss_of_office_s521_s525":
        payload["transaction_amount_cents"] = 1000
    else:
        payload["guaranteed_term_months"] = 24
    with pytest.raises(ValueError):
        execute_tool(TOOL_NAME, payload)
    proc = subprocess.run(
        [str(lean_bin), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode != 0
    err = json.loads(proc.stdout)
    assert err["ok"] is False


@pytest.mark.parametrize("bad_nat", ["00", "01", "0123"])
def test_lean_rejects_leading_zero_integers(lean_bin: Path, bad_nat: str) -> None:
    args = _to_cli_args(
        {
            "mode": "loss_of_office_s521_s525",
            "transaction_date": "2026-06-01",
            "transaction_amount_cents": 1000,
        }
    )
    args[7] = bad_nat
    proc = subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode != 0
    err = json.loads(proc.stdout)
    assert err["ok"] is False
