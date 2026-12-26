"""Python and Lean must give the same whole receipt, or the same error message, for `hk_limitation_civil_forum_eval` (#358).

`fact_provenance` and `lean_theorem_kinds` are added by the Python layer, so they are left out. The court holidays on file are arguments of the
Lean command, so the comparison can also be made with other holidays. The long closures and all the periods and limits are written out in the
Lean model, and must match the fact file. For input of the wrong JSON type, or a date that does not exist, both sides must refuse, but the
message comes from the Python layer.
"""

from __future__ import annotations

import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp import mcp_server
from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap347_cap336_limitation_forum import CLAIM_FIELDS, FORUM_LEAN_THEOREMS, LIMITATION_LEAN_THEOREMS, UNSURE_DAYS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_limitation_civil_forum_eval"
NAME = "cap347_cap336_limitation_forum.json"
COMMANDS = {"limitation": "cap347-limitation", "forum": "cap336-forum"}
PYTHON_ONLY = {"fact_provenance", "lean_theorem_kinds"}
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
DAY = timedelta(days=1)
FACTS = json.loads((ROOT / "facts" / NAME).read_text(encoding="utf-8"))
# The general holidays of 2020 and 2022, as gazetted, which are not on file. test_cap347_cap336_limitation_forum.py uses the same ones.
MORE_HOLIDAYS = [
    *("2020-01-01", "2020-01-25", "2020-01-27", "2020-01-28", "2020-04-04", "2020-04-10", "2020-04-11", "2020-04-13", "2020-04-30", "2020-05-01"),
    *("2020-06-25", "2020-07-01", "2020-10-01", "2020-10-02", "2020-10-26", "2020-12-25", "2020-12-26"),
    *("2022-01-01", "2022-02-01", "2022-02-02", "2022-02-03", "2022-04-05", "2022-04-15", "2022-04-16", "2022-04-18", "2022-05-02", "2022-05-09"),
    *("2022-06-03", "2022-07-01", "2022-09-12", "2022-10-01", "2022-10-04", "2022-12-26", "2022-12-27"),
]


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
    calendar = []
    if case["mode"] == "limitation":
        calendar = [",".join(sorted(mcp_server.load_holidays())), ",".join(map(str, sorted(mcp_server.load_holiday_coverage_years())))]
    fields = [key if value is None else f"{key}={_text(value)}" for key, value in case.items()]
    proc = subprocess.run([str(binary), COMMANDS[case["mode"]], *calendar, *fields], check=False, capture_output=True, encoding="utf-8", timeout=15)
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


def _with_the_holidays_of_2020_and_2022(monkeypatch: pytest.MonkeyPatch) -> None:
    holidays, years = mcp_server.load_holidays(), mcp_server.load_holiday_coverage_years()
    monkeypatch.setattr(mcp_server, "load_holidays", lambda: {**holidays, **dict.fromkeys(MORE_HOLIDAYS, "holiday")})
    monkeypatch.setattr(mcp_server, "load_holiday_coverage_years", lambda: years | {2020, 2022})


# --- Theorems --------------------------------------------------------------------------------------------


def test_every_cited_theorem_is_a_general_property() -> None:
    assert set(LIMITATION_LEAN_THEOREMS) == set(CLAIM_FIELDS)
    for names in (*LIMITATION_LEAN_THEOREMS.values(), *FORUM_LEAN_THEOREMS.values()):
        assert len(names) == len(set(names))
        assert {LEAN_THEOREM_KINDS.get(name) for name in names} == {GENERAL_PROPERTY}


def test_no_run_of_closed_days_on_file_is_longer_than_the_allowance(monkeypatch: pytest.MonkeyPatch) -> None:
    """`Calendar.ShortBreaks`, which limitation_expired_is_late_on_every_view assumes. Without holidays only weekends are closed."""
    for add_holidays in (False, True):
        if add_holidays:
            _with_the_holidays_of_2020_and_2022(monkeypatch)
        holidays, run, day = mcp_server.load_holidays(), 0, date(2019, 12, 1)
        while day.year < 2029:
            run = run + 1 if day.weekday() >= 5 or day.isoformat() in holidays else 0
            assert run <= UNSURE_DAYS, day
            day += DAY


# --- Limitation -------------------------------------------------------------------------------------------


def test_the_suite_vectors(lean_bin: Path) -> None:
    vectors = json.loads((ROOT / "vectors" / "suites" / NAME).read_text(encoding="utf-8"))["vectors"]
    receipts = _same(lean_bin, [vector["input"] for vector in vectors])
    for vector, receipt in zip(vectors, receipts, strict=True):
        assert {key: receipt[key] for key in vector["expect"]} == vector["expect"]


def _needed(kind: str, accrued: str) -> dict[str, Any]:
    needed = {"negligence_no_injury": "negligent_act_date", "estate_of_injured_person": "death_date", "fatal_accident_dependant": "death_date"}
    return {"mode": "limitation", "claim_type": kind, "accrual_date": accrued, **({needed[kind]: accrued} if kind in needed else {})}


def test_the_days_around_the_end_of_every_period(lean_bin: Path) -> None:
    cases = []
    for kind in CLAIM_FIELDS:
        for accrued in ("2014-10-07", "2014-10-08", "2020-02-29", "2014-12-26", "2019-01-01"):
            for at_start in (False, True) if "right_arose_at_start_of_day" in CLAIM_FIELDS[kind] else (False,):
                case = {**_needed(kind, accrued), **({"right_arose_at_start_of_day": True} if at_start else {})}
                cases.append(case)
                end = date.fromisoformat(_python(case)["period_ends"])
                cases += [{**case, "assessment_date": (end + n * DAY).isoformat()} for n in (-3, -1, 0, 1, 2, 7, 8, 9)]
    receipts = _same(lean_bin, cases)
    assert {r["status"] for r in receipts} == {None, "in_time", "unclear", "expired"}
    assert {r["verification_tier"] for r in receipts} == {TIER1, TIER3}


def test_the_long_closures(lean_bin: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every end from two days before a closure to ten days after it, with and without the holidays of those years on file."""
    ends = []
    for closure in FACTS["limitation"]["registry_closures"]:
        first, last = date.fromisoformat(closure["from"]), date.fromisoformat(closure["to"])
        days = (last - first).days
        ends += [first + n * DAY for n in range(-2, days + 11) if n < 4 or n > days - 4 or n % 9 == 0]
    cases = [{"mode": "limitation", "claim_type": "contract", "accrual_date": end.replace(year=end.year - 6).isoformat(),
              "right_arose_at_start_of_day": at_start, "assessment_date": (end + n * DAY).isoformat()}
             for end in ends if (end.month, end.day) != (2, 29) for at_start in (False, True) for n in (0, 8)]
    # An end that is only arguable, on 20 or 21 April 2022 and on 31 December 2024 or 1 January 2025.
    for until in ("2016-04-21", "2019-01-01"):
        extra = {"disability_from": "2000-01-01", "disability_until": until}
        for day in ("2022-04-22", "2022-04-27", "2022-04-29", "2025-01-03", "2025-01-07", "2025-01-08"):
            cases.append({**_needed("penalty_under_ordinance", "2014-01-06"), **extra, "assessment_date": day})
            cases.append({**_needed("negligence_no_injury", "2014-01-06"), "negligent_act_date": "2003-01-06", **extra, "assessment_date": day})
    # 31 December 2022 is a Saturday, and the holidays of 2023 are not on file.
    cases += [{"mode": "limitation", "claim_type": "contract", "accrual_date": f"2016-12-{day}", "assessment_date": f"2023-01-0{n}"}
              for day in (30, 31) for n in (2, 3, 5, 7, 8)]
    before = _same(lean_bin, cases)
    _with_the_holidays_of_2020_and_2022(monkeypatch)
    after = _same(lean_bin, cases)
    # The closures come first, so the holidays make no difference to a period that ran into one.
    for old, new in zip(before, after, strict=True):
        if any("registries were closed" in note for note in old["notes"]):
            assert (new["file_by"], new["verification_tier"]) == (None, TIER1)


def _random_claim(rng: random.Random) -> dict[str, Any]:
    kind = rng.choice([*CLAIM_FIELDS, "negligence_no_injury", "negligence_no_injury", "recover_land", "fatal_accident_dependant"])
    accrued = date(1992, 1, 1) + timedelta(days=rng.randrange(12_500))

    def near(low: int, high: int) -> str:
        if rng.random() < 0.15:  # The same day, the next one, or the same date in a later year.
            years = rng.choice((0, 0, 1, 3, 6))
            day = accrued.replace(year=accrued.year + years, day=min(accrued.day, 28)) if years else accrued + rng.choice((0, 0, 1)) * DAY
            return day.isoformat()
        return (accrued + timedelta(days=rng.randrange(low, high))).isoformat()

    case: dict[str, Any] = {"mode": "limitation", "claim_type": kind, "accrual_date": accrued.isoformat()}
    for field in CLAIM_FIELDS[kind]:
        if field == "negligent_act_date":
            case[field] = near(-5500, 1200) if rng.random() < 0.7 else near(-2, 3)
        elif field == "death_date":
            case[field] = near(0, 1500)
        elif field == "right_arose_at_start_of_day":
            if rng.random() < 0.3:
                case[field] = rng.random() < 0.8
        elif field == "acknowledgment_dates":
            if rng.random() < 0.5:
                case[field] = sorted({near(0, 6500) for _ in range(rng.randrange(1, 5))})
        elif field.endswith("disability_from"):
            if rng.random() < 0.5:
                began = accrued + timedelta(days=rng.choice((0, 1, *(rng.randrange(-6500, 900) for _ in range(8)))))
                case[field] = began.isoformat()
                if rng.random() < 0.7:
                    ended = began + timedelta(days=rng.randrange(1, 9000))
                    if began < accrued and rng.random() < 0.15:
                        ended = accrued + rng.choice((0, 1)) * DAY
                    case[field.replace("from", "until")] = ended.isoformat()
        elif not field.endswith("disability_until") and rng.random() < 0.4:
            case[field] = near(-30, 5000 if kind not in ("estate_of_injured_person", "fatal_accident_dependant") else 1700)
    return case


def test_random_claims(lean_bin: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rng, cases = random.Random(358), []
    rare = [
        # The claimant was under a disability on the later day of knowledge, but not when the right arose (s. 22A).
        {**_needed("negligence_no_injury", "2013-01-07"), "knowledge_date": "2018-06-04", "disability_from": "2016-01-04", "disability_until": "2021-02-01"},
        # The 3 years from knowledge end on the same day as the 6 years, so the accrual date still decides.
        {**_needed("negligence_no_injury", "2019-01-07"), "knowledge_date": "2022-01-07"},
        # The hidden fact was found by the day of the damage. The 6 years end before the 3 years from knowledge, or after the 15 years.
        *({**_needed("negligence_no_injury", "2015-03-02"), "negligent_act_date": "2013-01-02", "discovery_date": day, "knowledge_date": "2024-02-05"}
          for day in ("2014-05-05", "2015-03-02", "2015-03-03")),
        {**_needed("negligence_no_injury", "2021-03-02"), "negligent_act_date": "2001-01-02", "discovery_date": "2020-05-04"},
        # The end on the other reading may or may not count its first day.
        *({**_needed("negligence_no_injury", accrued), "negligent_act_date": act, "discovery_date": accrued, "right_arose_at_start_of_day": True}
          for accrued, act in (("2019-06-11", "2010-06-10"), ("2021-03-02", "2001-01-02"))),
        # The right to recover land arose at the start of a day, and the disability continues, so the 30 years end on either of two days.
        {**_needed("recover_land", "1996-06-10"), "right_arose_at_start_of_day": True, "disability_from": "1990-01-01"},
        # An injured child who died more than 3 years after the injury, but less than 3 years after coming of age.
        {**_needed("estate_of_injured_person", "2013-01-07"), "death_date": "2018-03-01", "injured_disability_from": "1999-06-01",
         "injured_disability_until": "2017-06-01"},
    ]
    while len(cases) < 1500:
        case = rare.pop() if rare else _random_claim(rng)
        receipt = _python(case)
        cases.append(case)
        # Most of the doubt is within days of an end that the receipt names.
        ends = [receipt[key] for key in ("period_ends", "last_day_if_extended") if receipt.get(key)] if receipt["ok"] else []
        for end in ends[:1] if rng.random() < 0.8 else ends:
            day = (date.fromisoformat(end) + timedelta(days=rng.randrange(-3, 12))).isoformat()
            cases.append({**case, "assessment_date": min(day, "2099-12-31")})
        if rng.random() < 0.3:
            cases.append({**case, "assessment_date": (date.fromisoformat(case["accrual_date"]) + timedelta(days=rng.randrange(9000))).isoformat()})
    receipts = _same(lean_bin, cases)
    seen = {(r["claim_type"], r["status"]) for r in receipts if r["ok"]}
    assert {kind for kind, _ in seen} == set(CLAIM_FIELDS)
    assert {status for _, status in seen} == {None, "in_time", "unclear", "expired"}
    assert sum(not r["ok"] for r in receipts) > 50
    # Every section and every field from which time can run comes up.
    sections = {section for r in receipts if r["ok"] for section in r["sections"]}
    assert {f"Cap. 347 s. {s}" for s in ("22(1)", "22A", "23(1)", "23(3)", "26(1)", "26(6)", "27(5)", "28(2)", "31(4)(a)", "31(4)(b)", "32(1)")} <= sections
    assert len({r["time_runs_from_field"] for r in receipts if r["ok"]}) == 10  # Nine fields, and none.
    _with_the_holidays_of_2020_and_2022(monkeypatch)
    _same(lean_bin, cases[::4])


def _theorems_on_the_end(case: dict[str, Any]) -> set[str]:
    """The theorems that give the end of the period in this case, going by the conditions in each of them."""
    kind, accrued = case["claim_type"], case["accrual_date"]

    def disabled(day: str) -> bool:
        return case.get("disability_from", "9999") <= day < case.get("disability_until", "9999")

    if made := case.get("acknowledgment_dates"):
        new = {key: value for key, value in case.items() if key not in ("acknowledgment_dates", "right_arose_at_start_of_day")}
        return {"limitation_next_acknowledgment_exact", "limitation_acknowledgment_counts_as_a_new_claim"}.union(
            *(_theorems_on_the_end({**new, "accrual_date": day}) for day in (accrued, *made)))
    if death := case.get("death_date"):
        plain = {"mode": "limitation", "claim_type": "personal_injury", "accrual_date": accrued,
                 **{key: case[key] for key in ("knowledge_date",) if key in case}}
        own = {**plain, **{key.removeprefix("injured_"): value for key, value in case.items() if key.startswith("injured_")}}
        receipt = _python(own)
        if (receipt["period_ends"] or "9999") < death:
            how = "limitation_out_of_time_at_death_exact"
        elif kind == "estate_of_injured_person" and "Cap. 347 s. 22(1)" in receipt["sections"] and _python(plain)["period_ends"] < death:
            how = "limitation_estate_with_only_section_22"
        elif not disabled(death):
            how = "limitation_after_death_exact"
        else:
            how = "limitation_disabled_dependant_exact" if "disability_until" in case else "limitation_dependant_disability_continues"
        return {"limitation_own_clock_is_the_injured_persons_claim", "limitation_only_section_22_left_exact", how} | _theorems_on_the_end(own)
    if kind == "penalty_under_ordinance":
        return {"limitation_penalty_keeps_the_ordinary_end"}
    if kind == "negligence_no_injury" and case.get("discovery_date", "") <= accrued:
        names = {"limitation_negligence_exact", "limitation_negligence_never_beyond_15_years"}
        if "discovery_date" not in case:
            return names
        # The hidden fact was found by the day the right arose, so the end is the earlier one of two claims.
        tort = {key: value for key, value in case.items() if key not in ("negligent_act_date", "knowledge_date")} | {"claim_type": "tort"}
        return names | {"limitation_early_discovery_exact"} | _theorems_on_the_end(tort)
    if not disabled(accrued):
        return {"limitation_ordinary_period_exact"}
    return {"limitation_land_disability_exact" if kind in ("recover_land", "mortgage_principal", "mortgage_interest") else "limitation_disability_exact"}


def test_every_tier_3_receipt_cites_the_theorems_on_its_own_end() -> None:
    rng, seen = random.Random(361), set()
    # The defendant hid a fact, but it was discovered by the day the right arose, or the day after.
    hidden = [{**_needed("negligence_no_injury", "2019-03-04"), "discovery_date": day} for day in ("2019-03-04", "2019-03-05")]
    claims = [*hidden, *(_random_claim(rng) for _ in range(2000))]
    # Most ends are in years without holidays on file. Long after those, the answer is certain too.
    for case in (*claims, *({**claim, "assessment_date": "2099-12-31"} for claim in claims)):
        receipt = _python(case)
        if receipt["ok"] and receipt["verification_tier"] == TIER3:
            needed = _theorems_on_the_end(case)
            assert needed <= {name.rsplit(".", 1)[1] for name in receipt["lean_theorems"]}, case
            seen |= needed
    assert len(seen) == 16  # Every theorem named above.


# --- Forum ------------------------------------------------------------------------------------------------


def _around(rng: random.Random, *values: int) -> int:
    return max(0, rng.choice(values) + rng.choice((-1, 0, 1, rng.randrange(-10**6, 10**6))))


def _random_forum(rng: random.Random) -> dict[str, Any]:
    kind = rng.choice(["money", "money", "sum_under_ordinance", "recovery_of_land", "land_title", "equity", "equity"])
    case: dict[str, Any] = {"mode": "forum", "proceeding_type": kind,
                            "filing_date": rng.choice(["2003-12-01", "2018-12-02", "2018-12-03", "2026-12-25"])}
    title = kind != "land_title" and rng.random() < 0.6
    if kind in ("money", "sum_under_ordinance", "equity"):
        case["claim_cents"] = _around(rng, 5_000_000, 7_500_000, 7_500_000, 100_000_000, 300_000_000, 700_000_000)
    if title or (kind != "land_title" and rng.random() < 0.2):
        case["land_title_in_question"] = title
    if title or kind in ("recovery_of_land", "land_title"):
        for field, chance in (("rateable_value_cents", 0.97), ("annual_value_cents", 0.6), ("annual_rent_cents", 0.5)):
            if rng.random() < chance and (field != "annual_rent_cents" or kind in ("recovery_of_land", "equity")):
                case[field] = _around(rng, 24_000_000, 32_000_000)
    if kind == "equity":
        case["land_involved"] = rng.choice(["wholly", "partly", "partly", "none"])
        if case["land_involved"] == "partly" or rng.random() < 0.05:
            case["non_land_cents"] = _around(rng, 100_000_000, 300_000_000, case["claim_cents"])
    if kind == "money":
        if rng.random() < 0.3:
            case["admitted_deductions_cents"] = rng.choice([0, 1, 500_000, case["claim_cents"]])
        if rng.random() < 0.2:
            case["small_claims_excluded"] = rng.random() < 0.8
    if kind in ("money", "sum_under_ordinance") and rng.random() < 0.2:
        case["other_relief"] = rng.random() < 0.8
    return case


def test_random_forum_cases(lean_bin: Path) -> None:
    rng = random.Random(336)
    receipts = _same(lean_bin, [_random_forum(rng) for _ in range(1200)])
    accepted = [r for r in receipts if r["ok"]]
    assert len({(r["proceeding_type"], r["court"]) for r in accepted}) == 12
    assert {r["verification_tier"] for r in accepted} == {TIER1, TIER3}
    assert len({r["error"] for r in receipts if not r["ok"]}) >= 6
    for r in accepted:
        # The unsettled points stay at Tier 1, and only they do.
        doubt = any(phrase in note for note in r["notes"] for phrase in ("Only the rent is within", "another value that was not given", "It is not settled"))
        assert r["verification_tier"] == (TIER1 if doubt else TIER3)
        assert bool(r["lean_theorems"]) is not doubt


# --- Input that is refused ----------------------------------------------------------------------------------

CONTRACT = {"mode": "limitation", "claim_type": "contract", "accrual_date": "2021-03-10"}
FATAL = {"mode": "limitation", "claim_type": "fatal_accident_dependant", "accrual_date": "2022-01-20", "death_date": "2022-03-01"}
NEGLIGENCE = {**CONTRACT, "claim_type": "negligence_no_injury", "negligent_act_date": "2021-03-10"}
MONEY = {"mode": "forum", "proceeding_type": "money", "filing_date": "2026-12-25", "claim_cents": 100}
EQUITY = {**MONEY, "proceeding_type": "equity", "land_involved": "partly", "non_land_cents": 50}
REFUSED: list[dict[str, Any]] = [
    {**CONTRACT, "claim_type": "libel"}, {"mode": "limitation", "claim_type": "contract"}, {"mode": "limitation"}, {**CONTRACT, "claim_cents": 1},
    {**CONTRACT, "assessment_date": None}, {**CONTRACT, "accrual_date": "10/03/2021"}, {**CONTRACT, "accrual_date": "1899-12-31"},
    {**CONTRACT, "accrual_date": "1991-06-30"}, {**CONTRACT, "accrual_date": "2100-01-01"},
    {**CONTRACT, "claim_type": "personal_injury", "accrual_date": "1965-06-10"}, {**CONTRACT, "right_arose_at_start_of_day": "yes"},
    {**CONTRACT, "knowledge_date": "2022-01-01", "death_date": "2022-01-01"}, {**CONTRACT, "claim_type": "negligence_no_injury"},
    {k: v for k, v in FATAL.items() if k != "death_date"}, {**FATAL, "discovery_date": "2022-03-01"},
    {**FATAL, "claim_type": "estate_of_injured_person", "disability_from": "2022-03-01"}, {**FATAL, "death_date": "2022-01-19"},
    {**FATAL, "knowledge_date": "2022-03-02"}, {**FATAL, "assessment_date": "2022-02-01"}, {**CONTRACT, "assessment_date": "2021-03-09"},
    {**CONTRACT, "discovery_date": "2024-01-02", "assessment_date": "2024-01-01"},
    {**FATAL, "claimant_knowledge_date": "2024-01-02", "assessment_date": "2024-01-01"},
    {**NEGLIGENCE, "knowledge_date": "2024-01-02", "assessment_date": "2024-01-01"},
    {**NEGLIGENCE, "negligent_act_date": "2024-01-02", "assessment_date": "2024-01-01"}, {**CONTRACT, "acknowledgment_dates": ["2021-03-09"]},
    {**CONTRACT, "acknowledgment_dates": []}, {**CONTRACT, "acknowledgment_dates": "2022-01-01"},
    {**CONTRACT, "acknowledgment_dates": ["2022-01-01"] * 201}, {**CONTRACT, "acknowledgment_dates": ["2022-01-01", "2022-01-01"]},
    {**CONTRACT, "acknowledgment_dates": ["2023-01-01", "2022-01-01"]}, {**CONTRACT, "acknowledgment_dates": ["2100-01-01"]},
    {**CONTRACT, "acknowledgment_dates": ["2025-01-02"], "assessment_date": "2025-01-01"}, {**CONTRACT, "disability_until": "2022-01-01"},
    {**CONTRACT, "disability_from": "2022-01-01", "disability_until": "2022-01-01"}, {**FATAL, "injured_disability_until": "2022-02-01"},
    {**FATAL, "injured_disability_from": "2022-02-01", "injured_disability_until": "2022-02-01"},
    {**FATAL, "injured_disability_from": "2010-01-01", "injured_disability_until": "2022-03-02"},
    {**MONEY, "accrual_date": "2026-12-25"}, {**MONEY, "proceeding_type": "admiralty"}, {**MONEY, "proceeding_type": "land_title"},
    {"mode": "forum", "proceeding_type": "land_title", "filing_date": "2026-12-25"}, {"mode": "forum", "proceeding_type": "money"},
    {"mode": "forum", "proceeding_type": "money", "filing_date": "2026-12-25"}, {**MONEY, "filing_date": "2003-11-30"},
    {**MONEY, "claim_cents": -1}, {**MONEY, "claim_cents": 1.5}, {**MONEY, "claim_cents": True}, {**MONEY, "claim_cents": 10**15 + 1},
    {**MONEY, "claim_cents": 0}, {**MONEY, "admitted_deductions_cents": 100}, {**MONEY, "land_title_in_question": True},
    {**MONEY, "land_title_in_question": "no"}, {**MONEY, "rateable_value_cents": 5}, {**EQUITY, "non_land_cents": 101},
    {**EQUITY, "land_involved": "wholly"}, {**EQUITY, "land_involved": "mostly"}, {k: v for k, v in EQUITY.items() if k != "non_land_cents"},
    {**MONEY, "proceeding_type": "equity", "land_involved": "none", "land_title_in_question": True, "rateable_value_cents": 1},
    {**MONEY, "proceeding_type": "sum_under_ordinance", "admitted_deductions_cents": 1, "small_claims_excluded": True},
]


def test_the_same_message_for_refused_input(lean_bin: Path) -> None:
    receipts = _same(lean_bin, REFUSED)
    assert not any(receipt["ok"] for receipt in receipts)
    # Two mistakes at once: the first check of the two decides on both sides.
    rng = random.Random(422)
    pairs = [(a, b) for a in REFUSED for b in REFUSED if a["mode"] == b["mode"] and None not in (*a.values(), *b.values())]
    _same(lean_bin, [{**a, **b} for a, b in rng.sample(pairs, 250)])


@pytest.mark.parametrize("case", [
    {**CONTRACT, "accrual_date": "2021-02-29"}, {**CONTRACT, "accrual_date": 20210310}, {**CONTRACT, "acknowledgment_dates": [None]},
    {**CONTRACT, "acknowledgment_dates": ["2022-13-01"]}, {**MONEY, "filing_date": "2026-11-31"},
])
def test_both_refuse_a_date_that_does_not_exist_or_is_not_text(lean_bin: Path, case: dict[str, Any]) -> None:
    assert not _python(case)["ok"] and not _lean(lean_bin, case)["ok"]


def test_the_command_line_needs_the_calendar(lean_bin: Path) -> None:
    for args in ([], ["-"], ["2026-13-01", "2026", "claim_type=contract", "accrual_date=2021-03-10"], ["-", "x", "claim_type=contract"]):
        proc = subprocess.run([str(lean_bin), "cap347-limitation", *args], check=False, capture_output=True, encoding="utf-8", timeout=15)
        assert proc.returncode == 1 and json.loads(proc.stdout)["ok"] is False
    # Dates and numbers must be written exactly. The Python layer strips spaces around a date, so this is checked on the command line only.
    def answer(command: str, *args: str) -> dict[str, Any]:
        proc = subprocess.run([str(lean_bin), command, *args], check=False, capture_output=True, encoding="utf-8", timeout=15)
        receipt = json.loads(proc.stdout)
        assert receipt["ok"] is (proc.returncode == 0), (args, receipt)
        return receipt

    def limitation(holidays: str = "2025-01-01", years: str = "2025", accrued: str = "2020-01-01", *more: str) -> dict[str, Any]:
        return answer("cap347-limitation", holidays, years, "claim_type=contract", f"accrual_date={accrued}", *more)

    assert limitation()["ok"] and limitation("-", "-")["ok"] and limitation("2025-01-01", "2025", "2020-01-01", "acknowledgment_dates=[2021-01-01]")["ok"]
    for wrong in (" 2020-01-01", "2020-01-01 ", "2020-01-01\n", "\t2020-01-01", "2020-1-01", "+020-01-01", "2020-01-1_"):
        error = f"Invalid ISO date (expected YYYY-MM-DD): '{wrong}'"
        for receipt in (limitation(accrued=wrong), limitation(wrong), limitation("2025-01-01", "2025", "2020-01-01", f"acknowledgment_dates=[{wrong}]")):
            assert receipt["error"] == error, wrong
    for wrong in ("02025", "-0", "-2025", "+2025", " 2025", "2025 ", "2_025", "2025,02026", ""):
        assert limitation(years=wrong)["error"] == "covered years must be integers.", wrong
    money = ("proceeding_type=money", "filing_date=2026-12-25")
    assert answer("cap336-forum", *money, "claim_cents=100")["ok"]
    for wrong in ("-0", "00100", "+100", " 100", "100 ", "1_00", "1.0", ""):
        assert answer("cap336-forum", *money, f"claim_cents={wrong}")["error"] == (
            "Field 'claim_cents' must be an integer (no booleans or floats)."), wrong
    assert "out of range" in answer("cap336-forum", *money, "claim_cents=-1")["error"]
