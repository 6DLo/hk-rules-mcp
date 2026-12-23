"""Cap. 7 Part IVA Subdivided Unit Renewal Rent Cap & Zero-Markup Utility Apportionment plugin."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.engine import format_hkd, parse_ymd_key
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_int, req_iso_date

FACT_FILE = "facts/cap7_tenancy.json"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_sdu_tenancy_eval",
        "description": (
            "Deterministic Hong Kong Cap. 7 Part IVA Subdivided Unit (SDU) regulated tenancy evaluator. "
            "Enforces s.120AAZE second-term renewal rent control (min(RVD private domestic rent index "
            "change bps, +1000 bps / +10%), including mandatory rent reduction when the RVD index change "
            "is negative), s.120AAZL prohibited non-permitted money/fees, s.120AAZM apportioned utility "
            "bill copies & zero-markup reimbursement offence, and s.120AAZT 60-day Form AR2 Notice of "
            "Tenancy deadline."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "first_term_monthly_rent_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "First-term regulated monthly rent in exact HK cents.",
                },
                "rvd_rent_index_change_bps": {
                    "type": "integer",
                    "minimum": -10000,
                    "maximum": 100000,
                    "description": "Signed RVD all-classes private domestic rental index change in basis points (1% = 100 bps, e.g. +4.2% = 420, -3.0% = -300).",
                },
                "proposed_second_term_rent_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Proposed or demanded second-term monthly rent in exact HK cents.",
                },
                "official_utility_bill_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total official CLP/HKE/WSD/gas/telecom utility bill for the premises in HK cents (default 0).",
                },
                "sum_apportioned_tenant_utility_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Sum of apportioned utility reimbursements charged across all SDU tenants on that bill in HK cents (default 0).",
                },
                "non_permitted_charges_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Any non-permitted fees/surcharges demanded outside Cap. 7 s.120AAZL specified heads in HK cents (default 0).",
                },
                "tenancy_commencement_date": {
                    "type": "string",
                    "description": "Optional tenancy term commencement date (YYYY-MM-DD, >= 2022-01-22) to compute s.120AAZT 60-day Form AR2 deadline.",
                },
            },
            "required": [
                "first_term_monthly_rent_cents",
                "rvd_rent_index_change_bps",
                "proposed_second_term_rent_cents",
            ],
        },
    }
]


def eval_sdu_tenancy(
    *,
    first_term_monthly_rent_cents: int,
    rvd_rent_index_change_bps: int,
    proposed_second_term_rent_cents: int,
    official_utility_bill_cents: int = 0,
    sum_apportioned_tenant_utility_cents: int = 0,
    non_permitted_charges_cents: int = 0,
    tenancy_commencement_date: str | None = None,
) -> dict[str, Any]:
    if (
        first_term_monthly_rent_cents < 0
        or proposed_second_term_rent_cents < 0
        or official_utility_bill_cents < 0
        or sum_apportioned_tenant_utility_cents < 0
        or non_permitted_charges_cents < 0
    ):
        raise ValueError("Rent and utility amounts must be non-negative integers.")
    if rvd_rent_index_change_bps < -10_000 or rvd_rent_index_change_bps > 100_000:
        raise ValueError("rvd_rent_index_change_bps out of range (-10000..100000).")

    schedule = load_fact_json(FACT_FILE)
    cap_bps = int(schedule["max_rent_increase_cap_bps"])

    ar2_due_iso: str | None = None
    if tenancy_commencement_date is not None:
        c_key, c_iso = parse_ymd_key(tenancy_commencement_date)
        if c_key < 20220122:
            raise ValueError("Cap. 7 Part IVA regulated SDU tenancies commenced on 2022-01-22.")
        c_dt = dt.date.fromisoformat(c_iso)
        ar2_due_iso = (c_dt + dt.timedelta(days=int(schedule["ar2_notice_deadline_days"]))).isoformat()

    control_percentage_bps = min(rvd_rent_index_change_bps, cap_bps)
    mandatory_reduction_applies = rvd_rent_index_change_bps < 0
    # Floor division (// 10_000) truncates sub-cent fractions to whole HK cents for the statutory rent ceiling.
    max_permitted_second_term_rent_cents = (
        first_term_monthly_rent_cents * max(0, 10_000 + control_percentage_bps)
    ) // 10_000

    rent_excess_cents = max(0, proposed_second_term_rent_cents - max_permitted_second_term_rent_cents)
    is_rent_compliant = rent_excess_cents == 0

    utility_bill_excess_cents = max(0, sum_apportioned_tenant_utility_cents - official_utility_bill_cents)
    utility_overcharge_cents = utility_bill_excess_cents + non_permitted_charges_cents
    is_utility_compliant = utility_overcharge_cents == 0

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap7.part_iva.sdu_tenancy_control",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap7.SduTenancy.s120aaze_second_term_rent_never_exceeds_plus_10pct",
            "HKRules.Rules.Cap7.SduTenancy.s120aaze_negative_index_mandates_rent_reduction",
            "HKRules.Rules.Cap7.SduTenancy.s120aaze_max_rent_monotone_in_first_rent_and_index",
            "HKRules.Rules.Cap7.SduTenancy.s120aazl_s120aazm_zero_markup_utility_compliance_iff",
            "HKRules.Rules.Cap7.SduTenancy.s120aazt_ar2_deadline_exact_60_days",
        ],
        "regime_applied": (
            "Cap. 7 Part IVA Regulated Subdivided Unit Tenancy Control "
            "(s.120AAZE min(RVD index, +10%) rent cap, s.120AAZL prohibited fees & s.120AAZM zero-markup utility rule)"
        ),
        "first_term_monthly_rent_cents": first_term_monthly_rent_cents,
        "rvd_rent_index_change_bps": rvd_rent_index_change_bps,
        "control_percentage_bps": control_percentage_bps,
        "mandatory_reduction_applies": mandatory_reduction_applies,
        "max_permitted_second_term_rent_cents": max_permitted_second_term_rent_cents,
        "max_permitted_second_term_rent_hkd": format_hkd(max_permitted_second_term_rent_cents),
        "proposed_second_term_rent_cents": proposed_second_term_rent_cents,
        "is_rent_compliant": is_rent_compliant,
        "rent_excess_cents": rent_excess_cents,
        "is_utility_compliant": is_utility_compliant,
        "utility_overcharge_cents": utility_overcharge_cents,
        "ar2_notice_due_date": ar2_due_iso,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }

    # Floor division (// 10_000) keeps the flat +10% comparator on the same whole-cent basis.
    flat_10pct_cents = (first_term_monthly_rent_cents * 11_000) // 10_000
    if not is_rent_compliant and proposed_second_term_rent_cents <= flat_10pct_cents:
        res["stale_weight_warning"] = (
            "Cap. 7 s.120AAZE caps second-term SDU rent at min(RVD index change, +10%) and mandates "
            "a rent cut when the RVD index is negative; a flat +10% or frozen-rent assumption violates Part IVA."
        )
    elif not is_utility_compliant:
        res["stale_weight_warning"] = (
            "Cap. 7 s.120AAZM prohibits per-kWh/per-cubic-metre utility markups or apportioned sums "
            "exceeding the official utility bill (and requires official bill copies), while s.120AAZL "
            "bans non-permitted fees/charges."
        )
    return res


def handle_hk_sdu_tenancy_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    first_rent = req_int(arguments, "first_term_monthly_rent_cents", min_val=0)
    index_bps = req_int(arguments, "rvd_rent_index_change_bps", min_val=-10_000, max_val=100_000)
    proposed_rent = req_int(arguments, "proposed_second_term_rent_cents", min_val=0)
    official_bill = req_int(arguments, "official_utility_bill_cents", default=0, min_val=0)
    tenant_sum = req_int(arguments, "sum_apportioned_tenant_utility_cents", default=0, min_val=0)
    non_perm = req_int(arguments, "non_permitted_charges_cents", default=0, min_val=0)
    raw_comm = arguments.get("tenancy_commencement_date")
    comm_iso = req_iso_date(raw_comm, "tenancy_commencement_date").isoformat() if raw_comm is not None else None
    return eval_sdu_tenancy(
        first_term_monthly_rent_cents=first_rent,
        rvd_rent_index_change_bps=index_bps,
        proposed_second_term_rent_cents=proposed_rent,
        official_utility_bill_cents=official_bill,
        sum_apportioned_tenant_utility_cents=tenant_sum,
        non_permitted_charges_cents=non_perm,
        tenancy_commencement_date=comm_iso,
    )


HANDLERS = {"hk_sdu_tenancy_eval": handle_hk_sdu_tenancy_eval}
