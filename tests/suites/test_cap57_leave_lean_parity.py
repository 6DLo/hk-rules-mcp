"""Python-vs-Lean 4.36.0 differential parity for Cap. 57 sickness, maternity and paternity leave pay (#161).

Compares the whole `hk_sickness_parental_leave_eval` receipt with `hk-rules sickness-parental-leave ...`, except the
fields only the Python tool layer adds. `_statutory_figures` works out the main results separately from the Ordinance,
`_first_days_allowed` lists the first days of maternity leave for an expected date of confinement (#305),
`_paternity_period` lists the days on which paternity leave may be taken, and `_replay_record` keeps the s.37 record
month by month.
"""

from __future__ import annotations

from collections.abc import Iterator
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
from hk_rules_mcp.rules.cap57_sickness_maternity_paternity import (
    EXPECTED_DATE_LEAN_THEOREMS,
    LEAN_THEOREMS,
    LEAVE_TYPES,
    PATERNITY_EXPECTED_DATE_LEAN_THEOREMS,
    TOOLS,
    eval_sickness_parental_leave,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_sickness_parental_leave_eval"
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "schedule_covered_until",
    "schedule_coverage_complete",
    "schedule_coverage_warning",
}
COVERED_UNTIL = "2027-03-31"

# CLI argument order; the last three flags are packed into one bitmask.
DEFAULTS: dict[str, Any] = {
    "leave_type": "sickness",
    "leave_commencement_date": "2026-12-18",
    "confinement_or_birth_date": None,
    "expected_date_of_confinement": None,
    "total_wages_12m_cents": 36_500_000,
    "excluded_wages_12m_cents": 0,
    "period_calendar_days": 365,
    "excluded_days_12m": 0,
    "continuous_employment_weeks": 52,
    "completed_continuous_months": 12,
    "prior_used_paid_sickness_days": 0,
    "accumulated_paid_sickness_days_override": None,
    "category_1_sickness_days_override": None,
    "leave_days_requested": None,
}
FLAGS: dict[str, bool] = {
    "has_continuous_contract": True,
    "has_medical_or_statutory_certificate": True,
    "is_pregnancy_related_sickness": False,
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
        [str(binary), "sickness-parental-leave", *args], check=False, text=True, capture_output=True, timeout=10
    )
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    merged = {**DEFAULTS, **FLAGS, **case}
    assert merged.keys() == DEFAULTS.keys() | FLAGS.keys(), f"unknown field in {case}"
    mask = sum(bit for bit, flag in zip((1, 2, 4), FLAGS, strict=True) if merged[flag])
    return ["none" if merged[k] is None else str(merged[k]) for k in DEFAULTS] + [str(mask)]


def _replay_record(events: list[int]) -> tuple[int, int]:
    """s.37(1A) and (1B): positive entries accrue days, negative entries use them. Returns the two categories."""
    cat1 = cat2 = 0
    for days in events:
        if days >= 0:
            room = 36 - cat1
            cat1, cat2 = cat1 + min(days, room), min(84, cat2 + max(0, days - room))
        else:
            assert -days <= cat1 + cat2
            from_cat1 = min(-days, cat1)
            cat1, cat2 = cat1 - from_cat1, cat2 - (-days - from_cat1)
    return cat1, cat2


def _months(first: int, last: int) -> list[int]:
    return [2 if month <= 12 else 4 for month in range(first, last + 1)]


def _day(iso: str, days: int = 0) -> str:
    return (dt.date.fromisoformat(iso) + dt.timedelta(days=days)).isoformat()


def _first_days_allowed(expected: str, confinement: str | None) -> set[str]:
    """s.12AA allows 15 start dates, 2 to 4 weeks before the expected date. s.12(2)(a) moves one to an earlier birth."""
    planned = [_day(expected, -days) for days in range(14, 29)]
    return {start if confinement is None or start <= confinement else confinement for start in planned}


def _late_days(expected: str, confinement: str) -> int:
    """s.12(2)(b): count the days from the day after the expected date up to and including the confinement."""
    count, day = 0, _day(expected, 1)
    while day <= confinement:
        count, day = count + 1, _day(day, 1)
    return count


def _paternity_period(expected: str, birth: str) -> set[str]:
    """s.15E(3): 4 weeks before the expected date, to 14 weeks (10 for a birth before 11 December 2020) from the birth."""
    weeks_after = 14 if birth >= "2020-12-11" else 10
    first, last = _day(expected, -4 * 7), _day(birth, weeks_after * 7 - 1)
    period, day = set(), first
    while day <= last:
        period.add(day)
        day = _day(day, 1)
    return period


def _statutory_figures(case: dict[str, Any]) -> dict[str, Any]:
    c = {**DEFAULTS, **FLAGS, **case}
    wages = c["total_wages_12m_cents"] - c["excluded_wages_12m_cents"]
    days_counted = c["period_calendar_days"] - c["excluded_days_12m"]

    def pay(days: int) -> int:
        return wages * days * 4 // (days_counted * 5)

    contract = c["has_continuous_contract"]
    documents = contract and c["has_medical_or_statutory_certificate"]
    asked = c["leave_days_requested"]
    if c["leave_type"] == "sickness":
        months, used = c["completed_continuous_months"], c["prior_used_paid_sickness_days"]
        months = 12 if months is None else months
        balance = c["accumulated_paid_sickness_days_override"]
        if balance is None:
            balance = max(0, min(120, 2 * min(months, 12) + 4 * max(0, months - 12) - used))
        asked = 4 if asked is None else asked
        long_enough = asked >= (1 if c["is_pregnancy_related_sickness"] else 4)
        paid = min(asked, balance) if documents and months >= 1 and long_enough else 0
        return {"paid_days": paid, "total_statutory_pay_cents": pay(paid), "available_sickness_balance": balance}
    actual = c["confinement_or_birth_date"] or c["leave_commencement_date"]
    if c["leave_type"] == "maternity":
        entitlement = 98 if actual >= "2020-12-11" else 70
    else:
        entitlement = 5 if actual >= "2019-01-18" else 3
    taken = entitlement if asked is None else min(asked, entitlement)
    paid = taken if documents and c["continuous_employment_weeks"] >= 40 else 0
    first, later = (min(paid, 70), max(0, paid - 70)) if c["leave_type"] == "maternity" else (paid, 0)
    capped = min(pay(later), 8_000_000)
    extra: dict[str, Any] = {}
    if (expected := c["expected_date_of_confinement"]) and c["leave_type"] == "maternity":
        confinement = c["confinement_or_birth_date"]
        assert c["leave_commencement_date"] in _first_days_allowed(expected, confinement), case
        late = confinement and _late_days(expected, confinement)
        extra["late_confinement_extra_unpaid_days"] = late if contract else 0
    return extra | {
        "statutory_max_days": entitlement,
        "paid_days": paid,
        "unpaid_leave_entitlement_days": taken if contract and not paid and not (documents and taken == 0) else 0,
        "total_statutory_pay_cents": pay(first) + capped,
        "rmlp_government_reimbursement_cents": capped,
    }


def _assert_parity(binary: Path, **case: Any) -> dict[str, Any]:
    args = {k: v for k, v in {**DEFAULTS, **FLAGS, **case}.items() if v is not None}
    code, lean = _run_lean(binary, _cli_args(case))
    try:
        py = execute_tool(TOOL, args)
    except ValueError:
        # The CLI words range errors itself; the evaluator behind the tool gives the same message.
        with pytest.raises(ValueError) as direct:
            eval_sickness_parental_leave(**args)
        assert (code, lean) == (1, {"ok": False, "error": str(direct.value)}), case
        return lean
    assert code == 0, (case, lean)
    # Coverage is checked in the Python tool layer. Past it the tier drops, and nothing else may differ from Lean.
    # Parental leave is covered only if both the leave and the confinement or birth are. Until the confinement is known,
    # the expected date stands in for it.
    dates = [args["leave_commencement_date"]]
    if args["leave_type"] != "sickness":
        dates.append(args.get("confinement_or_birth_date", args.get("expected_date_of_confinement", dates[0])))
        assert (args["leave_type"] == "maternity" and "expected_date_of_confinement" in args) is (
            "late_confinement_extra_unpaid_days" in py
        )
    covered = max(dates) <= COVERED_UNTIL
    assert py["schedule_coverage_complete"] is covered
    if not covered:
        assert py["verification_tier"] == "tier1_official_vectors"
        lean["verification_tier"] = "tier1_official_vectors"
    assert lean == {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}, case
    expected = _statutory_figures(case)
    assert {k: py[k] for k in expected} == expected, case
    return py


def test_cap57_leave_tier3_metadata() -> None:
    res = execute_tool(TOOL, {k: v for k, v in DEFAULTS.items() if v is not None})
    assert res["verification_tier"] == "tier3_lean4_proved"
    assert res["lean_theorems"] == list(LEAN_THEOREMS)
    cited = LEAN_THEOREMS + EXPECTED_DATE_LEAN_THEOREMS + PATERNITY_EXPECTED_DATE_LEAN_THEOREMS
    assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in cited)


def test_cap57_leave_parity_vectors(lean_bin: Path) -> None:
    suite = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap57_sickness_maternity_paternity.json").read_text(encoding="utf-8")
    )
    for vec in suite["vectors"]:
        _assert_parity(lean_bin, **vec["input"])


def test_cap57_leave_parity_service_contract_and_certificate(lean_bin: Path) -> None:
    for leave, weeks, contract, cert in product(LEAVE_TYPES, (0, 39, 40, 41, 5000), (False, True), (False, True)):
        res = _assert_parity(
            lean_bin,
            leave_type=leave,
            continuous_employment_weeks=weeks,
            has_continuous_contract=contract,
            has_medical_or_statutory_certificate=cert,
        )
        assert res["service_40w_satisfied"] is (weeks >= 40)


def test_cap57_leave_parity_maternity_cap_and_days(lean_bin: Path) -> None:
    capping_wages = 8_000_000 * 365 * 5 // (4 * 28)
    for actual, wages, days in product(
        ("2020-12-10", "2020-12-11", "2026-12-18"),
        (0, capping_wages - 1, capping_wages, capping_wages + 1, capping_wages + 2, 10**15),
        (None, 70, 71, 99),
    ):
        _assert_parity(
            lean_bin,
            leave_type="maternity",
            leave_commencement_date=actual,
            confinement_or_birth_date=actual,
            total_wages_12m_cents=wages,
            leave_days_requested=days,
        )


@pytest.mark.parametrize(
    ("leave", "starts", "actual", "days"),
    [
        # The actual date decides, whichever side of the change the leave itself falls on.
        ("maternity", "2020-11-13", "2020-12-10", 70),
        ("maternity", "2020-11-13", "2020-12-11", 98),
        ("paternity", "2019-01-18", "2019-01-18", 5),
        ("paternity", "2019-01-18", "2019-01-17", 3),
    ],
)
def test_cap57_actual_date_decides_the_regime(lean_bin: Path, leave: str, starts: str, actual: str, days: int) -> None:
    case = {"leave_type": leave, "leave_commencement_date": starts}
    known = _assert_parity(lean_bin, confinement_or_birth_date=actual, **case)
    assert known["paid_days"] == days
    assert known["total_statutory_pay_cents"] == days * 80_000
    assert known["verification_tier"] == "tier3_lean4_proved"
    assert "verification_scope_note" not in known

    assumed = _assert_parity(lean_bin, **case)
    assert assumed["verification_tier"] == "tier1_official_vectors"
    assert assumed["lean_theorems"] == []
    assert "supply the actual date" in assumed["verification_scope_note"]


def test_cap57_paternity_leave_before_the_birth_is_in_doubt(lean_bin: Path) -> None:
    # s.15E(3)(a) counts from 4 weeks before the expected date of delivery, which is not given here.
    for starts, birth, days, early in (
        ("2026-06-01", "2026-06-01", None, False),
        ("2026-06-02", "2026-06-01", None, False),
        ("2026-05-31", "2026-06-01", None, True),
        ("2026-05-31", "2026-06-01", 1, True),
        ("2026-05-31", "2026-06-01", 0, False),
        ("2026-05-01", "2026-06-01", None, True),
        ("2025-12-31", "2026-01-01", None, True),
        ("2020-01-01", "2026-06-01", None, True),
        ("2019-01-17", "2019-01-18", None, True),
        ("2015-02-27", "2015-03-20", None, True),
    ):
        res = _assert_parity(
            lean_bin, leave_type="paternity", leave_commencement_date=starts, confinement_or_birth_date=birth,
            leave_days_requested=days,
        )  # fmt: skip
        assert ("before the birth" in res.get("verification_scope_note", "")) is early, (starts, birth, days)
        assert ("Supply expected_date_of_confinement" in res.get("verification_scope_note", "")) is early
        assert res["verification_tier"] == ("tier1_official_vectors" if early else "tier3_lean4_proved")
        assert (res["lean_theorems"] == []) is early
        # The doubt is about whether the days count. The figures are still those for leave that does.
        full = 5 if birth >= "2019-01-18" else 3
        assert res["total_statutory_pay_cents"] == 80_000 * (full if days is None else days)


def test_cap57_no_paternity_leave_before_part_iiia_commenced(lean_bin: Path) -> None:
    for starts, birth, ok in (
        ("2015-02-10", "2015-02-27", False),
        ("2015-02-26", "2015-02-27", False),
        ("2015-02-26", "2015-03-20", False),
        ("2015-02-26", None, False),
        ("2015-02-27", "2015-02-26", False),
        ("2015-02-27", "2015-02-27", True),
        ("2015-02-27", "2015-03-20", True),
        ("2015-02-27", None, True),
    ):
        for days in (None, 0, 1):
            res = _assert_parity(
                lean_bin, leave_type="paternity", leave_commencement_date=starts, confinement_or_birth_date=birth,
                leave_days_requested=days,
            )  # fmt: skip
            assert res["ok"] is ok, (starts, birth)
            assert ok or "commenced on 2015-02-27" in res["error"]


def test_cap57_schema_defaults_give_the_same_receipt_as_leaving_fields_out() -> None:
    # Some clients fill in every declared default, so a default must never change or break a call.
    properties = TOOLS[0]["inputSchema"]["properties"]
    defaults = {key: spec["default"] for key, spec in properties.items() if "default" in spec}
    assert "completed_continuous_months" not in defaults and len(defaults) == 8
    calls = [{"leave_type": leave} for leave in LEAVE_TYPES]
    calls += [{"accumulated_paid_sickness_days_override": total} for total in (0, 20, 24, 25, 116, 120)]
    calls += [{"accumulated_paid_sickness_days_override": 116, "category_1_sickness_days_override": 32}]
    required = {k: DEFAULTS[k] for k in ("leave_type", "leave_commencement_date", "total_wages_12m_cents")}
    for call in calls:
        assert execute_tool(TOOL, defaults | required | call) == execute_tool(TOOL, required | call), call


def test_cap57_missing_confinement_only_matters_before_the_2020_change(lean_bin: Path) -> None:
    day = dt.date(2020, 12, 11)
    for offset, doubtful in ((-98, False), (-97, True), (-1, True), (0, False)):
        starts = (day + dt.timedelta(days=offset)).isoformat()
        res = _assert_parity(lean_bin, leave_type="maternity", leave_commencement_date=starts)
        assert ("verification_scope_note" in res) is doubtful, starts


def test_cap57_missing_birth_date_always_leaves_paternity_leave_in_doubt(lean_bin: Path) -> None:
    # s.15E(2) and (3): the birth decides the days and the last day. The last days here are 17 February 2021 for a
    # birth on 10 December 2020 and 18 March 2021 for a birth the day after.
    case = {"leave_type": "paternity", "continuous_employment_weeks": 104, "leave_days_requested": 1}
    late = {
        "2021-02-17": (), "2021-02-18": ("2020-12-10",), "2021-03-18": ("2020-12-10",),
        "2021-03-19": ("2020-12-10", "2020-12-11"),
    }  # fmt: skip
    for starts, late_births in late.items():
        for birth in (None, "2020-12-10", "2020-12-11"):
            res = _assert_parity(lean_bin, **case, leave_commencement_date=starts, confinement_or_birth_date=birth)
            assert res["total_statutory_pay_cents"] == 80_000
            doubtful = birth is None or birth in late_births
            assert res["verification_tier"] == ("tier1_official_vectors" if doubtful else "tier3_lean4_proved")
            note = res.get("verification_scope_note", "")
            assert ("supply the actual date" in note) is (birth is None)
            assert ("after the period" in note) is (birth in late_births)
    for starts in ("2015-02-27", "2017-06-01", "2026-12-18", "2027-04-01"):
        for days in (None, 0):
            res = _assert_parity(
                lean_bin, leave_type="paternity", leave_commencement_date=starts, leave_days_requested=days
            )
            assert res["lean_theorems"] == [] and "supply the actual date" in res["verification_scope_note"]


def test_cap57_leaving_out_the_actual_date_is_never_more_certain(lean_bin: Path) -> None:
    for leave, starts, gap, weeks, days in product(
        ("maternity", "paternity"), ("2019-01-10", "2020-11-20", "2026-12-18"), (0, 1, 69, 70, 97, 98), (38, 39, 40),
        (None, 1),
    ):  # fmt: skip
        first = dt.date.fromisoformat(starts)
        actual = first + dt.timedelta(days=gap if leave == "maternity" else -gap)
        case = {
            "leave_type": leave, "leave_commencement_date": starts, "continuous_employment_weeks": weeks,
            "leave_days_requested": days,
        }  # fmt: skip
        known = _assert_parity(lean_bin, **case, confinement_or_birth_date=actual.isoformat())
        if known["verification_tier"] != "tier3_lean4_proved":
            assert _assert_parity(lean_bin, **case)["verification_tier"] == "tier1_official_vectors", case


def test_cap57_leave_parity_paternity_floor(lean_bin: Path) -> None:
    for actual, days in product(("2015-02-26", "2015-02-27", "2019-01-17", "2019-01-18"), (None, 0, 3, 4, 5, 6)):
        res = _assert_parity(
            lean_bin,
            leave_type="paternity",
            leave_commencement_date="2015-03-20" if actual < "2016" else actual,
            confinement_or_birth_date=actual,
            leave_days_requested=days,
        )
        assert res["ok"] is (actual >= "2015-02-27")


def test_cap57_leave_parity_sickness_accrual_gate_and_overrides(lean_bin: Path) -> None:
    for months, used, days, pregnancy in product(
        (0, 1, 11, 12, 13, 15, 16, 35, 36, 37, 1200), (0, 1, 10_000), (1, 3, 4, 37), (False, True)
    ):
        _assert_parity(
            lean_bin,
            completed_continuous_months=months,
            prior_used_paid_sickness_days=used,
            leave_days_requested=days,
            is_pregnancy_related_sickness=pregnancy,
        )
    for total, cat1 in product((0, 1, 36, 37, 84, 85, 120), (None, 0, 1, 36, 37)):
        _assert_parity(
            lean_bin,
            completed_continuous_months=40,
            accumulated_paid_sickness_days_override=total,
            category_1_sickness_days_override=cat1,
            leave_days_requested=120,
        )
    _assert_parity(lean_bin, category_1_sickness_days_override=10)


def test_cap57_no_sickness_allowance_before_one_month(lean_bin: Path) -> None:
    # s.33(1). No balance can be recorded before the first month is complete either.
    for months, record, paid in ((0, None, 0), (0, 0, 0), (0, 2, None), (1, 2, 2), (1, 3, None)):
        res = _assert_parity(
            lean_bin,
            completed_continuous_months=months,
            accumulated_paid_sickness_days_override=record,
            leave_days_requested=4,
        )
        assert res.get("paid_days") == paid


@pytest.mark.parametrize(
    ("months", "used", "total", "cat1", "reason"),
    [
        (1, 0, 120, 36, "exceeds the days accrued"),
        (1, 0, 120, None, "exceeds the days accrued"),
        (12, 0, 20, 0, "more category 2 days"),
        (16, 0, 36, 31, "more category 2 days"),
        (12, 25, None, None, "exceeds the days accrued"),
        (None, 25, None, None, "exceeds the days accrued"),  # The default is 12 months.
        (37, 4, 116, 36, "not both"),
        (None, 4, 116, None, "not both"),
    ],
)
def test_cap57_impossible_records_are_rejected(
    lean_bin: Path, months: int | None, used: int, total: int | None, cat1: int | None, reason: str
) -> None:
    res = _assert_parity(
        lean_bin,
        completed_continuous_months=months,
        prior_used_paid_sickness_days=used,
        accumulated_paid_sickness_days_override=total,
        category_1_sickness_days_override=cat1,
        leave_days_requested=5,
    )
    assert res["ok"] is False and reason in res["error"]


def test_cap57_recorded_balance_without_months_of_service(lean_bin: Path) -> None:
    # The balance alone is accepted, without setting it against the default 12 months.
    for cat1, tier in ((None, "tier2_boundary_swept"), (32, "tier3_lean4_proved")):
        res = _assert_parity(
            lean_bin,
            completed_continuous_months=None,
            accumulated_paid_sickness_days_override=116,
            category_1_sickness_days_override=cat1,
        )
        assert res["verification_tier"] == tier
        assert res["gross_accrued_sickness_days"] is None


def _every_record(last_month: int) -> Iterator[tuple[int, dict[tuple[int, int], int]]]:
    """Each month's reachable records, taking any number of days after each accrual.

    Maps (category 1, category 2) to a bitmask of the days used so far, so no record is lost or approximated.
    """
    records = {(0, 0): 1}
    for month, days in enumerate(_months(1, last_month), start=1):
        accrued: dict[tuple[int, int], int] = {}
        for (a, b), used in records.items():
            key = (min(36, a + days), min(84, b + max(0, a + days - 36)))
            accrued[key] = accrued.get(key, 0) | used
        records = accrued
        # Taking several days is taking one day several times: category 1 first, then category 2.
        for total in range(120, 0, -1):
            for a in range(max(0, total - 84), min(36, total) + 1):
                if used := records.get((a, total - a), 0):
                    key = (a - 1, total - a) if a else (0, total - 1)
                    records[key] = records.get(key, 0) | used << 1
        yield month, records


def _bits(mask: int) -> list[int]:
    return [i for i in range(mask.bit_length()) if mask >> i & 1]


def test_cap57_steps_down_exactly_when_records_disagree() -> None:
    """Against every record up to 40 months: the tier drops if two records differ, and only then."""
    base = {k: v for k, v in DEFAULTS.items() if v is not None}
    del base["prior_used_paid_sickness_days"]
    checked = 0
    for month, records in _every_record(40):
        if month not in (1, 2, 11, 12, 13, 15, 16, 17, 25, 35, 36, 37, 38, 40):
            continue
        args = base | {"completed_continuous_months": month}
        by_used: dict[int, set[tuple[int, int]]] = {}
        by_total: dict[int, set[tuple[int, int]]] = {}
        for (a, b), used_days in records.items():
            by_total.setdefault(a + b, set()).add((a, b))
            for used in _bits(used_days):
                by_used.setdefault(used, set()).add((a, b))
        gross = sum(_months(1, month))
        assert set(by_used) == set(range(gross + 1)) and set(by_total) == set(range(min(120, gross) + 1))
        for field, groups in (
            ("prior_used_paid_sickness_days", by_used),
            ("accumulated_paid_sickness_days_override", by_total),
        ):
            for value, splits in groups.items():
                res = execute_tool(TOOL, args | {field: value})
                totals = {a + b for a, b in splits}
                assert res["available_sickness_balance"] == max(totals)
                tier = "tier1_official_vectors" if len(totals) > 1 else "tier2_boundary_swept"
                if len(splits) == 1:
                    tier = "tier3_lean4_proved"
                    assert {(res["cat1_balance_days"], res["cat2_balance_days"])} == splits
                assert res["verification_tier"] == tier, (month, field, value)
                checked += 1
        # The largest category 2 share that any record allows is accepted, and one day more is not.
        for total, splits in by_total.items():
            low = min(a for a, _ in splits)
            record = args | {"accumulated_paid_sickness_days_override": total}
            assert execute_tool(TOOL, record | {"category_1_sickness_days_override": low})["ok"] is True
            if low:
                with pytest.raises(ValueError, match="category 2 days"):
                    execute_tool(TOOL, record | {"category_1_sickness_days_override": low - 1})
    assert checked > 1500


def test_cap57_maternity_service_counts_to_the_planned_start(lean_bin: Path) -> None:
    # s.14(2)(a): 39 weeks at an early confinement can be 40 weeks at the date set under s.12AA.
    early = {"leave_type": "maternity", "confinement_or_birth_date": "2026-12-18"}
    for case, doubtful in (
        ({**early, "continuous_employment_weeks": 39}, True),
        ({**early, "continuous_employment_weeks": 40}, False),
        ({**early, "continuous_employment_weeks": 39, "has_continuous_contract": False}, False),
        ({**early, "continuous_employment_weeks": 39, "has_medical_or_statutory_certificate": False}, False),
        # Leave that began before the confinement began on the s.12AA date.
        ({**early, "continuous_employment_weeks": 39, "leave_commencement_date": "2026-12-17"}, False),
        # Without the date, the leave is assumed to start on the confinement, so the same doubt applies.
        ({"leave_type": "maternity", "continuous_employment_weeks": 39}, True),
        ({"leave_type": "maternity", "continuous_employment_weeks": 40}, False),
        # s.12AA allows no later start than 14 days before the expected date, so there the leave did not begin early.
        ({**early, "continuous_employment_weeks": 39, "expected_date_of_confinement": "2027-01-01"}, False),
        ({**early, "continuous_employment_weeks": 39, "expected_date_of_confinement": "2027-01-02"}, True),
        ({**early, "continuous_employment_weeks": 39, "expected_date_of_confinement": "2027-01-15"}, True),
        ({**early, "continuous_employment_weeks": 39, "expected_date_of_confinement": "2027-01-16"}, True),
        ({**early, "continuous_employment_weeks": 40, "expected_date_of_confinement": "2027-01-16"}, False),
        (
            {
                "leave_type": "maternity", "continuous_employment_weeks": 39,
                "expected_date_of_confinement": "2027-01-01",
            },
            False,
        ),
        (
            {
                "leave_type": "maternity", "continuous_employment_weeks": 39,
                "expected_date_of_confinement": "2027-01-02",
            },
            True,
        ),
    ):  # fmt: skip
        res = _assert_parity(lean_bin, **case)
        assert ("s.12AA" in res.get("verification_scope_note", "")) is doubtful, case
        assert res["verification_tier"] == ("tier1_official_vectors" if doubtful else "tier3_lean4_proved")
        assert res["paid_days"] == (98 if case["continuous_employment_weeks"] == 40 else 0)


def test_cap57_paternity_service_is_tested_for_each_day(lean_bin: Path) -> None:
    # s.15H: with 279 days of service before the run, its first day is unpaid and the second is the first paid one.
    run = {"leave_type": "paternity", "confinement_or_birth_date": "2026-12-18"}
    for weeks, days, doubtful in ((39, None, True), (39, 2, True), (39, 1, False), (39, 0, False), (38, 5, False)):
        res = _assert_parity(lean_bin, **run, continuous_employment_weeks=weeks, leave_days_requested=days)
        assert res["total_statutory_pay_cents"] == 0
        assert ("tested for each day" in res.get("verification_scope_note", "")) is doubtful, (weeks, days)
    rest = _assert_parity(
        lean_bin, **run | {"leave_commencement_date": "2026-12-19"}, continuous_employment_weeks=40, leave_days_requested=4
    )
    assert rest["total_statutory_pay_cents"] == 320_000
    assert rest["verification_tier"] == "tier3_lean4_proved"


def test_cap57_maternity_leave_cannot_start_after_the_confinement(lean_bin: Path) -> None:
    for starts, ok in (("2020-12-09", True), ("2020-12-10", True), ("2020-12-11", False)):
        res = _assert_parity(
            lean_bin, leave_type="maternity", leave_commencement_date=starts, confinement_or_birth_date="2020-12-10"
        )
        assert res["ok"] is ok


def test_cap57_start_with_an_expected_date_follows_ss12_and_12aa(lean_bin: Path) -> None:
    # 14 days before the second date is 29 February. 28 days before the third is before the 2020 change.
    starts = (*range(-31, -11), -140, -113, -112, -85, -84, -56, -1, 0, 1)
    accepted = rejected = 0
    for expected in ("2026-06-01", "2024-03-14", "2021-01-01"):
        for start in starts:
            for confined in {None, start - 1, start, start + 1, -28, -20, -14, 0, 9}:
                first = _day(expected, start)
                confinement = None if confined is None else _day(expected, confined)
                case = {
                    "leave_type": "maternity", "leave_commencement_date": first,
                    "confinement_or_birth_date": confinement, "expected_date_of_confinement": expected,
                }  # fmt: skip
                allowed = first in _first_days_allowed(expected, confinement)
                try:
                    res = execute_tool(TOOL, {k: v for k, v in {**DEFAULTS, **case}.items() if v is not None})
                except ValueError as error:
                    assert not allowed, case
                    if confinement is not None and first > confinement:
                        reason = "no later than the confinement"
                    else:
                        reason = "4 weeks before" if start > -14 else "at most 4 weeks before"
                    assert str(error).startswith(f"Basic maternity leave starts {reason}")
                    rejected += 1
                else:
                    assert allowed, case
                    assert {k: res[k] for k in _statutory_figures(case)} == _statutory_figures(case)
                    accepted += 1
                if expected == "2026-06-01":
                    assert _assert_parity(lean_bin, **case)["ok"] is allowed
    assert accepted > 250 and rejected > 250


def test_cap57_late_confinement_adds_unpaid_days_and_no_pay(lean_bin: Path) -> None:
    case = {"leave_type": "maternity", "leave_commencement_date": "2026-05-04"}
    confinements = (None, "2026-05-04", "2026-05-31", "2026-06-01", "2026-06-02", "2026-06-08", "2026-07-05")
    for confinement, contract, weeks in product(confinements, (True, False), (39, 52)):
        case |= {
            "confinement_or_birth_date": confinement, "has_continuous_contract": contract,
            "continuous_employment_weeks": weeks,
        }  # fmt: skip
        with_date = _assert_parity(lean_bin, **case, expected_date_of_confinement="2026-06-01")
        late = {"2026-06-02": 1, "2026-06-08": 7, "2026-07-05": 34}.get(confinement or "", 0)
        assert with_date["late_confinement_extra_unpaid_days"] == (
            0 if not contract else None if confinement is None else late
        )
        # The date adds two fields and two theorems. Without it, the receipt is as before.
        without = _assert_parity(lean_bin, **case)
        assert with_date.pop("expected_date_of_confinement") == "2026-06-01"
        del with_date["late_confinement_extra_unpaid_days"]
        if with_date["lean_theorems"]:
            assert with_date.pop("lean_theorems") == without.pop("lean_theorems") + list(EXPECTED_DATE_LEAN_THEOREMS)
            del with_date["lean_theorem_kinds"], without["lean_theorem_kinds"]
        assert with_date == without


def test_cap57_confinement_over_six_weeks_late_puts_the_dates_in_doubt(lean_bin: Path) -> None:
    # The Ordinance sets no limit, so the days still count. The second case has the wrong year. The third is the example
    # in #305 with an expected date that is wrong as well.
    for starts, expected, confinement, days in (
        ("2026-05-04", "2026-06-01", "2026-07-13", 42),
        ("2026-05-04", "2026-06-01", "2026-07-14", 43),
        ("2025-11-04", "2025-12-02", "2026-12-05", 368),
        ("2020-01-01", "2020-01-29", "2026-06-01", 2315),
    ):
        for contract in (True, False):
            res = _assert_parity(
                lean_bin, leave_type="maternity", leave_commencement_date=starts, confinement_or_birth_date=confinement,
                expected_date_of_confinement=expected, has_continuous_contract=contract,
            )  # fmt: skip
            assert res["late_confinement_extra_unpaid_days"] == (days if contract else 0)
            assert ("check both dates" in res.get("verification_scope_note", "")) is (days > 42)
            assert res["verification_tier"] == ("tier1_official_vectors" if days > 42 else "tier3_lean4_proved")
            assert res["paid_days"] == (98 if contract else 0)


def test_cap57_expected_date_is_not_for_sickness_leave(lean_bin: Path) -> None:
    for leave in LEAVE_TYPES:
        res = _assert_parity(
            lean_bin, leave_type=leave, leave_commencement_date="2026-05-18", confinement_or_birth_date="2026-05-18",
            expected_date_of_confinement="2026-06-01",
        )  # fmt: skip
        assert res["ok"] is (leave != "sickness")
        assert leave != "sickness" or "only for maternity or paternity leave" in res["error"]


def test_cap57_paternity_leave_with_an_expected_date_follows_s15e(lean_bin: Path) -> None:
    # The first expected date has the 5-day rules throughout. The others put the changes of 18 January 2019 and
    # 11 December 2020 among the births.
    starts = (-150, -113, -112, -85, -84, -43, -33, -32, -29, -28, -27, -24, -1, 0, 1, 42, 65, 66, 69, 70, 93, 94, 97, 98)
    certain = doubtful = rejected = 0
    for expected in ("2026-06-01", "2019-01-25", "2020-12-20", "2021-03-20"):
        for start in starts:
            for born in {None, start - 98, start - 94, start - 70, start - 66, start - 1, start, start + 1,
                         -126, -113, -112, -85, -84, -42, -28, -7, -10, -9, 0, 42, 43}:  # fmt: skip
                first = _day(expected, start)
                birth = None if born is None else _day(expected, born)
                days = {-28: 1, 0: 0, 42: 2}.get(start)
                case = {
                    "leave_type": "paternity", "leave_commencement_date": first, "confinement_or_birth_date": birth,
                    "expected_date_of_confinement": expected, "leave_days_requested": days,
                }  # fmt: skip
                too_early = first < _day(expected, -28) and (birth is None or first < birth)
                try:
                    res = execute_tool(TOOL, {k: v for k, v in {**DEFAULTS, **case}.items() if v is not None})
                except ValueError as error:
                    assert too_early, case
                    assert str(error).startswith("Paternity leave before the birth starts at most 4 weeks before")
                    rejected += 1
                else:
                    assert not too_early, case
                    assert {k: res[k] for k in _statutory_figures(case)} == _statutory_figures(case)
                    if birth is None:
                        certainly_due = False
                    else:
                        most = 5 if birth >= "2019-01-18" else 3
                        taken = {_day(first, n) for n in range(most if days is None else min(days, most))}
                        weeks_left = 16 if birth >= "2020-12-11" else 12
                        certainly_due = (
                            taken <= _paternity_period(expected, birth)
                            and _day(birth, weeks_left * 7) >= expected
                            and birth <= _day(expected, 42)
                        )
                    assert (res["verification_tier"] == "tier3_lean4_proved") is certainly_due, case
                    assert ("verification_scope_note" not in res) is certainly_due, case
                    assert res["expected_date_of_confinement"] == expected
                    if certainly_due:
                        assert res["lean_theorems"] == [*LEAN_THEOREMS, *PATERNITY_EXPECTED_DATE_LEAN_THEOREMS]
                    certain += certainly_due
                    doubtful += not certainly_due
                assert _assert_parity(lean_bin, **case)["ok"] is not too_early
    assert min(certain, doubtful, rejected) > 200


def test_cap57_expected_date_only_settles_the_start_of_paternity_leave(lean_bin: Path) -> None:
    # Expected on 1 June 2026, so the period begins on 4 May. Each case: first day, birth, and part of the note.
    for starts, birth, note in (
        ("2026-05-04", "2026-06-01", None),
        ("2026-05-04", None, "If not, check again after the birth"),
        ("2026-12-01", None, "If the child has been born, supply the actual date"),
        ("2026-04-20", "2026-04-20", "even after an early birth"),
        ("2026-05-03", "2026-04-20", "even after an early birth"),
        ("2026-05-04", "2026-04-20", None),
        ("2026-05-04", "2026-02-09", None),
        ("2026-05-04", "2026-02-08", "gives no paternity leave"),
        ("2026-05-10", "2026-07-13", None),
        ("2026-05-10", "2026-07-14", "check both dates"),
        ("2026-09-02", "2026-06-01", None),
        ("2026-09-03", "2026-06-01", "after the period"),
    ):
        case = {"leave_type": "paternity", "leave_commencement_date": starts, "confinement_or_birth_date": birth}
        with_date = _assert_parity(lean_bin, **case, expected_date_of_confinement="2026-06-01")
        assert (note is None) is ("verification_scope_note" not in with_date), (starts, birth)
        assert note is None or note in with_date["verification_scope_note"]
        # A birth that is not given cannot be called late, however long after the expected date the leave starts.
        assert birth is not None or "This confinement" not in with_date["verification_scope_note"]
        # The date never changes a figure.
        without = _assert_parity(lean_bin, **case)
        assert with_date.pop("expected_date_of_confinement") == "2026-06-01"
        for key in ("verification_tier", "verification_scope_note", "lean_theorems", "lean_theorem_kinds"):
            with_date.pop(key, None), without.pop(key, None)
        assert with_date == without


@pytest.mark.parametrize(
    ("birth", "last_day"),
    # The Education Bureau's own examples for an expected date of 5 October 2021, in the Q&A on its Circular 16/2015
    # (July 2021): the period begins on 7 September and ends on these days.
    [("2021-10-05", "2022-01-10"), ("2021-10-11", "2022-01-16"), ("2021-09-29", "2022-01-04")],
)
def test_cap57_paternity_period_matches_the_education_bureau_examples(
    lean_bin: Path, birth: str, last_day: str
) -> None:
    first_day = "2021-09-07"
    period = _paternity_period("2021-10-05", birth)
    assert (min(period), max(period)) == (first_day, last_day)
    case = {
        "leave_type": "paternity", "confinement_or_birth_date": birth, "expected_date_of_confinement": "2021-10-05",
        "leave_days_requested": 1,
    }  # fmt: skip
    for day in (first_day, last_day):
        res = _assert_parity(lean_bin, leave_commencement_date=day, **case)
        assert (res["paid_days"], res["verification_tier"]) == (1, "tier3_lean4_proved")
    before = _assert_parity(lean_bin, leave_commencement_date=_day(first_day, -1), **case)
    assert "at most 4 weeks before" in before["error"] and "Leave out any earlier days" in before["error"]
    after = _assert_parity(lean_bin, leave_commencement_date=_day(last_day, 1), **case)
    assert "after the period" in after["verification_scope_note"]


def test_cap57_paternity_period_note_stays_true_beside_other_notes(lean_bin: Path) -> None:
    # The note on later days must not say that only they are in doubt: the whole leave or earlier days may be too.
    whole, late, earlier, later = "gives no paternity leave", "check both dates", "days before then", "days after the period"
    for starts, birth, parts in (
        ("2026-05-10", "2026-02-05", (whole, later)),
        ("2026-04-28", "2026-01-20", (whole, earlier, later)),
        ("2026-10-23", "2026-07-20", (late, later)),
        ("2026-09-03", "2026-06-01", (later,)),
    ):
        note = _assert_parity(
            lean_bin, leave_type="paternity", leave_commencement_date=starts, confinement_or_birth_date=birth,
            expected_date_of_confinement="2026-06-01",
        )["verification_scope_note"]  # fmt: skip
        assert tuple(part for part in (whole, late, earlier, later) if part in note) == parts
        assert "Only" not in note


def test_cap57_descriptions_ask_for_the_expected_date_after_an_early_birth() -> None:
    # Without the date, leave on an early birth is Tier 3 with no note, so the descriptions must say when to give it.
    properties = TOOLS[0]["inputSchema"]["properties"]
    for field in ("leave_commencement_date", "expected_date_of_confinement"):
        assert "born more than 4 weeks early" in properties[field]["description"]


def test_cap57_paternity_service_doubt_stays_with_an_expected_date(lean_bin: Path) -> None:
    # s.15H tests the 40 weeks for each day, so the note for a run that starts at 39 weeks is still needed.
    for weeks, days, doubtful in ((38, 5, False), (39, 5, True), (39, 1, False), (40, 5, False)):
        res = _assert_parity(
            lean_bin, leave_type="paternity", leave_commencement_date="2026-05-04",
            confinement_or_birth_date="2026-06-01", expected_date_of_confinement="2026-06-01",
            continuous_employment_weeks=weeks, leave_days_requested=days,
        )  # fmt: skip
        assert ("tested for each day" in res.get("verification_scope_note", "")) is doubtful
        assert res["verification_tier"] == ("tier1_official_vectors" if doubtful else "tier3_lean4_proved")


@pytest.mark.parametrize(
    ("expected", "earliest"),
    # s.2: 24 weeks of pregnancy is 16 weeks before an expected date at 40 weeks. Until 10 December 2020 the limit was
    # 28 weeks, 12 weeks before it. In the third case, 24 weeks fell on that day, so the limit is met a day later.
    [
        ("2026-06-01", "2026-02-09"),
        ("2021-04-02", "2020-12-11"),
        ("2021-04-01", "2020-12-11"),
        ("2020-06-01", "2020-03-09"),
    ],
)
def test_cap57_confinement_before_24_weeks_is_in_doubt(lean_bin: Path, expected: str, earliest: str) -> None:
    for confinement, doubtful in ((earliest, False), (_day(earliest, -1), True), (_day(earliest, -300), True)):
        res = _assert_parity(
            lean_bin, leave_type="maternity", leave_commencement_date=confinement, confinement_or_birth_date=confinement,
            expected_date_of_confinement=expected,
        )  # fmt: skip
        assert ("miscarriage" in res.get("verification_scope_note", "")) is doubtful, confinement
        assert res["verification_tier"] == ("tier1_official_vectors" if doubtful else "tier3_lean4_proved")
        # A child born alive is still born in a confinement, so the figures stay.
        assert res["paid_days"] == (98 if confinement >= "2020-12-11" else 70)


def test_cap57_coverage_looks_at_the_expected_date_until_the_confinement(lean_bin: Path) -> None:
    for expected, confinement, covered in (
        ("2027-03-31", None, True),
        ("2027-04-01", None, False),
        ("2027-04-01", "2027-03-31", True),
        ("2027-03-31", "2027-04-01", False),
    ):
        res = _assert_parity(
            lean_bin, leave_type="maternity", leave_commencement_date="2027-03-10", confinement_or_birth_date=confinement,
            expected_date_of_confinement=expected,
        )  # fmt: skip
        assert res["schedule_coverage_complete"] is covered, (expected, confinement)
    # Paternity leave may start after the expected date, so until the birth is known the later of the two counts.
    for starts, expected, birth, covered in (
        ("2027-03-31", "2027-03-31", None, True),
        ("2027-03-31", "2027-04-01", None, False),
        ("2027-04-01", "2027-03-31", None, False),
        ("2027-03-31", "2027-04-01", "2027-03-31", True),
        ("2027-04-01", "2027-03-31", "2027-03-31", False),
        ("2027-03-31", "2027-03-31", "2027-04-01", False),
    ):
        res = _assert_parity(
            lean_bin, leave_type="paternity", leave_commencement_date=starts, confinement_or_birth_date=birth,
            expected_date_of_confinement=expected,
        )  # fmt: skip
        assert res["schedule_coverage_complete"] is covered, (starts, expected, birth)


@pytest.mark.parametrize(
    ("birth", "last_day"),
    # s.15E(3)(b): 14 weeks from the birth. Schedule 10 s.4: 10 weeks for a birth before 11 December 2020.
    [("2020-12-10", "2021-02-17"), ("2020-12-11", "2021-03-18"), ("2024-02-29", "2024-06-05")],
)
def test_cap57_paternity_leave_after_the_statutory_period(lean_bin: Path, birth: str, last_day: str) -> None:
    last = dt.date.fromisoformat(last_day)
    for offset, days, late in ((0, 1, False), (1, 1, True), (0, 2, True), (-4, 5, False), (-3, 5, True), (1, 0, False)):
        res = _assert_parity(
            lean_bin,
            leave_type="paternity",
            leave_commencement_date=(last + dt.timedelta(days=offset)).isoformat(),
            confinement_or_birth_date=birth,
            leave_days_requested=days,
        )
        assert ("after the period" in res.get("verification_scope_note", "")) is late, (offset, days)
        assert res["verification_tier"] == ("tier1_official_vectors" if late else "tier3_lean4_proved")


def test_cap57_two_doubts_are_both_reported(lean_bin: Path) -> None:
    for case, parts in (
        ({"leave_commencement_date": "2019-01-20"}, ("supply the actual date", "tested for each day")),
        (
            {"leave_commencement_date": "2026-12-18", "confinement_or_birth_date": "2026-06-01"},
            ("tested for each day", "after the period"),
        ),
    ):
        res = _assert_parity(lean_bin, leave_type="paternity", continuous_employment_weeks=39, **case)
        assert all(part in res["verification_scope_note"] for part in parts)


def test_cap57_same_totals_different_records(lean_bin: Path) -> None:
    # 37 months and 4 days used: used after the last month accrued, or before it.
    late, early = [*_months(1, 37), -4], [*_months(1, 36), -4, *_months(37, 37)]
    assert (_replay_record(late), _replay_record(early)) == ((32, 84), (36, 84))
    res = _assert_parity(lean_bin, completed_continuous_months=37, prior_used_paid_sickness_days=4)
    assert res["available_sickness_balance"] == 120
    assert res["verification_tier"] == "tier1_official_vectors"
    assert "highest possible balance" in res["verification_scope_note"]
    exact = _assert_parity(
        lean_bin,
        completed_continuous_months=37,
        accumulated_paid_sickness_days_override=116,
        category_1_sickness_days_override=32,
        leave_days_requested=120,
    )
    assert exact["paid_days"] == 116 and exact["total_statutory_pay_cents"] == 9_280_000
    assert exact["verification_tier"] == "tier3_lean4_proved"

    # 16 months and 4 days used at the end leave 32 + 4, so the 33rd day is a category 2 day.
    assert _replay_record([*_months(1, 16), -4]) == (32, 4)
    totals = {"completed_continuous_months": 16, "leave_days_requested": 33}
    unsplit = _assert_parity(lean_bin, prior_used_paid_sickness_days=4, **totals)
    assert unsplit["verification_tier"] == "tier2_boundary_swept"
    assert "category 1 and 2 split" in unsplit["verification_scope_note"]
    recorded = _assert_parity(
        lean_bin, accumulated_paid_sickness_days_override=36, category_1_sickness_days_override=32, **totals
    )
    assert recorded["cat2_hospital_certificate_required"] is True
    assert recorded["verification_tier"] == "tier3_lean4_proved"
    assert recorded["total_statutory_pay_cents"] == unsplit["total_statutory_pay_cents"]


def test_cap57_balances_match_random_records() -> None:
    """Whenever the tool raises no doubt, its balances match the record; its total is never too low."""
    rng = random.Random(37)
    exact = doubtful = 0
    for _ in range(2000):
        months = rng.randint(1, 60)
        events: list[int] = []
        used = 0
        for days in _months(1, months):
            events.append(days)
            balance = sum(_replay_record(events))
            if balance and rng.random() < 0.08:
                taken = rng.randint(1, balance)
                events.append(-taken)
                used += taken
        cat1, cat2 = _replay_record(events)
        args = {k: v for k, v in DEFAULTS.items() if v is not None}
        args |= {"completed_continuous_months": months, "prior_used_paid_sickness_days": used}
        res = execute_tool(TOOL, args)
        assert cat1 + cat2 <= res["available_sickness_balance"] <= cat1 + cat2 + used
        if res["verification_tier"] != "tier1_official_vectors":
            assert res["available_sickness_balance"] == cat1 + cat2, events
        if res["verification_tier"] == "tier3_lean4_proved":
            assert (res["cat1_balance_days"], res["cat2_balance_days"]) == (cat1, cat2), events
            exact += 1
        else:
            doubtful += 1
        del args["prior_used_paid_sickness_days"]
        args |= {"accumulated_paid_sickness_days_override": cat1 + cat2}
        for extra in ({}, {"category_1_sickness_days_override": cat1}):
            recorded = execute_tool(TOOL, args | extra)
            assert recorded["available_sickness_balance"] == cat1 + cat2
            if recorded["verification_tier"] == "tier3_lean4_proved":
                assert (recorded["cat1_balance_days"], recorded["cat2_balance_days"]) == (cat1, cat2)
            assert extra == {} or recorded["verification_tier"] == "tier3_lean4_proved"
    assert exact > 300 and doubtful > 300


@pytest.mark.parametrize("leave", LEAVE_TYPES)
def test_cap57_receipt_steps_down_past_coverage(lean_bin: Path, leave: str) -> None:
    for starts in (COVERED_UNTIL, "2027-04-01", "2099-12-31"):
        for actual in (None, starts):
            res = _assert_parity(
                lean_bin, leave_type=leave, leave_commencement_date=starts, confinement_or_birth_date=actual
            )
            covered = starts <= COVERED_UNTIL
            no_birth_date = leave == "paternity" and actual is None
            assert res["schedule_coverage_complete"] is covered
            assert (res["verification_tier"] == "tier3_lean4_proved") is (covered and not no_birth_date)
            assert ("verification_scope_note" in res) is no_birth_date


def test_cap57_note_never_names_a_tier_it_does_not_have(lean_bin: Path) -> None:
    # Both reasons to step down at once: the note explains the doubt and leaves the tier to its own field.
    res = _assert_parity(
        lean_bin,
        leave_commencement_date="2027-04-01",
        completed_continuous_months=16,
        prior_used_paid_sickness_days=4,
    )
    assert res["verification_tier"] == "tier1_official_vectors"
    assert "tier" not in res["verification_scope_note"]


def test_cap57_leave_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(161)
    dates = (
        "2015-02-26", "2015-02-27", "2015-06-04", "2018-10-13", "2019-01-17", "2019-01-18", "2020-09-05",
        "2020-12-10", "2020-12-11", "2026-12-18", "2027-03-31", "2027-04-01",
    )  # fmt: skip
    tiers: set[str] = set()
    expected_dates = {(leave, ok): 0 for leave in ("maternity", "paternity") for ok in (True, False)}
    for _ in range(400):
        total = rng.choice((0, 1, 36_500_000, rng.randint(0, 10**9), rng.randint(0, 10**15)))
        period = rng.choice((365, 366, rng.randint(1, 366)))
        balance = rng.choice((None, None, 36, 120, rng.randint(0, 121)))
        leave, starts = rng.choice(LEAVE_TYPES), rng.choice(dates)
        expected = _day(starts, rng.choice((14, 28, rng.randint(10, 130)))) if rng.random() < 0.4 else None
        res = _assert_parity(
            lean_bin,
            leave_type=leave,
            leave_commencement_date=starts,
            confinement_or_birth_date=rng.choice((None, starts, _day(starts, rng.randint(0, 40)), rng.choice(dates))),
            expected_date_of_confinement=expected if leave != "sickness" or rng.random() < 0.1 else None,
            total_wages_12m_cents=total,
            excluded_wages_12m_cents=rng.choice((0, 0, rng.randint(0, total), total + 1)),
            period_calendar_days=period,
            excluded_days_12m=rng.choice((0, 0, rng.randint(0, period - 1), period)) if period < 366 else 0,
            continuous_employment_weeks=rng.choice((39, 40, rng.randint(0, 5001))),
            completed_continuous_months=rng.choice((None, 0, 1, 15, 16, 36, 37, rng.randint(0, 1201))),
            prior_used_paid_sickness_days=rng.choice((0, rng.randint(0, 40))) if balance is None else 0,
            accumulated_paid_sickness_days_override=balance,
            category_1_sickness_days_override=None if balance is None else rng.choice((None, rng.randint(0, 37))),
            leave_days_requested=rng.choice((None, rng.randint(0, 121))),
            has_continuous_contract=rng.random() < 0.85,
            has_medical_or_statutory_certificate=rng.random() < 0.85,
            is_pregnancy_related_sickness=rng.random() < 0.3,
        )
        tiers.add(res.get("verification_tier", "rejected"))
        if leave != "sickness" and expected is not None:
            expected_dates[leave, res["ok"]] += 1
    assert tiers == {"tier3_lean4_proved", "tier2_boundary_swept", "tier1_official_vectors", "rejected"}
    assert min(expected_dates.values()) > 10


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("leave_type", "annual"),
        ("leave_commencement_date", "2026-02-30"),
        ("confinement_or_birth_date", "2026-2-03"),
        ("confinement_or_birth_date", ""),
        ("expected_date_of_confinement", "2026-2-03"),
        ("total_wages_12m_cents", "1_000"),
        ("total_wages_12m_cents", "-1"),
        ("total_wages_12m_cents", str(10**15 + 1)),
        ("continuous_employment_weeks", "-1"),
        ("flags", "8"),
        ("completed_continuous_months", "1.5"),
        ("category_1_sickness_days_override", "-"),
        ("leave_days_requested", ""),
    ],
)
def test_cap57_lean_cli_rejects_malformed_input(lean_bin: Path, field: str, value: str) -> None:
    args = _cli_args({})
    args[[*DEFAULTS, "flags"].index(field)] = value
    code, out = _run_lean(lean_bin, args)
    assert code == 1 and out["ok"] is False and out["error"]
