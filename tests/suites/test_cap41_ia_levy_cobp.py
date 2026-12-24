"""Cap. 41J ss. 2-7, Cap. 41I ss. 3-4 and December 2023 CoBP ss. 37 and 39."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap41_ia_levy_cobp import CARD_LEAN_THEOREMS, LEVY_LEAN_THEOREMS, TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_ia_levy_card_cap_eval"
NAME = "cap41_ia_levy_cobp"
LEVY = dict(mode="levy", business="long_term", policy_year_start="2021-04-01",
            scheduled=True, interval_months=12, payments_cents=[30_000_000])
GENERAL = dict(LEVY, business="general", general_class=9, payments_cents=[600_000_000])
CARD = dict(mode="card", card_type="credit", private_individual=True, loss_date="2023-12-07",
            event="unauthorized_transaction", loss_cents=85_000, fraudulent=False,
            gross_negligence=False, prompt_notice=True)
PHASES = [
    ("2018-01-01", "2019-03-31", "0.0004", 4_000, 200_000),
    ("2019-04-01", "2020-03-31", "0.0006", 6_000, 300_000),
    ("2020-04-01", "2021-03-31", "0.00085", 8_500, 425_000),
    ("2021-04-01", "2100-12-31", "0.001", 10_000, 500_000),
]


def receipt(case: dict, **changes) -> dict:
    r = execute_tool(TOOL, {**case, **changes})
    assert r["ok"] is True and r["mode"] == case["mode"]
    assert r["verification_tier"] == "tier3_lean4_proved"
    assert r["lean_theorems"] == list(LEVY_LEAN_THEOREMS if case["mode"] == "levy" else CARD_LEAN_THEOREMS)
    return r


def nearest(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_HALF_UP))


def test_pins_and_clean_room_vectors() -> None:
    pins = {}
    for mode, suffix, authority in (("levy", "", "hksar_statute"), ("card", "_card", "hk_regulator_nonstatutory")):
        name = NAME + suffix + ".json"
        data = (ROOT / "facts" / name).read_bytes()
        pin = json.loads((ROOT / "facts/pins" / name).read_text())
        assert pin["upstream_url"] == json.loads(data)["upstream_url"]
        assert pin["authority_class"] == authority
        assert pin["sha256"] == hashlib.sha256(data).hexdigest()
        assert pin["bytes"] == len(data)
        pins[mode] = pin
    vectors = json.loads((ROOT / "vectors/suites" / (NAME + ".json")).read_text())["vectors"]
    assert len(vectors) >= 3
    for vector in vectors:
        assert vector["tool"] == TOOL and vector["source_type"] == "clean_room_synthetic"
        r = receipt(vector["input"])
        assert r["fact_provenance"] == [pins[r["mode"]]]
        assert {k: r[k] for k in vector["expect"]} == vector["expect"], vector["id"]


@pytest.mark.parametrize("first,last,rate,life,general", PHASES)
def test_policy_year_boundaries_and_cap_monotonicity(first, last, rate, life, general) -> None:
    # The last phase is open-ended. Its second date is the server's input limit.
    for day in (first, last):
        for case, threshold, cap in ((LEVY, 10_000_000, life), (GENERAL, 500_000_000, general)):
            # Test one premium cent either side and levy amounts one cent either side.
            step = nearest(Decimal(1) / Decimal(rate))
            previous = 0
            for change in (-step, -1, 0, 1, step):
                premium = threshold + change
                r = receipt(case, policy_year_start=day, payments_cents=[premium])
                expected = min(nearest(Decimal(premium) * Decimal(rate)), cap)
                assert r["levy_cents"] == expected >= previous
                assert r["base_cap_cents"] == r["effective_cap_cents"] == cap
                assert r["rate_ppm"] == Decimal(rate) * 1_000_000
                previous = expected


def test_policy_year_is_supplied_and_not_derived_from_payment_date() -> None:
    early = receipt(LEVY, policy_year_start="2017-12-31")
    assert early["levy_cents"] == 0 and early["exclusions"] == ["outside_schedule"]
    # Leaflet ex. 4 row 2 compared with the possible s. 2 anniversary of a continuing contract.
    assert receipt(LEVY, interval_months=18, policy_year_start="2019-07-01")["levy_cents"] == 9_000
    assert receipt(LEVY, interval_months=18, policy_year_start="2019-01-01")["levy_cents"] == 6_000


@pytest.mark.parametrize("first,last,rate,life,general", PHASES)
def test_instalment_and_infrequent_intervals(first, last, rate, life, general) -> None:
    for case, base in ((LEVY, life), (GENERAL, general)):
        for whole, part, months in ((0, True, 12), (11, False, 12), (11, True, 12), (12, False, 12),
                                    (12, True, 13), (13, False, 13), (13, True, 14), (18, False, 18)):
            r = receipt(case, policy_year_start=first, interval_months=whole, partial_month=part,
                        payments_cents=[1_000_000_000])
            expected = nearest(Decimal(base) * months / 12)
            assert r["cap_months"] == months
            assert r["effective_cap_cents"] == r["levy_cents"] == expected
            assert r["cap_scope"] == ("insurance_period" if months > 12 else "policy_year")


def test_unscheduled_caps_are_independent_of_interval() -> None:
    for case, cap in ((LEVY, 10_000), (GENERAL, 500_000)):
        # Elapsed time between unscheduled payments never enters the s. 6(4) calculation.
        args = {k: v for k, v in case.items() if k != "interval_months"}
        r = receipt(args, scheduled=False, payments_cents=[1_000_000_000] * 2)
        assert r["cap_scope"] == "per_payment" and r["effective_cap_cents"] == cap
        assert r["levy_cents"] == 2 * cap


@pytest.mark.parametrize("months,regular,extras,expected", [
    (1, [6_000_000, 6_000_000], [], 10_000),
    (1, [3_000_000, 5_000_000], [3_000_000], 10_000),
    (12, [9_000_000], [10_000, 500_000], 9_510),
    (12, [9_000_000], [2_000_000], 10_000),
    (18, [10_000_000], [2_000_000, 4_000_000], 15_000),
])
def test_extras_share_the_same_cap(months, regular, extras, expected) -> None:
    extra = {"extra_payments_cents": extras} if extras else {}
    assert receipt(LEVY, interval_months=months, payments_cents=regular, **extra)["levy_cents"] == expected


def test_round_per_payment_before_aggregation_including_half_cents() -> None:
    for amount, expected in ((499, 0), (500, 2), (501, 2)):
        r = receipt(LEVY, interval_months=1, payments_cents=[amount, amount])
        assert r["levy_cents"] == expected
        assert "half cents round up" in r["rounding"]
    assert receipt(LEVY, payments_cents=[500], extra_payments_cents=[500])["levy_cents"] == 2
    # 8.5 cents on each premium in the 0.085% phase.
    r = receipt(LEVY, policy_year_start="2020-04-01", interval_months=1, payments_cents=[10_000] * 2)
    assert r["levy_cents"] == 18


@pytest.mark.parametrize("number", range(1, 18))
def test_general_classes(number) -> None:
    r = receipt(GENERAL, general_class=number)
    if number in (5, 6, 7, 11, 12):
        assert r["exclusions"] == ["outside_specified_general_business"]
        assert r["levy_cents"] == 0
    else:
        assert r["levy_cents"] == 500_000


def test_dual_class_and_exemptions() -> None:
    assert receipt(LEVY, business="class_I_and_2", payments_cents=[600_000_000])["levy_cents"] == 500_000
    for case in (GENERAL, LEVY):
        for field in ("captive_insurer", "reinsurance"):
            r = receipt(case, **{field: True})
            assert r["levy_cents"] == 0 and r["exclusions"] == [field]


def test_penalties_are_separate_from_the_levy() -> None:
    for amount, limit in ((49_999, 1_000_000), (50_000, 1_000_000), (50_001, 1_000_020)):
        r = receipt(LEVY, unremitted_levy_cents=amount)
        info = r["penalty_limits_for_information_only"]
        assert info["policyholder_nonpayment_cents"] == 500_000
        assert info["insurer_retaining_excess_cents"] == 1_000_000
        assert info["nonremittance_max_cents"] == limit
        assert r["levy_cents"] == 10_000
    assert "nonremittance_max_cents" not in receipt(LEVY)["penalty_limits_for_information_only"]


@pytest.mark.parametrize("kind", ("credit", "debit", "eps", "atm"))
def test_code_limit_and_lower_issuer_limits(kind) -> None:
    for limit in (0, 20_000, 50_000, 60_000):
        for loss in (0, 19_999, 20_000, 20_001, 49_999, 50_000, 50_001):
            r = receipt(CARD, card_type=kind, loss_cents=loss, issuer_limit_cents=limit)
            assert r["result"] == "capped" and r["section"] == "39.3"
            assert r["max_liability_cents"] == min(loss, limit, 50_000)
            assert "holder_liability_cents" not in r and r["issuer_limit_supplied"]
    r = receipt(CARD, card_type=kind)
    assert r["max_liability_cents"] == 50_000 and not r["issuer_limit_supplied"]
    assert all(term in r["authority"] for term in (
        "voluntary", "Non-statutory", "Hong Kong Association of Banks", "DTC Association",
        "HKMA, which expects all authorized institutions to comply",
    ))
    assert ("report_days_from_statement" in r["dispute"]) == (kind == "credit")


# s. 39.1(a), (c) and (d) carry no exception. Only (b), use after notice, is expressly subject to s. 39.4.
ISSUER_CASES = [
    {"never_received": True}, {"counterfeit": True},
    {"event": "system_fault", "fault_obvious_or_warned": False},
    {"after_adequate_notice": True, "counterfeit": True, "never_received": True},
    {"event": "cash_advance", "counterfeit": True}, {"event": "cash_advance", "never_received": True},
]
AFTER_NOTICE = [{"after_adequate_notice": True}, {"event": "cash_advance", "after_adequate_notice": True}]


@pytest.mark.parametrize("trigger", ISSUER_CASES + AFTER_NOTICE)
def test_s39_1_issuer_bears_the_loss_except_for_fraud(trigger) -> None:
    r = receipt(CARD, **trigger)
    assert (r["result"], r["section"], r["holder_liability_cents"]) == ("issuer_bears_loss", "39.1", 0)
    assert "max_liability_cents" not in r
    for conduct in ({}, {"gross_negligence": True}, {"prompt_notice": False}):
        full = receipt(CARD, **trigger, **conduct, fraudulent=True)
        assert full["result"] == "full_loss" and full["holder_liability_cents"] == 85_000


@pytest.mark.parametrize("trigger", ISSUER_CASES)
def test_late_notice_matters_only_for_lost_or_compromised_cards(trigger) -> None:
    late = receipt(CARD, **trigger, prompt_notice=False)
    assert late["result"] == "issuer_bears_loss" and late["holder_liability_cents"] == 0
    # s. 39.1 and the gross negligence limb of s. 39.4 point different ways, so the receipt does not choose.
    for notice in (True, False):
        gross = receipt(CARD, **trigger, gross_negligence=True, prompt_notice=notice)
        assert gross["result"] == "undetermined" and gross["max_liability_cents"] == 85_000
        assert gross["section"] == "39.1 and 39.4" and "which prevails" in gross["conflict_note"]


@pytest.mark.parametrize("trigger", [{}, {"event": "cash_advance"}, *AFTER_NOTICE])
def test_s39_4_conduct_leaves_other_losses_undetermined(trigger) -> None:
    for conduct in ({"gross_negligence": True}, {"prompt_notice": False}):
        r = receipt(CARD, **trigger, **conduct)
        assert (r["result"], r["section"], r["max_liability_cents"]) == ("undetermined", "39.4", 85_000)
        assert "holder_liability_cents" not in r and "conflict_note" not in r


def test_system_fault_warning_and_cash_advance_exclusion() -> None:
    # Late notice of a lost card does not decide who bears an obvious fault.
    for extra in ({}, {"prompt_notice": False}):
        r = receipt(CARD, event="system_fault", fault_obvious_or_warned=True, **extra)
        assert r["result"] == "undetermined" and r["section"] == "39.1(c)"
    # Before notice, the s. 39.3 limit does not cover cash advances and no figure is given.
    advance = dict(CARD, event="cash_advance", issuer_limit_cents=10_000)
    r = receipt(advance)
    assert r["result"] == "cap_not_applicable"
    assert "max_liability_cents" not in r and "holder_liability_cents" not in r
    for flags in ({}, {"fraudulent": True}, {"prompt_notice": False}, {"after_adequate_notice": True}):
        assert receipt(advance, **flags)["cash_advance_cap"] == "not_applicable"


def test_losses_while_reporting_channels_were_down_are_out_of_scope() -> None:
    # s. 38.3 puts them on the issuer, and no input identifies them. The tool must not say that prompt_notice covers them.
    text = TOOLS[0]["inputSchema"]["properties"]["prompt_notice"]["description"]
    assert "outside this tool" in text and "38.3" in text and "Use true" not in text
    for changes in ({}, {"event": "cash_advance"}, {"prompt_notice": False}, {"counterfeit": True}, {"fraudulent": True}):
        note = receipt(CARD, **changes)["reporting_outage_note"]
        assert note.startswith("Not tested here.") and "issuer is liable" in note and "reasonable time" in note


def test_transition_note_covers_the_first_year_of_the_code() -> None:
    for day, noted in (("2023-12-07", True), ("2024-12-06", True), ("2024-12-07", False)):
        assert ("transition_note" in receipt(CARD, loss_date=day)) is noted


def test_dispute_calendar_days_and_qualifications() -> None:
    r = receipt(CARD, statement_date="2023-12-31", notice_received_date="2024-01-01")
    dispute = r["dispute"]
    assert dispute["report_days_from_statement"] == 60 and dispute["report_by"] == "2024-02-29"
    assert dispute["investigation_days_from_receipt"] == 90 and dispute["investigation_target"] == "2024-03-31"
    assert "control" in dispute["investigation_exception"]
    assert all(s in dispute["interest_rule"] for s in ("before payment", "without interest", "unfounded"))
    # The 60-day statement rule does not establish prompt loss notification.
    assert receipt(CARD, prompt_notice=False, statement_date="2023-12-31")["result"] == "undetermined"


STATEMENT = {"loss_date": "2024-01-01", "statement_date": "2024-01-31"}  # Day 60 is 2024-03-31.


@pytest.mark.parametrize("trigger", [{}, {"event": "cash_advance"}, *ISSUER_CASES, *AFTER_NOTICE])
def test_s37_1_late_statement_report_certifies_no_favourable_result(trigger) -> None:
    base = receipt(CARD, **trigger, **STATEMENT)
    assert "within_statement_window" not in base["dispute"]
    for day in ("2024-01-01", "2024-03-30", "2024-03-31"):
        r = receipt(CARD, **trigger, **STATEMENT, notice_received_date=day)
        assert r["dispute"].pop("within_statement_window") is True and r["dispute"].pop("investigation_target")
        assert r == base and "statement_note" not in r
    for day in ("2024-04-01", "2024-06-01"):
        late = dict(STATEMENT, notice_received_date=day)
        r = receipt(CARD, **trigger, **late)
        assert r["dispute"]["report_by"] == "2024-03-31" and r["dispute"]["within_statement_window"] is False
        assert (r["result"], r["section"], r["max_liability_cents"]) == ("undetermined", "37.1", 85_000)
        assert "holder_liability_cents" not in r and "limit_note" not in r
        assert all(s in r["statement_note"] for s in ("conclusive", "(a)", "(b)", "(c)"))
        # Conduct rules still come first, and the flag stays visible.
        assert receipt(CARD, **trigger, **late, fraudulent=True)["result"] == "full_loss"
        gross = receipt(CARD, **trigger, **late, gross_negligence=True)
        assert gross["result"] == "undetermined" and "39.4" in gross["section"]
        assert gross["dispute"]["within_statement_window"] is False


@pytest.mark.parametrize("obvious", (True, False))
def test_system_fault_rejects_card_misuse_flags(client, obvious) -> None:
    fault = dict(CARD, event="system_fault", fault_obvious_or_warned=obvious)
    for flag in ("never_received", "after_adequate_notice", "counterfeit"):
        assert receipt(fault, **{flag: False}) == receipt(fault)
        for conduct in ({}, {"fraudulent": True}, {"gross_negligence": True}):
            r = client.post(f"/v1/eval/{TOOL}", json={**fault, **conduct, flag: True})
            assert r.status_code == 422 and "system_fault" in r.text
    r = receipt(fault, **STATEMENT, notice_received_date="2024-04-01")
    assert (r["result"], r["section"]) == ("undetermined", "39.1(c)" if obvious else "37.1")


def test_flat_schema_and_missing_field_errors() -> None:
    schema = TOOLS[0]["inputSchema"]
    assert schema["type"] == "object" and schema["required"] == ["mode"]
    assert not {"oneOf", "anyOf", "allOf", "not", "if"} & schema.keys()
    assert '"const"' not in json.dumps(schema)
    for case in (LEVY, CARD):
        with pytest.raises(ValueError) as error:
            execute_tool("hk_rules_evaluate", {"rule_id": TOOL, "arguments": {"mode": case["mode"]}})
        for key in case.keys() - {"mode", "interval_months"}:
            assert key in str(error.value) and key in schema["properties"]["mode"]["description"]


@pytest.fixture
def client():
    RATE_LIMITER.configure(limit_rpm=1000)
    TELEMETRY.reset()
    try:
        with TestClient(app) as http:
            yield http
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
        TELEMETRY.reset()


def test_statutes_pack_discovery_and_both_transports(client) -> None:
    manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
    assert TOOL in manifest["tools"]
    for i, (start, *_) in enumerate(PHASES, 1):
        assert manifest["active_statutory_cutoffs"][f"ia_levy_phase_{i}"] == start
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    for pack in ("statutes", "funds", "securities", "accounting"):
        result = client.post(f"/mcp?packs={pack}", json=rpc).json()["result"]
        schemas = {t["name"]: t["inputSchema"] for t in result["tools"]}
        assert (TOOL in schemas) == (pack == "statutes")
        if pack == "statutes":
            assert schemas[TOOL]["additionalProperties"] is False
            for key in ("payments_cents", "extra_payments_cents"):
                assert schemas[TOOL]["properties"][key]["maxItems"] == 512
    for case in (CARD, LEVY):
        call = dict(rpc, method="tools/call", params={"name": TOOL, "arguments": case})
        r = client.post("/mcp?packs=statutes", json=call).json()["result"]["structuredContent"]
        assert client.post(f"/v1/eval/{TOOL}", json=case).json() == r == receipt(case)


def test_schema_defaults_never_break_a_valid_call() -> None:
    # Some clients fill in every declared default. Any default on a field of one mode breaks calls in the other.
    properties = TOOLS[0]["inputSchema"]["properties"]
    assert [key for key, spec in properties.items() if "default" in spec] == []


def test_false_flags_equal_omitted_flags(client) -> None:
    unscheduled = {k: v for k, v in dict(LEVY, scheduled=False).items() if k != "interval_months"}
    for base, flags in (
        (LEVY, ("partial_month", "reinsurance", "captive_insurer")),
        (unscheduled, ("partial_month", "reinsurance", "captive_insurer")),
        (dict(unscheduled, payments_cents=[1_000_000_000] * 2), ("partial_month",)),
        (CARD, ("never_received", "after_adequate_notice", "counterfeit")),
        (dict(CARD, event="system_fault", fault_obvious_or_warned=False),
         ("never_received", "after_adequate_notice", "counterfeit")),
    ):
        expected = receipt(base)
        for case in (*({**base, flag: False} for flag in flags), {**base, **dict.fromkeys(flags, False)}):
            response = client.post(f"/v1/eval/{TOOL}", json=case)
            assert response.status_code == 200, (case, response.text)
            assert response.json() == expected


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (LEVY, CARD):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject(dict(base, mode="both"))
        reject(dict(base, unknown=True))
    for base, keys in (
        (GENERAL, ("interval_months", "general_class", "unremitted_levy_cents")),
        (CARD, ("issuer_limit_cents", "loss_cents")),
    ):
        for key in keys:
            for bad in (True, False, 1.0, 1.25, -1, "1", None, 10**15 + 1):
                reject({**base, key: bad})
    for key in ("payments_cents", "extra_payments_cents"):
        for bad in ([], 1, "1", [True], [False], [1.0], [1.25], [None], [-1], ["1"], [10**15 + 1], [1] * 513):
            reject({**LEVY, key: bad})
    for base, keys in (
        (LEVY, ("scheduled", "partial_month", "reinsurance", "captive_insurer")),
        (CARD, ("private_individual", "fraudulent", "gross_negligence", "prompt_notice",
                "never_received", "after_adequate_notice", "counterfeit")),
    ):
        for key in keys:
            for bad in (0, 1, 1.0, "true", None):
                reject({**base, key: bad})
    for key in ("policy_year_start", "loss_date", "statement_date", "notice_received_date"):
        for bad in ("2025-02-29", "2024-2-01", "2024-01-01 ", True, 20240101):
            base = LEVY if key == "policy_year_start" else CARD
            reject({**base, key: bad})
    for bad in (
        dict(LEVY, business="general"), dict(LEVY, general_class=1), dict(GENERAL, general_class=18),
        dict(GENERAL, general_class=0), dict(LEVY, business="life"), dict(LEVY, loss_cents=1),
        dict(LEVY, interval_months=0), dict(LEVY, interval_months=18, payments_cents=[1, 1]),
        dict(LEVY, payments_cents=[1, 1]), dict(LEVY, unremitted_levy_cents=0),
        dict(CARD, scheduled=True), dict(CARD, card_type="stored_value"), dict(CARD, private_individual=False),
        dict(CARD, loss_date="2023-12-06"), dict(CARD, event="system_fault"),
        dict(CARD, fault_obvious_or_warned=False), dict(CARD, event="system_fault", fault_obvious_or_warned=1),
        dict(CARD, statement_date="2023-12-06"), dict(CARD, notice_received_date="2023-12-06"),
        dict(CARD, card_type="debit", statement_date="2023-12-31"),
        dict(CARD, fraudulent=True, issuer_limit_cents=True), dict(CARD, event="authorized"),
    ):
        reject(bad)
    unscheduled = {k: v for k, v in dict(LEVY, scheduled=False).items() if k != "interval_months"}
    for months in (11, 12, 13, 18):
        reject(dict(unscheduled, interval_months=months))
    for bad in (True, 0, 1, "false", None):
        reject(dict(unscheduled, partial_month=bad))
    reject(dict(unscheduled, partial_month=False, interval_months=12))
    reject(dict(unscheduled, extra_payments_cents=[10]))
