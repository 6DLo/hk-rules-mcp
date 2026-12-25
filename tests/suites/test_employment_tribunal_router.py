"""Forum and time limits for employment claims. Expected results are worked out separately from the text of the Ordinances."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.employment_tribunal_router import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_employment_tribunal_eval"
NAME = "employment_tribunal_router.json"
TIER1, TIER3 = "tier1_official_vectors", "tier3_lean4_proved"
WAGES = dict(claim_type="contract_or_ordinance", filing_date="2026-12-01", claimant_amounts_cents=[1_000_000],
             right_of_action_from="2026-06-01")
SEVERANCE = dict(WAGES, claim_type="severance_payment", relevant_date="2026-03-31")
VIA = dict(claim_type="part_via", filing_date="2026-06-01", relevant_date="2026-01-15")
TORT = dict(claim_type="tort", filing_date="2026-12-01", claimant_amounts_cents=[1_000_000])
INJURY = dict(claim_type="employees_compensation", filing_date="2026-12-01")
ALL = (WAGES, SEVERANCE, VIA, TORT, INJURY)


def run(base: dict, tier: str = TIER3, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier and ("verification_scope_note" in r) is (tier == TIER1), (case, r)
    assert (len(r["lean_theorems"]) > 0) is (tier == TIER3), (case, r)
    if tier == TIER1:
        assert r["lean_theorems"] == [], (case, r)
    assert (r["claim_type"], r["filing_date"]) == (case["claim_type"], case["filing_date"])
    assert ("lawyers_may_appear" in r) is (r["forum"] in ("mecab", "labour_tribunal"))
    assert r.get("lawyers_may_appear", False) is False
    assert ("review_application_fee_cents" in r) is (r["forum"] in ("mecab", "labour_tribunal"))
    assert ("Cap. 453A" in r.get("fee_note", "")) is (r["forum"] == "mecab")
    return r


def extension_notes(r: dict) -> tuple[bool, bool]:
    """Whether the note on a closed registry (Cap. 1 s. 71(1A)) and the one on other limits in months (s. 71(1)(b)) are there."""
    note = r.get("verification_scope_note", "")
    return "s. 71(1A)(a)" in note, "CACV 220/2000" in note


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


def shift(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 14
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- The Board or the Labour Tribunal --------------------------------------------------------------


@pytest.mark.parametrize(("first", "last", "claimants", "limit"), [
    # Cap. 453 Sch. (a), (b) and (c): what counts is whether the right arose wholly before each date.
    ("1997-06-24", None, 5, 500_000), ("1997-06-25", None, 10, 800_000), ("1997-06-24", "1997-06-25", 10, 800_000),
    ("2021-09-16", None, 10, 800_000), ("1997-06-24", "2021-09-16", 10, 800_000), ("2021-09-17", None, 10, 1_500_000),
    ("2021-09-16", "2021-09-17", 10, 1_500_000), ("1997-06-24", "2021-09-17", 10, 1_500_000),
])
def test_amount_and_claimant_limits(first, last, claimants, limit) -> None:
    base = dict(WAGES, filing_date="2021-10-01", right_of_action_from=first, memorandum_filed=True,
                **({"right_of_action_to": last} if last else {}))
    old = TIER1 if first < "2015-10-01" else TIER3  # Before the Board, more than 6 years later.
    for count, amount, forum, outside in (
        (1, limit - 1, "mecab", []), (1, limit, "mecab", []), (1, limit + 1, "labour_tribunal", ["over_amount_limit"]),
        (claimants - 1, limit, "mecab", []), (claimants, limit, "mecab", []),
        (claimants + 1, 1, "labour_tribunal", ["over_claimant_limit"]),
        (claimants + 1, limit + 1, "labour_tribunal", ["over_claimant_limit", "over_amount_limit"]),
    ):
        r = run(base, old if forum == "mecab" else TIER3, claimant_amounts_cents=[amount] * count)
        assert (r["forum"], r["mecab"]["outside_because"]) == (forum, outside)
        assert (r["mecab"]["max_claimants"], r["mecab"]["max_cents_per_claimant"]) == (claimants, limit)
        assert (r["claimants"], r["total_claimed_cents"]) == (count, count * amount)
        assert r["mecab"].get("possible_with") == (["abandon_excess"] if outside == ["over_amount_limit"] else None)
        assert r["representation_section"] == ("Cap. 453 s. 22(2)" if forum == "mecab" else "Cap. 25 s. 23(2)")


def test_twelve_months() -> None:
    for arose, last_day in (("2025-06-10", "2026-06-10"), ("2024-02-29", "2025-02-28"), ("2023-02-28", "2024-02-28"),
                            ("2024-12-31", "2025-12-31")):
        for late in (-1, 0, 1, 7, 8, 400):
            case = dict(WAGES, filing_date=shift(last_day, late), right_of_action_from=arose)
            r = run(case, TIER1 if 0 < late <= 7 else TIER3)
            # The Board is not a court office (Cap. 1 s. 71(2)), and 12 months are not a period of days.
            assert extension_notes(r) == (False, 0 < late <= 7)
            assert r["forum"] == ("labour_tribunal" if late > 0 else "mecab")
            assert r["mecab"]["last_filing_day_for_earliest_part"] == last_day
            assert r["mecab"]["time_status"] == ("out_of_time" if late > 0 else "in_time")
            assert r["mecab"]["outside_because"] == (["over_12_months"] if late > 0 else [])
            assert "severance_of_late_part" not in r["mecab"]
            assert ("late_claim_note" in r) is (late > 0)
            if late > 0:
                assert r["mecab"]["possible_with"] == ["memorandum_filed"]
                assert "subject to section 7" in r["late_claim_note"] and "s. 7(3)" in r["late_claim_note"]
                assert late > 7 or "7 days or less" in r["verification_scope_note"]
            assert run(case, memorandum_filed=True)["forum"] == "mecab"  # s. 7(1)


def test_a_claim_across_the_twelve_months() -> None:
    case = dict(WAGES, right_of_action_from="2025-10-01", right_of_action_to="2026-02-01")
    r = run(case, TIER1)
    assert (r["forum"], r["mecab"]["outside_because"]) == ("labour_tribunal", ["partly_over_12_months"])
    assert r["mecab"]["time_status"] == "partly_in_time" and "s. 7(2)" in r["mecab"]["severance_of_late_part"]
    assert "only part of the claim" in r["verification_scope_note"] and "late_claim_note" not in r
    assert (r["mecab"]["last_filing_day_for_earliest_part"], r["mecab"]["last_filing_day_for_latest_part"]) \
        == ("2026-10-01", "2027-02-01")
    agreed = run(case, memorandum_filed=True)
    assert agreed["forum"] == "mecab" and "severance_of_late_part" not in agreed["mecab"]


def test_late_joint_claim_with_different_amounts() -> None:
    # Nothing in a claim that is wholly late could go to the Board, so it does not matter that one claimant is within the limit.
    case = dict(WAGES, claimant_amounts_cents=[1_500_001, 700_000])
    r = run(case, right_of_action_from="2025-06-01")
    assert r["mecab"]["outside_because"] == ["over_amount_limit", "over_12_months"] and "late_claim_note" not in r
    for changes in ({}, {"right_of_action_from": "2025-06-01", "right_of_action_to": "2026-06-01"},
                    {"right_of_action_from": "2025-06-01", "memorandum_filed": True}):
        r = run(case, TIER1, **changes)
        assert r["forum"] == "labour_tribunal" and "Some claimants are above" in r["verification_scope_note"]


def test_the_inverse_time_limit() -> None:
    # One cent more moves the claim from a 12-month limit to a 6-year one.
    r = run(WAGES, right_of_action_from="2021-12-01", claimant_amounts_cents=[1_500_001])
    assert (r["forum"], r["limitation"]["time_status"], r["mecab"]["time_status"]) == ("labour_tribunal", "in_time", "out_of_time")
    assert r["mecab"]["possible_with"] == ["abandon_excess", "memorandum_filed"]
    assert "severance_of_late_part" not in r["mecab"]


def test_six_years() -> None:
    big = dict(WAGES, claimant_amounts_cents=[9_000_000])
    for arose, last_day in (("2021-01-15", "2027-01-15"), ("2020-02-29", "2026-02-28"), ("2018-02-28", "2024-02-28")):
        for late in (-1, 0, 1, 7, 8, 900):
            r = run(big, TIER1 if 0 < late <= 7 else TIER3, filing_date=shift(last_day, late), right_of_action_from=arose)
            assert r["forum"] == "labour_tribunal" and r["limitation"]["last_filing_day_for_earliest_part"] == last_day
            assert r["limitation"]["time_status"] == ("out_of_time" if late > 0 else "in_time")
            assert extension_notes(r) == (0 < late <= 7, False)  # Filed at the Labour Tribunal, a court office.
            agreed = run(WAGES, TIER1 if late > 0 else TIER3, filing_date=shift(last_day, late), right_of_action_from=arose,
                         claimant_amounts_cents=[800_000], memorandum_filed=True)
            assert agreed["forum"] == "mecab" and extension_notes(agreed) == (False, 0 < late <= 7)
    r = run(big, right_of_action_from="2020-01-01", right_of_action_to="2022-01-01")
    assert r["limitation"]["time_status"] == "partly_in_time"
    assert r["limitation"]["last_filing_day_for_latest_part"] == "2028-01-01"
    for filing in ("2026-01-02", "2028-01-02"):  # The day after the 6 years for the earliest part, and for the latest.
        r = run(big, TIER1, right_of_action_from="2020-01-01", right_of_action_to="2022-01-01", filing_date=filing)
        assert extension_notes(r) == (True, False)
    r = run(WAGES, TIER1, right_of_action_from="2020-01-01", claimant_amounts_cents=[800_000], memorandum_filed=True)
    assert r["forum"] == "mecab" and "Cap. 347 before the Board" in r["verification_scope_note"]


def test_giving_up_the_excess() -> None:
    r = run(WAGES, claimant_amounts_cents=[1_500_001, 700_000, 2_000_000], abandon_excess=True)
    assert (r["forum"], r["filing_fee_cents"]) == ("mecab", 5_000)
    assert (r["mecab"]["abandoned_cents"], r["mecab"]["most_recoverable_cents"]) == (500_001, 3_700_000)
    # s. 10 helps only if the amount is the only thing wrong.
    late = dict(WAGES, right_of_action_from="2025-06-01", claimant_amounts_cents=[2_000_000], abandon_excess=True)
    r = run(late)
    assert (r["forum"], r["mecab"]["outside_because"]) == ("labour_tribunal", ["over_amount_limit", "over_12_months"])
    assert r["mecab"]["possible_with"] == ["abandon_excess", "memorandum_filed"] and "abandoned_cents" not in r["mecab"]
    assert run(late, memorandum_filed=True)["forum"] == "mecab"
    r = run(WAGES, claimant_amounts_cents=[2_000_000] * 11, abandon_excess=True)
    assert r["forum"] == "labour_tribunal" and not {"possible_with", "abandoned_cents"} & r["mecab"].keys()
    refuse(WAGES, "no claimant is above", claimant_amounts_cents=[1_500_000], abandon_excess=True)
    assert run(WAGES, abandon_excess=False)["forum"] == "mecab"


def test_some_claimants_above_the_limit() -> None:
    r = run(WAGES, TIER1, claimant_amounts_cents=[1_500_001, 1_500_000])
    assert r["forum"] == "labour_tribunal" and "Filed separately" in r["verification_scope_note"]
    run(WAGES, claimant_amounts_cents=[1_500_001, 1_500_001])
    run(WAGES, claimant_amounts_cents=[1_500_001] + [1] * 10)  # Eleven claimants: the Tribunal in any case.


def test_filing_fees() -> None:
    ten = [1] * 10  # Ten claimants with one cent each, so that small totals also go to the Tribunal.
    for total, fee in ((199_999, 2_000), (200_000, 2_000), (200_001, 3_000), (499_999, 3_000), (500_000, 3_000),
                       (500_001, 4_000), (999_999, 4_000), (1_000_000, 4_000), (1_000_001, 5_000), (10**12, 5_000)):
        r = run(WAGES, claimant_amounts_cents=[*ten, total - 10])
        assert (r["total_claimed_cents"], r["filing_fee_cents"]) == (total, fee)
        assert (r["review_application_fee_cents"], r["leave_to_appeal_application_fee_cents"]) == (4_500, 4_500)
        assert run(VIA, claimant_amounts_cents=[total])["filing_fee_cents"] == fee
    assert "filing_fee_cents" not in run(VIA) and "HK$10 for each defendant's address" in run(VIA)["fee_note"]
    # Cap. 453A has other bands: nothing between HK$30 and HK$50.
    for total, fee in ((1, 2_000), (199_999, 2_000), (200_000, 2_000), (200_001, 3_000), (499_999, 3_000), (500_000, 3_000),
                       (500_001, 5_000), (900_000, 5_000), (1_000_001, 5_000)):
        r = run(WAGES, claimant_amounts_cents=[total])
        assert (r["forum"], r["filing_fee_cents"]) == ("mecab", fee)
        assert (r["review_application_fee_cents"], r["leave_to_appeal_application_fee_cents"]) == (4_500, 4_500)
    # The fee follows the amount still claimed.
    r = run(WAGES, right_of_action_from="1997-06-24", filing_date="2021-10-01", claimant_amounts_cents=[600_000], tier=TIER1,
            abandon_excess=True, memorandum_filed=True)
    assert (r["mecab"]["most_recoverable_cents"], r["filing_fee_cents"]) == (500_000, 3_000)
    note = run(WAGES)["unpaid_award_note"]
    assert "14 days" in note and "HK$350,000" in note and "3 years" in note


# --- Severance payments and Part VIA ---------------------------------------------------------------


def within(start: str, done: str, months: int, first_day_counts: bool) -> bool:
    """Compare months and days instead of building the last day."""
    a, b = date.fromisoformat(start), date.fromisoformat(done)
    gone = ((b.year - a.year) * 12 + b.month - a.month, b.day)
    return gone < (months, a.day) if first_day_counts else gone <= (months, a.day)


# The last day of the 3 months "beginning with" the relevant date, of 6 more months after them, and of the 9 months.
PERIODS = [("2026-01-15", "2026-04-14", "2026-10-14", "2026-10-14"), ("2026-03-31", "2026-06-30", "2026-12-31", "2026-12-30"),
           ("2025-11-30", "2026-02-28", "2026-08-31", "2026-08-29"), ("2025-12-01", "2026-02-28", "2026-08-31", "2026-08-31"),
           ("2023-11-30", "2024-02-29", "2024-08-31", "2024-08-29"), ("2025-05-31", "2025-08-30", "2026-02-28", "2026-02-28")]


@pytest.mark.parametrize(("relevant", "three", "longest", "nine"), PERIODS)
def test_severance_payment_three_months(relevant, three, longest, nine) -> None:
    far = dict(SEVERANCE, relevant_date=relevant, right_of_action_from=relevant)
    for late in (-1, 0, 1, 7, 8):
        done, ok = shift(three, late), late <= 0
        near = 0 < late <= 7
        big = run(far, TIER1 if near else TIER3, filing_date=done, claimant_amounts_cents=[1_500_001])
        assert big["forum"] == "labour_tribunal" and extension_notes(big) == (near, False)
        r = run(far, TIER1 if near else TIER3, filing_date=done)
        assert r["forum"] == "mecab" and extension_notes(r) == (False, near)
        r = r["severance_payment_condition"]
        assert (r["met"], r["met_by_filing"], r["met_by_written_notice"]) == (ok, ok, False)
        assert r["last_day_for_filing"] == r["last_day_for_written_notice"] == three
        r = run(far, TIER1 if 0 < late <= 7 else TIER3, filing_date=shift(three, 60), written_notice_date=done)
        assert extension_notes(r) == (False, near)
        r = r["severance_payment_condition"]
        assert (r["met"], r["met_by_filing"], r["met_by_written_notice"]) == (ok, False, ok)
    # The Commissioner's extension covers both ways, and s. 31N sets no maximum.
    extended = shift(three, 250)
    for changes, met in ((dict(filing_date=extended), True), (dict(filing_date=shift(extended, 8)), False),
                         (dict(filing_date=shift(extended, 8), written_notice_date=extended), True)):
        r = run(far, **changes, commissioner_extended_to=extended, memorandum_filed=True)["severance_payment_condition"]
        assert (r["met"], r["last_day_for_filing"], r["last_day_for_written_notice"]) == (met, extended, extended)
    refuse(far, "must be after", commissioner_extended_to=three)


def test_severance_payment_forum() -> None:
    noticed = dict(SEVERANCE, written_notice_date="2026-04-01")
    assert run(noticed)["forum"] == "mecab"
    r = run(noticed, claimant_amounts_cents=[1_500_001])
    assert r["forum"] == "labour_tribunal" and r["severance_payment_condition"]["met"] is True
    assert run(SEVERANCE)["severance_payment_condition"]["met"] is False
    assert "severance_payment_condition" not in run(WAGES)
    refuse(noticed, "cannot arise before", right_of_action_from="2026-03-30")
    assert run(noticed, right_of_action_from="2026-03-31")["forum"] == "mecab"


@pytest.mark.parametrize(("relevant", "three", "longest", "nine"), PERIODS)
def test_part_via_time_limits(relevant, three, longest, nine) -> None:
    base = dict(VIA, relevant_date=relevant)
    for late in (-1, 0, 1, 7, 8, 9, 40):
        filing = shift(nine, late)
        jurisdiction = within(relevant, filing, 9, first_day_counts=False)
        for notice, notice_ok in ((None, False), (three, True), (shift(three, 1), False), (shift(three, 8), False)):
            extra = {"written_notice_date": notice} if notice else {}
            for memorandum in (False, True):
                r = execute_tool(TOOL, {**base, **extra, "filing_date": filing, "memorandum_filed": memorandum})
                got = r["remedies_condition"]
                assert r["forum"] == ("labour_tribunal" if jurisdiction or memorandum else "none")
                assert r["jurisdiction"]["in_time"] is jurisdiction
                assert r["jurisdiction"].get("possible_with") == (None if jurisdiction or memorandum else ["memorandum_filed"])
                assert (got["last_day_for_written_notice"], got["last_day_for_filing"]) == (three, nine)
                assert (got["met_by_written_notice"], got["met_by_filing"]) == (notice_ok, late <= 0)
                assert got["met"] is (notice_ok or late <= 0)
                near_filing = (not notice_ok and 0 < late <= 7) \
                    or (not memorandum and not jurisdiction and late <= 8 and within(relevant, shift(filing, -7), 9, False))
                near_notice = late > 0 and notice == shift(three, 1)
                assert extension_notes(r) == (near_filing, near_notice), (filing, notice, memorandum)
                assert r["verification_tier"] == (TIER1 if near_filing or near_notice else TIER3), (filing, notice, memorandum)
                assert (len(r["lean_theorems"]) > 0) is (r["verification_tier"] == TIER3), (filing, notice, memorandum)
    # An extension covers only the notice, by up to 6 more months. The Chinese text limits the extension itself (延展期間).
    late_filing = dict(base, filing_date=shift(nine, 40), written_notice_date=longest, memorandum_filed=True)
    r = run(late_filing, commissioner_extended_to=longest)["remedies_condition"]
    assert (r["met"], r["last_day_for_written_notice"], r["last_day_for_filing"]) == (True, longest, nine)
    assert run(late_filing)["remedies_condition"]["met"] is False
    assert run(late_filing, TIER1, commissioner_extended_to=shift(longest, -1))["remedies_condition"]["met"] is False
    assert run(late_filing, commissioner_extended_to=shift(three, 1))["remedies_condition"]["met"] is False
    refuse(late_filing, f"by up to 6 more .*{longest}", commissioner_extended_to=shift(longest, 1))
    refuse(late_filing, "must be after", commissioner_extended_to=three)


def test_the_two_nine_month_limits_differ_by_a_day() -> None:
    r = run(VIA, TIER1, filing_date="2026-10-15")
    assert (r["forum"], r["jurisdiction"]["last_filing_day"], r["remedies_condition"]["last_day_for_filing"]) \
        == ("labour_tribunal", "2026-10-15", "2026-10-14")
    assert r["remedies_condition"]["met"] is False
    assert run(VIA, filing_date="2026-10-15", written_notice_date="2026-02-01")["remedies_condition"]["met"] is True


def test_an_extension_beyond_six_months_in_all() -> None:
    r = run(VIA, relevant_date="2026-01-01", filing_date="2026-10-01", written_notice_date="2026-06-15",
            commissioner_extended_to="2026-07-01")
    assert (r["forum"], r["remedies_condition"]["met_by_written_notice"], r["remedies_condition"]["met"]) \
        == ("labour_tribunal", True, True)


def test_wages_and_severance_pay_are_added_up() -> None:
    # HK$9,000 of wages and HK$12,000 of severance pay from one employer are over HK$15,000 together.
    apart = [run(WAGES, claimant_amounts_cents=[900_000]), run(SEVERANCE, claimant_amounts_cents=[1_200_000])]
    assert [r["forum"] for r in apart] == ["mecab", "mecab"]
    for base in (WAGES, SEVERANCE):
        assert run(base, claimant_amounts_cents=[2_100_000])["forum"] == "labour_tribunal"
    schema = TOOLS[0]["inputSchema"]["properties"]
    assert "contract_or_ordinance and severance_payment together" in schema["claimant_amounts_cents"]["description"]
    assert "enter the total" in schema["claim_type"]["description"] and "discrimination" in TOOLS[0]["description"]
    assert "add up to more than" in apart[0]["scope_note"]


def test_part_via_ignores_the_amount() -> None:
    for amounts in ([1], [1_500_000], [1_500_001], [10**12], [1] * 11):
        r = run(VIA, claimant_amounts_cents=amounts)
        assert r["forum"] == "labour_tribunal" and "mecab" not in r


def test_notice_before_the_relevant_date() -> None:
    late = dict(VIA, filing_date="2026-10-15")
    assert "too early" in run(late, TIER1, written_notice_date="2026-01-14")["verification_scope_note"]
    run(late, written_notice_date="2026-01-15")
    run(VIA, written_notice_date="2026-01-14")  # Filed in time, so the notice does not matter.


# --- Courts and insolvency -------------------------------------------------------------------------


def test_courts() -> None:
    for amount, forum in ((1, "small_claims_tribunal"), (7_500_000, "small_claims_tribunal"), (7_500_001, "district_court"),
                          (300_000_000, "district_court"), (300_000_001, "court_of_first_instance")):
        r = run(TORT, claimant_amounts_cents=[amount])
        assert r["forum"] == forum and "Sch. para. 3" in r["excluded_from"] and "3 years" in r["time_note"]
        # Cap. 338 Sch. para. 1(a)(i): the Small Claims Tribunal cannot hear defamation.
        assert ("defamation_note" in r) is (forum == "small_claims_tribunal")
    assert "District Court (Cap. 336 s. 32)" in run(TORT)["defamation_note"]
    refuse(TORT, "one claimant at a time", claimant_amounts_cents=[1, 1])
    r = run(INJURY)
    assert (r["forum"], r["section"]) == ("district_court", "Cap. 282 s. 18A")


def test_submitted_to_proof() -> None:
    # A limit that was just missed does not matter here.
    just_late = dict(WAGES, right_of_action_from="2025-06-10", filing_date="2026-06-11")
    assert extension_notes(run(just_late, TIER1)) == (False, True)
    assert run(just_late, submitted_to_proof=True)["forum"] == "insolvency_proof"
    for base in (WAGES, dict(WAGES, right_of_action_from="2025-01-01"), SEVERANCE, VIA, dict(VIA, filing_date="2026-12-01")):
        r = run(base, submitted_to_proof=True)
        assert r["forum"] == "insolvency_proof" and "hk_pwif_insolvency_eval" in r["insolvency_note"]
        assert not {"mecab", "filing_fee_cents", "jurisdiction"} & r.keys()
        assert execute_tool(TOOL, {**base, "submitted_to_proof": False}) == execute_tool(TOOL, base)


# --- Random claims against a separate calculation --------------------------------------------------


def test_random_money_claims() -> None:
    rng, seen = random.Random(175), Counter()
    for _ in range(4000):
        filing = date(2021, 9, 17) + timedelta(days=rng.randint(0, 2500))
        first = filing - timedelta(days=rng.choice((rng.randint(0, 800), rng.randint(0, 3000), rng.randint(355, 375))))
        last = first + timedelta(days=rng.choice((0, rng.randint(0, (filing - first).days))))
        count = rng.choice((1, 1, 2, 9, 10, 11))
        # Schedule paragraph (b) or (c). None of these claims is old enough for (a).
        limit = 800_000 if last < date(2021, 9, 17) else 1_500_000
        amounts = [rng.choice((limit, limit + 1, rng.randint(1, 3_000_000))) for _ in range(count)]
        memorandum, over = rng.random() < 0.3, [a - limit for a in amounts if a > limit]
        abandon = bool(over) and rng.random() < 0.3
        case = dict(claim_type="contract_or_ordinance", filing_date=str(filing), claimant_amounts_cents=amounts,
                    right_of_action_from=str(first), right_of_action_to=str(last), memorandum_filed=memorandum, abandon_excess=abandon)
        r = execute_tool(TOOL, case)
        parts = [within(str(d), str(filing), 12, False) for d in (first, last)]
        six_years = [within(str(d), str(filing), 72, False) for d in (first, last)]
        board = count <= 10 and (all(parts) or memorandum) and (not over or abandon)
        names = {(True, True): "in_time", (False, True): "partly_in_time", (False, False): "out_of_time"}
        assert r["forum"] == ("mecab" if board else "labour_tribunal"), (case, r)
        assert r["mecab"]["time_status"] == names[tuple(parts)] and r["limitation"]["time_status"] == names[tuple(six_years)]
        if board:
            assert r["mecab"].get("abandoned_cents", 0) == sum(over)
            total = sum(amounts) - sum(over)
            assert r["filing_fee_cents"] == (2000 if total <= 200_000 else 3000 if total <= 500_000 else 5000)
        else:
            total = sum(amounts)
            assert r["filing_fee_cents"] == 2000 + 1000 * ((total > 200_000) + (total > 500_000) + (total > 1_000_000))
        near_12, near_72 = (any(not ok and within(str(d), str(filing - timedelta(days=7)), months, False)
                                for d, ok in zip((first, last), oks, strict=True)) for oks, months in ((parts, 12), (six_years, 72)))
        near_12 = near_12 and not memorandum
        assert extension_notes(r) == (near_72 and not board, near_12 or near_72 and board), (case, r)
        near = near_12 or near_72
        # Some claimant or some part of the claim could go to the Board alone. That cannot be so if everything is late.
        unclear = not all(six_years) if board else count <= 10 and len(over) < count and (memorandum or any(parts))
        assert r["verification_tier"] == (TIER1 if near or unclear else TIER3), (case, r)
        assert (len(r["lean_theorems"]) > 0) is (r["verification_tier"] == TIER3), (case, r)
        seen[r["forum"], r["verification_tier"], r["mecab"]["time_status"]] += 1
    # Forum, tier and time status in every combination but one: a claim within 12 months is also within 6 years.
    assert len(seen) == 11 and ("mecab", TIER1, "in_time") not in seen, seen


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
    assert '"default"' not in json.dumps(schema) and schema["additionalProperties"] is False
    assert schema["properties"]["claimant_amounts_cents"]["maxItems"] == 200
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in ALL:
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in ALL:
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "claim_type": "other"})
        for bad in ("2021-09-16", "2026-02-30", "2026-6-01", " 2026-06-01", 20260601):
            reject({**base, "filing_date": bad})
    everything = {**SEVERANCE, "right_of_action_to": "2026-07-01", "abandon_excess": False, "memorandum_filed": False,
                  "submitted_to_proof": False, "written_notice_date": "2026-04-01", "commissioner_extended_to": "2026-08-01"}
    assert client.post(f"/v1/eval/{TOOL}", json=everything).status_code == 200
    for base, allowed in ((WAGES, {"right_of_action_to", "abandon_excess", "memorandum_filed", "submitted_to_proof"}),
                          (VIA, {"claimant_amounts_cents", "memorandum_filed", "submitted_to_proof", "written_notice_date",
                                 "commissioner_extended_to"}), (TORT, set()), (INJURY, set())):
        for key in everything.keys() - base.keys() - allowed:
            reject({**base, key: everything[key]})
    for key in ("right_of_action_from", "right_of_action_to", "relevant_date", "written_notice_date", "commissioner_extended_to"):
        for bad in (None, "2026-02-30", "2026-6-01", 20260601, True):
            reject({**everything, key: bad})
        if key != "commissioner_extended_to":
            reject({**everything, key: "2026-12-02"})  # After the filing date.
    reject({**everything, "right_of_action_to": "2026-05-31"})
    for key in ("abandon_excess", "memorandum_filed", "submitted_to_proof"):
        for bad in (None, 0, 1, "true"):
            reject({**everything, key: bad})
    for bad in ([], [0], [-1], [1.0], ["1"], [True], [None], [10**12 + 1], [1] * 201, 5, "5", {}):
        reject({**WAGES, "claimant_amounts_cents": bad})
    assert client.post(f"/v1/eval/{TOOL}", json={**WAGES, "claimant_amounts_cents": [1] * 200}).status_code == 200
    for base in (WAGES, TORT, INJURY):
        dates = {"right_of_action_from": "2021-09-17"} if base is WAGES else {}
        assert client.post(f"/v1/eval/{TOOL}", json={**base, **dates, "filing_date": "2021-09-17"}).status_code == 200
