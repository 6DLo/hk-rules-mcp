"""Python-vs-Lean 4.36.0 differential parity for Cap. 639 Mainland Matrimonial Enforcement (#381)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap639_mainland_matrimonial_enforcement import (
    DEFAULT_SET_ASIDE_DAYS,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_SET_ASIDE_DAYS,
    ORDER_TYPES,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}

DEFAULTS: dict[str, Any] = {
    "order_type": "status_related",
    "effective_date": "2025-01-01",
    "application_date": "2025-02-01",
    "is_effective_in_mainland": True,
    "has_non_compliance": False,
    "first_non_compliance_date": None,
    "leave_granted": False,
    "maintenance_default_cents": 0,
    "notice_served_date": None,
    "set_aside_window_days": DEFAULT_SET_ASIDE_DAYS,
    "as_of_date": None,
    "set_aside_application_pending": False,
    "set_aside_granted": False,
    "is_cap192_part_iia_claim": False,
    "minor_under_18_involved": False,
}


def _resolve_lean_bin() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override and Path(override).is_file():
        return Path(override)
    bin_dir = REPO_ROOT / ".lake" / "build" / "bin"
    candidates = (bin_dir / "hk-rules.exe", bin_dir / "hk-rules") if os.name == "nt" else (bin_dir / "hk-rules",)
    for cand in candidates:
        if cand.is_file():
            return cand
    if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
        raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing in {bin_dir}")
    return None


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    binary = _resolve_lean_bin()
    if binary is None:
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "cap639-matrimonial", *args],
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return proc.returncode, json.loads(proc.stdout)


def _fmt_arg(v: Any) -> str:
    if v is None:
        return "none"
    if isinstance(v, bool):
        return str(int(v))
    return str(v)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **case}
    assert list(merged.keys()) == list(DEFAULTS.keys())
    return [_fmt_arg(v) for v in merged.values()]


def _py_payload(case: dict[str, Any]) -> dict[str, Any]:
    merged = {k: v for k, v in {**DEFAULTS, **case}.items() if v is not None}
    return execute_tool(TOOL, merged)


def _assert_parity(binary: Path, **case: Any) -> None:
    py = _py_payload(case)
    code, lean = _run_lean(binary, _cli_args(case))
    assert code == 0, (case, lean)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case


def test_cap639_tier3_metadata() -> None:
    res = _py_payload({})
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert len(LEAN_THEOREMS) == 12
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    for fq in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS[fq] == GENERAL_PROPERTY


def test_cap639_vectors_lean_parity(lean_bin: Path) -> None:
    vec_path = REPO_ROOT / "vectors" / "suites" / "cap639_mainland_matrimonial_enforcement.json"
    vectors = json.loads(vec_path.read_text(encoding="utf-8"))["vectors"]
    for vec in vectors:
        _assert_parity(lean_bin, **vec["input"])


def test_cap639_fuzz_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(6392022)
    for _ in range(45):
        order_type = rng.choice(ORDER_TYPES)
        eff_date = rng.choice(["2022-02-14", "2022-02-15", "2023-06-01", "2024-01-10", "2025-11-01"])
        app_date = rng.choice(["2025-12-20", "2026-02-28", "2026-03-01", "2026-06-15"])
        has_nc = order_type in ("care_related", "maintenance_related") and rng.choice([True, False])
        first_nc = rng.choice(["2024-02-29", "2024-03-01", "2025-01-15"]) if has_nc else None
        if first_nc is not None and first_nc < eff_date:
            first_nc = eff_date
        maint = (
            rng.choice([0, 1, 500_000, MAX_AMOUNT_CENTS])
            if (order_type == "maintenance_related" and has_nc)
            else 0
        )
        notice = rng.choice([None, app_date, "2025-12-25" if app_date <= "2025-12-25" else app_date])
        as_of = rng.choice([None, app_date, "2026-01-08" if app_date <= "2026-01-08" else "2026-07-01", "2027-01-01"])
        if as_of is not None and notice is not None and as_of < notice:
            as_of = notice
        pend = rng.choice([True, False])
        granted = False if pend else rng.choice([True, False])
        _assert_parity(
            lean_bin,
            order_type=order_type,
            effective_date=eff_date,
            application_date=app_date,
            is_effective_in_mainland=rng.choice([True, False]),
            has_non_compliance=has_nc,
            first_non_compliance_date=first_nc,
            leave_granted=rng.choice([True, False]),
            maintenance_default_cents=maint,
            notice_served_date=notice,
            set_aside_window_days=rng.choice([1, 14, 28, MAX_SET_ASIDE_DAYS]),
            as_of_date=as_of,
            set_aside_application_pending=pend,
            set_aside_granted=granted,
            is_cap192_part_iia_claim=rng.choice([True, False]),
            minor_under_18_involved=rng.choice([True, False]),
        )


@pytest.mark.parametrize(
    ("idx", "bad_value"),
    [
        (0, "invalid_order"),
        (0, " status_related"),
        (1, " 2025-01-01"),
        (1, "2025-01-01 "),
        (1, "2025-02-29"),
        (2, "2024-12-31"),  # app < eff
        (3, "2"),
        (3, "true"),
        (7, "01"),
        (7, "-0"),
        (7, " 100"),
        (7, "100 "),
        (7, "100"),          # non-zero on status_related
        (9, "0"),
        (9, str(MAX_SET_ASIDE_DAYS + 1)),
        (10, "2025-01-31"),  # as_of < app
    ],
)
def test_cap639_cli_strict_parser_rejects_malformed(lean_bin: Path, idx: int, bad_value: str) -> None:
    args = _cli_args({})
    args[idx] = bad_value
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False


def test_cap639_cli_rejects_maintenance_default_without_non_compliance(lean_bin: Path) -> None:
    args = _cli_args({
        "order_type": "maintenance_related",
        "has_non_compliance": False,
        "maintenance_default_cents": 100,
    })
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False


def test_cap639_cli_rejects_as_of_before_notice_served(lean_bin: Path) -> None:
    args = _cli_args({
        "application_date": "2025-02-01",
        "notice_served_date": "2025-02-10",
        "as_of_date": "2025-02-01",
    })
    code, payload = _run_lean(lean_bin, args)
    assert code == 1
    assert payload["ok"] is False
