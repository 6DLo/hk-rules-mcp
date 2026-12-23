"""Python-vs-Lean 4.36.0 differential parity for the Cap. 115A Sch. 2 specified scheme visa fees (#241).

Compares the whole `hk_immd_scheme_fees_eval` receipt with `hk-rules immd-scheme-fees ...`, except the fields only the
Python tool layer adds, and the message when a check between fields fails. `_statutory_figures` works out the period and
fees separately from Schedule 2, Parts 1 and 2, by listing the days counted.
"""

from __future__ import annotations

import datetime as dt
from itertools import product
import json
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.immd_specified_scheme_fees_2025 import LEAN_THEOREMS, OUTCOMES, SCHEMES, TYPES, UNITS

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_immd_scheme_fees_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}
DAY = dt.timedelta(days=1)
# ImmD's Table 1.
SPECIFIED_SCHEMES = {"ttps", "gep", "asmtp", "qmas", "iang", "assg", "new_cies", "cies", "techtas", "vpas"}

# CLI argument order. None means that the field is not supplied.
DEFAULTS: dict[str, Any] = {
    "scheme": "ttps",
    "application_type": "ordinary_visa",
    "submission_date": "2025-02-27",
    "submission_time_hkt": None,
    "outcome": "approved",
    "dependants": 0,
    "payment_date": None,
    "fixed_period": None,
    "fixed_unit": None,
    "last_stay_date": None,
    "original_last_stay_date": None,
}


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), "immd-scheme-fees", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **case}
    assert merged.keys() == DEFAULTS.keys(), f"unknown field in {case}"
    return ["none" if v is None else str(v) for v in merged.values()]


def _statutory_figures(case: dict[str, Any]) -> dict[str, Any]:
    """Sch. 2 Pt. 1 (relevant period) and Pt. 2 items 5, 7, 14 and 25, for an input the tool accepted."""
    c = {**DEFAULTS, **case}
    submitted = dt.datetime.fromisoformat(f"{c['submission_date']}T{c['submission_time_hkt'] or '12:00'}")
    specified = (
        submitted >= dt.datetime(2025, 2, 26, 11)
        and c["scheme"] in SPECIFIED_SCHEMES
        and c["application_type"] not in ("cies_unconditional_stay", "cies_visit_visa")
    )
    approved = c["outcome"] == "approved"
    paid = c["payment_date"] and dt.date.fromisoformat(c["payment_date"])
    expected: dict[str, Any] = {"specified_scheme_application": specified}
    issuance = 0
    if approved and not specified:
        issuance = 330 if paid >= dt.date(2025, 9, 8) else 230
    elif approved:
        length, unit = c["fixed_period"], c["fixed_unit"]
        if length is None:
            last = dt.date.fromisoformat(c["last_stay_date"])
            extension = c["application_type"] == "extension"
            start = dt.date.fromisoformat(c["original_last_stay_date"]) if extension else paid
            # The period begins on the day after `start` and ends on `last`.
            length = sum(1 for _ in range(start.toordinal() + 1, last.toordinal() + 1))
            if not extension:
                length = max(length, 1)  # Para. (c): 1 day if paid on the last day.
            expected["period_basis"] = "original_expiry" if extension else "payment"
        elif unit == "weeks":
            length *= 7
        if unit == "months":
            issuance = 1_300 if length >= 6 else 600
            expected["relevant_period_months"] = length
        else:
            issuance = 1_300 if length > 180 else 600
            expected["relevant_period_days"] = length
    application = 600 if specified else 0
    people = 1 + c["dependants"]
    uncertain = approved and not specified and submitted.date() < dt.date(2025, 9, 8) <= paid
    return expected | {
        "verification_tier": "tier1_official_vectors" if uncertain else "tier3_lean4_proved",
        "application_fee_per_person_cents": application * 100,
        "issuance_fee_per_person_cents": issuance * 100,
        "total_fee_cents": people * (application + issuance) * 100,
    }


def _assert_parity(binary: Path, **case: Any) -> dict[str, Any]:
    args = {k: v for k, v in {**DEFAULTS, **case}.items() if v is not None}
    code, lean = _run_lean(binary, _cli_args(case))
    try:
        py = execute_tool(TOOL, args)
    except ValueError as exc:
        assert (code, lean) == (1, {"ok": False, "error": str(exc)}), case
        return lean
    assert code == 0, (case, lean)
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case
    expected = _statutory_figures(case)
    assert {k: py[k] for k in expected} == expected, case
    return py


def test_immd_scheme_fees_tier3_metadata() -> None:
    res = execute_tool(TOOL, {k: v for k, v in DEFAULTS.items() if v is not None} | {"outcome": "refused"})
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in LEAN_THEOREMS)


def test_immd_scheme_fees_parity_vectors(lean_bin: Path) -> None:
    path = REPO_ROOT / "vectors" / "suites" / "immd_specified_scheme_fees_2025.json"
    vectors = json.loads(path.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 12
    for vec in vectors:
        assert _assert_parity(lean_bin, **vec["input"])["ok"] is True


def test_immd_scheme_fees_parity_every_route_at_the_commencement(lean_bin: Path) -> None:
    routes = [*product(SCHEMES, TYPES, ("approved", "refused")), *product(("qmas", "other"), TYPES[:1], OUTCOMES)]
    for scheme, kind, outcome in routes:
        for day, time in (("2025-02-25", None), ("2025-02-26", "10:59"), ("2025-02-26", "11:00")):
            case = {"scheme": scheme, "application_type": kind, "outcome": outcome, "submission_date": day}
            case["submission_time_hkt"] = time
            if outcome == "approved":
                case |= {"payment_date": "2025-03-01"}
                specified = time == "11:00" and scheme != "other" and not kind.startswith("cies_")
                if specified:
                    case |= {"last_stay_date": "2025-08-29"}
                if specified and kind == "extension":
                    case |= {"original_last_stay_date": "2025-03-02"}
            res = _assert_parity(lean_bin, **case)
            assert res["ok"] is (not kind.startswith("cies_") or scheme in ("cies", "new_cies"))


def test_immd_scheme_fees_parity_period_edges(lean_bin: Path) -> None:
    for unit, lengths in (("days", (1, 179, 180, 181)), ("weeks", (25, 26)), ("months", (1, 5, 6, 7, 10**15))):
        for length, kind in product(lengths, ("ordinary_visa", "single_entry_permit")):
            res = _assert_parity(lean_bin, application_type=kind, fixed_unit=unit, fixed_period=length)
            assert res["ok"] is True and res["period_basis"] == "fixed"
    for start in (dt.date(2025, 3, 1), dt.date(2027, 9, 3), dt.date(2099, 11, 30)):
        for days, kind in product((0, 1, 179, 180, 181, 366), TYPES[:5]):
            case = {"application_type": kind, "last_stay_date": (start + days * DAY).isoformat()}
            paid = {"payment_date": start.isoformat()}
            if kind == "extension":
                for extra in ({}, paid):
                    res = _assert_parity(lean_bin, **case, **extra, original_last_stay_date=start.isoformat())
                    assert res["ok"] is (days > 0)  # An extension must add at least a day.
            else:
                assert _assert_parity(lean_bin, **case, **paid)["ok"] is True


def test_immd_scheme_fees_six_months_and_180_days_agree_on_the_calendar() -> None:
    """The Lean theorem holds for every start date. Check its reading of the calendar over 400 years of `datetime`."""

    def months_after(day: dt.date, months: int) -> dt.date:
        years, month0 = divmod(day.month - 1 + months, 12)
        first = dt.date(day.year + years, month0 + 1, 1)
        last = (first + 31 * DAY).replace(day=1) - DAY
        return min(first + (day.day - 1) * DAY, last)

    shortest = min((months_after(d, 6) - d).days for d in map(dt.date.fromordinal, range(693_596, 693_596 + 146_097)))
    longest = max((months_after(d, 5) - d).days for d in map(dt.date.fromordinal, range(693_596, 693_596 + 146_097)))
    assert (longest, shortest) == (153, 181)


def test_immd_scheme_fees_parity_flat_fee_revision(lean_bin: Path) -> None:
    for scheme, filed in product(("other", "gep"), ("2025-02-25", "2025-09-07", "2025-09-08")):
        for paid in ("2025-09-07", "2025-09-08", "2025-09-09"):
            flat = scheme == "other" or filed < "2025-02-26"
            case = {} if flat else {"last_stay_date": "2026-03-01"}
            res = _assert_parity(lean_bin, scheme=scheme, submission_date=filed, payment_date=paid, dependants=2, **case)
            if paid < filed:
                assert res["ok"] is False
                continue
            uncertain = flat and filed < "2025-09-08" <= paid
            assert ("stale_weight_warning" in res) is uncertain
            assert bool(res["lean_theorems"]) is not uncertain


@pytest.mark.parametrize(
    "case",
    [
        {"application_type": "cies_visit_visa", "payment_date": "2025-03-01"},
        {"dependants": 101, "fixed_period": 1, "fixed_unit": "days"},
        {"submission_date": "2019-03-24", "scheme": "other", "payment_date": "2019-03-25"},
        {"submission_date": "2025-02-26", "fixed_period": 1, "fixed_unit": "days"},
        {"outcome": "refused", "payment_date": "2025-03-01"},
        {"outcome": "refused", "last_stay_date": "2025-03-01"},
        {"scheme": "other", "payment_date": "2025-03-01", "fixed_unit": "days"},
        {"scheme": "other", "payment_date": "2025-02-26"},
        {"scheme": "other"},
        {},
        {"fixed_period": 1},
        {"fixed_unit": "days"},
        {"fixed_period": 0, "fixed_unit": "days"},
        {"fixed_period": 10**15 + 1, "fixed_unit": "days"},
        {"fixed_period": 1, "fixed_unit": "days", "last_stay_date": "2025-03-01"},
        {"fixed_period": 1, "fixed_unit": "days", "application_type": "extension"},
        {"last_stay_date": "2025-02-26"},
        {"last_stay_date": "2025-03-01"},
        {"last_stay_date": "2025-03-01", "payment_date": "2025-03-02"},
        {"last_stay_date": "2025-05-01", "payment_date": "2025-03-01", "original_last_stay_date": "2025-04-01"},
        {"last_stay_date": "2025-05-01", "application_type": "extension"},
        {"last_stay_date": "2025-05-01", "application_type": "extension", "original_last_stay_date": "2025-05-01"},
        {"last_stay_date": "2025-05-01", "application_type": "change_and_extend"},
        {"last_stay_date": "2025-05-01", "application_type": "change_and_extend",
         "original_last_stay_date": "2025-04-01"},
    ],
)  # fmt: skip
def test_immd_scheme_fees_both_sides_reject_with_the_same_message(lean_bin: Path, case: dict[str, Any]) -> None:
    assert _assert_parity(lean_bin, **case)["ok"] is False


def test_immd_scheme_fees_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(241)
    results: dict[str, int] = {}
    for _ in range(600):
        submitted = rng.choice((dt.date(2025, 2, 20), dt.date(2025, 9, 1), dt.date(2026, 6, 1))) + rng.randint(0, 14) * DAY
        paid = submitted + rng.choice((-1, 0, 1, 5, 30, 90)) * DAY
        last = paid + rng.choice((-1, 0, 1, 30, 179, 180, 181, 700)) * DAY
        kind = rng.choice((*TYPES[:5], *TYPES))
        case: dict[str, Any] = {
            "scheme": rng.choice(("cies", "new_cies")) if kind.startswith("cies_") else rng.choice((*SCHEMES, "other")),
            "application_type": kind,
            "submission_date": submitted.isoformat(),
            "submission_time_hkt": rng.choice((None, "00:00", "10:59", "11:00", "23:59")),
            "outcome": rng.choice(("approved",) * 5 + OUTCOMES),
            "dependants": rng.choice((0, 1, 4, 100)),
        }
        fixed = kind in TYPES[:2] and rng.random() < 0.4
        if case["outcome"] == "approved" or rng.random() < 0.1:
            if rng.random() < 0.95:
                case["payment_date"] = paid.isoformat()
            specified = (submitted, case["submission_time_hkt"] or "") >= (dt.date(2025, 2, 26), "11:00")
            if (specified and case["scheme"] != "other" and not kind.startswith("cies_")) != (rng.random() < 0.05):
                if fixed:
                    case |= {"fixed_period": rng.choice((1, 5, 6, 25, 26, 180, 181)), "fixed_unit": rng.choice(UNITS)}
                else:
                    case["last_stay_date"] = last.isoformat()
                    if kind == "extension" or (kind == "change_and_extend" and rng.random() < 0.5):
                        case["original_last_stay_date"] = (last - rng.choice((0, 1, 180, 181)) * DAY).isoformat()
        res = _assert_parity(lean_bin, **case)
        key = res.get("issuance_band", "rejected")
        results[key] = results.get(key, 0) + 1
    assert results.keys() == {"short", "long", "flat", "not_issued", "rejected"}
    assert min(results.values()) >= 15, results


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("scheme", "TTPS"),
        ("application_type", "transit_visa"),
        ("submission_date", "2025-02-29"),
        ("submission_date", "2025-3-01"),
        ("submission_time_hkt", "24:00"),
        ("submission_time_hkt", "11:60"),
        ("submission_time_hkt", "1:00"),
        ("submission_time_hkt", "11:00:00"),
        ("outcome", "pending"),
        ("dependants", "-1"),
        ("dependants", "1.5"),
        ("payment_date", "none "),
        ("fixed_period", "1_0"),
        ("fixed_period", ""),
        ("fixed_unit", "hours"),
        ("last_stay_date", "2025-13-01"),
        ("original_last_stay_date", ""),
    ],
)
def test_immd_scheme_fees_lean_cli_rejects_malformed_input(lean_bin: Path, field: str, value: str) -> None:
    args = _cli_args({"fixed_period": 1, "fixed_unit": "days"})
    assert _run_lean(lean_bin, args)[0] == 0
    args[list(DEFAULTS).index(field)] = value
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]


@pytest.mark.parametrize("padded", [" {}", "{} ", "\t{}\n"])
def test_immd_scheme_fees_both_sides_reject_spaces_around_a_date(lean_bin: Path, padded: str) -> None:
    extension = {
        "application_type": "extension",
        "payment_date": "2025-03-01",
        "last_stay_date": "2025-08-29",
        "original_last_stay_date": "2025-03-01",
    }
    assert _assert_parity(lean_bin, **extension)["ok"] is True
    for field in ("submission_date", "payment_date", "last_stay_date", "original_last_stay_date"):
        case = {**DEFAULTS, **extension}
        res = _assert_parity(lean_bin, **{**case, field: padded.format(case[field])})
        assert res == {"ok": False, "error": f"{field} must use YYYY-MM-DD."}
