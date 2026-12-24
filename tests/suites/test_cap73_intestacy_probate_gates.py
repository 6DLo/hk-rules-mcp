"""Cap. 73 ss. 4-5 and Cap. 10 ss. 15 and 60K. Expected results are worked out separately from the text of the Ordinances."""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap73_intestacy_probate_gates import TOOLS

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_intestacy_probate_eval"
NAME = "cap73_intestacy_probate_gates.json"
TIER1, TIER2 = "tier1_official_vectors", "tier2_boundary_swept"
SPOUSE = dict(mode="distribution", death_date="2026-06-01", residuary_estate_cents=300_000_000,
              inherits_under_law_outside_hong_kong=False, spouse_or_issue_takes_under_will=False, surviving_spouse=True,
              personal_chattels_cents=0, surviving_parents=0, relatives=[])
SINGLE = {k: v for k, v in SPOUSE.items() if k != "personal_chattels_cents"} | dict(surviving_spouse=False)
SMALL = dict(mode="small_estate", death_date="2026-06-01", estate_value_cents=5_000_000, money_only=True,
             held_property_for_others=False)
SIBLING, HALF, UNCLE, HALF_UNCLE = "whole_blood_sibling", "half_blood_sibling", "whole_blood_uncle_aunt", "half_blood_uncle_aunt"


def person(key: int, relation: str | int, survived: bool = True, adult: bool = True, **more) -> dict:
    link = {"child_of": relation} if isinstance(relation, int) else {"relation": relation}
    return {"id": key, **link, "survived": survived, **({"adult_or_married": adult} if survived else {}), **more}


def run(base: dict, tier: str = TIER2, **changes) -> dict:
    case = {**base, **changes}
    r = execute_tool(TOOL, case)
    assert r["verification_tier"] == tier and ("verification_scope_note" in r) is (tier == TIER1), (case, r)
    if base["mode"] == "distribution":
        assert sum(s["amount_cents"] for s in r["shares"]) == case["residuary_estate_cents"]
    return r


def amounts(r: dict) -> dict:
    """Amount for each relative by id, and lists for the others."""
    out: dict = {}
    for s in r["shares"]:
        if "id" in s:
            out[s["id"]] = s["amount_cents"]
        else:
            out.setdefault(s["beneficiary"], []).append(s["amount_cents"])
    return out


def refuse(base: dict, match: str, drop: str | None = None, **changes) -> None:
    with pytest.raises(ValueError, match=match):
        execute_tool(TOOL, {k: v for k, v in {**base, **changes}.items() if k != drop})


def test_pin_and_vectors() -> None:
    data = (ROOT / "facts" / NAME).read_bytes()
    pin = json.loads((ROOT / "facts/pins" / NAME).read_text())
    assert (pin["sha256"], pin["bytes"]) == (hashlib.sha256(data).hexdigest(), len(data))
    vectors = json.loads((ROOT / "vectors/suites" / NAME).read_text())["vectors"]
    assert len(vectors) >= 13
    for v in vectors:
        assert v["tool"] == TOOL and v["source_type"] == "clean_room_synthetic"
        r = execute_tool(TOOL, v["input"])
        assert {k: r[k] for k in v["expect"]} == v["expect"], v["id"]


# --- Who takes -------------------------------------------------------------------------------------


@pytest.mark.parametrize(("parents", "relatives", "result", "section", "spouse", "others"), [
    # HK$3M. With issue: 500,000 + half of 2,500,000. Without: 1,000,000 + half of 2,000,000.
    (2, [person(1, "child"), person(2, SIBLING)], "spouse_and_issue", "4(3)", 175_000_000, {1: 125_000_000}),
    (0, [person(1, "child", False), person(2, 1)], "spouse_and_issue", "4(3)", 175_000_000, {2: 125_000_000}),
    (1, [person(1, "child", False), person(2, SIBLING)], "spouse_and_parents", "4(4)", 200_000_000, {"parent": [100_000_000]}),
    (2, [], "spouse_and_parents", "4(4)", 200_000_000, {"parent": [50_000_000] * 2}),
    (0, [person(1, SIBLING), person(2, HALF)], "spouse_and_whole_blood_siblings", "4(4)", 200_000_000, {1: 100_000_000}),
    # s. 4(2)(b) also asks about the issue of a brother or sister of the whole blood.
    (0, [person(1, SIBLING, False), person(2, 1, False), person(3, 2)], "spouse_and_whole_blood_siblings", "4(4)",
     200_000_000, {3: 100_000_000}),
    (0, [person(1, SIBLING, False)], "spouse_only", "4(2)", 300_000_000, {}),
    (0, [person(1, HALF), person(2, UNCLE), person(3, HALF_UNCLE)], "spouse_only", "4(2)", 300_000_000, {}),
    (0, [], "spouse_only", "4(2)", 300_000_000, {}),
])
def test_with_a_spouse(parents, relatives, result, section, spouse, others) -> None:
    r = run(SPOUSE, surviving_parents=parents, relatives=relatives)
    assert (r["result"], r["section"], r["spouse_total_cents"]) == (result, section, spouse)
    assert amounts(r) == {"spouse": [spouse], **others}
    assert set(r["relatives_not_taking"]) == {p["id"] for p in relatives} - set(others)
    assert ("interest_note" in r) is bool(others)
    if others:
        assert ("HK$500,000" if section == "4(3)" else "HK$1,000,000") in r["interest_note"]


def test_order_without_a_spouse() -> None:
    # Take away the first class each time (s. 4(5)-(9)).
    everyone = [person(1, "child"), person(2, SIBLING), person(3, HALF), person(4, UNCLE), person(5, HALF_UNCLE)]
    whole = 300_000_000
    steps = [
        ("issue", "4(5)", 2, 4, 0, {1: whole}), ("parents", "4(6)", 2, 4, 1, {"parent": [whole // 2] * 2}),
        ("parents", "4(7)", 1, 4, 1, {"parent": [whole]}), ("whole_blood_siblings", "4(8)", 0, 4, 1, {2: whole}),
        ("half_blood_siblings", "4(8)", 0, 4, 2, {3: whole}),
        ("grandparents", "4(8)", 0, 4, 3, {"grandparent": [whole // 4] * 4}),
        ("grandparents", "4(8)", 0, 1, 3, {"grandparent": [whole]}), ("whole_blood_uncles_aunts", "4(8)", 0, 0, 3, {4: whole}),
        ("half_blood_uncles_aunts", "4(8)", 0, 0, 4, {5: whole}), ("government", "4(9)", 0, 0, 5, {"government": [whole]}),
    ]
    for result, section, parents, grandparents, skip, expected in steps:
        for relatives in (everyone[skip:], everyone[skip:][::-1]):  # The order of the list does not matter.
            r = run(SINGLE, surviving_parents=parents, surviving_grandparents=grandparents, relatives=relatives)
            assert (r["result"], r["section"], amounts(r)) == (result, section, expected)
            assert not [k for k in r if k.startswith("spouse")] and "interest_note" not in r
        # Someone who died first without issue does not count. Their child does.
        if skip and skip < 5 and result not in ("parents", "grandparents"):
            head = everyone[skip]
            gone = [person(head["id"], head["relation"], False), *everyone[skip + 1:]]
            r = run(SINGLE, surviving_grandparents=0, relatives=gone)
            assert r["result"] != result
            r = run(SINGLE, surviving_grandparents=0, relatives=[*gone, person(9, head["id"])])
            assert r["result"] == result and amounts(r) == {9: whole}


def test_grandparents_are_asked_about_only_if_they_matter() -> None:
    for relatives in ([], [person(1, UNCLE)], [person(1, HALF, False)]):
        refuse(SINGLE, "Supply surviving_grandparents", relatives=relatives)
        assert run(SPOUSE, relatives=relatives)["result"] == "spouse_only"
    for relatives in ([person(1, HALF)], [person(1, "child")]):
        assert amounts(run(SINGLE, relatives=relatives)) == {1: 300_000_000}


# --- How much --------------------------------------------------------------------------------------


@pytest.mark.parametrize(("family", "net_sum"), [
    (dict(relatives=[person(1, "child")]), 50_000_000), (dict(surviving_parents=1), 100_000_000),
    (dict(relatives=[person(1, SIBLING)]), 100_000_000),
])
def test_net_sum_boundaries(family, net_sum) -> None:
    for chattels in (0, 1, 7_000_000):
        last = 0
        for extra in (-net_sum, 1 - net_sum, -1, 0, 1, 2, 3, 1_000_001):
            r = run(SPOUSE, **family, personal_chattels_cents=chattels, residuary_estate_cents=chattels + net_sum + extra)
            over = max(0, extra)
            assert r["spouse_personal_chattels_cents"] == chattels
            assert r["spouse_net_sum_cents"] == net_sum + min(0, extra)
            assert r["spouse_share_of_balance_cents"] == over - over // 2  # The odd cent goes to the spouse, listed first.
            assert r["shares"][1]["amount_cents"] == over // 2
            assert r["spouse_total_cents"] >= last
            last = r["spouse_total_cents"]


def test_cents_left_over_go_in_the_order_listed() -> None:
    three = [person(k, "child") for k in (7, 8, 9)]
    for estate, expected in ((0, [0, 0, 0]), (1, [1, 0, 0]), (2, [1, 1, 0]), (3, [1, 1, 1]), (100, [34, 33, 33])):
        assert list(amounts(run(SINGLE, residuary_estate_cents=estate, relatives=three)).values()) == expected
    # An exact share is not topped up: 1/2 of 10 cents, then thirds of the other 5.
    tree = [person(1, "child"), person(2, "child", False), *(person(k, 2) for k in (3, 4, 5))]
    assert amounts(run(SINGLE, residuary_estate_cents=10, relatives=tree)) == {1: 5, 3: 2, 4: 2, 5: 1}
    assert run(SINGLE, residuary_estate_cents=10**15, surviving_parents=2)["shares"][1]["amount_cents"] == 5 * 10**14


def test_shares_that_have_not_vested() -> None:
    minor, adult = person(1, "child", adult=False), person(2, "child")
    r = run(SINGLE, TIER1, relatives=[minor, adult])
    assert [s["vested"] for s in r["shares"]] == [False, True] and "): 1. If" in r["verification_scope_note"]
    assert run(SPOUSE, TIER1, relatives=[person(1, SIBLING, False), person(2, 1, adult=False)])["result"] \
        == "spouse_and_whole_blood_siblings"
    # A minor whose class does not take, or who gets nothing because the net sum uses up the estate, changes nothing.
    run(SPOUSE, surviving_parents=1, relatives=[person(1, SIBLING, adult=False)])
    run(SPOUSE, residuary_estate_cents=50_000_000, relatives=[minor])
    run(SPOUSE, TIER1, residuary_estate_cents=50_000_001, relatives=[minor])


def test_lifetime_gifts() -> None:
    def shares(tier, *gifts, estate=90_000_000, base=SINGLE):
        children = [person(k, "child", **({"advancement_cents": g} if g else {})) for k, g in enumerate(gifts, 1)]
        return list(amounts(run(base, tier, residuary_estate_cents=estate, relatives=children)).values())

    assert shares(TIER2, 0, 0, 0) == [30_000_000] * 3
    assert shares(TIER2, 30_000_000, 0, 0) == [10_000_000, 40_000_000, 40_000_000]
    assert shares(TIER2, 45_000_000, 0, 0) == [0, 45_000_000, 45_000_000]  # Exactly an equal share.
    assert shares(TIER1, 45_000_002, 0, 0) == [0, 45_000_000, 45_000_000]  # More: nothing is paid back.
    # In turn: (90 + 200 + 100) / 3 = 130 leaves out the first child, and then (90 + 100) / 2 = 95 the second.
    assert shares(TIER1, 200_000_000, 100_000_000, 0) == [0, 0, 90_000_000]
    assert shares(TIER1, 120_000_000, 80_000_000, 0) == [0, 5_000_000, 85_000_000]
    assert shares(TIER2, 45_000_002) == [90_000_000]  # One child: there is nothing to divide.
    # Only the half held for the issue is affected: (125,000,000 + 25,000,000) / 2 each.
    assert shares(TIER2, 25_000_000, 0, estate=300_000_000, base=SPOUSE) == [[175_000_000], 50_000_000, 75_000_000]
    # The net sum uses up the estate, so the gift makes no difference and there is nothing to warn about.
    assert shares(TIER2, 25_000_000, 0, estate=50_000_000, base=SPOUSE) == [[50_000_000], 0, 0]
    # A gift to a child who died first counts against that child's issue, and not at all if there are none.
    dead = person(1, "child", False, advancement_cents=30_000_000)
    r = run(SINGLE, residuary_estate_cents=90_000_000, relatives=[dead, person(2, 1), person(3, 1), person(4, "child")])
    assert amounts(r) == {2: 15_000_000, 3: 15_000_000, 4: 60_000_000}
    assert amounts(run(SINGLE, residuary_estate_cents=90_000_000, relatives=[dead, person(4, "child")])) == {4: 90_000_000}
    for row in (person(2, 1, advancement_cents=1), person(2, SIBLING, advancement_cents=1)):
        refuse(SINGLE, "only for a child of the deceased", relatives=[person(1, "child"), row])


# --- Random families against a separate calculation ------------------------------------------------


def _expected(case: dict) -> tuple[str, dict]:
    """Result and exact share of each taker, working up from each survivor instead of down from each stock."""
    people = {p["id"]: p for p in case["relatives"]}

    def line(key: int) -> list[int]:
        return [key] + (line(people[key]["child_of"]) if "child_of" in people[key] else [])

    # Takers survived, and nobody above them in their line did. Everyone on such a line is a live branch.
    takers = [k for k, p in people.items() if p["survived"] and not any(people[a]["survived"] for a in line(k)[1:])]
    live = {a for k in takers for a in line(k)}
    branches = Counter(people[a].get("child_of", people[a].get("relation")) for a in live)
    by_class = {relation: [k for k in takers if people[line(k)[-1]]["relation"] == relation]
                for relation in ("child", SIBLING, HALF, UNCLE, HALF_UNCLE)}

    spouse, parents, grandparents = case["surviving_spouse"], case["surviving_parents"], case["surviving_grandparents"]
    estate = Fraction(case["residuary_estate_cents"])
    others = (["child"] if by_class["child"] else ["parents"] if parents else [SIBLING] if by_class[SIBLING] else []) if spouse \
        else [c for c, there in (("child", by_class["child"]), ("parents", parents), (SIBLING, by_class[SIBLING]),
                                 (HALF, by_class[HALF]), ("grandparents", grandparents), (UNCLE, by_class[UNCLE]),
                                 (HALF_UNCLE, by_class[HALF_UNCLE])) if there][:1]
    shares: dict = {}
    fund = estate
    if spouse:
        chattels = case["personal_chattels_cents"]
        rest = estate - chattels - {"child": 50_000_000}.get(others[0], 100_000_000) if others else Fraction(0)
        fund = max(Fraction(0), rest) / 2
        shares["spouse"] = [estate - fund]
    if not others:
        return ("spouse_only", shares) if spouse else ("government", {"government": [fund]})
    group = others[0]
    if group in ("parents", "grandparents"):
        n = parents if group == "parents" else grandparents
        shares[group[:-1]] = [fund / n] * n
    else:
        gifts = {k: people[k].get("advancement_cents", 0) for k in live if people[k].get("relation") == group}
        # The one set of children who still share: nobody in it was given more than the equal share, all others were.
        for size in range(len(gifts), 0, -1):
            sharing = [set(c) for c in combinations(gifts, size)
                       if all((gifts[k] * size <= fund + sum(gifts[j] for j in c)) == (k in c) for k in gifts)]
            if sharing:
                break
        equal = (fund + sum(gifts[k] for k in sharing[0])) / len(sharing[0])
        for k in by_class[group]:
            *below, head = line(k)
            part = equal - gifts[head] if head in sharing[0] else Fraction(0)
            for a in below:
                part /= branches[people[a]["child_of"]]
            shares[k] = part
    names = {"child": "issue", SIBLING: "whole_blood_siblings", HALF: "half_blood_siblings",
             UNCLE: "whole_blood_uncles_aunts", HALF_UNCLE: "half_blood_uncles_aunts"}
    return ("spouse_and_" if spouse else "") + names.get(group, group), shares


def test_random_families() -> None:
    rng, seen = random.Random(173), Counter()
    for _ in range(3000):
        relatives: list[dict] = []
        kinds = rng.sample(("child", SIBLING, HALF, UNCLE, HALF_UNCLE), rng.randint(0, 3))
        for key in range(1, rng.randint(0, 12) + 1 if kinds else 1):
            link = rng.choice(relatives)["id"] if relatives and rng.random() < 0.5 else rng.choice(kinds)
            gift = {"advancement_cents": rng.randint(0, 10**8)} if link == "child" and rng.random() < 0.3 else {}
            relatives.append(person(key, link, rng.random() < 0.5, rng.random() < 0.8, **gift))
        ids = rng.sample(range(1, 1000), len(relatives))  # Neither the ids nor the order need follow the tree.
        for p in relatives:
            p["id"] = ids[p["id"] - 1]
            if "child_of" in p:
                p["child_of"] = ids[p["child_of"] - 1]
        rng.shuffle(relatives)
        spouse, estate = rng.random() < 0.5, rng.choice((rng.randint(0, 200), rng.randint(0, 4 * 10**8)))
        case = dict(SINGLE, surviving_spouse=spouse, residuary_estate_cents=estate, relatives=relatives,
                    surviving_parents=rng.choice((0, 0, 1, 2)), surviving_grandparents=rng.choice((0, 0, 1, 2, 3, 4)))
        if spouse:
            case["personal_chattels_cents"] = rng.randint(0, estate // 4)
        r = execute_tool(TOOL, case)
        result, exact = _expected(case)
        got = amounts(r)
        assert r["result"] == result and got.keys() == exact.keys(), (case, r)
        flat = [(a, b) for k in got
                for a, b in (zip(got[k], exact[k], strict=True) if isinstance(k, str) else [(got[k], exact[k])])]
        assert sum(a for a, _ in flat) == estate and all(int(b) <= a < b + 1 for a, b in flat), (case, r)
        seen[result] += 1
    assert len(seen) == 12 and min(seen.values()) >= 10, seen


# --- Small estates ---------------------------------------------------------------------------------


def test_small_estate_limits() -> None:
    for value, notice, summary in (
        (0, True, True), (4_999_999, True, True), (5_000_000, True, True), (5_000_001, False, True),
        (14_999_999, False, True), (15_000_000, False, True), (15_000_001, False, False),
    ):
        r = run(SMALL, estate_value_cents=value)
        assert (r["confirmation_notice_possible"], r["summary_administration_possible"]) == (notice, summary)
        assert r["confirmation_notice_barred_by"] == ([] if notice else ["over_50000"])
    for changes, reasons in (
        (dict(money_only=False), ["not_money_only"]), (dict(held_property_for_others=True), ["held_property_for_others"]),
        (dict(death_date="2006-02-10"), ["died_before_2006_02_11"]), (dict(death_date="2006-02-11"), []),
        (dict(death_date="1997-06-30", money_only=False, estate_value_cents=5_000_001, held_property_for_others=True),
         ["died_before_2006_02_11", "not_money_only", "over_50000", "held_property_for_others"]),
    ):
        r = run(SMALL, **changes)
        assert r["confirmation_notice_barred_by"] == reasons and r["confirmation_notice_possible"] is (not reasons)
        assert r["summary_administration_possible"] is True  # s. 15 has none of these conditions.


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
    assert schema["properties"]["relatives"]["maxItems"] == 200
    assert TOOL in execute_tool("hk_rules_manifest", {"pack": "statutes"})["tools"]
    for case in (dict(SPOUSE, relatives=[person(1, "child")]), dict(SINGLE, surviving_parents=2), SMALL):
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": TOOL, "arguments": case}}
        r = client.post("/mcp?packs=statutes", json=rpc).json()["result"]["structuredContent"]
        assert r == client.post(f"/v1/eval/{TOOL}", json=case).json() == execute_tool(TOOL, case)


def test_input_descriptions_say_who_counts() -> None:
    """The caller decides who counts, so a wrong description gives a wrong division that no calculation test can see."""
    fields = TOOLS[0]["inputSchema"]["properties"]
    spouse = fields["surviving_spouse"]["description"]
    # s. 4A(1): the estate devolves as if a judicially separated spouse were dead. s. 4A(2): not so under a Cap. 16 order.
    assert "false if a decree of judicial separation was in force" in spouse and "s. 4A(1)" in spouse
    assert "Cap. 16 order, still counts (s. 4A(2))" in spouse and "s. 31" not in spouse
    assert "related only through him" in fields["surviving_parents"]["description"]
    assert "Cap. 219 s. 11" in fields["relatives"]["items"]["properties"]["survived"]["description"]
    elsewhere = fields["inherits_under_law_outside_hong_kong"]["description"]
    assert "the spouse or anyone else who takes" in elsewhere and "true is refused" in elsewhere
    assert "Ask if it is not known" in elsewhere and "only by survivorship does not count" in elsewhere
    assert "inherits_under_law_outside_hong_kong" in fields["mode"]["description"]
    assert "s. 8A" in elsewhere and "s. 8A" in run(SPOUSE)["scope_note"]
    # A will elsewhere must not be waved through by the question about other intestacy laws.
    assert "passes by a will, see spouse_or_issue_takes_under_will" in elsewhere
    will = fields["spouse_or_issue_takes_under_will"]["description"]
    assert "the spouse, a child or another descendant takes any interest" in will and "true is refused" in will
    assert "specifically left to the spouse do not count" in will and "false if there is no will" in will
    assert "spouse_or_issue_takes_under_will" in fields["mode"]["description"]
    assert "under a will (s. 8), as entered" in run(SPOUSE)["scope_note"]


def test_interests_under_another_intestacy_law_are_refused() -> None:
    """s. 8A(2): HK$200,000 that the spouse takes elsewhere cuts the net sum from HK$500,000 to HK$300,000, so the split of
    HK$1M is 650,000 and 350,000, not 750,000 and 250,000. The tool must not give the second answer."""
    case = dict(SPOUSE, residuary_estate_cents=100_000_000, relatives=[person(1, "child")])
    assert amounts(run(case)) == {"spouse": [75_000_000], 1: 25_000_000}
    refuse(case, "comes off the spouse's net sum", inherits_under_law_outside_hong_kong=True)
    refuse(SINGLE, r"counts towards the share of anyone else \(s. 8A\(2\) and \(3\)\)", surviving_parents=2,
           inherits_under_law_outside_hong_kong=True)
    refuse(case, "Missing for distribution: inherits_under_law_outside_hong_kong", drop="inherits_under_law_outside_hong_kong")
    refuse(SMALL, "inapplicable", inherits_under_law_outside_hong_kong=False)  # Cap. 10 asks only about property in Hong Kong.


def test_interests_under_a_will_are_refused() -> None:
    """s. 8(1)(a): HK$1M left to the spouse by will uses up the net sum of HK$500,000, so another HK$1M that no will disposes of
    is split 500,000 and 500,000, not 750,000 and 250,000. The tool must not give the second answer."""
    case = dict(SPOUSE, residuary_estate_cents=100_000_000, relatives=[person(1, "child")])
    assert amounts(run(case)) == {"spouse": [75_000_000], 1: 25_000_000}
    refuse(case, r"comes off the net sum.*s. 8\(1\)\(a\) and \(b\)", spouse_or_issue_takes_under_will=True)
    # s. 8(1)(b): what a child takes by will counts towards that child's share, with or without a spouse.
    refuse(SINGLE, "counts towards their share", relatives=[person(1, "child"), person(2, "child")],
           spouse_or_issue_takes_under_will=True)
    refuse(case, "Missing for distribution: spouse_or_issue_takes_under_will", drop="spouse_or_issue_takes_under_will")
    refuse(SMALL, "inapplicable", spouse_or_issue_takes_under_will=False)


def test_a_judicially_separated_spouse_takes_nothing() -> None:
    """s. 4A(1), entered as surviving_spouse=false: two children share HK$2,500,000 instead of HK$500,000 each."""
    children = [person(1, "child"), person(2, "child")]
    separated = run(SINGLE, residuary_estate_cents=250_000_000, relatives=children)
    assert amounts(separated) == {1: 125_000_000, 2: 125_000_000}
    married = run(SPOUSE, residuary_estate_cents=250_000_000, personal_chattels_cents=0, relatives=children)
    assert married["spouse_total_cents"] == 150_000_000


def test_family_tree_limits() -> None:
    def chain(n):
        return [person(1, "child", n == 1), *(person(k, k - 1, k == n) for k in range(2, n + 1))]

    assert amounts(run(SINGLE, relatives=chain(10))) == {10: 300_000_000}
    refuse(SINGLE, "more than 10 generations", relatives=chain(11))
    refuse(SINGLE, "circle", relatives=[person(1, 2), person(2, 1)])
    refuse(SINGLE, "circle", relatives=[person(1, 1)])
    assert len(run(SINGLE, relatives=[person(k, "child") for k in range(1, 201)])["shares"]) == 200
    refuse(SINGLE, "at most 200", relatives=[person(k, "child") for k in range(1, 202)])


def test_http_422(client) -> None:
    def reject(case):
        r = client.post(f"/v1/eval/{TOOL}", json=case)
        assert r.status_code == 422, (case, r.text)

    for base in (SPOUSE, SINGLE, SMALL):
        for key in base:
            reject({k: v for k, v in base.items() if k != key})
            reject({**base, key: None})
        reject({**base, "unknown": 1})
        reject({**base, "mode": "other"})
    reject({**SMALL, **SPOUSE})
    reject({**SPOUSE, "money_only": True})
    reject({**SINGLE, "surviving_parents": 1, "personal_chattels_cents": 0})
    reject({**SPOUSE, "personal_chattels_cents": 300_000_001})
    for base, key in ((SPOUSE, "residuary_estate_cents"), (SPOUSE, "personal_chattels_cents"), (SMALL, "estate_value_cents")):
        for bad in (True, -1, 1.0, "1", 10**15 + 1):
            reject({**base, key: bad})
    for key, top in (("surviving_parents", 2), ("surviving_grandparents", 4)):
        for bad in (True, -1, 1.0, "1", top + 1, None):
            reject({**SPOUSE, key: bad})
    reject({**SPOUSE, "inherits_under_law_outside_hong_kong": True})
    reject({**SPOUSE, "spouse_or_issue_takes_under_will": True})
    for base, key in ((SPOUSE, "surviving_spouse"), (SPOUSE, "inherits_under_law_outside_hong_kong"),
                      (SPOUSE, "spouse_or_issue_takes_under_will"),
                      (SMALL, "money_only"), (SMALL, "held_property_for_others")):
        for bad in (0, 1, "true"):
            reject({**base, key: bad})
    for base in (SPOUSE, SMALL):
        for bad in ("1997-06-29", "2026-02-30", "2026-6-01", " 2026-06-01", 20260601):
            reject({**base, "death_date": bad})
        assert client.post(f"/v1/eval/{TOOL}", json={**base, "death_date": "1997-06-30"}).status_code == 200
    child = person(1, "child")
    for bad in (
        {}, [1], [None], [{}], [child, child], [{**child, "name": "x"}], [{**child, "child_of": 1}], [person(1, 9)],
        [{k: v for k, v in child.items() if k != "relation"}], [{k: v for k, v in child.items() if k != "adult_or_married"}],
        [{**child, "survived": False}], [{**child, "relation": "stepchild"}], [{**child, "id": 0}], [{**child, "id": True}],
        [{**child, "id": "1"}], [{**child, "survived": 1}], [{**child, "adult_or_married": "yes"}],
        [{**child, "advancement_cents": -1}], [{**child, "advancement_cents": 1.0}], [{**child, "advancement_cents": None}],
    ):
        reject({**SPOUSE, "relatives": bad})
