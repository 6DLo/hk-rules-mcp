"""Python and Lean must give the same whole receipt, or the same error message, for `hk_pleading_deadline_eval` (#443).

`fact_provenance` and `lean_theorem_kinds` are added by the Python layer, so they are left out. The holidays on file are arguments of the Lean
command. The periods are written out in the Lean model, and must match the fact file.
"""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap4a_pleading_deadlines import COURTS, LAST_PLEADINGS, LEAN_THEOREMS, PLEADING_SERVICE, STEPS, WRIT_SERVICE

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_pleading_deadline_eval"
NAME = "cap4a_pleading_deadlines.json"
PYTHON_ONLY = {"fact_provenance", "lean_theorem_kinds"}
DAY = timedelta(days=1)
FIRST, DAYS = date(2025, 1, 1), 1095


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else ROOT / ".lake" / "build" / "bin" / ("hk-rules.exe" if os.name == "nt" else "hk-rules")
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _lean(binary: Path, case: dict[str, Any]) -> dict[str, Any]:
    calendar = [",".join(sorted(mcp_server.load_holidays())), ",".join(map(str, sorted(mcp_server.load_holiday_coverage_years())))]
    fields = [key if value is None else f"{key}={str(value).lower() if isinstance(value, bool) else value}" for key, value in case.items()]
    proc = subprocess.run([str(binary), "cap4a-pleadings", *calendar, *fields], check=False, capture_output=True, encoding="utf-8", timeout=15)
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
    receipts = []
    for case in cases:
        receipts.append(_python(case))
        assert receipts[-1] == _lean(binary, case), case
    return receipts


def _pleading(rng: random.Random, day: date) -> dict[str, Any]:
    fields: dict[str, Any] = {"pleading_served_date": day.isoformat(), "pleading_service": rng.choice(PLEADING_SERVICE)}
    if fields["pleading_service"] == "by_hand" and rng.random() < 0.5:
        fields["served_after_4pm"] = rng.random() < 0.7
    return fields


def _case(rng: random.Random, step: str) -> dict[str, Any]:
    day = FIRST + rng.randrange(DAYS) * DAY
    case: dict[str, Any] = {"step": step, "court": rng.choice(COURTS)}
    if rng.random() < 0.2:
        case["time_runs_in_summer_vacation"] = rng.random() < 0.8
    if step == "statement_of_claim":
        return {**case, "intention_to_defend_date": day.isoformat()}
    if step == "reply":
        return {**case, **_pleading(rng, day)}
    if step == "close_of_pleadings":
        return {**case, "last_pleading": rng.choice(LAST_PLEADINGS), **_pleading(rng, day)}
    if step == "defence" and rng.random() < 0.15:
        return {**case, "defence_order_date": day.isoformat()}
    if step == "defence" and rng.random() < 0.25:
        case["acknowledgment_due_date"] = day.isoformat()
    else:
        case |= {"writ_date": day.isoformat(), "writ_service": rng.choice(WRIT_SERVICE)}
    case["claim_indorsed_on_writ"] = rng.random() < 0.5
    if step == "defence" and not case["claim_indorsed_on_writ"]:
        case |= _pleading(rng, day + rng.randrange(-2, 60) * DAY)
    return case


def test_every_cited_theorem_is_a_general_property() -> None:
    for names in LEAN_THEOREMS.values():
        assert len(names) == len(set(names))
        assert {LEAN_THEOREM_KINDS.get(name) for name in names} == {GENERAL_PROPERTY}


def test_the_lean_constants_match_the_fact_file() -> None:
    source = (ROOT / "HKRules" / "Rules" / "Cap4A" / "PleadingDeadlines.lean").read_text(encoding="utf-8")
    lean = {re.sub(r"([A-Z])", r"_\1", name).lower(): int(value) for name, value in re.findall(r"^def (\w+) : Nat := (\d+)$", source, re.M)}
    facts = json.loads((ROOT / "facts" / NAME).read_text(encoding="utf-8"))
    assert lean == {key: value for key, value in facts.items() if isinstance(value, int)}
    year, month, day = map(int, facts["high_court_electronic_service_from"].split("-"))
    assert f"def highCourtElectronicFrom : YMD := {{ year := {year}, month := {month}, day := {day} }}" in source


def test_the_suite_vectors(lean_bin: Path) -> None:
    vectors = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]
    receipts = _same(lean_bin, [vector["input"] for vector in vectors])
    for vector, receipt in zip(vectors, receipts, strict=True):
        assert {key: receipt[key] for key in vector["expect"]} == vector["expect"]


@pytest.mark.parametrize("step", STEPS)
def test_random_cases(lean_bin: Path, step: str) -> None:
    rng = random.Random(f"443 {step}")
    receipts = _same(lean_bin, [_case(rng, step) for _ in range(900 if step == "defence" else 450)])
    assert {receipt.get("verification_tier", "error") for receipt in receipts} == {"tier1_official_vectors", "tier3_lean4_proved", "error"}


@pytest.mark.parametrize("court", COURTS)
def test_every_day_on_file(lean_bin: Path, court: str) -> None:
    """One plain case for each step on each day of 2026, and around the ends of the years on file."""
    days = [date(2026, 1, 1) + n * DAY for n in range(365)] + [date(2025, 1, 1) + n * DAY for n in range(10)] + [date(2027, 11, 20) + n * DAY for n in range(42)]
    cases = []
    for day in map(date.isoformat, days):
        writ = {"court": court, "writ_date": day, "writ_service": "direct", "claim_indorsed_on_writ": True}
        cases += [{"step": "defence", **writ}, {"step": "acknowledgment", **writ, "claim_indorsed_on_writ": False},
                  {"step": "reply", "court": court, "pleading_served_date": day, "pleading_service": "by_hand"}]
    _same(lean_bin, cases)


def test_days_on_which_an_answer_changes(lean_bin: Path) -> None:
    """Around the Summer Vacation, 4 p.m., the long holidays and the first day of electronic service in the High Court."""
    days = [date(2026, 7, 27) + n * DAY for n in range(10)] + [date(2026, 8, 27) + n * DAY for n in range(8)] \
        + [date(2026, 4, 1) + n * DAY for n in range(9)] + [date(2025, 6, 28) + n * DAY for n in range(4)]
    cases: list[dict[str, Any]] = []
    for court in COURTS:
        for day in map(date.isoformat, days):
            for service in PLEADING_SERVICE:
                for late in ((False, True) if service == "by_hand" else (None,)):
                    served = {"pleading_served_date": day, "pleading_service": service, **({} if late is None else {"served_after_4pm": late})}
                    cases += [{"step": "reply", "court": court, **served}, {"step": "close_of_pleadings", "court": court, "last_pleading": "defence_only", **served}]
            for service in WRIT_SERVICE:
                for indorsed in (True, False):
                    writ = {"court": court, "writ_date": day, "writ_service": service, "claim_indorsed_on_writ": indorsed}
                    cases += [{"step": "acknowledgment", **writ}, *([{"step": "defence", **writ}] if indorsed else [])]
        # The statement of claim is served around a closed last day to acknowledge service.
        for due in ("2026-07-01", "2026-04-03", "2026-09-05"):
            for n in range(-2, 7):
                claim = (date.fromisoformat(due) + n * DAY).isoformat()
                cases.append({"step": "defence", "court": court, "acknowledgment_due_date": due, "claim_indorsed_on_writ": False,
                              "pleading_served_date": claim, "pleading_service": "post"})
    _same(lean_bin, cases)


def test_error_messages(lean_bin: Path) -> None:
    writ = {"writ_date": "2026-03-02", "writ_service": "direct"}
    served = {"pleading_served_date": "2026-03-10", "pleading_service": "by_hand"}
    acknowledgment = {"step": "acknowledgment", "court": "high_court", **writ, "claim_indorsed_on_writ": True}
    defence = {"step": "defence", "court": "high_court"}
    reply = {"step": "reply", "court": "high_court", **served}
    receipts = _same(lean_bin, [
        {"step": "appeal", "court": "high_court"}, {"step": "reply"}, {"step": "reply", "court": "high_court"}, {**reply, "court": "lands_tribunal"},
        {**reply, "court": None}, {**reply, "writ_date": "2026-03-02"}, {**reply, "pleading_service": "fax"}, {**reply, "pleading_served_date": "2024-12-31"},
        {**reply, "pleading_served_date": "2028-01-03"}, {**reply, "pleading_served_date": "1899-01-01"}, {**reply, "pleading_served_date": "2027-12-20"},
        {**reply, "pleading_service": "post", "served_after_4pm": True}, {**reply, "pleading_service": "post", "served_after_4pm": False},
        {**reply, "pleading_service": "electronic", "pleading_served_date": "2025-06-29"},
        {**acknowledgment, "writ_service": "electronic", "writ_date": "2025-06-29"}, {**acknowledgment, "writ_service": "email"},
        {**acknowledgment, "writ_date": "2027-12-31"}, {**acknowledgment, "intention_to_defend_date": "2026-03-10"},
        defence, {**defence, **writ}, {**defence, **writ, "claim_indorsed_on_writ": False}, {**defence, **writ, "claim_indorsed_on_writ": True, **served},
        {**defence, **writ, "claim_indorsed_on_writ": False, **served, "pleading_served_date": "2026-03-01"},
        {**defence, "acknowledgment_due_date": "2026-03-30"}, {**defence, "acknowledgment_due_date": "2026-03-30", **writ, "claim_indorsed_on_writ": True},
        {**defence, "defence_order_date": "2026-03-30", **writ, "claim_indorsed_on_writ": True, **served, "acknowledgment_due_date": "2026-03-30"},
        {"step": "statement_of_claim", "court": "high_court"}, {"step": "close_of_pleadings", "court": "high_court", **served},
        {"step": "close_of_pleadings", "court": "high_court", **served, "last_pleading": "rejoinder"},
    ])
    assert not any(receipt["ok"] for receipt in receipts)
