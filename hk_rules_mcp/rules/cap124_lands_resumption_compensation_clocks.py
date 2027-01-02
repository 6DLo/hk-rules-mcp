"""Clean-room Cap. 124 Lands Resumption Ordinance evaluator (pre- & post-2023-09-01 reform).

Covers four deterministic statutory evaluation modes under the Lands Resumption Ordinance
(Cap. 124), incorporating the Development (Town Planning, Lands and Works) (Miscellaneous
Amendments) Ordinance 2023 (Ord. No. 25 of 2023, effective 2023-09-01), Ord. No. 6 of 2001,
Ord. No. 5 of 1984 (effective 1984-01-13), and Cap. 1 s. 71(1)(b) holiday/weather rollover:

1. `proposal_objection_clock` (Part 2 ss. 2A-2G & Part 4 ss. 5A-5H; s. 23(1)-(2)):
   - Pre-2023-09-01: no Part 2/Part 4 statutory objection regime existed in Cap. 124.
   - Post-2023-09-01 (subject to s. 23(1)-(2) Secretary-specified legacy-boundary exemption
     for Part 2 and s. 5B(2) bar on s. 4 notified / s. 5 reverted land for Part 4):
     * 60-day objection clock (ss. 2B(1), 2D(1), 5C(1)) with owner/occupier/right-holder
       standing, formal identification/effect check, and strict invalidity of compensation or
       financial/other assistance grounds (ss. 2E(2)-(3), 5C(4)-(5)).
     * 14-day objector response window after Authority written reply (ss. 2E(4)-(6), 5D(1)-(3));
       mere notification that an objection is unwithdrawn is NOT a reply (ss. 2E(5), 5D(2)).
     * Submission to CE in Council clock: 5 months after s. 2B expiry (s. 2G(2)(a)), or later
       of 5 months after s. 2B expiry and 3 months after s. 2D amendment expiry (s. 2G(2)(b));
       Part 4 routes no-objection boundary adjustments to Secretary for Development (s. 5F(1))
       and objected adjustments to CE in Council within 3 months (s. 5G(1)).
     * Secretary extensions: 1x 2 months (appropriate) + up to 2x 2 months (exceptional) = max
       +6 months (ss. 2G(3), 5G(2)); parallel Cap. 131 draft-plan hold (ss. 2A(4), 2C(4),
       2G(4)-(5), 3(4), 5B(5), 5F(2), 5G(3)-(4)/(7)).

2. `reversion_and_claim_clocks` (ss. 4, 4A, 5, 6, 8, 17(5)-(6), 18 & 18A):
   - s. 4(3) & s. 5: statutory minimum notice-to-reversion window remains 1 month (both pre-
     and post-2023-09-01; Ord. No. 25 of 2023 s. 8 added s. 4(3A) publicity without changing
     s. 4(3)), extendable ONLY to a longer CE-authorized period (normally 3 months in practice).
   - s. 5 vesting: undivided shares vest in The Financial Secretary Incorporated (s. 5(a));
     all other land reverts to HKSAR Government (s. 5(b)); s. 4A purchase by agreement prevents
     reversion.
   - s. 6(1): 28 days from reversion for Authority offer (s. 6(1)(a)) or claim notice (s. 6(1)(b)).
   - s. 6(3)(a): 28 days from offer date to accept before Lands Tribunal referral opens.
   - s. 8(1)-(3): 1 year from reversion (or CE-allowed further period) for unnotified claimants.
   - s. 18A(1)-(5): 1 year from reversion (eff. 2023-09-01; reaches pre-2023-09-01 s. 3
     authorizations via s. 23(4)(a) for applications made on/after 2023-09-01) for contiguous
     or adjacent land resumption applications.
   - s. 17(5)-(6): 5 years from Gazette collection notice expiry before Treasury transfer to
     general revenue; s. 18: 6 months from determination date for absent/unclaimed owner action.

3. `valuation_and_exclusions` (ss. 6(2A), 8(4), 10(2), 11, 12 & 17(3)):
   - Exact integer HK-cent assessment of s. 10(2)(a)-(e) compensatable heads (with 1984-01-13
     Ord. No. 5 of 1984 cutoff on s. 10(2)(e) moving expenses & professional costs).
   - Mandatory exclusions: s. 12(a) compulsory allowance (0% solatium), s. 12(aa) Cap. 131
     public-purpose zoning blight add-back, s. 12(b) lease-breaching use uplift, s. 11(2)(a)/(3)(a)
     illegal-purpose rental enhancement, s. 12(c) discretionary expectancy (unless enforceable as
     of right), s. 11(1)(b) post-s. 4(1)-notice improvements (unless necessary for proper repair),
     s. 11(3)(b) nuisance/repair abatement deduction, and s. 11(3)(c) unfit-for-habitation site +
     materials basis.
   - Separates interest-bearing compensation from non-interest-bearing professional costs (s. 17(3)).

4. `statutory_interest` (ss. 2(1), 16A(1)-(4), 17(3)-(3A) & 23(3)):
   - Transitional cutoff by s. 5 reversion date (s. 23(3)):
     * Reversion < 2023-09-01: legacy Ord. No. 6 of 2001 floor (lowest 24-hour call deposit rate
       of note-issuing banks; awarded rate floored at statutory minimum).
     * Reversion >= 2023-09-01: exact prescribed HKAB 1-month HKD Interest Settlement Rate
       (s. 2(1) reference interest rate on publication day, or last prior publication day).
   - Exact integer Actual/365 daily simple interest in HK cents & integer basis points,
     two-segment s. 16A provisional payment handling (interest stop on paid amount under s. 16A(3)
     and civil-debt overpayment recovery under s. 16A(4)), and strict s. 17(3) zero interest on
     professional costs/remuneration.
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap124_lands_resumption_compensation_clocks.json"
HOLIDAY_FILE = "facts/hk_public_holidays.json"
RULE_ID = "property.cap124.lands_resumption_clocks"
VERIFICATION_TIER_PROVED = "tier3_lean4_proved"
VERIFICATION_TIER_STEP_DOWN = "tier1_official_vectors"

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap124_ord5_1984_costs_and_provisional_payment": "1984-01-13",
    "cap124_ord25_2023_reform": "2023-09-01",
}

SUNDAY = 6
_ISO_STRICT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

MODES: tuple[str, ...] = (
    "proposal_objection_clock",
    "reversion_and_claim_clocks",
    "valuation_and_exclusions",
    "statutory_interest",
)

NOTICE_KINDS: tuple[str, ...] = (
    "proposal_s2a",
    "amendment_s2c",
    "boundary_adjustment_s5b",
)

OBJECTOR_STANDINGS: tuple[str, ...] = (
    "owner",
    "occupier",
    "right_holder",
    "general_public_no_interest",
)

OBJECTION_GROUND_KINDS: tuple[str, ...] = (
    "non_compensation_merits",
    "compensation_or_assistance_only",
    "mixed_merits_and_compensation",
)

LAND_INTEREST_KINDS: tuple[str, ...] = (
    "whole_lot_or_section",
    "undivided_share",
)

S6_ACTION_KINDS: tuple[str, ...] = (
    "none_notified_s8_route",
    "offer_s6_1_a",
    "claim_notice_s6_1_b",
)

_ALLOWED_KEYS_BY_MODE: dict[str, frozenset[str]] = {
    "proposal_objection_clock": frozenset(
        {
            "mode",
            "notice_kind",
            "notice_publication_date",
            "initial_proposal_notice_date",
            "legacy_s23_specified_project",
            "objector_standing",
            "identifies_standing_and_effect",
            "objection_ground_kind",
            "objection_withdrawn",
            "objection_delivery_date",
            "authority_reply_date",
            "reply_is_mere_unwithdrawn_notice",
            "objector_response_date",
            "has_valid_unwithdrawn_objections",
            "s5b_affects_s4_notified_or_s5_reverted_land",
            "parallel_cap131_pending_approval",
            "secretary_extensions_granted",
            "ce_in_council_submission_date",
            "severe_weather_dates",
        }
    ),
    "reversion_and_claim_clocks": frozenset(
        {
            "mode",
            "notice_affixed_date",
            "authorized_notice_months",
            "land_interest_kind",
            "purchased_by_agreement_s4a",
            "s6_action_kind",
            "s6_action_date",
            "s6_offer_accepted",
            "s6_response_or_acceptance_date",
            "s6_notice_stipulated_days",
            "s6_claim_submitted_date",
            "s6_agreement_reached",
            "s8_claim_submitted_date",
            "ce_extended_s8_deadline_date",
            "s18a_application_date",
            "ce_extended_s18a_deadline_date",
            "s17_2_collection_notice_expiry_date",
            "determination_date",
            "severe_weather_dates",
        }
    ),
    "valuation_and_exclusions": frozenset(
        {
            "mode",
            "resumption_order_date",
            "open_market_value_cents",
            "cap131_zoning_blight_addback_cents",
            "easement_value_cents",
            "severance_loss_cents",
            "business_removal_loss_cents",
            "moving_and_acquisition_expenses_cents",
            "professional_costs_cents",
            "compulsory_allowance_claimed_cents",
            "illegal_lease_use_uplift_cents",
            "illegal_rental_enhancement_cents",
            "discretionary_expectancy_claimed_cents",
            "expectancy_enforceable_as_of_right",
            "post_s4_notice_improvement_cents",
            "improvement_necessary_for_repair",
            "nuisance_or_repair_abatement_cost_cents",
            "unfit_for_habitation",
            "site_and_materials_value_cents",
        }
    ),
    "statutory_interest": frozenset(
        {
            "mode",
            "resumption_order_date",
            "reversion_date",
            "accrual_end_date",
            "compensation_principal_cents",
            "professional_costs_cents",
            "hkab_1m_hibor_bps",
            "segment2_hkab_1m_hibor_bps",
            "is_non_publication_day_carryforward",
            "legacy_note_issuing_24h_call_floor_bps",
            "legacy_awarded_rate_bps",
            "provisional_payment_date",
            "provisional_payment_cents",
        }
    ),
}

_ALL_KNOWN_KEYS = frozenset().union(*_ALLOWED_KEYS_BY_MODE.values())

_MODE1_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap124.LandsResumptionClocks.pre_2023_09_01_no_statutory_objection_regime",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_compensation_only_objection_always_invalid",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2b_non_interest_holder_objection_always_invalid",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_withdrawn_objection_always_invalid",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2g_secretary_extensions_bounded_by_6_months",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2g_amendment_submission_never_earlier_than_proposal_5m",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s5f_no_objection_routes_to_secretary",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s2e_mere_unwithdrawn_notice_not_reply",
    "HKRules.Rules.Cap124.LandsResumptionClocks.no_delivered_objection_never_valid",
    "HKRules.Rules.Cap124.LandsResumptionClocks.invalid_or_absent_objection_never_triggers_14d_reply",
)

_MODE2_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap124.LandsResumptionClocks.s4_3_statutory_floor_le_standard_practice",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s5_undivided_share_vests_in_fsi",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s4a_purchase_by_agreement_prevents_reversion",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s6_3a_unaccepted_offer_opens_tribunal",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s18a_not_in_force_before_2023_09_01",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s18a_ce_extension_never_shortens_deadline",
)

_MODE3_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap124.LandsResumptionClocks.s12a_compulsory_allowance_always_zero_allowed",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s12b_illegal_lease_use_always_excluded",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s11_3a_illegal_rental_always_excluded",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s12c_expectancy_allowed_iff_enforceable_as_of_right",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s11_1b_post_notice_improvement_allowed_iff_repair",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s10_2e_pre_1984_excluded",
    "HKRules.Rules.Cap124.LandsResumptionClocks.valuation_conservation_when_fit_for_habitation",
    "HKRules.Rules.Cap124.LandsResumptionClocks.valuation_interest_bearing_split_exact",
)

_MODE4_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap124.LandsResumptionClocks.s23_3_interest_regime_partition",
    "HKRules.Rules.Cap124.LandsResumptionClocks.legacy_24h_call_floor_always_enforced",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s17_3_costs_always_zero_interest",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_segment_days_partition",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_principal_and_overpayment_conservation",
    "HKRules.Rules.Cap124.LandsResumptionClocks.s16a_overpayment_zero_segment2_interest",
    "HKRules.Rules.Cap124.LandsResumptionClocks.daily_simple_interest_monotone_principal",
    "HKRules.Rules.Cap124.LandsResumptionClocks.daily_simple_interest_zero_when_zero",
    "HKRules.Rules.Cap124.LandsResumptionClocks.post_2023_multiday_scalar_rate_steps_down_to_tier1",
    "HKRules.Rules.Cap124.LandsResumptionClocks.mode4_pre_1984_order_excludes_professional_costs",
)

_MAX_CENTS_SCHEMA = 1_000_000_000_000_000
_MAX_RATE_BPS_SCHEMA = 100_000
_MAX_WEATHER_SCHEMA = 62

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap124_lands_resumption_eval",
        "description": (
            "Evaluate Hong Kong Lands Resumption Ordinance (Cap. 124) pre- and post-2023-09-01 "
            "(Ord. No. 25 of 2023) proposal/amendment/boundary-adjustment 60-day objection, 14-day "
            "reply-response & 5m/3m (+max 6m) CE in Council submission clocks (ss. 2A-2G, 5A-5H, 23); "
            "s. 4(3)/s. 5 notice-to-reversion window (1m statutory floor; normally 3m CE-authorized), "
            "s. 6 28d/28d offer & acceptance clocks, s. 8 1y unnotified claim, s. 18A 1y contiguous-land "
            "application, s. 17(5) 5y Treasury & s. 18 6m absent-owner clocks with Cap. 1 s. 71(1)(b) "
            "rollover; ss. 10-12 valuation & statutory exclusions; and ss. 16A/17/23(3) daily simple "
            "statutory interest (pre-2023-09-01 24h-call floor vs post-2023-09-01 HKAB 1M HIBOR) "
            "in exact integer HK cents and basis points."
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
                        "Evaluation mode: proposal_objection_clock (Part 2/Part 4), "
                        "reversion_and_claim_clocks (ss. 4-8, 17(5), 18, 18A), "
                        "valuation_and_exclusions (ss. 10-12), or statutory_interest (ss. 16A, 17, 23(3))."
                    ),
                },
                # Mode 1 inputs
                "notice_kind": {
                    "type": "string",
                    "enum": list(NOTICE_KINDS),
                    "description": "Mode 1: Gazette notice type (proposal_s2a, amendment_s2c, or boundary_adjustment_s5b).",
                },
                "notice_publication_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1: Strict YYYY-MM-DD Gazette publication date of notice.",
                },
                "initial_proposal_notice_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1 (amendment_s2c only): Strict YYYY-MM-DD initial s. 2A(1) Gazette notice date.",
                },
                "legacy_s23_specified_project": {
                    "type": "boolean",
                    "description": "Mode 1 (Part 2 only): True if Secretary gazetted project under s. 23(1)-(2) pre-2023 boundary carve-out.",
                },
                "objector_standing": {
                    "type": "string",
                    "enum": list(OBJECTOR_STANDINGS),
                    "description": "Mode 1: Objector capacity under ss. 2B(1), 2D(1) or 5C(1).",
                },
                "identifies_standing_and_effect": {
                    "type": "boolean",
                    "description": "Mode 1: True if written objection meets ss. 2B(2), 2D(2) or 5C(2) identification and effect content rules.",
                },
                "objection_ground_kind": {
                    "type": "string",
                    "enum": list(OBJECTION_GROUND_KINDS),
                    "description": "Mode 1: Ground classification for ss. 2E(2)-(3) & 5C(4)-(5) compensation-ground invalidity check.",
                },
                "objection_withdrawn": {
                    "type": "boolean",
                    "description": "Mode 1: True if objection was withdrawn in whole under ss. 2E(7)(b)-(8) or 5D(4)(b)-(5).",
                },
                "objection_delivery_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1: Optional strict YYYY-MM-DD date written objection delivered to Authority.",
                },
                "authority_reply_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1: Optional strict YYYY-MM-DD date Authority gave written reply to objection.",
                },
                "reply_is_mere_unwithdrawn_notice": {
                    "type": "boolean",
                    "description": "Mode 1: True if Authority communication merely notifies unwithdrawn submission to CE in Council (ss. 2E(5), 5D(2)).",
                },
                "objector_response_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1: Optional strict YYYY-MM-DD date objector gave response to Authority reply (14d window).",
                },
                "has_valid_unwithdrawn_objections": {
                    "type": "boolean",
                    "description": "Mode 1 (boundary_adjustment_s5b only): True if >=1 valid unwithdrawn s. 5C objection exists (routes s. 5G vs s. 5F).",
                },
                "s5b_affects_s4_notified_or_s5_reverted_land": {
                    "type": "boolean",
                    "description": "Mode 1 (boundary_adjustment_s5b only): True if proposed adjustment affects land already notified under s. 4 or reverted under s. 5 (barred by s. 5B(2)).",
                },
                "parallel_cap131_pending_approval": {
                    "type": "boolean",
                    "description": "Mode 1: True if notice published in parallel with Cap. 131 land use pending approval (ss. 2A(4), 2C(4), 2G(4)-(5), 5B(5), 5G(3)-(4)).",
                },
                "secretary_extensions_granted": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 3,
                    "description": "Mode 1: Number of 2-month Secretary extensions granted (0..3; max +6 months under ss. 2G(3) & 5G(2)).",
                },
                "ce_in_council_submission_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 1: Optional strict YYYY-MM-DD date proposal/adjustment submitted to CE in Council.",
                },
                # Mode 2 inputs
                "notice_affixed_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Strict YYYY-MM-DD date s. 4(2)-(3) resumption notice affixed on the land.",
                },
                "authorized_notice_months": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 120,
                    "description": "Mode 2: Notice period in months under s. 4(3) (minimum 1 month statutory default; normally 3 months when CE authorizes longer period).",
                },
                "land_interest_kind": {
                    "type": "string",
                    "enum": list(LAND_INTEREST_KINDS),
                    "description": "Mode 2: Whole lot/section (reverts to Government, s. 5(b)) or undivided share (vests in FSI, s. 5(a)).",
                },
                "purchased_by_agreement_s4a": {
                    "type": "boolean",
                    "description": "Mode 2: True if land purchased by agreement under s. 4A prior to s. 5 reversion.",
                },
                "s6_action_kind": {
                    "type": "string",
                    "enum": list(S6_ACTION_KINDS),
                    "description": "Mode 2: Post-reversion compensation channel (none_notified_s8_route, offer_s6_1_a, or claim_notice_s6_1_b).",
                },
                "s6_action_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Strict YYYY-MM-DD date Authority issued s. 6(1)(a) offer or s. 6(1)(b) claim notice.",
                },
                "s6_offer_accepted": {
                    "type": "boolean",
                    "description": "Mode 2 (offer_s6_1_a only): True if offeree accepted the s. 6(1)(a) offer.",
                },
                "s6_response_or_acceptance_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2 (offer_s6_1_a only): Strict YYYY-MM-DD date of offeree acceptance/response (checked against 28d s. 6(3)(a) clock).",
                },
                "s6_notice_stipulated_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 365,
                    "description": "Mode 2 (claim_notice_s6_1_b only): Days stipulated by Authority in s. 6(1)(b) notice to submit claim.",
                },
                "s6_claim_submitted_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2 (claim_notice_s6_1_b only): Strict YYYY-MM-DD date claimant submitted s. 6(2) claim.",
                },
                "s6_agreement_reached": {
                    "type": "boolean",
                    "description": "Mode 2 (claim_notice_s6_1_b only): True if claimant and Authority agreed compensation under s. 6(3)(b)(ii).",
                },
                "s8_claim_submitted_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2 (none_notified_s8_route only): Strict YYYY-MM-DD date unnotified claimant submitted s. 8(1) written claim.",
                },
                "ce_extended_s8_deadline_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2 (none_notified_s8_route only): Optional strict YYYY-MM-DD further deadline allowed by Chief Executive under s. 8(3).",
                },
                "s18a_application_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Optional strict YYYY-MM-DD date owner/mortgagee applied under s. 18A for contiguous/adjacent land resumption.",
                },
                "ce_extended_s18a_deadline_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Optional strict YYYY-MM-DD further deadline allowed by Chief Executive under s. 18A(2)(b) (>= s18a_1y_raw_deadline).",
                },
                "s17_2_collection_notice_expiry_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Optional strict YYYY-MM-DD expiry of s. 17(2) Gazette collection notice (starts 5-year s. 17(5) Treasury clock).",
                },
                "determination_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 2: Optional strict YYYY-MM-DD date compensation determined (starts 6-month s. 18 absent/unclaimed owner clock).",
                },
                "severe_weather_dates": {
                    "type": "array",
                    "maxItems": _MAX_WEATHER_SCHEMA,
                    "items": {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
                    "description": "Modes 1-2: Optional list of strict YYYY-MM-DD gale (T8+) or black rainstorm warning dates for Cap. 1 s. 71(1)(b) rollover.",
                },
                # Mode 3 inputs
                "resumption_order_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Modes 3-4: Strict YYYY-MM-DD date of s. 3 resumption order (required in Mode 3; optional in Mode 4, <= reversion_date; governs 1984-01-13 Ord. No. 5 of 1984 cutoff for s. 10(2)(e) & s. 16A).",
                },
                "open_market_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Lawful willing-seller open market value of land and buildings at reversion date in HK cents (s. 12(d)).",
                },
                "cap131_zoning_blight_addback_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Positive value depression caused by Cap. 131 s. 4(1)(a),(c)-(i) public-purpose reservation to disregard/add back (s. 12(aa)).",
                },
                "easement_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Value of easement or other right in resumed land at reversion date in HK cents (s. 10(2)(b)).",
                },
                "severance_loss_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Loss/damage from severance of resumed land from contiguous/adjacent land of claimant in HK cents (s. 10(2)(c)).",
                },
                "business_removal_loss_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Loss/damage to business conducted on resumed land due to removal in HK cents (s. 10(2)(d)).",
                },
                "moving_and_acquisition_expenses_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Reasonable moving / alternative-land acquisition expenses excl. s. 10(2)(d) in HK cents (s. 10(2)(e)(i), orders >= 1984-01-13).",
                },
                "professional_costs_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Modes 3-4: Reasonable professional costs/remuneration under ss. 6(2A), 8(4), 10(2)(e)(ii) in HK cents (bears ZERO interest under s. 17(3)).",
                },
                "compulsory_allowance_claimed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Claimed solatium / compulsory-nature uplift in HK cents (strictly disallowed under s. 12(a)).",
                },
                "illegal_lease_use_uplift_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Claimed uplift from use breaching Government lease terms in HK cents (strictly disallowed under s. 12(b)).",
                },
                "illegal_rental_enhancement_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Claimed rental enhancement from brothel/gaming/illegal purpose in HK cents (disallowed under s. 11(2)(a)/(3)(a)).",
                },
                "discretionary_expectancy_claimed_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Claimed value for expectancy/probability of grant/renewal of licence, permission, lease or permit in HK cents (s. 12(c)).",
                },
                "expectancy_enforceable_as_of_right": {
                    "type": "boolean",
                    "description": "Mode 3: True only if grant/renewal/continuance could have been enforced as of right absent resumption (s. 12(c) proviso).",
                },
                "post_s4_notice_improvement_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3: Claimed addition/improvement made after Gazette publication of s. 4(1) notice in HK cents (s. 11(1)(b)).",
                },
                "improvement_necessary_for_repair": {
                    "type": "boolean",
                    "description": "Mode 3: True only if post-s. 4(1)-notice addition/improvement was necessary to maintain property in proper state of repair (s. 11(1)(b)).",
                },
                "nuisance_or_repair_abatement_cost_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3 (when unfit_for_habitation=false): Estimated cost of abating statutory nuisance or putting premises into reasonably good repair (s. 11(3)(b)).",
                },
                "unfit_for_habitation": {
                    "type": "boolean",
                    "description": "Mode 3: True if premises are unfit and not reasonably capable of being made fit for human habitation (s. 11(2)(c)/(3)(c)).",
                },
                "site_and_materials_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 3 (required iff unfit_for_habitation=true): Value of land and building materials thereon under s. 11(3)(c) in HK cents.",
                },
                # Mode 4 inputs
                "reversion_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 4: Strict YYYY-MM-DD s. 5 reversion date (governs s. 23(3) 2023-09-01 interest regime split).",
                },
                "accrual_end_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 4: Strict YYYY-MM-DD accrual end date (>= reversion_date; expiry of s. 17(2) collection notice or payment date).",
                },
                "compensation_principal_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 4: Interest-bearing compensation principal agreed/determined in HK cents (excludes professional costs).",
                },
                "hkab_1m_hibor_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_RATE_BPS_SCHEMA,
                    "description": "Mode 4 (reversion >= 2023-09-01 only): Prescribed HKAB 1-month HKD Interest Settlement Rate in integer basis points (e.g. 425 = 4.25%).",
                },
                "segment2_hkab_1m_hibor_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_RATE_BPS_SCHEMA,
                    "description": "Mode 4 (reversion >= 2023-09-01 with provisional payment): Optional HKAB 1M HIBOR bps for post-provisional segment (defaults to hkab_1m_hibor_bps).",
                },
                "is_non_publication_day_carryforward": {
                    "type": "boolean",
                    "description": "Mode 4 (reversion >= 2023-09-01 only): True if reference interest rate is carried forward from last prior publication day (ss. 16A(1A)(b), 17(3A)(b)).",
                },
                "legacy_note_issuing_24h_call_floor_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_RATE_BPS_SCHEMA,
                    "description": "Mode 4 (reversion < 2023-09-01 only): Lowest 24-hour call deposit rate of note-issuing banks in integer basis points (Ord. No. 6 of 2001 floor).",
                },
                "legacy_awarded_rate_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_RATE_BPS_SCHEMA,
                    "description": "Mode 4 (reversion < 2023-09-01 only): Optional awarded/agreed rate in integer bps (floored at legacy_note_issuing_24h_call_floor_bps).",
                },
                "provisional_payment_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Mode 4: Optional strict YYYY-MM-DD s. 16A provisional payment date (paired with provisional_payment_cents).",
                },
                "provisional_payment_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": _MAX_CENTS_SCHEMA,
                    "description": "Mode 4: Optional s. 16A provisional payment amount in HK cents (paired with provisional_payment_date).",
                },
            },
        },
    }
]


def _reject_nulls_and_unknown_keys(arguments: dict[str, Any], mode: str) -> None:
    for key, val in arguments.items():
        if key not in _ALL_KNOWN_KEYS:
            raise ValueError(f"Unknown field '{key}'.")
        if val is None:
            raise ValueError(f"Field '{key}' cannot be null.")
    allowed = _ALLOWED_KEYS_BY_MODE[mode]
    for key in arguments:
        if key not in allowed:
            raise ValueError(f"Field '{key}' is not allowed for mode='{mode}'.")


def _parse_strict_iso(raw: Any, field: str, min_year: int, max_year: int) -> dt.date:
    if not isinstance(raw, str) or not _ISO_STRICT_RE.match(raw):
        raise ValueError(f"Field '{field}' must be a strict ASCII YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.year < min_year or parsed.year > max_year:
        raise ValueError(f"Field '{field}' year must be between {min_year} and {max_year}.")
    return parsed


def _parse_optional_iso(arguments: dict[str, Any], key: str, min_year: int, max_year: int) -> dt.date | None:
    if key not in arguments:
        return None
    return _parse_strict_iso(arguments.get(key), key, min_year, max_year)


def _req_strict_bool(arguments: dict[str, Any], key: str, *, default: bool = False) -> bool:
    if key not in arguments:
        return default
    raw = arguments[key]
    if not isinstance(raw, bool):
        raise ValueError(f"Field '{key}' must be a JSON boolean.")
    return req_bool(arguments, key, default=default)


def _req_strict_int(
    arguments: dict[str, Any],
    key: str,
    *,
    min_val: int,
    max_val: int,
    default: int | None = None,
) -> int:
    if key not in arguments:
        if default is None:
            raise ValueError(f"Missing required integer field '{key}'.")
        return default
    raw = arguments[key]
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ValueError(f"Field '{key}' must be an integer.")
    return req_int(arguments, key, min_val=min_val, max_val=max_val)


def _parse_weather_dates(
    arguments: dict[str, Any], max_weather: int, min_year: int, max_year: int
) -> set[dt.date]:
    if "severe_weather_dates" not in arguments:
        return set()
    raw = arguments["severe_weather_dates"]
    if not isinstance(raw, list):
        raise ValueError("Field 'severe_weather_dates' must be a list of YYYY-MM-DD strings.")
    if len(raw) > max_weather:
        raise ValueError(f"Field 'severe_weather_dates' exceeds maximum length {max_weather}.")
    parsed: set[dt.date] = set()
    for idx, item in enumerate(raw):
        parsed.add(_parse_strict_iso(item, f"severe_weather_dates[{idx}]", min_year, max_year))
    return parsed


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total_m = (d.year * 12 + (d.month - 1)) + months
    ny = total_m // 12
    nm = (total_m % 12) + 1
    nd = min(d.day, calendar.monthrange(ny, nm)[1])
    return dt.date(ny, nm, nd)


def _rollover_open_day(day: dt.date, holidays: dict[str, str], weather: set[dt.date]) -> dt.date:
    cur = day
    while cur.weekday() == SUNDAY or cur.isoformat() in holidays or cur in weather:
        cur = cur + dt.timedelta(days=1)
    return cur


def _daily_simple_interest_cents(
    principal_cents: int, rate_bps: int, days: int, bps_denom: int, day_basis: int
) -> int:
    return (principal_cents * rate_bps * days) // (bps_denom * day_basis)


def _eval_proposal_objection_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    windows = facts["windows"]
    limits = facts["limits"]
    citations = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_weather: int = limits["max_weather_dates"]
    obj_days: int = windows["objection_days"]
    reply_days: int = windows["reply_response_days"]
    s2g_init_m: int = windows["s2g_initial_submission_months"]
    s2g_amend_m: int = windows["s2g_amendment_submission_months"]
    s5g_adj_m: int = windows["s5g_adjustment_submission_months"]
    ext_step_m: int = windows["secretary_extension_step_months"]
    ext_max: int = windows["secretary_max_extensions"]

    reform_cutoff = dt.date.fromisoformat(cutoffs["ord25_2023_commencement"])

    # Unconditionally validate weather dates & core required fields first
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    notice_kind = req_enum(arguments, "notice_kind", NOTICE_KINDS)
    pub_date = _parse_strict_iso(arguments.get("notice_publication_date"), "notice_publication_date", min_year, max_year)

    # Sub-mode key guards
    if notice_kind == "amendment_s2c":
        if "initial_proposal_notice_date" not in arguments:
            raise ValueError("Field 'initial_proposal_notice_date' is required for notice_kind='amendment_s2c'.")
        init_pub_date: dt.date | None = _parse_strict_iso(
            arguments.get("initial_proposal_notice_date"), "initial_proposal_notice_date", min_year, max_year
        )
        if init_pub_date > pub_date:
            raise ValueError("initial_proposal_notice_date must be <= notice_publication_date.")
        if pub_date >= reform_cutoff and init_pub_date < reform_cutoff:
            raise ValueError(
                "initial_proposal_notice_date cannot precede 2023-09-01 when notice_publication_date >= 2023-09-01."
            )
    else:
        if "initial_proposal_notice_date" in arguments:
            raise ValueError(
                f"Field 'initial_proposal_notice_date' is only allowed for notice_kind='amendment_s2c' (got '{notice_kind}')."
            )
        init_pub_date = None

    if notice_kind == "boundary_adjustment_s5b":
        if "legacy_s23_specified_project" in arguments:
            raise ValueError(
                "Field 'legacy_s23_specified_project' applies only to Part 2 notices (proposal_s2a/amendment_s2c), not Part 4."
            )
        legacy_s23 = False
        has_valid_unwithdrawn = _req_strict_bool(arguments, "has_valid_unwithdrawn_objections", default=True)
        s5b_barred = _req_strict_bool(arguments, "s5b_affects_s4_notified_or_s5_reverted_land", default=False)
    else:
        if "has_valid_unwithdrawn_objections" in arguments:
            raise ValueError(
                "Field 'has_valid_unwithdrawn_objections' is only allowed for notice_kind='boundary_adjustment_s5b'."
            )
        if "s5b_affects_s4_notified_or_s5_reverted_land" in arguments:
            raise ValueError(
                "Field 's5b_affects_s4_notified_or_s5_reverted_land' is only allowed for notice_kind='boundary_adjustment_s5b'."
            )
        legacy_s23 = _req_strict_bool(arguments, "legacy_s23_specified_project", default=False)
        has_valid_unwithdrawn = True
        s5b_barred = False

    standing = req_enum(arguments, "objector_standing", OBJECTOR_STANDINGS, default="owner")
    identifies = _req_strict_bool(arguments, "identifies_standing_and_effect", default=True)
    ground_kind = req_enum(arguments, "objection_ground_kind", OBJECTION_GROUND_KINDS, default="non_compensation_merits")
    withdrawn = _req_strict_bool(arguments, "objection_withdrawn", default=False)
    obj_delivery = _parse_optional_iso(arguments, "objection_delivery_date", min_year, max_year)
    if obj_delivery is not None and obj_delivery < pub_date:
        raise ValueError("objection_delivery_date must be >= notice_publication_date.")

    reply_date = _parse_optional_iso(arguments, "authority_reply_date", min_year, max_year)
    if reply_date is not None:
        if reply_date < pub_date:
            raise ValueError("authority_reply_date must be >= notice_publication_date.")
        if obj_delivery is not None and reply_date < obj_delivery:
            raise ValueError("authority_reply_date must be >= objection_delivery_date.")
        reply_mere = _req_strict_bool(arguments, "reply_is_mere_unwithdrawn_notice", default=False)
    else:
        if "reply_is_mere_unwithdrawn_notice" in arguments:
            raise ValueError("Field 'reply_is_mere_unwithdrawn_notice' requires 'authority_reply_date'.")
        if "objector_response_date" in arguments:
            raise ValueError("Field 'objector_response_date' requires 'authority_reply_date'.")
        reply_mere = False

    resp_date = _parse_optional_iso(arguments, "objector_response_date", min_year, max_year)
    if resp_date is not None and reply_date is not None and resp_date < reply_date:
        raise ValueError("objector_response_date must be >= authority_reply_date.")

    parallel_cap131 = _req_strict_bool(arguments, "parallel_cap131_pending_approval", default=False)
    ext_granted = _req_strict_int(
        arguments, "secretary_extensions_granted", min_val=0, max_val=ext_max, default=0
    )
    sub_date = _parse_optional_iso(arguments, "ce_in_council_submission_date", min_year, max_year)
    if sub_date is not None and sub_date < pub_date:
        raise ValueError("ce_in_council_submission_date must be >= notice_publication_date.")

    # Pre-2023-09-01: Part 2 and Part 4 did not exist
    if pub_date < reform_cutoff:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "proposal_objection_clock",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "notice_kind": notice_kind,
            "notice_publication_date": pub_date.isoformat(),
            "regime_applied": "pre_2023_09_01_no_statutory_objection_regime",
            "statutory_procedure_applies": False,
            "objection_window_days": None,
            "raw_objection_deadline": None,
            "effective_objection_deadline": None,
            "objection_rollover_applied": False,
            "objection_timely": None,
            "objection_valid": False,
            "compensation_ground_severed_invalid": False,
            "invalidity_reason": "part2_and_part4_not_in_force_before_2023_09_01",
            "reply_triggers_14d_window": False,
            "reply_response_window_days": None,
            "raw_reply_response_deadline": None,
            "effective_reply_response_deadline": None,
            "response_treated_as_given": None,
            "authorization_authority": "chief_executive_in_council_pre_2023_s3",
            "ce_submission_required": False,
            "cap131_submission_hold_active": False,
            "cap131_authorization_hold_active": False,
            "base_submission_months": None,
            "extension_months_added": 0,
            "max_extension_months": ext_step_m * ext_max,
            "raw_submission_deadline": None,
            "effective_submission_deadline": None,
            "submission_timely": None,
            "statutory_citation": citations["pre_2023_no_part2"],
            "lean_theorems": list(_MODE1_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    # Post-2023-09-01 s. 23(1)-(2) legacy boundary project carve-out (Part 2 only)
    if legacy_s23:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "proposal_objection_clock",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "notice_kind": notice_kind,
            "notice_publication_date": pub_date.isoformat(),
            "regime_applied": "post_2023_s23_legacy_project_exempt_from_part2",
            "statutory_procedure_applies": False,
            "objection_window_days": None,
            "raw_objection_deadline": None,
            "effective_objection_deadline": None,
            "objection_rollover_applied": False,
            "objection_timely": None,
            "objection_valid": False,
            "compensation_ground_severed_invalid": False,
            "invalidity_reason": "exempted_by_s23_1_2_legacy_project_notice",
            "reply_triggers_14d_window": False,
            "reply_response_window_days": None,
            "raw_reply_response_deadline": None,
            "effective_reply_response_deadline": None,
            "response_treated_as_given": None,
            "authorization_authority": "chief_executive_in_council_pre_2023_s3",
            "ce_submission_required": False,
            "cap131_submission_hold_active": False,
            "cap131_authorization_hold_active": False,
            "base_submission_months": None,
            "extension_months_added": 0,
            "max_extension_months": ext_step_m * ext_max,
            "raw_submission_deadline": None,
            "effective_submission_deadline": None,
            "submission_timely": None,
            "statutory_citation": citations["s23_legacy_exempt"],
            "lean_theorems": list(_MODE1_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    # Part 4 s. 5B(2) bar on s. 4 notified / s. 5 reverted land
    if notice_kind == "boundary_adjustment_s5b" and s5b_barred:
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "proposal_objection_clock",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "notice_kind": notice_kind,
            "notice_publication_date": pub_date.isoformat(),
            "regime_applied": "part4_s5b_barred_s4_or_s5_land",
            "statutory_procedure_applies": False,
            "objection_window_days": None,
            "raw_objection_deadline": None,
            "effective_objection_deadline": None,
            "objection_rollover_applied": False,
            "objection_timely": None,
            "objection_valid": False,
            "compensation_ground_severed_invalid": False,
            "invalidity_reason": "s5b_2_prohibits_adjustment_of_s4_notified_or_s5_reverted_land",
            "reply_triggers_14d_window": False,
            "reply_response_window_days": None,
            "raw_reply_response_deadline": None,
            "effective_reply_response_deadline": None,
            "response_treated_as_given": None,
            "authorization_authority": "barred_s5b_2",
            "ce_submission_required": False,
            "cap131_submission_hold_active": False,
            "cap131_authorization_hold_active": False,
            "base_submission_months": None,
            "extension_months_added": 0,
            "max_extension_months": ext_step_m * ext_max,
            "raw_submission_deadline": None,
            "effective_submission_deadline": None,
            "submission_timely": None,
            "statutory_citation": citations["part4_s5b_barred"],
            "lean_theorems": list(_MODE1_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    # Active post-2023-09-01 Part 2 or Part 4 workflow
    holidays = mcp_server.load_holidays()
    checked_years: set[int] = set()

    raw_obj_ddl = pub_date + dt.timedelta(days=obj_days)
    eff_obj_ddl = _rollover_open_day(raw_obj_ddl, holidays, weather)
    checked_years.update((raw_obj_ddl.year, eff_obj_ddl.year))

    obj_timely: bool | None
    obj_valid: bool | None
    comp_severed: bool
    invalidity_reason: str | None
    reply_triggers: bool
    raw_resp_ddl: dt.date | None = None
    eff_resp_ddl: dt.date | None = None
    resp_given: bool | None = None

    if obj_delivery is None:
        # No individual objection delivered/evaluated
        obj_timely = None
        obj_valid = None
        comp_severed = False
        invalidity_reason = None
        reply_triggers = False
        resp_given = None
    else:
        obj_timely = obj_delivery <= eff_obj_ddl
        has_standing = standing != "general_public_no_interest"
        comp_severed = ground_kind in ("compensation_or_assistance_only", "mixed_merits_and_compensation")

        invalidity_reason = None
        if not has_standing:
            invalidity_reason = "no_statutory_standing_must_be_owner_occupier_or_right_holder"
        elif not identifies:
            invalidity_reason = "missing_standing_or_alleged_effect_particulars"
        elif ground_kind == "compensation_or_assistance_only":
            invalidity_reason = "compensation_or_assistance_ground_invalid_s2e_2_s5c_4"
        elif withdrawn:
            invalidity_reason = "objection_withdrawn_treated_as_not_made"
        elif not obj_timely:
            invalidity_reason = "delivered_after_60_day_objection_deadline"

        obj_valid = invalidity_reason is None

        if (
            notice_kind == "boundary_adjustment_s5b"
            and obj_valid is True
            and not has_valid_unwithdrawn
        ):
            raise ValueError(
                "Contradictory inputs: delivered s. 5C objection is timely, valid, and unwithdrawn, "
                "so has_valid_unwithdrawn_objections cannot be false (Cap. 124 ss. 5F(1) & 5G(1))."
            )

        # 14-day reply-response clock (ss. 2E(4)-(6), 5D(1)-(3)): only valid unwithdrawn objections trigger it
        reply_triggers = (reply_date is not None) and (not reply_mere) and (obj_valid is True)
        if reply_triggers and reply_date is not None:
            raw_resp_ddl = reply_date + dt.timedelta(days=reply_days)
            eff_resp_ddl = _rollover_open_day(raw_resp_ddl, holidays, weather)
            checked_years.update((raw_resp_ddl.year, eff_resp_ddl.year))
            if resp_date is not None:
                resp_given = resp_date <= eff_resp_ddl
        elif resp_date is not None:
            resp_given = False

    # CE in Council submission vs Secretary s. 5F routing
    ext_months = ext_step_m * ext_granted
    max_ext_months = ext_step_m * ext_max
    raw_sub_ddl: dt.date | None = None
    eff_sub_ddl: dt.date | None = None
    sub_timely: bool | None = None
    base_sub_months: int | None = None

    if notice_kind == "boundary_adjustment_s5b" and not has_valid_unwithdrawn:
        auth_authority = "secretary_for_development_s5f"
        ce_sub_required = False
        regime_slug = "part4_boundary_adjustment_s5f_no_objections"
        cite = citations["part4_adjustment_s5f"]
    else:
        auth_authority = "chief_executive_in_council"
        ce_sub_required = True
        if notice_kind == "proposal_s2a":
            regime_slug = "part2_proposal_s2a_s2g"
            cite = citations["part2_proposal"]
            if not parallel_cap131:
                base_sub_months = s2g_init_m
                base_end = _add_months_clamped(eff_obj_ddl, s2g_init_m)
                raw_sub_ddl = _add_months_clamped(base_end, ext_months)
        elif notice_kind == "amendment_s2c":
            assert init_pub_date is not None
            regime_slug = "part2_amendment_s2c_s2g"
            cite = citations["part2_amendment"]
            if not parallel_cap131:
                raw_init_obj = init_pub_date + dt.timedelta(days=obj_days)
                eff_init_obj = _rollover_open_day(raw_init_obj, holidays, weather)
                checked_years.update((raw_init_obj.year, eff_init_obj.year))
                limb_a = _add_months_clamped(eff_init_obj, s2g_init_m)
                limb_b = _add_months_clamped(eff_obj_ddl, s2g_amend_m)
                if limb_a >= limb_b:
                    base_sub_months = s2g_init_m
                    later_base = limb_a
                else:
                    base_sub_months = s2g_amend_m
                    later_base = limb_b
                raw_sub_ddl = _add_months_clamped(later_base, ext_months)
        else:
            regime_slug = "part4_boundary_adjustment_s5g_with_objections"
            cite = citations["part4_adjustment_s5g"]
            if not parallel_cap131:
                base_sub_months = s5g_adj_m
                base_end = _add_months_clamped(eff_obj_ddl, s5g_adj_m)
                raw_sub_ddl = _add_months_clamped(base_end, ext_months)

        if raw_sub_ddl is not None:
            eff_sub_ddl = _rollover_open_day(raw_sub_ddl, holidays, weather)
            checked_years.update((raw_sub_ddl.year, eff_sub_ddl.year))
            if sub_date is not None:
                sub_timely = sub_date <= eff_sub_ddl

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "proposal_objection_clock",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "notice_kind": notice_kind,
        "notice_publication_date": pub_date.isoformat(),
        "regime_applied": regime_slug,
        "statutory_procedure_applies": True,
        "objection_window_days": obj_days,
        "raw_objection_deadline": raw_obj_ddl.isoformat(),
        "effective_objection_deadline": eff_obj_ddl.isoformat(),
        "objection_rollover_applied": eff_obj_ddl > raw_obj_ddl,
        "objection_timely": obj_timely,
        "objection_valid": obj_valid,
        "compensation_ground_severed_invalid": comp_severed,
        "invalidity_reason": invalidity_reason,
        "reply_triggers_14d_window": reply_triggers,
        "reply_response_window_days": reply_days if reply_triggers else None,
        "raw_reply_response_deadline": raw_resp_ddl.isoformat() if raw_resp_ddl is not None else None,
        "effective_reply_response_deadline": eff_resp_ddl.isoformat() if eff_resp_ddl is not None else None,
        "response_treated_as_given": resp_given,
        "authorization_authority": auth_authority,
        "ce_submission_required": ce_sub_required,
        "cap131_submission_hold_active": parallel_cap131 and ce_sub_required,
        "cap131_authorization_hold_active": parallel_cap131,
        "base_submission_months": base_sub_months,
        "extension_months_added": ext_months if (ce_sub_required and not parallel_cap131) else 0,
        "max_extension_months": max_ext_months,
        "raw_submission_deadline": raw_sub_ddl.isoformat() if raw_sub_ddl is not None else None,
        "effective_submission_deadline": eff_sub_ddl.isoformat() if eff_sub_ddl is not None else None,
        "submission_timely": sub_timely,
        "statutory_citation": cite,
        "lean_theorems": list(_MODE1_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
        receipt["lean_theorems"] = []
    return receipt


def _eval_reversion_and_claims_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp import mcp_server

    cutoffs = facts["cutoffs"]
    windows = facts["windows"]
    limits = facts["limits"]
    citations = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_notice_m: int = limits["max_notice_months"]
    max_stip_d: int = limits["max_stipulated_claim_days"]
    max_weather: int = limits["max_weather_dates"]

    s4_min_m: int = windows["s4_3_statutory_min_notice_months"]
    s4_std_m: int = windows["s4_3_standard_practice_notice_months"]
    s6_1_days: int = windows["s6_1_authority_offer_or_notice_days"]
    s6_3a_days: int = windows["s6_3a_offer_acceptance_days"]
    s8_3_months: int = windows["s8_3_unnotified_claim_months"]
    s18a_months: int = windows["s18a_contiguous_application_months"]
    s17_5_months: int = windows["s17_5_treasury_unclaimed_months"]
    s18_months: int = windows["s18_absent_owner_months"]

    reform_cutoff = dt.date.fromisoformat(cutoffs["ord25_2023_commencement"])

    # Unconditionally validate weather list and primary parameters
    weather = _parse_weather_dates(arguments, max_weather, min_year, max_year)
    affixed_date = _parse_strict_iso(arguments.get("notice_affixed_date"), "notice_affixed_date", min_year, max_year)
    notice_months = _req_strict_int(
        arguments,
        "authorized_notice_months",
        min_val=s4_min_m,
        max_val=max_notice_m,
        default=s4_min_m,
    )
    interest_kind = req_enum(arguments, "land_interest_kind", LAND_INTEREST_KINDS, default="whole_lot_or_section")
    purchased_s4a = _req_strict_bool(arguments, "purchased_by_agreement_s4a", default=False)
    s6_kind = req_enum(arguments, "s6_action_kind", S6_ACTION_KINDS, default="none_notified_s8_route")

    reversion_date = _add_months_clamped(affixed_date, notice_months)
    s4_3a_publicity = affixed_date >= reform_cutoff

    post_reversion_keys = (
        "s6_action_date",
        "s6_offer_accepted",
        "s6_response_or_acceptance_date",
        "s6_notice_stipulated_days",
        "s6_claim_submitted_date",
        "s6_agreement_reached",
        "s8_claim_submitted_date",
        "ce_extended_s8_deadline_date",
        "s18a_application_date",
        "ce_extended_s18a_deadline_date",
        "s17_2_collection_notice_expiry_date",
        "determination_date",
    )

    if purchased_s4a:
        if s6_kind != "none_notified_s8_route":
            raise ValueError("s6_action_kind must not be offer/claim_notice when purchased_by_agreement_s4a=true.")
        for k in post_reversion_keys:
            if k in arguments:
                raise ValueError(f"Field '{k}' is not allowed when purchased_by_agreement_s4a=true (no s. 5 reversion).")
        return {
            "ok": True,
            "rule_id": RULE_ID,
            "mode": "reversion_and_claim_clocks",
            "verification_tier": VERIFICATION_TIER_PROVED,
            "notice_affixed_date": affixed_date.isoformat(),
            "statutory_min_notice_months": s4_min_m,
            "standard_practice_notice_months": s4_std_m,
            "authorized_notice_months": notice_months,
            "ce_longer_period_authorized": notice_months > s4_min_m,
            "s4_3a_enhanced_publicity_required": s4_3a_publicity,
            "reversion_occurs": False,
            "reversion_date": None,
            "reversion_vesting_entity": "none_purchased_under_s4a",
            "s6_action_kind": s6_kind,
            "s6_authority_28d_raw_deadline": None,
            "s6_authority_28d_effective_deadline": None,
            "s6_authority_action_timely": None,
            "s6_offer_acceptance_28d_raw_deadline": None,
            "s6_offer_acceptance_28d_effective_deadline": None,
            "s6_offer_accepted_in_time": None,
            "s6_claim_notice_effective_deadline": None,
            "s6_claim_submitted_in_time": None,
            "s8_unnotified_1y_raw_deadline": None,
            "s8_unnotified_1y_effective_deadline": None,
            "s8_governing_deadline": None,
            "s8_claim_timely": None,
            "lands_tribunal_referral_open": False,
            "s18a_regime_in_force": False,
            "s18a_1y_raw_deadline": None,
            "s18a_1y_effective_deadline": None,
            "s18a_effective_deadline_date": None,
            "s18a_application_timely": None,
            "s17_5_treasury_5y_raw_deadline": None,
            "s17_5_treasury_5y_effective_deadline": None,
            "s18_absent_owner_6m_raw_date": None,
            "s18_absent_owner_6m_date": None,
            "statutory_citation": citations["reversion_and_claims"],
            "lean_theorems": list(_MODE2_THEOREMS),
            "fact_provenance": [fact_pin_for(FACT_FILE)],
        }

    # Validate sub-mode keys by s6_action_kind
    if s6_kind == "none_notified_s8_route":
        for k in (
            "s6_action_date",
            "s6_offer_accepted",
            "s6_response_or_acceptance_date",
            "s6_notice_stipulated_days",
            "s6_claim_submitted_date",
            "s6_agreement_reached",
        ):
            if k in arguments:
                raise ValueError(f"Field '{k}' is not allowed for s6_action_kind='none_notified_s8_route'.")
    elif s6_kind == "offer_s6_1_a":
        for k in (
            "s6_notice_stipulated_days",
            "s6_claim_submitted_date",
            "s6_agreement_reached",
            "s8_claim_submitted_date",
            "ce_extended_s8_deadline_date",
        ):
            if k in arguments:
                raise ValueError(f"Field '{k}' is not allowed for s6_action_kind='offer_s6_1_a'.")
        if "s6_action_date" not in arguments:
            raise ValueError("Field 's6_action_date' is required for s6_action_kind='offer_s6_1_a'.")
    else:  # claim_notice_s6_1_b
        for k in (
            "s6_offer_accepted",
            "s6_response_or_acceptance_date",
            "s8_claim_submitted_date",
            "ce_extended_s8_deadline_date",
        ):
            if k in arguments:
                raise ValueError(f"Field '{k}' is not allowed for s6_action_kind='claim_notice_s6_1_b'.")
        if "s6_action_date" not in arguments:
            raise ValueError("Field 's6_action_date' is required for s6_action_kind='claim_notice_s6_1_b'.")

    holidays = mcp_server.load_holidays()
    checked_years: set[int] = set()

    vesting_entity = (
        "The_Financial_Secretary_Incorporated"
        if interest_kind == "undivided_share"
        else "HKSAR_Government"
    )

    s6_raw_28 = reversion_date + dt.timedelta(days=s6_1_days)
    s6_eff_28 = _rollover_open_day(s6_raw_28, holidays, weather)
    checked_years.update((s6_raw_28.year, s6_eff_28.year))

    s8_raw_1y = _add_months_clamped(reversion_date, s8_3_months)
    s8_eff_1y = _rollover_open_day(s8_raw_1y, holidays, weather)
    checked_years.update((s8_raw_1y.year, s8_eff_1y.year))

    s18a_raw_1y = _add_months_clamped(reversion_date, s18a_months)
    s18a_eff_1y = _rollover_open_day(s18a_raw_1y, holidays, weather)
    checked_years.update((s18a_raw_1y.year, s18a_eff_1y.year))

    s6_action_timely: bool | None = None
    s6_offer_raw_28: dt.date | None = None
    s6_offer_eff_28: dt.date | None = None
    s6_offer_accepted_in_time: bool | None = None
    s6_claim_notice_eff: dt.date | None = None
    s6_claim_in_time: bool | None = None
    s8_gov_ddl: dt.date | None = None
    s8_claim_timely: bool | None = None
    tribunal_open = False

    if s6_kind == "offer_s6_1_a":
        action_date = _parse_strict_iso(arguments.get("s6_action_date"), "s6_action_date", min_year, max_year)
        if action_date < reversion_date:
            raise ValueError("s6_action_date must be >= reversion_date.")
        s6_action_timely = action_date <= s6_eff_28
        s6_offer_raw_28 = action_date + dt.timedelta(days=s6_3a_days)
        s6_offer_eff_28 = _rollover_open_day(s6_offer_raw_28, holidays, weather)
        checked_years.update((s6_offer_raw_28.year, s6_offer_eff_28.year))

        accepted = _req_strict_bool(arguments, "s6_offer_accepted", default=False)
        resp_date = _parse_optional_iso(arguments, "s6_response_or_acceptance_date", min_year, max_year)
        if resp_date is not None and resp_date < action_date:
            raise ValueError("s6_response_or_acceptance_date must be >= s6_action_date.")
        if accepted and resp_date is None:
            raise ValueError("s6_response_or_acceptance_date is required when s6_offer_accepted=true.")
        if accepted and resp_date is not None:
            s6_offer_accepted_in_time = resp_date <= s6_offer_eff_28
        else:
            s6_offer_accepted_in_time = False
        tribunal_open = not s6_offer_accepted_in_time

    elif s6_kind == "claim_notice_s6_1_b":
        action_date = _parse_strict_iso(arguments.get("s6_action_date"), "s6_action_date", min_year, max_year)
        if action_date < reversion_date:
            raise ValueError("s6_action_date must be >= reversion_date.")
        s6_action_timely = action_date <= s6_eff_28
        stip_days: int | None = None
        if "s6_notice_stipulated_days" in arguments:
            stip_days = _req_strict_int(arguments, "s6_notice_stipulated_days", min_val=1, max_val=max_stip_d)
            raw_stip = action_date + dt.timedelta(days=stip_days)
            s6_claim_notice_eff = _rollover_open_day(raw_stip, holidays, weather)
            checked_years.update((raw_stip.year, s6_claim_notice_eff.year))
        s6_sub = _parse_optional_iso(arguments, "s6_claim_submitted_date", min_year, max_year)
        if s6_sub is not None and s6_sub < action_date:
            raise ValueError("s6_claim_submitted_date must be >= s6_action_date.")
        if s6_sub is not None and s6_claim_notice_eff is not None:
            s6_claim_in_time = s6_sub <= s6_claim_notice_eff
        agreed = _req_strict_bool(arguments, "s6_agreement_reached", default=False)
        tribunal_open = not agreed

    else:  # none_notified_s8_route
        ce_ext = _parse_optional_iso(arguments, "ce_extended_s8_deadline_date", min_year, max_year)
        if ce_ext is not None and ce_ext < s8_eff_1y:
            raise ValueError("ce_extended_s8_deadline_date must be >= s8_unnotified_1y_effective_deadline.")
        s8_gov_ddl = ce_ext if ce_ext is not None else s8_eff_1y
        s8_sub = _parse_optional_iso(arguments, "s8_claim_submitted_date", min_year, max_year)
        if s8_sub is not None:
            if s8_sub < reversion_date:
                raise ValueError("s8_claim_submitted_date must be >= reversion_date.")
            s8_claim_timely = s8_sub <= s8_gov_ddl
            tribunal_open = s8_claim_timely
        else:
            tribunal_open = False

    # s. 18A contiguous/adjacent land application (eff. 2023-09-01; s. 23(4)(a) covers prior s. 3 orders)
    ce_ext_s18a = _parse_optional_iso(arguments, "ce_extended_s18a_deadline_date", min_year, max_year)
    if ce_ext_s18a is not None:
        if ce_ext_s18a < s18a_raw_1y:
            raise ValueError("ce_extended_s18a_deadline_date must be >= s18a_1y_raw_deadline.")
        ce_ext_s18a_eff = _rollover_open_day(ce_ext_s18a, holidays, weather)
        checked_years.update((ce_ext_s18a.year, ce_ext_s18a_eff.year))
        s18a_eff_deadline = ce_ext_s18a_eff if ce_ext_s18a_eff >= s18a_eff_1y else s18a_eff_1y
    else:
        s18a_eff_deadline = s18a_eff_1y

    s18a_app = _parse_optional_iso(arguments, "s18a_application_date", min_year, max_year)
    if s18a_app is not None:
        if s18a_app < reversion_date:
            raise ValueError("s18a_application_date must be >= reversion_date.")
        s18a_in_force = s18a_app >= reform_cutoff
        s18a_timely: bool | None = s18a_in_force and (s18a_app <= s18a_eff_deadline)
    else:
        s18a_in_force = s18a_eff_deadline >= reform_cutoff
        s18a_timely = None

    # s. 17(5) 5-year Treasury unclaimed clock (optional)
    s17_2_exp = _parse_optional_iso(arguments, "s17_2_collection_notice_expiry_date", min_year, max_year)
    s17_5_raw: dt.date | None = None
    s17_5_eff: dt.date | None = None
    if s17_2_exp is not None:
        if s17_2_exp < reversion_date:
            raise ValueError("s17_2_collection_notice_expiry_date must be >= reversion_date.")
        s17_5_raw = _add_months_clamped(s17_2_exp, s17_5_months)
        s17_5_eff = _rollover_open_day(s17_5_raw, holidays, weather)
        checked_years.update((s17_5_raw.year, s17_5_eff.year))

    # s. 18 6-month absent/unclaimed owner clock (optional, with Cap. 1 s. 71(1)(b) rollover)
    det_date = _parse_optional_iso(arguments, "determination_date", min_year, max_year)
    s18_6m_raw: dt.date | None = None
    s18_6m_eff: dt.date | None = None
    if det_date is not None:
        if det_date < reversion_date:
            raise ValueError("determination_date must be >= reversion_date.")
        s18_6m_raw = _add_months_clamped(det_date, s18_months)
        s18_6m_eff = _rollover_open_day(s18_6m_raw, holidays, weather)
        checked_years.update((s18_6m_raw.year, s18_6m_eff.year))

    receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "reversion_and_claim_clocks",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "notice_affixed_date": affixed_date.isoformat(),
        "statutory_min_notice_months": s4_min_m,
        "standard_practice_notice_months": s4_std_m,
        "authorized_notice_months": notice_months,
        "ce_longer_period_authorized": notice_months > s4_min_m,
        "s4_3a_enhanced_publicity_required": s4_3a_publicity,
        "reversion_occurs": True,
        "reversion_date": reversion_date.isoformat(),
        "reversion_vesting_entity": vesting_entity,
        "s6_action_kind": s6_kind,
        "s6_authority_28d_raw_deadline": s6_raw_28.isoformat(),
        "s6_authority_28d_effective_deadline": s6_eff_28.isoformat(),
        "s6_authority_action_timely": s6_action_timely,
        "s6_offer_acceptance_28d_raw_deadline": s6_offer_raw_28.isoformat() if s6_offer_raw_28 is not None else None,
        "s6_offer_acceptance_28d_effective_deadline": (
            s6_offer_eff_28.isoformat() if s6_offer_eff_28 is not None else None
        ),
        "s6_offer_accepted_in_time": s6_offer_accepted_in_time,
        "s6_claim_notice_effective_deadline": s6_claim_notice_eff.isoformat() if s6_claim_notice_eff is not None else None,
        "s6_claim_submitted_in_time": s6_claim_in_time,
        "s8_unnotified_1y_raw_deadline": s8_raw_1y.isoformat(),
        "s8_unnotified_1y_effective_deadline": s8_eff_1y.isoformat(),
        "s8_governing_deadline": s8_gov_ddl.isoformat() if s8_gov_ddl is not None else None,
        "s8_claim_timely": s8_claim_timely,
        "lands_tribunal_referral_open": tribunal_open,
        "s18a_regime_in_force": s18a_in_force,
        "s18a_1y_raw_deadline": s18a_raw_1y.isoformat(),
        "s18a_1y_effective_deadline": s18a_eff_1y.isoformat(),
        "s18a_effective_deadline_date": s18a_eff_deadline.isoformat(),
        "s18a_application_timely": s18a_timely,
        "s17_5_treasury_5y_raw_deadline": s17_5_raw.isoformat() if s17_5_raw is not None else None,
        "s17_5_treasury_5y_effective_deadline": s17_5_eff.isoformat() if s17_5_eff is not None else None,
        "s18_absent_owner_6m_raw_date": s18_6m_raw.isoformat() if s18_6m_raw is not None else None,
        "s18_absent_owner_6m_date": s18_6m_eff.isoformat() if s18_6m_eff is not None else None,
        "statutory_citation": citations["reversion_and_claims"],
        "lean_theorems": list(_MODE2_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE), fact_pin_for(HOLIDAY_FILE)],
    }
    mcp_server._apply_holiday_coverage_guard(
        receipt, tuple(sorted(checked_years)), mcp_server.load_holiday_coverage_years()
    )
    if receipt.get("holiday_coverage_complete") is False:
        receipt["verification_tier"] = VERIFICATION_TIER_STEP_DOWN
        receipt["lean_theorems"] = []
    return receipt


def _eval_valuation_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    citations = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_cents: int = limits["max_amount_cents"]
    ord5_1984_cutoff = dt.date.fromisoformat(cutoffs["ord5_1984_commencement"])

    order_date = _parse_strict_iso(arguments.get("resumption_order_date"), "resumption_order_date", min_year, max_year)
    omv = _req_strict_int(arguments, "open_market_value_cents", min_val=0, max_val=max_cents)
    blight_addback = _req_strict_int(
        arguments, "cap131_zoning_blight_addback_cents", min_val=0, max_val=max_cents, default=0
    )
    easement = _req_strict_int(arguments, "easement_value_cents", min_val=0, max_val=max_cents, default=0)
    severance = _req_strict_int(arguments, "severance_loss_cents", min_val=0, max_val=max_cents, default=0)
    business = _req_strict_int(arguments, "business_removal_loss_cents", min_val=0, max_val=max_cents, default=0)
    moving = _req_strict_int(
        arguments, "moving_and_acquisition_expenses_cents", min_val=0, max_val=max_cents, default=0
    )
    prof_costs = _req_strict_int(arguments, "professional_costs_cents", min_val=0, max_val=max_cents, default=0)
    compulsory_claimed = _req_strict_int(
        arguments, "compulsory_allowance_claimed_cents", min_val=0, max_val=max_cents, default=0
    )
    illegal_use = _req_strict_int(arguments, "illegal_lease_use_uplift_cents", min_val=0, max_val=max_cents, default=0)
    illegal_rental = _req_strict_int(
        arguments, "illegal_rental_enhancement_cents", min_val=0, max_val=max_cents, default=0
    )
    expectancy = _req_strict_int(
        arguments, "discretionary_expectancy_claimed_cents", min_val=0, max_val=max_cents, default=0
    )
    expectancy_as_of_right = _req_strict_bool(arguments, "expectancy_enforceable_as_of_right", default=False)
    post_s4_imp = _req_strict_int(
        arguments, "post_s4_notice_improvement_cents", min_val=0, max_val=max_cents, default=0
    )
    imp_for_repair = _req_strict_bool(arguments, "improvement_necessary_for_repair", default=False)
    unfit = _req_strict_bool(arguments, "unfit_for_habitation", default=False)

    if unfit:
        if "site_and_materials_value_cents" not in arguments:
            raise ValueError("Field 'site_and_materials_value_cents' is required when unfit_for_habitation=true.")
        if "nuisance_or_repair_abatement_cost_cents" in arguments:
            raise ValueError(
                "Field 'nuisance_or_repair_abatement_cost_cents' is not allowed when unfit_for_habitation=true (s. 11(3)(c) overrides s. 11(3)(b))."
            )
        site_and_materials: int | None = _req_strict_int(
            arguments, "site_and_materials_value_cents", min_val=0, max_val=max_cents
        )
        abatement_input = 0
    else:
        if "site_and_materials_value_cents" in arguments:
            raise ValueError("Field 'site_and_materials_value_cents' is only allowed when unfit_for_habitation=true.")
        site_and_materials = None
        abatement_input = _req_strict_int(
            arguments, "nuisance_or_repair_abatement_cost_cents", min_val=0, max_val=max_cents, default=0
        )

    ord5_in_force = order_date >= ord5_1984_cutoff

    # Allowed vs disallowed heads
    disallowed_s12a = compulsory_claimed
    disallowed_s12b = illegal_use
    disallowed_s11_3a = illegal_rental
    allowed_expectancy = expectancy if expectancy_as_of_right else 0
    disallowed_s12c = 0 if expectancy_as_of_right else expectancy
    allowed_post_s4 = post_s4_imp if imp_for_repair else 0
    disallowed_s11_1b = 0 if imp_for_repair else post_s4_imp
    allowed_moving = moving if ord5_in_force else 0
    allowed_prof = prof_costs if ord5_in_force else 0
    disallowed_pre_1984 = 0 if ord5_in_force else (moving + prof_costs)

    gross_claimed = (
        omv
        + blight_addback
        + compulsory_claimed
        + illegal_use
        + illegal_rental
        + expectancy
        + post_s4_imp
        + easement
        + severance
        + business
        + moving
        + prof_costs
    )

    if unfit:
        assert site_and_materials is not None
        assessed_land = site_and_materials
        s11_3b_deduction = 0
    else:
        pre_abatement_land = omv + blight_addback + allowed_expectancy + allowed_post_s4
        s11_3b_deduction = abatement_input if abatement_input <= pre_abatement_land else pre_abatement_land
        assessed_land = pre_abatement_land - s11_3b_deduction

    interest_bearing = assessed_land + easement + severance + business + allowed_moving
    non_interest_bearing_costs = allowed_prof
    total_comp = interest_bearing + non_interest_bearing_costs
    total_disallowed = (
        disallowed_s12a
        + disallowed_s12b
        + disallowed_s11_3a
        + disallowed_s12c
        + disallowed_s11_1b
        + disallowed_pre_1984
    )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "valuation_and_exclusions",
        "verification_tier": VERIFICATION_TIER_PROVED,
        "resumption_order_date": order_date.isoformat(),
        "ord5_1984_s10_2e_in_force": ord5_in_force,
        "unfit_for_habitation_s11_3c_applied": unfit,
        "gross_claimed_cents": gross_claimed,
        "assessed_land_and_building_cents": assessed_land,
        "s12_aa_blight_addback_applied_cents": 0 if unfit else blight_addback,
        "s11_3b_abatement_deduction_cents": s11_3b_deduction,
        "allowed_expectancy_s12c_proviso_cents": 0 if unfit else allowed_expectancy,
        "allowed_post_s4_repair_s11_1b_cents": 0 if unfit else allowed_post_s4,
        "allowed_moving_expenses_s10_2e_i_cents": allowed_moving,
        "disallowed_s12a_compulsory_cents": disallowed_s12a,
        "disallowed_s12b_illegal_use_cents": disallowed_s12b,
        "disallowed_s11_3a_illegal_rental_cents": disallowed_s11_3a,
        "disallowed_s12c_expectancy_cents": disallowed_s12c,
        "disallowed_s11_1b_improvement_cents": disallowed_s11_1b,
        "disallowed_pre_1984_s10_2e_cents": disallowed_pre_1984,
        "total_disallowed_exclusions_cents": total_disallowed,
        "interest_bearing_compensation_cents": interest_bearing,
        "non_interest_bearing_costs_cents": non_interest_bearing_costs,
        "total_statutory_compensation_cents": total_comp,
        "statutory_citation": citations["valuation_rules"],
        "lean_theorems": list(_MODE3_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def _eval_statutory_interest_mode(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    cutoffs = facts["cutoffs"]
    limits = facts["limits"]
    citations = facts["citations"]

    min_year: int = limits["min_year"]
    max_year: int = limits["max_year"]
    max_cents: int = limits["max_amount_cents"]
    max_rate_bps: int = limits["max_rate_bps"]
    bps_denom: int = limits["bps_denominator"]
    day_basis: int = limits["day_count_basis_days"]
    max_carry_days: int = limits["max_non_publication_carryforward_days"]

    ord5_1984_cutoff = dt.date.fromisoformat(cutoffs["ord5_1984_commencement"])
    reform_cutoff = dt.date.fromisoformat(cutoffs["ord25_2023_commencement"])

    rev_date = _parse_strict_iso(arguments.get("reversion_date"), "reversion_date", min_year, max_year)
    end_date = _parse_strict_iso(arguments.get("accrual_end_date"), "accrual_end_date", min_year, max_year)
    if end_date < rev_date:
        raise ValueError("accrual_end_date must be >= reversion_date.")

    order_date = _parse_optional_iso(arguments, "resumption_order_date", min_year, max_year)
    if order_date is not None and order_date > rev_date:
        raise ValueError("resumption_order_date must be <= reversion_date.")
    effective_order_date = order_date if order_date is not None else rev_date
    ord5_in_force = effective_order_date >= ord5_1984_cutoff

    principal = _req_strict_int(arguments, "compensation_principal_cents", min_val=0, max_val=max_cents)
    prof_costs = _req_strict_int(arguments, "professional_costs_cents", min_val=0, max_val=max_cents, default=0)
    recoverable_prof_costs = prof_costs if ord5_in_force else 0
    s10_2e_pre_1984_excluded = not ord5_in_force

    has_prov_date = "provisional_payment_date" in arguments
    has_prov_cents = "provisional_payment_cents" in arguments
    if has_prov_date != has_prov_cents:
        raise ValueError("provisional_payment_date and provisional_payment_cents must be supplied together.")

    prov_date: dt.date | None = None
    prov_cents = 0
    if has_prov_date:
        if not ord5_in_force:
            raise ValueError(
                "s. 16A provisional payment is not available for resumptions ordered before 1984-01-13 (Ord. No. 5 of 1984)."
            )
        prov_date = _parse_strict_iso(
            arguments.get("provisional_payment_date"), "provisional_payment_date", min_year, max_year
        )
        if prov_date < rev_date or prov_date > end_date:
            raise ValueError("provisional_payment_date must satisfy reversion_date <= provisional_payment_date <= accrual_end_date.")
        prov_cents = _req_strict_int(arguments, "provisional_payment_cents", min_val=0, max_val=max_cents)

    total_days = (end_date - rev_date).days
    post_2023 = rev_date >= reform_cutoff
    if post_2023:
        for k in ("legacy_note_issuing_24h_call_floor_bps", "legacy_awarded_rate_bps"):
            if k in arguments:
                raise ValueError(f"Field '{k}' is only allowed for pre-2023-09-01 reversions (s. 23(3)).")
        if "hkab_1m_hibor_bps" not in arguments:
            raise ValueError("Field 'hkab_1m_hibor_bps' is required for reversion_date >= 2023-09-01.")
        rate1_bps = _req_strict_int(arguments, "hkab_1m_hibor_bps", min_val=0, max_val=max_rate_bps)
        if "segment2_hkab_1m_hibor_bps" in arguments:
            if not has_prov_date:
                raise ValueError("Field 'segment2_hkab_1m_hibor_bps' requires provisional_payment_date.")
            rate2_bps = _req_strict_int(arguments, "segment2_hkab_1m_hibor_bps", min_val=0, max_val=max_rate_bps)
        else:
            rate2_bps = rate1_bps
        carryforward = _req_strict_bool(arguments, "is_non_publication_day_carryforward", default=False)
        if carryforward and total_days > max_carry_days:
            raise ValueError(
                f"is_non_publication_day_carryforward=true cannot apply over a {total_days}-day span "
                f"(max {max_carry_days} days; Cap. 124 ss. 16A(1A) & 17(3A) carryforward applies only to non-publication days)."
            )
        floor_enforced = False
        regime_slug = "reformed_hkab_1m_hibor_daily"
        cite = citations["interest_reformed_2023"]
    else:
        for k in ("hkab_1m_hibor_bps", "segment2_hkab_1m_hibor_bps", "is_non_publication_day_carryforward"):
            if k in arguments:
                raise ValueError(f"Field '{k}' is only allowed for reversion_date >= 2023-09-01 (s. 23(3)).")
        if "legacy_note_issuing_24h_call_floor_bps" not in arguments:
            raise ValueError(
                "Field 'legacy_note_issuing_24h_call_floor_bps' is required for reversion_date < 2023-09-01."
            )
        floor_bps = _req_strict_int(arguments, "legacy_note_issuing_24h_call_floor_bps", min_val=0, max_val=max_rate_bps)
        awarded_bps = _req_strict_int(
            arguments, "legacy_awarded_rate_bps", min_val=0, max_val=max_rate_bps, default=floor_bps
        )
        floor_enforced = awarded_bps < floor_bps
        rate1_bps = floor_bps if floor_enforced else awarded_bps
        rate2_bps = rate1_bps
        carryforward = False
        regime_slug = "legacy_note_issuing_24h_call_floor"
        cite = citations["interest_legacy_2001"]

    const_rate_approx = post_2023 and (total_days > 1)
    verif_tier = VERIFICATION_TIER_STEP_DOWN if const_rate_approx else VERIFICATION_TIER_PROVED
    theorems_out = [] if const_rate_approx else list(_MODE4_THEOREMS)

    if prov_date is None:
        seg1_days = total_days
        seg2_days = 0
        prov_interest = 0
        reduced_principal = principal
        overpay_recoverable = 0
        bal_int_seg1 = _daily_simple_interest_cents(principal, rate1_bps, seg1_days, bps_denom, day_basis)
        bal_int_seg2 = 0
        total_interest = bal_int_seg1
        net_final_payable = principal + bal_int_seg1 + recoverable_prof_costs
    else:
        seg1_days = (prov_date - rev_date).days
        seg2_days = (end_date - prov_date).days
        prov_interest = _daily_simple_interest_cents(prov_cents, rate1_bps, seg1_days, bps_denom, day_basis)
        if prov_cents <= principal:
            reduced_principal = principal - prov_cents
            overpay_recoverable = 0
            bal_int_seg1 = _daily_simple_interest_cents(reduced_principal, rate1_bps, seg1_days, bps_denom, day_basis)
            bal_int_seg2 = _daily_simple_interest_cents(reduced_principal, rate2_bps, seg2_days, bps_denom, day_basis)
            total_interest = prov_interest + bal_int_seg1 + bal_int_seg2
            net_final_payable = reduced_principal + bal_int_seg1 + bal_int_seg2 + recoverable_prof_costs
        else:
            reduced_principal = 0
            overpay_recoverable = prov_cents - principal
            bal_int_seg1 = 0
            bal_int_seg2 = 0
            total_interest = _daily_simple_interest_cents(principal, rate1_bps, seg1_days, bps_denom, day_basis)
            net_final_payable = recoverable_prof_costs

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "mode": "statutory_interest",
        "verification_tier": verif_tier,
        "resumption_order_date": order_date.isoformat() if order_date is not None else None,
        "ord5_1984_in_force": ord5_in_force,
        "s10_2e_pre_1984_excluded": s10_2e_pre_1984_excluded,
        "reversion_date": rev_date.isoformat(),
        "accrual_end_date": end_date.isoformat(),
        "regime_applied": regime_slug,
        "constant_rate_approximation_applied": const_rate_approx,
        "is_non_publication_day_carryforward": carryforward,
        "legacy_statutory_floor_enforced": floor_enforced,
        "effective_segment1_rate_bps": rate1_bps,
        "effective_segment2_rate_bps": rate2_bps,
        "day_count_basis_days": day_basis,
        "total_accrual_days": total_days,
        "segment1_days": seg1_days,
        "segment2_days": seg2_days,
        "compensation_principal_cents": principal,
        "professional_costs_cents": prof_costs,
        "recoverable_professional_costs_cents": recoverable_prof_costs,
        "interest_on_professional_costs_cents": 0,
        "provisional_payment_date": prov_date.isoformat() if prov_date is not None else None,
        "provisional_payment_cents": prov_cents,
        "provisional_interest_paid_s16a_1b_cents": prov_interest,
        "reduced_principal_after_provisional_cents": reduced_principal,
        "overpayment_recoverable_s16a_4_cents": overpay_recoverable,
        "balance_interest_segment1_cents": bal_int_seg1,
        "balance_interest_segment2_cents": bal_int_seg2,
        "total_interest_on_compensation_cents": total_interest,
        "net_final_settlement_payable_cents": net_final_payable,
        "statutory_citation": cite,
        "lean_theorems": theorems_out,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


def eval_cap124_lands_resumption(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    mode = req_enum(arguments, "mode", MODES)
    _reject_nulls_and_unknown_keys(arguments, mode)
    facts = load_fact_json(FACT_FILE)

    if mode == "proposal_objection_clock":
        return _eval_proposal_objection_mode(arguments, facts)
    if mode == "reversion_and_claim_clocks":
        return _eval_reversion_and_claims_mode(arguments, facts)
    if mode == "valuation_and_exclusions":
        return _eval_valuation_mode(arguments, facts)
    return _eval_statutory_interest_mode(arguments, facts)


HANDLERS = {
    "hk_cap124_lands_resumption_eval": eval_cap124_lands_resumption,
}
