"""Cap. 571 Parts XIII, XIV & XIVA Market Misconduct, s. 307B Inside Info & s. 170 Short Selling."""

from __future__ import annotations

from datetime import date
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "securities"
TOOL = "hk_cap571_market_misconduct_eval"
RULE_ID = "sfo.cap571.market_misconduct_inside_info"
FACT_FILE = "facts/cap571_market_misconduct_inside_info.json"
VERIFICATION_TIER = "tier3_lean4_proved"
STATUTORY_CUTOFFS = {
    "cap571_sfo_commencement": "2003-04-01",
    "cap571_part_xiva_inside_info": "2013-01-01",
    "cap571_s303_criminal_disgorgement": "2015-07-10",
}

CAP571_MM_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.dual_track_simultaneous_never_permitted",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.pre_sfo_commencement_bars_dual_track_and_s170",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s283_bars_mmt_after_criminal",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307_bars_criminal_after_mmt",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s300_fraudulent_device_criminal_only",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s303_indictment_strictly_exceeds_summary",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s303_disgorgement_capped_at_gain_and_no_mmt_fine",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.pre_2015_s300_no_disgorgement",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.part_xiva_pre_2013_not_in_force",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307d_2_safe_harbour_requires_both_confidentiality_limbs",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307d_1_enactment_order_independent_of_confidentiality",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307e_waiver_requires_grant",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_fine_never_exceeds_8m_and_zero_imprisonment",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_non_director_officer_exempt_from_regulatory_fine",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s307n_listed_corp_no_personal_disqualification_or_cold_shoulder",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s170_otc_or_covered_or_exempt_not_prohibited",
    "HKRules.Rules.SFC.MarketMisconductInsideInfo.s170_naked_penalty_exact",
)

_FACTS = load_fact_json(FACT_FILE)
SFO_COMMENCEMENT_DATE = _FACTS["sfo_commencement_date"]
PART_XIVA_EFFECTIVE_DATE = _FACTS["part_xiva_effective_date"]
CRIMINAL_DISGORGEMENT_EFFECTIVE_DATE = _FACTS["criminal_disgorgement_effective_date"]
MIN_DATE = _FACTS["min_date"]
MAX_DATE = _FACTS["max_date"]
MAX_AMOUNT_CENTS = _FACTS["max_amount_cents"]
MODES: tuple[str, ...] = tuple(_FACTS["modes"])
OFFENCE_SECTIONS: dict[str, dict[str, str | None]] = _FACTS["offence_sections"]
OFFENCE_TYPES: tuple[str, ...] = tuple(OFFENCE_SECTIONS.keys())
PRIOR_PROCEEDINGS: tuple[str, ...] = tuple(_FACTS["prior_proceedings"])
DOUBLE_JEOPARDY_BARS: dict[str, str] = _FACTS["double_jeopardy_bars"]
CRIMINAL_PENALTIES_S303: dict[str, dict[str, Any]] = _FACTS["criminal_penalties_s303"]
CONVICTION_MODES: tuple[str, ...] = tuple(CRIMINAL_PENALTIES_S303.keys())
MAX_DISQUALIFICATION_YEARS = _FACTS["max_disqualification_years"]
MAX_COLD_SHOULDER_YEARS = _FACTS["max_cold_shoulder_years"]
PART_XIVA_SANCTION_SECTION = _FACTS["part_xiva_sanction_section"]
PART_XIVA_MAX_FINE_CENTS = _FACTS["part_xiva_max_regulatory_fine_cents"]
PART_XIVA_FINE_EXEMPT_ROLES: frozenset[str] = frozenset(_FACTS["part_xiva_fine_exempt_roles"])
PART_XIVA_CORPORATE_ROLES: frozenset[str] = frozenset(_FACTS["part_xiva_corporate_roles"])
RESPONDENT_ROLES: tuple[str, ...] = tuple(_FACTS["part_xiva_respondent_roles"])
SAFE_HARBOUR_SECTIONS: dict[str, str] = _FACTS["safe_harbour_sections"]
SAFE_HARBOUR_CLAIMS: tuple[str, ...] = ("none", *SAFE_HARBOUR_SECTIONS.keys())
SAFE_HARBOURS_REQ_CONF: frozenset[str] = frozenset(_FACTS["safe_harbours_requiring_confidentiality"])
S170_EXEMPTION_SECTIONS: dict[str, str] = _FACTS["s170_exemption_sections"]
S170_EXEMPTIONS: tuple[str, ...] = ("none", *S170_EXEMPTION_SECTIONS.keys())
S170_PENALTY: dict[str, Any] = _FACTS["s170_penalty"]

_DUAL_KEYS = frozenset({
    "offence_type",
    "prior_proceeding",
    "conviction_mode",
    "estimated_gain_or_loss_avoided_cents",
})
_XIVA_KEYS = frozenset({
    "is_inside_information",
    "safe_harbour_claim",
    "reasonable_precautions_taken",
    "confidentiality_preserved",
    "sfc_waiver_granted",
    "respondent_role",
})
_S170_KEYS = frozenset({
    "on_recognized_stock_market",
    "has_presently_exercisable_right",
    "s170_exemption_claim",
})
_COMMON_KEYS = frozenset({"mode", "event_date"})
_ALLOWED_KEYS = _COMMON_KEYS | _DUAL_KEYS | _XIVA_KEYS | _S170_KEYS

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Cap. 571 Securities and Futures Ordinance market misconduct evaluator covering: "
            "(1) Parts XIII & XIV dual-track Market Misconduct Tribunal (civil) vs. criminal prosecution "
            "(ss. 270/291, 274-278/295-299, criminal-only s. 300), s. 303(1)(a)/(b) penalty ceilings "
            "(HK$10M/10y indictment, HK$1M/3y summary), and s. 283 / s. 307 mutual exclusivity bars; "
            "(2) Part XIVA inside-information disclosure (s. 307B, eff. 2013-01-01), s. 307D / s. 307E safe "
            "harbours, and s. 307N HK$8M regulatory fine ceiling; and (3) s. 170 naked short-selling ban, "
            "s. 170(3)(a)/(e) exemptions, and s. 170(4) Level 6 (HK$100,000) / 2y penalty. Integer HK cents."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: dual_track_misconduct, inside_info_part_xiva, or short_selling_s170.",
                },
                "event_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Event date in strict canonical YYYY-MM-DD format (1900-01-01..2100-12-31).",
                },
                "offence_type": {
                    "type": "string",
                    "enum": list(OFFENCE_TYPES),
                    "description": "Required for dual_track_misconduct: market misconduct or s. 300 fraud offence.",
                },
                "prior_proceeding": {
                    "type": "string",
                    "enum": list(PRIOR_PROCEEDINGS),
                    "default": "none",
                    "description": "For dual_track_misconduct: prior proceeding triggering s. 283 or s. 307 bar.",
                },
                "conviction_mode": {
                    "type": "string",
                    "enum": list(CONVICTION_MODES),
                    "default": "indictment",
                    "description": "For dual_track_misconduct: indictment (s. 303(1)(a)) or summary (s. 303(1)(b)).",
                },
                "estimated_gain_or_loss_avoided_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "For dual_track_misconduct: profit gained or loss avoided in integer HK cents.",
                },
                "is_inside_information": {
                    "type": "boolean",
                    "default": True,
                    "description": "For inside_info_part_xiva: whether information is inside information under s. 307A.",
                },
                "safe_harbour_claim": {
                    "type": "string",
                    "enum": list(SAFE_HARBOUR_CLAIMS),
                    "default": "none",
                    "description": "For inside_info_part_xiva: s. 307D(1) or s. 307D(2)(c)(i)-(iv) (incl. s. 307E waiver, all requiring s. 307D(2)(a)/(b) confidentiality).",
                },
                "reasonable_precautions_taken": {
                    "type": "boolean",
                    "default": False,
                    "description": "For inside_info_part_xiva: s. 307D(2)(a) reasonable precautions for confidentiality.",
                },
                "confidentiality_preserved": {
                    "type": "boolean",
                    "default": False,
                    "description": "For inside_info_part_xiva: s. 307D(2)(b) confidentiality actually preserved.",
                },
                "sfc_waiver_granted": {
                    "type": "boolean",
                    "default": False,
                    "description": "For inside_info_part_xiva: whether SFC granted a s. 307E(1) waiver under s. 307D(2)(c)(iv) (assumes compliance with any s. 307E(2) conditions).",
                },
                "respondent_role": {
                    "type": "string",
                    "enum": list(RESPONDENT_ROLES),
                    "default": "listed_corporation",
                    "description": "For inside_info_part_xiva: listed_corporation, director, chief_executive, or non_director_officer.",
                },
                "on_recognized_stock_market": {
                    "type": "boolean",
                    "default": True,
                    "description": "For short_selling_s170: true if executed at or through a recognized stock market.",
                },
                "has_presently_exercisable_right": {
                    "type": "boolean",
                    "default": False,
                    "description": "For short_selling_s170: true if seller holds an unconditional right to vest securities.",
                },
                "s170_exemption_claim": {
                    "type": "string",
                    "enum": list(S170_EXEMPTIONS),
                    "default": "none",
                    "description": "For short_selling_s170: s. 170(3)(a) good-faith belief or s. 170(3)(e) prescribed rule exemption.",
                },
            },
            "required": ["mode", "event_date"],
            "additionalProperties": False,
        },
    }
]


def _req_canonical_date(raw: Any, field: str) -> date:
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict canonical YYYY-MM-DD string.")
    parsed = req_iso_date(raw, field)
    if raw != parsed.isoformat():
        raise ValueError(f"{field} must be a strict canonical YYYY-MM-DD string without whitespace.")
    if not (MIN_DATE <= raw <= MAX_DATE):
        raise ValueError(f"{field} must be between {MIN_DATE} and {MAX_DATE}.")
    return parsed


def _req_bounded_int(arguments: dict[str, Any], field: str, lo: int, hi: int, default: int) -> int:
    if field not in arguments:
        return default
    val = req_int(arguments, field)
    if val < lo or val > hi:
        raise ValueError(f"{field} must be between {lo} and {hi}.")
    return val


def _base_receipt(mode: str, event_date_iso: str, sfo_in_force: bool, part_xiva_in_force: bool) -> dict[str, Any]:
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": mode,
        "event_date": event_date_iso,
        "sfo_in_force": sfo_in_force,
        "part_xiva_in_force": part_xiva_in_force,
        "mmt_civil_track_exists": False,
        "s283_bars_mmt": False,
        "s307_bars_criminal": False,
        "double_jeopardy_bar_section": None,
        "can_institute_mmt_civil": False,
        "can_institute_criminal": False,
        "criminal_disgorgement_available": False,
        "dual_track_simultaneous_permitted": False,
        "civil_section": None,
        "criminal_section": None,
        "safe_harbour_requires_confidentiality": False,
        "safe_harbour_valid": False,
        "safe_harbour_section": None,
        "s307b_disclosure_required": False,
        "regulatory_fine_eligible": False,
        "s170_applies": False,
        "s170_exempt": False,
        "s170_exemption_section": None,
        "naked_short_sale_prohibited": False,
        "max_criminal_fine_cents": 0,
        "max_imprisonment_months": 0,
        "max_mmt_regulatory_fine_cents": 0,
        "max_disgorgement_cents": 0,
        "max_disqualification_years": 0,
        "max_cold_shoulder_years": 0,
        "penalty_section": None,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(CAP571_MM_LEAN_THEOREMS),
        "fact_provenance": fact_pin_for(FACT_FILE),
    }


def handle_hk_cap571_market_misconduct_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    extra = set(arguments.keys()) - _ALLOWED_KEYS
    if extra:
        raise ValueError(f"Unknown argument(s): {sorted(extra)}")
    mode = req_enum(arguments, "mode", MODES)
    event_date = _req_canonical_date(arguments.get("event_date"), "event_date")
    event_date_iso = event_date.isoformat()
    sfo_in_force = event_date_iso >= SFO_COMMENCEMENT_DATE
    part_xiva_in_force = event_date_iso >= PART_XIVA_EFFECTIVE_DATE

    out = _base_receipt(mode, event_date_iso, sfo_in_force, part_xiva_in_force)

    if mode == "dual_track_misconduct":
        if set(arguments.keys()) & (_XIVA_KEYS | _S170_KEYS):
            raise ValueError("Unexpected non-dual-track arguments for mode=dual_track_misconduct.")
        if "offence_type" not in arguments:
            raise ValueError("offence_type is required for mode=dual_track_misconduct.")
        offence_type = req_enum(arguments, "offence_type", OFFENCE_TYPES)
        prior = req_enum(arguments, "prior_proceeding", PRIOR_PROCEEDINGS, default="none")
        conviction_mode = req_enum(arguments, "conviction_mode", CONVICTION_MODES, default="indictment")
        gain_cents = _req_bounded_int(
            arguments,
            "estimated_gain_or_loss_avoided_cents",
            0,
            MAX_AMOUNT_CENTS,
            0,
        )
        sec_pair = OFFENCE_SECTIONS[offence_type]
        civ_sec = sec_pair["civil"]
        crim_sec = sec_pair["criminal"]
        mmt_exists = sfo_in_force and (civ_sec is not None)
        s283_bar = sfo_in_force and (prior == "part_xiv_criminal")
        s307_bar = sfo_in_force and (prior == "part_xiii_mmt")
        dj_sec = (
            DOUBLE_JEOPARDY_BARS["mmt_after_criminal"]
            if s283_bar
            else DOUBLE_JEOPARDY_BARS["criminal_after_mmt"]
            if s307_bar
            else None
        )
        can_mmt = mmt_exists and (prior == "none")
        can_crim = sfo_in_force and (prior == "none")
        can_either = can_mmt or can_crim
        crim_disg_avail = can_crim and (event_date_iso >= CRIMINAL_DISGORGEMENT_EFFECTIVE_DATE)
        disg_avail = can_mmt or crim_disg_avail
        pen = CRIMINAL_PENALTIES_S303[conviction_mode]
        out.update(
            {
                "mmt_civil_track_exists": mmt_exists,
                "s283_bars_mmt": s283_bar,
                "s307_bars_criminal": s307_bar,
                "double_jeopardy_bar_section": dj_sec,
                "can_institute_mmt_civil": can_mmt,
                "can_institute_criminal": can_crim,
                "criminal_disgorgement_available": crim_disg_avail,
                "civil_section": civ_sec,
                "criminal_section": crim_sec,
                "max_criminal_fine_cents": pen["max_fine_cents"] if can_crim else 0,
                "max_imprisonment_months": pen["max_imprisonment_months"] if can_crim else 0,
                "max_mmt_regulatory_fine_cents": 0,
                "max_disgorgement_cents": gain_cents if disg_avail else 0,
                "max_disqualification_years": MAX_DISQUALIFICATION_YEARS if can_either else 0,
                "max_cold_shoulder_years": MAX_COLD_SHOULDER_YEARS if can_either else 0,
                "penalty_section": pen["section"] if can_crim else None,
            }
        )
        return out

    if mode == "inside_info_part_xiva":
        if set(arguments.keys()) & (_DUAL_KEYS | _S170_KEYS):
            raise ValueError("Unexpected non-Part-XIVA arguments for mode=inside_info_part_xiva.")
        is_inside = req_bool(arguments, "is_inside_information", default=True)
        sh_claim = req_enum(arguments, "safe_harbour_claim", SAFE_HARBOUR_CLAIMS, default="none")
        precautions = req_bool(arguments, "reasonable_precautions_taken", default=False)
        conf_preserved = req_bool(arguments, "confidentiality_preserved", default=False)
        waiver_granted = req_bool(arguments, "sfc_waiver_granted", default=False)
        role = req_enum(arguments, "respondent_role", RESPONDENT_ROLES, default="listed_corporation")

        req_conf = sh_claim in SAFE_HARBOURS_REQ_CONF
        if not part_xiva_in_force or sh_claim == "none":
            sh_valid = False
        elif sh_claim == "enactment_or_court_order_s307d_1":
            sh_valid = True
        elif sh_claim == "sfc_waiver_s307e":
            sh_valid = precautions and conf_preserved and waiver_granted
        else:
            sh_valid = precautions and conf_preserved
        sh_sec = SAFE_HARBOUR_SECTIONS[sh_claim] if sh_valid else None
        disc_req = part_xiva_in_force and is_inside and (not sh_valid)
        fine_elig = disc_req and (role not in PART_XIVA_FINE_EXEMPT_ROLES)
        personal_order = disc_req and (role not in PART_XIVA_CORPORATE_ROLES)
        out.update(
            {
                "safe_harbour_requires_confidentiality": req_conf,
                "safe_harbour_valid": sh_valid,
                "safe_harbour_section": sh_sec,
                "s307b_disclosure_required": disc_req,
                "regulatory_fine_eligible": fine_elig,
                "max_mmt_regulatory_fine_cents": PART_XIVA_MAX_FINE_CENTS if fine_elig else 0,
                "max_disqualification_years": MAX_DISQUALIFICATION_YEARS if personal_order else 0,
                "max_cold_shoulder_years": MAX_COLD_SHOULDER_YEARS if personal_order else 0,
                "penalty_section": PART_XIVA_SANCTION_SECTION if disc_req else None,
            }
        )
        if sh_claim == "sfc_waiver_s307e":
            out["notes"] = "Assumes compliance with any s. 307E(2) waiver conditions."
        return out

    # mode == "short_selling_s170"
    if set(arguments.keys()) & (_DUAL_KEYS | _XIVA_KEYS):
        raise ValueError("Unexpected non-s170 arguments for mode=short_selling_s170.")
    on_market = req_bool(arguments, "on_recognized_stock_market", default=True)
    has_right = req_bool(arguments, "has_presently_exercisable_right", default=False)
    ex_claim = req_enum(arguments, "s170_exemption_claim", S170_EXEMPTIONS, default="none")

    applies = sfo_in_force and on_market
    exempt = applies and (ex_claim != "none")
    ex_sec = S170_EXEMPTION_SECTIONS[ex_claim] if exempt else None
    prohibited = applies and (not has_right) and (not exempt)
    out.update(
        {
            "s170_applies": applies,
            "s170_exempt": exempt,
            "s170_exemption_section": ex_sec,
            "naked_short_sale_prohibited": prohibited,
            "max_criminal_fine_cents": S170_PENALTY["max_fine_cents"] if prohibited else 0,
            "max_imprisonment_months": S170_PENALTY["max_imprisonment_months"] if prohibited else 0,
            "penalty_section": S170_PENALTY["section"] if prohibited else None,
        }
    )
    return out


HANDLERS = {
    TOOL: handle_hk_cap571_market_misconduct_eval,
}
