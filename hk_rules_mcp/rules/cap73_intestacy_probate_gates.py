"""Cap. 73 distribution of an intestate's estate (ss. 4-5) and Cap. 10 small estates (ss. 15 and 60K)."""

from __future__ import annotations

from datetime import date
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_intestacy_probate_eval"
FACT_FILE = "facts/cap73_intestacy_probate_gates.json"
STATUTORY_CUTOFFS = {"cap10_s60k_confirmation_notice": "2006-02-11"}
DISTRIBUTION_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_only_takes_whole_estate",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_legacy_priority_values",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_exact_formula",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_takes_all_within_chattels_and_legacy",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_monotone_in_estate",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_total_monotone_in_chattels",
    "HKRules.Rules.Cap73.IntestacyProbateGates.spouse_without_issue_ge_with_issue",
    "HKRules.Rules.Cap73.IntestacyProbateGates.roundShares_sum_eq_total",
    "HKRules.Rules.Cap73.IntestacyProbateGates.hotchpot_exact_fund_conservation",
    "HKRules.Rules.Cap73.IntestacyProbateGates.divide_exact_share_conservation",
    "HKRules.Rules.Cap73.IntestacyProbateGates.beneficiary_group_priority_order",
    "HKRules.Rules.Cap73.IntestacyProbateGates.distribution_tier_honesty_iff_no_notes",
)
SMALL_ESTATE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_confirmation_notice_iff",
    "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_barred_by_empty_iff",
    "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_summary_admin_iff",
    "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_confirmation_implies_summary",
    "HKRules.Rules.Cap73.IntestacyProbateGates.small_estate_gates_antitone_in_value",
)

MAX_CENTS = 10**15
MAX_RELATIVES = 200
MAX_GENERATIONS = 10
MODES = ("distribution", "small_estate")
# In the order in which they take if there is no spouse and no parent, except that grandparents come after siblings.
RELATIONS = (
    "child", "whole_blood_sibling", "half_blood_sibling", "whole_blood_uncle_aunt", "half_blood_uncle_aunt",
)

# An exact number of cents as (numerator, denominator), not reduced. Rule modules may not use fractions or "/".
Share = tuple[int, int]

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DEATH = {
    "death_date": {"type": "string", "format": "date", "description": "Date of death, from 1997-06-30."},
}
_DISTRIBUTION = {
    **_DEATH,
    "residuary_estate_cents": {
        **_CENTS,
        "description": "Net estate that no will disposes of, including personal chattels, after funeral and administration "
                       "expenses, debts and other liabilities. Leave out joint property that passes by survivorship and "
                       "land outside Hong Kong.",
    },
    "inherits_under_law_outside_hong_kong": {
        "type": "boolean",
        "description": "true if the spouse or anyone else who takes also acquires an interest in the deceased's estate under the "
                       "intestacy law of a place other than Hong Kong, for example a flat on the Mainland that passes under "
                       "Mainland intestacy law. This can reduce what they take here (s. 8A), so true is refused. Property "
                       "elsewhere that passes only by survivorship does not count. For property that passes by a will, see "
                       "spouse_or_issue_takes_under_will. Ask if it is not known.",
    },
    "spouse_or_issue_takes_under_will": {
        "type": "boolean",
        "description": "true if the deceased left a will that disposes of part of the property, and the spouse, a child or another "
                       "descendant takes any interest under it. This can change the shares of the rest (s. 8(1)), so true is "
                       "refused. Personal chattels specifically left to the spouse do not count. false if there is no will. Ask if "
                       "it is not known.",
    },
    "surviving_spouse": {
        "type": "boolean",
        "description": "Husband or wife by a valid marriage (s. 3) who survived. false if a decree of judicial separation was "
                       "in force and they were still separated (s. 4A(1)). A spouse who only lived apart, or under a Cap. 16 "
                       "order, still counts (s. 4A(2)). false if it is uncertain which of them died first (s. 4(11)). A union "
                       "of concubinage from before 7 October 1971 (Sch. 1) is not supported.",
    },
    "personal_chattels_cents": {
        **_CENTS,
        "description": "Only with a surviving spouse, and then required. Value, within the estate, of household and personal "
                       "things at the spouse's residence and of motor vehicles. Not money, securities or business items (s. 2).",
    },
    "surviving_parents": {
        "type": "integer", "minimum": 0, "maximum": 2,
        "description": "Parents who survived. If the deceased was illegitimate, the father and anyone related only through "
                       "him are presumed not to have survived, unless the contrary is shown (s. 3A).",
    },
    "surviving_grandparents": {
        "type": "integer", "minimum": 0, "maximum": 4,
        "description": "Required only if no spouse, issue, parent, sibling or issue of a sibling takes.",
    },
    "relatives": {
        "type": "array", "maxItems": MAX_RELATIVES,
        "description": "Children, siblings, uncles and aunts, and their descendants, including those who died before the "
                       "deceased and left issue. [] if there are none. Anyone left out is taken not to exist.",
        "items": {
            "type": "object",
            "properties": {
                "id": {"type": "integer", "minimum": 1, "maximum": 10**6, "description": "Your own number. No names."},
                "relation": {
                    "type": "string", "enum": list(RELATIONS),
                    "description": "Relation to the deceased, or give child_of instead. Uncles and aunts by blood only. An "
                                   "adopted child counts as the adopter's child (s. 2(2)). A child born outside marriage "
                                   "counts (Cap. 429 s. 3). A stepchild does not.",
                },
                "child_of": {
                    "type": "integer", "minimum": 1, "maximum": 10**6,
                    "description": "For a descendant of someone in this list: the id of the parent through whom they claim.",
                },
                "survived": {
                    "type": "boolean",
                    "description": "Living when the deceased died, or born later but already conceived (s. 2(3)). If it is "
                                   "uncertain who died first, the younger is taken to have survived (Cap. 219 s. 11).",
                },
                "adult_or_married": {
                    "type": "boolean",
                    "description": "Required if survived is true. Has reached 18, or married before that.",
                },
                "advancement_cents": {
                    **_CENTS,
                    "description": "Only for a child of the deceased. Lifetime gifts that count towards the child's share, "
                                   "valued at the death (s. 5(1)(c)).",
                },
            },
            "required": ["id", "survived"],
            "additionalProperties": False,
        },
    },
}
_SMALL = {
    **_DEATH,
    "estate_value_cents": {**_CENTS, "description": "Everything in Hong Kong that the deceased owned beneficially at death."},
    "money_only": {"type": "boolean", "description": "All of that is money."},
    "held_property_for_others": {
        "type": "boolean", "description": "The deceased held any property as trustee, or as manager of a Tso or Tong.",
    },
}
_FIELDS = {"distribution": _DISTRIBUTION, "small_estate": _SMALL}
_REQUIRED = {
    "distribution": [
        "death_date", "residuary_estate_cents", "inherits_under_law_outside_hong_kong", "spouse_or_issue_takes_under_will",
        "surviving_spouse", "surviving_parents", "relatives",
    ],
    "small_estate": ["death_date", "estate_value_cents", "money_only", "held_property_for_others"],
}

TOOLS = [{
    "name": TOOL,
    "description": "Who takes the estate of someone who died without a will, and how much (distribution, Cap. 73 ss. 4-5), or "
                   "whether a small estate can be handled without a grant (small_estate, Cap. 10 ss. 15 and 60K). Amounts are "
                   "in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of the other mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of the other mode are rejected.",
            },
            **_DISTRIBUTION, **_SMALL,
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _death(args: dict[str, Any], facts: dict[str, Any]) -> date:
    day = req_iso_date(args.get("death_date"), "death_date")
    if day.isoformat() != args["death_date"]:
        raise ValueError("death_date must use YYYY-MM-DD.")
    if day.isoformat() < facts["verified_from"]:
        raise ValueError("Deaths before 1997-06-30 are not supported.")
    return day


class _Family:
    """The relatives, by stock. A stock takes if its head survived or, failing that, left a descendant who did."""

    def __init__(self, rows: Any) -> None:
        if not isinstance(rows, list) or len(rows) > MAX_RELATIVES:
            raise ValueError(f"relatives must be a list of at most {MAX_RELATIVES} people.")
        self.people: dict[int, dict[str, Any]] = {}
        self.issue: dict[int, list[int]] = {}
        for row in rows:
            person = self._person(row)
            if person["id"] in self.people:
                raise ValueError(f"Duplicate id in relatives: {person['id']}.")
            self.people[person["id"]] = person
        for key, person in self.people.items():
            above, generations = person, 1
            while above["child_of"] is not None:
                if above["child_of"] not in self.people:
                    raise ValueError(f"child_of refers to an id that is not in relatives: {above['child_of']}.")
                above, generations = self.people[above["child_of"]], generations + 1
                if generations > MAX_GENERATIONS:
                    raise ValueError(f"relatives must not form a circle or cover more than {MAX_GENERATIONS} generations.")
            if person["child_of"] is not None:
                self.issue.setdefault(person["child_of"], []).append(key)

    @staticmethod
    def _person(row: Any) -> dict[str, Any]:
        known = _DISTRIBUTION["relatives"]["items"]["properties"].keys()
        if not isinstance(row, dict) or not {"id", "survived"} <= row.keys() <= known:
            raise ValueError(f"Each relative needs id and survived. The fields are {', '.join(known)}.")
        if None in row.values():
            raise ValueError("Omit optional fields of a relative instead of passing null.")
        if ("relation" in row) == ("child_of" in row):
            raise ValueError("Each relative needs relation or child_of, not both.")
        survived = req_bool(row, "survived", default=False)
        if survived != ("adult_or_married" in row):
            raise ValueError("Give adult_or_married exactly for the relatives who survived.")
        relation = req_enum(row, "relation", RELATIONS) if "relation" in row else None
        if "advancement_cents" in row and relation != "child":
            raise ValueError("advancement_cents is only for a child of the deceased (s. 5(1)(c) and (3)).")
        return {
            "id": req_int(row, "id", min_val=1, max_val=10**6),
            "relation": relation,
            "child_of": req_int(row, "child_of", min_val=1, max_val=10**6) if "child_of" in row else None,
            "survived": survived,
            "vested": req_bool(row, "adult_or_married", default=False),
            "advancement": req_int(row, "advancement_cents", default=0, max_val=MAX_CENTS),
        }

    def takes(self, key: int) -> bool:
        return self.people[key]["survived"] or any(self.takes(k) for k in self.issue.get(key, []))

    def stocks(self, relation: str) -> list[int]:
        return [key for key, person in self.people.items() if person["relation"] == relation and self.takes(key)]

    def divide(self, key: int, share: Share) -> dict[int, Share]:
        """s. 5(1)(a): the head of a stock takes its share. If the head died first, the head's children divide it."""
        if self.people[key]["survived"]:
            return {key: share}
        stocks = [k for k in self.issue[key] if self.takes(k)]
        part = (share[0], share[1] * len(stocks))
        return {taker: amount for k in stocks for taker, amount in self.divide(k, part).items()}

    def statutory_trusts(self, relation: str, fund: Share) -> tuple[dict[int, Share], bool]:
        """Shares in `fund`, and whether some child's lifetime gifts are worth more than an equal share."""
        stocks = self.stocks(relation)
        gifts = {key: self.people[key]["advancement"] for key in stocks}
        counted = stocks
        while True:
            # Equal share: the fund and the gifts to those counted, divided by their number.
            total, parts = fund[0] + fund[1] * sum(gifts[key] for key in counted), fund[1] * len(counted)
            remaining = [key for key in counted if gifts[key] * parts <= total]
            if remaining == counted:
                break
            counted = remaining
        shares: dict[int, Share] = {}
        for key in stocks:
            shares |= self.divide(key, (total - gifts[key] * parts if key in counted else 0, parts))
        return shares, fund[0] > 0 and counted != stocks


def _distribution(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    death = _death(args, facts)
    if req_bool(args, "inherits_under_law_outside_hong_kong", default=False):
        raise ValueError(
            "Not supported: someone also inherits under the intestacy law of another place. Its value at the death comes off the "
            "spouse's net sum, or counts towards the share of anyone else (s. 8A(2) and (3)), and may need a valuer (s. 8A(5))."
        )
    if req_bool(args, "spouse_or_issue_takes_under_will", default=False):
        raise ValueError(
            "Not supported: the spouse or issue also take under a will. What the spouse takes comes off the net sum, and what "
            "issue take counts towards their share (s. 8(1)(a) and (b))."
        )
    estate = req_int(args, "residuary_estate_cents", max_val=MAX_CENTS)
    spouse = req_bool(args, "surviving_spouse", default=False)
    if spouse != ("personal_chattels_cents" in args):
        raise ValueError("Supply personal_chattels_cents exactly if there is a surviving spouse. Use 0 if there are none.")
    chattels = req_int(args, "personal_chattels_cents", default=0, max_val=MAX_CENTS)
    if chattels > estate:
        raise ValueError("personal_chattels_cents is part of residuary_estate_cents and cannot exceed it.")
    parents = req_int(args, "surviving_parents", max_val=2)
    grandparents = req_int(args, "surviving_grandparents", max_val=4) if "surviving_grandparents" in args else None
    family = _Family(args["relatives"])

    # Who shares with the spouse, or takes if there is none (s. 4(2)-(8)).
    relation = next((r for r in RELATIONS if family.stocks(r)), None)
    if relation == "child":
        group = "issue"
    elif parents:
        group = "parents"
    elif relation == "whole_blood_sibling":
        group = "whole_blood_siblings"
    elif spouse:
        group = None
    elif relation == "half_blood_sibling":
        group = "half_blood_siblings"
    elif grandparents is None:
        raise ValueError("Supply surviving_grandparents: no spouse, issue, parent, sibling or issue of a sibling takes.")
    elif grandparents:
        group = "grandparents"
    else:
        group = {"whole_blood_uncle_aunt": "whole_blood_uncles_aunts",
                 "half_blood_uncle_aunt": "half_blood_uncles_aunts"}.get(relation or "", "government")

    legacy = 0
    if spouse and group:
        net_sum = facts["net_sum_with_issue_cents" if group == "issue" else "net_sum_without_issue_cents"]
        legacy = min(net_sum, estate - chattels)
    balance = estate - chattels - legacy
    fund = (balance, 2) if spouse and group else (0 if spouse else estate, 1)

    notes: list[str] = []
    entitled: list[tuple[str, int | None, Share]] = []
    if spouse:
        entitled.append(("spouse", None, (estate * fund[1] - fund[0], fund[1])))
    if group in ("parents", "grandparents"):
        count = parents if group == "parents" else (grandparents or 0)
        entitled += [(group[:-1], None, (fund[0], fund[1] * count))] * count
    elif group == "government":
        entitled.append(("government", None, fund))
    elif group and relation:
        shares, over_advanced = family.statutory_trusts(relation, fund)
        entitled += [("relative", key, shares[key]) for key in family.people if key in shares]
        if over_advanced:
            notes.append("A child's lifetime gifts are worth more than an equal share. This gives that child nothing more and "
                         "leaves the child out when the rest is divided. s. 5(1)(c) does not spell that out.")
        minors = [key for key, part in shares.items() if part[0] and not family.people[key]["vested"]]
        if minors:
            notes.append("These relatives are under 18 and unmarried, so their shares have not vested (s. 5): "
                         f"{', '.join(map(str, minors))}. If one dies before that, the estate is divided as if they had not "
                         "survived the deceased, which can also change what the spouse takes (s. 5(2) and (4)).")

    # Whole cents: round everyone down, then give the cents left over, one each, in the order listed.
    amounts = [part[0] // part[1] for _, _, part in entitled]
    left_over = estate - sum(amounts)
    for i, (_, _, part) in enumerate(entitled):
        if left_over and part[0] % part[1]:
            amounts[i] += 1
            left_over -= 1
    assert sum(amounts) == estate

    sections = {
        "issue": ("4(3)", "4(5)"), "parents": ("4(4)", "4(6)" if parents == 2 else "4(7)"),
        "whole_blood_siblings": ("4(4)", "4(8)"), "government": ("", "4(9)"), None: ("4(2)", ""),
    }
    out: dict[str, Any] = {
        "rule_id": "cap73.intestate_distribution",
        "section": sections.get(group, ("", "4(8)"))[0 if spouse else 1],
        "death_date": death.isoformat(),
        "result": (f"spouse_and_{group}" if group else "spouse_only") if spouse else group,
        "residuary_estate_cents": estate,
    }
    if spouse:
        out |= {
            "spouse_total_cents": amounts[0],
            "spouse_personal_chattels_cents": chattels,
            "spouse_net_sum_cents": legacy,
            "spouse_share_of_balance_cents": amounts[0] - chattels - legacy,
        }
        if group:
            out["interest_note"] = (
                f"Not included: interest on the net sum of HK${net_sum // 100:,} from the death until it is paid, at the rate "
                "set for s. 49(1)(b) of Cap. 4. It is paid before the balance is divided, primarily out of income (s. 4(12))."
            )
    out["shares"] = [
        {"beneficiary": who, **({"id": key, "vested": family.people[key]["vested"]} if key is not None else {}),
         "amount_cents": n}
        for (who, key, _), n in zip(entitled, amounts, strict=True)
    ]
    taking = {key for _, key, _ in entitled}
    out["relatives_not_taking"] = [key for key in family.people if key not in taking]
    out["rounding_note"] = "Shares are rounded down to a cent. Cents left over go one each, in the order listed. A convention."
    out["scope_note"] = (
        "Correct only if nobody also inherits under the intestacy law of another place (s. 8A), and neither the spouse nor issue "
        "take under a will (s. 8), as entered. If there is a will, its terms come first. Not covered: movables if the deceased was "
        "domiciled elsewhere, land outside Hong Kong, claims under Cap. 481, and the spouse's right to acquire the home (Sch. 2)."
    )
    return out, notes


def _small_estate(args: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    facts = load_fact_json(FACT_FILE)
    death = _death(args, facts)
    value = req_int(args, "estate_value_cents", max_val=MAX_CENTS)
    money_only = req_bool(args, "money_only", default=False)
    for_others = req_bool(args, "held_property_for_others", default=False)
    reasons = [reason for reason, applies in (
        ("died_before_2006_02_11", death.isoformat() < facts["confirmation_notice_from"]),
        ("not_money_only", not money_only),
        ("over_50000", value > facts["confirmation_notice_max_cents"]),
        ("held_property_for_others", for_others),
    ) if applies]
    return {
        "rule_id": "cap10.small_estate",
        "section": "15 and 60K",
        "death_date": death.isoformat(),
        "estate_value_cents": value,
        "confirmation_notice_possible": not reasons,
        "confirmation_notice_barred_by": reasons,
        "summary_administration_possible": value <= facts["summary_administration_max_cents"],
        "confirmation_notice_note": "s. 60K. The Secretary for Home and Youth Affairs may issue it on an affidavit by the "
                                    "executor or the person with the first right to administer the estate.",
        "summary_administration_note": "s. 15. The Official Administrator may act if, in their opinion, the whole estate does "
                                       "not exceed HK$150,000. The section does not limit this to money.",
        "scope_note": "Both are discretionary. If neither is used, a grant of representation is normally needed.",
    }, []


_EVALUATORS = {"distribution": _distribution, "small_estate": _small_estate}


def handle_hk_intestacy_probate_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes = _EVALUATORS[mode](arguments)
    tier = "tier1_official_vectors" if notes else "tier3_lean4_proved"
    theorems = [] if notes else list(DISTRIBUTION_LEAN_THEOREMS if mode == "distribution" else SMALL_ESTATE_LEAN_THEOREMS)
    return {
        "ok": True, "mode": mode,
        "verification_tier": tier,
        **({"lean_theorems": theorems} if theorems else {}),
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_intestacy_probate_eval}
