"""HK + SG + UK Cross-Border Data Breach & Privacy Penalty Corridor (?packs=statutes)."""

from __future__ import annotations

import calendar
import copy
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)
from hk_rules_mcp.rules.cap486_pdpo_compliance import (
    FACT_FILE as _HK_CAP486_FACT_FILE,
    HOLIDAY_FILE as _HK_HOLIDAY_FILE,
    TOOLS as _HK_CAP486_TOOLS,
    handle_hk_pdpo_compliance_eval,
)

PACK = "statutes"
TOOL = "hk_corridor_privacy_breach_eval"
FACT_FILE = "facts/corridor_hk_sg_uk_privacy.json"
RULE_ID = "corridor.hk_sg_uk.privacy_breach"
VERIFICATION_TIER = "tier3_lean4_proved"

STATUTORY_CUTOFFS: dict[str, str] = {
    "uk_gdpr_post_brexit_effective": "2021-01-01",
    "sg_pdpa_mandatory_dbn_part6a": "2021-02-01",
    "hk_cap486_doxxing_and_cessation_notices": "2021-10-08",
    "sg_pdpa_s48j_turnover_10pct_penalty": "2022-10-01",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_breach_notifiable_iff_scale_or_harm",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_pdpc_deadline_uses_assessment_or_30d_ceiling",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_penalty_cutoff_20221001_and_floor",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.sg_penalty_monotone_in_turnover",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_breach_notify_ico_and_high_risk_implication",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_penalty_higher_dominates_standard_and_monotone",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_penalty_crossover_thresholds",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.binding_regulator_deadline_is_min_and_dominates",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.add_calendar_months_valid_and_clamped",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.uk_dsar_extension_non_regressing",
    "HKRules.Rules.Corridor.HkSgUkPrivacy.hk_breach_voluntary_and_corridor_tier_stepdown",
)

UK_PENALTY_TIERS = ("standard", "higher")

ALLOWED_TOP_KEYS: frozenset[str] = frozenset({"assessment_date", "hk", "breach", "sg", "uk"})
ALLOWED_BREACH_KEYS: frozenset[str] = frozenset(
    {
        "occurred",
        "awareness_date",
        "assessment_complete_date",
        "affected_individuals_count",
        "sg_significant_harm_likely",
        "uk_risk_to_rights_and_freedoms",
        "uk_high_risk_to_individuals",
    }
)
ALLOWED_SG_KEYS: frozenset[str] = frozenset({"applicable", "annual_sg_turnover_cents"})
ALLOWED_UK_KEYS: frozenset[str] = frozenset(
    {"applicable", "annual_global_turnover_pence", "penalty_tier", "dsar_complex_extension"}
)

_HK_INPUT_SCHEMA = copy.deepcopy(_HK_CAP486_TOOLS[0]["inputSchema"])

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Cross-border Hong Kong (Cap. 486 PDPO), Singapore (PDPA 2012 Part 6A & s. 48J), "
            "and United Kingdom (UK GDPR Arts. 12, 33, 34, 83) data breach notification, "
            "access-request deadline, and maximum statutory penalty reconciliation. "
            "Delegates the Hong Kong leg directly to Tier 3 `hk_pdpo_compliance_eval` "
            "(with nested `hk_domestic_receipt` annotated via `lean_theorem_kinds`). "
            "All penalty caps stay in exact native currency minor units (HKD cents, SGD cents, "
            "GBP pence) with zero synthetic FX conversion."
        ),
        "inputSchema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "assessment_date": {
                    "type": "string",
                    "format": "date",
                    "description": "Assessment date in canonical YYYY-MM-DD (>= 2021-10-08).",
                },
                "hk": _HK_INPUT_SCHEMA,
                "breach": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "occurred": {"type": "boolean", "default": False},
                        "awareness_date": {
                            "type": "string",
                            "format": "date",
                            "description": "Required when breach.occurred is true, and only then.",
                        },
                        "assessment_complete_date": {
                            "type": "string",
                            "format": "date",
                            "description": "Optional date SG PDPA breach assessment concluded (>= awareness_date).",
                        },
                        "affected_individuals_count": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 1_000_000_000,
                            "default": 0,
                        },
                        "sg_significant_harm_likely": {"type": "boolean", "default": False},
                        "uk_risk_to_rights_and_freedoms": {"type": "boolean", "default": False},
                        "uk_high_risk_to_individuals": {"type": "boolean", "default": False},
                    },
                },
                "sg": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "applicable": {"type": "boolean", "default": True},
                        "annual_sg_turnover_cents": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 10**15,
                            "default": 0,
                            "description": "Annual Singapore turnover in integer SGD cents.",
                        },
                    },
                },
                "uk": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "applicable": {"type": "boolean", "default": True},
                        "annual_global_turnover_pence": {
                            "type": "integer",
                            "minimum": 0,
                            "maximum": 10**15,
                            "default": 0,
                            "description": "Annual global turnover in integer GBP pence.",
                        },
                        "penalty_tier": {
                            "type": "string",
                            "enum": list(UK_PENALTY_TIERS),
                            "default": "higher",
                        },
                        "dsar_complex_extension": {"type": "boolean", "default": False},
                    },
                },
            },
            "required": ["assessment_date", "hk"],
        },
    }
]


def _strict_iso_date(raw: Any, field: str, min_iso: str, max_iso: str) -> dt.date:
    if not isinstance(raw, str) or raw != raw.strip():
        raise ValueError(f"Field '{field}' must be a canonical YYYY-MM-DD string with no whitespace.")
    parsed = req_iso_date(raw, field)
    if parsed.isoformat() != raw:
        raise ValueError(f"Field '{field}' must use canonical YYYY-MM-DD format.")
    if raw < min_iso or raw > max_iso:
        raise ValueError(f"Field '{field}' must be within [{min_iso}, {max_iso}].")
    return parsed


def _reject_nulls(obj: dict[str, Any], prefix: str) -> None:
    for key, val in obj.items():
        if val is None:
            raise ValueError(f"Omit optional field '{prefix}{key}' instead of passing null.")


def _check_obj(raw: Any, field: str, allowed: frozenset[str]) -> dict[str, Any]:
    if raw is None:
        raise ValueError(f"Omit optional field '{field}' instead of passing null.")
    if not isinstance(raw, dict):
        raise ValueError(f"Field '{field}' must be a JSON object.")
    unknown = sorted(set(raw.keys()) - allowed)
    if unknown:
        raise ValueError(f"Unknown field(s) in '{field}': {', '.join(unknown)}")
    _reject_nulls(raw, f"{field}.")
    return raw


def _add_calendar_months(d: dt.date, months: int) -> dt.date:
    total = (d.month - 1) + months
    year = d.year + total // 12
    month = (total % 12) + 1
    max_day = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(d.day, max_day))


def _min_dated_jurisdictions(entries: list[tuple[str, str | None]]) -> tuple[str | None, list[str]]:
    present = [(jur, iso) for jur, iso in entries if iso is not None]
    if not present:
        return None, []
    earliest = min(iso for _, iso in present)
    winners = sorted(jur for jur, iso in present if iso == earliest)
    return earliest, winners


def handle_hk_corridor_privacy_breach_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown_top = sorted(set(arguments.keys()) - ALLOWED_TOP_KEYS)
    if unknown_top:
        raise ValueError(f"Unknown top-level field(s) for {TOOL}: {', '.join(unknown_top)}")
    if "hk" not in arguments:
        raise ValueError("Missing required field 'hk'.")
    if "assessment_date" not in arguments:
        raise ValueError("Missing required field 'assessment_date'.")
    if arguments.get("hk") is None or not isinstance(arguments["hk"], dict):
        raise ValueError("Field 'hk' must be a JSON object.")

    facts = load_fact_json(FACT_FILE)
    law_from = str(facts["law_from"])
    max_date = str(facts["max_date"])
    hk_effective = str(facts["hk_cap486_effective_date"])
    hk_dar_days = int(facts["hk_dar_days"])
    hk_breach_mandatory = bool(facts["hk_breach_mandatory_notification"])
    sg_dbn_effective = str(facts["sg_dbn_effective_date"])
    sg_turnover_cutoff = str(facts["sg_turnover_penalty_cutoff_date"])
    sg_assess_max_days = int(facts["sg_breach_assessment_max_days"])
    sg_notify_days = int(facts["sg_breach_notify_days"])
    sg_scale_threshold = int(facts["sg_breach_scale_threshold"])
    sg_dar_days = int(facts["sg_dar_days"])
    sg_flat_cap_cents = int(facts["sg_flat_penalty_cap_cents"])
    sg_turnover_threshold_cents = int(facts["sg_turnover_threshold_cents"])
    sg_turnover_bps = int(facts["sg_turnover_penalty_bps"])
    uk_gdpr_effective = str(facts["uk_gdpr_effective_date"])
    uk_notify_hours = int(facts["uk_breach_notify_hours"])
    uk_notify_days = int(facts["uk_breach_notify_days"])
    uk_dsar_months = int(facts["uk_dsar_months"])
    uk_dsar_ext_months = int(facts["uk_dsar_extension_months"])
    uk_std_cap_pence = int(facts["uk_standard_penalty_cap_pence"])
    uk_std_bps = int(facts["uk_standard_penalty_bps"])
    uk_high_cap_pence = int(facts["uk_higher_penalty_cap_pence"])
    uk_high_bps = int(facts["uk_higher_penalty_bps"])
    bps_denom = int(facts["bps_denominator"])
    max_affected = int(facts["max_affected_individuals"])
    max_turnover = int(facts["max_turnover_minor"])

    # Sanity-align corridor effective floor with component statutory cutoffs.
    effective_floor = max(law_from, hk_effective, sg_dbn_effective, uk_gdpr_effective)
    assess_dt = _strict_iso_date(arguments["assessment_date"], "assessment_date", effective_floor, max_date)
    assess_iso = assess_dt.isoformat()

    breach_args = _check_obj(arguments["breach"], "breach", ALLOWED_BREACH_KEYS) if "breach" in arguments else {}
    sg_args = _check_obj(arguments["sg"], "sg", ALLOWED_SG_KEYS) if "sg" in arguments else {}
    uk_args = _check_obj(arguments["uk"], "uk", ALLOWED_UK_KEYS) if "uk" in arguments else {}

    # Delegate HK leg directly to Tier 3 cap486_pdpo_compliance.
    hk_res = handle_hk_pdpo_compliance_eval(arguments["hk"])

    breach_occurred = req_bool(breach_args, "occurred", default=False)
    affected = req_int(breach_args, "affected_individuals_count", default=0, min_val=0, max_val=max_affected)
    sg_harm = req_bool(breach_args, "sg_significant_harm_likely", default=False)
    uk_risk = req_bool(breach_args, "uk_risk_to_rights_and_freedoms", default=False)
    uk_high_risk = req_bool(breach_args, "uk_high_risk_to_individuals", default=False)

    awareness_dt: dt.date | None = None
    assess_complete_dt: dt.date | None = None
    if breach_occurred:
        if "awareness_date" not in breach_args:
            raise ValueError("Supply 'breach.awareness_date' when 'breach.occurred' is true.")
        awareness_dt = _strict_iso_date(breach_args["awareness_date"], "breach.awareness_date", effective_floor, max_date)
        if "assessment_complete_date" in breach_args:
            assess_complete_dt = _strict_iso_date(
                breach_args["assessment_complete_date"],
                "breach.assessment_complete_date",
                awareness_dt.isoformat(),
                max_date,
            )
        if uk_high_risk and not uk_risk:
            raise ValueError(
                "Field 'breach.uk_high_risk_to_individuals' requires 'breach.uk_risk_to_rights_and_freedoms' to be true."
            )
    else:
        if "awareness_date" in breach_args:
            raise ValueError("Supply 'breach.awareness_date' only when 'breach.occurred' is true.")
        if "assessment_complete_date" in breach_args:
            raise ValueError("Supply 'breach.assessment_complete_date' only when 'breach.occurred' is true.")
        if affected > 0:
            raise ValueError("Field 'breach.affected_individuals_count' must be 0 when 'breach.occurred' is false.")
        if sg_harm:
            raise ValueError("Field 'breach.sg_significant_harm_likely' must be false when 'breach.occurred' is false.")
        if uk_risk or uk_high_risk:
            raise ValueError(
                "UK breach risk flags must be false when 'breach.occurred' is false."
            )

    sg_applicable = req_bool(sg_args, "applicable", default=True)
    sg_turnover = req_int(sg_args, "annual_sg_turnover_cents", default=0, min_val=0, max_val=max_turnover)

    uk_applicable = req_bool(uk_args, "applicable", default=True)
    uk_turnover = req_int(uk_args, "annual_global_turnover_pence", default=0, min_val=0, max_val=max_turnover)
    uk_tier = req_enum(uk_args, "penalty_tier", UK_PENALTY_TIERS, default="higher")
    uk_dsar_ext = req_bool(uk_args, "dsar_complex_extension", default=False)

    # SG PDPA Part 6A breach notification (ss. 26B, 26D).
    sg_by_scale = sg_applicable and breach_occurred and affected >= sg_scale_threshold
    sg_by_harm = sg_applicable and breach_occurred and sg_harm
    sg_notify_pdpc = sg_by_scale or sg_by_harm
    sg_notify_indiv = sg_by_harm

    sg_assess_max_dt: str | None = None
    sg_pdpc_deadline: str | None = None
    sg_uses_max_window = False
    sg_assess_exceeded_30d = False
    if sg_notify_pdpc and awareness_dt is not None:
        max_assess_dt = awareness_dt + dt.timedelta(days=sg_assess_max_days)
        sg_assess_max_dt = max_assess_dt.isoformat()
        if assess_complete_dt is not None:
            sg_pdpc_deadline = (assess_complete_dt + dt.timedelta(days=sg_notify_days)).isoformat()
            sg_assess_exceeded_30d = (assess_complete_dt - awareness_dt).days > sg_assess_max_days
        else:
            sg_pdpc_deadline = (max_assess_dt + dt.timedelta(days=sg_notify_days)).isoformat()
            sg_uses_max_window = True

    # UK GDPR Arts. 33-34 breach notification.
    uk_notify_ico = uk_applicable and breach_occurred and uk_risk
    uk_notify_indiv = uk_applicable and breach_occurred and uk_risk and uk_high_risk
    uk_ico_deadline: str | None = None
    uk_ico_hours: int | None = None
    if uk_notify_ico and awareness_dt is not None:
        uk_ico_hours = uk_notify_hours
        uk_ico_deadline = (awareness_dt + dt.timedelta(days=uk_notify_days)).isoformat()

    binding_breach_deadline, binding_breach_jurs = _min_dated_jurisdictions(
        [("SG", sg_pdpc_deadline), ("UK", uk_ico_deadline)]
    )

    # SG PDPA s. 48J maximum financial penalty (native SGD cents).
    if not sg_applicable:
        sg_penalty_regime = "not_applicable"
        sg_max_penalty_cents = 0
    elif assess_iso < sg_turnover_cutoff:
        sg_penalty_regime = "sg_flat_1m_legacy"
        sg_max_penalty_cents = sg_flat_cap_cents
    elif sg_turnover > sg_turnover_threshold_cents:
        sg_penalty_regime = "sg_turnover_10pct"
        sg_pct_cents = (sg_turnover * sg_turnover_bps) // bps_denom
        sg_max_penalty_cents = max(sg_flat_cap_cents, sg_pct_cents)
    else:
        sg_penalty_regime = "sg_flat_1m_post_2022"
        sg_max_penalty_cents = sg_flat_cap_cents

    # UK GDPR Art. 83 maximum financial penalty (native GBP pence).
    if not uk_applicable:
        uk_penalty_regime = "not_applicable"
        uk_max_penalty_pence = 0
    elif uk_tier == "standard":
        uk_penalty_regime = "uk_gdpr_art83_4_standard"
        uk_pct_pence = (uk_turnover * uk_std_bps) // bps_denom
        uk_max_penalty_pence = max(uk_std_cap_pence, uk_pct_pence)
    else:
        uk_penalty_regime = "uk_gdpr_art83_5_higher"
        uk_pct_pence = (uk_turnover * uk_high_bps) // bps_denom
        uk_max_penalty_pence = max(uk_high_cap_pence, uk_pct_pence)

    # Cross-border DAR / DSAR clock reconciliation (active when HK leg is access_request).
    hk_mode = hk_res["mode"]
    dar_applicable = hk_mode == "access_request"
    hk_dar_last: str | None = None
    sg_dar_last: str | None = None
    uk_dsar_last: str | None = None
    uk_dsar_total_months: int | None = None
    binding_dar_last: str | None = None
    binding_dar_jurs: list[str] = []
    if dar_applicable:
        received_dt = dt.date.fromisoformat(str(hk_res["received_date"]))
        hk_dar_last = str(hk_res["last_date"])
        if sg_applicable:
            sg_dar_last = (received_dt + dt.timedelta(days=sg_dar_days)).isoformat()
        if uk_applicable:
            uk_dsar_total_months = uk_dsar_months + (uk_dsar_ext_months if uk_dsar_ext else 0)
            uk_dsar_last = _add_calendar_months(received_dt, uk_dsar_total_months).isoformat()
        binding_dar_last, binding_dar_jurs = _min_dated_jurisdictions(
            [("HK", hk_dar_last), ("SG", sg_dar_last), ("UK", uk_dsar_last)]
        )

    hk_tier = str(hk_res.get("verification_tier", "tier1_official_vectors"))
    scope_notes: list[str] = []
    if hk_tier != VERIFICATION_TIER:
        scope_notes.append(
            f"HK leg verification_tier is '{hk_tier}' (outside Tier 3 Lean 4 scope)."
        )
    if scope_notes:
        tier = "tier1_official_vectors"
        theorems: list[str] = []
    else:
        tier = VERIFICATION_TIER
        theorems = list(LEAN_THEOREMS)

    from hk_rules_mcp.mcp_server import _annotate_lean_theorem_kinds

    hk_annotated = _annotate_lean_theorem_kinds(hk_res)
    provenance = [fact_pin_for(FACT_FILE), fact_pin_for(_HK_CAP486_FACT_FILE)]
    if hk_mode in ("access_request", "notice") or (
        hk_mode == "direct_marketing" and hk_res.get("confirm_consent_by") is not None
    ):
        provenance.append(fact_pin_for(_HK_HOLIDAY_FILE))

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": tier,
        "lean_theorems": theorems,
        "assessment_date": assess_iso,
        "regime_applied": f"hk_cap486|{sg_penalty_regime}|{uk_penalty_regime}",
        "currency_note": (
            "Native minor units only (HKD cents, SGD cents, GBP pence); no synthetic FX conversion."
        ),
        "breach_occurred": breach_occurred,
        "hk_breach_notification_mandatory": hk_breach_mandatory,
        "hk_breach_notification_regime": "voluntary_pcpd_guidance",
        "sg_notifiable_by_scale": sg_by_scale,
        "sg_notifiable_by_harm": sg_by_harm,
        "sg_breach_notify_pdpc_required": sg_notify_pdpc,
        "sg_notify_individuals_required": sg_notify_indiv,
        "sg_assessment_max_deadline_date": sg_assess_max_dt,
        "sg_pdpc_notify_deadline_date": sg_pdpc_deadline,
        "sg_notify_deadline_uses_max_assessment_window": sg_uses_max_window,
        "sg_assessment_exceeded_30d_guidance": sg_assess_exceeded_30d,
        "uk_breach_notify_ico_required": uk_notify_ico,
        "uk_notify_individuals_required": uk_notify_indiv,
        "uk_ico_notify_deadline_hours": uk_ico_hours,
        "uk_ico_notify_deadline_date": uk_ico_deadline,
        "binding_regulator_notify_required": sg_notify_pdpc or uk_notify_ico,
        "binding_regulator_notify_deadline_date": binding_breach_deadline,
        "binding_regulator_notify_jurisdictions": binding_breach_jurs,
        "sg_penalty_regime": sg_penalty_regime,
        "sg_max_penalty_cents": sg_max_penalty_cents,
        "uk_penalty_regime": uk_penalty_regime,
        "uk_max_penalty_pence": uk_max_penalty_pence,
        "dar_reconciliation_applicable": dar_applicable,
        "hk_dar_days": hk_dar_days,
        "hk_dar_last_date": hk_dar_last,
        "sg_dar_days": sg_dar_days if (dar_applicable and sg_applicable) else None,
        "sg_dar_deadline_date": sg_dar_last,
        "uk_dsar_months": uk_dsar_total_months,
        "uk_dsar_deadline_date": uk_dsar_last,
        "binding_dar_deadline_date": binding_dar_last,
        "binding_dar_jurisdictions": binding_dar_jurs,
        "hk_domestic_receipt": hk_annotated,
        "fact_provenance": provenance,
    }
    if scope_notes:
        res["verification_scope_note"] = " ".join(scope_notes)
    return res


HANDLERS = {TOOL: handle_hk_corridor_privacy_breach_eval}
