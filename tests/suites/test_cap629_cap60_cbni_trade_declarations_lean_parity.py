"""Python-vs-Lean 4.36.0 differential parity for Cap. 629 CBNI & Cap. 60E trade declarations."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap629_cap60_cbni_trade_declarations import (
    CBNI_LEAN_THEOREMS,
    CROSSING_MODES,
    DECLARATION_TYPES,
    TOOL,
    TRADE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap629_cap60_cbni_trade_declarations.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "notes",
    "scope_note",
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


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    if mode == "cbni_cap629":
        return [
            "cap629-cbni-trade",
            "cbni_cap629",
            payload["crossing_date"],
            payload["crossing_mode"],
            str(payload["total_cbni_cents"]),
            str(payload.get("traveller_age_years", 18)),
            _b(bool(payload.get("accompanied_by_adult", False))),
            _b(bool(payload.get("customs_officer_requested_disclosure", True))),
            _b(bool(payload.get("declared_or_disclosed", True))),
            _b(bool(payload.get("made_false_declaration", False))),
            _b(bool(payload.get("is_first_time_cbni_breach", True))),
            _b(bool(payload.get("no_prior_ml_tf_conviction", True))),
            _b(bool(payload.get("suspected_crime_or_terrorist_property", False))),
        ]
    hols = payload.get("holidays", [])
    weath = payload.get("severe_weather_days", [])
    return [
        "cap629-cbni-trade",
        "trade_cap60e",
        payload["movement_date"],
        payload["lodgement_date"],
        payload["declaration_type"],
        str(payload["goods_value_cents"]),
        ",".join(hols) if hols else "-",
        ",".join(weath) if weath else "-",
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"Lean failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    py_cmp = {k: v for k, v in py_res.items() if k not in PYTHON_ONLY_KEYS}
    assert lean_res == py_cmp, f"Mismatch for {payload}:\nPY={py_cmp}\nLEAN={lean_res}"


def test_theorem_kinds_are_general_property() -> None:
    for thm in (*CBNI_LEAN_THEOREMS, *TRADE_LEAN_THEOREMS):
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, f"{thm} must be general_property"


def test_vector_parity(lean_bin: Path) -> None:
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_cbni_boundary_matrix_parity(lean_bin: Path) -> None:
    for d in ("2018-07-15", "2018-07-16", "2026-06-01"):
        for cm in CROSSING_MODES:
            for amt in (0, 12_000_000, 12_000_001):
                _assert_parity(
                    lean_bin,
                    {
                        "mode": "cbni_cap629",
                        "crossing_date": d,
                        "crossing_mode": cm,
                        "total_cbni_cents": amt,
                        "traveller_age_years": 15,
                        "accompanied_by_adult": True,
                        "declared_or_disclosed": False,
                    },
                )


def test_trade_boundary_matrix_parity(lean_bin: Path) -> None:
    _assert_parity(
        lean_bin,
        {
            "mode": "trade_cap60e",
            "movement_date": "2010-01-01",
            "lodgement_date": "2010-01-10",
            "declaration_type": "non_food_import",
            "goods_value_cents": 10_000_000,
        },
    )
    _assert_parity(
        lean_bin,
        {
            "mode": "trade_cap60e",
            "movement_date": "2012-08-01",
            "lodgement_date": "2012-08-10",
            "declaration_type": "non_food_import",
            "goods_value_cents": 10_000_000,
        },
    )
    _assert_parity(
        lean_bin,
        {
            "mode": "trade_cap60e",
            "movement_date": "2026-01-15",
            "lodgement_date": "2026-03-03",
            "declaration_type": "non_food_import",
            "goods_value_cents": 10_000_000,
            "holidays": ["2026-03-02"],
        },
    )
    for mov, lodge in [
        ("2018-07-31", "2018-08-05"),
        ("2018-08-01", "2018-08-10"),
        ("2026-01-10", "2026-01-24"),
        ("2026-01-10", "2026-01-25"),
        ("2026-01-10", "2026-02-24"),
        ("2026-01-10", "2026-02-25"),
        ("2026-01-10", "2026-03-24"),
        ("2026-01-10", "2026-03-25"),
        ("2026-01-31", "2026-03-14"),
    ]:
        for dt_name in DECLARATION_TYPES:
            for val in (0, 2_000_000, 2_000_001, 4_600_000, 4_600_001, 164_400_001):
                _assert_parity(
                    lean_bin,
                    {
                        "mode": "trade_cap60e",
                        "movement_date": mov,
                        "lodgement_date": lodge,
                        "declaration_type": dt_name,
                        "goods_value_cents": val,
                    },
                )


def test_cli_strict_rejects_bad_tokens(lean_bin: Path) -> None:
    bad_arg_lists = [
        ["cap629-cbni-trade", "cbni_cap629", " 2026-06-01", "arrival_control_point", "100", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-06-01 ", "arrival_control_point", "100", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "\u00a02026-06-01", "arrival_control_point", "100", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-02-30", "arrival_control_point", "100", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-06-01", "arrival_control_point", "01", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-06-01", "arrival_control_point", "00", "18", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-06-01", "arrival_control_point", "100", "018", "false", "true", "true", "false", "true", "true", "false"],
        ["cap629-cbni-trade", "trade_cap60e", "2026-06-01", "2026-05-31", "non_food_import", "100", "-", "-"],
        ["cap629-cbni-trade", "trade_cap60e", "2026-06-01", "2026-06-10", "non_food_import", "0100", "-", "-"],
        ["cap629-cbni-trade", "trade_cap60e", "2026-06-01", "2026-06-10\u2003", "non_food_import", "100", "-", "-"],
        ["cap629-cbni-trade", "cbni_cap629", "2026-06-01", "departure_control_point", "20000000", "25", "false", "false", "false", "true", "true", "true", "false"],
        ["cap629-cbni-trade", "trade_cap60e", "2026-06-01", "2026-06-10", "non_food_import", "100", "2026-06-15 ", "-"],
    ]
    for args in bad_arg_lists:
        proc = _run_lean(lean_bin, args)
        assert proc.returncode != 0, f"Expected Lean CLI failure for {args}, got {proc.stdout}"
        data = json.loads(proc.stdout)
        assert data["ok"] is False
