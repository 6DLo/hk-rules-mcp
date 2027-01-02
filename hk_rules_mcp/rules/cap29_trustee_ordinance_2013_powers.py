"""Clean-room Cap. 29 Trustee Ordinance (2013-12-01 reform) & Cap. 257 Perpetuities evaluator.

Covers:
- Trust Law (Amendment) Ordinance 2013 (Ord. No. 13 of 2013, eff. 2013-12-01) and Companies
  (Amendment) (No. 2) Ordinance 2025 (Ord. No. 14 of 2025 s. 99, eff. 2025-05-23).
- Mode `exemption_clause_s41w`: Cap. 29 s. 41W(1)-(7) statutory control of trustee exemption
  and indemnity clauses for remunerated trustees acting in a professional capacity (s. 41R(1)),
  MPF registered scheme exclusion (s. 41W(2) -> Cap. 485 s. 26), invalidation of clauses covering
  fraud, wilful misconduct, or gross negligence (s. 41W(3)-(4)), ordinary-negligence carve-out,
  common-law irreducible core for fraud, and the exact 1-year transitional grace period for
  pre-2013-12-01 trusts (s. 41W(6)(a)-(b), effective 2014-12-01; acts within 2013-12-01..2014-11-30
  unaffected).
- Mode `duty_of_care_s3a_sch2`: Cap. 29 s. 3A(1)-(4) & Schedule 3 statutory duty of care (higher
  objective business/profession standard, retrospective to trusts whenever created for acts on/after
  2013-12-01, s. 3A(3) instrument exclusion, and s. 3A(4) deed exclusion limited to pre-2013-12-01
  trusts), plus optional Schedule 2 para. 1(a) & para. 7A authorized listed equity gate (pre-2013
  HK$10B + 5/5 cash dividends vs post-2013 HK$5B + 3/5 cash-or-kind dividends + Cap. 571 structured
  product exclusion, and Schedule 3 s. 2 dual duty-of-care obligation).
- Mode `reserved_powers_forced_heirship_s41x_s41y`: Cap. 29 Part 4D s. 41X(1)-(4) settlor
  reserved investment / asset management powers safe harbour (and s. 41X(3) non-revival of trusts
  declared invalid by court before 2013-12-01) and s. 41Y(1)-(4) anti-forced heirship firewall for
  lifetime transfers of movable property (express HK governing law, all trustees qualifying under
  s. 41Y(1)(b) including s. 41Y(1)(b)(iia) re-domiciled companies from 2025-05-23, capacity under
  HK / domicile-nationality / proper law excluding renvoi under s. 41Y(4)).
- Mode `perpetuities_accumulations_cap257`: Cap. 257 ss. 3(1A), 3(2), 3(2A), 3A, 3B, 3C, 6(1)-(2),
  8 & 17 across 1970-03-13 and 2013-12-01 cutoffs, including pre-2013 will execution and pre-2013
  special power of appointment transitional carve-outs staying in Part 3, s. 6(1) 80-year cap &
  s. 6(2) special power restriction, s. 8 wait-and-see, s. 3C non-charitable purpose trust duration
  retention, and s. 3B charitable 21-year accumulation cap with court-order and settlor-death
  exceptions.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
TOOL_NAME = "hk_cap29_trustee_ordinance_eval"
FACT_FILE = "facts/cap29_trustee_ordinance_2013_powers.json"
RULE_ID = "corporate.cap29.trustee_ordinance_2013_powers"
VERIFICATION_TIER = "tier3_lean4_proved"
TIER_STEP_DOWN = "tier1_official_vectors"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap257_original_commencement": "1970-03-13",
    "cap29_cap257_ord13_2013_commencement": "2013-12-01",
    "cap29_s41w_pre2013_grace_expiry": "2014-12-01",
    "cap29_s41y_ord14_2025_redomiciliation": "2025-05-23",
}

MAX_CENTS = 1_000_000_000_000_000  # 10^15 cents = HK$10 trillion

MODES: tuple[str, ...] = (
    "exemption_clause_s41w",
    "duty_of_care_s3a_sch2",
    "reserved_powers_forced_heirship_s41x_s41y",
    "perpetuities_accumulations_cap257",
)

FAULT_LEVELS: tuple[str, ...] = (
    "fraud",
    "wilful_misconduct",
    "gross_negligence",
    "ordinary_negligence_or_innocent_breach",
)

CLAUSE_TYPES: tuple[str, ...] = (
    "exemption_exoneration",
    "indemnity_out_of_trust_property",
    "both_exemption_and_indemnity",
)

POWER_CATEGORIES: tuple[str, ...] = (
    "investment_s4_s5_s7_s11_s12_s41i",
    "agents_nominees_custodians_s41b_g_h_m_n_f",
    "trust_property_powers_s16",
    "insurance_s21",
    "reversionary_valuations_audit_s24",
    "other_non_schedule3_power",
)

RESERVED_POWER_SCOPES: tuple[str, ...] = (
    "none",
    "investment_or_asset_management_only",
    "beyond_investment_or_asset_management",
)

S41Y_TRUSTEE_STATUSES: tuple[str, ...] = (
    "hk_ordinarily_resident_individual",
    "hk_incorporated_or_established_body_corporate",
    "redomiciled_company_cap622_part17a",
    "non_hk_body_corporate_cmc_in_hk",
    "non_qualifying_trustee_present",
)

TRANSFER_TIMINGS: tuple[str, ...] = (
    "lifetime_inter_vivos",
    "testamentary_on_death",
)

PROPERTY_KINDS: tuple[str, ...] = (
    "movable",
    "immovable",
)

INSTRUMENT_KINDS: tuple[str, ...] = (
    "inter_vivos_trust_instrument",
    "will",
    "special_power_appointment",
)

TRUST_CATEGORIES: tuple[str, ...] = (
    "non_charitable_beneficiary_trust",
    "charitable_trust",
    "non_charitable_purpose_trust",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "exemption_clause_s41w": frozenset(
        {
            "mode",
            "trust_created_date",
            "breach_or_action_date",
            "trustee_professional_capacity",
            "trustee_remunerated",
            "is_mpf_registered_scheme",
            "breach_fault_level",
            "clause_type",
        }
    ),
    "duty_of_care_s3a_sch2": frozenset(
        {
            "mode",
            "trust_created_date",
            "action_date",
            "power_category",
            "acting_in_course_of_business_or_profession",
            "has_or_holds_out_special_knowledge",
            "excluded_by_trust_instrument_or_enactment",
            "excluded_by_s3a4_deed",
            "check_schedule2_listed_equity",
            "issuer_market_cap_cents",
            "dividend_years_in_last_5",
            "dividends_all_cash",
            "listed_on_recognized_or_specified_exchange",
            "is_structured_product_cap571",
        }
    ),
    "reserved_powers_forced_heirship_s41x_s41y": frozenset(
        {
            "mode",
            "trust_created_date",
            "evaluation_date",
            "settlor_reserved_power_scope",
            "declared_invalid_by_court_pre_2013",
            "trustee_acted_in_accordance_with_reserved_power",
            "evaluate_s41y_forced_heirship",
            "expressly_governed_by_hk_law",
            "all_trustees_qualifying_status",
            "transfer_timing",
            "property_kind",
            "capacity_under_hk_law",
            "capacity_under_domicile_or_nationality_law",
            "capacity_under_proper_law_of_transfer",
        }
    ),
    "perpetuities_accumulations_cap257": frozenset(
        {
            "mode",
            "instrument_effective_date",
            "instrument_kind",
            "will_execution_date",
            "power_creating_instrument_effective_date",
            "trust_category",
            "specified_perpetuity_years",
            "creating_instrument_perpetuity_years",
            "has_income_accumulation_clause",
            "accumulation_start_date",
            "proposed_accumulation_years",
            "accumulation_ceases_on_settlor_death",
            "accumulation_by_court_order",
        }
    ),
}

_SCH2_EQUITY_KEYS: tuple[str, ...] = (
    "issuer_market_cap_cents",
    "dividend_years_in_last_5",
    "dividends_all_cash",
    "listed_on_recognized_or_specified_exchange",
    "is_structured_product_cap571",
)

_S41Y_KEYS: tuple[str, ...] = (
    "expressly_governed_by_hk_law",
    "all_trustees_qualifying_status",
    "transfer_timing",
    "property_kind",
    "capacity_under_hk_law",
    "capacity_under_domicile_or_nationality_law",
    "capacity_under_proper_law_of_transfer",
)

_ACCUM_EXTRA_KEYS: tuple[str, ...] = (
    "accumulation_start_date",
    "proposed_accumulation_years",
    "accumulation_ceases_on_settlor_death",
    "accumulation_by_court_order",
)

_S41W_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_scheme_always_excluded",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_wilful_misconduct_void_under_cap485_s26b",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_mpf_gross_negligence_unparameterized_steps_down",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_pre2013_trust_grace_period_immune",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_post2013_trust_immediate_on_or_after_commencement",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_requires_both_professional_and_remunerated",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_ordinary_negligence_never_invalidated_by_s41w",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41w_fraud_always_invalid_overall",
)

_S3A_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a_pre2013_act_never_triggers_statutory_duty",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a_non_schedule3_power_never_triggers_statutory_duty",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s3a4_deed_only_effective_for_pre2013_trusts",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.sch2_post2013_structured_product_always_excluded",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.sch2_post2013_equity_monotone_in_market_cap_and_dividends",
)

_S41XY_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41x3_pre2013_invalid_trust_never_revived",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41x_beyond_investment_scope_outside_safe_harbour",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_immovable_or_testamentary_never_protected",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_redomiciled_company_requires_2025_commencement",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.s41y_requires_hk_law_and_capacity",
)

_CAP257_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre2013_will_stays_in_part3_even_if_effective_post2013",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre2013_special_power_stays_in_part3_even_if_exercised_post2013",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_s3c_non_charitable_purpose_trust_never_unlimited",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_charitable_trust_always_permits_unlimited_duration",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_part3_fixed_period_over_80y_invalid",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_s6_2_special_power_cannot_specify_fresh_fixed_period",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_charitable_s3b_caps_accumulation_at_21y_unless_exempt",
    "HKRules.Rules.Cap29.TrusteeOrdinance2013.cap257_pre1970_inter_vivos_no_21y_accumulation_in_gross",
)

_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL_NAME,
        "description": (
            "Evaluate Hong Kong Trustee Ordinance (Cap. 29) & Perpetuities and Accumulations "
            "Ordinance (Cap. 257) as amended by Trust Law (Amendment) Ordinance 2013 (Ord. No. 13 "
            "of 2013, eff. 2013-12-01) and Ord. No. 14 of 2025 s. 99 (eff. 2025-05-23): "
            "(1) exemption_clause_s41w for Cap. 29 s. 41W(1)-(7) exemption/indemnity controls on "
            "remunerated professional trustees, MPF registered scheme carve-out (s. 41W(2)), "
            "fraud/wilful misconduct/gross negligence invalidation, common-law fraud irreducible "
            "core, and the 1-year grace period for pre-2013-12-01 trusts (eff. 2014-12-01); "
            "(2) duty_of_care_s3a_sch2 for Cap. 29 s. 3A & Schedule 3 statutory duty of care "
            "(incl. s. 3A(3)-(4) opt-outs) and Schedule 2 listed-equity authorized investment "
            "thresholds (HK$10B & 5/5 cash pre-2013 vs HK$5B, 3/5 cash/in-kind & para. 7A "
            "structured-product exclusion post-2013); "
            "(3) reserved_powers_forced_heirship_s41x_s41y for Cap. 29 Part 4D s. 41X settlor "
            "reserved investment/asset management powers (and s. 41X(3) non-revival bar) and "
            "s. 41Y anti-forced heirship firewall (incl. s. 41Y(1)(b)(iia) re-domiciled companies "
            "from 2025-05-23); "
            "(4) perpetuities_accumulations_cap257 for Cap. 257 Part 2 abolition (ss. 3A-3C) vs "
            "Part 3 legacy 80-year fixed period (s. 6(1)-(2)), wait-and-see (s. 8), s. 17 "
            "accumulations, pre-2013 will & special-power transitional carve-outs (s. 3(1A)/(2A)), "
            "s. 3C non-charitable purpose trust limits, and s. 3B charitable 21-year accumulation cap."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["mode"],
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": (
                        "Evaluation mode: exemption_clause_s41w, duty_of_care_s3a_sch2, "
                        "reserved_powers_forced_heirship_s41x_s41y, or "
                        "perpetuities_accumulations_cap257. Cross-mode fields are rejected."
                    ),
                },
                "trust_created_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD trust creation date (modes 1, 2, 3).",
                },
                "breach_or_action_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date of alleged breach/act (>= trust_created_date) (exemption_clause_s41w).",
                },
                "trustee_professional_capacity": {
                    "type": "boolean",
                    "description": "Whether trustee acts in a professional capacity under Cap. 29 s. 41R(1) & s. 41W(7) (exemption_clause_s41w).",
                },
                "trustee_remunerated": {
                    "type": "boolean",
                    "description": "Whether trustee receives remuneration for services to/on behalf of the trust under s. 41W(1)(b) (exemption_clause_s41w).",
                },
                "is_mpf_registered_scheme": {
                    "type": "boolean",
                    "description": "Optional (default false): true if approved trustee of a registered scheme under Cap. 485 excluded by s. 41W(2) (exemption_clause_s41w).",
                },
                "breach_fault_level": {
                    "type": "string",
                    "enum": list(FAULT_LEVELS),
                    "description": "Fault level of breach covered by exemption/indemnity clause (exemption_clause_s41w).",
                },
                "clause_type": {
                    "type": "string",
                    "enum": list(CLAUSE_TYPES),
                    "description": "Type of trust term: exemption/exoneration, indemnity out of trust property, or both (exemption_clause_s41w).",
                },
                "action_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date trustee exercises power (>= trust_created_date) (duty_of_care_s3a_sch2).",
                },
                "power_category": {
                    "type": "string",
                    "enum": list(POWER_CATEGORIES),
                    "description": "Schedule 3 power category or other_non_schedule3_power (duty_of_care_s3a_sch2).",
                },
                "acting_in_course_of_business_or_profession": {
                    "type": "boolean",
                    "description": "Whether trustee acts in the course of a business or profession under s. 3A(1)(b) (duty_of_care_s3a_sch2).",
                },
                "has_or_holds_out_special_knowledge": {
                    "type": "boolean",
                    "description": "Optional (default false): whether trustee has or holds out special knowledge/experience under s. 3A(1)(a) (duty_of_care_s3a_sch2).",
                },
                "excluded_by_trust_instrument_or_enactment": {
                    "type": "boolean",
                    "description": "Optional (default false): whether statutory duty of care is excluded by trust instrument or enactment under s. 3A(3) (duty_of_care_s3a_sch2).",
                },
                "excluded_by_s3a4_deed": {
                    "type": "boolean",
                    "description": "Optional (default false): whether opt-out deed under s. 3A(4) was executed (effective only for trusts created before 2013-12-01) (duty_of_care_s3a_sch2).",
                },
                "check_schedule2_listed_equity": {
                    "type": "boolean",
                    "description": "Optional (default false): evaluate Cap. 29 Schedule 2 para. 1(a) & para. 7A authorized listed equity gate (requires investment power_category) (duty_of_care_s3a_sch2).",
                },
                "issuer_market_cap_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS,
                    "description": "Issuer market capitalization in integer HK cents (required iff check_schedule2_listed_equity=true).",
                },
                "dividend_years_in_last_5": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 5,
                    "description": "Count of the 5 preceding calendar years in which issuer paid a dividend (required iff check_schedule2_listed_equity=true).",
                },
                "dividends_all_cash": {
                    "type": "boolean",
                    "description": "Whether dividends in those years were wholly in cash (required pre-2013; optional in-kind permitted post-2013) (required iff check_schedule2_listed_equity=true).",
                },
                "listed_on_recognized_or_specified_exchange": {
                    "type": "boolean",
                    "description": "Whether shares are listed on a Cap. 571 recognized stock market or specified stock exchange (required iff check_schedule2_listed_equity=true).",
                },
                "is_structured_product_cap571": {
                    "type": "boolean",
                    "description": "Whether instrument is a structured product under Cap. 571 Sch. 1 Pt. 1 s. 1A, excluded post-2013 by Sch. 2 para. 7A (required iff check_schedule2_listed_equity=true).",
                },
                "evaluation_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD evaluation date (>= trust_created_date) (reserved_powers_forced_heirship_s41x_s41y).",
                },
                "settlor_reserved_power_scope": {
                    "type": "string",
                    "enum": list(RESERVED_POWER_SCOPES),
                    "description": "Scope of settlor's reserved powers under s. 41X (reserved_powers_forced_heirship_s41x_s41y).",
                },
                "declared_invalid_by_court_pre_2013": {
                    "type": "boolean",
                    "description": "Optional (default false): true if a court declared the trust invalid before 2013-12-01 (s. 41X(3) non-revival bar; requires trust_created_date < 2013-12-01) (reserved_powers_forced_heirship_s41x_s41y).",
                },
                "trustee_acted_in_accordance_with_reserved_power": {
                    "type": "boolean",
                    "description": "Optional (default false): true if trustee acted in accordance with settlor's reserved power exercise under s. 41X(2) (reserved_powers_forced_heirship_s41x_s41y).",
                },
                "evaluate_s41y_forced_heirship": {
                    "type": "boolean",
                    "description": "Optional (default false): evaluate Cap. 29 s. 41Y anti-forced heirship firewall (reserved_powers_forced_heirship_s41x_s41y).",
                },
                "expressly_governed_by_hk_law": {
                    "type": "boolean",
                    "description": "Whether trust is expressed to be governed by HK law under s. 41Y(1)(a) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "all_trustees_qualifying_status": {
                    "type": "string",
                    "enum": list(S41Y_TRUSTEE_STATUSES),
                    "description": "Qualifying status of EVERY trustee at all times under s. 41Y(1)(b) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "transfer_timing": {
                    "type": "string",
                    "enum": list(TRANSFER_TIMINGS),
                    "description": "Lifetime inter vivos vs testamentary transfer under s. 41Y(2) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "property_kind": {
                    "type": "string",
                    "enum": list(PROPERTY_KINDS),
                    "description": "Movable vs immovable property under s. 41Y(2)-(3) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "capacity_under_hk_law": {
                    "type": "boolean",
                    "description": "Transferor capacity under HK law excl. choice-of-law rules under s. 41Y(2)(a), (4) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "capacity_under_domicile_or_nationality_law": {
                    "type": "boolean",
                    "description": "Transferor capacity under domicile or nationality law excl. choice-of-law rules under s. 41Y(2)(b), (4) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "capacity_under_proper_law_of_transfer": {
                    "type": "boolean",
                    "description": "Transferor capacity under proper law of transfer excl. choice-of-law rules under s. 41Y(2)(c), (4) (required iff evaluate_s41y_forced_heirship=true).",
                },
                "instrument_effective_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD date instrument takes effect (perpetuities_accumulations_cap257).",
                },
                "instrument_kind": {
                    "type": "string",
                    "enum": list(INSTRUMENT_KINDS),
                    "description": "Type of instrument: inter_vivos_trust_instrument, will, or special_power_appointment (perpetuities_accumulations_cap257).",
                },
                "will_execution_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD execution date of will (<= instrument_effective_date; required iff instrument_kind='will') (perpetuities_accumulations_cap257).",
                },
                "power_creating_instrument_effective_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict YYYY-MM-DD effective date of instrument creating special power (<= instrument_effective_date; required iff instrument_kind='special_power_appointment') (perpetuities_accumulations_cap257).",
                },
                "trust_category": {
                    "type": "string",
                    "enum": list(TRUST_CATEGORIES),
                    "description": "Trust classification: non_charitable_beneficiary_trust, charitable_trust, or non_charitable_purpose_trust (perpetuities_accumulations_cap257).",
                },
                "specified_perpetuity_years": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 999,
                    "description": "Optional fixed perpetuity/duration period in years stated in the instrument (perpetuities_accumulations_cap257).",
                },
                "creating_instrument_perpetuity_years": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 999,
                    "description": "Optional fixed perpetuity period in years stated in the instrument creating the special power (allowed only for special_power_appointment; Cap. 257 s. 6(2)) (perpetuities_accumulations_cap257).",
                },
                "has_income_accumulation_clause": {
                    "type": "boolean",
                    "description": "Optional (default false): whether instrument imposes/confers a duty or power to accumulate income (perpetuities_accumulations_cap257).",
                },
                "accumulation_start_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Optional strict YYYY-MM-DD first day income must/may be accumulated (>= instrument_effective_date; allowed only when has_income_accumulation_clause=true) (perpetuities_accumulations_cap257).",
                },
                "proposed_accumulation_years": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 999,
                    "description": "Optional proposed accumulation duration in years (allowed only when has_income_accumulation_clause=true) (perpetuities_accumulations_cap257).",
                },
                "accumulation_ceases_on_settlor_death": {
                    "type": "boolean",
                    "description": "Optional (default false): whether accumulation ceases on settlor's death under Cap. 257 s. 3B(3) / s. 17(1)(a) (allowed only when has_income_accumulation_clause=true) (perpetuities_accumulations_cap257).",
                },
                "accumulation_by_court_order": {
                    "type": "boolean",
                    "description": "Optional (default false): whether accumulation term is under a court order exempt from Cap. 257 s. 3B(1) (allowed only when has_income_accumulation_clause=true) (perpetuities_accumulations_cap257).",
                },
            },
        },
    }
]


def _reject_explicit_nulls(arguments: dict[str, Any]) -> None:
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Omit optional field {k!r} instead of passing null.")


def _reject_unexpected_mode_keys(mode: str, arguments: dict[str, Any]) -> None:
    allowed = _ALLOWED_KEYS_BY_MODE[mode]
    extra = sorted(set(arguments.keys()) - allowed)
    if extra:
        raise ValueError(f"Field(s) {extra!r} are not permitted for mode={mode!r}.")


def _req_canonical_iso_date(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"{field} must be a canonical ASCII YYYY-MM-DD date string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"{field} year {parsed.year} must be between {min_year} and {max_year}.")
    return parsed


def _req_bool_required(arguments: dict[str, Any], key: str) -> bool:
    if key not in arguments:
        raise ValueError(f"Missing required boolean field {key!r}.")
    return req_bool(arguments, key, default=False)


def _inclusive_years_end(d: dt.date, years: int) -> dt.date:
    """Last inclusive day of a period of `years` beginning on `d` (e.g. 2014-01-01 + 21y -> 2034-12-31)."""
    target_year = d.year + years
    if d.month == 2 and d.day == 29 and not calendar.isleap(target_year):
        return dt.date(target_year, 2, 28)
    return dt.date(target_year, d.month, d.day) - dt.timedelta(days=1)


def _eval_exemption_clause_s41w(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    s41w_cfg = facts["s41w_control"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    reform_str = cutoffs["reform_2013_commencement"]
    grace_str = cutoffs["s41w_pre2013_grace_expiry"]
    reform_date = dt.date.fromisoformat(reform_str)
    grace_date = dt.date.fromisoformat(grace_str)
    grace_years = s41w_cfg["pre2013_grace_period_years"]

    trust_created = _req_canonical_iso_date(
        arguments.get("trust_created_date"), "trust_created_date", min_year, max_year
    )
    action_date = _req_canonical_iso_date(
        arguments.get("breach_or_action_date"), "breach_or_action_date", min_year, max_year
    )
    if action_date < trust_created:
        raise ValueError(
            f"breach_or_action_date {action_date.isoformat()} cannot precede "
            f"trust_created_date {trust_created.isoformat()}."
        )

    prof = _req_bool_required(arguments, "trustee_professional_capacity")
    remun = _req_bool_required(arguments, "trustee_remunerated")
    is_mpf = req_bool(arguments, "is_mpf_registered_scheme", default=False)
    fault = req_enum(arguments, "breach_fault_level", FAULT_LEVELS)
    clause_type = req_enum(arguments, "clause_type", CLAUSE_TYPES)

    post_reform_trust = trust_created >= reform_date
    eff_for_trust = reform_date if post_reform_trust else grace_date
    temporally_in_force = action_date >= eff_for_trust

    if action_date < reform_date:
        temporal_regime = "pre_2013_commencement"
    elif not post_reform_trust and action_date < grace_date:
        temporal_regime = "pre_2013_trust_one_year_grace_period"
    elif not post_reform_trust:
        temporal_regime = "pre_2013_trust_post_grace_s41w_active"
    else:
        temporal_regime = "post_2013_trust_s41w_immediate"

    in_scope = (not is_mpf) and prof and remun
    s41w_applies = temporally_in_force and in_scope
    fault_prohibited = fault in ("fraud", "wilful_misconduct", "gross_negligence")
    invalid_s41w = s41w_applies and fault_prohibited
    invalid_common_law_fraud = fault == "fraud"
    mpf_recklessness_unparam = is_mpf and (fault == "gross_negligence")

    invalid_overall: bool | None
    if is_mpf:
        # Cap. 29 s. 41W(2) excludes MPF registered schemes; Cap. 485 s. 26(a)-(b) governs instead
        # (voiding exemption/indemnity for dishonesty or intentional/reckless failure to exercise care).
        if fault in ("fraud", "wilful_misconduct"):
            invalid_overall = True
            reason_code = "excluded_s41w2_void_under_cap485_s26"
        elif fault == "gross_negligence":
            invalid_overall = None
            reason_code = "excluded_s41w2_cap485_s26b_recklessness_boundary_unparameterized"
        else:
            invalid_overall = False
            reason_code = "excluded_s41w2_permitted_under_cap485_s26"
        cite = citations["s41w_mpf_excluded"]
    else:
        invalid_overall = invalid_s41w or invalid_common_law_fraud
        if action_date < reform_date:
            reason_code = "pre_2013_commencement_s41w_not_in_force"
            cite = citations["s41w_pre_commencement"]
        elif (not post_reform_trust) and (action_date < grace_date):
            reason_code = "pre_2013_trust_within_1y_grace_period_s41w_6b"
            cite = citations["s41w_grace_period"]
        elif not in_scope:
            reason_code = "outside_s41w_not_remunerated_professional_trustee"
            cite = citations["s41w_outside_scope"]
        elif invalid_s41w:
            reason_code = "invalid_under_s41w_3_4"
            cite = citations["s41w_active"]
        else:
            reason_code = "permitted_under_s41w_ordinary_negligence_not_prohibited"
            cite = citations["s41w_active"]

    tier = TIER_STEP_DOWN if mpf_recklessness_unparam else VERIFICATION_TIER
    theorems = [] if mpf_recklessness_unparam else list(_S41W_THEOREMS)

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "exemption_clause_s41w",
        "verification_tier": tier,
        "trust_created_date": trust_created.isoformat(),
        "breach_or_action_date": action_date.isoformat(),
        "reform_commencement_date": reform_str,
        "pre2013_grace_period_years": grace_years,
        "s41w_effective_date_for_trust": eff_for_trust.isoformat(),
        "temporal_regime": temporal_regime,
        "s41w_temporally_in_force": temporally_in_force,
        "trustee_professional_capacity": prof,
        "trustee_remunerated": remun,
        "is_mpf_registered_scheme": is_mpf,
        "mpf_carve_out_applies_s41w2": is_mpf,
        "cap485_s26_separate_regime_flag": is_mpf,
        "mpf_s26b_recklessness_unparameterized": mpf_recklessness_unparam,
        "trustee_in_s41w_scope": in_scope,
        "breach_fault_level": fault,
        "clause_type": clause_type,
        "fault_prohibited_by_s41w": fault_prohibited,
        "s41w_applies": s41w_applies,
        "clause_invalid_under_s41w": invalid_s41w,
        "clause_invalid_under_common_law_fraud_core": invalid_common_law_fraud,
        "clause_invalid_overall": invalid_overall,
        "reason_code": reason_code,
        "statutory_citation": cite,
        "lean_theorems": theorems,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_duty_of_care_s3a_sch2(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    sch2 = facts["schedule2_equity"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    max_amount = limits["max_amount_cents"]
    max_div_window = limits["max_dividend_years_window"]
    reform_str = cutoffs["reform_2013_commencement"]
    reform_date = dt.date.fromisoformat(reform_str)

    trust_created = _req_canonical_iso_date(
        arguments.get("trust_created_date"), "trust_created_date", min_year, max_year
    )
    action_date = _req_canonical_iso_date(arguments.get("action_date"), "action_date", min_year, max_year)
    if action_date < trust_created:
        raise ValueError(
            f"action_date {action_date.isoformat()} cannot precede "
            f"trust_created_date {trust_created.isoformat()}."
        )

    power_category = req_enum(arguments, "power_category", POWER_CATEGORIES)
    business_or_prof = _req_bool_required(arguments, "acting_in_course_of_business_or_profession")
    special_knowledge = req_bool(arguments, "has_or_holds_out_special_knowledge", default=False)
    excl_instrument = req_bool(arguments, "excluded_by_trust_instrument_or_enactment", default=False)
    excl_s3a4_deed = req_bool(arguments, "excluded_by_s3a4_deed", default=False)
    check_sch2 = req_bool(arguments, "check_schedule2_listed_equity", default=False)

    if check_sch2:
        if power_category != "investment_s4_s5_s7_s11_s12_s41i":
            raise ValueError(
                "check_schedule2_listed_equity=true requires power_category='investment_s4_s5_s7_s11_s12_s41i'."
            )
        mcap_cents: int | None = req_int(
            arguments, "issuer_market_cap_cents", min_val=0, max_val=max_amount
        )
        div_years: int | None = req_int(
            arguments, "dividend_years_in_last_5", min_val=0, max_val=max_div_window
        )
        div_cash: bool | None = _req_bool_required(arguments, "dividends_all_cash")
        listed: bool | None = _req_bool_required(arguments, "listed_on_recognized_or_specified_exchange")
        is_structured: bool | None = _req_bool_required(arguments, "is_structured_product_cap571")
    else:
        present_sch2 = [k for k in _SCH2_EQUITY_KEYS if k in arguments]
        if present_sch2:
            raise ValueError(
                f"Field(s) {present_sch2!r} require check_schedule2_listed_equity=true."
            )
        mcap_cents = None
        div_years = None
        div_cash = None
        listed = None
        is_structured = None

    post_commencement_act = action_date >= reform_date
    pre_2013_trust = trust_created < reform_date
    power_in_sch3 = power_category != "other_non_schedule3_power"
    s3a4_deed_effective = pre_2013_trust and excl_s3a4_deed
    excluded_validly = excl_instrument or s3a4_deed_effective
    s3a_applies = post_commencement_act and power_in_sch3 and (not excluded_validly)

    if business_or_prof:
        standard_tier = "professional_objective_plus_held_out"
    elif special_knowledge:
        standard_tier = "lay_subjective_special_knowledge"
    else:
        standard_tier = "lay_ordinary_prudent_person"

    if not post_commencement_act:
        s3a_status = "pre_2013_commencement_common_law_applies"
    elif not power_in_sch3:
        s3a_status = "outside_schedule3_common_law_applies"
    elif excl_instrument:
        s3a_status = "excluded_by_trust_instrument_or_enactment_s3a3"
    elif s3a4_deed_effective:
        s3a_status = "excluded_by_pre2013_deed_s3a4"
    else:
        s3a_status = "statutory_duty_of_care_applies_s3a"

    min_mcap = (
        sch2["post2013_min_market_cap_cents"]
        if post_commencement_act
        else sch2["pre2013_min_market_cap_cents"]
    )
    min_div = (
        sch2["post2013_min_dividend_years_of_5"]
        if post_commencement_act
        else sch2["pre2013_min_dividend_years_of_5"]
    )
    cash_only_req = not post_commencement_act
    para7a_excl_in_force = post_commencement_act

    sch2_authorized: bool | None = None
    sch2_failure_reason: str | None = None
    if check_sch2:
        assert (
            mcap_cents is not None
            and div_years is not None
            and div_cash is not None
            and listed is not None
            and is_structured is not None
        )
        if para7a_excl_in_force and is_structured:
            sch2_authorized = False
            sch2_failure_reason = "excluded_structured_product_sch2_para7a"
        elif not listed:
            sch2_authorized = False
            sch2_failure_reason = "not_listed_on_recognized_or_specified_exchange"
        elif mcap_cents < min_mcap:
            sch2_authorized = False
            sch2_failure_reason = "below_min_market_cap_threshold"
        elif div_years < min_div:
            sch2_authorized = False
            sch2_failure_reason = "insufficient_dividend_years_in_last_5"
        elif cash_only_req and (not div_cash):
            sch2_authorized = False
            sch2_failure_reason = "pre2013_cash_only_dividend_required"
        else:
            sch2_authorized = True
            sch2_failure_reason = None

    if check_sch2:
        cite = citations["s3a_sch2_combined"] if post_commencement_act else citations["sch2_pre2013_only"]
    elif not post_commencement_act:
        cite = citations["s3a_pre_commencement"]
    elif not power_in_sch3:
        cite = citations["s3a_non_sch3"]
    else:
        cite = citations["s3a_active"]

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "duty_of_care_s3a_sch2",
        "verification_tier": VERIFICATION_TIER,
        "trust_created_date": trust_created.isoformat(),
        "action_date": action_date.isoformat(),
        "reform_commencement_date": reform_str,
        "power_category": power_category,
        "power_in_schedule3": power_in_sch3,
        "pre2013_trust": pre_2013_trust,
        "post_commencement_act": post_commencement_act,
        "excluded_by_trust_instrument_or_enactment": excl_instrument,
        "excluded_by_s3a4_deed_requested": excl_s3a4_deed,
        "s3a4_deed_effective": s3a4_deed_effective,
        "statutory_duty_of_care_applies": s3a_applies,
        "replaces_common_law_duty_s3a2": s3a_applies,
        "duty_of_care_status": s3a_status,
        "standard_of_care_tier": standard_tier,
        "check_schedule2_listed_equity": check_sch2,
        "sch2_min_market_cap_cents": min_mcap if check_sch2 else None,
        "sch2_min_dividend_years_of_5": min_div if check_sch2 else None,
        "sch2_cash_only_dividend_required": cash_only_req if check_sch2 else None,
        "sch2_para7a_structured_product_exclusion_in_force": para7a_excl_in_force if check_sch2 else None,
        "sch2_listed_equity_authorized": sch2_authorized,
        "sch2_failure_reason": sch2_failure_reason,
        "sch3_s2_s3a_still_required_alongside_sch2": (s3a_applies if check_sch2 else None),
        "statutory_citation": cite,
        "lean_theorems": list(_S3A_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_reserved_powers_forced_heirship(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    reform_str = cutoffs["reform_2013_commencement"]
    redom_str = cutoffs["ord14_2025_redomiciliation_commencement"]
    reform_date = dt.date.fromisoformat(reform_str)
    redom_date = dt.date.fromisoformat(redom_str)

    trust_created = _req_canonical_iso_date(
        arguments.get("trust_created_date"), "trust_created_date", min_year, max_year
    )
    eval_date = _req_canonical_iso_date(
        arguments.get("evaluation_date"), "evaluation_date", min_year, max_year
    )
    if eval_date < trust_created:
        raise ValueError(
            f"evaluation_date {eval_date.isoformat()} cannot precede "
            f"trust_created_date {trust_created.isoformat()}."
        )

    scope = req_enum(arguments, "settlor_reserved_power_scope", RESERVED_POWER_SCOPES)
    declared_invalid_pre2013 = req_bool(arguments, "declared_invalid_by_court_pre_2013", default=False)
    if declared_invalid_pre2013 and trust_created >= reform_date:
        raise ValueError(
            "declared_invalid_by_court_pre_2013=true is chronologically impossible when "
            f"trust_created_date {trust_created.isoformat()} >= {reform_str}."
        )
    acted_in_accordance = req_bool(
        arguments, "trustee_acted_in_accordance_with_reserved_power", default=False
    )
    if acted_in_accordance and scope == "none":
        raise ValueError(
            "trustee_acted_in_accordance_with_reserved_power=true cannot be combined with "
            "settlor_reserved_power_scope='none'."
        )

    eval_s41y = req_bool(arguments, "evaluate_s41y_forced_heirship", default=False)
    if eval_s41y:
        hk_law: bool | None = _req_bool_required(arguments, "expressly_governed_by_hk_law")
        trustee_status: str | None = req_enum(
            arguments, "all_trustees_qualifying_status", S41Y_TRUSTEE_STATUSES
        )
        transfer_timing: str | None = req_enum(arguments, "transfer_timing", TRANSFER_TIMINGS)
        property_kind: str | None = req_enum(arguments, "property_kind", PROPERTY_KINDS)
        cap_hk: bool | None = _req_bool_required(arguments, "capacity_under_hk_law")
        cap_dom: bool | None = _req_bool_required(arguments, "capacity_under_domicile_or_nationality_law")
        cap_prop: bool | None = _req_bool_required(arguments, "capacity_under_proper_law_of_transfer")
    else:
        present_s41y = [k for k in _S41Y_KEYS if k in arguments]
        if present_s41y:
            raise ValueError(
                f"Field(s) {present_s41y!r} require evaluate_s41y_forced_heirship=true."
            )
        hk_law = None
        trustee_status = None
        transfer_timing = None
        property_kind = None
        cap_hk = None
        cap_dom = None
        cap_prop = None

    part4d_in_force = eval_date >= reform_date
    redom_in_force = eval_date >= redom_date

    s41x_revival_barred = part4d_in_force and declared_invalid_pre2013
    s41x_safe_harbour = (
        part4d_in_force
        and (scope == "investment_or_asset_management_only")
        and (not declared_invalid_pre2013)
    )
    s41x_trustee_protected = s41x_safe_harbour and acted_in_accordance

    if not part4d_in_force:
        s41x_status = "pre_2013_commencement_part4d_not_in_force"
    elif declared_invalid_pre2013:
        s41x_status = "revival_barred_by_s41x3_pre2013_court_invalidity"
    elif scope == "none":
        s41x_status = "no_reserved_powers_s41x_not_engaged"
    elif scope == "investment_or_asset_management_only":
        s41x_status = "protected_investment_asset_management_s41x1"
    else:
        s41x_status = "outside_s41x1_scope_beyond_investment_asset_management"

    s41y_trustee_qualifies: bool | None = None
    s41y_has_capacity: bool | None = None
    s41y_firewall_applies: bool | None = None
    s41y_failure_reason: str | None = None
    s41y_renvoi_excluded: bool | None = None

    if eval_s41y:
        assert (
            hk_law is not None
            and trustee_status is not None
            and transfer_timing is not None
            and property_kind is not None
            and cap_hk is not None
            and cap_dom is not None
            and cap_prop is not None
        )
        if trustee_status in (
            "hk_ordinarily_resident_individual",
            "hk_incorporated_or_established_body_corporate",
            "non_hk_body_corporate_cmc_in_hk",
        ):
            s41y_trustee_qualifies = True
        elif trustee_status == "redomiciled_company_cap622_part17a":
            s41y_trustee_qualifies = redom_in_force
        else:
            s41y_trustee_qualifies = False

        s41y_has_capacity = cap_hk or cap_dom or cap_prop
        s41y_renvoi_excluded = part4d_in_force

        if not part4d_in_force:
            s41y_firewall_applies = False
            s41y_failure_reason = "pre_2013_commencement_s41y_not_in_force"
        elif not hk_law:
            s41y_firewall_applies = False
            s41y_failure_reason = "not_expressly_governed_by_hk_law_s41y1a"
        elif not s41y_trustee_qualifies:
            s41y_firewall_applies = False
            if trustee_status == "redomiciled_company_cap622_part17a":
                s41y_failure_reason = "redomiciled_company_requires_ord14_2025_commencement"
            else:
                s41y_failure_reason = "non_qualifying_trustee_s41y1b"
        elif transfer_timing != "lifetime_inter_vivos":
            s41y_firewall_applies = False
            s41y_failure_reason = "testamentary_transfer_excluded_s41y2"
        elif property_kind != "movable":
            s41y_firewall_applies = False
            s41y_failure_reason = "immovable_property_excluded_s41y2_3"
        elif not s41y_has_capacity:
            s41y_firewall_applies = False
            s41y_failure_reason = "no_transferor_capacity_under_s41y2"
        else:
            s41y_firewall_applies = True
            s41y_failure_reason = None

    if not part4d_in_force:
        cite = citations["part4d_pre_commencement"]
    elif eval_s41y:
        cite = citations["s41x_s41y"]
    else:
        cite = citations["s41x_only"]

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "reserved_powers_forced_heirship_s41x_s41y",
        "verification_tier": VERIFICATION_TIER,
        "trust_created_date": trust_created.isoformat(),
        "evaluation_date": eval_date.isoformat(),
        "reform_commencement_date": reform_str,
        "redomiciliation_2025_commencement_date": redom_str,
        "part4d_in_force": part4d_in_force,
        "redomiciliation_2025_in_force": redom_in_force,
        "settlor_reserved_power_scope": scope,
        "declared_invalid_by_court_pre_2013": declared_invalid_pre2013,
        "s41x_revival_barred_by_s41x3": s41x_revival_barred,
        "s41x_safe_harbour_applies": s41x_safe_harbour,
        "s41x_trustee_protected_from_breach": s41x_trustee_protected,
        "s41x_status": s41x_status,
        "evaluate_s41y_forced_heirship": eval_s41y,
        "s41y_trustee_qualifies": s41y_trustee_qualifies,
        "s41y_has_capacity": s41y_has_capacity,
        "s41y_renvoi_excluded_s41y4": s41y_renvoi_excluded,
        "s41y_firewall_applies": s41y_firewall_applies,
        "s41y_failure_reason": s41y_failure_reason,
        "statutory_citation": cite,
        "lean_theorems": list(_S41XY_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_perpetuities_accumulations_cap257(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    cap257_cfg = facts["cap257_perpetuities"]
    citations = facts["citations"]

    min_year = limits["min_year"]
    max_year = limits["max_year"]
    min_perp = limits["min_perpetuity_years"]
    max_perp = limits["max_perpetuity_years"]
    min_accum = limits["min_accumulation_years"]
    max_accum = limits["max_accumulation_years"]

    cap257_1970_str = cutoffs["cap257_original_commencement"]
    reform_str = cutoffs["reform_2013_commencement"]
    cap257_1970_date = dt.date.fromisoformat(cap257_1970_str)
    reform_date = dt.date.fromisoformat(reform_str)

    cl_tail_years = cap257_cfg["common_law_tail_years"]
    s6_max_years = cap257_cfg["legacy_s6_max_fixed_years"]
    s3b_max_years = cap257_cfg["charitable_s3b_max_accumulation_years"]
    s17_period_count = cap257_cfg["legacy_s17_statutory_period_count"]

    eff_date = _req_canonical_iso_date(
        arguments.get("instrument_effective_date"), "instrument_effective_date", min_year, max_year
    )
    inst_kind = req_enum(arguments, "instrument_kind", INSTRUMENT_KINDS)
    trust_cat = req_enum(arguments, "trust_category", TRUST_CATEGORIES)

    will_exec: dt.date | None = None
    power_created: dt.date | None = None
    creating_perp_years: int | None = None

    if inst_kind == "will":
        if "power_creating_instrument_effective_date" in arguments or "creating_instrument_perpetuity_years" in arguments:
            raise ValueError(
                "Special-power fields are not permitted when instrument_kind='will'."
            )
        will_exec = _req_canonical_iso_date(
            arguments.get("will_execution_date"), "will_execution_date", min_year, max_year
        )
        if will_exec > eff_date:
            raise ValueError(
                f"will_execution_date {will_exec.isoformat()} cannot follow "
                f"instrument_effective_date {eff_date.isoformat()}."
            )
    elif inst_kind == "special_power_appointment":
        if "will_execution_date" in arguments:
            raise ValueError(
                "will_execution_date is not permitted when instrument_kind='special_power_appointment'."
            )
        power_created = _req_canonical_iso_date(
            arguments.get("power_creating_instrument_effective_date"),
            "power_creating_instrument_effective_date",
            min_year,
            max_year,
        )
        if power_created > eff_date:
            raise ValueError(
                f"power_creating_instrument_effective_date {power_created.isoformat()} cannot follow "
                f"instrument_effective_date {eff_date.isoformat()}."
            )
        if "creating_instrument_perpetuity_years" in arguments:
            creating_perp_years = req_int(
                arguments, "creating_instrument_perpetuity_years", min_val=min_perp, max_val=max_perp
            )
    else:
        for forbidden in (
            "will_execution_date",
            "power_creating_instrument_effective_date",
            "creating_instrument_perpetuity_years",
        ):
            if forbidden in arguments:
                raise ValueError(
                    f"{forbidden!r} is not permitted when instrument_kind='inter_vivos_trust_instrument'."
                )

    spec_perp_years: int | None = None
    if "specified_perpetuity_years" in arguments:
        spec_perp_years = req_int(
            arguments, "specified_perpetuity_years", min_val=min_perp, max_val=max_perp
        )

    has_accum = req_bool(arguments, "has_income_accumulation_clause", default=False)
    accum_start: dt.date | None = None
    proposed_accum_years: int | None = None
    ceases_settlor_death = False
    by_court_order = False
    if has_accum:
        if "accumulation_start_date" in arguments:
            accum_start = _req_canonical_iso_date(
                arguments.get("accumulation_start_date"), "accumulation_start_date", min_year, max_year
            )
            if accum_start < eff_date:
                raise ValueError(
                    f"accumulation_start_date {accum_start.isoformat()} cannot precede "
                    f"instrument_effective_date {eff_date.isoformat()}."
                )
        if "proposed_accumulation_years" in arguments:
            proposed_accum_years = req_int(
                arguments, "proposed_accumulation_years", min_val=min_accum, max_val=max_accum
            )
        ceases_settlor_death = req_bool(
            arguments, "accumulation_ceases_on_settlor_death", default=False
        )
        if inst_kind == "will" and ceases_settlor_death:
            raise ValueError(
                "accumulation_ceases_on_settlor_death=true is incoherent for instrument_kind='will' "
                "(a will takes effect on the testator's death; Cap. 257 s. 17(1)(a) omits 'testator' "
                "and s. 3B(3) cannot exempt post-mortem accumulation)."
            )
        by_court_order = req_bool(arguments, "accumulation_by_court_order", default=False)
    else:
        present_accum = [k for k in _ACCUM_EXTRA_KEYS if k in arguments]
        if present_accum:
            raise ValueError(
                f"Field(s) {present_accum!r} require has_income_accumulation_clause=true."
            )

    # 1. Regime routing under Cap. 257 s. 3(1A), (2), (2A)
    if eff_date < cap257_1970_date:
        regime = "pre_1970_common_law"
    elif eff_date < reform_date:
        regime = "part3_legacy_1970_to_2013"
    elif inst_kind == "will" and will_exec is not None and will_exec < reform_date:
        regime = "part3_legacy_carveout_pre2013_will"
    elif (
        inst_kind == "special_power_appointment"
        and power_created is not None
        and power_created < reform_date
    ):
        regime = "part3_legacy_carveout_pre2013_special_power"
    else:
        regime = "part2_post_2013_reform"

    part2_applies = regime == "part2_post_2013_reform"
    part3_applies = regime in (
        "part3_legacy_1970_to_2013",
        "part3_legacy_carveout_pre2013_will",
        "part3_legacy_carveout_pre2013_special_power",
    )
    is_purpose = trust_cat == "non_charitable_purpose_trust"
    is_charitable = trust_cat == "charitable_trust"

    rap_abolished = part2_applies and (not is_purpose)
    unlimited_duration = (not is_purpose) and (is_charitable or part2_applies)
    wait_and_see = part3_applies and (not is_purpose)
    s6_option_avail = part3_applies and (not is_purpose) and (inst_kind != "special_power_appointment")

    # 2. Perpetuity period validity & end date
    perp_valid: bool | None
    perp_end: dt.date | None = None
    if is_purpose:
        perp_valid = None
        perp_status = "non_charitable_purpose_trust_s3c_common_law_limits_apply"
    elif part2_applies:
        perp_valid = True
        perp_status = "valid_unlimited_or_instrument_defined_s3a"
        if spec_perp_years is not None:
            perp_end = _inclusive_years_end(eff_date, spec_perp_years)
    elif is_charitable:
        # Exclusively charitable trusts have always been exempt from the rule against perpetual
        # duration / inalienability across all eras; only remote contingent initial vesting from a
        # non-charity to a charity was subject to pre-2013 RAP.
        perp_valid = True
        perp_status = "charitable_endowment_exempt_from_duration_cap_pre2013_remote_vesting_rap_applies"
        if inst_kind != "special_power_appointment" and spec_perp_years is not None:
            perp_end = _inclusive_years_end(eff_date, spec_perp_years)
        elif (
            inst_kind == "special_power_appointment"
            and power_created is not None
            and spec_perp_years is None
            and creating_perp_years is not None
        ):
            perp_end = _inclusive_years_end(power_created, creating_perp_years)
    elif part3_applies:
        if inst_kind == "special_power_appointment":
            assert power_created is not None
            if spec_perp_years is not None:
                perp_valid = False
                perp_status = "invalid_fresh_s6_period_on_special_power_s6_2"
            elif creating_perp_years is not None:
                max_creating = s6_max_years if power_created >= cap257_1970_date else cl_tail_years
                if creating_perp_years <= max_creating:
                    perp_valid = True
                    perp_status = (
                        "valid_inherited_s6_fixed_period_s6_2"
                        if power_created >= cap257_1970_date
                        else "valid_inherited_pre1970_gross_period"
                    )
                    perp_end = _inclusive_years_end(power_created, creating_perp_years)
                else:
                    perp_valid = False
                    perp_status = (
                        "creating_instrument_exceeds_s6_80y_cap"
                        if power_created >= cap257_1970_date
                        else "creating_instrument_pre1970_exceeds_21y_gross"
                    )
            else:
                perp_valid = True
                perp_status = "valid_common_law_life_plus_21y_with_s8_wait_and_see"
        else:
            if spec_perp_years is None:
                perp_valid = True
                perp_status = "valid_common_law_life_plus_21y_with_s8_wait_and_see"
            elif spec_perp_years <= s6_max_years:
                perp_valid = True
                perp_status = "valid_s6_fixed_period_within_80y"
                perp_end = _inclusive_years_end(eff_date, spec_perp_years)
            else:
                perp_valid = False
                perp_status = "exceeds_s6_80y_fixed_perpetuity_cap"
    else:
        # pre_1970_common_law
        if inst_kind == "special_power_appointment":
            assert power_created is not None
            if spec_perp_years is not None:
                perp_valid = False
                perp_status = "pre_1970_special_power_cannot_reset_perpetuity_period"
            elif creating_perp_years is not None:
                if creating_perp_years <= cl_tail_years:
                    perp_valid = True
                    perp_status = "valid_inherited_pre1970_gross_period"
                    perp_end = _inclusive_years_end(power_created, creating_perp_years)
                else:
                    perp_valid = False
                    perp_status = "creating_instrument_pre1970_exceeds_21y_gross"
            else:
                perp_valid = True
                perp_status = "pre_1970_common_law_life_plus_21y_no_s8_wait_and_see"
        elif spec_perp_years is None:
            perp_valid = True
            perp_status = "pre_1970_common_law_life_plus_21y_no_s8_wait_and_see"
        elif spec_perp_years <= cl_tail_years:
            perp_valid = True
            perp_status = "pre_1970_common_law_gross_period_within_21y"
            perp_end = _inclusive_years_end(eff_date, spec_perp_years)
        else:
            perp_valid = False
            perp_status = "pre_1970_exceeds_common_law_21y_in_gross_no_s6_80y_option"

    # 3. Excessive accumulations (s. 3A, s. 3B, s. 17)
    rea_abolished = part2_applies and (trust_cat == "non_charitable_beneficiary_trust")
    s3b_cap_applies = (
        part2_applies
        and is_charitable
        and has_accum
        and (not by_court_order)
        and (not ceases_settlor_death)
    )
    s3b_end: dt.date | None = None
    accum_truncated = False
    eff_accum_cap: int | None = None

    if not has_accum:
        accum_status = "no_accumulation_clause"
    elif is_purpose:
        accum_status = "non_charitable_purpose_trust_s3c_common_law_limits_apply"
    elif part2_applies and not is_charitable:
        accum_status = "unlimited_accumulation_abolished_s3a"
    elif part2_applies and is_charitable:
        if by_court_order:
            accum_status = "charitable_exempt_court_order_s3b_1"
        elif ceases_settlor_death:
            accum_status = "charitable_exempt_settlor_death_s3b_3"
        else:
            eff_accum_cap = s3b_max_years
            if accum_start is not None:
                s3b_end = _inclusive_years_end(accum_start, s3b_max_years)
            accum_truncated = (proposed_accum_years is not None) and (proposed_accum_years > s3b_max_years)
            accum_status = (
                "charitable_truncated_to_21y_s3b_2"
                if accum_truncated
                else "charitable_valid_within_21y_s3b_2"
            )
    elif part3_applies:
        accum_status = "legacy_part3_s17_six_periods_apply"
        eff_accum_cap = None if ceases_settlor_death else cl_tail_years
    else:
        # Pre-1970-03-13 Accumulations Act 1800 (Thellusson Act; Jagger v Jagger (1883) 25 Ch D 729):
        # 21 years ran only from death on a will; inter vivos settlements had NO 21-year fixed period
        # in gross (only settlor's life or permitted minorities / debt provisions).
        if inst_kind == "will":
            accum_status = "pre_1970_thellusson_will_21y_from_death_or_minority"
            eff_accum_cap = cl_tail_years
        elif ceases_settlor_death:
            accum_status = "pre_1970_thellusson_settlor_life_permitted"
            eff_accum_cap = None
        else:
            accum_status = "pre_1970_thellusson_no_21y_inter_vivos_in_gross"
            eff_accum_cap = None

    if regime == "pre_1970_common_law":
        cite = citations["cap257_pre1970"]
    elif part3_applies:
        cite = citations["cap257_part3_legacy"]
    elif is_purpose:
        cite = citations["cap257_part2_purpose"]
    elif is_charitable:
        cite = citations["cap257_part2_charitable"]
    else:
        cite = citations["cap257_part2_non_charitable"]

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "perpetuities_accumulations_cap257",
        "verification_tier": VERIFICATION_TIER,
        "instrument_effective_date": eff_date.isoformat(),
        "instrument_kind": inst_kind,
        "will_execution_date": will_exec.isoformat() if will_exec is not None else None,
        "power_creating_instrument_effective_date": (
            power_created.isoformat() if power_created is not None else None
        ),
        "trust_category": trust_cat,
        "cap257_original_commencement_date": cap257_1970_str,
        "reform_commencement_date": reform_str,
        "cap257_regime": regime,
        "part2_applies": part2_applies,
        "part3_applies": part3_applies,
        "rule_against_perpetuities_abolished": rap_abolished,
        "unlimited_duration_permitted": unlimited_duration,
        "charitable_perpetual_duration_exempt": is_charitable,
        "non_charitable_purpose_trust_s3c_limit_retained": is_purpose,
        "wait_and_see_s8_applies": wait_and_see,
        "s6_fixed_80y_option_available": s6_option_avail,
        "common_law_tail_years": cl_tail_years,
        "legacy_s6_max_fixed_years": s6_max_years,
        "specified_perpetuity_years": spec_perp_years,
        "creating_instrument_perpetuity_years": creating_perp_years,
        "specified_perpetuity_valid": perp_valid,
        "perpetuity_period_status": perp_status,
        "perpetuity_period_end_date": perp_end.isoformat() if perp_end is not None else None,
        "excessive_accumulations_abolished": rea_abolished,
        "has_income_accumulation_clause": has_accum,
        "charitable_s3b_max_accumulation_years": s3b_max_years,
        "legacy_s17_statutory_period_count": s17_period_count,
        "charitable_s3b_21y_cap_applies": s3b_cap_applies,
        "effective_accumulation_cap_years": eff_accum_cap,
        "accumulation_truncated_at_21y_s3b": accum_truncated,
        "charitable_s3b_accumulation_end_date": s3b_end.isoformat() if s3b_end is not None else None,
        "accumulation_status": accum_status,
        "statutory_citation": cite,
        "lean_theorems": list(_CAP257_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _handle(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    _reject_explicit_nulls(arguments)
    facts = load_fact_json(FACT_FILE)
    mode = req_enum(arguments, "mode", MODES)
    _reject_unexpected_mode_keys(mode, arguments)

    if mode == "exemption_clause_s41w":
        return _eval_exemption_clause_s41w(arguments, facts)
    if mode == "duty_of_care_s3a_sch2":
        return _eval_duty_of_care_s3a_sch2(arguments, facts)
    if mode == "reserved_powers_forced_heirship_s41x_s41y":
        return _eval_reserved_powers_forced_heirship(arguments, facts)
    return _eval_perpetuities_accumulations_cap257(arguments, facts)


HANDLERS = {TOOL_NAME: _handle}
