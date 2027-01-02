"""Clean-room Cap. 623 Contracts (Rights of Third Parties) Ordinance evaluator.

Covers:
- Cap. 623 s. 3(1) commencement cutoff (2016-01-01; Ord. No. 17 of 2014; L.N. 118 of 2015)
- Cap. 623 s. 3(2)(a)-(h) excluded contract classes:
  * (a) bills of exchange, promissory notes & negotiable instruments (Cap. 19 ss. 3 & 89)
  * (b) deeds of mutual covenant (Cap. 344 s. 2)
  * (c) covenants relating to land
  * (d) sea carriage contracts (Cap. 440), subject to s. 3(3) exclusion/limitation carve-out
  * (e) air carriage of goods contracts (Cap. 500; no s. 3(3) carve-out)
  * (f) letters of credit
  * (g) company articles under seal (Cap. 622 s. 86)
  * (h) OFC instrument of incorporation (Cap. 571 s. 112L; added 2018-07-30 via Ord. No. 16 of 2016 s. 47, L.N. 96 of 2018)
- Cap. 623 s. 3(4) employment contracts (Cap. 57 s. 2(1)): no third-party enforcement against an employee
- Cap. 623 s. 4 enforceability conditions:
  * s. 4(1)(a) express provision vs s. 4(1)(b) purported benefit
  * s. 4(2) express identification by name, class, or description
  * s. 4(3) construction rebuttal (applies only to s. 4(1)(b), not s. 4(1)(a))
  * s. 4(4) subject to other relevant contract terms
  * s. 4(5) consideration not required
  * s. 4(6) existence at contract formation not required
- Cap. 623 s. 5 remedy parity when enforceable
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap623_contracts_third_party_rights.json"
RULE_ID = "contracts.cap623.third_party_rights"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = (
    "enforceability_eval",
    "exclusion_schedule_check",
)

CONTRACT_CLASSES = (
    "negotiable_instrument",
    "deed_of_mutual_covenant",
    "land_covenant",
    "sea_carriage_cap440",
    "air_carriage_cap500",
    "letter_of_credit",
    "company_articles_cap622_s86",
    "ofc_instrument_cap571_s112l",
    "employment_contract",
    "general_commercial",
)

TERM_KINDS = (
    "positive_benefit",
    "exclusion_or_limitation",
)

ENFORCEMENT_TARGETS = (
    "employee",
    "employer",
)

IDENTIFIED_BY = (
    "name",
    "class",
    "description",
    "not_identified",
)

_UNCONDITIONAL_EXCLUDED_CLASSES = frozenset(
    {
        "negotiable_instrument",
        "deed_of_mutual_covenant",
        "land_covenant",
        "air_carriage_cap500",
        "letter_of_credit",
        "company_articles_cap622_s86",
    }
)

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap623_commencement": "2016-01-01",
    "cap623_s3_2_h_ofc_commencement": "2018-07-30",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_1_pre_commencement_always_barred",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_unconditional_exclusions_always_barred",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_3_sea_carriage_asymmetry",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_e_air_carriage_no_s3_3_carveout",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_4_employment_target_asymmetry",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s3_2_h_ofc_date_cutoff",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_3_rebuttal_cannot_block_express_limb_a",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_5_s4_6_consideration_and_existence_immaterial",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_2_unidentified_always_denied",
    "HKRules.Rules.Cap623.ContractsThirdPartyRights.s4_4_other_term_bar_always_denied",
)

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "enforceability_eval": frozenset(
        {
            "mode",
            "contract_entered_date",
            "contract_class",
            "term_kind",
            "enforcement_target",
            "expressly_allows_enforcement",
            "purports_to_confer_benefit",
            "third_party_identified_by",
            "intent_rebutted_by_construction",
            "barred_by_other_term",
            "third_party_gave_consideration",
            "third_party_existed_at_formation",
        }
    ),
    "exclusion_schedule_check": frozenset(
        {
            "mode",
            "contract_entered_date",
            "contract_class",
            "term_kind",
            "enforcement_target",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap623_third_party_rights_eval",
        "description": (
            "Evaluates Hong Kong Cap. 623 Contracts (Rights of Third Parties) Ordinance "
            "commencement cutoff (2016-01-01, L.N. 118 of 2015), s. 3(2)(a)-(h) excluded "
            "contract classes (incl. Cap. 622 s. 86 articles, Cap. 571 s. 112L OFC instrument "
            "from 2018-07-30, s. 3(3) Cap. 440 sea-carriage exemption carve-out, and s. 3(4) "
            "employment-against-employee bar), and s. 4 enforceability conditions (limbs (a)/(b), "
            "s. 4(2) identification, s. 4(3) construction rebuttal, s. 4(4) other-term bar, "
            "s. 4(5) consideration & s. 4(6) existence immateriality) with exact integer routing."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode", "contract_entered_date", "contract_class"],
            "properties": {
                "mode": {"type": "string", "enum": list(MODES)},
                "contract_entered_date": {
                    "type": "string",
                    "description": "Canonical ISO date YYYY-MM-DD when the contract was entered into.",
                },
                "contract_class": {"type": "string", "enum": list(CONTRACT_CLASSES)},
                "term_kind": {"type": "string", "enum": list(TERM_KINDS)},
                "enforcement_target": {
                    "type": "string",
                    "enum": list(ENFORCEMENT_TARGETS),
                    "description": "Required iff contract_class='employment_contract'; forbidden otherwise.",
                },
                "expressly_allows_enforcement": {"type": "boolean"},
                "purports_to_confer_benefit": {"type": "boolean"},
                "third_party_identified_by": {"type": "string", "enum": list(IDENTIFIED_BY)},
                "intent_rebutted_by_construction": {"type": "boolean"},
                "barred_by_other_term": {"type": "boolean"},
                "third_party_gave_consideration": {"type": "boolean"},
                "third_party_existed_at_formation": {"type": "boolean"},
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a canonical YYYY-MM-DD string")
    if len(raw) != 10 or not _CANONICAL_ISO_RE.fullmatch(raw):
        raise ValueError(f"{field} must match canonical YYYY-MM-DD without whitespace")
    d = req_iso_date(raw, field)
    if isinstance(d, str):
        d = dt.date.fromisoformat(d)
    if not (1900 <= d.year <= 2100):
        raise ValueError(f"{field} year must be within 1900..2100")
    return d


def _req_strict_bool(arguments: dict[str, Any], field: str) -> bool:
    if field not in arguments or arguments[field] is None:
        raise ValueError(f"{field} is required")
    return req_bool(arguments, field, default=False)


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    for key, val in arguments.items():
        if val is None:
            raise ValueError(f"Field '{key}' cannot be null.")
    cross_mode = sorted(set(arguments.keys()) - _ALLOWED_BY_MODE[mode])
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _base_result(
    *,
    mode: str,
    contract_entered_date: dt.date,
    contract_class: str,
    term_kind: str | None,
    enforcement_target: str | None,
    regime_applied: str,
    statutory_citation: str,
    ofc_s3_2_h_in_force: bool,
) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": regime_applied,
        "mode": mode,
        "contract_entered_date": contract_entered_date.isoformat(),
        "contract_class": contract_class,
        "term_kind": term_kind,
        "enforcement_target": enforcement_target,
        "statutory_citation": statutory_citation,
        "cap623_applies": None,
        "statutory_exclusion_applies": None,
        "s3_3_carveout_applied": None,
        "ofc_s3_2_h_in_force": ofc_s3_2_h_in_force,
        "s4_1_a_satisfied": None,
        "s4_1_b_satisfied": None,
        "s4_2_identified": None,
        "s4_3_rebuttal_applied": None,
        "s4_4_barred": None,
        "consideration_required": None,
        "existence_at_formation_required": None,
        "third_party_gave_consideration": None,
        "third_party_existed_at_formation": None,
        "enforcement_permitted": None,
        "enforcement_basis": None,
        "denial_reason": None,
        "remedy_parity_s5": None,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _route_section3(
    *,
    entered_date: dt.date,
    contract_class: str,
    term_kind: str | None,
    enforcement_target: str | None,
    commencement: dt.date,
    ofc_commencement: dt.date,
    class_cites: dict[str, str],
    outcome_cites: dict[str, str],
) -> tuple[str, bool, bool, bool, bool, str | None, str]:
    """Return `(regime, ofc_in_force, cap623_applies, excluded, s3_3_carveout, denial_reason, citation)`."""
    ofc_in_force = entered_date >= ofc_commencement
    if entered_date < commencement:
        return (
            "pre_cap623_common_law_privity",
            ofc_in_force,
            False,
            False,
            False,
            "pre_commencement_common_law_privity",
            outcome_cites["pre_commencement_s3_1"],
        )

    regime = "cap623_post_2018_07_30" if ofc_in_force else "cap623_2016_to_2018_pre_ofc"

    if contract_class in _UNCONDITIONAL_EXCLUDED_CLASSES:
        return (
            regime,
            ofc_in_force,
            False,
            True,
            False,
            f"excluded_{contract_class}",
            class_cites[contract_class],
        )

    if contract_class == "sea_carriage_cap440":
        if term_kind == "exclusion_or_limitation":
            return (
                regime,
                ofc_in_force,
                True,
                False,
                True,
                None,
                outcome_cites["s3_3_sea_carriage_exemption"],
            )
        return (
            regime,
            ofc_in_force,
            False,
            True,
            False,
            "excluded_sea_carriage_positive_benefit",
            class_cites[contract_class],
        )

    if contract_class == "ofc_instrument_cap571_s112l":
        return (
            regime,
            ofc_in_force,
            False,
            True,
            False,
            "excluded_ofc_instrument_cap571_s112l",
            class_cites[contract_class],
        )

    if contract_class == "employment_contract":
        if enforcement_target == "employee":
            return (
                regime,
                ofc_in_force,
                False,
                True,
                False,
                "excluded_employment_against_employee",
                class_cites[contract_class],
            )
        return (
            regime,
            ofc_in_force,
            True,
            False,
            False,
            None,
            outcome_cites["s3_4_employment_vs_employer"],
        )

    return (
        regime,
        ofc_in_force,
        True,
        False,
        False,
        None,
        class_cites[contract_class],
    )


def eval_cap623_third_party_rights(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    if "mode" in arguments and arguments["mode"] is None:
        raise ValueError("Field 'mode' cannot be null.")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    entered_date = _parse_strict_iso(arguments.get("contract_entered_date"), "contract_entered_date")
    contract_class = req_enum(arguments, "contract_class", CONTRACT_CLASSES)

    target_present = "enforcement_target" in arguments
    if contract_class == "employment_contract":
        enforcement_target: str | None = req_enum(arguments, "enforcement_target", ENFORCEMENT_TARGETS)
    else:
        if target_present:
            raise ValueError("enforcement_target is only valid for contract_class='employment_contract'")
        enforcement_target = None

    term_kind_present = "term_kind" in arguments
    if mode == "enforceability_eval" or contract_class == "sea_carriage_cap440" or term_kind_present:
        term_kind: str | None = req_enum(arguments, "term_kind", TERM_KINDS)
    else:
        term_kind = None

    facts = load_fact_json(FACT_FILE)
    commencement = dt.date.fromisoformat(str(facts["cutoffs"]["cap623_commencement"]))
    ofc_commencement = dt.date.fromisoformat(str(facts["cutoffs"]["cap623_s3_2_h_ofc_commencement"]))
    if contract_class == "ofc_instrument_cap571_s112l" and entered_date < ofc_commencement:
        raise ValueError(
            f"contract_entered_date must be >= {ofc_commencement.isoformat()} "
            "(Cap. 571 Pt. IVA s. 112L OFC & Cap. 623 s. 3(2)(h) commenced simultaneously via L.N. 96 of 2018)."
        )
    class_cites: dict[str, str] = {str(k): str(v) for k, v in facts["excluded_class_citations"].items()}
    outcome_cites: dict[str, str] = {str(k): str(v) for k, v in facts["outcome_citations"].items()}

    regime, ofc_in_force, cap623_applies, excluded, s3_3_carveout, s3_denial, s3_citation = _route_section3(
        entered_date=entered_date,
        contract_class=contract_class,
        term_kind=term_kind,
        enforcement_target=enforcement_target,
        commencement=commencement,
        ofc_commencement=ofc_commencement,
        class_cites=class_cites,
        outcome_cites=outcome_cites,
    )

    if mode == "exclusion_schedule_check":
        res = _base_result(
            mode=mode,
            contract_entered_date=entered_date,
            contract_class=contract_class,
            term_kind=term_kind,
            enforcement_target=enforcement_target,
            regime_applied=regime,
            statutory_citation=s3_citation,
            ofc_s3_2_h_in_force=ofc_in_force,
        )
        res["cap623_applies"] = cap623_applies
        res["statutory_exclusion_applies"] = excluded
        res["s3_3_carveout_applied"] = s3_3_carveout
        res["denial_reason"] = s3_denial
        return res

    expressly_allows = _req_strict_bool(arguments, "expressly_allows_enforcement")
    purports_benefit = _req_strict_bool(arguments, "purports_to_confer_benefit")
    identified_by = req_enum(arguments, "third_party_identified_by", IDENTIFIED_BY)
    intent_rebutted = _req_strict_bool(arguments, "intent_rebutted_by_construction")
    barred_other = _req_strict_bool(arguments, "barred_by_other_term")
    gave_consideration = _req_strict_bool(arguments, "third_party_gave_consideration")
    existed_at_formation = _req_strict_bool(arguments, "third_party_existed_at_formation")

    res = _base_result(
        mode=mode,
        contract_entered_date=entered_date,
        contract_class=contract_class,
        term_kind=term_kind,
        enforcement_target=enforcement_target,
        regime_applied=regime,
        statutory_citation=s3_citation,
        ofc_s3_2_h_in_force=ofc_in_force,
    )
    res["cap623_applies"] = cap623_applies
    res["statutory_exclusion_applies"] = excluded
    res["s3_3_carveout_applied"] = s3_3_carveout
    res["third_party_gave_consideration"] = gave_consideration
    res["third_party_existed_at_formation"] = existed_at_formation

    if not cap623_applies:
        res["enforcement_permitted"] = False
        res["denial_reason"] = s3_denial
        res["remedy_parity_s5"] = False
        return res

    s4_1_a_ok = expressly_allows
    s4_3_rebuttal = purports_benefit and intent_rebutted
    s4_1_b_ok = purports_benefit and (not intent_rebutted)
    s4_2_ok = identified_by != "not_identified"

    res["s4_1_a_satisfied"] = s4_1_a_ok
    res["s4_1_b_satisfied"] = s4_1_b_ok
    res["s4_2_identified"] = s4_2_ok
    res["s4_3_rebuttal_applied"] = s4_3_rebuttal
    res["s4_4_barred"] = barred_other
    res["consideration_required"] = False
    res["existence_at_formation_required"] = False

    if not s4_1_a_ok and not purports_benefit:
        res["enforcement_permitted"] = False
        res["denial_reason"] = "s4_1_neither_express_nor_benefit"
        res["statutory_citation"] = outcome_cites["s4_1_neither"]
        res["remedy_parity_s5"] = False
        return res

    if not s4_1_a_ok and s4_3_rebuttal:
        res["enforcement_permitted"] = False
        res["denial_reason"] = "s4_3_rebutted_by_construction"
        res["statutory_citation"] = outcome_cites["s4_3_rebutted"]
        res["remedy_parity_s5"] = False
        return res

    if not s4_2_ok:
        res["enforcement_permitted"] = False
        res["denial_reason"] = "s4_2_third_party_not_expressly_identified"
        res["statutory_citation"] = outcome_cites["s4_2_unidentified"]
        res["remedy_parity_s5"] = False
        return res

    if barred_other:
        res["enforcement_permitted"] = False
        res["denial_reason"] = "s4_4_barred_by_other_contract_term"
        res["statutory_citation"] = outcome_cites["s4_4_contract_term_bar"]
        res["remedy_parity_s5"] = False
        return res

    res["enforcement_permitted"] = True
    res["enforcement_basis"] = "s4_1_a_express" if s4_1_a_ok else "s4_1_b_purported_benefit"
    res["remedy_parity_s5"] = True
    if contract_class in ("sea_carriage_cap440", "employment_contract"):
        res["statutory_citation"] = s3_citation
    elif s4_1_a_ok:
        res["statutory_citation"] = outcome_cites["s4_1_a_express"]
    else:
        res["statutory_citation"] = outcome_cites["s4_1_b_benefit"]
    return res


HANDLERS = {
    "hk_cap623_third_party_rights_eval": eval_cap623_third_party_rights,
}
