"""Python-vs-Lean 4.36.0 differential parity for Cap. 128 & Cap. 128B land registration (#328)."""

from __future__ import annotations

import json
import os
import random
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import (
    GENERAL_PROPERTY,
    KERNEL_CHECKED_EXAMPLE,
    LEAN_THEOREM_KINDS,
)
from hk_rules_mcp.mcp_server import execute_tool, load_holiday_coverage_years, load_holidays
from hk_rules_mcp.rules.cap128_land_registration import (
    FEE_LEAN_THEOREMS,
    PRIORITY_LEAN_THEOREMS,
    WITHHELD_FEE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_land_registration_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap128_land_registration.json"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "notes",
    "month_note",
    "scope_note",
}

DEED, JUDGMENT, CHARGE, LIS = (
    "deed_or_other_instrument",
    "judgment_or_order",
    "charging_order",
    "lis_pendens",
)
ITEM_1, AGREEMENT, LEASE, COVENANT, OTHER, TRANSFER, RETURNED = (
    "transfer_mortgage_or_release",
    "agreement_for_sale_or_mortgage",
    "lease",
    "deed_of_mutual_covenant",
    "court_probate_or_other",
    "transfer_of_mortgages",
    "withheld_document_returned",
)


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
    if mode == "priority":
        holidays = sorted(load_holidays())
        covered = sorted(load_holiday_coverage_years())
        hol_csv = ",".join(holidays) if holidays else "-"
        cov_csv = ",".join(str(y) for y in covered) if covered else "-"
        docs = payload["documents"]
        args = [
            "cap128-land-registration",
            "priority",
            payload.get("assessment_date", "-"),
            hol_csv,
            cov_csv,
            str(len(docs)),
        ]
        for doc in docs:
            later = doc.get("later_registration_dates", [])
            args.extend([
                doc["type"],
                doc.get("document_date", "-"),
                doc.get("registration_date", "-"),
                ",".join(later) if later else "-",
            ])
        return args
    if mode == "fee":
        return [
            "cap128-land-registration",
            "fee",
            payload["registration_type"],
            payload["received_date"],
            _b(payload["received_after_1_30_pm"]) if "received_after_1_30_pm" in payload else "-",
            str(payload["consideration_cents"]) if "consideration_cents" in payload else "-",
            _b(payload["no_or_nominal_consideration"]) if "no_or_nominal_consideration" in payload else "-",
            str(payload["property_value_cents"]) if "property_value_cents" in payload else "-",
            str(payload["property_units"]) if "property_units" in payload else "-",
            str(payload["mortgages_transferred"]) if "mortgages_transferred" in payload else "-",
            payload.get("collected_date", "-"),
        ]
    raise ValueError(f"Unsupported mode: {mode}")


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


def _assert_parity(lean_bin: Path, payload: dict[str, Any], label: str) -> dict[str, Any]:
    py_res = execute_tool(TOOL, payload)
    proc = _run_lean(lean_bin, _payload_to_cli_args(payload))
    assert proc.returncode == 0, f"{label}: Lean failed rc={proc.returncode} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    lean_res = json.loads(proc.stdout)
    py_cmp = _strip_python_only(py_res)
    lean_cmp = _strip_python_only(lean_res)
    assert lean_cmp == py_cmp, f"{label}: mismatch\nLean:   {lean_cmp}\nPython: {py_cmp}"
    if py_res["verification_tier"] == "tier3_lean4_proved":
        assert py_res["lean_theorems"]
        assert py_res.get("lean_theorem_kinds")
    else:
        assert py_res["verification_tier"] == "tier1_official_vectors"
        assert py_res["lean_theorems"] == []
        assert not py_res.get("lean_theorem_kinds")
    return py_res


def _assert_lean_reject(lean_bin: Path, args: list[str], label: str) -> None:
    proc = _run_lean(lean_bin, args)
    assert proc.returncode == 1, f"{label}: expected rc=1, got {proc.returncode} stdout={proc.stdout!r}"
    body = json.loads(proc.stdout)
    assert body["ok"] is False, f"{label}: expected ok=false, got {body!r}"


def _doc(kind: str, made: str | None = None, reg: str | None = None, *later: str) -> dict[str, Any]:
    d: dict[str, Any] = {"type": kind}
    if made is not None:
        d["document_date"] = made
    if reg is not None:
        d["registration_date"] = reg
    if later:
        d["later_registration_dates"] = list(later)
    return d


def _shift(iso: str, days: int) -> str:
    return (date.fromisoformat(iso) + timedelta(days=days)).isoformat()


def test_theorem_kinds_registered() -> None:
    all_theorems = (*PRIORITY_LEAN_THEOREMS, *FEE_LEAN_THEOREMS, *WITHHELD_FEE_LEAN_THEOREMS)
    assert len(all_theorems) == 19
    cutoff_fq = "HKRules.Rules.Cap128.LandRegistration.cap128b_phase_cutoff_order"
    for fq in all_theorems:
        expected = KERNEL_CHECKED_EXAMPLE if fq == cutoff_fq else GENERAL_PROPERTY
        assert LEAN_THEOREM_KINDS.get(fq) == expected, f"Expected {expected} for {fq}"


def test_all_suite_vectors_parity(lean_bin: Path) -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) == 27
    for v in vectors:
        _assert_parity(lean_bin, v["input"], v["id"])


def test_priority_stepdown_modes_parity(lean_bin: Path) -> None:
    cases = [
        # doubtful: month ends on Sunday / public holiday
        ("doubtful_sunday", {"mode": "priority", "documents": [_doc(DEED, "2026-02-15", "2026-03-16"), _doc(DEED, "2026-03-02", "2026-03-10")]}),
        ("doubtful_easter", {"mode": "priority", "documents": [_doc(JUDGMENT, "2026-03-06", "2026-04-08"), _doc(DEED, "2026-03-20", "2026-03-25")]}),
        # unchecked: <= 7 days late in uncovered year
        ("unchecked_1d", {"mode": "priority", "documents": [_doc(DEED, "2030-05-07", "2030-06-08")]}),
        ("unchecked_7d", {"mode": "priority", "documents": [_doc(DEED, "2030-05-07", "2030-06-14")]}),
        # aged: 5-year registration reached end
        ("aged_lapsed", {"mode": "priority", "documents": [_doc(CHARGE, None, "2020-03-02")], "assessment_date": "2025-03-02"}),
        # overtaken: earlier deed behind court document
        ("overtaken_unreg", {"mode": "priority", "documents": [_doc(DEED, "2026-01-05"), _doc(CHARGE, None, "2026-02-10")]}),
        ("overtaken_late", {"mode": "priority", "documents": [_doc(DEED, "2026-01-05", "2026-02-20"), _doc(CHARGE, None, "2026-02-10")]}),
        # exposed: two late deeds where earlier was not registered at later's date
        ("exposed_late", {"mode": "priority", "documents": [_doc(DEED, "2026-01-05", "2026-02-20"), _doc(DEED, "2026-02-02", "2026-03-20")]}),
        # cycle (order_between_pairs) + extended cycle
        ("cycle_order", {"mode": "priority", "documents": [_doc(CHARGE, None, "2000-01-03", "2010-01-04"), _doc(CHARGE, None, "2003-01-03", "2007-12-03"), _doc(DEED, "2007-01-05", "2007-01-10")]}),
        ("cycle_extended", {"mode": "priority", "documents": [_doc(JUDGMENT, "2026-03-06", "2026-04-08"), _doc(JUDGMENT, "2021-03-10", "2021-03-10"), _doc(DEED, "2026-04-04", "2026-04-09")]}),
    ]
    for label, payload in cases:
        res = _assert_parity(lean_bin, payload, label)
        assert res["verification_tier"] == "tier1_official_vectors", label
        assert res["lean_theorems"] == [], label
        assert not res.get("lean_theorem_kinds"), label

    # 8 days late in uncovered year stays Tier 3
    res_8d = _assert_parity(lean_bin, {"mode": "priority", "documents": [_doc(DEED, "2030-05-07", "2030-06-15")]}, "covered_8d_late")
    assert res_8d["verification_tier"] == "tier3_lean4_proved"


def test_fee_boundary_and_cutoff_sweeps_parity(lean_bin: Path) -> None:
    # Phase cutoffs and 1.30 p.m. eve shifts
    for day in ("1997-07-01", "2025-07-15", "2025-07-16", "2026-06-30", "2026-07-01", "2027-06-30", "2027-07-01", "2027-10-03", "2027-10-04", "2099-12-31"):
        for after130 in (False, True):
            for amt in (10_000, 74_999_999, 75_000_000, 75_000_001):
                _assert_parity(
                    lean_bin,
                    {"mode": "fee", "registration_type": ITEM_1, "received_date": day, "received_after_1_30_pm": after130, "consideration_cents": amt},
                    f"item1-{day}-{after130}-{amt}",
                )
            for nom_extra in ({}, {"property_value_cents": 75_000_000}, {"property_value_cents": 75_000_001}):
                _assert_parity(
                    lean_bin,
                    {"mode": "fee", "registration_type": ITEM_1, "received_date": day, "received_after_1_30_pm": after130, "no_or_nominal_consideration": True, **nom_extra},
                    f"item1-nom-{day}-{after130}-{nom_extra}",
                )
            for flat_kind in (AGREEMENT, LEASE, OTHER):
                _assert_parity(
                    lean_bin,
                    {"mode": "fee", "registration_type": flat_kind, "received_date": day, "received_after_1_30_pm": after130},
                    f"{flat_kind}-{day}-{after130}",
                )
        for units in (1, 10, 11, 1_000_000):
            _assert_parity(
                lean_bin,
                {"mode": "fee", "registration_type": COVENANT, "received_date": day, "property_units": units},
                f"item4-{day}-{units}",
            )
        for mort in (1, 100, 101, 200, 201, 1_000_000):
            _assert_parity(
                lean_bin,
                {"mode": "fee", "registration_type": TRANSFER, "received_date": day, "mortgages_transferred": mort},
                f"item6-{day}-{mort}",
            )

    # Item 7 28-day cliffs (Tier 3 vs Tier 1 step-down)
    for days in (0, 27, 28, 29, 55, 56, 57, 84):
        res = _assert_parity(
            lean_bin,
            {"mode": "fee", "registration_type": RETURNED, "received_date": _shift("2025-06-20", days), "collected_date": "2025-06-20"},
            f"item7-{days}",
        )
        expected_tier = "tier1_official_vectors" if (days > 0 and days % 28 == 0) else "tier3_lean4_proved"
        assert res["verification_tier"] == expected_tier


def test_randomized_differential_fuzz(lean_bin: Path) -> None:
    rng = random.Random(328)
    for i in range(60):
        docs = []
        max_d = date(2005, 1, 1)
        for _ in range(rng.randint(1, 5)):
            kind = rng.choice([DEED, JUDGMENT, CHARGE, LIS])
            start_ord = date(2015, 1, 1).toordinal() + rng.randint(0, 5000)
            made = date.fromordinal(start_ord)
            reg_opt = None if rng.random() < 0.15 else date.fromordinal(start_ord + rng.choice([0, 1, 28, 29, 30, 31, 32, 35, 100]))
            later: list[str] = []
            if reg_opt is not None and kind != DEED and rng.random() < 0.4:
                cur = reg_opt
                for _ in range(rng.randint(1, 3)):
                    cur = date.fromordinal(cur.toordinal() + rng.randint(1, 2200))
                    if cur.year <= 2095:
                        later.append(cur.isoformat())
            d_obj = _doc(
                kind,
                None if (kind in (CHARGE, LIS) and rng.random() < 0.5) else made.isoformat(),
                None if reg_opt is None else reg_opt.isoformat(),
                *later,
            )
            docs.append(d_obj)
            for ds in [d_obj.get("document_date"), d_obj.get("registration_date"), *later]:
                if ds:
                    max_d = max(max_d, date.fromisoformat(ds))
        payload: dict[str, Any] = {"mode": "priority", "documents": docs}
        if rng.random() < 0.5:
            as_of = date.fromordinal(min(date(2099, 12, 31).toordinal(), max_d.toordinal() + rng.randint(0, 2500)))
            payload["assessment_date"] = as_of.isoformat()
        _assert_parity(lean_bin, payload, f"fuzz-priority-{i}")

    for i in range(40):
        day = date.fromordinal(date(1997, 7, 1).toordinal() + rng.randint(0, 15000)).isoformat()
        kind = rng.choice([ITEM_1, AGREEMENT, LEASE, COVENANT, OTHER, TRANSFER, RETURNED])
        payload = {"mode": "fee", "registration_type": kind, "received_date": day}
        if kind == RETURNED:
            if day < "2005-02-12":
                day = "2026-06-01"
                payload["received_date"] = day
            coll_ord = max(date(2005, 2, 12).toordinal(), date.fromisoformat(day).toordinal() - rng.randint(0, 200))
            payload["collected_date"] = date.fromordinal(coll_ord).isoformat()
        else:
            if rng.random() < 0.5:
                payload["received_after_1_30_pm"] = rng.choice([False, True])
            if kind == ITEM_1:
                if rng.random() < 0.4:
                    payload["no_or_nominal_consideration"] = True
                    if rng.random() < 0.6:
                        payload["property_value_cents"] = rng.choice([0, 75_000_000, 75_000_001, 500_000_000])
                else:
                    payload["consideration_cents"] = rng.choice([10_000, 74_999_999, 75_000_000, 75_000_001, 10**13])
            elif kind == COVENANT:
                payload["property_units"] = rng.choice([1, 10, 11, 500, 1_000_000])
            elif kind == TRANSFER:
                payload["mortgages_transferred"] = rng.choice([1, 100, 101, 200, 1_000_000])
        _assert_parity(lean_bin, payload, f"fuzz-fee-{i}")


def test_strict_negative_parity(lean_bin: Path) -> None:
    # Python rejections matching Lean CLI rejections
    bad_payloads = [
        {"mode": "priority", "documents": [_doc(DEED, "2026-6-1")]},
        {"mode": "priority", "documents": [_doc(DEED, " 2026-06-01")]},
        {"mode": "priority", "documents": [_doc(DEED, "2026-02-30")]},
        {"mode": "priority", "documents": [_doc(DEED, "1981-06-07")]},
        {"mode": "priority", "documents": [_doc(DEED, "2100-01-01")]},
        {"mode": "priority", "documents": [_doc(DEED, "2026-02-02", "2026-02-01")]},
        {"mode": "priority", "documents": [_doc(CHARGE, None, "2020-01-10", "2020-01-10")]},
        {"mode": "priority", "documents": [_doc(DEED, "2020-01-10", "2020-01-11", "2024-01-10")]},
        {"mode": "priority", "documents": [_doc(CHARGE)] * 21},
        {"mode": "priority", "documents": [_doc(CHARGE, None, "2020-01-10", *["2024-01-10"] * 21)]},
        {"mode": "priority", "documents": [_doc(CHARGE, None, "2026-01-05")], "assessment_date": "2026-01-04"},
        {"mode": "priority", "documents": [_doc(CHARGE, None, "2026-01-05")], "assessment_date": " 2026-06-01"},
        {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-06-01", "consideration_cents": 9_999},
        {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-06-01", "consideration_cents": 10**13 + 1},
        {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-06-01", "consideration_cents": 10_000, "no_or_nominal_consideration": True},
        {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-06-01", "no_or_nominal_consideration": False},
        {"mode": "fee", "registration_type": ITEM_1, "received_date": "2026-06-01", "consideration_cents": 10_000, "property_value_cents": 1},
        {"mode": "fee", "registration_type": RETURNED, "received_date": "2026-06-01", "collected_date": "2026-06-02"},
        {"mode": "fee", "registration_type": RETURNED, "received_date": "2026-06-01", "collected_date": "2005-02-11"},
        {"mode": "fee", "registration_type": RETURNED, "received_date": "2026-06-01", "collected_date": "2026-05-01", "received_after_1_30_pm": True},
        {"mode": "fee", "registration_type": COVENANT, "received_date": "2026-06-01", "property_units": 0},
        {"mode": "fee", "registration_type": TRANSFER, "received_date": "2026-06-01", "mortgages_transferred": 1_000_001},
        {"mode": "fee", "registration_type": LEASE, "received_date": "1997-06-30"},
    ]
    for i, payload in enumerate(bad_payloads):
        with pytest.raises(ValueError):
            execute_tool(TOOL, payload)
        _assert_lean_reject(lean_bin, _payload_to_cli_args(payload), f"bad-payload-{i}")

    # Direct Lean CLI strict parser rejections (whitespace, "none" sentinel, bad arity, padded "-")
    strict_cli_bad = [
        ("bad_arity_empty", ["cap128-land-registration"]),
        ("bad_mode", ["cap128-land-registration", "other"]),
        ("bad_arity_fee", ["cap128-land-registration", "fee", LEASE, "2026-06-01"]),
        ("bad_arity_priority", ["cap128-land-registration", "priority", "-", "-", "-", "1", DEED, "2026-06-01"]),
        ("padded_date_req", ["cap128-land-registration", "fee", LEASE, " 2026-06-01", "-", "-", "-", "-", "-", "-", "-"]),
        ("padded_date_opt", ["cap128-land-registration", "priority", " 2026-06-01", "-", "-", "1", CHARGE, "-", "-", "-"]),
        ("none_sentinel_opt", ["cap128-land-registration", "priority", "none", "-", "-", "1", CHARGE, "-", "-", "-"]),
        ("padded_dash_left", ["cap128-land-registration", "priority", " -", "-", "-", "1", CHARGE, "-", "-", "-"]),
        ("padded_dash_right", ["cap128-land-registration", "priority", "- ", "-", "-", "1", CHARGE, "-", "-", "-"]),
        ("none_sentinel_fee", ["cap128-land-registration", "fee", LEASE, "2026-06-01", "none", "-", "-", "-", "-", "-", "-"]),
        ("padded_bool", ["cap128-land-registration", "fee", LEASE, "2026-06-01", " true", "-", "-", "-", "-", "-", "-"]),
        ("padded_int", ["cap128-land-registration", "fee", COVENANT, "2026-06-01", "-", "-", "-", "-", " 10", "-", "-"]),
        ("leading_zero_units", ["cap128-land-registration", "fee", COVENANT, "2026-06-01", "-", "-", "-", "-", "010", "-", "-"]),
        ("leading_zero_zero", ["cap128-land-registration", "fee", ITEM_1, "2026-06-01", "-", "-", "true", "00", "-", "-", "-"]),
        ("leading_zero_doc_count", ["cap128-land-registration", "priority", "-", "-", "-", "01", CHARGE, "-", "-", "-"]),
        ("padded_enum", ["cap128-land-registration", "fee", " lease", "2026-06-01", "-", "-", "-", "-", "-", "-", "-"]),
        ("trailing_priority", ["cap128-land-registration", "priority", "-", "-", "-", "1", CHARGE, "-", "-", "-", "extra"]),
        ("bad_doc_count", ["cap128-land-registration", "priority", "-", "-", "-", "0"]),
        ("bad_year_len", ["cap128-land-registration", "priority", "-", "-", "26", "1", CHARGE, "-", "-", "-"]),
        ("bad_hol_csv", ["cap128-land-registration", "priority", "-", "2026-1-1", "-", "1", CHARGE, "-", "-", "-"]),
    ]
    for label, args in strict_cli_bad:
        _assert_lean_reject(lean_bin, args, label)
