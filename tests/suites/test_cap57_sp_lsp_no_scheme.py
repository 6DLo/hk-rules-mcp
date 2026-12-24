"""`hk_severance_lsp_eval` for employees who never had MPF or ORSO contributions (Cap. 57 s.31ZEA, issue #271).

Schedule 11 splits the calculation at 1 May 2025 only if the employer has to contribute to such a scheme. For anyone else
ss.31G(1) and 31V(1) use the last wages for the whole service. The Labour Department (abolition FAQ, Q14) counts as anyone
else only those without contributions throughout the employment. Expected amounts are worked out separately here.
"""

from __future__ import annotations

import datetime as dt
import json
import random
from fractions import Fraction
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, TOOLS, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_severance_lsp_eval"
TRANSITION = dt.date(2025, 5, 1)
HELPER = dict(payment_type="lsp", commencement_date="2016-10-01", termination_date="2026-09-30",
              termination_monthly_wage_cents=522_000, scheme_contributions_payable=False)
SPLIT_KEYS = {
    "pre_transition_years", "pre_transition_days", "post_transition_years", "post_transition_days",
    "raw_pre_transition_cents", "raw_post_transition_cents", "pre_transition_cents", "post_transition_cents",
}


def run(**changes) -> dict:
    return execute_tool(TOOL, {k: v for k, v in {**HELPER, **changes}.items() if v is not ...})


def later(day: dt.date, years: int) -> dt.date:
    try:
        return day.replace(year=day.year + years)
    except ValueError:  # 29 February
        return dt.date(day.year + years, 2, 28)


def service(start: dt.date, last_day: dt.date) -> tuple[int, int, int]:
    """Whole years, days left over, and the length of the year they fall in."""
    end, years = last_day + dt.timedelta(days=1), 0
    while later(start, years + 1) <= end:
        years += 1
    return years, (end - later(start, years)).days, (later(start, years + 1) - later(start, years)).days


def expected(wages: int, years: int, days: int, length: int) -> int:
    exact = min(wages, 2_250_000) * Fraction(2, 3) * (years + Fraction(days, length))
    return min(int(exact + Fraction(1, 2)), 39_000_000)


def test_vectors() -> None:
    vectors = json.loads((ROOT / "vectors/suites/cap57_sp_lsp_no_scheme.json").read_text())["vectors"]
    assert len(vectors) == 6
    for v in vectors:
        r = execute_tool(v["tool"], v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


def test_the_last_wages_apply_to_the_whole_service() -> None:
    r = run()
    assert (r["total_sp_lsp_cents"], r["service_years"], r["service_days"]) == (3_480_000, 10, 0)
    assert r["verification_tier"] == "tier2_boundary_swept" and r["lean_theorems"] == []
    assert "two-part" in r["verification_scope_note"] and "never had MPF" in r["regime_applied"]
    assert not SPLIT_KEYS & r.keys()
    # The two-part result for the same person was too low.
    split = run(scheme_contributions_payable=True, pre_transition_monthly_wage_cents=499_000)
    assert split["total_sp_lsp_cents"] == 3_348_427 and split["verification_tier"] == "tier3_lean4_proved"


def test_random_service_by_dates_and_by_years_and_days() -> None:
    rng, checked = random.Random(271), 0
    while checked < 3000:
        start = TRANSITION - dt.timedelta(days=rng.choice((1, 2, 364, 365, 366, rng.randint(1, 12_000))))
        last = TRANSITION + dt.timedelta(days=rng.choice((0, 1, 363, 364, 365, rng.randint(0, 5_000))))
        wages, kind = rng.choice((522_000, 2_249_999, 2_250_000, 2_250_001, rng.randint(0, 4_000_000))), rng.choice(("sp", "lsp"))
        years, days, length = service(start, last)
        case = dict(payment_type=kind, commencement_date=str(start), termination_date=str(last), termination_monthly_wage_cents=wages)
        r = run(**case)
        assert (r["service_years"], r["service_days"]) == (years, days), case
        assert r["net_employer_cash_payable_cents"] == r["total_sp_lsp_cents"] == expected(wages, years, days, length), case
        assert r["qualifying_service_met"] is (years >= (2 if kind == "sp" else 5)), case
        if (start.month, start.day) != (2, 29):  # Years and days cannot say that service began on 29 February.
            two = execute_tool(TOOL, {**case, "pre_transition_monthly_wage_cents": wages})
            split = {k: two[k] for k in ("pre_transition_years", "pre_transition_days", "post_transition_years", "post_transition_days")}
            by_years = run(**case, **split)
            assert by_years["total_sp_lsp_cents"] == r["total_sp_lsp_cents"], (case, split)
            assert by_years["qualifying_service_met"] is r["qualifying_service_met"]
            assert run(**{**case, "commencement_date": ...}, **split)["service_days"] == days
        checked += 1


def test_service_from_a_leap_day_or_given_twice() -> None:
    # From 29 February 2020 to 28 February 2028 is exactly 8 years: the eighth anniversary is 29 February 2028.
    r = run(commencement_date="2020-02-29", termination_date="2028-02-28")
    assert (r["service_years"], r["service_days"], r["total_sp_lsp_cents"]) == (8, 0, 2_784_000)
    # Years and days take priority over the dates, as in the two-part calculation.
    r = run(pre_transition_years=5, post_transition_years=1)
    assert (r["service_years"], r["service_days"], r["total_sp_lsp_cents"]) == (6, 0, 2_088_000)


def test_one_cent_either_side_of_the_ceiling() -> None:
    for start, last, wages, exact in (
        ("1999-04-10", "2025-04-30", 2_245_032, 38_999_999), ("1999-05-01", "2025-04-30", 2_250_000, 39_000_000),
        ("1999-04-03", "2025-04-30", 2_243_381, 39_000_001),
        ("2000-04-09", "2026-04-30", 2_244_796, 38_999_999), ("1999-03-21", "2026-04-30", 2_157_690, 39_000_000),
        ("2000-04-30", "2026-04-30", 2_249_763, 39_000_001),
    ):
        years, days, length = service(dt.date.fromisoformat(start), dt.date.fromisoformat(last))
        assert int(wages * Fraction(2, 3) * (years + Fraction(days, length)) + Fraction(1, 2)) == exact
        r = run(commencement_date=start, termination_date=last, termination_monthly_wage_cents=wages)
        assert (r["total_sp_lsp_cents"], r["cap_390k_applied"]) == (min(exact, 39_000_000), exact > 39_000_000), start


def test_ceiling_and_offsets() -> None:
    for start, total, capped in (("2000-05-01", 39_000_000, False), ("2000-04-30", 39_000_000, True)):
        r = run(commencement_date=start, termination_date="2026-04-30", termination_monthly_wage_cents=2_250_000)
        assert (r["total_sp_lsp_cents"], r["cap_390k_applied"]) == (total, capped)
    # Gratuities and voluntary benefits still reduce the payment (ss.31I and 31Y).
    for gratuity, net in ((0, 3_480_000), (1_000_000, 2_480_000), (3_480_000, 0), (9_000_000, 0)):
        r = run(employer_voluntary_mpf_or_gratuity_cents=gratuity)
        assert (r["net_employer_cash_payable_cents"], r["ervc_offset_cents"]) == (net, min(gratuity, 3_480_000))
        assert r["verification_tier"] == "tier2_boundary_swept"


def test_contributions_that_stopped_at_65_still_count() -> None:
    # Hired at 59 and over 65 at the end. Two parts, and the mandatory benefits come off the first.
    person = dict(commencement_date="2016-05-01", termination_date="2027-04-30", termination_monthly_wage_cents=1_800_000)
    r = run(**person, pre_transition_monthly_wage_cents=1_500_000, employer_mandatory_mpf_cents=4_000_000,
            scheme_contributions_payable=True)
    assert (r["total_sp_lsp_cents"], r["net_employer_cash_payable_cents"]) == (11_400_000, 7_400_000)
    # Mandatory benefits show that contributions were payable, so false is wrong.
    assert run(**person, employer_mandatory_mpf_cents=0) == run(**person)
    with pytest.raises(ValueError, match="employer_mandatory_mpf_cents must be 0"):
        run(**person, employer_mandatory_mpf_cents=1)
    # Without them, only the note and the description of the input can say so.
    assert "turned 65" in run(**person)["scheme_contributions_note"]
    tool = next(t for t in TOOLS if t["name"] == TOOL)
    description = tool["inputSchema"]["properties"]["scheme_contributions_payable"]["description"]
    assert "true for someone who turned 65" in description and "already 65 when it began" in description


def test_wages_before_may_2025_are_not_needed() -> None:
    assert run(pre_transition_monthly_wage_cents=522_000) == run()
    with pytest.raises(ValueError, match="Omit pre_transition_monthly_wage_cents"):
        run(pre_transition_monthly_wage_cents=521_999)
    with pytest.raises(ValueError, match="set scheme_contributions_payable to false"):
        run(scheme_contributions_payable=...)


def test_the_option_changes_nothing_else() -> None:
    wages = dict(pre_transition_monthly_wage_cents=499_000)
    assumed, stated = run(scheme_contributions_payable=..., **wages), run(scheme_contributions_payable=True, **wages)
    assert "never so in this employment" in assumed.pop("scheme_contributions_note") and assumed == stated
    assert assumed["verification_tier"] == "tier3_lean4_proved"
    assert run(scheme_contributions_payable=None, **wages)["scheme_contributions_note"]
    for start, last in OUTSIDE:
        case = dict(commencement_date=start, termination_date=last, employer_mandatory_mpf_cents=700_000)
        assumed, stated = (run(**case, scheme_contributions_payable=value) for value in (..., True))
        assert assumed == stated and "scheme_contributions_note" not in assumed
        assert assumed["verification_tier"] == "tier3_lean4_proved" and SPLIT_KEYS <= assumed.keys()


# All of the service before 1 May 2025, or all of it from that day.
OUTSIDE = (("2015-01-01", "2025-04-30"), ("2025-05-01", "2031-06-15"))


def test_false_means_the_same_on_every_date() -> None:
    dates = (*OUTSIDE, ("2015-01-01", "2025-05-01"), ("2025-04-30", "2031-06-15"), ("2016-10-01", "2026-09-30"))
    formats = set()
    for start, last in dates:
        years, days, length = service(dt.date.fromisoformat(start), dt.date.fromisoformat(last))
        case = dict(commencement_date=start, termination_date=last)
        r = run(**case)
        assert (r["service_years"], r["service_days"]) == (years, days)
        assert r["net_employer_cash_payable_cents"] == expected(522_000, years, days, length)
        assert r["verification_tier"] == "tier2_boundary_swept" and r["ermc_retained_by_employee_cents"] == 0
        assert not SPLIT_KEYS & r.keys() and "stale_weight_warning" not in r
        formats.add((*r, r["regime_applied"], r["verification_scope_note"], r["scheme_contributions_note"]))
        # Contradictory inputs are refused, by dates and by years and days.
        split = dict(commencement_date=...)
        split |= {"pre_transition_years": 6} if last < "2025-05-01" else {"post_transition_years": 6}
        for entry in (case, dict(termination_date=last, **split)):
            for kind in ("sp", "lsp"):
                assert run(**entry, payment_type=kind, employer_mandatory_mpf_cents=0,
                           pre_transition_monthly_wage_cents=522_000) == run(**entry, payment_type=kind)
                for cents in (1, 700_000):
                    with pytest.raises(ValueError, match="employer_mandatory_mpf_cents must be 0"):
                        run(**entry, payment_type=kind, employer_mandatory_mpf_cents=cents)
                for wages in (0, 521_999, 522_001):
                    with pytest.raises(ValueError, match="Omit pre_transition_monthly_wage_cents"):
                        run(**entry, payment_type=kind, pre_transition_monthly_wage_cents=wages)
    assert len(formats) == 1


def test_false_changes_no_amount_outside_the_straddle() -> None:
    rng = random.Random(273)
    for _ in range(2000):
        length, gratuity = rng.randint(1, 12_000), rng.choice((0, rng.randint(0, 5_000_000)))
        if rng.random() < 0.5:
            last = TRANSITION - dt.timedelta(days=rng.choice((1, 2, rng.randint(1, 3_000))))
            start = last - dt.timedelta(days=length)
        else:
            start = TRANSITION + dt.timedelta(days=rng.choice((0, 1, rng.randint(0, 3_000))))
            last = start + dt.timedelta(days=length)
        case = dict(payment_type=rng.choice(("sp", "lsp")), commencement_date=str(start), termination_date=str(last),
                    termination_monthly_wage_cents=rng.randint(0, 4_000_000), employer_voluntary_mpf_or_gratuity_cents=gratuity)
        one, proved = run(**case), run(**case, scheme_contributions_payable=True)
        same = one.keys() & proved.keys() - {"regime_applied", "verification_tier", "lean_theorems"}
        assert {"total_sp_lsp_cents", "net_employer_cash_payable_cents", "cap_390k_applied", "qualifying_service_met"} <= same
        assert {k: one[k] for k in same} == {k: proved[k] for k in same}, case
        assert one["total_sp_lsp_cents"] == expected(case["termination_monthly_wage_cents"], *service(start, last)), case
        by = [f"{part}_transition_{unit}" for part in ("pre", "post") for unit in ("years", "days")]
        split = {k: proved[k] for k in by}
        assert (one["service_years"], one["service_days"]) == (sum(proved[k] for k in by[::2]), sum(proved[k] for k in by[1::2]))
        a, b = (run(**{**case, "commencement_date": ...}, **split, scheme_contributions_payable=v) for v in (False, True))
        assert a["total_sp_lsp_cents"] == b["total_sp_lsp_cents"] and a["qualifying_service_met"] is b["qualifying_service_met"]


def test_http() -> None:
    RATE_LIMITER.configure(limit_rpm=100_000)
    TELEMETRY.reset()
    try:
        with TestClient(app) as client:
            assert client.post(f"/v1/eval/{TOOL}", json=HELPER).json() == execute_tool(TOOL, HELPER)
            for bad in (0, 1, "false", "no", [], {}):
                r = client.post(f"/v1/eval/{TOOL}", json={**HELPER, "scheme_contributions_payable": bad})
                assert r.status_code == 422, (bad, r.text)
            for start, last in (*OUTSIDE, (HELPER["commencement_date"], HELPER["termination_date"])):
                case = {**HELPER, "commencement_date": start, "termination_date": last}
                assert client.post(f"/v1/eval/{TOOL}", json=case).status_code == 200
                for bad in (dict(employer_mandatory_mpf_cents=1), dict(pre_transition_monthly_wage_cents=1)):
                    assert client.post(f"/v1/eval/{TOOL}", json={**case, **bad}).status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()
