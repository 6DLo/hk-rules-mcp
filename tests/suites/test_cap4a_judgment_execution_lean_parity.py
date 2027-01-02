"""Python and Lean must give the same whole receipt, or the same error message, for `hk_judgment_execution_eval` (#446).

`fact_provenance` and `lean_theorem_kinds` are added by the Python layer, so they are left out. The holidays on file are arguments of the Lean
command. The periods and limits are written out in the Lean model, and must match the fact file. For input of the wrong JSON type, or a date that
does not exist, both sides must refuse, but the message comes from the Python layer.
"""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap4a_judgment_execution import DEBTOR_STATUS, LEAN_THEOREMS, LEAVE_GROUNDS, METHODS, WRITS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_judgment_execution_eval"
NAME = "cap4a_judgment_execution.json"
PYTHON_ONLY = {"fact_provenance", "lean_theorem_kinds"}
DAY = timedelta(days=1)


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else ROOT / ".lake" / "build" / "bin" / ("hk-rules.exe" if os.name == "nt" else "hk-rules")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ",".join(map(_text, value)) + "]"
    return str(value)


def _lean(binary: Path, case: dict[str, Any]) -> dict[str, Any]:
    calendar = [",".join(sorted(mcp_server.load_holidays())), ",".join(map(str, sorted(mcp_server.load_holiday_coverage_years())))]
    fields = [key if value is None else f"{key}={_text(value)}" for key, value in case.items() if key != "mode"]
    proc = subprocess.run([str(binary), "cap4a-execution", case["mode"], *calendar, *fields], check=False, capture_output=True, encoding="utf-8",
                          timeout=15)
    assert proc.stdout.strip(), (case, proc.stderr)
    receipt = json.loads(proc.stdout)
    assert receipt["ok"] is (proc.returncode == 0), (case, receipt)
    return receipt


def _python(case: dict[str, Any]) -> dict[str, Any]:
    try:
        receipt = execute_tool(TOOL, case)
    except ValueError as error:
        return {"ok": False, "error": str(error)}
    return {key: value for key, value in receipt.items() if key not in PYTHON_ONLY}


def _same(binary: Path, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare every case, and return the receipts."""
    expected = [_python(case) for case in cases]
    with ThreadPoolExecutor(4) as pool:
        for case, python, lean in zip(cases, expected, pool.map(lambda case: _lean(binary, case), cases), strict=True):
            assert python == lean, case
    return expected


def _near(rng: random.Random, day: date, spread: int = 6) -> str:
    return (day + rng.randrange(-spread, spread + 1) * DAY).isoformat()


def _later(day: date, years: int) -> date:
    return date(day.year + years, day.month, min(day.day, 28))


def test_every_cited_theorem_is_a_general_property() -> None:
    for names in LEAN_THEOREMS.values():
        assert len(names) == len(set(names))
        assert {LEAN_THEOREM_KINDS.get(name) for name in names} == {GENERAL_PROPERTY}


def test_the_lean_constants_match_the_fact_file() -> None:
    source = (ROOT / "HKRules" / "Rules" / "Cap4A" / "JudgmentExecution.lean").read_text(encoding="utf-8")
    lean = {name: int(value) for name, value in re.findall(r"^def (\w+) : Nat := (\d+)$", source, re.M)}
    facts = json.loads((ROOT / "facts" / NAME).read_text(encoding="utf-8"))
    enforce, writ, service = facts["enforce"], facts["writ"], facts["service"]
    assert {
        "leaveAfterYears": enforce["leave_after_years"], "summaryPossessionMonths": enforce["summary_possession_leave_after_months"],
        "leaveOrderYears": enforce["leave_order_lasts_years"], "enforcementYears": enforce["enforcement_years"],
        "interestYears": enforce["interest_years"], "garnisheeDays": service["garnishee_days_before_hearing"],
        "garnisheeMinCents": service["garnishee_min_judgment_cents"],
    }.items() <= lean.items()
    assert {lean["writYears"] * 12} == set(writ.values())
    assert {lean["countedDays"]} == {service[key] for key in
                                     ("debtor_days_after_garnishee", "debtor_days_before_hearing", "charging_order_days_before_hearing")}
    year, month, day = facts["judgments_from"].split("-")
    assert f"def firstDate : YMD := {{ year := {year}, month := {int(month)}, day := {int(day)} }}" in source


def test_the_suite_vectors(lean_bin: Path) -> None:
    vectors = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]
    receipts = _same(lean_bin, [vector["input"] for vector in vectors])
    for vector, receipt in zip(vectors, receipts, strict=True):
        assert {key: receipt[key] for key in vector["expect"]} == vector["expect"]


def test_enforce(lean_bin: Path) -> None:
    rng = random.Random(446)
    cases = []
    for by in METHODS:
        for judgment in ("2020-03-10", "2020-02-29", "2014-06-06", "2026-11-30", "2014-04-20"):
            start = date.fromisoformat(judgment)
            cases.append({"mode": "enforce", "enforcement_by": by, "judgment_date": judgment})
            cases += [{**cases[-1], "debtor_status": status, "step_date": _near(rng, _later(start, 6), 3)} for status in DEBTOR_STATUS]
            cases += [{"mode": "enforce", "enforcement_by": by, "judgment_date": judgment, "enforceable_from": (start + 30 * DAY).isoformat(), "step_date": _near(rng, _later(start, 12) + 30 * DAY, 4)}
                      for _ in range(2)]
            for step in (_later(start, 6), _later(start, 12), start + 90 * DAY):
                cases += [{"mode": "enforce", "enforcement_by": by, "judgment_date": judgment, "step_date": max(start.isoformat(), _near(rng, step, 3))} for _ in range(3)]
    for _ in range(500):
        judgment = date(1991, 7, 1) + rng.randrange(13500) * DAY
        case: dict[str, Any] = {"mode": "enforce", "enforcement_by": rng.choice(METHODS), "judgment_date": judgment.isoformat()}
        if rng.random() < 0.3:
            case["enforceable_from"] = (judgment + rng.randrange(-1, 700) * DAY).isoformat()
        if rng.random() < 0.8:
            case["step_date"] = _near(rng, rng.choice([_later(judgment, 6), _later(judgment, 12), judgment + 91 * DAY, date(2020, 3, 16), date(2027, 1, 1)]))
        if rng.random() < 0.2:
            case["registered_from_outside"] = rng.random() < 0.7
        if rng.random() < 0.4:
            case["debtor_status"] = rng.choice(list(DEBTOR_STATUS))
        if rng.random() < 0.3 and case["enforcement_by"] in WRITS:
            case["leave_grounds"] = rng.sample(list(LEAVE_GROUNDS), rng.randrange(1, 5))
        if rng.random() < 0.3 and case["enforcement_by"] in WRITS:
            case["leave_order_date"] = _near(rng, date.fromisoformat(case.get("step_date", "2026-05-04")) - rng.choice([3, 365]) * DAY)
        cases.append(case)
    # A day in the first closure of 2020, and periods that end in the second one or later, or have ended.
    for end in (date(2020, 2, 3), date(2020, 3, 20), date(2020, 3, 25), date(2020, 8, 5), date(2024, 3, 4)):
        for by in ("garnishee", "money_writ", "possession_writ_order_113", "writ_in_aid"):
            for years in (6, 12):
                cases.append({"mode": "enforce", "enforcement_by": by, "judgment_date": _later(end, -years).isoformat(), "step_date": "2020-03-02"})
    for judgment, step in (("2028-09-25", "2028-12-25"), ("2026-09-25", "2026-12-25"), ("2019-12-10", "2020-03-09")):
        cases.append({"mode": "enforce", "enforcement_by": "possession_writ_order_113", "judgment_date": judgment, "step_date": step, "leave_grounds": ["party_changed"]})
    for judgment, order in (("2008-03-07", "2019-03-07"), ("2014-06-06", "2025-06-06")):
        cases.append({"mode": "enforce", "enforcement_by": "writ_in_aid", "judgment_date": judgment, "leave_order_date": order})
    for step in ("2027-01-25", "2027-01-26", "2028-01-18"):  # The 12 years end about a year later, or soon.
        cases.append({"mode": "enforce", "enforcement_by": "garnishee", "judgment_date": "2016-01-26", "step_date": step})
    # Ends near a long closure, or near the first and last years with holidays on file.
    for end in (date(2020, 1, 27), date(2020, 3, 10), date(2020, 3, 20), date(2020, 5, 26), date(2022, 4, 20), date(2025, 1, 1), date(2027, 12, 31), date(2028, 12, 25)):
        for offset in (-20, -8, -7, -6, -1, 0, 1, 7, 8, 9):
            cases.append({"mode": "enforce", "enforcement_by": rng.choice(METHODS), "judgment_date": _later(end, -12).isoformat(), "step_date": (end + offset * DAY).isoformat()})
            cases.append({"mode": "enforce", "enforcement_by": rng.choice(WRITS), "judgment_date": _later(end, -6).isoformat(), "step_date": (end + offset * DAY).isoformat(),
                          "leave_order_date": _later(end, -1).isoformat()})
    receipts = _same(lean_bin, cases)
    assert {receipt.get("leave_needed", "error") for receipt in receipts} == {"yes", "no", "unclear", None, "error"}
    assert {receipt["twelve_years"]["status"] for receipt in receipts if receipt["ok"]} == {"in_time", "unclear", "over", None}


def test_writ(lean_bin: Path) -> None:
    rng = random.Random(4462)
    cases = []
    for _ in range(600):
        issued = rng.choice([date(2018, 1, 1) + rng.randrange(3300) * DAY, date(2024, 2, 29), date(2027, 3, 1)])
        case: dict[str, Any] = {"mode": "writ", "issue_date": issued.isoformat()}
        orders = sorted({issued + rng.randrange(-1 if rng.random() < 0.05 else 0, 900) * DAY for _ in range(rng.choice([0, 0, 1, 2, 3]))})
        if orders:
            case["extension_order_dates"] = [order.isoformat() for order in orders]
        latest = max([issued, *orders])
        if rng.random() < 0.4:
            summons = issued + rng.randrange(500) * DAY
            case["interpleader_summons_date"], latest = summons.isoformat(), max(latest, summons)
            if rng.random() < 0.7:
                ended = summons + rng.randrange(400) * DAY
                case["interpleader_ended_date"], latest = ended.isoformat(), max(latest, ended)
        if rng.random() < 0.7:
            until = _python(case).get("valid_until")
            case["check_date"] = _near(rng, date.fromisoformat(until), 4) if until and rng.random() < 0.8 else latest.isoformat()
        cases.append(case)
    for day in ("2027-03-09", "2027-03-10"):  # The last day of the writ, and the day after.
        cases += [{"mode": "writ", "issue_date": "2026-03-10", **more} for more in (
            {"extension_order_dates": [day]}, {"interpleader_summons_date": day}, {"check_date": day},
            {"interpleader_summons_date": "2026-05-04", "interpleader_ended_date": "2026-05-04", "extension_order_dates": ["2027-05-04", "2028-05-04"]},
        )]
    for issued, check in (("2027-01-02", "2028-01-04"), ("2027-01-02", "2027-12-31"), ("2026-01-05", "2027-01-02"), ("2026-01-05", "2027-01-04"), ("2019-03-20", "2020-03-16"),
                          ("2019-03-20", "2020-01-24"), ("2019-03-11", "2020-02-10"), ("2019-03-26", "2020-03-02"), ("2019-06-03", "2020-03-02"), ("2018-06-04", "2020-03-02"),
                          ("2027-01-28", "2027-06-01"), ("2026-12-28", "2027-12-25")):
        cases += [{"mode": "writ", "issue_date": issued}, {"mode": "writ", "issue_date": issued, "check_date": check}]
    receipts = _same(lean_bin, cases)
    assert {(receipt["apply_to_extend"] or {"status": "going_on"})["status"] for receipt in receipts if receipt["ok"]} \
        == {"in_time", "unclear", "over", "going_on", None}
    assert any("made after the writ had run out" in note for receipt in receipts for note in receipt.get("notes", []))


def test_service(lean_bin: Path) -> None:
    rng = random.Random(4463)
    cases: list[dict[str, Any]] = []
    for _ in range(700):
        hearing = date(2025, 1, 15) + rng.randrange(1090) * DAY
        case: dict[str, Any] = {"mode": "service", "process": rng.choice(["garnishee", "garnishee", "charging_order"]), "hearing_date": hearing.isoformat()}
        if case["process"] == "garnishee":
            if rng.random() < 0.4:
                case["judgment_sum_cents"] = rng.choice([1, 99999, 100000, 10**15, 0, 10**15 + 1])
            if rng.random() < 0.8:
                case["garnishee_served_date"] = (hearing - rng.randrange(-1, 34) * DAY).isoformat()
                if rng.random() < 0.7:
                    case["debtor_served_date"] = (hearing - rng.randrange(20) * DAY).isoformat()
        elif rng.random() < 0.8:
            case["documents_served_date"] = (hearing - rng.randrange(20) * DAY).isoformat()
        cases.append(case)
    receipts = _same(lean_bin, cases)
    statuses = {(receipt["debtor"] or receipt["documents"])["status"] for receipt in receipts if receipt["ok"]}
    assert statuses == {"in_time", "unclear", "late", "too_soon", None}


def test_error_messages(lean_bin: Path) -> None:
    enforce = {"mode": "enforce", "enforcement_by": "money_writ", "judgment_date": "2020-03-10"}
    writ = {"mode": "writ", "issue_date": "2026-03-10"}
    service = {"mode": "service", "process": "garnishee", "hearing_date": "2026-06-30"}
    receipts = _same(lean_bin, [
        {"mode": "enforce"}, {"mode": "writ"}, {"mode": "service"}, {**enforce, "issue_date": "2026-03-10"}, {**writ, "check_date": None},
        {**enforce, "enforcement_by": "mareva"}, {**enforce, "debtor_status": "insolvent"}, {**enforce, "judgment_date": "1991-06-30"}, {**enforce, "judgment_date": "2100-01-01"},
        {**enforce, "judgment_date": "1899-01-01"}, {**enforce, "step_date": "2020-03-09"}, {**enforce, "leave_grounds": []},
        {**enforce, "leave_grounds": ["other"]}, {**enforce, "leave_grounds": ["party_changed", "party_changed"]},
        {**enforce, "enforcement_by": "garnishee", "leave_grounds": ["party_changed"], "leave_order_date": "2026-05-04"},
        {**enforce, "enforceable_from": "2021-01-04", "step_date": "2021-01-03"}, {**enforce, "leave_order_date": "2020-03-09"},
        {**writ, "extension_order_dates": []}, {**writ, "extension_order_dates": ["2027-01-04"] * 51},
        {**writ, "extension_order_dates": ["2027-01-04", "2027-01-04"]}, {**writ, "interpleader_ended_date": "2026-05-04"},
        {**writ, "interpleader_summons_date": "2027-03-10"}, {**service, "process": "freezing"}, {**service, "hearing_date": "2026-06-28"},
        {**service, "hearing_date": "2028-06-30"}, {**service, "hearing_date": "2025-01-10"}, {**service, "hearing_date": "2025-01-20"},
        *({**service, "process": "charging_order", "hearing_date": day} for day in ("2025-01-02", "2025-01-06", "2025-01-13")), {**service, "debtor_served_date": "2026-06-10"},
        {**service, "documents_served_date": "2026-06-10"},
        {**service, "process": "charging_order", "judgment_sum_cents": 1, "debtor_served_date": "2026-06-10"},
        {**service, "hearing_date": "2027-12-31", "garnishee_served_date": "2027-12-28"},
        {**service, "garnishee_served_date": "2026-06-30"}, {**service, "judgment_sum_cents": 0},
        *({**writ, "issue_date": raw} for raw in (" 2026-03-10", "2026-03-10 ", "2026-03-10\n", " 1899-01-01", "1899-01-01 ", "\u00a02026-03-10")),
        {**writ, "check_date": "2026-04-01 "}, {**enforce, "step_date": " 2026-03-10"}, {**service, "hearing_date": "2026-06-30 "},
        {**writ, "extension_order_dates": ["2026-04-01", " 2026-05-04"]},
    ])
    assert not any(receipt["ok"] for receipt in receipts)
