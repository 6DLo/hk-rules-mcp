"""Cap. 192 ss. 10, 12, 28, 28AA and 28AB, and Cap. 13A. Expected results come from the text of the law, from the worked
scenario and FAQ of the Home and Youth Affairs Bureau (HYAB), and from a separate calculation that goes day by day."""

from __future__ import annotations

import calendar
import hashlib
import json
import random
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap192_maintenance_enforcement import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_maintenance_arrears_eval"
NAME = "cap192_maintenance_enforcement.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
# Every quarter in the Judiciary's table, from April 2005 to January 2027, in thousandths of a per cent.
QUARTERS = [
    8000, 8245, 9234, 10088, 10711, 10921, 11000, 10934, 10750, 10750, 10750, 10420, 9398, 8353, 8250, 8192, *[8000] * 39,
    8088, 8125, 8125, 8125, 8084, *[8000] * 11, 8169, 8583, 8662, 8798, *[8875] * 4, 8622, 8276, 8250, 8250, 8107, 8000, 8000,
    8000, 8000,
]


def due(*rows) -> list[dict]:
    return [{"due_date": day, "amount_cents": cents} for day, cents in rows]


def paid(*rows) -> list[dict]:
    return [{"paid_date": day, "amount_cents": cents} for day, cents in rows]


def ordered(*rows) -> list[dict]:
    return [{"kind": kind, "payable_date": day, "amount_cents": cents} for kind, day, cents in rows]


ARREARS = dict(mode="arrears", calculation_date="2026-04-11", instalments=due(("2026-04-01", 36_500_000)), payments=[])
WAGES = dict(mode="attachment", order_served_date="2026-06-01", attached_amount_cents=600_000, income_cents=2_000_000,
             income_is_wages=True, section_32_deductions_cents=100_000)
OTHER = {k: v for k, v in WAGES.items() if k != "section_32_deductions_cents"} | dict(income_is_wages=False)
DEADLINE = dict(mode="deadline", event="verification_order_made", event_date="2026-06-01")
CHILD = dict(mode="child_order", birth_date="2008-06-15", order_date="2026-06-14", education_or_training=False,
             special_circumstances=False)


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier, (case, r)
    if tier == TIER1:
        assert r["lean_theorems"] == [], (case, r)
    if case["mode"] == "arrears":
        assert r["total_owed_cents"] == sum(r[k] for k in (
            "maintenance_unpaid_cents", "interest_unpaid_cents", "surcharge_unpaid_cents", "costs_unpaid_cents",
            "ordered_arrears_unpaid_cents"))
        assert r["maintenance_unpaid_cents"] == sum(row["unpaid_cents"] for row in r["unpaid_instalments"])
        # Every cent paid is either applied to something or still a credit.
        used = sum(v for row in r["payments_applied"] for k, v in row.items() if k != "date")
        assert used + r["credit_cents"] == sum(row["amount_cents"] for row in case["payments"])
    return r


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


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


# --- Interest --------------------------------------------------------------------------------------


def quarter_rate(day: date) -> Fraction:
    quarter = (day.year - 2005) * 4 + (day.month - 1) // 3 - 1
    return Fraction(QUARTERS[min(quarter, len(QUARTERS) - 1)], 100_000)


def test_pinned_rates_match_the_quarterly_table() -> None:
    assert len(QUARTERS) == 88
    pinned = json.loads((ROOT / "facts" / NAME).read_text())["judgment_rates_per_million"]
    starts = [date(2005 + (q + 1) // 4, (q + 1) % 4 * 3 + 1, 1).isoformat() for q in range(88)]
    changes = [(day, rate * 10) for i, (day, rate) in enumerate(zip(starts, QUARTERS, strict=True))
               if i == 0 or QUARTERS[i - 1] != rate]
    assert [tuple(row) for row in pinned] == changes


@pytest.mark.parametrize(("start", "end", "cents"), [
    # HK$365,000 at 8% in a 365-day year: HK$80 a day. The due date counts and the last date does not.
    ("2026-04-01", "2026-04-01", 0),
    ("2026-04-01", "2026-04-02", 8_000),
    ("2026-04-01", "2026-04-11", 80_000),
    # 8.107% up to 31 March 2026, then 8.000%.
    ("2026-03-30", "2026-04-02", 2 * 8_107 + 8_000),
    ("2026-03-31", "2026-04-01", 8_107),
    # A leap year has 366 days (HYAB FAQ 5: the days in the relevant calendar year). 2023 Q4: 8.798%. 2024: 8.875%.
    ("2023-12-31", "2024-01-01", 8_798),
    ("2024-01-01", "2025-01-01", 36_500_000 * 8_875 // 100_000),
    ("2023-12-30", "2024-01-03", 2 * 8_798 + int(Fraction(36_500_000 * 8_875 * 2, 366 * 100_000))),
    ("2024-02-28", "2024-03-01", int(Fraction(36_500_000 * 8_875 * 2, 366 * 100_000))),
])
def test_days_rates_and_years(start, end, cents) -> None:
    # Proceedings that began on the due date, so that no case needs leave.
    r = run(ARREARS, calculation_date=end, instalments=due((start, 36_500_000)), proceedings_begun_date=start)
    assert (r["interest_unpaid_cents"], r["maintenance_unpaid_cents"]) == (cents, 36_500_000)


def test_interest_is_simple() -> None:
    """Two years at 8% on HK$10,000 is HK$1,600, not HK$1,664."""
    r = run(ARREARS, calculation_date="2023-01-01", instalments=due(("2021-01-01", 1_000_000)),
            proceedings_begun_date="2021-06-01")
    assert r["interest_unpaid_cents"] == 160_000


def test_interest_starts_with_arrears_from_1_may_2005() -> None:
    before = run(ARREARS, calculation_date="2005-05-31", instalments=due(("2005-04-30", 36_500_000)))
    assert (before["interest_unpaid_cents"], before["surcharge_ceiling_cents"]) == (0, 0)
    assert before["maintenance_unpaid_cents"] == before["total_owed_cents"] == 36_500_000
    on = run(ARREARS, calculation_date="2005-05-31", instalments=due(("2005-05-01", 36_500_000)))
    assert (on["interest_unpaid_cents"], on["surcharge_ceiling_cents"]) == (30 * 8_000, 36_500_000)
    refuse(ARREARS, "on or after 2005-05-01", calculation_date="2005-04-30", instalments=due(("2005-04-01", 1)))
    run(ARREARS, calculation_date="2005-05-01", instalments=due(("2005-04-01", 1)))


def test_court_rate() -> None:
    r = run(ARREARS, court_rate_per_million=100_000)
    assert (r["interest_rate_basis"], r["interest_unpaid_cents"]) == ("court_order", 100_000)
    assert "schedule_covered_until" not in r
    assert run(ARREARS, court_rate_per_million=0)["interest_unpaid_cents"] == 0
    # The published table does not limit a rate that the court set.
    run(ARREARS, calculation_date="2027-05-01", court_rate_per_million=100_000, proceedings_begun_date="2026-05-01")


def test_schedule_coverage() -> None:
    # The last day that earns interest is the day before calculation_date.
    last = run(ARREARS, calculation_date="2027-04-01")
    assert last["schedule_coverage_complete"] is True and last["interest_unpaid_cents"] == 365 * 8_000
    late = run(ARREARS, TIER1, calculation_date="2027-04-02", proceedings_begun_date="2027-04-01")
    assert late["schedule_coverage_complete"] is False and "2027-04-01" in late["schedule_coverage_warning"]


# --- The order of payments -------------------------------------------------------------------------


def test_payment_order() -> None:
    """HK$365,000 due on 1 April and 1 May 2026, at HK$80 a day each: by 11 May, 40 and 10 days make HK$4,000."""
    base = dict(
        ARREARS, calculation_date="2026-05-11", instalments=due(("2026-04-01", 36_500_000), ("2026-05-01", 36_500_000)),
        court_orders=ordered(("arrears", "2026-05-10", 700), ("costs", "2026-05-10", 500), ("surcharge", "2026-05-11", 300),
                             ("interest", "2026-05-11", 100)))
    keys = ("interest_unpaid_cents", "surcharge_unpaid_cents", "costs_unpaid_cents", "ordered_arrears_unpaid_cents")

    def left(cents):
        r = run(base, payments=paid(("2026-05-11", cents)))
        months = {row["due_date"][5:7]: row["unpaid_cents"] for row in r["unpaid_instalments"]}
        return *(r[k] for k in keys), months.get("05", 0), months.get("04", 0), r["credit_cents"]

    owed = (400_100, 300, 500, 700, 36_500_000, 36_500_000, 0)
    assert left(0) == owed
    assert left(1) == (400_099, *owed[1:])
    assert left(400_100) == (0, *owed[1:])
    assert left(400_101) == (0, 299, *owed[2:])
    assert left(400_400) == (0, 0, *owed[2:])
    assert left(400_401) == (0, 0, 499, *owed[3:])
    assert left(400_900) == (0, 0, 0, *owed[3:])
    # The latest instalment before the earlier one, and arrears fixed by a court last of all.
    assert left(400_901) == (0, 0, 0, 700, 36_499_999, 36_500_000, 0)
    assert left(36_900_901) == (0, 0, 0, 700, 0, 36_499_999, 0)
    assert left(73_400_900) == (0, 0, 0, 700, 0, 0, 0)
    assert left(73_400_901) == (0, 0, 0, 699, 0, 0, 0)
    assert left(73_401_605) == (0, 0, 0, 0, 0, 0, 5)


def test_each_payment_changes_what_earns_interest() -> None:
    """HK$80 a day for 10 days, then HK$40 a day on the half that is left."""
    r = run(ARREARS, calculation_date="2026-04-21", payments=paid(("2026-04-11", 80_000 + 18_250_000)))
    assert (r["maintenance_unpaid_cents"], r["interest_unpaid_cents"]) == (18_250_000, 40_000)
    assert r["payments_applied"] == [{"date": "2026-04-11", "interest_cents": 80_000, "surcharge_cents": 0, "costs_cents": 0,
                                      "maintenance_cents": 18_250_000, "ordered_arrears_cents": 0}]


def test_on_time_early_and_excess_payments() -> None:
    two = due(("2026-04-01", 100_000), ("2026-05-01", 100_000))
    on_time = run(ARREARS, calculation_date="2026-06-01", instalments=two,
                  payments=paid(("2026-04-01", 100_000), ("2026-05-01", 100_000)))
    early = run(ARREARS, calculation_date="2026-06-01", instalments=two, payments=paid(("2026-03-30", 200_000)))
    for r in (on_time, early):
        assert (r["total_owed_cents"], r["credit_cents"]) == (0, 0)
    assert [row["date"] for row in early["payments_applied"]] == ["2026-04-01", "2026-05-01"]
    # A payment before the due date does not reach an instalment that is not yet due.
    waiting = run(ARREARS, calculation_date="2026-04-01", instalments=due(("2026-04-01", 100_000)),
                  payments=paid(("2026-03-30", 100_050)))
    assert (waiting["maintenance_unpaid_cents"], waiting["credit_cents"]) == (0, 50)


def test_rows_on_the_same_day_add_up() -> None:
    r = run(ARREARS, calculation_date="2026-04-01", instalments=due(("2026-04-01", 300), ("2026-04-01", 200)),
            payments=paid(("2026-04-01", 100), ("2026-04-01", 150)),
            court_orders=ordered(("costs", "2026-04-01", 30), ("costs", "2026-04-01", 40)))
    assert (r["maintenance_unpaid_cents"], r["costs_unpaid_cents"], len(r["payments_applied"])) == (500 - (250 - 70), 0, 1)


def test_part_of_a_cent_is_carried_forward() -> None:
    """HK$100 at 8% earns 2.19 cents a day. Paying each whole cent as it arises loses and gains nothing."""
    base = dict(ARREARS, instalments=due(("2026-04-01", 10_000)))
    days = [date(2026, 4, 1) + timedelta(days=n) for n in range(1, 101)]
    r = run(base, calculation_date="2026-07-10", payments=paid(*((d.isoformat(), 2) for d in days)))
    # 219.17 cents have accrued in 100 days and 200 are paid, always to interest.
    assert (r["interest_unpaid_cents"], r["maintenance_unpaid_cents"]) == (19, 10_000)


# --- HYAB's worked scenario ------------------------------------------------------------------------


PHASE_1 = dict(
    ARREARS, instalments=due(*((f"2005-{m:02}-01", 200_000) for m in range(2, 8))),
    payments=paid(("2005-02-14", 150_000), ("2005-04-01", 100_000), ("2005-05-10", 100_000), ("2005-06-01", 120_000)))


@pytest.mark.parametrize(("day", "interest", "after", "before"), [
    # The balances after payment in HYAB's Table 10, in dollars: interest, maintenance due from 1 May 2005 and before then.
    ("2005-05-10", 0, 1_004, 3_500), ("2005-06-01", 0, 1_809, 3_500), ("2005-07-01", 12, 3_809, 3_500),
    ("2005-07-17", 26, 3_809, 3_500),
])
def test_hyab_scenario_before_enforcement(day, interest, after, before) -> None:
    case = {**PHASE_1, "calculation_date": day}
    case["instalments"] = [row for row in case["instalments"] if row["due_date"] <= day]
    case["payments"] = [row for row in case["payments"] if row["paid_date"] <= day]
    r = run(case)
    # HYAB rounds to the dollar at each step and assumes 8.25% for July 2005, so allow a dollar.
    assert abs(r["interest_unpaid_cents"] - interest * 100) < 100
    assert abs(r["surcharge_ceiling_cents"] - after * 100) < 100
    assert abs(r["maintenance_unpaid_cents"] - (after + before) * 100) < 100
    old = sum(row["unpaid_cents"] for row in r["unpaid_instalments"] if row["due_date"] < "2005-05-01")
    assert old == before * 100


def test_hyab_scenario_after_enforcement() -> None:
    """HYAB's Tables 13 and 15: interest, surcharge and costs are cleared first, and ordered arrears last."""
    case = dict(
        ARREARS, calculation_date="2005-08-10", instalments=due(("2005-08-01", 200_000)), payments=paid(("2005-08-10", 300_000)),
        court_orders=ordered(("interest", "2005-08-01", 2_600), ("surcharge", "2005-08-01", 100_000),
                             ("costs", "2005-08-01", 100_000), ("arrears", "2005-08-01", 100_000)))
    r = run(case)
    assert (r["interest_unpaid_cents"], r["surcharge_unpaid_cents"], r["costs_unpaid_cents"]) == (0, 0, 0)
    assert abs(r["maintenance_unpaid_cents"] - 103_000) < 100 and r["ordered_arrears_unpaid_cents"] == 100_000
    r = run(case, calculation_date="2005-09-01", instalments=[*case["instalments"], *due(("2005-09-01", 200_000))],
            payments=[*case["payments"], *paid(("2005-09-01", 603_500))],
            court_orders=[*case["court_orders"],
                          *ordered(("surcharge", "2005-09-01", 100_000), ("arrears", "2005-09-01", 100_000))])
    assert r["maintenance_unpaid_cents"] == 0 and r["total_owed_cents"] < 100


def test_court_of_appeal_table_of_interest() -> None:
    """DD v LKW, CACV 216/2013, para. 10: HK$1,735,460 due on 5 June 2008 and paid on 18 May 2012."""
    table = [("2008-07-01", "11586.234"), ("2008-10-01", "36438.780"), ("2009-01-01", "35989.457"), ("2009-04-01", "35055.341"),
             ("2010-01-01", "104603.068"), ("2011-01-01", "138836.800"), ("2012-01-01", "138836.800"), ("2012-05-18", "52348.302")]
    base = dict(ARREARS, instalments=due(("2008-06-05", 173_546_000)), proceedings_begun_date="2008-06-05")
    total = Fraction(0)
    for end, interest in table:
        total += Fraction(interest) * 100
        r = run(base, calculation_date=end)
        assert abs(r["interest_unpaid_cents"] - total) <= 1, end
    assert r["interest_unpaid_cents"] == 55_369_478  # The judgment gives HK$553,694.783.
    r = run(base, calculation_date="2012-05-18", payments=paid(("2012-05-18", 55_369_478 + 173_546_000)))
    assert (r["total_owed_cents"], r["credit_cents"]) == (0, 0)


def test_arrears_that_a_court_order_already_fixed() -> None:
    """HK$1,000 of past maintenance, fixed by a later order and payable on 1 June 2026, is owed once."""
    fixed = dict(ARREARS, calculation_date="2026-06-11", court_orders=ordered(("arrears", "2026-06-01", 100_000)), instalments=[])
    r = run(fixed)
    assert (r["total_owed_cents"], r["ordered_arrears_unpaid_cents"]) == (100_000, 100_000)
    assert (r["interest_unpaid_cents"], r["surcharge_ceiling_cents"], r["leave"]) == (0, 0, "not_needed")
    part = run(fixed, payments=paid(("2026-06-05", 40_000)))
    assert (part["total_owed_cents"], part["payments_applied"][0]["ordered_arrears_cents"]) == (60_000, 40_000)
    refuse(fixed, "Supply instalments", drop="court_orders")
    refuse(fixed, "has no effect", leave_from_date="2026-06-01")
    # Both fields tell the caller not to enter the same arrears twice.
    fields = TOOLS[0]["inputSchema"]["properties"]
    assert "enter that once, in court_orders" in fields["instalments"]["description"]
    assert "out of instalments" in fields["court_orders"]["description"]
    assert "already took into account" in fields["payments"]["description"]


def test_maintenance_pending_suit_is_not_covered() -> None:
    # s. 2 defines a maintenance order by ss. 4, 5, 8 and 15, not s. 3.
    assert "pending suit" in TOOLS[0]["inputSchema"]["properties"]["instalments"]["description"]
    assert "Maintenance pending suit (s. 3) is not one" in run(ARREARS)["scope_note"]


# --- Leave of the court (s. 12) --------------------------------------------------------------------


def test_twelve_month_limit() -> None:
    def leave(due_day, begun, **more):
        return run(ARREARS, calculation_date="2026-04-11", instalments=due((due_day, 10_000)), proceedings_begun_date=begun,
                   **more)["leave"]

    assert leave("2025-02-15", "2026-02-15") == "not_needed"  # Exactly 12 months is not more than 12 months.
    assert leave("2025-02-14", "2026-02-15") == "needed"
    assert leave("2024-02-29", "2025-02-28") == "not_needed"
    assert leave("2024-02-29", "2025-03-01") == "needed"
    assert leave("2023-02-28", "2024-02-28") == "not_needed"
    assert leave("2023-02-28", "2024-02-29") == "needed"
    # Without proceedings, calculation_date is tested. Arrears paid before they began need no leave.
    assert run(ARREARS, instalments=due(("2025-04-10", 10_000)))["leave"] == "needed"
    assert run(ARREARS, instalments=due(("2025-04-11", 10_000)))["leave"] == "not_needed"
    assert leave("2025-02-14", "2026-02-15", payments=paid(("2026-02-14", 20_000))) == "not_needed"
    refuse(ARREARS, "after calculation_date", proceedings_begun_date="2026-04-12")


def test_arrears_that_need_leave_are_split_out() -> None:
    """HK$365,000 due on 1 January 2023 and on 1 April 2026; ten days at HK$80 on the second."""
    r = run(ARREARS, instalments=due(("2023-01-01", 36_500_000), ("2026-04-01", 36_500_000)))
    old = oracle(date(2026, 4, 11), {date(2023, 1, 1): 36_500_000}, {})[0]
    assert r["needs_leave_interest_cents"] in (old, old + 1)
    assert r["needs_leave_cents"] == 36_500_000 + r["needs_leave_interest_cents"]
    assert r["total_without_leave_cents"] == 36_500_000 + 80_000
    assert r["surcharge_ceiling_cents"] == 36_500_000
    assert [row["over_12_months"] for row in r["unpaid_instalments"]] == [True, False]
    # A payment that covers only part of the interest makes the split of the rest uncertain.
    part = run(ARREARS, TIER1, instalments=due(("2023-01-01", 36_500_000), ("2026-04-01", 36_500_000)),
               payments=paid(("2026-04-11", 80_000)))
    assert part["total_without_leave_cents"] == 36_500_000 and "covered only part" in part["verification_scope_note"]
    # One that covers all of it does not.
    full = run(ARREARS, instalments=due(("2023-01-01", 36_500_000), ("2026-04-01", 36_500_000)),
               payments=paid(("2026-04-11", r["interest_unpaid_cents"] + 36_500_000)))
    assert (full["needs_leave_cents"], full["total_without_leave_cents"]) == (36_500_000, 0)


def test_leave_granted() -> None:
    two = due(("2024-06-01", 36_500_000), ("2026-04-01", 36_500_000))
    r = run(ARREARS, TIER1, instalments=two, leave_from_date="2026-04-06")
    # Five days for the old instalment, from the date the court specified, and ten for the other.
    assert (r["leave"], r["interest_unpaid_cents"], r["needs_leave_cents"]) == ("granted", 5 * 8_000 + 10 * 8_000, 0)
    # Leave makes the old arrears count towards the ceiling. The other reading of s. 28AB(13) is shown too.
    assert (r["surcharge_ceiling_cents"], r["surcharge_ceiling_later_arrears_only_cents"]) == (73_000_000, 36_500_000)
    assert "s. 28AB(13)" in r["verification_scope_note"]
    # A specified date on or before the due date changes nothing and leaves nothing out.
    for day in ("2024-05-01", "2024-06-01"):
        same = run(ARREARS, instalments=two, leave_from_date=day)
        plain = run(ARREARS, instalments=two)
        assert same["interest_unpaid_cents"] == plain["interest_unpaid_cents"]
        assert same["surcharge_ceiling_cents"] == 73_000_000
        assert not {"surcharge_ceiling_later_arrears_only_cents"} & (same.keys() | plain.keys())
    earlier = run(ARREARS, TIER1, instalments=two, leave_from_date="2026-04-06", payments=paid(("2025-06-01", 1_000_000)))
    assert "Payments made before leave_from_date" in earlier["verification_scope_note"]
    assert earlier["maintenance_unpaid_cents"] == 72_000_000
    later = run(ARREARS, TIER1, instalments=two, leave_from_date="2026-04-06", payments=paid(("2026-04-06", 1_000_000)))
    assert "Payments made before" not in later["verification_scope_note"]
    # An instalment earns nothing before it is due, even if the court specified an earlier date for the others.
    both = due(("2024-05-01", 36_500_000), ("2024-06-01", 36_500_000))
    assert run(ARREARS, instalments=both, leave_from_date="2024-05-01")["interest_unpaid_cents"] \
        == run(ARREARS, instalments=both)["interest_unpaid_cents"]
    # What counts is what was unpaid when proceedings began: this was cleared later, with five days of interest.
    cleared = run(ARREARS, calculation_date="2026-04-20", instalments=due(("2024-06-01", 36_500_000)),
                  proceedings_begun_date="2026-04-01", leave_from_date="2026-04-06",
                  payments=paid(("2026-04-11", 36_500_000 + 10_000_000)))
    assert (cleared["total_owed_cents"], cleared["credit_cents"]) == (0, 10_000_000 - 5 * 8_000)
    assert cleared["surcharge_ceiling_cents"] == 0 and "surcharge_ceiling_later_arrears_only_cents" not in cleared
    # Only what is still unpaid counts, on either reading, and never arrears from before 1 May 2005.
    rest = run(ARREARS, TIER1, instalments=two, leave_from_date="2026-04-06",
               payments=paid(("2026-04-11", 15 * 8_000 + 36_500_000 + 500)))
    assert (rest["surcharge_ceiling_cents"], rest["surcharge_ceiling_later_arrears_only_cents"]) == (36_499_500, 0)
    ancient = run(ARREARS, calculation_date="2007-01-01", instalments=due(("2005-04-30", 1_000)), leave_from_date="2006-12-01")
    assert ancient["surcharge_ceiling_cents"] == 0 and "surcharge_ceiling_later_arrears_only_cents" not in ancient
    refuse(ARREARS, "has no effect", instalments=two, leave_from_date="2026-04-06", payments=paid(("2024-06-01", 36_500_000)))
    refuse(ARREARS, "has no effect", leave_from_date="2026-04-01")
    refuse(ARREARS, "after calculation_date", instalments=two, leave_from_date="2026-04-12")


# --- A separate calculation, one day at a time -----------------------------------------------------


def oracle(end: date, instalments: dict[date, int], payments: dict[date, int], court: Fraction | None = None) -> tuple:
    """Whole cents of interest, unpaid maintenance and credit. Each day: add what falls due, apply payments, add interest."""
    owed: dict[date, int] = {}
    interest, fund, day = Fraction(0), 0, min(instalments)
    fund = sum(cents for paid_day, cents in payments.items() if paid_day < day)
    while True:
        if day in instalments:
            owed[day] = instalments[day]
        fund += payments.get(day, 0)
        part = min(fund, int(interest))
        interest, fund = interest - part, fund - part
        for key in sorted(owed, reverse=True):
            part = min(fund, owed[key])
            owed[key], fund = owed[key] - part, fund - part
        if day == end:
            return int(interest), sum(owed.values()), fund
        earning = sum(cents for key, cents in owed.items() if key >= date(2005, 5, 1))
        rate = quarter_rate(day) if court is None and earning else court or 0
        interest += Fraction(earning) * rate / (366 if calendar.isleap(day.year) else 365)
        day += timedelta(days=1)


def test_random_cases_against_the_daily_calculation() -> None:
    rng = random.Random(185)
    split = 0
    for case in range(400):
        start = date(2005, 1, 1) + timedelta(days=rng.randrange(7_400))
        end = max(start + timedelta(days=rng.randrange(1, 900)), date(2005, 5, 1))
        span = (end - start).days
        instalments = {start + timedelta(days=rng.randrange(span + 1)): rng.randrange(1, 2_000_000)
                       for _ in range(rng.randrange(1, 9))}
        payments = {start + timedelta(days=rng.randrange(span + 1)): rng.randrange(1, 10 ** rng.randrange(2, 8))
                    for _ in range(rng.randrange(6))}
        court = rng.choice([None, None, None, rng.randrange(200_000)])
        r = execute_tool(TOOL, dict(
            mode="arrears", calculation_date=end.isoformat(),
            instalments=due(*((d.isoformat(), c) for d, c in rng.sample(sorted(instalments.items()), len(instalments)))),
            payments=paid(*((d.isoformat(), c) for d, c in rng.sample(sorted(payments.items()), len(payments)))),
            **({} if court is None else {"court_rate_per_million": court})))
        expected = oracle(end, instalments, payments, None if court is None else Fraction(court, 10**6))
        assert (r["interest_unpaid_cents"], r["maintenance_unpaid_cents"], r["credit_cents"]) == expected, (case, r)
        split += r["leave"] == "needed"
    assert split > 50


def test_interest_grows_with_time_and_amount() -> None:
    previous = -1
    for day in range(0, 800, 7):
        end = (date(2023, 11, 1) + timedelta(days=day)).isoformat()
        now = execute_tool(TOOL, {**ARREARS, "calculation_date": end, "instalments": due(("2023-11-01", 999_999))})
        more = execute_tool(TOOL, {**ARREARS, "calculation_date": end, "instalments": due(("2023-11-01", 1_099_999))})
        assert previous < now["interest_unpaid_cents"] <= more["interest_unpaid_cents"]
        assert now["surcharge_ceiling_cents"] <= now["maintenance_unpaid_cents"]
        previous = now["interest_unpaid_cents"]


# --- Attachment of income --------------------------------------------------------------------------


def test_attachment_amounts() -> None:
    def amounts(base, **changes):
        r = run(base, **changes)
        assert r["pay_to_payee_cents"] + r["administrative_charge_cents"] + r["section_32_deductions_cents"] \
            + r["income_left_cents"] == {**base, **changes}["income_cents"]
        return r["pay_to_payee_cents"], r["shortfall_cents"], r["administrative_charge_cents"], r["income_left_cents"]

    assert amounts(WAGES) == (600_000, 0, 0, 1_300_000)
    # s. 28(5): the attached amount gives way to the other deductions.
    assert amounts(WAGES, income_cents=700_000) == (600_000, 0, 0, 0)
    assert amounts(WAGES, income_cents=699_999) == (599_999, 1, 0, 0)
    assert amounts(WAGES, income_cents=100_000) == (0, 600_000, 0, 0)
    # The administrative charge comes out of what is left (r. 7(2)(c)).
    assert amounts(WAGES, income_cents=760_000, administrative_charge_cents=50_000) == (600_000, 0, 50_000, 10_000)
    assert amounts(WAGES, income_cents=720_000, administrative_charge_cents=50_000) == (600_000, 0, 20_000, 0)
    # Other income: r. 7(3)(i)(A) pays all of it over if it falls short.
    assert amounts(OTHER) == (600_000, 0, 0, 1_400_000)
    assert amounts(OTHER, income_cents=599_999) == (599_999, 1, 0, 0)
    refuse(WAGES, "cannot exceed the wages", income_cents=99_999)
    refuse(WAGES, "exactly if the income is wages", drop="section_32_deductions_cents")
    refuse(OTHER, "exactly if the income is wages", section_32_deductions_cents=0)
    refuse(WAGES, "administrative_charge_cents", administrative_charge_cents=50_001)


def test_attachment_start() -> None:
    def start(**changes):
        return run(WAGES, **changes)["comply_from_date"]

    assert start() == "2026-06-15"
    assert start(order_start_date="2026-06-14") == start(order_start_date="2026-06-15") == "2026-06-15"
    assert start(order_start_date="2026-06-16") == "2026-06-16"


@pytest.mark.parametrize(("event", "last", "rule", "who"), [
    ("verification_order_made", "2026-06-15", "5(2)(a)", "income source"),
    ("verification_order_but_not_income_source", "2026-06-08", "5(2)(b)", "person named as income source"),
    ("attachment_order_received_but_not_income_source", "2026-06-08", "7(4)", "person named as income source"),
    ("income_source_ceased", "2026-06-08", "7(4)", "income source"),
    ("application_served_on_payer", "2026-06-15", "4(1)", "payer"),
    ("payer_income_increased", "2026-06-08", "8(3)", "payer"),
    ("payer_left_income_source", "2026-06-22", "8(4) and (6)", "payer"),
    ("payer_entitled_to_new_income", "2026-06-22", "8(5) and (6)", "payer"),
])
def test_deadlines(event, last, rule, who) -> None:
    r = run(DEADLINE, event=event)
    assert (r["last_date"], r["section"], r["who"]) == (last, f"Cap. 13A r. {rule}", who)
    # Cap. 1 s. 71(1A)(c): closed days do not count in 7 days to do something at a court office. Rule 8(3) has 7 days too, but
    # for notice to the payee.
    assert ("s. 71(1A)(c)" in r["deadline_note"]) is (rule in ("5(2)(b)", "7(4)"))
    assert ("notice to the specified payee" in r["deadline_note"]) is (rule == "7(4)")
    assert ("payee_note" in r) is rule.startswith("8(")


def test_what_the_payer_has_to_say() -> None:
    assert "new income source" in run(DEADLINE, event="payer_income_increased")["action"]
    assert "no income that can be attached" in run(DEADLINE, event="payer_left_income_source")["action"]


def test_arrears_fixed_by_a_court_earn_no_interest() -> None:
    order = [{"kind": "arrears", "payable_date": "2025-01-01", "amount_cents": 10_000_000}]
    plain, ordered = run(ARREARS), run(ARREARS, court_orders=order)
    assert ordered["interest_unpaid_cents"] == plain["interest_unpaid_cents"]
    assert ordered["ordered_arrears_unpaid_cents"] == 10_000_000 and "earn no interest" in ordered["scope_note"]


# --- Orders for a child (s. 10) --------------------------------------------------------------------


def test_child_order() -> None:
    def result(**changes):
        r = run(CHILD, **changes)
        return r["under_18_on_order_date"], r["order_possible"], r["can_run_past_18"], r["turns_18_on"]

    assert result() == (True, True, False, "2026-06-15")
    assert result(order_date="2026-06-15") == (False, False, False, "2026-06-15")
    assert result(education_or_training=True) == (True, True, True, "2026-06-15")
    assert result(order_date="2026-06-15", education_or_training=True) == (False, True, True, "2026-06-15")
    assert result(order_date="2040-01-01", special_circumstances=True) == (False, True, True, "2026-06-15")
    # Cap. 410 s. 5(2): a child born on 29 February turns 18 on 1 March.
    assert result(birth_date="2008-02-29", order_date="2026-02-28")[::3] == (True, "2026-03-01")
    assert result(birth_date="2008-02-29", order_date="2026-03-01")[::3] == (False, "2026-03-01")
    assert run(CHILD, education_or_training=True, special_circumstances=True)["grounds"] == [
        "education_or_training", "special_circumstances"]
    refuse(CHILD, "after order_date", birth_date="2026-06-15", order_date="2026-06-14")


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
    for key in ("instalments", "payments", "court_orders"):
        assert schema["properties"][key]["maxItems"] == 400
    # The issue says full-time education. s. 10(3)(a) does not.
    assert "need not be full-time" in schema["properties"]["education_or_training"]["description"]
    for case in (ARREARS, WAGES, OTHER, DEADLINE, CHILD):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (ARREARS, WAGES, OTHER, DEADLINE, CHILD):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
        for other in (ARREARS, WAGES, DEADLINE, CHILD):
            if other["mode"] != base["mode"]:
                reject({**other, **base})
    for base, key in (
        (ARREARS, "calculation_date"), (ARREARS, "proceedings_begun_date"), (WAGES, "order_served_date"),
        (WAGES, "order_start_date"), (DEADLINE, "event_date"), (CHILD, "birth_date"), (CHILD, "order_date"),
    ):
        for bad in ("2026-02-30", "2026-4-01", " 2026-04-01", 20260401, None, "2100-01-01"):
            reject({**base, key: bad})
    for base, key, top in (
        (WAGES, "attached_amount_cents", 10**13), (WAGES, "income_cents", 10**13), (WAGES, "section_32_deductions_cents", 10**13),
        (WAGES, "administrative_charge_cents", 50_000), (ARREARS, "court_rate_per_million", 10**6),
    ):
        for bad in (True, -1, 1.0, "1", top + 1):
            reject({**base, key: bad})
    for base, key in ((WAGES, "income_is_wages"), (CHILD, "education_or_training"), (CHILD, "special_circumstances")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    reject({**DEADLINE, "event": "other"})
    good = {"instalments": due(("2026-04-01", 1))[0], "payments": paid(("2026-04-01", 1))[0],
            "court_orders": ordered(("costs", "2026-04-01", 1))[0]}
    for key, row in good.items():
        day = next(k for k in row if k.endswith("date"))
        assert client.post(f"/v1/eval/{TOOL}", json={**ARREARS, key: [row] * 400}).status_code == 200
        for bad in (
            {}, "x", [1], [None], [{}], [{**row, "note": "x"}], [{**row, day: "2026-04-12"}], [{**row, day: "2026-4-1"}],
            [{**row, day: None}], [{**row, "amount_cents": -1}], [{**row, "amount_cents": 1.0}], [{**row, "amount_cents": True}],
            [{**row, "amount_cents": 10**13 + 1}], [row] * 401, *([{k: v for k, v in row.items() if k != gone}] for gone in row),
        ):
            reject({**ARREARS, key: bad})
    reject({**ARREARS, "instalments": []})
    reject({**ARREARS, "instalments": [], "court_orders": []})
    reject({**ARREARS, "court_orders": [{**good["court_orders"], "kind": "fine"}]})
