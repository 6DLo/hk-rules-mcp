"""Cap. 57 ss. 10A, 11A-11F, 23-25A and 32. Expected results are worked out separately from the text of the Ordinance."""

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
from hk_rules_mcp.rules.cap57_eoy_deductions_wages import OTHER_HEADS, TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap57_eoy_deductions_eval"
NAME = "cap57_eoy_deductions_wages.json"
EOY = dict(mode="end_of_year_payment", payment_period_start="2026-01-01", payment_period_end="2026-12-31",
           employment_start_date="2026-03-01", has_continuous_contract=True, discretion_term="none",
           full_month_wages_cents=3_650_000)
WAGES = dict(mode="wage_deductions", wages_payable_cents=2_000_000)
LATE = dict(mode="late_wages", wages_basis="wage_period_end", due_date="2026-01-31", as_of_date="2026-02-28")


def run(base: dict, tier: str = "tier2_boundary_swept", **changes) -> dict:
    case = {k: v for k, v in {**base, **changes}.items() if v is not None}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    assert ("verification_scope_note" in r) is (tier == "tier1_official_vectors")
    return r


def refuse(base: dict, match: str, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if v is not None})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 10
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- End of year payment ---------------------------------------------------------------------------


@pytest.mark.parametrize(("ends", "probation", "met"), [
    ("2026-05-30", None, False), ("2026-05-31", None, True), ("2026-06-01", None, True),
    # One month of probation moves the count by one month; five months count as three.
    ("2026-06-29", "2026-03-31", False), ("2026-06-30", "2026-03-31", True),
    ("2026-08-30", "2026-05-31", False), ("2026-08-31", "2026-05-31", True),
    ("2026-08-30", "2026-07-31", False), ("2026-08-31", "2026-07-31", True),
])
def test_three_month_gate_leaves_out_probation_but_the_payment_does_not(ends, probation, met) -> None:
    r = run(EOY, employment_end_date=ends, termination="employer", probation_end_date=probation)
    assert r["three_month_gate_met"] is met
    if met:
        days = (date.fromisoformat(ends) - date(2026, 3, 1)).days + 1
        assert r["end_of_year_payment_cents"] == 10_000 * days
        assert (r["due_date"], r["due_section"]) == (ends, "11F(3)(a)")
    else:
        assert r["result"] == "not_payable" and "end_of_year_payment_cents" not in r


def test_probation_before_the_payment_period_takes_nothing_from_it() -> None:
    period = dict(payment_period_start="2026-04-01", payment_period_end="2027-03-31")
    r = run(EOY, **period, employment_start_date="2026-01-15", probation_end_date="2026-04-14")
    assert r["result"] == "full" and "three_month_gate_met" not in r
    for end, met in (("2026-07-13", False), ("2026-07-14", True)):
        r = run(EOY, **period, employment_start_date="2026-01-15", probation_end_date="2026-06-30",
                employment_end_date=end, termination="employer")
        assert r["qualifying_service_from"] == "2026-04-15" and r["three_month_gate_met"] is met


@pytest.mark.parametrize(("kind", "paid"), [
    ("employer", True), ("employee_s10", True), ("employee_s10a", True), ("employee", False), ("employer_summary_s9", False),
])
def test_how_the_contract_ended(kind, paid) -> None:
    for ends in ("2026-10-31", "2026-12-31"):  # During the period, or on its expiry (s. 11F(1)(a)).
        r = run(EOY, employment_end_date=ends, termination=kind)
        assert (r["result"] == "pro_rata") is paid
        assert paid or r["section"] == "11F(1B)"
    # Still employed after the period (s. 11F(1)(b)), or employed for all of it (s. 11D): the reason does not matter.
    assert run(EOY, employment_end_date="2027-01-01", termination=kind)["result"] == "pro_rata"
    assert run(EOY, employment_start_date="2025-01-01", employment_end_date="2026-12-31", termination=kind)["result"] == "full"


def test_amounts() -> None:
    whole = dict(employment_start_date="2020-01-01")
    assert run(EOY, **whole)["end_of_year_payment_cents"] == 3_650_000
    r = run(EOY, **whole, contract_amount_cents=5_000_000)
    assert (r["end_of_year_payment_cents"], r["payment_basis"]) == (5_000_000, "contract_amount")
    r = run(EOY, contract_pro_rata_cents=123)
    assert (r["end_of_year_payment_cents"], r["payment_basis"]) == (123, "contract_proportion")
    # Contract states the whole but not the part: s. 11F(2)(b) falls back on a full month's wages.
    r = run(EOY, "tier1_official_vectors", contract_amount_cents=7_300_000)
    assert (r["end_of_year_payment_cents"], r["contract_amount_pro_rata_cents"]) == (3_060_000, 6_120_000)
    refuse(EOY, "s. 11D", **whole, full_month_wages_cents=None)
    refuse(EOY, r"11F\(2\)\(b\)", full_month_wages_cents=None, contract_amount_cents=5)
    refuse(EOY, "only for part", **whole, contract_pro_rata_cents=5)


def test_monthly_average_follows_the_concise_guide() -> None:
    # Appendix 1, Example 4: HK$600,000 less HK$1,500 over 350/365 x 12 months. The guide rounds that to 11.5 months and
    # prints HK$52,043; without that step it is HK$52,012.50.
    wages = dict(full_month_wages_cents=None, employment_start_date="2020-01-01", reference_wages_cents=60_000_000,
                 reference_days=365, disregarded_days=15, disregarded_wages_cents=150_000)
    assert run(EOY, **wages)["full_month_wages_cents"] == int(Fraction(59_850_000) / (Fraction(350, 365) * 12)) == 5_201_250
    assert run(EOY, **wages | dict(disregarded_days=None, disregarded_wages_cents=None))["full_month_wages_cents"] == 5_000_000
    # Rounded once, at the end: 6 months of HK$100,000.01 for 306 of 365 days.
    r = run(EOY, full_month_wages_cents=None, reference_wages_cents=10_000_001, reference_months=6, reference_days=184)
    assert r["end_of_year_payment_cents"] == int(Fraction(10_000_001, 6) * Fraction(306, 365))
    for bad in (dict(reference_days=None), dict(reference_days=364), dict(reference_months=6), dict(disregarded_days=365),
                dict(disregarded_days=0), dict(disregarded_wages_cents=60_000_001), dict(full_month_wages_cents=1)):
        with pytest.raises(ValueError):
            execute_tool(TOOL, {k: v for k, v in {**EOY, **wages, **bad}.items() if v is not None})


def test_due_dates() -> None:
    whole = dict(employment_start_date="2020-01-01")
    for base in (whole, {}):
        section = "11E" if base else "11F"
        r = run(EOY, **base)
        assert (r["due_date"], r["pay_by_date"]) == ("2026-12-31", "2027-01-07")
        for day in ("2026-12-20", "2027-01-31"):
            assert run(EOY, **base, contract_due_date=day)["due_date"] == day
        left = dict(contract_due_date="2027-01-31", termination="employee")
        r = run(EOY, **base, **left, employment_end_date="2027-01-15")
        assert (r["due_date"], r["due_section"]) == ("2027-01-15", section + ("(2)" if base else "(4)"))
        assert run(EOY, **base, **left, employment_end_date="2027-01-31")["due_date"] == "2027-01-31"
        r = run(EOY, **base, **left, employment_end_date="2027-01-15", profits_ascertained_date="2027-04-30")
        assert (r["due_date"], r["pay_by_date"]) == ("2027-04-30", "2027-05-07")
    run(EOY, "tier1_official_vectors", **whole, contract_due_date="2027-01-31", employment_end_date="2026-12-31",
        termination="employer")
    refuse(EOY, "profits_ascertained_date", profits_ascertained_date="2027-04-30")
    refuse(EOY, "before the payment period", contract_due_date="2025-12-31")


def test_lunar_year_is_the_default_period() -> None:
    no_dates = dict(payment_period_start=None, payment_period_end=None)
    r = run(EOY, **no_dates, lunar_year=2026)
    assert (r["payment_period_start"], r["payment_period_end"], r["payment_period_days"]) == ("2026-02-17", "2027-02-05", 354)
    assert len(r["fact_provenance"]) == 2
    r = run(EOY, **no_dates, lunar_year=2025, employment_start_date="2025-06-01")
    assert (r["payment_period_start"], r["payment_period_end"], r["payment_period_days"]) == ("2025-01-29", "2026-02-16", 384)
    for year in (2024, 2027):
        refuse(EOY, "outside the pinned", **no_dates, lunar_year=year)
    refuse(EOY, "or lunar_year alone", lunar_year=2026)
    refuse(EOY, "or lunar_year alone", **no_dates)
    refuse(EOY, "or lunar_year alone", payment_period_end=None)


def test_payments_outside_part_iia() -> None:
    assert run(EOY, has_continuous_contract=False)["section"] == "11B(1)"
    assert run(EOY, discretion_term="written")["result"] == "not_covered"
    # s. 11AA: what the employer says does not displace the presumption, except for contracts made before 27 June 1997.
    assert run(EOY, discretion_term="unwritten")["result"] == "pro_rata"
    old = dict(discretion_term="unwritten", employment_start_date="1997-07-01")
    assert run(EOY, **old, contract_date="1997-06-27")["result"] == "full"
    assert run(EOY, "tier1_official_vectors", **old, contract_date="1997-06-26")["result"] == "undetermined"


def test_months_from_a_day_the_last_month_lacks() -> None:
    # 30 November plus 3 months ends on 28 February on the stricter count and 27 February on the other.
    period = dict(payment_period_start="2025-07-01", payment_period_end="2026-06-30", employment_start_date="2025-11-30",
                  termination="employer")
    assert run(EOY, **period, employment_end_date="2026-02-26")["three_month_gate_met"] is False
    assert run(EOY, "tier1_official_vectors", **period, employment_end_date="2026-02-27")["three_month_gate_met"] is False
    assert run(EOY, **period, employment_end_date="2026-02-28")["three_month_gate_met"] is True


def _months_complete(first: date, last: date) -> int:
    """Whole calendar months from `first` to `last`, both days included, found by walking day by day."""
    count, day = 0, first
    while day <= last:
        tomorrow = day + timedelta(days=1)
        target = first.day
        month_length = (date(day.year + day.month // 12, day.month % 12 + 1, 1) - timedelta(days=1)).day
        in_later_month = (day.year, day.month) != (first.year, first.month)
        if tomorrow.day == target and tomorrow > first or (in_later_month and day.day == month_length < target):
            count += 1
        day = tomorrow
    return count


def test_pro_rata_against_a_day_by_day_count() -> None:
    rng = random.Random(171)
    seen = set()
    for _ in range(1500):
        begin = date(2024, 1, 1) + timedelta(days=rng.randrange(700))
        end = begin + timedelta(days=rng.choice((353, 364, 365, 383)))
        hired = begin + timedelta(days=rng.randint(-60, 330))
        if hired > end:
            continue
        probation = hired + timedelta(days=rng.randint(0, 150)) if rng.random() < 0.6 else None
        left = hired + timedelta(days=rng.randint(60, 260)) if rng.random() < 0.7 else None
        if left and left < begin:
            continue
        case = dict(payment_period_start=begin.isoformat(), payment_period_end=end.isoformat(),
                    employment_start_date=hired.isoformat(), full_month_wages_cents=rng.randint(1, 10**8),
                    probation_end_date=probation and probation.isoformat(), employment_end_date=left and left.isoformat(),
                    termination=left and "employer")
        r = execute_tool(TOOL, {k: v for k, v in {**EOY, **case}.items() if v is not None})
        days = [begin + timedelta(days=i) for i in range((end - begin).days + 1)]
        worked = [d for d in days if d >= hired and (left is None or d <= left)]
        if len(worked) == len(days):
            assert r["result"] == "full" and r["end_of_year_payment_cents"] == case["full_month_wages_cents"]
            seen.add("full")
            continue
        # A day of probation is left out unless 3 whole months of employment were already complete before it.
        counted = [d for d in worked if not (probation and d <= probation
                                             and _months_complete(hired, d - timedelta(days=1)) < 3)]
        met = bool(counted) and _months_complete(counted[0], counted[-1]) >= 3
        assert r["three_month_gate_met"] is met, case
        seen.add(met)
        if met:
            share = Fraction(len(worked), len(days))
            assert r["end_of_year_payment_cents"] == int(case["full_month_wages_cents"] * share), case
    assert seen == {"full", True, False}


# --- Deductions ------------------------------------------------------------------------------------


def test_damage_limits() -> None:
    def permitted(*cases, wages=2_000_000):
        return run(WAGES, wages_payable_cents=wages, damage_cases=list(cases))["damage_permitted_cents"]

    for loss, expected in ((29_999, 29_999), (30_000, 30_000), (30_001, 30_000), (5_000_000, 30_000)):
        assert permitted(dict(loss_cents=loss)) == expected
    # HK$300 is for the case, not for each wage period.
    for earlier, expected in ((10_000, 20_000), (30_000, 0), (40_000, 0)):
        assert permitted(dict(loss_cents=5_000_000, already_deducted_cents=earlier)) == expected
    assert permitted(dict(loss_cents=20_000, already_deducted_cents=15_000)) == 5_000
    twenty = [dict(loss_cents=30_000)] * 20
    assert permitted(*twenty) == 500_000
    assert permitted(*twenty[:16]) == 480_000
    assert permitted(*twenty[:4], wages=400_003) == 100_000


def test_advance_and_half_wages_limits() -> None:
    for asked, ok in ((499_999, 499_999), (500_000, 500_000), (500_001, 500_000)):
        r = run(WAGES, advance_recovery_cents=asked)
        assert r["advance_recovery_permitted_cents"] == ok and r["within_limits"] is (asked == ok)
    for head in OTHER_HEADS:
        for asked in (999_999, 1_000_000, 1_000_001):
            r = run(WAGES, **{head: asked})
            assert r["permitted_deductions_cents"] == min(asked, 1_000_000)
            assert r["excess_deductions_cents"] == max(0, asked - 1_000_000)
        assert run(WAGES, **{head: 1_500_000}, over_half_approved=True)["permitted_deductions_cents"] == 1_500_000
    # Approval lifts only the one-half limit.
    r = run(WAGES, advance_recovery_cents=900_000, loan_cents=900_000, over_half_approved=True)
    assert r["permitted_deductions_cents"] == 1_400_000


def test_absence_and_maintenance_are_outside_the_half_limit() -> None:
    r = run(WAGES, loan_cents=1_000_000, maintenance_order_cents=900_000)
    assert r["within_limits"] and r["maintenance_order_payable_cents"] == 900_000 and r["wages_after_deductions_cents"] == 100_000
    r = run(WAGES, loan_cents=1_000_000, maintenance_order_cents=1_200_000)
    assert (r["maintenance_order_payable_cents"], r["maintenance_order_shortfall_cents"]) == (1_000_000, 200_000)
    # HK$4,000 of absence: the loan is within half of the wages on either reading, then only before the absence.
    assert run(WAGES, absence_cents=400_000, loan_cents=800_000)["within_limits"]
    r = run(WAGES, "tier1_official_vectors", absence_cents=400_000, loan_cents=900_000)
    assert r["permitted_deductions_cents"] == 900_000
    assert r["limits_after_absence"]["permitted_deductions_cents"] == 800_000
    refuse(WAGES, "cannot exceed", absence_cents=2_000_001)


def test_deductions_against_a_search_for_the_largest_lawful_total() -> None:
    rng = random.Random(32)
    for _ in range(400):
        wages, absence = rng.randint(0, 60), rng.choice((0, rng.randint(0, 20)))
        absence = min(absence, wages)
        advance, loan, order = (rng.randint(0, 50) for _ in range(3))
        case = {**WAGES, "wages_payable_cents": wages, "absence_cents": absence, "advance_recovery_cents": advance,
                "loan_cents": loan, "maintenance_order_cents": order}
        lawful = [a + b for a in range(advance + 1) for b in range(loan + 1)
                  if 4 * a <= wages and 2 * (a + b) <= wages and a + b + absence <= wages]
        r = execute_tool(TOOL, case)
        assert r["permitted_deductions_cents"] == max(lawful), case
        assert absence + r["permitted_deductions_cents"] + r["maintenance_order_payable_cents"] \
            + r["wages_after_deductions_cents"] == wages


# --- Late wages ------------------------------------------------------------------------------------


@pytest.mark.parametrize(("due", "within"), [
    ("2026-01-31", "2026-02-28"), ("2024-01-31", "2024-02-29"), ("2026-02-28", "2026-03-28"), ("2026-12-31", "2027-01-31"),
])
def test_late_wage_days(due, within) -> None:
    start = date.fromisoformat(due)
    for days in range(0, 45):
        day = start + timedelta(days=days)
        for key in ("as_of_date", "paid_date"):
            r = run(LATE, **{"due_date": due, "as_of_date": None, key: day.isoformat()})
            assert r["interest_payable"] is (days > 7)
            assert r["interest_days_so_far"] == (days if days > 7 else 0)
            assert r["interest_from"] == (due if days > 7 else None)
            assert r["last_day_within_one_month"] == within
            assert r["unpaid_after_one_month"] is (day.isoformat() > within)


def test_wages_at_the_end_of_the_contract() -> None:
    r = run(LATE, wages_basis="contract_end", as_of_date="2026-06-30")
    assert r["interest_payable"] and "unpaid_after_one_month" not in r
    refuse(LATE, "1997-06-27", due_date="1997-06-26")
    refuse(LATE, "either paid_date or as_of_date", paid_date="2026-02-01")
    refuse(LATE, "either paid_date or as_of_date", as_of_date=None)
    assert run(LATE, paid_date="2026-01-25", as_of_date=None)["interest_payable"] is False


# --- Transport and input checks --------------------------------------------------------------------


@pytest.fixture
def client():
    RATE_LIMITER.configure(limit_rpm=100_000)
    TELEMETRY.reset()
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def test_schema_and_transports(client) -> None:
    schema = TOOLS[0]["inputSchema"]
    assert not [k for k, spec in schema["properties"].items() if "default" in spec]
    assert schema["additionalProperties"] is False and schema["properties"]["damage_cases"]["maxItems"] == 200
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in (EOY, WAGES, LATE):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    properties = TOOLS[0]["inputSchema"]["properties"]
    whole = {**EOY, "employment_start_date": "2020-01-01"}
    for base in (EOY, WAGES, LATE):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in (EOY, WAGES, LATE):
            if other is not base:
                reject({**other, **base})
    for key, spec in properties.items():
        base = next((b for b in (EOY, WAGES, LATE) if key in b), None) or (
            WAGES if key in {*OTHER_HEADS, "absence_cents", "damage_cases", "advance_recovery_cents",
                             "maintenance_order_cents", "over_half_approved"} else LATE if key == "paid_date" else whole)
        bad = {"integer": (True, -1, 1.0, "1", None, 10**15 + 1), "boolean": (0, 1, "true", None),
               "array": ([], {}, [1], [{}], [{"loss_cents": -1}], [{"loss_cents": 1, "x": 1}], [{"loss_cents": 1}] * 201, None),
               "string": ("", 1, True, None, "2026-02-30", "2026-1-01", " 2026-01-01")}[spec["type"]]
        for value in bad:
            reject({**base, key: value})
    for bad in (
        dict(termination="employer"), dict(employment_end_date="2026-12-01"), dict(employment_start_date="2027-01-01"),
        dict(employment_end_date="2026-02-28", termination="employer"), dict(probation_end_date="2026-02-28"),
        dict(contract_date="2026-03-02"), dict(payment_period_end="2025-12-31"), dict(payment_period_end="2027-02-05"),
        dict(reference_days=365), dict(contract_amount_cents=0), dict(contract_pro_rata_cents=0),
        dict(payment_period_start="2006-01-01", payment_period_end="2006-12-31", employment_start_date="2006-01-01"),
    ):
        reject({**EOY, **bad})
