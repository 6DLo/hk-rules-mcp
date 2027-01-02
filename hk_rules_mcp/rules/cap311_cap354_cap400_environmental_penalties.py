"""Clean-room Cap. 603, Cap. 354, Cap. 311 & Cap. 400 Hong Kong environmental penalty gates.

Covers four primary-source-verified environmental statutes (exact integer cents, 0 floats):
- Cap. 603 Product Eco-responsibility Ordinance Part 6 (Regulated Plastic Products; added by
  Ord. No. 27 of 2023 s. 36; Phase 1 commenced 2024-04-22 via L.N. 3 of 2024 — NOT Cap. 354):
  * Substantive offences: s. 67(1) (manufacture), s. 73(1) (tableware supply/display),
    s. 77(1) (Sch. 10 Pt. 7 plastic products), s. 77(2) (oxo-degradable plastic products),
    s. 80(1) (free PE gloves / promotional plastic-wrapped tissue packs), s. 82(1) (hotel/
    guesthouse charge duty) — all carry Level 6 max fine (HK$100,000, 0m imprisonment).
  * Fixed penalty regime (Div. 7 ss. 83-91): applies ONLY to ss. 73(1), 77(1), 80(1), 82(1)
    (excludes s. 67(1) manufacture and s. 77(2) oxo-degradable plastics):
    - Penalty notice (s. 83(2)): HK$2,000 within 21 days (s. 84 discharge)
    - Demand notice (s. 86(2)-(3)): HK$2,000 within 10 days (6-month service limit, s. 87)
    - Magistrate recovery order (s. 89(2)): HK$2,000 + HK$2,000 additional + HK$300 costs
      = HK$4,300 within 14 days (14-day review window under s. 91(2))
  * Medical/disability statutory exceptions: s. 71 (tableware) and s. 74(2)(d) (Sch. 10 Pt. 7).
  * Non-statutory EPD administrative policy (`facts/cap603_epd_plastics_enforcement_policy.json`):
    6-month adaptation period (2024-04-22..2024-10-21) prioritized publicity/education without
    suspending statutory commencement; from 2024-10-22, 10-working-day written warning precedes FPN.
- Cap. 354 Waste Disposal Ordinance court offence ceilings (disjoint from Cap. 570 FPN in
  `cap227_magistrates_summary_bars.py`):
  * ss. 16, 16A & 16B (s. 16B commenced 2014-08-04, Ord. No. 19 of 2013, >20 m^2 private-lot
    construction waste): s. 18(1) HK$200k + 6m (first), HK$500k + 6m (subsequent), +HK$10k/day.
  * s. 17 chemical waste notice: s. 18(1A) Level 6 HK$100k / 0m (first), HK$200k + 6m (subsequent),
    +HK$10k/day.
  * s. 18(2) emergency public-danger defence applies to ss. 16, 16A, 16B, 17 (NOT Part IVA s. 20E).
  * s. 20E(1) unpermitted import/export: HK$200k + 6m (first), HK$500k + 24m (subsequent), 0/day.
- Cap. 311 Air Pollution Control Ordinance penalty ceilings:
  * s. 10(7)(a) abatement notice failure to cease polluting process: HK$500k + 12m + HK$100k/day.
  * s. 10(7)(b) other abatement notice breach: HK$100k / 0m (first), HK$200k + 6m (subsequent),
    +HK$20k/day; s. 10(5) requires written confirmation of verbal notices within 7 days.
  * ss. 12(2) (best practicable means) & 13(2) (unlicensed specified process): HK$200k + 6m + HK$20k/day.
  * ss. 30(2) (chimney/plant notice) & 30A (specified-process licence condition): HK$100k / 0m (first),
    HK$200k + 6m (subsequent), +HK$20k/day.
  * s. 30B(1) power-plant excess emission (Ord. No. 31 of 2008): HK$30k/tonne / 0m (first),
    HK$60k/tonne + 6m (subsequent), 0/day (excluded from Scheme of Control operating cost).
- Cap. 400 Noise Control Ordinance CNP restricted-hours & penalty gates:
  * s. 6(1) PME construction, s. 6(2) designated-area PCW, s. 6(3)-(4) percussive piling:
    restricted hours 19:00-07:00 Mon-Sat & all day Sundays/gazetted general holidays (Cap. 1 s. 3 /
    Cap. 149; merges locked 1823 Gazette holidays + `_apply_holiday_coverage_guard`).
    s. 6(4) bans percussive piling during restricted hours even with a CNP; s. 6(3) requires a CNP
    even in unrestricted daytime; s. 6(6) exempts domestic DIY single hand-held portable PME.
  * s. 6(5) & s. 13(7) penalties: Level 6 HK$100k (first), HK$200k (subsequent), +HK$20k/day,
    0m imprisonment; s. 13(5) requires >=21-day Noise Abatement Notice lead time.
  * s. 4 (23:00-07:00 & general holidays) & s. 5 (any time) domestic/public-place noise: Level 3 HK$10k.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
FACT_FILE = "facts/cap311_cap354_cap400_environmental_penalties.json"
EPD_POLICY_FACT_FILE = "facts/cap603_epd_plastics_enforcement_policy.json"
HOLIDAY_FACT_FILE = "facts/hk_public_holidays.json"
RULE_ID = "statutes.env.cap311_cap354_cap400_cap603_penalties"
VERIFICATION_TIER = "tier3_lean4_proved"

MAX_CONTINUING_DAYS = 3650
MAX_AREA_SQM = 1_000_000
MAX_EXCESS_TONNES = 1_000_000
MAX_HOLIDAY_DATES = 31

_CANONICAL_ISO_RE = re.compile(r"\A[0-9]{4}-[0-9]{2}-[0-9]{2}\Z")

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap603_part6_phase1_commencement": "2024-04-22",
    "cap603_epd_adaptation_end": "2024-10-21",
    "cap354_s16b_private_lot_commencement": "2014-08-04",
}

MODES: tuple[str, ...] = (
    "cap603_plastics_ban",
    "cap354_waste_disposal",
    "cap311_air_pollution",
    "cap400_noise_control",
)

PLASTICS_OFFENCES: tuple[str, ...] = (
    "s73_tableware_supply_display",
    "s77_other_plastic_supply_display",
    "s80_free_supply_or_promo_tissue",
    "s82_hotel_guesthouse_charge",
    "s67_prohibited_manufacture",
    "s77_oxo_degradable_supply_display",
)

PLASTICS_FPN_ELIGIBLE: frozenset[str] = frozenset(
    {
        "s73_tableware_supply_display",
        "s77_other_plastic_supply_display",
        "s80_free_supply_or_promo_tissue",
        "s82_hotel_guesthouse_charge",
    }
)

PLASTICS_MEDICAL_EXCEPTION_OFFENCES: frozenset[str] = frozenset(
    {
        "s73_tableware_supply_display",
        "s77_other_plastic_supply_display",
    }
)

PLASTICS_STAGES: tuple[str, ...] = (
    "penalty_notice",
    "demand_notice",
    "magistrate_recovery_order",
    "court_prosecution",
)

WASTE_OFFENCES: tuple[str, ...] = (
    "s16_unlicensed_waste_disposal",
    "s16a_unlawful_waste_deposition",
    "s16b_private_lot_construction_waste",
    "s17_chemical_waste_notice",
    "s20e_unpermitted_import_export",
)

AIR_OFFENCES: tuple[str, ...] = (
    "s10_abatement_notice_cease_operation",
    "s10_abatement_notice_other",
    "s12_best_practicable_means",
    "s13_unlicensed_specified_process",
    "s30_chimney_plant_notice",
    "s30a_licence_condition_breach",
    "s30b_power_plant_excess_emission",
)

NOISE_OFFENCES: tuple[str, ...] = (
    "s6_1_pme_construction",
    "s6_2_pcw_designated_area",
    "s6_3_4_percussive_piling",
    "s13_noise_abatement_notice",
    "s4_domestic_night_holiday",
    "s5_domestic_any_time",
)

NOISE_TIME_GATED_OFFENCES: frozenset[str] = frozenset(
    {
        "s6_1_pme_construction",
        "s6_2_pcw_designated_area",
        "s6_3_4_percussive_piling",
        "s4_domestic_night_holiday",
    }
)

NOISE_CNP_OFFENCES: frozenset[str] = frozenset(
    {
        "s6_1_pme_construction",
        "s6_2_pcw_designated_area",
        "s6_3_4_percussive_piling",
    }
)

NOISE_DIY_EXEMPT_OFFENCES: frozenset[str] = frozenset(
    {
        "s6_1_pme_construction",
        "s6_2_pcw_designated_area",
    }
)

_ALLOWED_BY_MODE: dict[str, frozenset[str]] = {
    "cap603_plastics_ban": frozenset(
        {
            "mode",
            "contravention_date",
            "plastics_offence",
            "enforcement_stage",
            "medical_or_disability_exception",
        }
    ),
    "cap354_waste_disposal": frozenset(
        {
            "mode",
            "offence_date",
            "waste_offence",
            "is_subsequent_conviction",
            "continuing_days",
            "deposited_area_sqm",
            "emergency_public_danger_notified",
        }
    ),
    "cap311_air_pollution": frozenset(
        {
            "mode",
            "air_offence",
            "is_subsequent_conviction",
            "continuing_days",
            "excess_emission_tonnes",
            "verbal_notice_unconfirmed_days",
        }
    ),
    "cap400_noise_control": frozenset(
        {
            "mode",
            "noise_offence",
            "activity_date",
            "local_minute_of_day",
            "has_valid_cnp",
            "in_designated_area",
            "domestic_diy_single_handheld_pme",
            "is_subsequent_conviction",
            "continuing_days",
            "notice_lead_days",
            "holiday_dates",
        }
    ),
}

_ALL_ALLOWED_KEYS = frozenset().union(*_ALLOWED_BY_MODE.values())

_THEOREMS_CAP603: tuple[str, ...] = (
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_pre_commencement_zero_penalties",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_adaptation_window_still_statutorily_in_force",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_non_fpn_offences_never_fpn_eligible",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_recovery_order_exact_430k_cents",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap603_medical_exception_only_for_s73_and_s77_1",
)

_THEOREMS_CAP354: tuple[str, ...] = (
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s16b_pre_commencement_zero_penalty",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s16b_exempt_at_or_below_20sqm",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_subsequent_fine_monotone",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s18_2_defence_inapplicable_to_s20e",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap354_s20e_subsequent_24m_and_zero_daily",
)

_THEOREMS_CAP311: tuple[str, ...] = (
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s10_cease_strictly_dominates_other",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_continuing_fine_linear_and_monotone",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s30b_subsequent_doubles_rate_per_tonne",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap311_s10_5_verbal_confirm_cutoff_7d",
)

_THEOREMS_CAP400: tuple[str, ...] = (
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_sunday_always_restricted",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_gazetted_holiday_always_restricted",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_daytime_non_holiday_unrestricted",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_4_percussive_piling_restricted_ignores_cnp",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s6_6_domestic_diy_exempts_pme_and_pcw",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_zero_imprisonment_across_all_offences",
    "HKRules.Rules.Cap354.EnvironmentalPenalties.cap400_s13_5_lead_days_gate",
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_environmental_penalties_eval",
        "description": (
            "Evaluates Hong Kong environmental statutory penalty gates (exact integer HK cents, 0 floats): "
            "Cap. 603 Part 6 2024-04-22 Phase 1 single-use plastics ban (Ord. No. 27 of 2023; L.N. 3 of 2024 — "
            "distinct from Cap. 354; HK$2,000 s. 83 FPN / HK$4,300 s. 89 recovery order / HK$100,000 Level 6 court "
            "fine; non-statutory EPD 6-month adaptation policy ending 2024-10-21 & 10-working-day warning split pin), "
            "Cap. 354 Waste Disposal court ceilings (ss. 16/16A/16B/17/18/20E, >20 m^2 s. 16B private-lot threshold "
            "from 2014-08-04, s. 18(2) defence), Cap. 311 Air Pollution Control ceilings (ss. 10(7)(a)-(b), 12(2), "
            "13(2), 30(2), 30A, 30B per-tonne excess emissions), and Cap. 400 Noise Control CNP restricted hours "
            "(19:00-07:00 & Sundays/gazetted general holidays via locked 1823 holidays, s. 6(4) percussive piling ban, "
            "s. 6(6) domestic DIY exemption, s. 13(5) 21-day NAN lead time, HK$100k/$200k + HK$20k/day, 0m prison)."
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
                        "Evaluation mode: cap603_plastics_ban, cap354_waste_disposal, "
                        "cap311_air_pollution, or cap400_noise_control."
                    ),
                },
                "contravention_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict canonical YYYY-MM-DD contravention date (1900..2100) for cap603_plastics_ban.",
                },
                "plastics_offence": {
                    "type": "string",
                    "enum": list(PLASTICS_OFFENCES),
                    "description": "Cap. 603 Part 6 regulated plastic products offence class.",
                },
                "enforcement_stage": {
                    "type": "string",
                    "enum": list(PLASTICS_STAGES),
                    "description": "Cap. 603 enforcement stage (default: penalty_notice).",
                },
                "medical_or_disability_exception": {
                    "type": "boolean",
                    "description": "Whether Cap. 603 s. 71 or s. 74(2)(d) medical/disability request exception applies.",
                },
                "offence_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict canonical YYYY-MM-DD offence date (1900..2100) for cap354_waste_disposal.",
                },
                "waste_offence": {
                    "type": "string",
                    "enum": list(WASTE_OFFENCES),
                    "description": "Cap. 354 Waste Disposal Ordinance offence class (court penalty ceilings).",
                },
                "deposited_area_sqm": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AREA_SQM,
                    "description": "Total construction waste area deposited on private lot in m^2 (required for s16b only).",
                },
                "emergency_public_danger_notified": {
                    "type": "boolean",
                    "description": "Cap. 354 s. 18(2) emergency public-danger disposal with prompt written notice to Director.",
                },
                "air_offence": {
                    "type": "string",
                    "enum": list(AIR_OFFENCES),
                    "description": "Cap. 311 Air Pollution Control Ordinance offence class.",
                },
                "excess_emission_tonnes": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_EXCESS_TONNES,
                    "description": "Excess pollutant tonnes over allowed emission cap (required for Cap. 311 s. 30B only).",
                },
                "verbal_notice_unconfirmed_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "description": "Optional days elapsed without written confirmation of a verbal s. 10 notice (7-day limit under s. 10(5)).",
                },
                "noise_offence": {
                    "type": "string",
                    "enum": list(NOISE_OFFENCES),
                    "description": "Cap. 400 Noise Control Ordinance offence class.",
                },
                "activity_date": {
                    "type": "string",
                    "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                    "description": "Strict canonical YYYY-MM-DD activity date (1900..2100) for Cap. 400 s. 6 & s. 4 checks.",
                },
                "local_minute_of_day": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 1439,
                    "description": "Exact HKT minute of day (0=00:00, 420=07:00, 1140=19:00, 1380=23:00, 1439=23:59).",
                },
                "has_valid_cnp": {
                    "type": "boolean",
                    "description": "Whether a valid Construction Noise Permit is in force and complied with (Cap. 400 s. 6).",
                },
                "in_designated_area": {
                    "type": "boolean",
                    "description": "Whether site is within a s. 8A designated area (Cap. 400 s. 6(2) PCW only; default true).",
                },
                "domestic_diy_single_handheld_pme": {
                    "type": "boolean",
                    "description": "Cap. 400 s. 6(6) domestic DIY owner/tenant/occupier single hand-held portable PME exemption.",
                },
                "notice_lead_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "description": "Optional days between NAN service and effective date (Cap. 400 s. 13(5) requires >=21 days).",
                },
                "holiday_dates": {
                    "type": "array",
                    "maxItems": MAX_HOLIDAY_DATES,
                    "items": {"type": "string", "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
                    "description": "Optional extra canonical YYYY-MM-DD general holiday dates merged with locked 1823 Gazette holidays.",
                },
                "is_subsequent_conviction": {
                    "type": "boolean",
                    "description": "Whether offender faces a second or subsequent conviction (default false).",
                },
                "continuing_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_DAYS,
                    "description": "Number of proven continuing offence days for statutory daily continuing fine (default 0).",
                },
            },
        },
    }
]


def _parse_strict_iso(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str) or not _CANONICAL_ISO_RE.match(raw):
        raise ValueError(f"{field} must be a canonical ASCII YYYY-MM-DD string")
    parsed = req_iso_date(raw, field)
    if parsed.year < 1900 or parsed.year > 2100:
        raise ValueError(f"{field} year must be between 1900 and 2100")
    return parsed


def _parse_holiday_dates(arguments: dict[str, Any]) -> list[dt.date]:
    if "holiday_dates" not in arguments:
        return []
    raw = arguments["holiday_dates"]
    if not isinstance(raw, list):
        raise ValueError("holiday_dates must be an array of canonical YYYY-MM-DD strings")
    if len(raw) > MAX_HOLIDAY_DATES:
        raise ValueError(f"holiday_dates exceeds maximum length of {MAX_HOLIDAY_DATES}")
    return [_parse_strict_iso(item, f"holiday_dates[{idx}]") for idx, item in enumerate(raw)]


def _check_allowed_keys(arguments: dict[str, Any], mode: str) -> None:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    for k, v in arguments.items():
        if v is None:
            raise ValueError(f"Field {k!r} cannot be null")
    unknown = sorted(set(arguments.keys()) - _ALL_ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown field(s): {', '.join(unknown)}")
    cross_mode = sorted(set(arguments.keys()) - _ALLOWED_BY_MODE[mode])
    if cross_mode:
        raise ValueError(f"Field(s) not allowed for mode={mode!r}: {', '.join(cross_mode)}")


def _base_result(
    *,
    mode: str,
    ordinance_cap: str,
    regime_applied: str,
    statutory_citation: str,
    statutory_offence_in_force: bool,
    offence_triggered: bool,
    base_max_fine_cents: int,
    daily_continuing_fine_cents: int,
    continuing_days: int,
    max_imprisonment_months: int,
    theorems: tuple[str, ...],
    provenance: list[dict[str, Any]],
) -> dict[str, Any]:
    total_continuing = daily_continuing_fine_cents * continuing_days
    return {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "ordinance_cap": ordinance_cap,
        "regime_applied": regime_applied,
        "statutory_citation": statutory_citation,
        "statutory_offence_in_force": statutory_offence_in_force,
        "offence_triggered": offence_triggered,
        "base_max_fine_cents": base_max_fine_cents,
        "daily_continuing_fine_cents": daily_continuing_fine_cents,
        "continuing_days": continuing_days,
        "total_continuing_fine_cents": total_continuing,
        "total_max_fine_cents": base_max_fine_cents + total_continuing,
        "max_imprisonment_months": max_imprisonment_months,
        "is_subsequent_conviction": None,
        "contravention_date": None,
        "plastics_offence": None,
        "enforcement_stage": None,
        "stage_available": None,
        "fixed_penalty_eligible": None,
        "fixed_penalty_cents": None,
        "additional_penalty_cents": None,
        "recovery_order_costs_cents": None,
        "total_fixed_penalty_payable_cents": None,
        "payment_window_days": None,
        "demand_notice_service_limit_months": None,
        "recovery_order_review_days": None,
        "statutory_exception_applies": None,
        "epd_adaptation_period_active": None,
        "epd_enforcement_posture": None,
        "epd_warning_rectification_working_days": None,
        "epd_policy_note": None,
        "offence_date": None,
        "waste_offence": None,
        "deposited_area_sqm": None,
        "s16b_area_threshold_sqm": None,
        "s16b_area_threshold_exceeded": None,
        "s18_2_emergency_defence_applies": None,
        "air_offence": None,
        "excess_emission_tonnes": None,
        "per_tonne_fine_cents": None,
        "s10_5_written_confirmation_limit_days": None,
        "s10_5_verbal_confirmation_overdue": None,
        "noise_offence": None,
        "activity_date": None,
        "local_minute_of_day": None,
        "is_sunday": None,
        "is_gazetted_general_holiday": None,
        "is_general_holiday": None,
        "in_restricted_hours": None,
        "cnp_required": None,
        "cnp_can_authorize": None,
        "s6_6_domestic_diy_exempt": None,
        "s13_5_min_lead_days": None,
        "s13_5_notice_lead_time_valid": None,
        "lean_theorems": list(theorems),
        "fact_provenance": provenance,
    }


def _eval_cap603_plastics_ban(
    arguments: dict[str, Any],
    facts: dict[str, Any],
    epd_policy: dict[str, Any],
) -> dict[str, Any]:
    contravention_date = _parse_strict_iso(arguments.get("contravention_date"), "contravention_date")
    plastics_offence = req_enum(arguments, "plastics_offence", PLASTICS_OFFENCES)
    enforcement_stage = req_enum(arguments, "enforcement_stage", PLASTICS_STAGES, default="penalty_notice")
    medical_exc = req_bool(arguments, "medical_or_disability_exception", default=False)

    commencement = _parse_strict_iso(facts["cutoffs"]["cap603_part6_phase1_commencement"], "cap603_commencement")
    adapt_start = _parse_strict_iso(epd_policy["adaptation_period_start"], "adaptation_period_start")
    adapt_end = _parse_strict_iso(epd_policy["adaptation_period_end"], "adaptation_period_end")
    warn_days: int = epd_policy["post_adaptation_warning_rectification_working_days"]
    policy_note: str = epd_policy["policy_note"]

    cfg = facts["cap603_plastics_ban"]
    fpn_cents: int = cfg["fixed_penalty_cents"]
    pn_days: int = cfg["penalty_notice_payment_days"]
    dn_days: int = cfg["demand_notice_payment_days"]
    dn_limit_months: int = cfg["demand_notice_service_limit_months"]
    add_pen_cents: int = cfg["recovery_order_additional_penalty_cents"]
    costs_cents: int = cfg["recovery_order_costs_cents"]
    ro_days: int = cfg["recovery_order_payment_days"]
    ro_review_days: int = cfg["recovery_order_review_days"]
    court_max_cents: int = cfg["court_max_fine_level6_cents"]
    max_prison_m: int = cfg["max_imprisonment_months"]
    citations: dict[str, str] = cfg["citations"]

    prov = [fact_pin_for(FACT_FILE), fact_pin_for(EPD_POLICY_FACT_FILE)]

    if contravention_date < commencement:
        res = _base_result(
            mode="cap603_plastics_ban",
            ordinance_cap="Cap. 603",
            regime_applied="pre_commencement_pre_2024_04_22",
            statutory_citation=citations["pre_commencement"],
            statutory_offence_in_force=False,
            offence_triggered=False,
            base_max_fine_cents=0,
            daily_continuing_fine_cents=0,
            continuing_days=0,
            max_imprisonment_months=0,
            theorems=_THEOREMS_CAP603,
            provenance=prov,
        )
        res["contravention_date"] = contravention_date.isoformat()
        res["plastics_offence"] = plastics_offence
        res["enforcement_stage"] = enforcement_stage
        res["stage_available"] = False
        res["fixed_penalty_eligible"] = False
        res["fixed_penalty_cents"] = 0
        res["additional_penalty_cents"] = 0
        res["recovery_order_costs_cents"] = 0
        res["total_fixed_penalty_payable_cents"] = 0
        res["statutory_exception_applies"] = False
        res["epd_adaptation_period_active"] = False
        res["epd_enforcement_posture"] = "not_in_force"
        return res

    in_adapt = adapt_start <= contravention_date <= adapt_end
    regime = (
        "cap603_part6_phase1_adaptation_policy_window"
        if in_adapt
        else "cap603_part6_phase1_full_enforcement"
    )
    stat_exc = medical_exc and (plastics_offence in PLASTICS_MEDICAL_EXCEPTION_OFFENCES)
    fpn_eligible = (not stat_exc) and (plastics_offence in PLASTICS_FPN_ELIGIBLE)

    if stat_exc:
        posture = "exempt_under_statutory_medical_or_disability_exception"
        warn_out: int | None = None
    elif in_adapt:
        posture = "publicity_and_education_adaptation_policy"
        warn_out = None
    elif fpn_eligible:
        posture = "written_warning_10_working_days_then_fpn_or_prosecution"
        warn_out = warn_days
    else:
        posture = "prosecution_only_non_fpn_offence"
        warn_out = None

    if stat_exc:
        stage_avail = False
        fpn_out = 0
        add_out = 0
        cost_out = 0
        pay_days: int | None = None
        dn_months_out: int | None = None
        ro_review_out: int | None = None
        base_court = 0
        prison_out = 0
    else:
        base_court = court_max_cents
        prison_out = max_prison_m
        if enforcement_stage == "court_prosecution":
            stage_avail = True
            fpn_out = 0
            add_out = 0
            cost_out = 0
            pay_days = None
            dn_months_out = None
            ro_review_out = None
        elif not fpn_eligible:
            stage_avail = False
            fpn_out = 0
            add_out = 0
            cost_out = 0
            pay_days = None
            dn_months_out = None
            ro_review_out = None
        elif enforcement_stage == "penalty_notice":
            stage_avail = True
            fpn_out = fpn_cents
            add_out = 0
            cost_out = 0
            pay_days = pn_days
            dn_months_out = None
            ro_review_out = None
        elif enforcement_stage == "demand_notice":
            stage_avail = True
            fpn_out = fpn_cents
            add_out = 0
            cost_out = 0
            pay_days = dn_days
            dn_months_out = dn_limit_months
            ro_review_out = None
        else:
            stage_avail = True
            fpn_out = fpn_cents
            add_out = add_pen_cents
            cost_out = costs_cents
            pay_days = ro_days
            dn_months_out = None
            ro_review_out = ro_review_days

    res = _base_result(
        mode="cap603_plastics_ban",
        ordinance_cap="Cap. 603",
        regime_applied=regime,
        statutory_citation=citations[plastics_offence],
        statutory_offence_in_force=True,
        offence_triggered=not stat_exc,
        base_max_fine_cents=base_court,
        daily_continuing_fine_cents=0,
        continuing_days=0,
        max_imprisonment_months=prison_out,
        theorems=_THEOREMS_CAP603,
        provenance=prov,
    )
    res["contravention_date"] = contravention_date.isoformat()
    res["plastics_offence"] = plastics_offence
    res["enforcement_stage"] = enforcement_stage
    res["stage_available"] = stage_avail
    res["fixed_penalty_eligible"] = fpn_eligible
    res["fixed_penalty_cents"] = fpn_out
    res["additional_penalty_cents"] = add_out
    res["recovery_order_costs_cents"] = cost_out
    res["total_fixed_penalty_payable_cents"] = fpn_out + add_out + cost_out
    res["payment_window_days"] = pay_days
    res["demand_notice_service_limit_months"] = dn_months_out
    res["recovery_order_review_days"] = ro_review_out
    res["statutory_exception_applies"] = stat_exc
    res["epd_adaptation_period_active"] = in_adapt
    res["epd_enforcement_posture"] = posture
    res["epd_warning_rectification_working_days"] = warn_out
    res["epd_policy_note"] = policy_note
    return res


def _eval_cap354_waste_disposal(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    offence_date = _parse_strict_iso(arguments.get("offence_date"), "offence_date")
    waste_offence = req_enum(arguments, "waste_offence", WASTE_OFFENCES)
    is_sub = req_bool(arguments, "is_subsequent_conviction", default=False)
    cont_days = req_int(arguments, "continuing_days", default=0, min_val=0, max_val=MAX_CONTINUING_DAYS)
    emergency = req_bool(arguments, "emergency_public_danger_notified", default=False)

    is_s16b = waste_offence == "s16b_private_lot_construction_waste"
    if is_s16b:
        if "deposited_area_sqm" not in arguments:
            raise ValueError("deposited_area_sqm is required for waste_offence='s16b_private_lot_construction_waste'")
        area_sqm: int | None = req_int(arguments, "deposited_area_sqm", min_val=0, max_val=MAX_AREA_SQM)
    else:
        if "deposited_area_sqm" in arguments:
            raise ValueError("deposited_area_sqm is only allowed for waste_offence='s16b_private_lot_construction_waste'")
        area_sqm = None

    s16b_comm = _parse_strict_iso(facts["cutoffs"]["cap354_s16b_private_lot_commencement"], "cap354_s16b_commencement")
    cfg = facts["cap354_waste_disposal"]
    area_thresh: int = cfg["s16b_area_threshold_sqm"]
    pre_s16b_cite: str = cfg["pre_commencement_s16b_citation"]
    spec = cfg["offences"][waste_offence]
    prov = [fact_pin_for(FACT_FILE)]

    if is_s16b and offence_date < s16b_comm:
        res = _base_result(
            mode="cap354_waste_disposal",
            ordinance_cap="Cap. 354",
            regime_applied="pre_commencement_s16b_pre_2014_08_04",
            statutory_citation=pre_s16b_cite,
            statutory_offence_in_force=False,
            offence_triggered=False,
            base_max_fine_cents=0,
            daily_continuing_fine_cents=0,
            continuing_days=cont_days,
            max_imprisonment_months=0,
            theorems=_THEOREMS_CAP354,
            provenance=prov,
        )
        res["is_subsequent_conviction"] = is_sub
        res["offence_date"] = offence_date.isoformat()
        res["waste_offence"] = waste_offence
        res["deposited_area_sqm"] = area_sqm
        res["s16b_area_threshold_sqm"] = area_thresh
        res["s16b_area_threshold_exceeded"] = area_sqm is not None and area_sqm > area_thresh
        res["s18_2_emergency_defence_applies"] = False
        return res

    area_exceeded: bool | None = (area_sqm > area_thresh) if (is_s16b and area_sqm is not None) else None
    defence_avail: bool = spec["s18_2_emergency_defence_available"]
    defence_applies = emergency and defence_avail

    if is_s16b and area_exceeded is False:
        regime = "cap354_s16b_exempt_at_or_below_20sqm"
        triggered = False
        base_fine = 0
        daily_fine = 0
        prison_m = 0
    elif defence_applies:
        regime = "cap354_s18_2_emergency_defence"
        triggered = False
        base_fine = 0
        daily_fine = 0
        prison_m = 0
    else:
        regime = "cap354_statutory_penalty_ceiling"
        triggered = True
        base_fine = spec["subsequent_fine_cents"] if is_sub else spec["first_fine_cents"]
        daily_fine = spec["daily_continuing_fine_cents"]
        prison_m = spec["subsequent_imprisonment_months"] if is_sub else spec["first_imprisonment_months"]

    res = _base_result(
        mode="cap354_waste_disposal",
        ordinance_cap="Cap. 354",
        regime_applied=regime,
        statutory_citation=spec["citation"],
        statutory_offence_in_force=True,
        offence_triggered=triggered,
        base_max_fine_cents=base_fine,
        daily_continuing_fine_cents=daily_fine,
        continuing_days=cont_days,
        max_imprisonment_months=prison_m,
        theorems=_THEOREMS_CAP354,
        provenance=prov,
    )
    res["is_subsequent_conviction"] = is_sub
    res["offence_date"] = offence_date.isoformat()
    res["waste_offence"] = waste_offence
    res["deposited_area_sqm"] = area_sqm
    res["s16b_area_threshold_sqm"] = area_thresh if is_s16b else None
    res["s16b_area_threshold_exceeded"] = area_exceeded
    res["s18_2_emergency_defence_applies"] = defence_applies
    return res


def _eval_cap311_air_pollution(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    air_offence = req_enum(arguments, "air_offence", AIR_OFFENCES)
    is_sub = req_bool(arguments, "is_subsequent_conviction", default=False)
    is_s30b = air_offence == "s30b_power_plant_excess_emission"
    is_s10 = air_offence in ("s10_abatement_notice_cease_operation", "s10_abatement_notice_other")

    if is_s30b:
        if "continuing_days" in arguments:
            raise ValueError("continuing_days is not allowed for air_offence='s30b_power_plant_excess_emission'")
        if "excess_emission_tonnes" not in arguments:
            raise ValueError("excess_emission_tonnes is required for air_offence='s30b_power_plant_excess_emission'")
        tonnes: int | None = req_int(arguments, "excess_emission_tonnes", min_val=1, max_val=MAX_EXCESS_TONNES)
        cont_days = 0
    else:
        if "excess_emission_tonnes" in arguments:
            raise ValueError("excess_emission_tonnes is only allowed for air_offence='s30b_power_plant_excess_emission'")
        tonnes = None
        cont_days = req_int(arguments, "continuing_days", default=0, min_val=0, max_val=MAX_CONTINUING_DAYS)

    if "verbal_notice_unconfirmed_days" in arguments:
        if not is_s10:
            raise ValueError("verbal_notice_unconfirmed_days is only allowed for Cap. 311 s. 10 abatement notices")
        verbal_days: int | None = req_int(
            arguments, "verbal_notice_unconfirmed_days", min_val=0, max_val=MAX_CONTINUING_DAYS
        )
    else:
        verbal_days = None

    cfg = facts["cap311_air_pollution"]
    confirm_limit: int = cfg["s10_5_verbal_written_confirm_days"]
    prov = [fact_pin_for(FACT_FILE)]

    if is_s30b and tonnes is not None:
        rate_cents: int = cfg["s30b_subsequent_per_tonne_cents"] if is_sub else cfg["s30b_first_per_tonne_cents"]
        prison_m: int = cfg["s30b_subsequent_imprisonment_months"] if is_sub else 0
        res = _base_result(
            mode="cap311_air_pollution",
            ordinance_cap="Cap. 311",
            regime_applied="cap311_s30b_excess_emission_per_tonne",
            statutory_citation=cfg["s30b_citation"],
            statutory_offence_in_force=True,
            offence_triggered=True,
            base_max_fine_cents=rate_cents * tonnes,
            daily_continuing_fine_cents=0,
            continuing_days=0,
            max_imprisonment_months=prison_m,
            theorems=_THEOREMS_CAP311,
            provenance=prov,
        )
        res["is_subsequent_conviction"] = is_sub
        res["air_offence"] = air_offence
        res["excess_emission_tonnes"] = tonnes
        res["per_tonne_fine_cents"] = rate_cents
        return res

    spec = cfg["offences"][air_offence]
    base_fine = spec["subsequent_fine_cents"] if is_sub else spec["first_fine_cents"]
    daily_fine = spec["daily_continuing_fine_cents"]
    prison_m = spec["subsequent_imprisonment_months"] if is_sub else spec["first_imprisonment_months"]
    regime = (
        "cap311_s10_7_a_cease_operation"
        if air_offence == "s10_abatement_notice_cease_operation"
        else "cap311_statutory_penalty_ceiling"
    )
    res = _base_result(
        mode="cap311_air_pollution",
        ordinance_cap="Cap. 311",
        regime_applied=regime,
        statutory_citation=spec["citation"],
        statutory_offence_in_force=True,
        offence_triggered=True,
        base_max_fine_cents=base_fine,
        daily_continuing_fine_cents=daily_fine,
        continuing_days=cont_days,
        max_imprisonment_months=prison_m,
        theorems=_THEOREMS_CAP311,
        provenance=prov,
    )
    res["is_subsequent_conviction"] = is_sub
    res["air_offence"] = air_offence
    if is_s10:
        res["s10_5_written_confirmation_limit_days"] = confirm_limit
        if verbal_days is not None:
            res["s10_5_verbal_confirmation_overdue"] = verbal_days > confirm_limit
    return res


def _eval_cap400_noise_control(arguments: dict[str, Any], facts: dict[str, Any]) -> dict[str, Any]:
    from hk_rules_mcp.mcp_server import _apply_holiday_coverage_guard, load_holiday_coverage_years, load_holidays

    noise_offence = req_enum(arguments, "noise_offence", NOISE_OFFENCES)
    is_time_gated = noise_offence in NOISE_TIME_GATED_OFFENCES
    is_cnp_offence = noise_offence in NOISE_CNP_OFFENCES
    is_s6_2 = noise_offence == "s6_2_pcw_designated_area"
    is_diy_offence = noise_offence in NOISE_DIY_EXEMPT_OFFENCES
    is_s13 = noise_offence == "s13_noise_abatement_notice"
    is_flat_l3 = noise_offence in ("s4_domestic_night_holiday", "s5_domestic_any_time")

    if is_time_gated:
        activity_date: dt.date | None = _parse_strict_iso(arguments.get("activity_date"), "activity_date")
        minute_of_day: int | None = req_int(arguments, "local_minute_of_day", min_val=0, max_val=1439)
        caller_holidays = _parse_holiday_dates(arguments)
    else:
        for bad_k in ("activity_date", "local_minute_of_day", "holiday_dates"):
            if bad_k in arguments:
                raise ValueError(f"{bad_k} is not allowed for noise_offence={noise_offence!r}")
        activity_date = None
        minute_of_day = None
        caller_holidays = []

    if is_cnp_offence:
        has_valid_cnp = req_bool(arguments, "has_valid_cnp", default=False)
    else:
        if "has_valid_cnp" in arguments:
            raise ValueError(f"has_valid_cnp is not allowed for noise_offence={noise_offence!r}")
        has_valid_cnp = False

    if is_s6_2:
        in_designated_area = req_bool(arguments, "in_designated_area", default=True)
    else:
        if "in_designated_area" in arguments:
            raise ValueError("in_designated_area is only allowed for noise_offence='s6_2_pcw_designated_area'")
        in_designated_area = True

    if is_diy_offence:
        diy_exempt_in = req_bool(arguments, "domestic_diy_single_handheld_pme", default=False)
    else:
        if "domestic_diy_single_handheld_pme" in arguments:
            raise ValueError(
                "domestic_diy_single_handheld_pme is only allowed for Cap. 400 s. 6(1) PME and s. 6(2) PCW"
            )
        diy_exempt_in = False

    if is_s13:
        if "notice_lead_days" in arguments:
            lead_days: int | None = req_int(arguments, "notice_lead_days", min_val=0, max_val=MAX_CONTINUING_DAYS)
        else:
            lead_days = None
    else:
        if "notice_lead_days" in arguments:
            raise ValueError("notice_lead_days is only allowed for noise_offence='s13_noise_abatement_notice'")
        lead_days = None

    if is_flat_l3:
        for bad_k in ("is_subsequent_conviction", "continuing_days"):
            if bad_k in arguments:
                raise ValueError(f"{bad_k} is not allowed for flat Level 3 noise_offence={noise_offence!r}")
        is_sub: bool | None = None
        cont_days = 0
    else:
        is_sub = req_bool(arguments, "is_subsequent_conviction", default=False)
        cont_days = req_int(arguments, "continuing_days", default=0, min_val=0, max_val=MAX_CONTINUING_DAYS)

    cfg = facts["cap400_noise_control"]
    s6_end_min: int = cfg["s6_restricted_end_minute"]
    s6_start_min: int = cfg["s6_restricted_start_minute"]
    s4_end_min: int = cfg["s4_restricted_end_minute"]
    s4_start_min: int = cfg["s4_restricted_start_minute"]
    s6_s13_first: int = cfg["s6_s13_first_fine_cents"]
    s6_s13_sub: int = cfg["s6_s13_subsequent_fine_cents"]
    s6_s13_daily: int = cfg["s6_s13_daily_continuing_fine_cents"]
    l3_fine: int = cfg["s4_s5_level3_fine_cents"]
    min_lead_days: int = cfg["s13_5_min_lead_days"]
    max_prison: int = cfg["max_imprisonment_months"]
    cite: str = cfg["citations"][noise_offence]

    prov = [fact_pin_for(FACT_FILE)]
    if is_time_gated:
        prov.append(fact_pin_for(HOLIDAY_FACT_FILE))

    is_sun: bool | None = None
    is_gaz: bool | None = None
    is_gen_hol: bool | None = None
    in_restricted: bool | None = None
    cnp_req: bool | None = None
    cnp_can_auth: bool | None = None
    diy_out: bool | None = None
    lead_min_out: int | None = None
    lead_valid_out: bool | None = None

    if is_time_gated and activity_date is not None and minute_of_day is not None:
        locked_hols = load_holidays()
        all_gazetted = set(locked_hols.keys()) | {d.isoformat() for d in caller_holidays}
        is_sun = activity_date.weekday() == 6
        is_gaz = activity_date.isoformat() in all_gazetted
        is_gen_hol = is_sun or is_gaz

        if noise_offence == "s4_domestic_night_holiday":
            in_restricted = is_gen_hol or (minute_of_day < s4_end_min) or (minute_of_day >= s4_start_min)
            triggered = in_restricted
            regime = (
                "cap400_s4_restricted_domestic_noise"
                if triggered
                else "cap400_s4_outside_restricted_hours"
            )
            base_fine = l3_fine if triggered else 0
            daily_fine = 0
        else:
            in_restricted = is_gen_hol or (minute_of_day < s6_end_min) or (minute_of_day >= s6_start_min)
            if noise_offence == "s6_1_pme_construction":
                diy_out = diy_exempt_in
                if diy_exempt_in:
                    cnp_req = False
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_6_domestic_diy_exempt"
                elif not in_restricted:
                    cnp_req = False
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_1_unrestricted_daytime"
                elif has_valid_cnp:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_1_permitted_under_cnp"
                else:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = True
                    regime = "cap400_s6_1_restricted_hours_offence"
            elif noise_offence == "s6_2_pcw_designated_area":
                diy_out = diy_exempt_in
                if not in_designated_area:
                    cnp_req = False
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_2_outside_designated_area"
                elif diy_exempt_in:
                    cnp_req = False
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_6_domestic_diy_exempt"
                elif not in_restricted:
                    cnp_req = False
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_2_unrestricted_daytime"
                elif has_valid_cnp:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_2_permitted_under_cnp"
                else:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = True
                    regime = "cap400_s6_2_restricted_hours_offence"
            else:
                # s6_3_4_percussive_piling
                if in_restricted:
                    cnp_req = False
                    cnp_can_auth = False
                    triggered = True
                    regime = "cap400_s6_4_percussive_piling_absolute_ban"
                elif has_valid_cnp:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = False
                    regime = "cap400_s6_3_percussive_piling_permitted_under_cnp"
                else:
                    cnp_req = True
                    cnp_can_auth = True
                    triggered = True
                    regime = "cap400_s6_3_percussive_piling_no_cnp"

            if triggered:
                base_fine = s6_s13_sub if is_sub else s6_s13_first
                daily_fine = s6_s13_daily
            else:
                base_fine = 0
                daily_fine = 0
    elif is_s13:
        lead_min_out = min_lead_days
        if lead_days is not None:
            lead_valid_out = lead_days >= min_lead_days
            triggered = lead_valid_out
        else:
            lead_valid_out = None
            triggered = True
        if triggered:
            regime = "cap400_s13_6_7_nan_non_compliance"
            base_fine = s6_s13_sub if is_sub else s6_s13_first
            daily_fine = s6_s13_daily
        else:
            regime = "cap400_s13_5_notice_lead_time_invalid"
            base_fine = 0
            daily_fine = 0
    else:
        # s5_domestic_any_time
        in_restricted = True
        triggered = True
        regime = "cap400_s5_domestic_noise_any_time"
        base_fine = l3_fine
        daily_fine = 0

    res = _base_result(
        mode="cap400_noise_control",
        ordinance_cap="Cap. 400",
        regime_applied=regime,
        statutory_citation=cite,
        statutory_offence_in_force=True,
        offence_triggered=triggered,
        base_max_fine_cents=base_fine,
        daily_continuing_fine_cents=daily_fine,
        continuing_days=cont_days,
        max_imprisonment_months=max_prison,
        theorems=_THEOREMS_CAP400,
        provenance=prov,
    )
    res["is_subsequent_conviction"] = is_sub
    res["noise_offence"] = noise_offence
    res["activity_date"] = activity_date.isoformat() if activity_date is not None else None
    res["local_minute_of_day"] = minute_of_day
    res["is_sunday"] = is_sun
    res["is_gazetted_general_holiday"] = is_gaz
    res["is_general_holiday"] = is_gen_hol
    res["in_restricted_hours"] = in_restricted
    res["cnp_required"] = cnp_req
    res["cnp_can_authorize"] = cnp_can_auth
    res["s6_6_domestic_diy_exempt"] = diy_out
    res["s13_5_min_lead_days"] = lead_min_out
    res["s13_5_notice_lead_time_valid"] = lead_valid_out

    if is_time_gated and activity_date is not None:
        _apply_holiday_coverage_guard(res, (activity_date.year,), load_holiday_coverage_years())

    return res


def handle_environmental_penalties_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be an object")
    mode = req_enum(arguments, "mode", MODES)
    _check_allowed_keys(arguments, mode)
    facts = load_fact_json(FACT_FILE)

    if mode == "cap603_plastics_ban":
        epd_policy = load_fact_json(EPD_POLICY_FACT_FILE)
        return _eval_cap603_plastics_ban(arguments, facts, epd_policy)
    if mode == "cap354_waste_disposal":
        return _eval_cap354_waste_disposal(arguments, facts)
    if mode == "cap311_air_pollution":
        return _eval_cap311_air_pollution(arguments, facts)
    return _eval_cap400_noise_control(arguments, facts)


HANDLERS = {
    "hk_environmental_penalties_eval": handle_environmental_penalties_eval,
}
