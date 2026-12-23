"""Foreign domestic helpers: ID 407, Cap. 57 and Cap. 57A. Expected results are worked out from the announcements, the contract
and the text of the Ordinances, not from the module."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.fdh_id407_statutory_package import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_fdh_contract_eval"
NAME = "fdh_id407_statutory_package.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
CONTRACT = dict(mode="contract_check", signed_date="2026-10-03", contract_wages_cents=522_000, food_provided=True,
                lives_in_free_of_charge=True)
END = dict(mode="end_of_contract", reason="ended_by_employer", redundancy=False, employed_since="2025-06-01",
           last_day="2026-06-30", last_month_wages_cents=522_000, travel_days=1)
FEE = dict(mode="agency_fee", first_month_wages_cents=522_000, charged_to_helper_cents=52_200)
# From five announcements: first signing date, wage, food allowance, and last arrival date for contracts signed before it.
ANNOUNCED = [
    ("2022-10-01", 473_000, 119_600, "2022-10-28"), ("2023-09-30", 487_000, 123_600, "2023-10-27"),
    ("2024-09-28", 499_000, 123_600, "2024-10-25"), ("2025-09-30", 510_000, 123_600, "2025-10-27"),
    ("2026-10-03", 522_000, 123_600, "2026-10-30"),
]


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def run(base: dict, tier: str = TIER2, drop: str = "", **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if k not in drop.split()}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier and ("verification_scope_note" in r) is (
        tier == TIER1 and r.get("schedule_coverage_complete", True)), (case, r)
    return r


def refuse(base: dict, match: str, drop: str = "", **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k not in drop.split()})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 12
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- The contract ----------------------------------------------------------------------------------


@pytest.mark.parametrize("i", range(5))
def test_minimums_on_each_signing_date(i) -> None:
    start, wage, food, _ = ANNOUNCED[i]
    last = shift(ANNOUNCED[i + 1][0], -1) if i < 4 else "2027-09-27"
    for day in (start, last):
        r = run(CONTRACT, signed_date=day, contract_wages_cents=wage, food_provided=False, food_allowance_cents=food)
        assert (r["minimum_wage_cents"], r["minimum_food_allowance_cents"], r["meets_minimums"]) == (wage, food, True)
        low = run(CONTRACT, signed_date=day, contract_wages_cents=wage - 1)
        assert (low["wage_shortfall_cents"], low["meets_minimums"]) == (1, False)
        hungry = run(CONTRACT, signed_date=day, contract_wages_cents=wage, food_provided=False, food_allowance_cents=food - 1)
        assert (hungry["food_allowance_shortfall_cents"], hungry["wage_shortfall_cents"]) == (1, 0)
        assert hungry["meets_minimums"] is False
    if i:
        # The day before an increase, the old wage is enough. On the day, it is not.
        old = ANNOUNCED[i - 1][1]
        assert run(CONTRACT, signed_date=shift(start, -1), contract_wages_cents=old)["meets_minimums"] is True
        assert run(CONTRACT, signed_date=start, contract_wages_cents=old)["wage_shortfall_cents"] == wage - old


def test_food() -> None:
    fed = run(CONTRACT)
    assert (fed["minimum_food_allowance_cents"], fed["food_allowance_shortfall_cents"]) == (123_600, 0)
    # An allowance that the contract states has to reach the minimum even if food is provided.
    assert run(CONTRACT, food_allowance_cents=123_600)["meets_minimums"] is True
    assert run(CONTRACT, food_allowance_cents=123_599)["food_allowance_shortfall_cents"] == 1
    # A generous wage does not make up for a missing food allowance.
    none = run(CONTRACT, contract_wages_cents=900_000, food_provided=False, food_allowance_cents=0)
    assert (none["food_allowance_shortfall_cents"], none["meets_minimums"]) == (123_600, False)
    # Nor does a generous allowance make up for a low wage.
    low = run(CONTRACT, contract_wages_cents=500_000, food_provided=False, food_allowance_cents=200_000)
    assert (low["wage_shortfall_cents"], low["meets_minimums"]) == (22_000, False)
    refuse(CONTRACT, "Supply food_allowance_cents if food_provided is false", food_provided=False)


@pytest.mark.parametrize("i", range(1, 5))
def test_arrival_at_immigration(i) -> None:
    start, _, _, deadline = ANNOUNCED[i]
    old = dict(CONTRACT, signed_date=shift(start, -1), contract_wages_cents=ANNOUNCED[i - 1][1])

    def status(tier=TIER2, **changes):
        r = run(old, tier, **changes)
        return r["submission_status"], r["submission_deadline"]

    assert status(immigration_received_date=shift(start, -1)) == ("no_deadline", None)
    assert status(immigration_received_date=start) == status(immigration_received_date=deadline) == ("in_time", deadline)
    assert status(TIER1, immigration_received_date=shift(deadline, 1)) == ("late", deadline)
    # The wage was right for the signing date either way (clause 5(a)).
    assert run(old, TIER1, immigration_received_date=shift(deadline, 1))["meets_minimums"] is True
    # A contract that already pays the new minimum has nothing to lose.
    assert status(immigration_received_date=shift(deadline, 1), contract_wages_cents=ANNOUNCED[i][1]) == (
        "late_but_meets_current_minimums", deadline)


def test_arrival_details() -> None:
    # The food allowance also rose in 2023, so the old one keeps a late contract below the current minimums.
    late = dict(CONTRACT, signed_date="2023-09-29", contract_wages_cents=487_000, food_provided=False,
                immigration_received_date="2023-10-28")
    assert run(late, TIER1, food_allowance_cents=119_600)["submission_status"] == "late"
    assert run(late, food_allowance_cents=123_600)["submission_status"] == "late_but_meets_current_minimums"
    # The first increase after signing sets the deadline, and the date of arrival sets the current minimum.
    r = run(CONTRACT, TIER1, signed_date="2024-01-02", contract_wages_cents=487_000, immigration_received_date="2025-10-01")
    assert (r["submission_deadline"], r["current_minimum_wage_cents"]) == ("2024-10-25", 510_000)
    assert run(CONTRACT, immigration_received_date="2026-12-01")["submission_status"] == "no_deadline"
    assert "submission_status" not in run(CONTRACT)
    refuse(CONTRACT, "before signed_date", immigration_received_date="2026-10-02")
    refuse(CONTRACT, "signed before 2022-10-01", signed_date="2022-09-30")


def test_living_in_and_exemptions() -> None:
    assert run(CONTRACT)["statutory_minimum_wage_applies"] is False
    out = run(CONTRACT, lives_in_free_of_charge=False)
    assert out["statutory_minimum_wage_applies"] is True and "hk_employment_eval" in out["minimum_wage_note"]
    # Sch. 1 Part 2 item 1 of Cap. 485 has no such condition.
    assert out["mpf_contributions_required"] is False and "Part 2 item 1" in out["mpf_note"]


def test_schedule_coverage() -> None:
    assert run(CONTRACT, signed_date="2027-09-27")["schedule_coverage_complete"] is True
    assert run(CONTRACT, TIER1, signed_date="2027-09-28")["schedule_coverage_complete"] is False
    assert run(CONTRACT, TIER1, immigration_received_date="2027-09-28")["schedule_coverage_complete"] is False


# --- Notice ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(("given", "ends"), [
    # s. 6(4): the day before the same date next month.
    ("2026-06-15", "2026-07-14"), ("2026-06-01", "2026-06-30"), ("2026-12-15", "2027-01-14"), ("2028-01-29", "2028-02-28"),
    # No such date next month, or given on the last day of a month: the last day of next month.
    ("2027-01-29", "2027-02-28"), ("2027-01-30", "2027-02-28"), ("2028-01-30", "2028-02-29"), ("2027-01-31", "2027-02-28"),
    ("2026-06-30", "2026-07-31"), ("2027-02-28", "2027-03-31"), ("2028-02-29", "2028-03-31"), ("2026-12-31", "2027-01-31"),
    ("2028-02-28", "2028-03-27"),
])
def test_a_month_of_notice(given, ends) -> None:
    full = run(END, notice_given_date=given, last_day=ends)
    assert (full["notice_ends"], full["pay_instead_of_notice_cents"], full["pay_instead_of_notice_from"]) == (ends, 0, None)
    assert run(END, notice_given_date=given, last_day=shift(ends, 1))["pay_instead_of_notice_cents"] == 0
    short = run(END, notice_given_date=given, last_day=shift(ends, -1))
    days = (date.fromisoformat(ends) - date.fromisoformat(given)).days + 1
    assert abs(short["pay_instead_of_notice_cents"] - Fraction(522_000, days)) <= Fraction(1, 2)


def test_pay_instead_of_notice() -> None:
    def pay(**changes):
        r = run(END, **changes)
        return r["pay_instead_of_notice_cents"], r["pay_instead_of_notice_from"]

    assert pay() == (522_000, "employer")
    # s. 7(2): notice on 1 June runs to the 30th. Ending on the 20th leaves 10 of 30 days.
    assert pay(notice_given_date="2026-06-01", last_day="2026-06-20") == (174_000, "employer")
    # s. 7(1A)(b): the average over 12 months.
    assert pay(average_monthly_wages_cents=510_000) == (510_000, "employer")
    assert pay(average_monthly_wages_cents=510_000, notice_given_date="2026-06-01", last_day="2026-06-20") == (
        170_000, "employer")
    helper = run(END, drop="redundancy", reason="ended_by_helper")
    assert (helper["pay_instead_of_notice_cents"], helper["pay_instead_of_notice_from"]) == (522_000, "helper")
    # What the helper owes is not part of what the employer pays.
    assert helper["employer_pays_cents"] == 10_000 and run(END)["employer_pays_cents"] == 532_000
    refuse(END, "within the employment", notice_given_date="2026-07-01")
    refuse(END, "within the employment", notice_given_date="2025-05-31")


# --- Severance and long service payment ------------------------------------------------------------


NO_NOTICE = ("expired_not_renewed", "renewal_offer_unreasonably_refused", "dismissed_for_serious_misconduct",
             "helper_left_over_employer_conduct", "helper_certified_permanently_unfit", "helper_died")
FIVE = dict(END, employed_since="2021-06-01", last_day="2026-05-31", april_2025_wages_cents=487_000,
            last_month_wages_cents=499_000)
# 3 years and 334 days up to 30 April 2025, then 1 year and 31 days.
FIVE_PAY = [Fraction(487_000 * 2, 3) * (3 + Fraction(334, 365)), Fraction(499_000 * 2, 3) * (1 + Fraction(31, 365))]


def end(base: dict, reason: str, redundancy: bool | None = None, **changes) -> dict:
    drop = ("" if redundancy is not None else "redundancy") + (" travel_days" if reason == "helper_died" else "")
    more = {} if redundancy is None else {"redundancy": redundancy}
    return run(base, drop=drop, reason=reason, **more, **changes)


@pytest.mark.parametrize(("reason", "redundancy", "payment"), [
    ("expired_not_renewed", False, "long_service_payment"), ("expired_not_renewed", True, "severance_payment"),
    ("ended_by_employer", False, "long_service_payment"), ("ended_by_employer", True, "severance_payment"),
    ("renewal_offer_unreasonably_refused", None, "none"), ("dismissed_for_serious_misconduct", None, "none"),
    ("ended_by_helper", None, "none"), ("ended_by_helper_aged_65", None, "long_service_payment"),
    ("helper_left_over_employer_conduct", None, "long_service_payment"),
    ("helper_certified_permanently_unfit", None, "long_service_payment"), ("helper_died", None, "long_service_payment"),
])
def test_five_years_of_service(reason, redundancy, payment) -> None:
    r = end(FIVE, reason, redundancy)
    amount = round(FIVE_PAY[0]) + round(FIVE_PAY[1]) if payment != "none" else 0
    assert (r["cap57_payment"], r["cap57_payment_cents"], r["mpf_offset_cents"]) == (payment, amount, 0)
    # One day short of 5 years leaves only severance pay.
    if reason == "helper_certified_permanently_unfit":
        refuse({k: v for k, v in FIVE.items() if k != "redundancy"}, "needs 5 years", reason=reason, last_day="2026-05-30")
        return
    short = end(FIVE, reason, redundancy, last_day="2026-05-30")
    assert short["cap57_payment"] == ("severance_payment" if redundancy else "none")


def test_the_average_is_only_for_notice() -> None:
    r = end(FIVE, "ended_by_employer", False, average_monthly_wages_cents=400_000)
    assert r["pay_instead_of_notice_cents"] == 400_000
    assert r["cap57_payment_cents"] == round(FIVE_PAY[0]) + round(FIVE_PAY[1])


def test_severance_needs_24_months() -> None:
    base = dict(END, employed_since="2025-06-01", redundancy=True)
    r = run(base, last_day="2027-05-31")
    assert (r["cap57_payment"], r["cap57_payment_cents"]) == ("severance_payment", 2 * 348_000)
    assert run(base, last_day="2027-05-30")["cap57_payment"] == "none"
    assert run(base, last_day="2027-05-31", redundancy=False)["cap57_payment"] == "none"


def test_same_amount_as_the_severance_tool() -> None:
    rng = random.Random(172)
    paid = 0
    for _ in range(300):
        since = date(2010, 1, 1) + timedelta(days=rng.randrange(5_500))
        last = since + timedelta(days=rng.randrange(1, 5_500))
        now, then = rng.randrange(400_000, 700_000), rng.randrange(400_000, 700_000)
        spans = since < date(2025, 5, 1) <= last
        r = execute_tool(TOOL, dict(
            mode="end_of_contract", reason="expired_not_renewed", redundancy=rng.random() < 0.5, travel_days=1,
            employed_since=since.isoformat(), last_day=last.isoformat(), last_month_wages_cents=now,
            **({"april_2025_wages_cents": then} if spans else {})))
        if r["cap57_payment"] == "none":
            continue
        paid += 1
        other = execute_tool("hk_severance_lsp_eval", dict(
            payment_type="sp" if r["cap57_payment"] == "severance_payment" else "lsp", commencement_date=since.isoformat(),
            termination_date=last.isoformat(), termination_monthly_wage_cents=now,
            **({"pre_transition_monthly_wage_cents": then} if spans else {})))
        assert other["qualifying_service_met"] and other["total_sp_lsp_cents"] == r["cap57_payment_cents"]
    assert paid > 150


def test_which_fields_go_with_which_reason() -> None:
    for reason in NO_NOTICE:
        base = dict(FIVE, reason=reason)
        drop = ("" if reason == "expired_not_renewed" else "redundancy ") + ("travel_days" if reason == "helper_died" else "")
        r = run(base, drop=drop)
        assert (r["notice_required_from"], r["pay_instead_of_notice_cents"]) == (None, 0)
        refuse(base, "does not apply", drop=drop, notice_given_date="2026-05-01")
        if reason != "expired_not_renewed":
            refuse(base, "Supply redundancy exactly", drop="travel_days" if reason == "helper_died" else "")
    refuse(END, "Supply redundancy exactly", drop="redundancy")
    refuse(END, "Supply travel_days exactly", drop="travel_days")
    refuse(dict(FIVE, reason="helper_died"), "Supply travel_days exactly", drop="redundancy")
    # Wages before 1 May 2025 are asked for exactly if employment spans that date.
    refuse(FIVE, "april_2025_wages_cents exactly", drop="april_2025_wages_cents")
    refuse(END, "april_2025_wages_cents exactly", april_2025_wages_cents=1)
    refuse(FIVE, "april_2025_wages_cents exactly", last_day="2025-04-30")
    refuse(END, "april_2025_wages_cents exactly", employed_since="2025-04-30")
    run(FIVE, drop="april_2025_wages_cents", last_day="2025-04-30")
    run(FIVE, last_day="2025-05-01")
    run(END, employed_since="2025-05-01")
    run(END, employed_since="2026-06-30")
    refuse(END, "after last_day", employed_since="2026-07-01")


def test_journey_home_and_immigration() -> None:
    early = run(END, travel_days=2)
    assert (early["return_passage_due"], early["travel_allowance_cents"]) == (True, 20_000)
    assert (early["notify_immigration_by"], early["helper_may_stay_until"]) == ("2026-07-07", "2026-07-14")
    # Clause 7 also applies when the contract runs out, and after serious misconduct. Clause 12 is about ending it early.
    expired = end(END, "expired_not_renewed", False)
    assert expired["return_passage_due"] is True
    assert (expired["notify_immigration_by"], expired["helper_may_stay_until"]) == (None, None)
    assert end(END, "dismissed_for_serious_misconduct")["employer_pays_cents"] == 10_000
    # Clause 14 replaces the journey if the helper died.
    died = end(END, "helper_died")
    assert (died["return_passage_due"], died["travel_allowance_cents"], died["helper_may_stay_until"]) == (False, 0, None)
    assert "clause 14" in died["other_items_note"] and "clause 14" not in early["other_items_note"]


# --- Agency commission -----------------------------------------------------------------------------


@pytest.mark.parametrize(("wages", "charged", "limit", "excess"), [
    (522_000, 52_199, 52_200, 0), (522_000, 52_200, 52_200, 0), (522_000, 52_201, 52_200, 1), (510_000, 52_200, 51_000, 1_200),
    # Not more than 10%, so a part of a cent is dropped. Nothing may be charged before wages are received.
    (522_009, 52_200, 52_200, 0), (522_010, 52_201, 52_201, 0), (0, 1, 0, 1), (0, 0, 0, 0),
])
def test_agency_commission(wages, charged, limit, excess) -> None:
    r = run(FEE, first_month_wages_cents=wages, charged_to_helper_cents=charged)
    assert (r["maximum_commission_cents"], r["excess_cents"], r["within_limit"]) == (limit, excess, excess == 0)


# --- Interface -------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def client():
    RATE_LIMITER.configure(limit_rpm=100_000)
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def test_schema_and_transports(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert '"default"' not in json.dumps(schema) and schema["additionalProperties"] is False
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    # The caller adds up the wages, so the description has to say what they include (Cap. 57 s. 2).
    assert "Add a food allowance paid in cash" in schema["properties"]["last_month_wages_cents"]["description"]
    assert "without any food allowance" in schema["properties"]["contract_wages_cents"]["description"]
    for case in (CONTRACT, END, FEE):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)
    assert len(execute_tool(TOOL, END)["fact_provenance"]) == 2 and len(execute_tool(TOOL, FEE)["fact_provenance"]) == 1


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (CONTRACT, END, FEE):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in (CONTRACT, END, FEE):
            if other is not base:
                reject({**other, **base})
    for base, key in ((CONTRACT, "signed_date"), (CONTRACT, "immigration_received_date"), (END, "employed_since"),
                      (END, "last_day"), (END, "notice_given_date")):
        for bad in ("2026-02-30", "2026-6-01", " 2026-06-01", 20260601, None, "2100-01-01"):
            reject({**base, key: bad})
    for base, key, low, top in (
        (CONTRACT, "contract_wages_cents", 0, 10**9), ({**CONTRACT, "food_provided": False}, "food_allowance_cents", 0, 10**9),
        (END, "last_month_wages_cents", 0, 10**9), (END, "average_monthly_wages_cents", 0, 10**9),
        (FIVE, "april_2025_wages_cents", 0, 10**9), (END, "travel_days", 1, 30), (FEE, "first_month_wages_cents", 0, 10**9),
        (FEE, "charged_to_helper_cents", 0, 10**9),
    ):
        for bad in (True, low - 1, 1.0, "1", top + 1, None):
            reject({**base, key: bad})
        for good in (low, top):
            assert client.post(f"/v1/eval/{TOOL}", json={**base, key: good}).status_code == 200
    for base, key in ((CONTRACT, "food_provided"), (CONTRACT, "lives_in_free_of_charge"), (END, "redundancy")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    reject({**END, "reason": "other"})
    reject({**END, "employed_since": "1969-12-31", "april_2025_wages_cents": 1})
