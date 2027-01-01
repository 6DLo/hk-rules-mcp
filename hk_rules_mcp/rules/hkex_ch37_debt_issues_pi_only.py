"""Clean-room HKEX Main Board Listing Rules Chapter 37 debt issues to professional investors evaluator (?packs=securities)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_enum, req_int, req_iso_date

PACK = "securities"
FACT_FILE = "facts/hkex_ch37_debt_issues_pi_only.json"
RULE_ID = "hkex.mb_lr_ch37_debt_issues_pi_only"
TOOL = "hk_hkex_ch37_debt_eval"
VERIFICATION_TIER = "tier3_lean4_proved"

ENTITY_TYPES = (
    "state",
    "supranational",
    "central_state_corp",
    "regional_state_corp",
    "equity_listed_hkex",
    "abs_spv",
    "hkex_listed_reit_recourse",
    "corporate",
)
GUARANTEED_ISSUER_ENTITY_TYPES = (
    "central_state_corp",
    "regional_state_corp",
    "equity_listed_hkex",
    "abs_spv",
    "hkex_listed_reit_recourse",
    "corporate",
)
GUARANTOR_ENTITY_TYPES = (
    "state",
    "supranational",
    "central_state_corp",
    "regional_state_corp",
    "equity_listed_hkex",
    "hkex_listed_reit_recourse",
    "corporate",
)
ISSUE_STRUCTURES = ("standalone", "guaranteed")
ISSUE_KINDS = ("standard_listed", "tap_issue", "unlisted_mtn_drawdown")

MAX_AMOUNT_CENTS = 10_000_000_000_000_000
MAX_AUDITED_YEARS = 100

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ch37_2020_overhaul": "2020-11-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.pre_overhaul_has_zero_min_issue_size",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.post_overhaul_standard_enforces_100m_issue_size",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.tap_and_unlisted_mtn_exempt_from_issue_size",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.regional_state_corp_exempt_iff_pre_overhaul",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.always_exempt_entities_exempt_across_regimes",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.post_overhaul_raises_min_net_assets_10x",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.denomination_below_500k_always_ineligible",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.ineligible_if_not_pi_or_transferable_or_authorized",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.guaranteed_requires_wholly_owned_and_unconditional",
    "HKRules.Rules.HKEX.Ch37DebtIssuesPiOnly.eligible_iff_failure_reasons_empty",
)

_COMMON_KEYS = frozenset(
    {
        "listing_date",
        "entity_type",
        "issue_structure",
        "issue_kind",
        "issue_size_cents",
        "min_denomination_cents",
        "freely_transferable",
        "duly_authorized",
        "professional_investors_only",
        "latest_audited_fy_end_date",
    }
)
_STANDALONE_ONLY_KEYS = frozenset({"issuer_net_assets_cents", "issuer_audited_years"})
_GUARANTEED_ONLY_KEYS = frozenset(
    {
        "guarantor_entity_type",
        "guarantor_wholly_owns_issuer",
        "guarantor_unconditional_guarantee",
        "guarantor_net_assets_cents",
        "guarantor_audited_years",
    }
)
_ALLOWED_KEYS = _COMMON_KEYS | _STANDALONE_ONLY_KEYS | _GUARANTEED_ONLY_KEYS

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Evaluates HKEX Main Board Listing Rules Chapter 37 (Debt Issues to Professional Investors Only) "
            "eligibility gates (MB LR 37.03-37.10, Rule 1.01) using exact integer HKD cents (0 floats). "
            "Routes the 2020-11-01 overhaul cutoff: minimum net assets HK$100M pre-overhaul vs HK$1B post-overhaul "
            "(MB LR 37.05), 2-year audited accounts (MB LR 37.06), HK$500k minimum denomination and free transferability "
            "(MB LR 37.09), HK$100M minimum issue size post-overhaul excluding tap issues and unlisted MTN drawdowns "
            "(MB LR 37.09A), due authorization (MB LR 37.10), State / Supranational / central vs regional State corporation "
            "/ HKEX-listed / ABS SPV / HKEX-listed REIT recourse exemptions (unlisted REITs use 'corporate'), and "
            "MB LR 37.08 guaranteed-issue qualification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "listing_date": {
                    "type": "string",
                    "description": "Listing date in canonical YYYY-MM-DD format (1900..2100); routes 2020-11-01 overhaul.",
                },
                "entity_type": {
                    "type": "string",
                    "enum": list(ENTITY_TYPES),
                    "description": (
                        "Issuer entity category. 'hkex_listed_reit_recourse' covers recourse to an HKEX-listed REIT only "
                        "(unlisted REITs must use 'corporate' and pass MB LR 37.05/37.06). In 'guaranteed' mode, sovereign "
                        "'state' and 'supranational' are rejected because MB LR 37.08 applies to a wholly-owned body corporate issuer."
                    ),
                },
                "issue_structure": {
                    "type": "string",
                    "enum": list(ISSUE_STRUCTURES),
                    "description": (
                        "'standalone' (rejects guarantor_* keys) or 'guaranteed' under MB LR 37.08 "
                        "(rejects issuer_net_assets_cents and issuer_audited_years)."
                    ),
                },
                "issue_kind": {
                    "type": "string",
                    "enum": list(ISSUE_KINDS),
                    "description": (
                        "Debt issue kind: 'standard_listed', 'tap_issue', or 'unlisted_mtn_drawdown' "
                        "(unlisted issuance under a listed MTN programme; exempt from MB LR 37.09A)."
                    ),
                },
                "issue_size_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Principal issue size in integer HKD cents (HK$100M = 10000000000).",
                },
                "min_denomination_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Minimum denomination per security in integer HKD cents (HK$500k = 50000000).",
                },
                "freely_transferable": {
                    "type": "boolean",
                    "description": "Required: whether the debt securities are freely transferable (MB LR 37.09).",
                },
                "duly_authorized": {
                    "type": "boolean",
                    "description": "Required: whether issuance is duly authorized (MB LR 37.10).",
                },
                "professional_investors_only": {
                    "type": "boolean",
                    "description": "Required: whether offering is restricted exclusively to professional investors.",
                },
                "latest_audited_fy_end_date": {
                    "type": "string",
                    "description": (
                        "Optional latest audited financial year-end date (YYYY-MM-DD). Checks chronological "
                        "consistency (<= listing_date) only; does not evaluate accounts staleness under MB LR 37.06."
                    ),
                },
                "issuer_net_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Standalone mode only: issuer net assets in integer HKD cents (required if non-exempt).",
                },
                "issuer_audited_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AUDITED_YEARS,
                    "description": "Standalone mode only: issuer audited financial years (required if non-exempt).",
                },
                "guarantor_entity_type": {
                    "type": "string",
                    "enum": list(GUARANTOR_ENTITY_TYPES),
                    "description": "Guaranteed mode only (required): guarantor entity category (MB LR 37.08).",
                },
                "guarantor_wholly_owns_issuer": {
                    "type": "boolean",
                    "description": "Guaranteed mode only (required): whether guarantor wholly owns the issuer.",
                },
                "guarantor_unconditional_guarantee": {
                    "type": "boolean",
                    "description": "Guaranteed mode only (required): whether the guarantee is unconditional.",
                },
                "guarantor_net_assets_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "description": "Guaranteed mode only: guarantor net assets in integer HKD cents (required if non-exempt).",
                },
                "guarantor_audited_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AUDITED_YEARS,
                    "description": "Guaranteed mode only: guarantor audited financial years (required if non-exempt).",
                },
            },
            "required": [
                "listing_date",
                "entity_type",
                "issue_structure",
                "issue_kind",
                "issue_size_cents",
                "min_denomination_cents",
                "freely_transferable",
                "duly_authorized",
                "professional_investors_only",
            ],
            "additionalProperties": False,
        },
    }
]


def _req_canonical_iso_date(arguments: dict[str, Any], key: str) -> str:
    raw = arguments.get(key)
    if not isinstance(raw, str):
        raise ValueError(f"Field '{key}' must be a canonical YYYY-MM-DD string.")
    if raw != raw.strip():
        raise ValueError(f"Field '{key}' must not contain leading or trailing whitespace.")
    parsed = req_iso_date(raw, key)
    if parsed.year < 1900 or parsed.year > 2100:
        raise ValueError(f"Field '{key}' year must be within 1900..2100.")
    iso = parsed.isoformat()
    if raw != iso:
        raise ValueError(f"Field '{key}' must use canonical YYYY-MM-DD format.")
    return iso


def _req_strict_bool(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field '{key}'.")
    raw = arguments[key]
    if not isinstance(raw, bool):
        raise ValueError(f"Field '{key}' must be a boolean.")
    return raw


def _is_exempt_entity(entity_type: str, regional_state_corp_exempt: bool) -> bool:
    if entity_type in (
        "state",
        "supranational",
        "central_state_corp",
        "equity_listed_hkex",
        "abs_spv",
        "hkex_listed_reit_recourse",
    ):
        return True
    if entity_type == "regional_state_corp":
        return regional_state_corp_exempt
    return False


def handle_hk_hkex_ch37_debt_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unexpected argument(s): {', '.join(unknown)}.")

    facts = load_fact_json(FACT_FILE)
    cutoff = str(facts["overhaul_2020_cutoff"])
    rule_refs = facts["rule_refs"]
    pre_cfg = facts["pre_2020_11_01"]
    post_cfg = facts["post_2020_11_01"]
    common = facts["common"]

    max_amount = int(common["max_amount_cents"])
    max_years = int(common["max_audited_years"])
    min_denom_req = int(common["min_denomination_cents"])
    min_years_req = int(common["min_audited_years"])

    listing_date = _req_canonical_iso_date(arguments, "listing_date")
    latest_fy_end: str | None = None
    if "latest_audited_fy_end_date" in arguments:
        latest_fy_end = _req_canonical_iso_date(arguments, "latest_audited_fy_end_date")
        if latest_fy_end > listing_date:
            raise ValueError("latest_audited_fy_end_date must be on or before listing_date.")

    entity_type = req_enum(arguments, "entity_type", ENTITY_TYPES)
    issue_structure = req_enum(arguments, "issue_structure", ISSUE_STRUCTURES)
    issue_kind = req_enum(arguments, "issue_kind", ISSUE_KINDS)

    issue_size_cents = req_int(arguments, "issue_size_cents", min_val=0, max_val=max_amount)
    min_denomination_cents = req_int(arguments, "min_denomination_cents", min_val=0, max_val=max_amount)
    freely_transferable = _req_strict_bool(arguments, "freely_transferable")
    duly_authorized = _req_strict_bool(arguments, "duly_authorized")
    pi_only = _req_strict_bool(arguments, "professional_investors_only")

    overhaul_in_force = listing_date >= cutoff
    regime = "post_2020_11_01" if overhaul_in_force else "pre_2020_11_01"
    regime_cfg = post_cfg if overhaul_in_force else pre_cfg

    min_net_assets_cents = int(regime_cfg["min_net_assets_cents"])
    base_min_issue_size_cents = int(regime_cfg["min_issue_size_cents"])
    regional_exempt = bool(regime_cfg["regional_state_corp_exempt"])

    issue_size_exempt = (not overhaul_in_force) or (issue_kind != "standard_listed")
    effective_min_issue_size_cents = 0 if issue_size_exempt else base_min_issue_size_cents
    issue_size_met = issue_size_exempt or (issue_size_cents >= effective_min_issue_size_cents)
    denomination_met = min_denomination_cents >= min_denom_req

    issuer_exempt = _is_exempt_entity(entity_type, regional_exempt)

    issuer_net_assets_cents: int | None = None
    issuer_audited_years: int | None = None
    issuer_net_assets_met: bool | None = None
    issuer_audited_years_met: bool | None = None

    guarantor_entity_type: str | None = None
    guarantor_wholly_owns: bool | None = None
    guarantor_unconditional: bool | None = None
    guarantor_exempt: bool | None = None
    guarantor_net_assets_cents: int | None = None
    guarantor_audited_years: int | None = None
    guarantor_net_assets_met: bool | None = None
    guarantor_audited_years_met: bool | None = None
    guarantee_37_08_met: bool | None = None

    failure_reasons: list[str] = []
    if not pi_only:
        failure_reasons.append("not_professional_investors_only")
    if not freely_transferable:
        failure_reasons.append("not_freely_transferable")
    if not duly_authorized:
        failure_reasons.append("not_duly_authorized")
    if not denomination_met:
        failure_reasons.append("denomination_below_500k")
    if not issue_size_met:
        failure_reasons.append("issue_size_below_minimum")

    if issue_structure == "standalone":
        bad_mode_keys = sorted(set(arguments.keys()) & _GUARANTEED_ONLY_KEYS)
        if bad_mode_keys:
            raise ValueError(
                f"Guarantor field(s) not allowed in 'standalone' mode: {', '.join(bad_mode_keys)}."
            )
        if "issuer_net_assets_cents" in arguments:
            issuer_net_assets_cents = req_int(arguments, "issuer_net_assets_cents", min_val=0, max_val=max_amount)
            issuer_net_assets_met = issuer_net_assets_cents >= min_net_assets_cents
        if "issuer_audited_years" in arguments:
            issuer_audited_years = req_int(arguments, "issuer_audited_years", min_val=0, max_val=max_years)
            issuer_audited_years_met = issuer_audited_years >= min_years_req

        financial_tests_applicable = not issuer_exempt
        if financial_tests_applicable:
            if issuer_net_assets_cents is None:
                raise ValueError(
                    "issuer_net_assets_cents is required for non-exempt standalone issuers."
                )
            if issuer_audited_years is None:
                raise ValueError(
                    "issuer_audited_years is required for non-exempt standalone issuers."
                )
            if not issuer_net_assets_met:
                failure_reasons.append("issuer_net_assets_below_minimum")
            if not issuer_audited_years_met:
                failure_reasons.append("issuer_audited_years_below_minimum")
            financial_tests_met = bool(issuer_net_assets_met and issuer_audited_years_met)
        else:
            financial_tests_met = True
    else:
        bad_mode_keys = sorted(set(arguments.keys()) & _STANDALONE_ONLY_KEYS)
        if bad_mode_keys:
            raise ValueError(
                f"Issuer financial field(s) not allowed in 'guaranteed' mode: {', '.join(bad_mode_keys)}."
            )
        if entity_type not in GUARANTEED_ISSUER_ENTITY_TYPES:
            raise ValueError(
                "entity_type cannot be 'state' or 'supranational' in 'guaranteed' mode (MB LR 37.08)."
            )
        if "guarantor_entity_type" not in arguments:
            raise ValueError("guarantor_entity_type is required in 'guaranteed' mode.")
        guarantor_entity_type = req_enum(arguments, "guarantor_entity_type", GUARANTOR_ENTITY_TYPES)
        guarantor_wholly_owns = _req_strict_bool(arguments, "guarantor_wholly_owns_issuer")
        guarantor_unconditional = _req_strict_bool(arguments, "guarantor_unconditional_guarantee")
        guarantor_exempt = _is_exempt_entity(guarantor_entity_type, regional_exempt)

        if "guarantor_net_assets_cents" in arguments:
            guarantor_net_assets_cents = req_int(
                arguments, "guarantor_net_assets_cents", min_val=0, max_val=max_amount
            )
            guarantor_net_assets_met = guarantor_net_assets_cents >= min_net_assets_cents
        if "guarantor_audited_years" in arguments:
            guarantor_audited_years = req_int(
                arguments, "guarantor_audited_years", min_val=0, max_val=max_years
            )
            guarantor_audited_years_met = guarantor_audited_years >= min_years_req

        if not guarantor_wholly_owns:
            failure_reasons.append("guarantor_not_wholly_owning")
        if not guarantor_unconditional:
            failure_reasons.append("guarantee_not_unconditional")

        financial_tests_applicable = not guarantor_exempt
        if financial_tests_applicable:
            if guarantor_net_assets_cents is None:
                raise ValueError(
                    "guarantor_net_assets_cents is required for non-exempt guarantors."
                )
            if guarantor_audited_years is None:
                raise ValueError(
                    "guarantor_audited_years is required for non-exempt guarantors."
                )
            if not guarantor_net_assets_met:
                failure_reasons.append("guarantor_net_assets_below_minimum")
            if not guarantor_audited_years_met:
                failure_reasons.append("guarantor_audited_years_below_minimum")
            financial_tests_met = bool(guarantor_net_assets_met and guarantor_audited_years_met)
        else:
            financial_tests_met = True

        guarantee_37_08_met = guarantor_wholly_owns and guarantor_unconditional and financial_tests_met

    eligible = len(failure_reasons) == 0
    if not eligible:
        eligibility_path = "ineligible"
    elif issue_structure == "standalone":
        eligibility_path = "exempt_entity_standalone" if issuer_exempt else "financial_tests_standalone"
    else:
        eligibility_path = "guaranteed_exempt_guarantor" if guarantor_exempt else "guaranteed_financial_tests"

    applied_rule_refs: list[str] = [
        str(rule_refs["net_assets"]),
        str(rule_refs["audited_accounts"]),
    ]
    if entity_type == "abs_spv":
        applied_rule_refs.append(str(rule_refs["abs_spv"]))
    if issue_structure == "guaranteed":
        applied_rule_refs.append(str(rule_refs["guaranteed_issue"]))
    applied_rule_refs.append(str(rule_refs["denomination"]))
    if overhaul_in_force:
        applied_rule_refs.append(str(rule_refs["min_issue_size"]))
    applied_rule_refs.append(str(rule_refs["authorization"]))

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "listing_date": listing_date,
        "regime": regime,
        "overhaul_2020_in_force": overhaul_in_force,
        "entity_type": entity_type,
        "issue_structure": issue_structure,
        "issue_kind": issue_kind,
        "latest_audited_fy_end_date": latest_fy_end,
        "min_net_assets_cents": min_net_assets_cents,
        "min_issue_size_cents": effective_min_issue_size_cents,
        "min_denomination_cents": min_denom_req,
        "min_audited_years": min_years_req,
        "issue_size_cents": issue_size_cents,
        "min_denomination_input_cents": min_denomination_cents,
        "freely_transferable": freely_transferable,
        "duly_authorized": duly_authorized,
        "professional_investors_only": pi_only,
        "issuer_exempt_from_financial_tests": issuer_exempt,
        "issuer_net_assets_cents": issuer_net_assets_cents,
        "issuer_audited_years": issuer_audited_years,
        "issuer_net_assets_met": issuer_net_assets_met,
        "issuer_audited_years_met": issuer_audited_years_met,
        "guarantor_entity_type": guarantor_entity_type,
        "guarantor_wholly_owns_issuer": guarantor_wholly_owns,
        "guarantor_unconditional_guarantee": guarantor_unconditional,
        "guarantor_exempt_from_financial_tests": guarantor_exempt,
        "guarantor_net_assets_cents": guarantor_net_assets_cents,
        "guarantor_audited_years": guarantor_audited_years,
        "guarantor_net_assets_met": guarantor_net_assets_met,
        "guarantor_audited_years_met": guarantor_audited_years_met,
        "financial_tests_applicable": financial_tests_applicable,
        "financial_tests_met": financial_tests_met,
        "guarantee_37_08_met": guarantee_37_08_met,
        "denomination_met": denomination_met,
        "issue_size_exempt": issue_size_exempt,
        "issue_size_met": issue_size_met,
        "eligible": eligible,
        "eligibility_path": eligibility_path,
        "failure_reasons": failure_reasons,
        "applied_rule_refs": applied_rule_refs,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_hkex_ch37_debt_eval}
