"""Cap. 59 FIUO & Cap. 509 OSH 2023 Penalty Overhaul (2023-04-28), 9m Bar & Cap. 282 Reporting."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "statutes"
TOOL = "hk_cap59_osh_penalties_eval"
RULE_ID = "cap59_cap509.osh_penalties_2023"
FACT_FILE = "facts/cap59_cap509_osh_penalties_2023.json"
STATUTORY_CUTOFFS = {
    "cap59_cap509_osh_penalties_2023": "2023-04-28",
}

CUTOFF_2023_04_28 = "2023-04-28"
FIRST_DATE = "1900-01-01"
LAST_DATE = "2100-12-31"
MAX_CONTINUING_BREACH_DAYS = 3650
TIER3 = "tier3_lean4_proved"

ORDINANCES = ("cap59_fiuo", "cap509_osho")
OFFENCE_CATEGORIES = (
    "employer_general_duty",
    "employee_general_duty",
    "improvement_notice",
    "suspension_notice",
)
PROSECUTION_MODES = ("summary", "indictment")
ACCIDENT_SEVERITIES = (
    "none",
    "non_fatal_le_3_days",
    "non_fatal_gt_3_days",
    "fatal",
)

CAP59_OSH_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap59.OshPenalties2023.osh_regime_routes_by_cutoff",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_summary_limitation_months_by_regime",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_pre2023_indictment_unavailable_and_downgraded",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_indictment_effective_iff_post2023_employer_gd",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_employer_gd_indictment_10m_turnover_wilful_24m",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_employer_gd_summary_3m",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_pre2023_employer_gd_cap59_vs_cap509_distinction",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_employee_gd_summary_only_and_fine_jump",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_notice_penalties_and_daily_fine_exact",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_post2023_fine_strictly_dominates_pre2023",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_continuing_fine_total_exact",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_prosecution_time_barred_iff",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_prosecution_days_exact_when_not_barred",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_cap282_reporting_window_exact",
    "HKRules.Rules.Cap59.OshPenalties2023.osh_cap282_late_penalty_level5_iff",
)

_DAY = {"type": "string", "format": "date"}
_ALLOWED_KEYS = frozenset({
    "ordinance",
    "offence_category",
    "offence_date",
    "prosecution_mode",
    "wilful_or_reckless",
    "continuing_breach_days",
    "prosecution_commenced_date",
    "accident_severity",
    "accident_date",
    "notice_filed_date",
})

TOOLS: list[dict[str, Any]] = [
    {
        "name": TOOL,
        "description": (
            "Hong Kong Cap. 59 FIUO & Cap. 509 OSH 2023 Penalty Overhaul evaluator (Ord. No. 5 of 2023, "
            "effective 2023-04-28, no retrospective effect). Computes pre- vs post-2023-04-28 maximum fines "
            "(integer HK cents) and imprisonment months for employer general duty (HK$10M indictable with "
            "0m non-wilful / 24m wilful and mandatory turnover consideration vs HK$3M summary; pre-2023 "
            "HK$500k Cap. 59 / HK$200k Cap. 509), employee general duty (HK$150k vs pre-2023 HK$25k non-wilful "
            "/ HK$50k wilful Cap. 59, HK$50k Cap. 509), improvement notices (HK$400k vs HK$200k, 12m), and "
            "suspension notices (HK$1M + HK$100k/day vs HK$500k + HK$50k/day, 12m); evaluates the 9-month "
            "summary prosecution limitation bar (vs 6 months pre-2023); and checks Cap. 282 s. 15 accident "
            "reporting deadlines (7d fatal / 14d non-fatal, Form 2 vs Form 2B, Level 5 HK$50k penalty)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "ordinance": {
                    "type": "string",
                    "enum": list(ORDINANCES),
                    "description": "Primary ordinance: cap59_fiuo (Factories and Industrial Undertakings Ordinance) or cap509_osho (Occupational Safety and Health Ordinance).",
                },
                "offence_category": {
                    "type": "string",
                    "enum": list(OFFENCE_CATEGORIES),
                    "description": "Offence category: employer_general_duty, employee_general_duty, improvement_notice, or suspension_notice.",
                },
                "offence_date": {
                    **_DAY,
                    "description": "Date the offence was committed (YYYY-MM-DD). >= 2023-04-28 routes to the post-2023 overhaul regime.",
                },
                "prosecution_mode": {
                    "type": "string",
                    "enum": list(PROSECUTION_MODES),
                    "description": "Requested prosecution mode: summary or indictment (default summary). Indictment is only available for post-2023-04-28 employer_general_duty.",
                },
                "wilful_or_reckless": {
                    "type": "boolean",
                    "description": "True if committed wilfully and without reasonable excuse (Cap. 59) or intentionally, knowingly or recklessly (Cap. 509). Enables 6m summary imprisonment on general duty offences.",
                },
                "continuing_breach_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CONTINUING_BREACH_DAYS,
                    "description": "Number of continuing breach days for suspension_notice daily fine accrual (default 0).",
                },
                "prosecution_commenced_date": {
                    **_DAY,
                    "description": "Optional date prosecution was commenced (YYYY-MM-DD) to test the 6m/9m summary prosecution limitation bar.",
                },
                "accident_severity": {
                    "type": "string",
                    "enum": list(ACCIDENT_SEVERITIES),
                    "description": "Optional Cap. 282 s. 15 workplace accident / occupational disease severity (default none).",
                },
                "accident_date": {
                    **_DAY,
                    "description": "Optional date of accident or employer knowledge starting Cap. 282 s. 15 clock (requires accident_severity != none; defaults to offence_date).",
                },
                "notice_filed_date": {
                    **_DAY,
                    "description": "Optional date Form 2 / Form 2B notice was filed with the Commissioner for Labour (requires accident_severity != none).",
                },
            },
            "required": ["ordinance", "offence_category", "offence_date"],
            "additionalProperties": False,
        },
    }
]


def _req_iso_strict(arguments: dict[str, Any], field: str, *, allow_missing: bool = False) -> date | None:
    if field not in arguments:
        if allow_missing:
            return None
        raise ValueError(f"{field} is required.")
    raw = arguments[field]
    if not isinstance(raw, str):
        raise ValueError(f"{field} must be a strict YYYY-MM-DD string.")
    parsed = req_iso_date(raw, field)
    if raw != parsed.isoformat():
        raise ValueError(f"{field} must be a strict canonical YYYY-MM-DD string without whitespace.")
    iso = parsed.isoformat()
    if iso < FIRST_DATE or iso > LAST_DATE:
        raise ValueError(f"{field} must be between {FIRST_DATE} and {LAST_DATE}.")
    return parsed


def _add_months(d: date, months: int) -> date:
    total = (d.month - 1) + months
    target_year = d.year + (total // 12)
    target_month = (total % 12) + 1
    target_day = min(d.day, monthrange(target_year, target_month)[1])
    return date(target_year, target_month, target_day)


def _iso(d: date | None) -> str | None:
    return d.isoformat() if d is not None else None


def _statutory_citation(ordinance: str, offence_category: str) -> str:
    if offence_category == "employer_general_duty":
        return "Cap. 59 s. 6A(3)-(4)" if ordinance == "cap59_fiuo" else "Cap. 509 s. 6(3)-(4)"
    if offence_category == "employee_general_duty":
        return "Cap. 59 s. 6B(2)-(3)" if ordinance == "cap59_fiuo" else "Cap. 509 s. 8"
    if offence_category == "improvement_notice":
        return "Cap. 509 s. 9(5)"
    return "Cap. 509 s. 10(6)"


def handle_hk_cap59_osh_penalties_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("arguments must be a JSON object.")
    extra = sorted(set(arguments.keys()) - _ALLOWED_KEYS)
    if extra:
        raise ValueError(f"Unsupported argument(s): {', '.join(extra)}")

    facts = load_fact_json(FACT_FILE)
    cutoff_iso = str(facts["effective_date"])
    ordinances = tuple(str(x) for x in facts["ordinances"])
    categories = tuple(str(x) for x in facts["offence_categories"])
    modes = tuple(str(x) for x in facts["prosecution_modes"])
    severities = tuple(str(x) for x in facts["accident_severities"])
    max_days = int(facts["max_continuing_breach_days"])

    ordinance = req_enum(arguments, "ordinance", ordinances)
    offence_category = req_enum(arguments, "offence_category", categories)
    offence_date = _req_iso_strict(arguments, "offence_date")
    assert offence_date is not None
    requested_mode = req_enum(arguments, "prosecution_mode", modes, default="summary")
    wilful_or_reckless = req_bool(arguments, "wilful_or_reckless", default=False)
    continuing_breach_days = req_int(
        arguments,
        "continuing_breach_days",
        default=0,
        min_val=0,
        max_val=max_days,
    )
    prosecution_date = _req_iso_strict(arguments, "prosecution_commenced_date", allow_missing=True)
    accident_severity = req_enum(arguments, "accident_severity", severities, default="none")
    accident_date_raw = _req_iso_strict(arguments, "accident_date", allow_missing=True)
    notice_filed_date = _req_iso_strict(arguments, "notice_filed_date", allow_missing=True)

    if prosecution_date is not None and prosecution_date < offence_date:
        raise ValueError("prosecution_commenced_date cannot precede offence_date.")
    if accident_severity == "none":
        if accident_date_raw is not None:
            raise ValueError("accident_date requires accident_severity other than 'none'.")
        if notice_filed_date is not None:
            raise ValueError("notice_filed_date requires accident_severity other than 'none'.")
        accident_anchor: date | None = None
    else:
        accident_anchor = accident_date_raw if accident_date_raw is not None else offence_date
        if notice_filed_date is not None and notice_filed_date < accident_anchor:
            raise ValueError("notice_filed_date cannot precede accident_date (or offence_date when omitted).")

    is_post_2023 = offence_date.isoformat() >= cutoff_iso
    regime_applied = "post_2023_overhaul_regime" if is_post_2023 else "pre_2023_legacy_regime"
    table = facts["penalties_post_2023"] if is_post_2023 else facts["penalties_pre_2023"]
    row = table[offence_category]

    indictment_available = bool(row["indictment_available"])
    if requested_mode == "indictment" and indictment_available:
        effective_mode = "indictment"
        indictment_downgraded = False
    else:
        effective_mode = "summary"
        indictment_downgraded = requested_mode == "indictment" and not indictment_available

    daily_continuing_fine_cents = 0
    turnover_required = False
    if offence_category == "employer_general_duty":
        if effective_mode == "indictment":
            max_fine_cents = int(row["indictment_max_fine_cents"])
            max_imprisonment_months = (
                int(row["indictment_wilful_imprisonment_months"])
                if wilful_or_reckless
                else int(row["indictment_non_wilful_imprisonment_months"])
            )
            turnover_required = bool(row["indictment_turnover_consideration_required"])
        else:
            if is_post_2023:
                max_fine_cents = int(row["summary_max_fine_cents"])
            elif ordinance == "cap59_fiuo":
                max_fine_cents = int(row["cap59_fiuo_summary_max_fine_cents"])
            else:
                max_fine_cents = int(row["cap509_osho_summary_max_fine_cents"])
            max_imprisonment_months = (
                int(row["summary_wilful_imprisonment_months"])
                if wilful_or_reckless
                else int(row["summary_non_wilful_imprisonment_months"])
            )
    elif offence_category == "employee_general_duty":
        if is_post_2023:
            max_fine_cents = int(row["summary_max_fine_cents"])
        elif ordinance == "cap59_fiuo":
            max_fine_cents = (
                int(row["cap59_fiuo_wilful_summary_max_fine_cents"])
                if wilful_or_reckless
                else int(row["cap59_fiuo_non_wilful_summary_max_fine_cents"])
            )
        else:
            max_fine_cents = int(row["cap509_osho_summary_max_fine_cents"])
        max_imprisonment_months = (
            int(row["summary_wilful_imprisonment_months"])
            if wilful_or_reckless
            else int(row["summary_non_wilful_imprisonment_months"])
        )
    else:
        max_fine_cents = int(row["summary_max_fine_cents"])
        max_imprisonment_months = int(row["summary_imprisonment_months"])
        daily_continuing_fine_cents = int(row["daily_continuing_fine_cents"])

    continuing_fine_accrued_cents = daily_continuing_fine_cents * continuing_breach_days
    total_max_fine_cents = max_fine_cents + continuing_fine_accrued_cents

    summary_limitation_months = (
        int(facts["summary_limitation_months_post_2023"])
        if is_post_2023
        else int(facts["summary_limitation_months_pre_2023"])
    )
    summary_prosecution_deadline = _add_months(offence_date, summary_limitation_months)
    summary_time_bar_applies = effective_mode == "summary"

    if prosecution_date is None or not summary_time_bar_applies:
        prosecution_time_barred = False
        days_remaining_to_prosecute = 0
        days_overdue_to_prosecute = 0
    elif prosecution_date > summary_prosecution_deadline:
        prosecution_time_barred = True
        days_remaining_to_prosecute = 0
        days_overdue_to_prosecute = (prosecution_date - summary_prosecution_deadline).days
    else:
        prosecution_time_barred = False
        days_remaining_to_prosecute = (summary_prosecution_deadline - prosecution_date).days
        days_overdue_to_prosecute = 0

    cap282_cfg = facts["cap282_reporting"]
    incap_threshold = int(cap282_cfg["incapacity_form2_threshold_days"])
    if accident_severity == "none":
        cap282_window_days = 0
        cap282_required_form: str | None = None
        cap282_max_fine_cents = 0
        cap282_deadline: date | None = None
        cap282_late = False
        cap282_days_remaining = 0
        cap282_days_overdue = 0
    else:
        assert accident_anchor is not None
        if accident_severity == "fatal":
            cap282_window_days = int(cap282_cfg["fatal_window_days"])
            cap282_required_form = str(cap282_cfg["form_fatal_or_gt_3_days"])
        elif accident_severity == "non_fatal_gt_3_days":
            cap282_window_days = int(cap282_cfg["non_fatal_window_days"])
            cap282_required_form = str(cap282_cfg["form_fatal_or_gt_3_days"])
        else:
            cap282_window_days = int(cap282_cfg["non_fatal_window_days"])
            cap282_required_form = str(cap282_cfg["form_le_3_days"])
        cap282_max_fine_cents = int(cap282_cfg["max_fine_level5_cents"])
        cap282_deadline = accident_anchor + timedelta(days=cap282_window_days)
        if notice_filed_date is None:
            cap282_late = False
            cap282_days_remaining = 0
            cap282_days_overdue = 0
        elif notice_filed_date > cap282_deadline:
            cap282_late = True
            cap282_days_remaining = 0
            cap282_days_overdue = (notice_filed_date - cap282_deadline).days
        else:
            cap282_late = False
            cap282_days_remaining = (cap282_deadline - notice_filed_date).days
            cap282_days_overdue = 0

    notes: list[str] = []
    if indictment_downgraded:
        if not is_post_2023:
            notes.append(
                f"Offence date precedes {CUTOFF_2023_04_28}; Ord. No. 5 of 2023 has no retrospective effect, "
                "so indictment is unavailable and prosecution routes to summary mode."
            )
        else:
            notes.append(
                "Indictment is only available for post-2023-04-28 employer_general_duty breaches; "
                "routed to summary mode."
            )
    if turnover_required:
        notes.append(
            "On conviction on indictment, the court must order disclosure of and consider the convicted "
            "entity's Hong Kong business turnover and financial information when assessing the fine "
            "(Cap. 59 ss. 20-21; equivalent Cap. 509 turnover provision)."
        )
    if ordinance == "cap59_fiuo" and offence_category in ("improvement_notice", "suspension_notice"):
        notes.append(
            "Cap. 509 ss. 9-10 improvement and suspension notices apply to industrial undertakings "
            "regulated under Cap. 59 as well as Cap. 509 workplaces."
        )
    if offence_category == "suspension_notice" and continuing_breach_days > 0:
        notes.append(
            f"Daily continuing fine accrues for {continuing_breach_days} day(s) of knowing continuation "
            "under Cap. 509 s. 10(6)."
        )
    if offence_category == "improvement_notice" and continuing_breach_days > 0:
        notes.append("Cap. 509 s. 9(5) improvement notice breaches carry no statutory daily continuing fine.")
    if accident_severity == "non_fatal_le_3_days":
        notes.append(
            f"Temporary incapacity not exceeding {incap_threshold} days uses {cap282_required_form} "
            "under Cap. 282 s. 15(1A)(b) within 14 days."
        )
    elif accident_severity in ("fatal", "non_fatal_gt_3_days"):
        notes.append(
            f"Fatal accidents (7 days) and incapacity exceeding {incap_threshold} days (14 days) use "
            f"{cap282_required_form} under Cap. 282 s. 15(1A)(a)."
        )

    return {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": regime_applied,
        "ordinance": ordinance,
        "offence_category": offence_category,
        "statutory_citation": _statutory_citation(ordinance, offence_category),
        "offence_date": offence_date.isoformat(),
        "requested_mode": requested_mode,
        "effective_mode": effective_mode,
        "indictment_available": indictment_available,
        "indictment_downgraded": indictment_downgraded,
        "wilful_or_reckless": wilful_or_reckless,
        "max_fine_cents": max_fine_cents,
        "max_imprisonment_months": max_imprisonment_months,
        "daily_continuing_fine_cents": daily_continuing_fine_cents,
        "continuing_breach_days": continuing_breach_days,
        "continuing_fine_accrued_cents": continuing_fine_accrued_cents,
        "total_max_fine_cents": total_max_fine_cents,
        "turnover_consideration_required": turnover_required,
        "summary_limitation_months": summary_limitation_months,
        "summary_prosecution_deadline": summary_prosecution_deadline.isoformat(),
        "summary_time_bar_applies": summary_time_bar_applies,
        "prosecution_commenced_date": _iso(prosecution_date),
        "prosecution_time_barred": prosecution_time_barred,
        "days_remaining_to_prosecute": days_remaining_to_prosecute,
        "days_overdue_to_prosecute": days_overdue_to_prosecute,
        "accident_severity": accident_severity,
        "accident_date": _iso(accident_anchor),
        "cap282_window_days": cap282_window_days,
        "cap282_required_form": cap282_required_form,
        "cap282_reporting_deadline": _iso(cap282_deadline),
        "notice_filed_date": _iso(notice_filed_date),
        "cap282_reporting_late": cap282_late,
        "cap282_days_remaining": cap282_days_remaining,
        "cap282_days_overdue": cap282_days_overdue,
        "cap282_max_fine_cents": cap282_max_fine_cents,
        "scope_note": (
            "Clean-room evaluation of Cap. 59 FIUO & Cap. 509 OSH maximum penalties across the 2023-04-28 "
            "commencement cutoff (Ord. No. 5 of 2023), 6m vs 9m summary prosecution bar (Cap. 59 s. 17A / "
            "Cap. 509 s. 34A from offence_date; Cap. 59 Schedule 5 discovery-triggered offences and judicial "
            "sentencing discretion are outside scope), and Cap. 282 s. 15 reporting windows (7d/14d, Level 5)."
        ),
        "notes": notes,
        "verification_tier": TIER3,
        "lean_theorems": list(CAP59_OSH_LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }


HANDLERS = {TOOL: handle_hk_cap59_osh_penalties_eval}
