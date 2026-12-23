"""Cap. 310 Business Registration 1-Year / 3-Year Certificate Fees & PWIF Levy Window plugin."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_enum,
    req_int,
    req_iso_date,
)

FACT_FILE = "facts/cap310_br.json"
CERT_SCOPES = ("main", "branch")
APP_MODES = ("renewal_or_non_cr_new", "simultaneous_cr_incorporation")
VALIDITY_YEARS = (1, 3)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_business_reg_eval",
        "description": (
            "Deterministic Hong Kong Cap. 310 Business Registration 1-year & 3-year main/branch "
            "certificate fee and Protection of Wages on Insolvency Fund (PWIF) levy evaluator. "
            "Enforces the 1 April 2026 PWIF levy restoration (1-yr main HK$2,200 -> HK$2,350; "
            "3-yr main HK$6,020 -> HK$6,170), 3-year partial-waiver steps in 2024/25-2025/26, and "
            "one-stop Companies Registry incorporation submission-date routing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "certificate_scope": {
                    "type": "string",
                    "enum": list(CERT_SCOPES),
                    "description": "Main business certificate ('main') or branch certificate ('branch').",
                },
                "validity_years": {
                    "type": "integer",
                    "enum": [1, 3],
                    "description": "Certificate validity term in years (1 or 3).",
                },
                "application_mode": {
                    "type": "string",
                    "enum": list(APP_MODES),
                    "description": "Governing-date lookup mode: 'renewal_or_non_cr_new' uses commencement_date; 'simultaneous_cr_incorporation' uses cr_submission_date.",
                },
                "commencement_date": {
                    "type": "string",
                    "description": "Certificate commencement / renewal date in YYYY-MM-DD.",
                },
                "cr_submission_date": {
                    "type": "string",
                    "description": "Required when application_mode == 'simultaneous_cr_incorporation': one-stop CR incorporation submission date in YYYY-MM-DD.",
                },
            },
            "required": ["certificate_scope", "validity_years", "commencement_date"],
        },
    }
]


def eval_business_reg(
    *,
    certificate_scope: str,
    validity_years: int,
    commencement_date: str,
    application_mode: str = "renewal_or_non_cr_new",
    cr_submission_date: str | None = None,
) -> dict[str, Any]:
    if certificate_scope not in CERT_SCOPES:
        raise ValueError(f"Unsupported certificate_scope: {certificate_scope!r}")
    if validity_years not in VALIDITY_YEARS:
        raise ValueError("validity_years must be 1 or 3.")
    if application_mode not in APP_MODES:
        raise ValueError(f"Unsupported application_mode: {application_mode!r}")

    comm_key, comm_iso = parse_ymd_key(commencement_date)
    if application_mode == "simultaneous_cr_incorporation":
        if cr_submission_date is None:
            raise ValueError("cr_submission_date is required for simultaneous_cr_incorporation.")
        sub_key, sub_iso = parse_ymd_key(cr_submission_date)
        if sub_key > comm_key:
            raise ValueError("cr_submission_date cannot be later than commencement_date.")
        gov_key, gov_iso = sub_key, sub_iso
    else:
        gov_key, gov_iso = comm_key, comm_iso

    if gov_key < 20230401:
        raise ValueError("Pinned Cap. 310 BR fee table covers governing dates >= 2023-04-01.")

    schedule = load_fact_json(FACT_FILE)
    matched_row: dict[str, Any] | None = None
    for row in schedule["periods"]:
        s_key, _ = parse_ymd_key(str(row["start_date"]))
        e_raw = row.get("end_date")
        e_key = parse_ymd_key(str(e_raw))[0] if e_raw is not None else 99991231
        if s_key <= gov_key <= e_key:
            matched_row = row
            break
    if matched_row is None:
        raise ValueError(f"No Cap. 310 fee window matched governing date {gov_iso}.")

    cell_key = f"{certificate_scope}_{validity_years}yr"
    cell = matched_row[cell_key]
    fee_cents = int(cell["fee_cents"])
    pwif_levy_cents = int(cell["pwif_levy_cents"])
    total_payable_cents = fee_cents + pwif_levy_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap310.br.fee_and_levy",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap310.BusinessRegistration.br_total_payable_conservation_and_branch_le_main",
            "HKRules.Rules.Cap310.BusinessRegistration.pwif_levy_restored_2026_04_01_step",
            "HKRules.Rules.Cap310.BusinessRegistration.pwif_3yr_waiver_step_monotonicity",
            "HKRules.Rules.Cap310.BusinessRegistration.one_stop_cr_submission_date_straddle",
            "HKRules.Rules.Cap310.BusinessRegistration.three_year_certificate_strict_savings_vs_3x_one_year",
        ],
        "regime_applied": str(matched_row["label"]),
        "certificate_scope": certificate_scope,
        "validity_years": validity_years,
        "application_mode": application_mode,
        "governing_date_used": gov_iso,
        "fee_cents": fee_cents,
        "pwif_levy_cents": pwif_levy_cents,
        "total_payable_cents": total_payable_cents,
        "total_payable_hkd": format_hkd(total_payable_cents),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if gov_key >= 20260401:
        res["stale_weight_warning"] = (
            "The 2-year PWIF levy waiver expired on 31 March 2026; certificates governed on or after "
            "1 April 2026 include restored HK$150/yr PWIF levy (HK$2,350 1-yr main / HK$6,170 3-yr main)."
        )
    elif application_mode == "simultaneous_cr_incorporation" and comm_key >= 20260401 > gov_key:
        res["stale_weight_warning"] = (
            "Simultaneous CR one-stop incorporation uses the CR submission date rather than the later "
            "incorporation date to determine the Cap. 310 fee and PWIF levy window."
        )
    return res


def handle_hk_business_reg_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    scope = req_enum(arguments, "certificate_scope", CERT_SCOPES)
    years = req_int(arguments, "validity_years", min_val=1, max_val=3)
    if years not in VALIDITY_YEARS:
        raise ValueError("validity_years must be 1 or 3.")
    mode = req_enum(arguments, "application_mode", APP_MODES, default="renewal_or_non_cr_new")
    comm_iso = req_iso_date(arguments.get("commencement_date"), "commencement_date").isoformat()
    raw_sub = arguments.get("cr_submission_date")
    sub_iso = req_iso_date(raw_sub, "cr_submission_date").isoformat() if raw_sub is not None else None
    res = eval_business_reg(
        certificate_scope=scope,
        validity_years=years,
        commencement_date=comm_iso,
        application_mode=mode,
        cr_submission_date=sub_iso,
    )
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=res["governing_date_used"],
        schedule_label="IRD Business Registration fee and PWIF levy table",
    )


HANDLERS = {"hk_business_reg_eval": handle_hk_business_reg_eval}
