"""Python-vs-Lean 4.36.0 differential parity for both modes of `hk_ia_levy_card_cap_eval` (#257).

Compares the whole receipt with `hk-rules ia-levy ...` or `hk-rules card-loss ...`, except the fields only the Python
tool layer adds. The main results are also worked out separately from the sources: `_levy_under_cap41j` uses exact
fractions and rounds the capped amount once, and `_loss_under_the_code` asks what each section allows, without the
tool's order of rules.
"""

from __future__ import annotations

import datetime as dt
from fractions import Fraction
from itertools import product
import json
from math import ceil, floor
import os
from pathlib import Path
import random
import subprocess
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool
from hk_rules_mcp.rules.cap41_ia_levy_cobp import (
    BUSINESSES,
    CARD_LEAN_THEOREMS,
    CARD_TYPES,
    EVENTS,
    LEVY_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_ia_levy_card_cap_eval"
PYTHON_ONLY_KEYS = {"fact_provenance", "lean_theorem_kinds"}
DAY = dt.timedelta(days=1)

# CLI argument order. None means that the field is not supplied.
LEVY: dict[str, Any] = {
    "policy_year_start": "2021-04-01",
    "business": "long_term",
    "general_class": None,
    "reinsurance": None,
    "captive_insurer": None,
    "scheduled": True,
    "interval_months": 12,
    "partial_month": None,
    "payments_cents": [30_000_000],
    "extra_payments_cents": None,
    "unremitted_levy_cents": None,
}
UNSCHEDULED = {"scheduled": False, "interval_months": None}
CARD: dict[str, Any] = {
    "loss_date": "2024-01-10",
    "private_individual": True,
    "card_type": "credit",
    "event": "unauthorized_transaction",
    "loss_cents": 85_000,
    "fraudulent": False,
    "gross_negligence": False,
    "prompt_notice": True,
    "never_received": None,
    "after_adequate_notice": None,
    "counterfeit": None,
    "fault_obvious_or_warned": None,
    "issuer_limit_cents": None,
    "statement_date": None,
    "notice_received_date": None,
}
# Flags that count as false if omitted. Leaving out fault_obvious_or_warned is not the same as false.
OPTIONAL_FLAGS = {
    "reinsurance", "captive_insurer", "partial_month", "never_received", "after_adequate_notice", "counterfeit",
}  # fmt: skip


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}")
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _run_lean(binary: Path, command: str, args: list[str]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run([str(binary), command, *args], check=False, text=True, capture_output=True, timeout=10)
    return proc.returncode, json.loads(proc.stdout)


def _cli_args(case: dict[str, Any]) -> list[str]:
    def text(key: str, value: Any) -> str:
        if value is None:
            return "0" if key in OPTIONAL_FLAGS else "none"
        if isinstance(value, bool):
            return str(int(value))
        return ",".join(map(str, value)) if isinstance(value, list) else str(value)

    return [text(key, value) for key, value in case.items()]


# Schedule to Cap. 41J: first day of the period, rate, and maximum in dollars for general and long term business.
SCHEDULE = (
    ("2018-01-01", Fraction(4, 10_000), 2_000, 40),
    ("2019-04-01", Fraction(6, 10_000), 3_000, 60),
    ("2020-04-01", Fraction(85, 100_000), 4_250, 85),
    ("2021-04-01", Fraction(1, 1_000), 5_000, 100),
)


def _nearest_cent(amount: Fraction) -> int:
    return floor(amount + Fraction(1, 2))


def _levy_under_cap41j(c: dict[str, Any]) -> dict[str, Any]:
    periods = [row for row in SCHEDULE if row[0] <= c["policy_year_start"]]
    transport = c["business"] == "general" and c["general_class"] in (5, 6, 7, 11, 12)  # Outside s. 2.
    paid = sum(1 for key in ("payments_cents", "extra_payments_cents") for _ in c[key] or [])
    reasons = {"outside_schedule": not periods, "outside_specified_general_business": transport,
               "reinsurance": bool(c["reinsurance"]), "captive_insurer": bool(c["captive_insurer"])}  # s. 4
    if any(reasons.values()):
        return {"levy_cents": 0, "effective_cap_cents": 0, "cap_category": None, "payment_count": paid,
                "exclusions": [reason for reason, applies in reasons.items() if applies]}
    _, rate, general, long_term = periods[-1]
    maximum = Fraction(100 * (long_term if c["business"] == "long_term" else general))
    levies = [_nearest_cent(p * rate) for p in c["payments_cents"] + (c["extra_payments_cents"] or [])]  # ss. 5 and 7
    if not c["scheduled"]:
        levy = sum(min(x, maximum) for x in levies)  # s. 6(4)
    else:
        interval = c["interval_months"] + (Fraction(1, 3) if c["partial_month"] else 0)
        if interval > 12:
            maximum *= Fraction(ceil(interval), 12)  # s. 6(3) and (6)
        levy = _nearest_cent(min(Fraction(sum(levies)), maximum))
    expected = {
        "levy_cents": levy,
        "effective_cap_cents": _nearest_cent(maximum),
        "cap_category": "long_term" if c["business"] == "long_term" else "general",
        "exclusions": [],
        "payment_count": paid,
    }
    return expected


def _loss_under_the_code(c: dict[str, Any]) -> dict[str, Any]:
    loss = c["loss_cents"]
    fault = c["event"] == "system_fault"
    visible = bool(c["fault_obvious_or_warned"])
    arrived_and_genuine = not c["never_received"] and not c["counterfeit"]
    dates = {k: dt.date.fromisoformat(c[k]) for k in ("statement_date", "notice_received_date") if c[k]}
    in_time = None
    if len(dates) == 2:
        in_time = (dates["notice_received_date"] - dates["statement_date"]).days <= 60  # s. 37.1
    # Each of these lets the issuer claim up to the whole loss, without saying that it can (ss. 37.1, 39.1(c), 39.4).
    may_be_liable = (
        c["gross_negligence"]
        or (not c["prompt_notice"] and not fault and arrived_and_genuine)
        or in_time is False
        or (fault and visible)
    )
    issuer_bears = c["after_adequate_notice"] or not arrived_and_genuine or (fault and not visible)  # s. 39.1
    expected: dict[str, Any] = {"holder_liability_cents": None, "max_liability_cents": None}
    if c["fraudulent"]:
        expected |= {"result": "full_loss", "holder_liability_cents": loss}
    elif may_be_liable:
        expected |= {"result": "undetermined", "max_liability_cents": loss}
    elif issuer_bears:
        expected |= {"result": "issuer_bears_loss", "holder_liability_cents": 0}
    elif c["event"] == "cash_advance":
        expected |= {"result": "cap_not_applicable"}
    else:
        own_limit = 50_000 if c["issuer_limit_cents"] is None else c["issuer_limit_cents"]
        expected |= {"result": "capped", "max_liability_cents": min(loss, own_limit, 50_000)}  # s. 39.3
    dispute = {
        "report_by": (dates["statement_date"] + 60 * DAY).isoformat() if "statement_date" in dates else None,
        "investigation_target": (
            (dates["notice_received_date"] + 90 * DAY).isoformat() if "notice_received_date" in dates else None
        ),
        "within_statement_window": in_time,
    }
    return expected | {"dispute": dispute}


def _assert_parity(binary: Path, base: dict[str, Any], **changes: Any) -> dict[str, Any]:
    case = {**base, **changes}
    assert case.keys() == base.keys(), f"unknown field in {changes}"
    mode, command = ("levy", "ia-levy") if "business" in base else ("card", "card-loss")
    code, lean = _run_lean(binary, command, _cli_args(case))
    try:
        py = execute_tool(TOOL, {"mode": mode} | {k: v for k, v in case.items() if v is not None})
    except ValueError as exc:
        assert (code, lean) == (1, {"ok": False, "error": str(exc)}), case
        return lean
    assert code == 0, (case, lean)
    # As JSON text, because 0 == False in Python.
    shared = {k: v for k, v in py.items() if k not in PYTHON_ONLY_KEYS}
    assert json.dumps(lean, sort_keys=True) == json.dumps(shared, sort_keys=True), case
    if mode == "levy":
        expected = _levy_under_cap41j(case)
        assert {k: py[k] for k in expected} == expected, case
    else:
        expected = _loss_under_the_code(case)
        dispute = expected.pop("dispute")
        assert {k: py.get(k) for k in expected} == expected, case
        assert {k: py["dispute"].get(k) for k in dispute} == dispute, case
    return py


def test_levy_and_card_tier3_metadata() -> None:
    for base, theorems in ((LEVY, LEVY_LEAN_THEOREMS), (CARD, CARD_LEAN_THEOREMS)):
        mode = "levy" if base is LEVY else "card"
        res = execute_tool(TOOL, {"mode": mode} | {k: v for k, v in base.items() if v is not None})
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == list(theorems)
        assert all(LEAN_THEOREM_KINDS[name] == GENERAL_PROPERTY for name in theorems)


def test_levy_and_card_parity_vectors(lean_bin: Path) -> None:
    checked = {"levy": 0, "card": 0}
    for folder in ("suites", "statute_oracle"):
        doc = json.loads((REPO_ROOT / "vectors" / folder / "cap41_ia_levy_cobp.json").read_text(encoding="utf-8"))
        for vector in doc.get("vectors") or doc["examples"]:
            args = dict(vector["input"])
            mode = args.pop("mode")
            empty = dict.fromkeys(LEVY if mode == "levy" else CARD)
            assert _assert_parity(lean_bin, empty, **args)["ok"] is True
            checked[mode] += 1
    assert checked["levy"] >= 22 and checked["card"] >= 10


def test_levy_parity_policy_years_and_intervals(lean_bin: Path) -> None:
    starts = (
        "2017-12-31", "2018-01-01", "2019-03-31", "2019-04-01", "2020-03-31", "2020-04-01", "2021-03-31", "2021-04-01",
        "2100-12-31",
    )  # fmt: skip
    schedules = [UNSCHEDULED] + [
        {"interval_months": whole, "partial_month": part}
        for whole, part in ((0, True), (1, None), (11, True), (12, False), (12, True), (13, None), (18, None), (10**9, True))
    ]
    for start, business, schedule in product(starts, BUSINESSES, schedules):
        number = 9 if business == "general" else None
        for premium in (10**9, 10**4):  # Above every maximum, and far below.
            res = _assert_parity(
                lean_bin, LEVY, policy_year_start=start, business=business, general_class=number,
                payments_cents=[premium], **schedule,
            )  # fmt: skip
            assert (res["levy_cents"] > 0) is (start >= "2018-01-01")


def test_levy_parity_business_and_exemptions(lean_bin: Path) -> None:
    for number, reinsurance, captive in product(range(1, 18), (None, True), (False, True)):
        res = _assert_parity(
            lean_bin, LEVY, business="general", general_class=number, reinsurance=reinsurance, captive_insurer=captive
        )
        assert (res["exclusions"] == []) is (number not in (5, 6, 7, 11, 12) and not reinsurance and not captive)


def test_levy_parity_rounding_and_maximum_edges(lean_bin: Path) -> None:
    # Half a cent arises at 1,250, 2,500 / 3, 10,000 / 17 and 500 cents of premium in the four periods.
    for start, amounts in (
        ("2018-01-01", (1_249, 1_250, 1_251, 3_750, 9_998_749, 9_998_750, 10_000_000)),
        ("2019-04-01", (833, 834, 2_499, 2_500, 2_501, 9_999_166, 9_999_167)),
        ("2020-04-01", (588, 589, 9_999, 10_000, 10_001, 9_999_411, 9_999_412)),
        ("2021-04-01", (0, 499, 500, 501, 9_999_499, 9_999_500, 10**15)),
    ):
        for amount in amounts:
            for schedule in (UNSCHEDULED, {"interval_months": 1}, {"interval_months": 12, "extra_payments_cents": [amount]}):
                payments = [amount] if schedule.get("interval_months") == 12 else [amount, amount, 0]
                _assert_parity(lean_bin, LEVY, policy_year_start=start, payments_cents=payments, **schedule)
    # A maximum that is not a whole number of cents: HK$40 x 13 / 12 is 4,333.33 cents and x 14 / 12 is 4,666.67.
    for months, cap in ((13, 4_333), (14, 4_667)):
        for amount in ((cap - 1) * 2_500, cap * 2_500, (cap + 1) * 2_500):
            res = _assert_parity(
                lean_bin, LEVY, policy_year_start="2018-01-01", interval_months=months, payments_cents=[amount]
            )
            assert res["effective_cap_cents"] == cap and res["levy_cents"] == min(amount // 2_500, cap)


def test_levy_parity_many_payments_and_penalty(lean_bin: Path) -> None:
    most = [10_000_000 + i for i in range(512)]
    for schedule in (UNSCHEDULED, {"interval_months": 1, "extra_payments_cents": most}):
        assert _assert_parity(lean_bin, LEVY, payments_cents=most, **schedule)["ok"] is True
        assert _assert_parity(lean_bin, LEVY, payments_cents=[*most, 1], **schedule)["ok"] is False
    assert _assert_parity(lean_bin, LEVY, extra_payments_cents=[*most, 1])["ok"] is False
    for months in (6, 12, 18):
        res = _assert_parity(lean_bin, LEVY, interval_months=months, extra_payments_cents=[10_000_000, 1])
        assert res["payment_count"] == 3
    for amount in (1, 49_999, 50_000, 50_001, 10**14):
        res = _assert_parity(lean_bin, LEVY, unremitted_levy_cents=amount)
        assert res["penalty_limits_for_information_only"]["nonremittance_max_cents"] == max(1_000_000, 20 * amount)


# Day 60 after the statement of 31 January 2024 is 31 March.
WINDOWS = ({}, {"statement_date": "2024-01-31", "notice_received_date": "2024-03-31"},
           {"statement_date": "2024-01-31", "notice_received_date": "2024-04-01"})  # fmt: skip


def test_card_parity_every_combination_of_facts(lean_bin: Path) -> None:
    results: dict[str, int] = {}
    conduct = ("fraudulent", "gross_negligence", "prompt_notice")
    misuse = ("never_received", "after_adequate_notice", "counterfeit")
    cases = [
        dict(zip(("event", *conduct, *misuse), values, strict=True))
        for values in product(EVENTS[:2], *[(False, True)] * 6)
    ] + [
        dict(zip(("event", *conduct, "fault_obvious_or_warned"), values, strict=True))
        for values in product(EVENTS[2:], *[(False, True)] * 4)
    ]
    for case, window in product(cases, WINDOWS):
        res = _assert_parity(lean_bin, CARD, **case, **window)
        results[res["result"]] = results.get(res["result"], 0) + 1
    assert sum(results.values()) == 3 * (128 + 16) and len(results) == 5 and min(results.values()) >= 2, results


def test_card_parity_limits_for_every_card(lean_bin: Path) -> None:
    for kind, limit, loss in product(
        CARD_TYPES, (None, 0, 20_000, 50_000, 50_001, 10**15), (0, 1, 49_999, 50_000, 50_001, 10**15)
    ):
        res = _assert_parity(lean_bin, CARD, card_type=kind, issuer_limit_cents=limit, loss_cents=loss)
        assert res["result"] == "capped" and res["issuer_limit_supplied"] is (limit is not None)


def test_card_parity_conduct_with_no_loss(lean_bin: Path) -> None:
    for loss in (0, 1):
        res = _assert_parity(lean_bin, CARD, loss_cents=loss, fraudulent=True)
        assert (res["result"], res["holder_liability_cents"]) == ("full_loss", loss)
        for conduct in ({"gross_negligence": True}, {"prompt_notice": False}):
            res = _assert_parity(lean_bin, CARD, loss_cents=loss, **conduct)
            assert (res["result"], res["max_liability_cents"]) == ("undetermined", loss)


def test_card_parity_dates(lean_bin: Path) -> None:
    for statement in ("2023-12-07", "2023-12-31", "2024-02-29", "2025-02-28", "2026-11-02", "2096-12-31", "2100-10-01"):
        day = dt.date.fromisoformat(statement)
        for offset in (0, 1, 59, 60, 61, 90):
            res = _assert_parity(
                lean_bin, CARD, loss_date=statement, statement_date=statement,
                notice_received_date=(day + offset * DAY).isoformat(),
            )  # fmt: skip
            assert res["dispute"]["within_statement_window"] is (offset <= 60)
    # The dispute can be reported before the statement that shows the transaction, but not before the transaction.
    dated = {"loss_date": "2025-01-01", "statement_date": "2025-01-31"}
    for notice in ("2025-01-01", "2025-01-02", "2025-01-30"):
        res = _assert_parity(lean_bin, CARD, **dated, notice_received_date=notice)
        assert res["dispute"]["within_statement_window"] is True and res["result"] == "capped"
    assert _assert_parity(lean_bin, CARD, **dated, notice_received_date="2024-12-31")["ok"] is False
    for day, noted in (("2024-12-06", True), ("2024-12-07", False)):
        assert ("transition_note" in _assert_parity(lean_bin, CARD, loss_date=day)) is noted
    assert _assert_parity(lean_bin, CARD, card_type="debit", notice_received_date="2100-12-31")["ok"] is True


@pytest.mark.parametrize(
    ("base", "case"),
    [
        (LEVY, {"business": "general"}),
        (LEVY, {"business": "general", "general_class": 0}),
        (LEVY, {"business": "general", "general_class": 18}),
        (LEVY, {"general_class": 1}),
        # A field that is supplied counts even if its value is 0.
        (LEVY, {"general_class": 0}),
        (LEVY, {**UNSCHEDULED, "interval_months": 0}),
        (LEVY, {**UNSCHEDULED, "extra_payments_cents": [0]}),
        (LEVY, {"business": "class_I_and_2", "general_class": 2}),
        (LEVY, {"payments_cents": [10**15 + 1]}),
        (LEVY, {"scheduled": False}),
        (LEVY, {**UNSCHEDULED, "partial_month": True}),
        (LEVY, {**UNSCHEDULED, "extra_payments_cents": [1]}),
        (LEVY, {"interval_months": None}),
        (LEVY, {"interval_months": 0}),
        (LEVY, {"interval_months": 10**9 + 1}),
        (LEVY, {"payments_cents": [1, 1]}),
        (LEVY, {"interval_months": 18, "payments_cents": [1, 1]}),
        (LEVY, {"extra_payments_cents": [1, 10**15 + 1]}),
        (LEVY, {"unremitted_levy_cents": 0}),
        (LEVY, {"unremitted_levy_cents": 10**14 + 1}),
        # The first failed check is the one reported.
        (LEVY, {"general_class": 1, "payments_cents": [10**15 + 1], "interval_months": 0}),
        (LEVY, {"payments_cents": [10**15 + 1, 1], "interval_months": 10**9 + 1, "unremitted_levy_cents": 0}),
        (LEVY, {"interval_months": 0, "extra_payments_cents": [10**15 + 1], "unremitted_levy_cents": 0}),
        (CARD, {"loss_date": "2023-12-06"}),
        (CARD, {"private_individual": False}),
        (CARD, {"loss_cents": 10**15 + 1}),
        (CARD, {"event": "system_fault"}),
        (CARD, {"fault_obvious_or_warned": False}),
        (CARD, {"event": "cash_advance", "fault_obvious_or_warned": True}),
        (CARD, {"event": "system_fault", "fault_obvious_or_warned": False, "never_received": True}),
        (CARD, {"event": "system_fault", "fault_obvious_or_warned": True, "after_adequate_notice": True}),
        (CARD, {"event": "system_fault", "fault_obvious_or_warned": False, "counterfeit": True}),
        (CARD, {"issuer_limit_cents": 10**15 + 1}),
        (CARD, {"card_type": "debit", "statement_date": "2024-01-31"}),
        (CARD, {"statement_date": "2024-01-09"}),
        (CARD, {"notice_received_date": "2024-01-09"}),
        (CARD, {"loss_date": "2023-12-06", "private_individual": False, "loss_cents": 10**15 + 1}),
        (CARD, {"private_individual": False, "event": "system_fault"}),
        (CARD, {"event": "system_fault", "counterfeit": True, "issuer_limit_cents": 10**15 + 1}),
        (CARD, {"issuer_limit_cents": 10**15 + 1, "card_type": "atm", "statement_date": "2024-01-09"}),
        (CARD, {"statement_date": "2024-01-09", "notice_received_date": "2024-01-08"}),
    ],
)
def test_levy_and_card_both_sides_reject_with_the_same_message(
    lean_bin: Path, base: dict[str, Any], case: dict[str, Any]
) -> None:
    assert _assert_parity(lean_bin, base, **case)["ok"] is False


def test_levy_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(257)
    kinds: dict[str, int] = {}

    def premium() -> int:
        return rng.choice((rng.randint(0, 2_000), rng.randint(0, 10**8), rng.randint(0, 10**10)))

    for _ in range(500):
        business = rng.choice(BUSINESSES)
        scheduled = rng.random() < 0.7
        whole = rng.choice((0, 1, 3, 6, 11, 12, 12, 13, 18, 24, 36, 120)) if scheduled else None
        case = {
            "policy_year_start": (dt.date(2017, 10, 1) + rng.randint(0, 1_600) * DAY).isoformat(),
            "business": business,
            "general_class": rng.randint(1, 17) if business == "general" else None,
            "reinsurance": rng.choice((None, None, None, None, False, True)),
            "captive_insurer": rng.choice((None, None, None, None, False, True)),
            "scheduled": scheduled,
            "interval_months": whole,
            "partial_month": rng.random() < 0.3 if scheduled else rng.choice((None, False)),
            "payments_cents": [premium() for _ in range(1 if scheduled and whole >= 12 else rng.randint(1, 13))],
            "extra_payments_cents": [premium() for _ in range(rng.randint(1, 3))] if scheduled and rng.random() < 0.4 else None,
            "unremitted_levy_cents": rng.choice((None, rng.randint(1, 10**6))),
        }
        res = _assert_parity(lean_bin, LEVY, **case)
        if not res["ok"]:
            kind = "rejected"
        elif res["exclusions"]:
            kind = "not payable"
        else:
            at_maximum = res["cap_scope"] != "per_payment" and res["levy_cents"] == res["effective_cap_cents"]
            kind = "at the maximum" if at_maximum else res["cap_scope"]
        kinds[kind] = kinds.get(kind, 0) + 1
    assert kinds.keys() == {
        "rejected", "not payable", "at the maximum", "per_payment", "policy_year", "insurance_period",
    }, kinds  # fmt: skip
    assert min(kinds.values()) >= 5, kinds


def test_card_parity_random_cases(lean_bin: Path) -> None:
    rng = random.Random(41)
    results: dict[str, int] = {}
    for _ in range(400):
        lost = dt.date(2023, 11, 25) + rng.randint(0, 900) * DAY
        stated = lost + rng.randint(-1, 45) * DAY
        event = rng.choice((*EVENTS, EVENTS[0]))
        misuse = event != "system_fault" or rng.random() < 0.1
        kind = rng.choice((*CARD_TYPES, "credit", "credit"))
        case = {
            "loss_date": lost.isoformat(),
            "card_type": kind,
            "event": event,
            "loss_cents": rng.choice((rng.randint(0, 60_000), rng.randint(0, 10**9))),
            "fraudulent": rng.random() < 0.1,
            "gross_negligence": rng.random() < 0.15,
            "prompt_notice": rng.random() < 0.8,
            "never_received": misuse and rng.random() < 0.15,
            "after_adequate_notice": misuse and rng.random() < 0.2,
            "counterfeit": misuse and rng.random() < 0.15,
            "fault_obvious_or_warned": rng.random() < 0.4 if event == "system_fault" else None,
            "issuer_limit_cents": rng.choice((None, rng.randint(0, 60_000))),
            "statement_date": stated.isoformat() if kind == "credit" and rng.random() < 0.7 else None,
            "notice_received_date": rng.choice((None, (stated + rng.choice((0, 30, 60, 61, 100)) * DAY).isoformat())),
        }
        res = _assert_parity(lean_bin, CARD, **case)
        key = res.get("result", "rejected")
        results[key] = results.get(key, 0) + 1
    assert len(results) == 6 and min(results.values()) >= 5, results


@pytest.mark.parametrize(
    ("base", "field", "value"),
    [
        (LEVY, "policy_year_start", "2021-02-29"),
        (LEVY, "policy_year_start", "2021-4-01"),
        (LEVY, "business", "life"),
        (LEVY, "business", " long_term"),
        (LEVY, "business", "long_term "),
        (LEVY, "general_class", "-1"),
        (LEVY, "reinsurance", "true"),
        (LEVY, "scheduled", "none"),
        (LEVY, "interval_months", "1.5"),
        (LEVY, "partial_month", ""),
        (LEVY, "payments_cents", ""),
        (LEVY, "payments_cents", "none"),
        (LEVY, "payments_cents", "1,,2"),
        (LEVY, "payments_cents", "1,-2"),
        (LEVY, "payments_cents", "1_000"),
        (LEVY, "payments_cents", "1e3"),
        (LEVY, "extra_payments_cents", "1, 2"),
        (LEVY, "unremitted_levy_cents", "+5"),
        (CARD, "loss_date", "2024-13-01"),
        (CARD, "private_individual", "yes"),
        (CARD, "card_type", "CREDIT"),
        (CARD, "card_type", " credit"),
        (CARD, "event", "theft"),
        (CARD, "event", "cash_advance\n"),
        (CARD, "loss_cents", "-1"),
        (CARD, "loss_cents", "\u0661"),
        (CARD, "fraudulent", "2"),
        (CARD, "fault_obvious_or_warned", "false"),
        (CARD, "issuer_limit_cents", ""),
        (CARD, "statement_date", "31-01-2024"),
        (CARD, "notice_received_date", "none "),
    ],
)
def test_levy_and_card_lean_cli_rejects_malformed_input(
    lean_bin: Path, base: dict[str, Any], field: str, value: str
) -> None:
    command = "ia-levy" if base is LEVY else "card-loss"
    args = _cli_args(base)
    assert _run_lean(lean_bin, command, args)[0] == 0
    args[list(base).index(field)] = value
    code, out = _run_lean(lean_bin, command, args)
    assert code == 1 and out["ok"] is False and out["error"]


@pytest.mark.parametrize("padded", [" {}", "{} ", "\t{}\n"])
def test_levy_and_card_both_sides_reject_spaces_around_a_date(lean_bin: Path, padded: str) -> None:
    dated = {**CARD, "statement_date": "2024-01-31", "notice_received_date": "2024-02-01"}
    for base, fields in (
        (LEVY, ("policy_year_start",)),
        (dated, ("loss_date", "statement_date", "notice_received_date")),
    ):
        for field in fields:
            res = _assert_parity(lean_bin, base, **{field: padded.format(base[field])})
            assert res == {"ok": False, "error": f"{field} must use YYYY-MM-DD."}
