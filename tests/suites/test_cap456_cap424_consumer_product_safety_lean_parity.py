"""Python-vs-Lean 4.36.0 differential parity for Cap. 456 / Cap. 424 Consumer Product Safety (#422)."""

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
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap456_cap424_consumer_product_safety import (
    LEAN_THEOREMS,
    NOTICE_TYPES,
    REGIMES,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap456_cap424_safety_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap456_cap424_consumer_product_safety.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}
_SORTED_HOLIDAYS = sorted(load_holidays())
_HOLIDAY_CSV = ",".join(_SORTED_HOLIDAYS) if _SORTED_HOLIDAYS else "-"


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


def _b(v: bool | None) -> str:
    if v is None:
        return "-"
    return "true" if v else "false"


def _i(v: int | None) -> str:
    if v is None:
        return "-"
    return str(v)


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "cap456-cap424-safety",
        payload["assessment_date"],
        payload["regime"],
        _b(payload["is_repeat_conviction"]),
        str(payload.get("continuing_offence_days", 0)),
        _b(payload["has_safety_warning"]),
        _b(payload.get("warning_has_english")),
        _b(payload.get("warning_has_chinese")),
        _b(payload.get("warning_legible_conspicuous")),
        _b(payload.get("has_identification_marking")),
        _b(payload.get("identification_has_hk_address")),
        _b(payload.get("child_under_4_designated_product")),
        _i(payload.get("plasticized_material_weight_mg")),
        _i(payload.get("class1_phthalate_weight_mg")),
        _i(payload.get("class2_phthalate_weight_mg")),
        _b(payload.get("can_be_mouthed")),
        payload.get("notice_type", "none"),
        payload.get("notice_date", "-"),
        payload.get("appeal_filing_date", "-"),
        _i(payload.get("prohibition_duration_months")),
        _HOLIDAY_CSV,
    ]


def _run_lean(lean_bin: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(lean_bin), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def _strip_python_only(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_python_only(v) for k, v in obj.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(obj, list):
        return [_strip_python_only(x) for x in obj]
    return obj


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_python_only(py_res)
    lean_cmp = _strip_python_only(lean_res)
    if py_res.get("holiday_coverage_complete") is False:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert lean_res["verification_tier"] == "tier3_lean4_proved"
        py_cmp.pop("verification_tier", None)
        lean_cmp.pop("verification_tier", None)
    assert py_cmp == lean_cmp, f"{label} mismatch:\nPY  : {py_cmp}\nLEAN: {lean_cmp}"


def test_cap456_cap424_lean_theorem_kinds() -> None:
    assert len(LEAN_THEOREMS) == 14
    for thm in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(thm) == GENERAL_PROPERTY, f"Missing/non-general theorem kind for {thm}"


def test_cap456_cap424_vectors_lean_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"], vec["id"])


def test_cap456_cap424_randomized_lean_parity(lean_bin: Path) -> None:
    rng = random.Random(456424)
    start = date(1993, 7, 1)
    span_days = (date(2035, 12, 31) - start).days

    for idx in range(40):
        assess = start + timedelta(days=rng.randint(0, span_days))
        regime = rng.choice(REGIMES)
        has_warn = rng.choice((False, True))
        payload: dict[str, Any] = {
            "assessment_date": assess.isoformat(),
            "regime": regime,
            "is_repeat_conviction": rng.choice((False, True)),
            "continuing_offence_days": rng.choice((0, 1, 7, 30, 365)),
            "has_safety_warning": has_warn,
        }
        if has_warn:
            payload["warning_has_english"] = rng.choice((False, True))
            payload["warning_has_chinese"] = rng.choice((False, True))
            payload["warning_legible_conspicuous"] = rng.choice((False, True))
        if regime != "consumer_goods_cap456":
            if rng.choice((False, True)):
                has_id = rng.choice((False, True))
                payload["has_identification_marking"] = has_id
                if has_id:
                    payload["identification_has_hk_address"] = rng.choice((False, True))
            if rng.choice((False, True)):
                total = rng.choice((1000, 10000, 100000, 1000001))
                payload["plasticized_material_weight_mg"] = total
                if regime == "childrens_product_cap424":
                    payload["child_under_4_designated_product"] = rng.choice((False, True))
                c1_val: int | None = None
                if rng.choice((False, True)):
                    c1_val = rng.randint(0, min(total, max(1, total // 500)))
                    payload["class1_phthalate_weight_mg"] = c1_val
                if rng.choice((False, True)):
                    rem = total - (c1_val if c1_val is not None else 0)
                    payload["class2_phthalate_weight_mg"] = rng.randint(0, min(rem, max(1, total // 500)))
                    payload["can_be_mouthed"] = rng.choice((False, True))
        nt = rng.choice(NOTICE_TYPES)
        if nt != "none":
            nd = assess - timedelta(days=rng.randint(0, min(60, (assess - start).days)))
            payload["notice_type"] = nt
            payload["notice_date"] = nd.isoformat()
            if rng.choice((False, True)):
                max_span = (assess - nd).days
                fd = nd + timedelta(days=rng.randint(0, min(30, max_span)))
                payload["appeal_filing_date"] = fd.isoformat()
            if nt == "prohibition_notice" and rng.choice((False, True)):
                payload["prohibition_duration_months"] = rng.randint(1, 12)
        _assert_parity(lean_bin, payload, f"rand_{idx}")


def test_cap456_cap424_lean_rejects_bad_cli_args(lean_bin: Path) -> None:
    base = [
        "cap456-cap424-safety",
        "2026-01-01", "toy_cap424", "false", "0", "false",
        "-", "-", "-", "-", "-", "-", "-", "-", "-", "-",
        "none", "-", "-", "-", _HOLIDAY_CSV,
    ]
    # Leading zero
    bad_zero = list(base)
    bad_zero[4] = "01"
    p1 = _run_lean(lean_bin, bad_zero)
    assert p1.returncode == 1
    assert "leading zeros" in p1.stdout

    # Trailing space on date
    bad_ws = list(base)
    bad_ws[1] = "2026-01-01 "
    p2 = _run_lean(lean_bin, bad_ws)
    assert p2.returncode == 1
    assert "whitespace" in p2.stdout

    # Combined phthalate weight > plasticized_material_weight_mg
    bad_comb = list(base)
    bad_comb[12] = "100"
    bad_comb[13] = "60"
    bad_comb[14] = "50"
    bad_comb[15] = "true"
    p3 = _run_lean(lean_bin, bad_comb)
    assert p3.returncode == 1
    assert "Combined class1_phthalate_weight_mg" in p3.stdout

    # appeal_filing_date after assessment_date
    bad_appeal = list(base)
    bad_appeal[16] = "recall_notice"
    bad_appeal[17] = "2025-12-25"
    bad_appeal[18] = "2026-01-02"
    p4 = _run_lean(lean_bin, bad_appeal)
    assert p4.returncode == 1
    assert "cannot be after assessment_date" in p4.stdout

    # Pre-commencement Cap. 456 notice parity
    _assert_parity(
        lean_bin,
        {
            "assessment_date": "1996-01-01",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": False,
            "notice_type": "prohibition_notice",
            "notice_date": "1994-01-01",
            "appeal_filing_date": "1994-01-10",
            "prohibition_duration_months": 8,
        },
        "pre_commencement_cap456_notice",
    )
