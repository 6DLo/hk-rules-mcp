"""Python-vs-Lean 4.36.0 differential parity for Cap. 6 & Cap. 32 insolvency (#188)."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap6_cap32_insolvency import (
    CLAWBACK_LEAN_THEOREMS,
    DISCHARGE_LEAN_THEOREMS,
    PETITION_LEAN_THEOREMS,
    SUBROGATION_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_insolvency_gates_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap6_cap32_insolvency.json"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}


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
    return "1" if v else "0"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "petition_demand":
        left = _b(payload["left_at_registered_office"]) if "left_at_registered_office" in payload else "-"
        return [
            "cap6-cap32-insolvency",
            "petition_demand",
            payload["petition_type"],
            str(payload["debt_cents"]),
            _b(payload["debt_liquidated_and_unsecured"]),
            _b(payload["bona_fide_disputed"]),
            str(payload["days_since_service"]),
            left,
            str(payload["estimated_assets_cents"]),
        ]
    if mode == "discharge":
        comp = payload.get("compliance_date", "-")
        return [
            "cap6-cap32-insolvency",
            "discharge",
            payload["bankruptcy_order_date"],
            _b(payload["is_repeat_bankrupt"]),
            str(payload["extension_years"]),
            _b(payload["non_commencement_order"]),
            comp,
        ]
    if mode == "clawback":
        return [
            "cap6-cap32-insolvency",
            "clawback",
            payload["regime"],
            payload["transaction_type"],
            _b(payload["is_associate_or_connected"]),
            str(payload["months_before_commencement"]),
            _b(payload["insolvent_at_or_by_transaction"]),
        ]
    return [
        "cap6-cap32-insolvency",
        "s265_pwif_subrogation",
        payload["termination_date"],
        str(payload["one_month_wages_cents"]),
        str(payload["arrears_wages_within_4m_cents"]),
        str(payload["wilon_owed_cents"]),
        str(payload["severance_owed_cents"]),
    ]


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_clean = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_clean


def test_all_exported_theorems_are_general_property() -> None:
    all_theorems = (
        PETITION_LEAN_THEOREMS
        + DISCHARGE_LEAN_THEOREMS
        + CLAWBACK_LEAN_THEOREMS
        + SUBROGATION_LEAN_THEOREMS
    )
    assert len(all_theorems) == 12
    for fqn in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_boundary_cliffs_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "mode": "petition_demand",
            "petition_type": "corporate_winding_up",
            "debt_cents": 999_999,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 20,
            "left_at_registered_office": False,
            "estimated_assets_cents": 20_000_001,
        },
        {
            "mode": "petition_demand",
            "petition_type": "creditor_bankruptcy",
            "debt_cents": 1_000_000,
            "debt_liquidated_and_unsecured": True,
            "bona_fide_disputed": False,
            "days_since_service": 21,
            "estimated_assets_cents": 20_000_000,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2016-10-31",
            "is_repeat_bankrupt": True,
            "extension_years": 3,
            "non_commencement_order": False,
        },
        {
            "mode": "discharge",
            "bankruptcy_order_date": "2024-02-29",
            "is_repeat_bankrupt": True,
            "extension_years": 0,
            "non_commencement_order": True,
            "compliance_date": "2024-03-01",
        },
        {
            "mode": "clawback",
            "regime": "personal_cap6",
            "transaction_type": "unfair_preference",
            "is_associate_or_connected": False,
            "months_before_commencement": 6,
            "insolvent_at_or_by_transaction": False,
        },
        {
            "mode": "clawback",
            "regime": "corporate_cap32",
            "transaction_type": "transaction_at_undervalue",
            "is_associate_or_connected": True,
            "months_before_commencement": 60,
            "insolvent_at_or_by_transaction": True,
        },
        {
            "mode": "s265_pwif_subrogation",
            "termination_date": "2022-06-16",
            "one_month_wages_cents": 3_000_000,
            "arrears_wages_within_4m_cents": 5_000_000,
            "wilon_owed_cents": 3_000_000,
            "severance_owed_cents": 40_000_000,
        },
        {
            "mode": "s265_pwif_subrogation",
            "termination_date": "2022-06-17",
            "one_month_wages_cents": 1_000_000,
            "arrears_wages_within_4m_cents": 800_001,
            "wilon_owed_cents": 200_001,
            "severance_owed_cents": 800_001,
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_randomized_differential_parity(lean_bin: Path) -> None:
    rng = random.Random(188)
    for _ in range(25):
        pt = rng.choice(["creditor_bankruptcy", "debtor_bankruptcy", "corporate_winding_up"])
        p: dict[str, Any] = {
            "mode": "petition_demand",
            "petition_type": pt,
            "debt_cents": rng.choice([0, 999_999, 1_000_000, rng.randint(0, 50_000_000)]),
            "debt_liquidated_and_unsecured": rng.choice([True, False]),
            "bona_fide_disputed": rng.choice([True, False]),
            "days_since_service": rng.choice([0, 20, 21, rng.randint(0, 100)]),
            "estimated_assets_cents": rng.choice([0, 20_000_000, 20_000_001, rng.randint(0, 40_000_000)]),
        }
        if pt == "corporate_winding_up":
            p["left_at_registered_office"] = rng.choice([True, False])
        _assert_parity(lean_bin, p)

        is_rep = rng.choice([True, False])
        year = rng.randint(2010, 2028)
        month = rng.randint(1, 12)
        day = rng.randint(1, 28)
        order = dt.date(year, month, day)
        nco = (order >= dt.date(2016, 11, 1)) and rng.choice([True, False])
        d_payload: dict[str, Any] = {
            "mode": "discharge",
            "bankruptcy_order_date": order.isoformat(),
            "is_repeat_bankrupt": is_rep,
            "extension_years": rng.randint(0, 3 if is_rep else 4),
            "non_commencement_order": nco,
        }
        if nco and rng.choice([True, False]):
            d_payload["compliance_date"] = (order + dt.timedelta(days=rng.randint(0, 400))).isoformat()
        _assert_parity(lean_bin, d_payload)

        _assert_parity(
            lean_bin,
            {
                "mode": "clawback",
                "regime": rng.choice(["corporate_cap32", "personal_cap6"]),
                "transaction_type": rng.choice(["unfair_preference", "transaction_at_undervalue"]),
                "is_associate_or_connected": rng.choice([True, False]),
                "months_before_commencement": rng.choice([0, 6, 7, 24, 25, 60, 61, rng.randint(0, 120)]),
                "insolvent_at_or_by_transaction": rng.choice([True, False]),
            },
        )

        term = dt.date(rng.randint(2020, 2027), rng.randint(1, 12), rng.randint(1, 28))
        _assert_parity(
            lean_bin,
            {
                "mode": "s265_pwif_subrogation",
                "termination_date": term.isoformat(),
                "one_month_wages_cents": rng.randint(0, 12_000_000),
                "arrears_wages_within_4m_cents": rng.randint(0, 15_000_000),
                "wilon_owed_cents": rng.randint(0, 10_000_000),
                "severance_owed_cents": rng.randint(0, 45_000_000),
            },
        )


@pytest.mark.parametrize(
    "cli_args",
    [
        ["cap6-cap32-insolvency", "bad_mode"],
        ["cap6-cap32-insolvency", "petition_demand", "creditor_bankruptcy", "1000000", "1", "0", "21", "1", "0"],
        ["cap6-cap32-insolvency", "petition_demand", "corporate_winding_up", "1000000", "1", "0", "21", "-", "0"],
        ["cap6-cap32-insolvency", "petition_demand", "corporate_winding_up", "1000000000000001", "1", "0", "21", "1", "0"],
        ["cap6-cap32-insolvency", "discharge", "2016-10-31", "0", "0", "1", "-"],
        ["cap6-cap32-insolvency", "discharge", "2025-01-01", "1", "4", "0", "-"],
        ["cap6-cap32-insolvency", "discharge", "2025-05-01", "0", "0", "1", "2025-04-30"],
        ["cap6-cap32-insolvency", "discharge", "2025-05-01", "0", "0", "0", "2025-05-02"],
        ["cap6-cap32-insolvency", "clawback", "bad_reg", "unfair_preference", "0", "6", "1"],
        ["cap6-cap32-insolvency", "s265_pwif_subrogation", "1899-01-01", "0", "0", "0", "0"],
        ["cap6-cap32-insolvency", "s265_pwif_subrogation", "2025-03-21", "-1", "0", "0", "0"],
    ],
)
def test_invalid_cli_inputs_rejected(lean_bin: Path, cli_args: list[str]) -> None:
    proc = subprocess.run([str(lean_bin), *cli_args], capture_output=True, text=True, check=False)
    assert proc.returncode != 0
    err_doc = json.loads(proc.stdout)
    assert err_doc["ok"] is False
