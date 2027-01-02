"""Zero-Lean, zero-float pure-Python integer-cent runtime engine for hk-rules-mcp.

Allows new Hong Kong statutory rules and live DATA.GOV.HK adapters to ship in 5 minutes
at `tier1_official_vectors` / `tier2_boundary_swept`, while Gold-tier rules
(`tier3_lean4_proved`) are differential-tested in CI against the compiled Lean 4.36.0
kernel binary (`.lake/build/bin/hk-rules`).
"""

from __future__ import annotations

import calendar
import datetime as dt
from typing import Any

from hk_rules_mcp.rules import load_fact_json


def format_hkd(cents: int) -> str:
    dollars, rem = divmod(cents, 100)
    if rem == 0:
        return f"HK${dollars}"
    return f"HK${dollars}.{rem:02d}"


def ceil_div_dollar_cents(num: int, den: int) -> int:
    return ((num + (den - 1)) // den) * 100


def parse_ymd_key(iso_str: str) -> tuple[int, str]:
    if not isinstance(iso_str, str):
        raise ValueError("Date must be a YYYY-MM-DD string.")
    s = iso_str.strip()
    parts = s.split("-")
    if (
        len(parts) != 3
        or len(parts[0]) != 4
        or len(parts[1]) != 2
        or len(parts[2]) != 2
        or not all(p.isascii() and p.isdigit() for p in parts)
    ):
        raise ValueError(f"Invalid ISO date (expected YYYY-MM-DD): {iso_str!r}")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1900 <= y <= 2100):
        raise ValueError(f"Date year out of supported range (1900..2100): {iso_str!r}")
    dt.date(y, m, d)
    return (y * 10000 + m * 100 + d, f"{y:04d}-{m:02d}-{d:02d}")


B_4M = 400_000_000
B_4_32378M = 432_378_000
B_4_5M = 450_000_000
B_4_93548M = 493_548_000
B_6M = 600_000_000
B_6_64286M = 664_286_000
B_9M = 900_000_000
B_10_08M = 1_008_000_000
B_20M = 2_000_000_000
B_21_73912M = 2_173_912_000
B_100M = 10_000_000_000
B_109_57447M = 10_957_447_000


def eval_scale2_post2026(p: int) -> int:
    if p <= B_4M:
        return 10_000
    if p <= B_4_32378M:
        return 10_000 + ceil_div_dollar_cents(p - B_4M, 500)
    if p <= B_4_5M:
        return ceil_div_dollar_cents(p * 3, 20_000)
    if p <= B_4_93548M:
        return 6_750_000 + ceil_div_dollar_cents(p - B_4_5M, 1_000)
    if p <= B_6M:
        return ceil_div_dollar_cents(p * 9, 40_000)
    if p <= B_6_64286M:
        return 13_500_000 + ceil_div_dollar_cents(p - B_6M, 1_000)
    if p <= B_9M:
        return ceil_div_dollar_cents(p * 3, 10_000)
    if p <= B_10_08M:
        return 27_000_000 + ceil_div_dollar_cents(p - B_9M, 1_000)
    if p <= B_20M:
        return ceil_div_dollar_cents(p * 3, 8_000)
    if p <= B_21_73912M:
        return 75_000_000 + ceil_div_dollar_cents(p - B_20M, 1_000)
    if p <= B_100M:
        return ceil_div_dollar_cents(p * 17, 40_000)
    if p <= B_109_57447M:
        return 425_000_000 + ceil_div_dollar_cents((p - B_100M) * 3, 1_000)
    return ceil_div_dollar_cents(p * 13, 20_000)


def eval_scale3_post2026(p: int) -> int:
    if p <= B_4M:
        return 10_000
    if p <= B_4_32378M:
        return 10_000 + ceil_div_dollar_cents(p - B_4M, 500)
    if p <= B_4_5M:
        return ceil_div_dollar_cents(p * 3, 20_000)
    if p <= B_4_93548M:
        return 6_750_000 + ceil_div_dollar_cents(p - B_4_5M, 1_000)
    if p <= B_6M:
        return ceil_div_dollar_cents(p * 9, 40_000)
    if p <= B_6_64286M:
        return 13_500_000 + ceil_div_dollar_cents(p - B_6M, 1_000)
    if p <= B_9M:
        return ceil_div_dollar_cents(p * 3, 10_000)
    if p <= B_10_08M:
        return 27_000_000 + ceil_div_dollar_cents(p - B_9M, 1_000)
    if p <= B_20M:
        return ceil_div_dollar_cents(p * 3, 8_000)
    if p <= B_21_73912M:
        return 75_000_000 + ceil_div_dollar_cents(p - B_20M, 1_000)
    return ceil_div_dollar_cents(p * 17, 40_000)


S1P2_2M = 200_000_000
S1P2_2_17647M = 217_647_000
S1P2_3M = 300_000_000
S1P2_3_29033M = 329_033_000
S1P2_4M = 400_000_000
S1P2_4_42858M = 442_858_000
S1P2_6M = 600_000_000
S1P2_6_72M = 672_000_000
S1P2_20M = 2_000_000_000
S1P2_21_73913M = 2_173_913_000


def eval_scale1_part2(p: int) -> int:
    """Evaluate historical Cap. 117 First Schedule Head 1(1)/(1A) Part 2 of Scale 1 (1.5% to 8.5%).

    In force 2013-02-23 to 2016-11-04 (residential; replaced 2016-11-05 and aligned to Scale 2
    since 2024-02-28) and 2013-02-23 to 2020-11-25 (non-residential); repealed 2020-11-26.
    """
    if p <= S1P2_2M:
        return ceil_div_dollar_cents(p * 3, 20_000)
    if p <= S1P2_2_17647M:
        return 3_000_000 + ceil_div_dollar_cents(p - S1P2_2M, 500)
    if p <= S1P2_3M:
        return ceil_div_dollar_cents(p * 3, 10_000)
    if p <= S1P2_3_29033M:
        return 9_000_000 + ceil_div_dollar_cents(p - S1P2_3M, 500)
    if p <= S1P2_4M:
        return ceil_div_dollar_cents(p * 9, 20_000)
    if p <= S1P2_4_42858M:
        return 18_000_000 + ceil_div_dollar_cents(p - S1P2_4M, 500)
    if p <= S1P2_6M:
        return ceil_div_dollar_cents(p * 3, 5_000)
    if p <= S1P2_6_72M:
        return 36_000_000 + ceil_div_dollar_cents(p - S1P2_6M, 500)
    if p <= S1P2_20M:
        return ceil_div_dollar_cents(p * 3, 4_000)
    if p <= S1P2_21_73913M:
        return 150_000_000 + ceil_div_dollar_cents(p - S1P2_20M, 500)
    return ceil_div_dollar_cents(p * 17, 20_000)


def describe_scale1_part2_band(p: int) -> str:
    if p <= S1P2_2M:
        return "Up to HK$2,000,000: 1.5% rounded up to nearest HK$1"
    if p <= S1P2_2_17647M:
        return "Marginal relief HK$2,000,001 to HK$2,176,470: HK$30,000 + 20% of excess over HK$2,000,000"
    if p <= S1P2_3M:
        return "HK$2,176,471 to HK$3,000,000: 3.0% rounded up to nearest HK$1"
    if p <= S1P2_3_29033M:
        return "Marginal relief HK$3,000,001 to HK$3,290,330: HK$90,000 + 20% of excess over HK$3,000,000"
    if p <= S1P2_4M:
        return "HK$3,290,331 to HK$4,000,000: 4.5% rounded up to nearest HK$1"
    if p <= S1P2_4_42858M:
        return "Marginal relief HK$4,000,001 to HK$4,428,580: HK$180,000 + 20% of excess over HK$4,000,000"
    if p <= S1P2_6M:
        return "HK$4,428,581 to HK$6,000,000: 6.0% rounded up to nearest HK$1"
    if p <= S1P2_6_72M:
        return "Marginal relief HK$6,000,001 to HK$6,720,000: HK$360,000 + 20% of excess over HK$6,000,000"
    if p <= S1P2_20M:
        return "HK$6,720,001 to HK$20,000,000: 7.5% rounded up to nearest HK$1"
    if p <= S1P2_21_73913M:
        return "Marginal relief HK$20,000,001 to HK$21,739,130: HK$1,500,000 + 20% of excess over HK$20,000,000"
    return "Above HK$21,739,130: 8.5% rounded up to nearest HK$1"


def describe_scale2_post2026_band(p: int) -> str:
    if p <= B_4M:
        return "Up to HK$4,000,000: fixed HK$100"
    if p <= B_4_32378M:
        return "Marginal relief HK$4,000,001 to HK$4,323,780: HK$100 + 20% of excess over HK$4,000,000"
    if p <= B_4_5M:
        return "HK$4,323,781 to HK$4,500,000: 1.5% rounded up to nearest HK$1"
    if p <= B_4_93548M:
        return "Marginal relief HK$4,500,001 to HK$4,935,480: HK$67,500 + 10% of excess over HK$4,500,000"
    if p <= B_6M:
        return "HK$4,935,481 to HK$6,000,000: 2.25% rounded up to nearest HK$1"
    if p <= B_6_64286M:
        return "Marginal relief HK$6,000,001 to HK$6,642,860: HK$135,000 + 10% of excess over HK$6,000,000"
    if p <= B_9M:
        return "HK$6,642,861 to HK$9,000,000: 3.0% rounded up to nearest HK$1"
    if p <= B_10_08M:
        return "Marginal relief HK$9,000,001 to HK$10,080,000: HK$270,000 + 10% of excess over HK$9,000,000"
    if p <= B_20M:
        return "HK$10,080,001 to HK$20,000,000: 3.75% rounded up to nearest HK$1"
    if p <= B_21_73912M:
        return "Marginal relief HK$20,000,001 to HK$21,739,120: HK$750,000 + 10% of excess over HK$20,000,000"
    if p <= B_100M:
        return "HK$21,739,121 to HK$100,000,000: 4.25% rounded up to nearest HK$1"
    if p <= B_109_57447M:
        return "Marginal relief HK$100,000,001 to HK$109,574,470: HK$4,250,000 + 30% of excess over HK$100,000,000"
    return "Above HK$109,574,470: 6.5% rounded up to nearest HK$1"


HA_SCHEMES: tuple[str, ...] = (
    "prh",
    "hos_white_form",
    "wsm_white_form",
    "hos_green_form",
    "gsh_green_form",
)
HA_MPF_MIN_RELEVANT_INCOME_CENTS = 710_000
HA_MPF_MAX_DEDUCTION_PER_EARNER_CENTS = 150_000
HA_MAX_EARNERS = 16

HA_PRH_ORDINARY_2026_27: dict[int, tuple[int, int]] = {
    1: (1_323_000, 29_500_000),
    2: (2_068_000, 40_000_000),
    3: (2_587_000, 52_100_000),
    4: (3_202_000, 60_800_000),
    5: (4_015_000, 67_500_000),
    6: (4_662_000, 73_100_000),
    7: (5_140_000, 78_100_000),
    8: (5_747_000, 81_600_000),
    9: (6_338_000, 90_400_000),
    10: (6_915_000, 97_400_000),
}

HA_PRH_NON_RELATED_ELDERLY_2026_27: dict[int, tuple[int, int]] = {
    2: (2_482_000, 80_000_000),
    3: (3_104_000, 104_200_000),
    4: (3_842_000, 121_600_000),
    5: (4_818_000, 135_000_000),
    6: (5_894_000, 146_200_000),
    7: (6_168_000, 156_200_000),
    8: (6_896_000, 163_200_000),
    9: (7_606_000, 180_800_000),
    10: (8_298_000, 194_800_000),
}

HA_WHITE_FORM_1P_LIMITS_CENTS: tuple[int, int] = (3_000_000, 61_500_000)
HA_WHITE_FORM_2P_PLUS_LIMITS_CENTS: tuple[int, int] = (6_000_000, 123_000_000)


def calc_statutory_employee_mpf_cents(monthly_gross_cents: int) -> int:
    if monthly_gross_cents < 0:
        raise ValueError("Earner monthly gross income must be non-negative.")
    if monthly_gross_cents < HA_MPF_MIN_RELEVANT_INCOME_CENTS:
        return 0
    ded = (monthly_gross_cents * 5 + 50) // 100
    if ded > HA_MPF_MAX_DEDUCTION_PER_EARNER_CENTS:
        return HA_MPF_MAX_DEDUCTION_PER_EARNER_CENTS
    return ded


def eval_housing(
    scheme: str,
    household_size: int,
    monthly_gross_income_cents: int | None = None,
    mandatory_mpf_deduction_cents: int | None = None,
    earner_monthly_gross_incomes_cents: list[int] | None = None,
    net_asset_cents: int | None = None,
    application_date: str = "2026-04-01",
    all_elderly_60_plus: bool = False,
    is_non_related_elderly: bool = False,
    unborn_children_16w_plus: int = 0,
    owns_hk_domestic_property: bool = False,
    has_valid_green_form_or_prh_tenancy: bool = False,
    ha_limits: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if scheme not in HA_SCHEMES:
        raise ValueError(f"Unsupported housing scheme: {scheme!r}")
    if household_size < 1:
        raise ValueError("household_size must be at least 1.")
    if unborn_children_16w_plus < 0:
        raise ValueError("unborn_children_16w_plus must be non-negative.")

    d_key, d_iso = parse_ymd_key(application_date)
    if scheme == "prh" and d_key < 20260401:
        raise ValueError("PRH 2026/27 schedule requires application_date >= 2026-04-01.")

    is_green_form = scheme in ("hos_green_form", "gsh_green_form")
    effective_size = household_size + unborn_children_16w_plus
    size_bucket = 10 if effective_size >= 10 else effective_size

    per_earner_mpf: list[int] | None = None
    if earner_monthly_gross_incomes_cents is not None:
        if (
            not isinstance(earner_monthly_gross_incomes_cents, list)
            or len(earner_monthly_gross_incomes_cents) == 0
            or len(earner_monthly_gross_incomes_cents) > HA_MAX_EARNERS
        ):
            raise ValueError(f"earner_monthly_gross_incomes_cents must be a list of 1..{HA_MAX_EARNERS} integers.")
        for g in earner_monthly_gross_incomes_cents:
            if isinstance(g, bool) or not isinstance(g, int) or g < 0:
                raise ValueError("Each item in earner_monthly_gross_incomes_cents must be a non-negative integer.")
        total_gross_cents = sum(earner_monthly_gross_incomes_cents)
        if monthly_gross_income_cents is not None and monthly_gross_income_cents != total_gross_cents:
            raise ValueError("monthly_gross_income_cents conflicts with sum(earner_monthly_gross_incomes_cents).")
        per_earner_mpf = [calc_statutory_employee_mpf_cents(g) for g in earner_monthly_gross_incomes_cents]
        auto_mpf_total = sum(per_earner_mpf)
        if mandatory_mpf_deduction_cents is None:
            deductible_mpf_cents = auto_mpf_total
        else:
            if mandatory_mpf_deduction_cents < 0:
                raise ValueError("mandatory_mpf_deduction_cents must be non-negative.")
            deductible_mpf_cents = (
                mandatory_mpf_deduction_cents
                if mandatory_mpf_deduction_cents <= auto_mpf_total
                else auto_mpf_total
            )
    else:
        if monthly_gross_income_cents is None:
            if is_green_form:
                total_gross_cents = 0
            else:
                raise ValueError("Either monthly_gross_income_cents or earner_monthly_gross_incomes_cents is required.")
        else:
            if monthly_gross_income_cents < 0:
                raise ValueError("monthly_gross_income_cents must be non-negative.")
            total_gross_cents = monthly_gross_income_cents

        if mandatory_mpf_deduction_cents is None:
            deductible_mpf_cents = 0
        else:
            if mandatory_mpf_deduction_cents < 0:
                raise ValueError("mandatory_mpf_deduction_cents must be non-negative.")
            five_pct_cap = (total_gross_cents * 5 + 50) // 100
            household_earner_cap = max(1, household_size) * HA_MPF_MAX_DEDUCTION_PER_EARNER_CENTS
            cap = five_pct_cap if five_pct_cap <= household_earner_cap else household_earner_cap
            deductible_mpf_cents = mandatory_mpf_deduction_cents if mandatory_mpf_deduction_cents <= cap else cap

    assessable_monthly_income_cents = max(0, total_gross_cents - deductible_mpf_cents)

    if net_asset_cents is None:
        if is_green_form:
            resolved_net_asset_cents = 0
        else:
            raise ValueError("Missing required integer field: net_asset_cents")
    else:
        if net_asset_cents < 0:
            raise ValueError("net_asset_cents must be non-negative.")
        resolved_net_asset_cents = net_asset_cents

    income_limit_cents: int | None
    asset_limit_cents: int | None
    if scheme == "prh":
        if is_non_related_elderly:
            if effective_size < 2:
                raise ValueError("Non-related elderly PRH households require effective household size >= 2.")
            if ha_limits is not None:
                nre_map = {
                    int(r["household_size"]): (
                        int(r["monthly_income_limit_cents"]),
                        int(r["net_asset_limit_cents"]),
                    )
                    for r in ha_limits["prh_non_related_elderly_2026_27"]
                }
                income_limit_cents, asset_limit_cents = nre_map[size_bucket]
            else:
                income_limit_cents, asset_limit_cents = HA_PRH_NON_RELATED_ELDERLY_2026_27[size_bucket]
            elderly_asset_doubled = True
            rule_id = "ha.prh.non_related_elderly_2026_27"
            regime_applied = (
                "Housing Authority PRH Non-Related Elderly Household Limits (effective >= 2026-04-01)"
            )
        else:
            if ha_limits is not None:
                ord_map = {
                    int(r["household_size"]): (
                        int(r["monthly_income_limit_cents"]),
                        int(r["net_asset_limit_cents"]),
                    )
                    for r in ha_limits["prh_ordinary_family_2026_27"]
                }
                income_limit_cents, base_asset_limit_cents = ord_map[size_bucket]
            else:
                income_limit_cents, base_asset_limit_cents = HA_PRH_ORDINARY_2026_27[size_bucket]
            if all_elderly_60_plus:
                asset_limit_cents = base_asset_limit_cents * 2
                elderly_asset_doubled = True
                regime_applied = (
                    "Housing Authority PRH Ordinary Family Limits with Remark (2) All-Elderly 2x Asset Ceiling "
                    "(effective >= 2026-04-01)"
                )
            else:
                asset_limit_cents = base_asset_limit_cents
                elderly_asset_doubled = False
                regime_applied = (
                    "Housing Authority PRH Ordinary Family Income & Net Asset Limits (effective >= 2026-04-01)"
                )
            rule_id = "ha.prh.ordinary_2026_27"
    elif scheme in ("hos_white_form", "wsm_white_form"):
        if ha_limits is not None:
            wf_doc = ha_limits["hos_wsm_white_form_2025_26"]
            bucket_doc = wf_doc["single_person"] if effective_size == 1 else wf_doc["two_or_more_persons"]
            income_limit_cents = int(bucket_doc["monthly_income_limit_cents"])
            asset_limit_cents = int(bucket_doc["net_asset_limit_cents"])
        else:
            income_limit_cents, asset_limit_cents = (
                HA_WHITE_FORM_1P_LIMITS_CENTS
                if effective_size == 1
                else HA_WHITE_FORM_2P_PLUS_LIMITS_CENTS
            )
        elderly_asset_doubled = False
        rule_id = "ha.hos.white_form_2025_26" if scheme == "hos_white_form" else "ha.wsm.white_form_2025_26"
        regime_applied = (
            "Housing Authority HOS 2025 White Form Income & Net Asset Limits"
            if scheme == "hos_white_form"
            else "Housing Authority WSM 2025 White Form Secondary Market Income & Net Asset Limits"
        )
    else:
        income_limit_cents = None
        asset_limit_cents = None
        elderly_asset_doubled = False
        rule_id = "ha.hos.green_form" if scheme == "hos_green_form" else "ha.gsh.green_form"
        regime_applied = (
            "Housing Authority HOS Green Form Eligibility (Income & Net Asset Exempt)"
            if scheme == "hos_green_form"
            else "Housing Authority Green Form Subsidised Home Ownership Scheme (GSH) Eligibility (Income & Net Asset Exempt)"
        )

    income_gate_passed = True if is_green_form else (assessable_monthly_income_cents <= int(income_limit_cents))
    asset_gate_passed = True if is_green_form else (resolved_net_asset_cents <= int(asset_limit_cents))
    property_gate_passed = not owns_hk_domestic_property
    green_form_gate_passed = bool(has_valid_green_form_or_prh_tenancy) if is_green_form else True
    eligible = income_gate_passed and asset_gate_passed and property_gate_passed and green_form_gate_passed

    disqualifications: list[str] = []
    if not property_gate_passed:
        disqualifications.append("owns_hk_domestic_property")
    if not green_form_gate_passed:
        disqualifications.append("missing_green_form_or_prh_tenancy")
    if not income_gate_passed:
        disqualifications.append("assessable_income_exceeds_limit")
    if not asset_gate_passed:
        disqualifications.append("net_assets_exceed_limit")

    mpf_rescued = (
        not is_green_form
        and income_limit_cents is not None
        and total_gross_cents > income_limit_cents >= assessable_monthly_income_cents
    )

    out: dict[str, Any] = {
        "ok": True,
        "rule_id": rule_id,
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.HousingAuthority.Eligibility2026.statutory_mpf_deduction_monotone_and_capped",
            "HKRules.Rules.HousingAuthority.Eligibility2026.prh_and_white_form_limits_monotone_in_effective_size",
            "HKRules.Rules.HousingAuthority.Eligibility2026.remark2_all_elderly_doubles_prh_asset_ceiling",
            "HKRules.Rules.HousingAuthority.Eligibility2026.green_form_income_and_asset_exemption_invariance",
            "HKRules.Rules.HousingAuthority.Eligibility2026.domestic_property_ownership_universal_disqualifier",
        ],
        "application_date_used": d_iso,
        "regime_applied": regime_applied,
        "scheme": scheme,
        "household_size": household_size,
        "unborn_children_16w_plus": unborn_children_16w_plus,
        "effective_household_size": effective_size,
        "household_size_bucket": "10+" if size_bucket == 10 else str(size_bucket),
        "total_monthly_gross_income_cents": total_gross_cents,
        "deductible_mandatory_mpf_cents": deductible_mpf_cents,
        "assessable_monthly_income_cents": assessable_monthly_income_cents,
        "assessable_monthly_income_hkd": format_hkd(assessable_monthly_income_cents),
        "net_asset_cents": resolved_net_asset_cents,
        "net_asset_hkd": format_hkd(resolved_net_asset_cents),
        "income_limit_exempt": is_green_form,
        "asset_limit_exempt": is_green_form,
        "income_limit_cents": income_limit_cents,
        "income_limit_hkd": format_hkd(income_limit_cents) if income_limit_cents is not None else None,
        "asset_limit_cents": asset_limit_cents,
        "asset_limit_hkd": format_hkd(asset_limit_cents) if asset_limit_cents is not None else None,
        "elderly_asset_doubled": elderly_asset_doubled,
        "mpf_deduction_rescued_income_gate": mpf_rescued,
        "income_gate_passed": income_gate_passed,
        "asset_gate_passed": asset_gate_passed,
        "property_gate_passed": property_gate_passed,
        "green_form_gate_passed": green_form_gate_passed,
        "eligible": eligible,
        "disqualification_reasons": disqualifications,
    }
    if per_earner_mpf is not None:
        out["per_earner_mandatory_mpf_cents"] = per_earner_mpf
    return out


CAP117_BUDGET_2025_CUTOFF_KEY = 20250226


def stamp_pre_2025_cutoff_message(d_iso: str) -> str:
    """Fail-closed message for instruments executed before the 2025-02-26 schedule (issue #112)."""
    return (
        f"hk_stamp_duty_eval covers instruments executed on or after 2025-02-26; execution_date {d_iso} "
        "is earlier. Pre-2025-02-26 schedules (including the 22 Feb 2023 11:00 a.m. Scale 2 change, the "
        "Part 1 of Scale 1 / Scale 2 buyer-eligibility split and the pre-2023-11-17 stock duty rate) are "
        "not modelled. Use instrument_type='scale1_part2' for the historical Part 2 of Scale 1 schedule."
    )


def eval_stamp(kind: str, cents: int, date_str: str, extra: int = 0) -> dict[str, Any]:
    if kind not in ("residential", "non_residential", "scale1_part2", "stock", "lease"):
        raise ValueError(f"Unsupported instrument_type: {kind!r}")
    if cents < 0 or extra < 0:
        raise ValueError("Consideration and secondary amounts must be non-negative.")
    d_key, d_iso = parse_ymd_key(date_str)
    if kind != "scale1_part2" and d_key < CAP117_BUDGET_2025_CUTOFF_KEY:
        raise ValueError(stamp_pre_2025_cutoff_message(d_iso))
    is_post_2026 = d_key >= 20260226
    if kind == "residential":
        duty = eval_scale2_post2026(cents) if is_post_2026 else eval_scale3_post2026(cents)
        old_duty = eval_scale3_post2026(cents)
        regime = (
            "Cap. 117 First Schedule Part 1 of Scale 1 / Scale 2 (effective >= 2026-02-26)"
            if is_post_2026
            else "Cap. 117 First Schedule Scale 2 (2025-02-26 to 2026-02-25)"
        )
        band = (
            describe_scale2_post2026_band(cents)
            if is_post_2026
            else "Pre-2026-02-26 Scale 2 (capped at 4.25%)"
        )
        return {
            "ok": True,
            "rule_id": "cap117.avd.residential",
            "verification_tier": "tier3_lean4_proved",
            "effective_date_used": d_iso,
            "regime_applied": regime,
            "consideration_cents": cents,
            "duty_cents": duty,
            "duty_hkd": format_hkd(duty),
            "pre_20260226_duty_cents": old_duty,
            "band_explanation": band,
            "lean_theorems": [
                "HKRules.Rules.Cap117.StampDuty.scale2Post2026_monotone",
                "HKRules.Rules.Cap117.StampDuty.scale2Post2026_whole_dollar",
                "HKRules.Rules.Cap117.StampDuty.scale2Post2026_all_12_handoffs_no_drop",
            ],
        }
    if kind == "non_residential":
        duty = eval_scale3_post2026(cents)
        return {
            "ok": True,
            "rule_id": "cap117.avd.scale3_non_residential",
            "verification_tier": "tier3_lean4_proved",
            "effective_date_used": d_iso,
            "regime_applied": "Cap. 117 First Schedule Scale 3 (effective >= 2026-02-26)",
            "consideration_cents": cents,
            "duty_cents": duty,
            "duty_hkd": format_hkd(duty),
            "lean_theorems": [
                "HKRules.Rules.Cap117.StampDuty.scale3Post2026_monotone",
                "HKRules.Rules.Cap117.StampDuty.scale2_ge_scale3_post2026",
            ],
        }
    if kind == "scale1_part2":
        duty = eval_scale1_part2(cents)
        s3_duty = eval_scale3_post2026(cents)
        band = describe_scale1_part2_band(cents)
        res: dict[str, Any] = {
            "ok": True,
            "rule_id": "cap117.avd.scale1_part2",
            "verification_tier": "tier3_lean4_proved",
            "effective_date_used": d_iso,
            "regime_applied": (
                "Historical Cap. 117 First Schedule Head 1(1)/(1A) Part 2 of Scale 1 "
                "(1.5% to 8.5%; 2013-02-23 to 2016-11-04 residential / "
                "2013-02-23 to 2020-11-25 non-residential; repealed 2020-11-26)"
            ),
            "consideration_cents": cents,
            "duty_cents": duty,
            "duty_hkd": format_hkd(duty),
            "scale3_duty_cents": s3_duty,
            "band_explanation": band,
            "lean_theorems": [
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_whole_dollar",
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_govhk_schedule_benchmarks",
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_legco_rounding_1hkd_anomaly",
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone",
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_monotone_hk10",
                "HKRules.Rules.Cap117.StampDuty.scale1Part2_ge_scale3_above_6600hkd",
            ],
        }
        if d_key >= 20201126 or d_key < 20130223:
            res["stale_weight_warning"] = (
                f"Part 2 of Scale 1 (Cap. 117 First Schedule Head 1(1)/(1A)) was repealed on 2020-11-26 "
                f"(residential replaced 2016-11-05 and aligned to Scale 2 since 2024-02-28; historical in-force "
                f"window: 2013-02-23 to 2016-11-04 residential / 2013-02-23 to 2020-11-25 non-residential); "
                f"execution_date {d_iso} is outside its in-force period."
            )
        return res
    if kind == "stock":
        base = cents if cents >= extra else extra
        per_side = 0 if base == 0 else ceil_div_dollar_cents(base, 100_000)
        inst = 500
        tot = per_side + per_side + inst
        return {
            "ok": True,
            "rule_id": "cap117.head2.stock_transfer",
            "verification_tier": "tier3_lean4_proved",
            "effective_date_used": d_iso,
            "regime_applied": "Cap. 117 First Schedule Head 2 (0.1% bought + 0.1% sold rounded up to HK$1 + HK$5 transfer)",
            "tax_base_cents": base,
            "buyer_note_cents": per_side,
            "seller_note_cents": per_side,
            "instrument_cents": inst,
            "duty_cents": tot,
            "duty_hkd": format_hkd(tot),
            "lean_theorems": [
                "HKRules.Rules.Cap117.StampDuty.stock_duty_two_notes_on_higher_of_price_and_value_plus_hk5",
                "HKRules.Rules.Cap117.StampDuty.stock_note_0_1pct_of_base_rounded_up_to_hk1000",
                "HKRules.Rules.Cap117.StampDuty.stock_per_note_rounding_dominates_combined_0_2pct",
                "HKRules.Rules.Cap117.StampDuty.stock_duty_monotone_in_consideration_and_value",
                "HKRules.Rules.Cap117.StampDuty.stock_lease_duty_date_invariant_from_2025_02_26",
            ],
        }
    den_map = {0: 40_000, 1: 40_000, 2: 20_000}
    den = den_map.get(extra, 10_000)
    duty = 0 if cents == 0 else ceil_div_dollar_cents(cents, den)
    return {
        "ok": True,
        "rule_id": "cap117.head1.lease",
        "verification_tier": "tier3_lean4_proved",
        "effective_date_used": d_iso,
        "regime_applied": "Cap. 117 First Schedule Head 1(2) Lease Duty (0.25% / 0.5% / 1.0% rounded up to HK$1)",
        "rent_basis_cents": cents,
        "duty_cents": duty,
        "duty_hkd": format_hkd(duty),
        "lean_theorems": [
            "HKRules.Rules.Cap117.StampDuty.lease_duty_is_band_rate_rounded_up_to_hk1",
            "HKRules.Rules.Cap117.StampDuty.lease_band_codes_route_to_statutory_rates",
            "HKRules.Rules.Cap117.StampDuty.lease_duty_monotone_in_rent_key_money_and_counterparts",
            "HKRules.Rules.Cap117.StampDuty.lease_12_month_step_up_strict_iff_rent_over_hk200",
            "HKRules.Rules.Cap117.StampDuty.lease_36_month_step_up_strict_iff_rent_over_hk100",
            "HKRules.Rules.Cap117.StampDuty.stock_lease_duty_date_invariant_from_2025_02_26",
        ],
    }



LEAVE_SMW_EXEMPTIONS: tuple[str, ...] = (
    "none",
    "live_in_domestic_worker",
    "specified_student_intern",
)


def _cap57_statutory_holiday_count(year: int) -> int:
    if year < 2022:
        return 12
    if year <= 2023:
        return 13
    if year <= 2025:
        return 14
    if year <= 2027:
        return 15
    if year <= 2029:
        return 16
    return 17


def _cap57_annual_leave_days(completed_years: int) -> int:
    if completed_years < 1:
        return 0
    if completed_years <= 2:
        return 7
    if completed_years >= 9:
        return 14
    return 5 + completed_years


def eval_leave_smw(
    *,
    evaluation_date: str,
    duty_hours_tenths: int,
    wages_payable_for_period_cents: int,
    completed_years_of_service: int = 0,
    meal_break_hours_tenths: int = 0,
    meal_break_on_duty_or_contractual: bool = False,
    is_monthly_wage_period: bool = True,
    wage_period_days: int | None = None,
    exemption_type: str = "none",
) -> dict[str, Any]:
    if exemption_type not in LEAVE_SMW_EXEMPTIONS:
        raise ValueError(f"Unsupported exemption_type: {exemption_type!r}")
    if (
        completed_years_of_service < 0
        or duty_hours_tenths < 0
        or meal_break_hours_tenths < 0
        or wages_payable_for_period_cents < 0
    ):
        raise ValueError("Service years, hours_tenths, and wages must be non-negative.")
    if wage_period_days is not None and (
        isinstance(wage_period_days, bool)
        or not isinstance(wage_period_days, int)
        or not (1 <= wage_period_days <= 31)
    ):
        raise ValueError("wage_period_days must be an integer between 1 and 31.")
    if not is_monthly_wage_period and wage_period_days is None:
        raise ValueError(
            "wage_period_days (1-31) is required when is_monthly_wage_period is False "
            "(Cap. 57 s.49A(3A) pro-rata recording cap)"
        )

    d_key, d_iso = parse_ymd_key(evaluation_date)
    if d_key < 20230501:
        raise ValueError("Pinned Cap. 608 SMW schedule requires evaluation_date >= 2023-05-01.")
    as_of = dt.date.fromisoformat(d_iso)
    year = as_of.year

    if d_key < 20250501:
        smw_rate_cents = 4_000
        rec_cap_cents = 1_630_000
    elif d_key < 20260501:
        smw_rate_cents = 4_210
        rec_cap_cents = 1_720_000
    else:
        smw_rate_cents = 4_310
        rec_cap_cents = 1_760_000

    days_in_month = calendar.monthrange(as_of.year, as_of.month)[1]
    if is_monthly_wage_period:
        pro_rata_cap_cents = rec_cap_cents
    else:
        assert wage_period_days is not None
        pro_rata_cap_cents = (rec_cap_cents * wage_period_days) // days_in_month

    holiday_count = _cap57_statutory_holiday_count(year)
    annual_leave_days = _cap57_annual_leave_days(completed_years_of_service)
    countable_hours_tenths = duty_hours_tenths + (
        meal_break_hours_tenths if meal_break_on_duty_or_contractual else 0
    )

    if exemption_type != "none":
        smw_floor_cents = 0
        top_up_cents = 0
        is_compliant = True
        must_record = False
    else:
        smw_floor_cents = (countable_hours_tenths * smw_rate_cents + 5) // 10
        top_up_cents = max(0, smw_floor_cents - wages_payable_for_period_cents)
        is_compliant = wages_payable_for_period_cents >= smw_floor_cents
        if is_monthly_wage_period:
            must_record = wages_payable_for_period_cents < rec_cap_cents
        else:
            assert wage_period_days is not None
            must_record = (
                wages_payable_for_period_cents * days_in_month < rec_cap_cents * wage_period_days
            )

    return {
        "ok": True,
        "rule_id": "cap57_cap608.holidays_leave_smw",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap57.LeaveAndSmw.statutory_holidays_monotone_and_reaches_17_by_2030",
            "HKRules.Rules.Cap57.LeaveAndSmw.annual_leave_monotone_and_bounded_7_to_14",
            "HKRules.Rules.Cap57.LeaveAndSmw.smw_top_up_restores_exact_floor",
            "HKRules.Rules.Cap57.LeaveAndSmw.s49a_non_monthly_cross_multiplication_sound",
            "HKRules.Rules.Cap57.LeaveAndSmw.smw_exempt_categories_zero_floor_and_no_recording",
        ],
        "evaluation_date_used": d_iso,
        "regime_applied": (
            f"Cap. 57 s.39 ({holiday_count} statutory holidays in {year}), s.41AA Annual Leave & "
            f"Cap. 608 SMW ({format_hkd(smw_rate_cents)}/hr; s.49A {format_hkd(rec_cap_cents)}/mo recording cap)"
        ),
        "exemption_type": exemption_type,
        "statutory_holiday_count": holiday_count,
        "annual_leave_days": annual_leave_days,
        "smw_hourly_rate_cents": smw_rate_cents,
        "smw_hourly_rate_hkd": format_hkd(smw_rate_cents),
        "countable_hours_tenths": countable_hours_tenths,
        "smw_minimum_wage_floor_cents": smw_floor_cents,
        "smw_minimum_wage_floor_hkd": format_hkd(smw_floor_cents),
        "wages_payable_for_period_cents": wages_payable_for_period_cents,
        "smw_top_up_required_cents": top_up_cents,
        "is_smw_compliant": is_compliant,
        "is_monthly_wage_period": is_monthly_wage_period,
        "wage_period_days": wage_period_days,
        "hours_recording_monthly_cap_cents": rec_cap_cents,
        "recording_cap_effective_cents": pro_rata_cap_cents,
        "employer_must_record_hours": must_record,
    }


def _validate_468_week_dates(parsed_keys: list[tuple[int, str]]) -> None:
    """Issue #107: week_end_date values must be Saturdays in strictly consecutive +7-day order."""
    prev: dt.date | None = None
    for idx, (_, iso) in enumerate(parsed_keys):
        d = dt.date.fromisoformat(iso)
        if d.weekday() != 5:
            raise ValueError(f"weekly_records[{idx}].week_end_date {iso} must be a Saturday (week ending Saturday).")
        if prev is not None and (d - prev).days != 7:
            raise ValueError(
                f"weekly_records[{idx}].week_end_date {iso} must be exactly 7 days after "
                f"weekly_records[{idx - 1}].week_end_date {prev.isoformat()} (no gaps, duplicates or reordering)."
            )
        prev = d


def eval_emp468(
    weekly_records: list[dict[str, Any]],
    prior_weeks: int = 0,
    prior_week_hours_tenths: list[int] | None = None,
) -> dict[str, Any]:
    if prior_weeks < 0:
        raise ValueError("prior_employment_weeks must be non-negative.")
    prior_hours = list(prior_week_hours_tenths or [])
    if len(prior_hours) > 3:
        raise ValueError("prior_week_hours_tenths accepts at most 3 weeks (the 3 Saturdays before weekly_records[0]).")
    if len(prior_hours) > prior_weeks:
        raise ValueError("prior_week_hours_tenths cannot cover more weeks than prior_employment_weeks.")
    if any(h < 0 for h in prior_hours):
        raise ValueError("prior_week_hours_tenths values must be non-negative.")
    parsed: list[tuple[int, int]] = []
    parsed_keys: list[tuple[int, str]] = []
    for rec in weekly_records:
        k, iso = parse_ymd_key(str(rec["week_end_date"]))
        tenths = int(rec["hours_tenths"])
        if tenths < 0:
            raise ValueError("hours_tenths must be non-negative.")
        parsed.append((k, tenths))
        parsed_keys.append((k, iso))
    _validate_468_week_dates(parsed_keys)

    # verdicts: pessimistic (an undetermined week counts as not qualifying), matching the Lean model.
    verdicts: list[bool] = []
    undetermined: list[int] = []
    n_prior = len(prior_hours)
    for idx, (d_key, tenths) in enumerate(parsed):
        if d_key < 20260118:
            verdicts.append(tenths >= 180)
        elif tenths >= 170:
            verdicts.append(True)
        elif prior_weeks + idx < 3:
            # First Schedule Note 1: no 4-week window inside the first 3 weeks of employment.
            verdicts.append(False)
        elif idx >= 3:
            w_sum = parsed[idx - 3][1] + parsed[idx - 2][1] + parsed[idx - 1][1] + tenths
            verdicts.append(w_sum >= 680)
        else:
            need = 3 - idx
            if need <= n_prior:
                w_sum = sum(prior_hours[n_prior - need :]) + sum(t for _, t in parsed[:idx]) + tenths
                verdicts.append(w_sum >= 680)
            else:
                # Employed long enough for the 68-hour test, but the preceding weeks' hours are unknown.
                verdicts.append(False)
                undetermined.append(idx)

    cur = best = 0
    for ok in verdicts:
        if ok:
            cur += 1
            if cur > best:
                best = cur
        else:
            cur = 0

    leg_cur = leg_best = 0
    for _, tenths in parsed:
        if tenths >= 180:
            leg_cur += 1
            if leg_cur > leg_best:
                leg_best = leg_cur
        else:
            leg_cur = 0

    optimistic = [True if i in undetermined else v for i, v in enumerate(verdicts)]
    opt_cur = opt_best = 0
    for ok in optimistic:
        opt_cur = opt_cur + 1 if ok else 0
        opt_best = max(opt_best, opt_cur)
    status = "undetermined" if (best >= 4) != (opt_best >= 4) else "determined"

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap57.continuous_contract.468",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": "Cap. 57 First Schedule ('468' Rule effective 2026-01-18; '418' prior)",
        "weeks_evaluated": len(parsed),
        "prior_employment_weeks": prior_weeks,
        "week_verdicts": verdicts,
        "longest_consecutive_streak": best,
        "current_consecutive_streak": cur,
        "is_continuous_contract": best >= 4,
        "legacy_418_would_qualify": leg_best >= 4,
        "prior_week_hours_tenths": prior_hours,
        "undetermined_week_indices": undetermined,
        "evaluation_status": status,
        "lean_theorems": [
            "HKRules.Rules.Cap57.Continuous468.legacy18h_implies_post2026_17h",
            "HKRules.Rules.Cap57.Continuous468.note1_first_three_weeks_exclusion_trap",
            "HKRules.Rules.Cap57.Continuous468.rule468_rescues_week4_dip",
            "HKRules.Rules.Cap57.Continuous468.straddle_cutoff_jan_18_2026",
            "HKRules.Rules.Cap57.Continuous468.prior_week_hours_resolve_first_week_68h_window",
        ],
    }
    if status == "undetermined":
        res["undetermined_warning"] = (
            "The 68-hour four-week test for weekly_records "
            f"{undetermined} needs the hours of the immediately preceding week(s), which fall before "
            "weekly_records[0]. prior_employment_weeks shows the employee was already employed then, so the "
            "result depends on those hours: pass prior_week_hours_tenths (up to the 3 Saturdays before "
            "weekly_records[0], oldest first) to resolve it. is_continuous_contract is reported treating those "
            "weeks as not qualifying."
        )
    return res


SP_LSP_TRANSITION_DATE_KEY = 20250501
SP_LSP_MONTHLY_WAGE_CAP_CENTS = 2_250_000
SP_LSP_MAX_TOTAL_CENTS = 39_000_000
SP_LSP_DAYS_PER_YEAR = 365
SP_LSP_LEAP_DAYS_PER_YEAR = 366


def _anniversary_date(start: dt.date, years_to_add: int) -> dt.date:
    target_year = start.year + years_to_add
    is_leap = target_year % 4 == 0 and (target_year % 100 != 0 or target_year % 400 == 0)
    if start.month == 2 and start.day == 29 and not is_leap:
        return dt.date(target_year, 2, 28)
    return dt.date(target_year, start.month, start.day)


def _split_service_years_days(start: dt.date, end_exclusive: dt.date) -> tuple[int, int, int]:
    """Split [start, end_exclusive) into (complete_years, remaining_days, incomplete_year_denom)."""
    if end_exclusive <= start:
        return (0, 0, SP_LSP_DAYS_PER_YEAR)
    years = end_exclusive.year - start.year
    anniv = _anniversary_date(start, years)
    if anniv > end_exclusive:
        years -= 1
        anniv = _anniversary_date(start, years)
    rem_days = (end_exclusive - anniv).days
    next_anniv = _anniversary_date(start, years + 1)
    denom = (next_anniv - anniv).days
    if denom not in (SP_LSP_DAYS_PER_YEAR, SP_LSP_LEAP_DAYS_PER_YEAR):
        denom = SP_LSP_DAYS_PER_YEAR
    return (years, rem_days, denom)


def _incomplete_year_denom(end_exclusive: dt.date, days: int) -> int:
    """Length (365 or 366) of the incomplete service year whose last `days` days end at `end_exclusive`.

    Same rule as `_split_service_years_days`: counting back `days` gives the start of that service year.
    """
    if days == 0:
        return SP_LSP_DAYS_PER_YEAR
    year_start = end_exclusive - dt.timedelta(days=days)
    denom = (_anniversary_date(year_start, 1) - year_start).days
    return denom if denom in (SP_LSP_DAYS_PER_YEAR, SP_LSP_LEAP_DAYS_PER_YEAR) else SP_LSP_DAYS_PER_YEAR


def _explicit_qualifying_service_met(
    *,
    term_key: int,
    pre_y: int,
    pre_d: int,
    pre_denom: int,
    post_y: int,
    post_d: int,
    post_denom: int,
    req_years: int,
) -> bool:
    if pre_y >= 0 and post_y >= 0 and pre_y + post_y >= req_years:
        return True
    if (
        term_key >= SP_LSP_TRANSITION_DATE_KEY
        and pre_y >= 0
        and post_y >= 0
        and (pre_y > 0 or pre_d > 0)
        and (post_y > 0 or post_d > 0)
        and 0 <= pre_d <= SP_LSP_DAYS_PER_YEAR
        and 0 <= post_d <= SP_LSP_DAYS_PER_YEAR
    ):
        transition_dt = dt.date(2025, 5, 1)
        pre_anchor = transition_dt - dt.timedelta(days=pre_d)
        pre_start = dt.date(pre_anchor.year - pre_y, pre_anchor.month, pre_anchor.day)
        post_end_excl = _anniversary_date(transition_dt, post_y) + dt.timedelta(days=post_d)
        total_y, _, _ = _split_service_years_days(pre_start, post_end_excl)
        return total_y >= req_years
    return (
        (pre_y * pre_denom + pre_d) * post_denom + (post_y * post_denom + post_d) * pre_denom
    ) >= (req_years * pre_denom * post_denom)


def _tranche_sp_lsp_cents(
    monthly_wage_cents: int,
    years: int,
    days: int,
    denom: int = SP_LSP_DAYS_PER_YEAR,
) -> int:
    capped_wage = (
        monthly_wage_cents
        if monthly_wage_cents <= SP_LSP_MONTHLY_WAGE_CAP_CENTS
        else SP_LSP_MONTHLY_WAGE_CAP_CENTS
    )
    return (capped_wage * 2 * (years * denom + days) * 2 + 3 * denom) // (6 * denom)


def eval_severance_lsp(
    *,
    termination_date: str,
    termination_monthly_wage_cents: int,
    pre_transition_monthly_wage_cents: int | None = None,
    pre_transition_years: int | None = None,
    pre_transition_days: int | None = None,
    post_transition_years: int | None = None,
    post_transition_days: int | None = None,
    employer_mandatory_mpf_cents: int = 0,
    employer_voluntary_mpf_or_gratuity_cents: int = 0,
    commencement_date: str | None = None,
    payment_type: str = "sp",
    scheme_contributions_payable: bool | None = None,
) -> dict[str, Any]:
    """`scheme_contributions_payable` is s.31ZEA(2)(c), at any time in the employment. None is taken as True, with a note.

    False gives one calculation, one set of input checks and one receipt format, whatever the dates.
    """
    if payment_type not in ("sp", "lsp"):
        raise ValueError(f"Unsupported payment_type: {payment_type!r}")
    term_key, term_iso = parse_ymd_key(termination_date)
    term_dt = dt.date.fromisoformat(term_iso)
    term_end_excl = term_dt + dt.timedelta(days=1)

    comm_key: int | None = None
    comm_iso: str | None = None
    comm_dt: dt.date | None = None
    if commencement_date is not None:
        comm_key, comm_iso = parse_ymd_key(commencement_date)
        comm_dt = dt.date.fromisoformat(comm_iso)
        if comm_key > term_key:
            raise ValueError("commencement_date cannot be after termination_date.")

    if (
        termination_monthly_wage_cents < 0
        or employer_mandatory_mpf_cents < 0
        or employer_voluntary_mpf_or_gratuity_cents < 0
    ):
        raise ValueError("Wage and MPF/gratuity amounts must be non-negative.")
    if pre_transition_monthly_wage_cents is not None and pre_transition_monthly_wage_cents < 0:
        raise ValueError("pre_transition_monthly_wage_cents must be non-negative.")

    req_years = 2 if payment_type == "sp" else 5
    service_from_dates = (
        comm_dt is not None
        and pre_transition_years is None
        and pre_transition_days is None
        and post_transition_years is None
        and post_transition_days is None
    )
    if service_from_dates and comm_dt is not None:
        transition_dt = dt.date(2025, 5, 1)
        if term_key < SP_LSP_TRANSITION_DATE_KEY:
            pre_y, pre_d, pre_denom = _split_service_years_days(comm_dt, term_end_excl)
            post_y, post_d, post_denom = 0, 0, SP_LSP_DAYS_PER_YEAR
        elif comm_key is not None and comm_key >= SP_LSP_TRANSITION_DATE_KEY:
            pre_y, pre_d, pre_denom = 0, 0, SP_LSP_DAYS_PER_YEAR
            post_y, post_d, post_denom = _split_service_years_days(comm_dt, term_end_excl)
        else:
            pre_y, pre_d, pre_denom = _split_service_years_days(comm_dt, transition_dt)
            post_y, post_d, post_denom = _split_service_years_days(transition_dt, term_end_excl)
        total_y, _, _ = _split_service_years_days(comm_dt, term_end_excl)
        qualifying_service_met = total_y >= req_years
    else:
        pre_y = 0 if pre_transition_years is None else pre_transition_years
        pre_d = 0 if pre_transition_days is None else pre_transition_days
        post_y = 0 if post_transition_years is None else post_transition_years
        post_d = 0 if post_transition_days is None else post_transition_days
        pre_denom = _incomplete_year_denom(
            dt.date(2025, 5, 1) if term_key >= SP_LSP_TRANSITION_DATE_KEY else term_end_excl, pre_d
        )
        if post_d == 0:
            post_denom = SP_LSP_DAYS_PER_YEAR
        elif pre_y > 0 or pre_d > 0:
            post_anniv = _anniversary_date(dt.date(2025, 5, 1), post_y)
            post_next_anniv = _anniversary_date(dt.date(2025, 5, 1), post_y + 1)
            post_denom = (post_next_anniv - post_anniv).days
            if post_denom not in (SP_LSP_DAYS_PER_YEAR, SP_LSP_LEAP_DAYS_PER_YEAR):
                post_denom = SP_LSP_DAYS_PER_YEAR
        else:
            post_denom = _incomplete_year_denom(term_end_excl, post_d)
        qualifying_service_met = _explicit_qualifying_service_met(
            term_key=term_key,
            pre_y=pre_y,
            pre_d=pre_d,
            pre_denom=pre_denom,
            post_y=post_y,
            post_d=post_d,
            post_denom=post_denom,
            req_years=req_years,
        )

    if pre_y < 0 or post_y < 0:
        raise ValueError("Service years must be non-negative.")
    if not (0 <= pre_d <= SP_LSP_DAYS_PER_YEAR) or not (0 <= post_d <= SP_LSP_DAYS_PER_YEAR):
        raise ValueError("Incomplete-year pro-rata days must be in 0..365.")
    if term_key < SP_LSP_TRANSITION_DATE_KEY and (post_y > 0 or post_d > 0):
        raise ValueError("post_transition service must be 0 when termination_date < 2025-05-01.")
    if comm_key is not None and comm_key >= SP_LSP_TRANSITION_DATE_KEY and (pre_y > 0 or pre_d > 0):
        raise ValueError("pre_transition service must be 0 when commencement_date >= 2025-05-01.")

    # Schedule 11 splits the calculation only if the service straddles the transition date (s.31ZEA(2)(a) and (b)).
    straddles = term_key >= SP_LSP_TRANSITION_DATE_KEY and (pre_y > 0 or pre_d > 0)
    one_formula = scheme_contributions_payable is False
    service_y = service_d = 0
    if one_formula:
        if pre_transition_monthly_wage_cents not in (None, termination_monthly_wage_cents):
            raise ValueError(
                "Omit pre_transition_monthly_wage_cents when scheme_contributions_payable is false: "
                "the last wages apply to the whole service (Cap. 57 ss.31G and 31V)."
            )
        if employer_mandatory_mpf_cents > 0:
            raise ValueError(
                "employer_mandatory_mpf_cents must be 0 when scheme_contributions_payable is false. If mandatory contributions "
                "were payable for part of the employment, for example until the employee turned 65, set it to true."
            )
        if term_key < SP_LSP_TRANSITION_DATE_KEY:
            service_y, service_d, service_denom = pre_y, pre_d, pre_denom
        elif not straddles:
            service_y, service_d, service_denom = post_y, post_d, post_denom
        elif service_from_dates and comm_dt is not None:
            service_y, service_d, service_denom = _split_service_years_days(comm_dt, term_end_excl)
        else:
            transition_dt = dt.date(2025, 5, 1)
            service_start = _anniversary_date(transition_dt - dt.timedelta(days=pre_d), -pre_y)
            service_end_excl = _anniversary_date(transition_dt, post_y) + dt.timedelta(days=post_d)
            service_y, service_d, service_denom = _split_service_years_days(service_start, service_end_excl)
        # One payment, not a tranche. Only gratuities and voluntary benefits can reduce it below.
        raw_pre_cents = 0
        raw_post_cents = _tranche_sp_lsp_cents(termination_monthly_wage_cents, service_y, service_d, service_denom)
        regime = (
            "Cap. 57 SP/LSP for an employee who never had MPF or ORSO contributions "
            "(ss.31G and 31V; last wages for the whole service; monthly-rated 2/3 formula)"
        )
    elif term_key < SP_LSP_TRANSITION_DATE_KEY:
        if (
            pre_transition_monthly_wage_cents is not None
            and pre_transition_monthly_wage_cents != termination_monthly_wage_cents
        ):
            raise ValueError(
                "pre_transition_monthly_wage_cents cannot differ from termination_monthly_wage_cents "
                "when termination_date < 2025-05-01."
            )
        raw_pre_cents = _tranche_sp_lsp_cents(termination_monthly_wage_cents, pre_y, pre_d, pre_denom)
        raw_post_cents = 0
        regime = (
            "Cap. 57 SP/LSP Pre-1 May 2025 Full MPF-Offset Regime "
            "(termination < 2025-05-01; monthly-rated 2/3 formula)"
        )
    elif pre_y == 0 and pre_d == 0:
        raw_pre_cents = 0
        raw_post_cents = _tranche_sp_lsp_cents(termination_monthly_wage_cents, post_y, post_d, post_denom)
        regime = (
            "Cap. 57 SP/LSP Post-1 May 2025 MPF-Offset Abolition "
            "(post-transition tranche only; 0 ERMC offset; monthly-rated 2/3 formula)"
        )
    else:
        if pre_transition_monthly_wage_cents is None:
            raise ValueError(
                "pre_transition_monthly_wage_cents is required for pre-2025-05-01 service "
                "when termination_date >= 2025-05-01. If the employer had no MPF or occupational retirement scheme "
                "contributions to make at any time in this employment, set scheme_contributions_payable to false instead."
            )
        raw_pre_cents = _tranche_sp_lsp_cents(pre_transition_monthly_wage_cents, pre_y, pre_d, pre_denom)
        raw_post_cents = _tranche_sp_lsp_cents(termination_monthly_wage_cents, post_y, post_d, post_denom)
        regime = (
            "Cap. 57 SP/LSP Post-1 May 2025 MPF-Offset Abolition "
            "(two-tranche straddle; HK$390,000 excess deducted from post-transition; monthly-rated 2/3 formula)"
        )

    cap_390k_applied = (raw_pre_cents + raw_post_cents) > SP_LSP_MAX_TOTAL_CENTS
    pre_capped_cents = min(raw_pre_cents, SP_LSP_MAX_TOTAL_CENTS)
    post_capped_cents = min(raw_post_cents, SP_LSP_MAX_TOTAL_CENTS - pre_capped_cents)
    total_sp_lsp_cents = pre_capped_cents + post_capped_cents

    ermc_offset_cents = min(pre_capped_cents, employer_mandatory_mpf_cents)
    ervc_offset_cents = min(
        total_sp_lsp_cents - ermc_offset_cents,
        employer_voluntary_mpf_or_gratuity_cents,
    )
    total_offset_cents = ermc_offset_cents + ervc_offset_cents
    net_employer_cash_payable_cents = total_sp_lsp_cents - total_offset_cents
    ermc_retained_by_employee_cents = employer_mandatory_mpf_cents - ermc_offset_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap57.sp_lsp.mpf_offset_abolition",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap57.SeveranceLsp.sp_lsp_total_never_exceeds_390k_ceiling",
            "HKRules.Rules.Cap57.SeveranceLsp.cap_390k_excess_reduces_post_tranche_first",
            "HKRules.Rules.Cap57.SeveranceLsp.ermc_offset_strictly_isolated_to_pre_transition",
            "HKRules.Rules.Cap57.SeveranceLsp.sp_lsp_cash_and_mpf_conservation",
            "HKRules.Rules.Cap57.SeveranceLsp.tranche_wage_clamped_at_22500_hkd",
        ],
        "regime_applied": regime,
        "payment_type": payment_type,
        "termination_date": term_iso,
        "pre_transition_years": pre_y,
        "pre_transition_days": pre_d,
        "post_transition_years": post_y,
        "post_transition_days": post_d,
        "raw_pre_transition_cents": raw_pre_cents,
        "raw_post_transition_cents": raw_post_cents,
        "pre_transition_cents": pre_capped_cents,
        "post_transition_cents": post_capped_cents,
        "total_sp_lsp_cents": total_sp_lsp_cents,
        "total_sp_lsp_hkd": format_hkd(total_sp_lsp_cents),
        "cap_390k_applied": cap_390k_applied,
        "qualifying_service_met": qualifying_service_met,
        "ermc_offset_cents": ermc_offset_cents,
        "ervc_offset_cents": ervc_offset_cents,
        "total_offset_cents": total_offset_cents,
        "net_employer_cash_payable_cents": net_employer_cash_payable_cents,
        "net_employer_cash_payable_hkd": format_hkd(net_employer_cash_payable_cents),
        "ermc_retained_by_employee_cents": ermc_retained_by_employee_cents,
    }
    if comm_iso is not None:
        res["commencement_date"] = comm_iso
    if not qualifying_service_met:
        if payment_type == "sp":
            res["qualifying_service_note"] = (
                "Cap. 57 s.31B requires at least 24 months (2 years) of continuous-contract service "
                "to qualify for Severance Payment; statutory formula amounts above are shown for reference."
            )
        else:
            res["qualifying_service_note"] = (
                "Cap. 57 s.31R requires at least 5 years of continuous-contract service "
                "to qualify for Long Service Payment; statutory formula amounts above are shown for reference."
            )

    if post_capped_cents > 0 and employer_mandatory_mpf_cents > ermc_offset_cents:
        wrongly_offset_cents = min(post_capped_cents, employer_mandatory_mpf_cents - ermc_offset_cents)
        w_dollars, w_rem = divmod(wrongly_offset_cents, 100)
        w_hkd = f"HK${w_dollars:,}" if w_rem == 0 else f"HK${w_dollars:,}.{w_rem:02d}"
        res["stale_weight_warning"] = (
            f"1 May 2025 MPF-offset abolition prohibits offsetting post-transition SP/LSP with ERMC: "
            f"{w_hkd} of employer mandatory MPF contributions would have been wrongly offset "
            "under pre-2025-05-01 rules and must instead be retained in the employee's MPF account."
        )
    if one_formula:
        for key in (
            "pre_transition_years", "pre_transition_days", "post_transition_years", "post_transition_days",
            "raw_pre_transition_cents", "raw_post_transition_cents", "pre_transition_cents", "post_transition_cents",
        ):
            del res[key]
        res |= {
            "service_years": service_y,
            "service_days": service_d,
            "verification_tier": "tier2_boundary_swept",
            "lean_theorems": [],
            "verification_scope_note": (
                "The Lean model covers the two-part calculation in Schedule 11, not this single one."
            ),
            "scheme_contributions_note": (
                "Assumes that no MPF or occupational retirement scheme contributions were payable at any time in this "
                "employment. For someone who turned 65 during it, set scheme_contributions_payable to true: the Labour "
                "Department makes an exception for age only if the employee was already 65 when it began, or still under 18 "
                "when it ended. Cap. 57 s.31ZEA itself does not say at what time contributions must be payable."
            ),
        }
    elif straddles and scheme_contributions_payable is None:
        res["scheme_contributions_note"] = (
            "Assumes that the employer had to contribute to an MPF or occupational retirement scheme for this employee "
            "(Cap. 57 s.31ZEA). If that was never so in this employment, for example for a domestic helper, set "
            "scheme_contributions_payable to false: the last wages then apply to the whole service."
        )
    return res


IRD_SALARIES_FACT_FILE = "facts/ird_salaries_deductions_2026.json"


def tax_reduction_max_per_case_cents(year_of_assessment: str, *, schedule: dict[str, Any] | None = None) -> int:
    """Read the per-case cap for the 100% reduction. Only a supported year can default to zero."""
    if schedule is None:
        schedule = load_fact_json(IRD_SALARIES_FACT_FILE)
    years = schedule["allowances_by_year_of_assessment"]
    if year_of_assessment not in years:
        raise ValueError(
            f"Unsupported year_of_assessment: {year_of_assessment!r} (expected one of {tuple(years)})."
        )
    entry = schedule["one_off_tax_reduction_by_year_of_assessment"].get(year_of_assessment)
    return int(entry["maximum_per_case_cents"]) if entry is not None else 0


def eval_tax(
    kind: str,
    gross: int,
    mpf: int = 0,
    ded: int = 0,
    allow: int = 0,
    two_tier: bool = True,
    qdap: int = 0,
    tvc: int = 0,
    vhis: list[int] | None = None,
    self_education: int = 0,
    domestic_rent: int = 0,
    domestic_rent_newborn: bool = False,
    domestic_rent_cotenants: int = 1,
    year_of_assessment: str = "2026/27",
    domestic_rent_tenancy_months: int = 12,
) -> dict[str, Any]:
    if vhis is None:
        vhis = []
    reduction_max = tax_reduction_max_per_case_cents(year_of_assessment)
    if kind not in ("salaries", "profits"):
        raise ValueError(f"Unsupported tax_type: {kind!r}")
    if gross < 0 or mpf < 0 or ded < 0 or allow < 0 or qdap < 0 or tvc < 0 or self_education < 0 or domestic_rent < 0:
        raise ValueError("Tax income, deductions, MPF, and allowances must be non-negative.")
    if len(vhis) > 32:
        raise ValueError("vhis_per_person_cents list length cannot exceed 32.")
    if any(v < 0 for v in vhis):
        raise ValueError("VHIS premiums must be non-negative.")
    if (
        isinstance(domestic_rent_cotenants, bool)
        or not isinstance(domestic_rent_cotenants, int)
        or not (1 <= domestic_rent_cotenants <= 16)
    ):
        raise ValueError("domestic_rent_cotenants must be an integer between 1 and 16.")
    if (
        isinstance(domestic_rent_tenancy_months, bool)
        or not isinstance(domestic_rent_tenancy_months, int)
        or not (1 <= domestic_rent_tenancy_months <= 12)
    ):
        raise ValueError("domestic_rent_tenancy_months must be an integer between 1 and 12.")
    if kind == "salaries":
        mpf_ded = mpf if mpf <= 1_800_000 else 1_800_000
        capped_qdap_tvc = min(qdap + tvc, 6_000_000)
        capped_vhis = sum(min(v, 800_000) for v in vhis)
        capped_self_edu = min(self_education, 10_000_000)
        base_rent_cap = 12_000_000 if domestic_rent_newborn else 10_000_000
        rent_cap = (base_rent_cap * domestic_rent_tenancy_months) // (12 * domestic_rent_cotenants)
        capped_rent = min(domestic_rent, rent_cap)
        net_inc = max(0, gross - (mpf_ded + ded + capped_qdap_tvc + capped_vhis + capped_self_edu + capped_rent))
        nci = max(0, net_inc - allow)
        if nci <= 5_000_000:
            prog = (nci * 2) // 100
        elif nci <= 10_000_000:
            prog = 100_000 + ((nci - 5_000_000) * 6) // 100
        elif nci <= 15_000_000:
            prog = 400_000 + ((nci - 10_000_000) * 10) // 100
        elif nci <= 20_000_000:
            prog = 900_000 + ((nci - 15_000_000) * 14) // 100
        else:
            prog = 1_600_000 + ((nci - 20_000_000) * 17) // 100

        if net_inc <= 500_000_000:
            std = (net_inc * 15) // 100
        else:
            std = 75_000_000 + ((net_inc - 500_000_000) * 16) // 100

        assessed = prog if prog <= std else std
        reduction = min(assessed, reduction_max)
        payable = assessed - reduction

        res: dict[str, Any] = {
            "ok": True,
            "rule_id": "ird.salaries_tax.2026_27",
            "verification_tier": "tier3_lean4_proved",
            "regime_applied": "IRD 2025/26 & 2026/27 Salaries Tax (lower of 2%-17% progressive vs 15%/16% standard)",
            "year_of_assessment": year_of_assessment,
            "tax_before_reduction_cents": assessed,
            "tax_reduction_maximum_per_case_cents": reduction_max,
            "tax_reduction_cents": reduction,
            "tax_payable_cents": payable,
            "tax_payable_hkd": format_hkd(payable),
            "progressive_cents": prog,
            "standard_rate_cents": std,
            "standard_rate_capped": std < prog,
            "capped_qdap_tvc_cents": capped_qdap_tvc,
            "capped_vhis_cents": capped_vhis,
            "capped_self_education_cents": capped_self_edu,
            "capped_domestic_rent_cents": capped_rent,
            "domestic_rent_cotenants": domestic_rent_cotenants,
            "lean_theorems": [
                "HKRules.Rules.IRD.Tax2026.salaries_tax_never_exceeds_standard_rate",
                "HKRules.Rules.IRD.Tax2026.salaries_progressive_monotone",
                "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone",
                "HKRules.Rules.IRD.SalariesDeductions.vhis_per_person_no_cross_subsidy",
                "HKRules.Rules.IRD.SalariesDeductions.s26x_domestic_rent_newborn_and_cotenant_ceiling",
                "HKRules.Rules.IRD.SalariesDeductions.s26za_newborn_ceiling_dominates_standard",
                "HKRules.Rules.IRD.SalariesDeductions.concessionary_deductions_monotone_reduce_salaries_tax",
            ],
        }
        if domestic_rent_tenancy_months < 12:
            res["verification_tier"] = "tier2_boundary_swept"
            res["lean_theorems"] = []
            res["domestic_rent_tenancy_months"] = domestic_rent_tenancy_months
            res["verification_scope_note"] = (
                "Part-year domestic rent tenancy pro-rating under Cap. 112 s.26Z(2) / s.26ZA(3) "
                "(domestic_rent_tenancy_months < 12) is boundary-swept in Python; Lean 4 proofs "
                "currently cover full-year (12-month) tenancies."
            )
        return res

    flat_tax = (gross * 165) // 1_000
    if not two_tier:
        tax = flat_tax
    elif gross <= 200_000_000:
        tax = (gross * 825) // 10_000
    else:
        tax = 16_500_000 + ((gross - 200_000_000) * 165) // 1_000
    reduction = min(tax, reduction_max)
    payable = tax - reduction
    flat_payable = flat_tax - min(flat_tax, reduction_max)
    return {
        "ok": True,
        "rule_id": "ird.profits_tax.corp_two_tier",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": "IRD Corporate Two-Tiered Profits Tax (8.25% first HK$2M / 16.5% excess)",
        "assessable_profits_cents": gross,
        "two_tier_elected": two_tier,
        "year_of_assessment": year_of_assessment,
        "tax_before_reduction_cents": tax,
        "tax_reduction_maximum_per_case_cents": reduction_max,
        "tax_reduction_cents": reduction,
        "tax_payable_cents": payable,
        "tax_payable_hkd": format_hkd(payable),
        "two_tier_savings_cents": flat_payable - payable,
        "lean_theorems": [
            "HKRules.Rules.IRD.Tax2026.corp_profits_two_tier_le_flat",
            "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone",
        ],
    }

def _ird_progressive_and_std_tax_cents(net_income_cents: int, allowances_cents: int) -> tuple[int, int, int]:
    nci = max(0, net_income_cents - allowances_cents)
    if nci <= 5_000_000:
        prog = (nci * 2) // 100
    elif nci <= 10_000_000:
        prog = 100_000 + ((nci - 5_000_000) * 6) // 100
    elif nci <= 15_000_000:
        prog = 400_000 + ((nci - 10_000_000) * 10) // 100
    elif nci <= 20_000_000:
        prog = 900_000 + ((nci - 15_000_000) * 14) // 100
    else:
        prog = 1_600_000 + ((nci - 20_000_000) * 17) // 100

    if net_income_cents <= 500_000_000:
        std = (net_income_cents * 15) // 100
    else:
        std = 75_000_000 + ((net_income_cents - 500_000_000) * 16) // 100
    return (prog if prog <= std else std), prog, std


PROPERTY_TAX_YEARS: tuple[str, ...] = ("2025/26", "2026/27")
PROPERTY_TAX_BASIC_ALLOWANCE_BY_YEAR: dict[str, int] = {
    "2025/26": 13_200_000,
    "2026/27": 14_500_000,
}


def eval_property_tax(
    *,
    gross_rental_income_cents: int,
    irrecoverable_rent_cents: int = 0,
    owner_paid_rates_cents: int = 0,
    rental_mortgage_interest_cents: int = 0,
    salaries_net_income_before_allowances_cents: int = 0,
    personal_allowances_cents: int | None = None,
    year_of_assessment: str = "2026/27",
    facts: dict[str, Any] | None = None,
    fact_provenance: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if year_of_assessment not in PROPERTY_TAX_YEARS:
        raise ValueError(
            f"Unsupported year_of_assessment: {year_of_assessment!r} (expected one of {PROPERTY_TAX_YEARS})."
        )
    allowances_map = (
        facts.get("basic_allowance_by_year_of_assessment_cents", PROPERTY_TAX_BASIC_ALLOWANCE_BY_YEAR)
        if facts is not None
        else PROPERTY_TAX_BASIC_ALLOWANCE_BY_YEAR
    )
    repairs_pct = int(facts.get("statutory_repairs_allowance_pct", 20)) if facts is not None else 20
    prop_rate_pct = int(facts.get("property_tax_flat_rate_pct", 15)) if facts is not None else 15
    resolved_allowances_cents = (
        int(allowances_map[year_of_assessment])
        if personal_allowances_cents is None
        else personal_allowances_cents
    )
    if (
        isinstance(resolved_allowances_cents, bool)
        or not isinstance(resolved_allowances_cents, int)
        or gross_rental_income_cents < 0
        or irrecoverable_rent_cents < 0
        or owner_paid_rates_cents < 0
        or rental_mortgage_interest_cents < 0
        or salaries_net_income_before_allowances_cents < 0
        or resolved_allowances_cents < 0
    ):
        raise ValueError("Property Tax rental, rates, interest, salary, and allowance inputs must be non-negative.")

    after_irrec = max(0, gross_rental_income_cents - irrecoverable_rent_cents)
    after_rates = max(0, after_irrec - owner_paid_rates_cents)
    repairs_20pct = (after_rates * repairs_pct) // 100
    nav_cents = after_rates - repairs_20pct

    standalone_prop_tax_cents = (nav_cents * prop_rate_pct) // 100
    standalone_sal_tax_cents, _, _ = _ird_progressive_and_std_tax_cents(
        salaries_net_income_before_allowances_cents, resolved_allowances_cents
    )
    # The one-off reduction applies to Salaries Tax and to tax under Personal Assessment, never to Property Tax.
    reduction_max = tax_reduction_max_per_case_cents(year_of_assessment)
    sal_reduction_cents = min(standalone_sal_tax_cents, reduction_max)
    sal_payable_cents = standalone_sal_tax_cents - sal_reduction_cents
    separate_total_cents = standalone_prop_tax_cents + sal_payable_cents

    pa_deductible_interest_cents = min(rental_mortgage_interest_cents, nav_cents)
    pa_total_income_cents = salaries_net_income_before_allowances_cents + (
        nav_cents - pa_deductible_interest_cents
    )
    pa_assessed_tax_cents, pa_prog_cents, pa_std_cents = _ird_progressive_and_std_tax_cents(
        pa_total_income_cents, resolved_allowances_cents
    )
    pa_reduction_cents = min(pa_assessed_tax_cents, reduction_max)
    pa_total_tax_cents = pa_assessed_tax_cents - pa_reduction_cents

    if pa_total_tax_cents < separate_total_cents:
        recommended = "personal_assessment"
        savings_cents = separate_total_cents - pa_total_tax_cents
    else:
        recommended = "separate_assessments"
        savings_cents = pa_total_tax_cents - separate_total_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.property_tax.vs_pa_2026",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.IRD.PropertyTax2026.s42_1_pa_mortgage_interest_clamped_to_nav",
            "HKRules.Rules.IRD.PropertyTax2026.property_vs_pa_recommended_election_optimal",
            "HKRules.Rules.IRD.PropertyTax2026.s5b_nav_and_standalone_property_tax_monotone",
            "HKRules.Rules.IRD.PropertyTax2026.high_earner_5m_standard_rate_separate_dominates_zero_interest",
            "HKRules.Rules.IRD.Tax2026.one_off_reduction_capped_and_final_tax_monotone",
        ],
        "year_of_assessment": year_of_assessment,
        "personal_allowances_cents": resolved_allowances_cents,
        "regime_applied": (
            f"Cap. 112 s.5 & s.5B Property Tax (15% on 80% NAV after owner-paid rates) vs. "
            f"Part 7 s.42(1) Personal Assessment Election ({year_of_assessment}; let-property mortgage interest clamped to NAV)"
        ),
        "gross_rental_income_cents": gross_rental_income_cents,
        "assessable_value_after_rates_cents": after_rates,
        "statutory_20pct_repairs_allowance_cents": repairs_20pct,
        "net_assessable_value_cents": nav_cents,
        "net_assessable_value_hkd": format_hkd(nav_cents),
        "standalone_property_tax_cents": standalone_prop_tax_cents,
        "standalone_property_tax_hkd": format_hkd(standalone_prop_tax_cents),
        "standalone_salaries_tax_cents": standalone_sal_tax_cents,
        "standalone_salaries_tax_before_reduction_cents": standalone_sal_tax_cents,
        "standalone_salaries_tax_reduction_cents": sal_reduction_cents,
        "standalone_salaries_tax_payable_cents": sal_payable_cents,
        "separate_total_tax_before_reduction_cents": standalone_prop_tax_cents + standalone_sal_tax_cents,
        "separate_total_tax_payable_cents": separate_total_cents,
        "separate_total_tax_cents": separate_total_cents,
        "separate_total_tax_hkd": format_hkd(separate_total_cents),
        "pa_deductible_mortgage_interest_cents": pa_deductible_interest_cents,
        "pa_progressive_tax_cents": pa_prog_cents,
        "pa_standard_rate_tax_cents": pa_std_cents,
        "pa_tax_before_reduction_cents": pa_assessed_tax_cents,
        "pa_tax_reduction_cents": pa_reduction_cents,
        "pa_tax_payable_cents": pa_total_tax_cents,
        "tax_reduction_maximum_per_case_cents": reduction_max,
        "personal_assessment_total_tax_cents": pa_total_tax_cents,
        "personal_assessment_total_tax_hkd": format_hkd(pa_total_tax_cents),
        "recommended_election": recommended,
        "election_savings_cents": savings_cents,
        "election_savings_hkd": format_hkd(savings_cents),
    }
    if fact_provenance is not None:
        res["fact_provenance"] = fact_provenance
    if rental_mortgage_interest_cents > nav_cents:
        res["stale_weight_warning"] = (
            "Cap. 112 s.42(1) proviso clamps Personal Assessment let-property mortgage interest "
            "to that property's Net Assessable Value (NAV); excess interest cannot offset Salaries Tax."
        )
    elif recommended == "separate_assessments" and pa_total_tax_cents > separate_total_cents:
        if pa_total_income_cents > 500_000_000 and pa_std_cents <= pa_prog_cents:
            res["stale_weight_warning"] = (
                "High-income Personal Assessment 16% standard-rate trap (>HK$5M net income): electing PA "
                "taxes rental NAV at 16% instead of standalone Property Tax's flat 15%."
            )
        else:
            res["stale_weight_warning"] = (
                "Personal Assessment backfires at progressive rates: the 17% top progressive marginal "
                "bracket under Personal Assessment exceeds 15% flat Property Tax."
            )
    elif rental_mortgage_interest_cents > 0 and recommended == "personal_assessment":
        res["stale_weight_warning"] = (
            "Cap. 112 s.5B standalone Property Tax allows zero mortgage-interest deduction; electing "
            "Personal Assessment unlocks let-property interest and personal allowances."
        )
    return res


def eval_nar1(company_category: str, band_idx: int) -> dict[str, Any]:
    if company_category not in ("private", "guarantee", "public"):
        raise ValueError(f"Unsupported company_category: {company_category!r}")
    if not (0 <= band_idx <= 4):
        raise ValueError(f"band_idx out of range 0..4: {band_idx!r}")
    if company_category == "public":
        tiers = [14_000, 120_000, 240_000, 360_000, 480_000]
    else:
        tiers = [10_500, 87_000, 174_000, 261_000, 348_000]
    fee = tiers[min(max(band_idx, 0), 4)]
    return {
        "ok": True,
        "rule_id": "cap622k.nar1.annual_return_fee",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": "Cap. 622 s.662 & Cap. 622K Form NAR1 escalating registration fee",
        "fee_cents": fee,
        "fee_hkd": format_hkd(fee),
        "saturday_deadline_extends": False,
        "lean_theorems": [
            "HKRules.Rules.Cap622.AnnualReturn.nar1_saturday_does_not_extend",
            "HKRules.Rules.Cap622.AnnualReturn.nar1_private_fee_monotone",
            "HKRules.Rules.Cap622.AnnualReturn.nar1_public_fee_monotone",
        ],
    }


# Issue #143: theorems cited by the Form NAR1 calendar receipt (`cap622_nar1` in `hk_deadline_penalty_eval`). They are
# about `evalNar1Deadline?` in HKRules/Rules/Cap622/Nar1Deadline.lean, which computes every field that
# `hk-rules nar1-deadline` returns (and cites in the same order).
NAR1_DEADLINE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_effective_due_is_first_eligible_day",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_saturday_day42_does_not_extend",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_sunday_or_holiday_day42_rolls_to_next_eligible_day",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_on_time_iff_band_zero",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_band_monotone_in_submission",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_fee_monotone_in_submission",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_month_cutoffs_not_rolled",
    "HKRules.Rules.Cap622.Nar1Deadline.nar1_2026_09_25_month3_cutoff_not_rolled_example",
)


def eval_stamping_30d(
    anchor_iso: str,
    submission_iso: str,
    holidays: dict[str, str],
    severe_weather_dates: list[str] | set[str],
    max_rollover_days: int = 366,
) -> dict[str, Any]:
    if isinstance(max_rollover_days, bool) or not isinstance(max_rollover_days, int) or max_rollover_days < 0:
        raise ValueError(f"max_rollover_days must be a non-negative integer: {max_rollover_days!r}")
    if not isinstance(holidays, dict):
        raise ValueError("holidays must be a dict mapping YYYY-MM-DD strings to summary strings.")
    if not isinstance(severe_weather_dates, (list, set)):
        raise ValueError("severe_weather_dates must be a list or set of YYYY-MM-DD strings.")

    _, norm_anchor = parse_ymd_key(anchor_iso)
    _, norm_sub = parse_ymd_key(submission_iso)
    anchor = dt.date.fromisoformat(norm_anchor)
    sub = dt.date.fromisoformat(norm_sub)

    norm_holidays: dict[str, str] = {}
    for k, v in holidays.items():
        _, nk = parse_ymd_key(k)
        if not isinstance(v, str):
            raise ValueError(f"Holiday summary for {nk} must be a string.")
        norm_holidays[nk] = v

    weather_set: set[str] = set()
    for wd in severe_weather_dates:
        _, nw = parse_ymd_key(wd)
        weather_set.add(nw)

    raw_due = anchor + dt.timedelta(days=30)
    eff_due = raw_due
    rollover_notes: list[str] = []
    steps = 0
    while (
        eff_due.weekday() == 6
        or eff_due.isoformat() in norm_holidays
        or eff_due.isoformat() in weather_set
    ):
        if steps >= max_rollover_days:
            raise ValueError(f"Deadline rollover exceeded {max_rollover_days} days.")
        d_iso = eff_due.isoformat()
        reason = norm_holidays.get(d_iso) or (
            "Severe Weather Day (IRD Stamping Circular 02/2024)"
            if d_iso in weather_set
            else "Sunday (Cap. 1 s.71)"
        )
        rollover_notes.append(f"{d_iso} ({reason}) -> rolled to next non-holiday")
        eff_due += dt.timedelta(days=1)
        steps += 1

    return {
        "ok": True,
        "rule_id": "cap117.stamping.30d_time_limit",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": "Cap. 117 s.4 / Cap. 1 s.71(1)(b) / IRD Stamping Circular No. 02/2024",
        "anchor_date": anchor.isoformat(),
        "submission_date": sub.isoformat(),
        "raw_30d_due_date": raw_due.isoformat(),
        "effective_due_date": eff_due.isoformat(),
        "rollover_days": steps,
        "is_on_time": sub <= eff_due,
        "rollover_trace": rollover_notes,
        "lean_theorems": [
            "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_idempotent_unblocked",
            "HKRules.Rules.Cap117.StampingRollover.stamping_saturday_non_holiday_does_not_roll",
            "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_non_regressing_and_bounded",
            "HKRules.Rules.Cap117.StampingRollover.stamping_rollover_lands_on_unblocked_day",
            "HKRules.Rules.Cap117.StampingRollover.ird_circular_02_2024_christmas_weather_chain",
            "HKRules.Rules.Cap117.StampingRollover.stamping_effective_due_is_first_eligible_day",
            "HKRules.Rules.Cap117.StampingRollover.stamping_on_time_antitone_in_submission",
        ],
    }

def _add_calendar_months_clamped(d: dt.date, months: int) -> dt.date:
    month0 = d.month - 1 + months
    year = d.year + month0 // 12
    month = month0 % 12 + 1
    is_leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    month_lengths = (31, 29 if is_leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return dt.date(year, month, min(d.day, month_lengths[month - 1]))


def eval_cap622_agm(
    *,
    company_category: str,
    accounting_reference_end_date: str,
    proposed_agm_or_circulation_date: str,
    is_subsidiary_of_public_company: bool = False,
    is_first_accounting_period: bool = False,
    incorporation_date: str | None = None,
    is_single_member: bool = False,
    has_s613_dispensation_resolution: bool = False,
    is_dormant: bool = False,
) -> dict[str, Any]:
    if company_category not in ("private", "public", "guarantee"):
        raise ValueError(f"Unsupported company_category: {company_category!r}")
    if is_dormant and company_category != "private":
        raise ValueError("Only private companies qualify for dormant status under Cap. 622 s.5.")

    _, arp_iso = parse_ymd_key(accounting_reference_end_date)
    _, prop_iso = parse_ymd_key(proposed_agm_or_circulation_date)
    arp_dt = dt.date.fromisoformat(arp_iso)
    prop_dt = dt.date.fromisoformat(prop_iso)

    inc_dt: dt.date | None = None
    if incorporation_date is not None:
        _, inc_iso = parse_ymd_key(incorporation_date)
        inc_dt = dt.date.fromisoformat(inc_iso)
        if inc_dt > arp_dt:
            raise ValueError("incorporation_date cannot be after accounting_reference_end_date.")
    elif is_first_accounting_period:
        raise ValueError("incorporation_date is required when is_first_accounting_period is True.")

    if company_category == "public" or (
        company_category == "private" and is_subsidiary_of_public_company
    ):
        prescribed_months = 6
    else:
        prescribed_months = 9

    first_arp_over_12m = False
    if is_first_accounting_period and inc_dt is not None:
        first_anniv = _add_calendar_months_clamped(inc_dt, 12)
        if arp_dt >= first_anniv:
            first_arp_over_12m = True
            opt_anniv = _add_calendar_months_clamped(first_anniv, prescribed_months)
            opt_3m = _add_calendar_months_clamped(arp_dt, 3)
            due_dt = opt_anniv if opt_anniv >= opt_3m else opt_3m
        else:
            due_dt = _add_calendar_months_clamped(arp_dt, prescribed_months)
    else:
        due_dt = _add_calendar_months_clamped(arp_dt, prescribed_months)

    if is_dormant:
        agm_required = False
        exemption_reason: str | None = "dormant_company_s611"
        is_on_time = True
    elif is_single_member:
        agm_required = False
        exemption_reason = "single_member_company_s612(2)(a)"
        is_on_time = prop_dt <= due_dt
    elif has_s613_dispensation_resolution:
        agm_required = False
        exemption_reason = "written_dispensation_resolution_s612(2)(b)_s613"
        is_on_time = prop_dt <= due_dt
    else:
        agm_required = True
        exemption_reason = None
        is_on_time = prop_dt <= due_dt

    if company_category == "public":
        coupled_nar1_return_date: str | None = _add_calendar_months_clamped(arp_dt, 6).isoformat()
    elif company_category == "guarantee":
        coupled_nar1_return_date = _add_calendar_months_clamped(arp_dt, 9).isoformat()
    elif inc_dt is not None:
        anniv_in_arp_yr = _add_calendar_months_clamped(inc_dt, max(1, arp_dt.year - inc_dt.year) * 12)
        coupled_nar1_return_date = anniv_in_arp_yr.isoformat()
    else:
        coupled_nar1_return_date = None

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap622.s610.agm_deadline",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.Cap622.AgmDeadline.addCalendarMonthsClamped_valid_gregorian_date",
            "HKRules.Rules.Cap622.AgmDeadline.public_subsidiary_shortens_private_agm_to_6m",
            "HKRules.Rules.Cap622.AgmDeadline.first_arp_over_12m_s610_2_max_lower_bounds",
            "HKRules.Rules.Cap622.AgmDeadline.s612_s613_waives_agm_but_preserves_s431_laying_cutoff",
        ],
        "regime_applied": (
            f"Cap. 622 s.610 & s.431 AGM / Financial-Statement Laying Deadline ({prescribed_months}m "
            f"{'first ARP >12m s.610(2) max-rule' if first_arp_over_12m else 'from ARP end'})"
        ),
        "company_category": company_category,
        "is_subsidiary_of_public_company": is_subsidiary_of_public_company,
        "accounting_reference_end_date": arp_iso,
        "proposed_agm_or_circulation_date": prop_iso,
        "prescribed_months": prescribed_months,
        "agm_required": agm_required,
        "agm_exemption_reason": exemption_reason,
        "agm_statutory_due_date": due_dt.isoformat(),
        "is_on_time": is_on_time,
        "minimum_notice_days": 21,
        "coupled_nar1_return_date": coupled_nar1_return_date,
    }
    if company_category == "private" and is_subsidiary_of_public_company:
        res["stale_weight_warning"] = (
            "Cap. 622 s.610(1)(b) & (4) shortens the AGM deadline of a private company that was a "
            "subsidiary of a public company during the financial year from 9 months to 6 months."
        )
    elif first_arp_over_12m:
        res["stale_weight_warning"] = (
            "Cap. 622 s.610(2) first-ARP >12m deadline is max(first incorporation anniversary + "
            f"{prescribed_months}m, ARP end + 3m), not ARP end + {prescribed_months}m."
        )
    return res


import re
import unicodedata

_IMMD_HONORARY_EN_RE = re.compile(r"\b(?:honou?rary|honoris\s+causa)\b")
_IMMD_HONORARY_ZH_TERMS: tuple[str, ...] = (
    "榮譽學位",
    "名譽學位",
    "榮譽博士",
    "名譽博士",
    "榮譽碩士",
    "名譽碩士",
    "榮譽學士",
    "名譽學士",
    "荣誉学位",
    "名誉学位",
    "荣誉博士",
    "名誉博士",
    "荣誉硕士",
    "名誉硕士",
    "荣誉学士",
    "名誉学士",
)

_IMMD_BRANCH_OR_CONT_ED_EN_RE = re.compile(
    r"\b(?:"
    r"hkuspace"
    r"|hku\s+space"
    r"|cuscs"
    r"|polyu\s+speed"
    r"|cityu\s+scope"
    r"|school\s+of\s+professional\s+and\s+continuing\s+education"
    r"|school\s+of\s+continuing\s+and\s+professional\s+(?:studies|education)"
    r"|school\s+of\s+professional\s+education\s+and\s+executive\s+development"
    r"|continuing\s+and\s+professional\s+(?:education|studies)"
    r"|professional\s+and\s+continuing\s+education"
    r"|continuing\s+education"
    r"|continuing\s+studies"
    r"|extension\s+school"
    r"|university\s+extension"
    r"|extension\s+division"
    r"|extension\s+arm"
    r"|professional\s+studies"
    r"|lifelong\s+learning"
    r"|branch\s+school"
    r"|branch\s+campus"
    r"|satellite\s+campus"
    r"|offshore\s+campus"
    r"|overseas\s+campus"
    r"|subsidiary\s+school"
    r"|subsidiary\s+college"
    r"|affiliated\s+college"
    r"|affiliated\s+school"
    r"|independent\s+college"
    r"|community\s+college"
    r"|distance\s+learning"
    r"|online\s+degree"
    r"|evening\s+school"
    r")\b"
)

_IMMD_BRANCH_OR_CONT_ED_ZH_TERMS: tuple[str, ...] = (
    "專業進修",
    "专业进修",
    "繼續教育",
    "继续教育",
    "持續教育",
    "持续教育",
    "持續進修",
    "持续进修",
    "進修學院",
    "进修学院",
    "延伸學院",
    "延伸学院",
    "獨立學院",
    "独立学院",
    "附屬學院",
    "附属学院",
    "分校",
    "校區",
    "校区",
    "網絡教育",
    "网络教育",
    "遠程教育",
    "远程教育",
    "函授",
    "夜大",
)

# Used when a caller gives no application date: the first day of the latest pinned ImmD aggregate lists.
IMMD_DEFAULT_APPLICATION_DATE = "2027-01-01"

IMMD_CANONICAL_ALIASES: dict[str, str] = {
    "hku": "University of Hong Kong",
    "cuhk": "Chinese University of Hong Kong",
    "hkust": "The Hong Kong University of Science and Technology",
    "polyu": "Hong Kong Polytechnic University",
    "cityu": "City University of Hong Kong",
    "mit": "Massachusetts Institute of Technology",
    "caltech": "California Institute of Technology",
    "ucl": "University College London",
    "lse": "London School of Economics and Political Science",
    "kcl": "King’s College London",
    "eth": "ETH Zurich - Swiss Federal Institute of Technology",
    "eth zurich": "ETH Zurich - Swiss Federal Institute of Technology",
    "swiss federal institute of technology zurich": "ETH Zurich - Swiss Federal Institute of Technology",
    "epfl": "École Polytechnique Fédérale de Lausanne",
    "nus": "National University of Singapore",
    "ntu": "National Taiwan University (NTU)",
    "ntu singapore": "Nanyang Technological University, Singapore",
    "nanyang technological university": "Nanyang Technological University, Singapore",
    "uc berkeley": "University of California, Berkeley",
    "ucb": "University of California, Berkeley",
    "ucla": "University of California, Los Angeles",
    "ucsd": "University of California, San Diego",
    "ucsf": "University of California, San Francisco",
    "ucsb": "University of California, Santa Barbara",
    "uc davis": "University of California, Davis",
    "uc irvine": "University of California, Irvine",
    "uci": "University of California, Irvine",
    "uc santa cruz": "University of California, Santa Cruz",
    "ucsc": "University of California, Santa Cruz",
    "nyu": "New York University",
    "cmu": "Carnegie Mellon University",
    "upenn": "University of Pennsylvania",
    "usc": "University of Southern California",
    "uiuc": "University of Illinois at Urbana-Champaign",
    "umich": "University of Michigan-Ann Arbor",
    "university of michigan": "University of Michigan-Ann Arbor",
    "unc": "University of North Carolina--Chapel Hill",
    "unc chapel hill": "University of North Carolina--Chapel Hill",
    "uw madison": "University of Wisconsin-Madison",
    "ut austin": "University of Texas at Austin",
    "georgia tech": "Georgia Institute of Technology",
    "penn state": "Pennsylvania State University",
    "purdue": "Purdue University - West Lafayette",
    "purdue university": "Purdue University - West Lafayette",
    "ohio state": "Ohio State University--Columbus",
    "ohio state university": "Ohio State University--Columbus",
    "university of minnesota": "University of Minnesota--Twin Cities",
    "university of colorado boulder": "University of Colorado--Boulder",
    "university of maryland": "University of Maryland, College Park",
    "anu": "Australian National University",
    "unsw": "University of New South Wales",
    "uts": "University of Technology Sydney",
    "ubc": "University of British Columbia",
    "ustc": "University of Science and Technology of China",
    "sjtu": "Shanghai Jiao Tong University",
    "pku": "Peking University",
    "thu": "Tsinghua University",
    "zju": "Zhejiang University",
    "sysu": "Sun Yat-sen University",
    "hust": "Huazhong University of Science and Technology",
    "xjtu": "Xi'an Jiaotong University",
    "ucas": "University of Chinese Academy of Sciences",
    "ceibs": "China Europe International Business School (CEIBS)",
    "lbs": "London Business School",
    "iese": "IESE Business School",
    "sda bocconi": "SDA Bocconi School of Management",
    "lmu munich": "Ludwig-Maximilians-Universität München",
    "lmu munchen": "Ludwig-Maximilians-Universität München",
    "tum": "Technical University of Munich",
    "tu delft": "Delft University of Technology",
    "kth": "KTH Royal Institute of Technology",
    "snu": "Seoul National University",
    "tcd": "Trinity College Dublin, The University of Dublin",
    "trinity college dublin": "Trinity College Dublin, The University of Dublin",
    "parsons": "Parsons School of Design, the New School",
    "parsons school of design": "Parsons School of Design, the New School",
    "risd": "Rhode Island School of Design",
    "pratt": "Pratt Institute",
    "uspc": "Universite Sorbonne Paris Cite-USPC",
    "universite sorbonne paris cite": "Universite Sorbonne Paris Cite-USPC",
    "清华大学": "Tsinghua University",
    "北京大学": "Peking University",
    "复旦大学": "Fudan University",
    "浙江大学": "Zhejiang University",
    "上海交通大学": "Shanghai Jiao Tong University",
    "中国科学技术大学": "University of Science and Technology of China",
    "中山大学": "Sun Yat-sen University",
    "南京大学": "Nanjing University",
    "华中科技大学": "Huazhong University of Science and Technology",
    "武汉大学": "Wuhan University",
    "西安交通大学": "Xi'an Jiaotong University",
    "哈尔滨工业大学": "Harbin Institute of Technology",
    "中南大学": "Central South University",
    "四川大学": "Sichuan University",
    "北京航空航天大学": "Beihang University",
    "东南大学": "Southeast University",
    "北京理工大学": "Beijing Institute of Technology",
    "同济大学": "Tongji University",
    "中国人民大学": "Renmin University of China",
    "北京师范大学": "Beijing Normal University",
    "南开大学": "Nankai University",
    "天津大学": "Tianjin University",
    "厦门大学": "Xiamen University",
    "中欧国际工商学院": "China Europe International Business School (CEIBS)",
    "中国科学院大学": "University of Chinese Academy of Sciences",
    "香港大学": "University of Hong Kong",
    "香港中文大学": "Chinese University of Hong Kong",
    "香港科技大学": "The Hong Kong University of Science and Technology",
    "香港城市大学": "City University of Hong Kong",
    "香港理工大学": "Hong Kong Polytechnic University",
    "国立台湾大学": "National Taiwan University (NTU)",
}


def _normalize_immd_name(raw: str) -> str:
    s = raw.strip()
    while s.endswith("*"):
        s = s[:-1].strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.casefold().replace("臺", "台").replace("&", " and ")
    cleaned = "".join(ch if ch.isalnum() else " " for ch in s)
    return " ".join(cleaned.split())


def _validate_immd_text_field(val: Any, field_name: str) -> str | None:
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValueError(f"Field {field_name!r} must be a string.")
    if any(ord(ch) < 32 for ch in val):
        raise ValueError(f"Field {field_name!r} must not contain control characters.")
    stripped = val.strip()
    if not stripped or len(stripped) > 256:
        raise ValueError(f"Field {field_name!r} must be a non-empty string of at most 256 characters.")
    return stripped


def _detect_immd_arm_disqualifier(raw_text: str) -> str | None:
    norm = _normalize_immd_name(raw_text)
    if _IMMD_HONORARY_EN_RE.search(norm) or any(t in raw_text for t in _IMMD_HONORARY_ZH_TERMS):
        return "honorary_qualification_excluded"
    if _IMMD_BRANCH_OR_CONT_ED_EN_RE.search(norm) or any(t in raw_text for t in _IMMD_BRANCH_OR_CONT_ED_ZH_TERMS):
        return "continuing_ed_or_branch_arm_excluded"
    return None


def _build_immd_lookup_tables(
    catalog: dict[str, Any],
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    cached = catalog.get("_compiled_lookup")
    if isinstance(cached, tuple) and len(cached) == 2:
        return cached

    active_by_en: dict[str, dict[str, Any]] = {}
    active_map: dict[str, dict[str, Any]] = {}
    delisted_by_en: dict[str, dict[str, Any]] = {}
    delisted_map: dict[str, dict[str, Any]] = {}

    def _register(target: dict[str, dict[str, Any]], key: str, rec: dict[str, Any]) -> None:
        if key:
            target.setdefault(key, rec)
            no_the = key.removeprefix("the ").strip()
            if no_the:
                target.setdefault(no_the, rec)

    for inst in catalog.get("institutions", []):
        name_en = str(inst["name_en"])
        active_by_en[name_en] = inst
        _register(active_map, _normalize_immd_name(name_en), inst)
        name_zh = inst.get("name_zh")
        if isinstance(name_zh, str) and name_zh:
            _register(active_map, _normalize_immd_name(name_zh), inst)
        m_paren = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", name_en)
        if m_paren:
            base_part, inner_part = m_paren.group(1).strip(), m_paren.group(2).strip()
            _register(active_map, _normalize_immd_name(base_part), inst)
            if inner_part.lower().startswith("formerly "):
                former_name = inner_part[len("formerly "):].strip()
                _register(active_map, _normalize_immd_name(former_name), inst)
            else:
                _register(active_map, _normalize_immd_name(inner_part), inst)

    for delist in catalog.get("delisted_institutions", []):
        name_en = str(delist["name_en"])
        delisted_by_en[name_en] = delist
        _register(delisted_map, _normalize_immd_name(name_en), delist)

    for alias_raw, target_en in IMMD_CANONICAL_ALIASES.items():
        alias_key = _normalize_immd_name(alias_raw)
        if target_en in active_by_en:
            _register(active_map, alias_key, active_by_en[target_en])
        elif target_en in delisted_by_en:
            _register(delisted_map, alias_key, delisted_by_en[target_en])

    compiled = (active_map, delisted_map)
    catalog["_compiled_lookup"] = compiled
    return compiled


def resolve_immd_university(
    catalog: dict[str, Any],
    university_name: str | None = None,
    awarding_unit_or_campus: str | None = None,
    is_continuing_ed_or_branch_arm: bool = False,
    application_date: str = IMMD_DEFAULT_APPLICATION_DATE,
) -> dict[str, Any]:
    if not isinstance(is_continuing_ed_or_branch_arm, bool):
        raise ValueError("Field 'is_continuing_ed_or_branch_arm' must be a boolean.")
    uni_clean = _validate_immd_text_field(university_name, "university_name")
    unit_clean = _validate_immd_text_field(awarding_unit_or_campus, "awarding_unit_or_campus")
    app_key, app_iso = parse_ymd_key(application_date)

    active_map, delisted_map = _build_immd_lookup_tables(catalog)

    matched_kind: str | None = None
    matched_entry: dict[str, Any] | None = None
    if uni_clean is not None:
        q_norm = _normalize_immd_name(uni_clean)
        q_no_the = q_norm.removeprefix("the ").strip()
        matched_entry = active_map.get(q_norm) or (active_map.get(q_no_the) if q_no_the else None)
        if matched_entry is not None:
            matched_kind = "active"
        else:
            matched_entry = delisted_map.get(q_norm) or (delisted_map.get(q_no_the) if q_no_the else None)
            if matched_entry is not None:
                matched_kind = "delisted"

    arm_disqualifier: str | None = None
    if unit_clean is not None:
        arm_disqualifier = _detect_immd_arm_disqualifier(unit_clean)
    if arm_disqualifier is None and is_continuing_ed_or_branch_arm:
        arm_disqualifier = "continuing_ed_or_branch_arm_excluded"
    if arm_disqualifier is None and matched_entry is None and uni_clean is not None:
        arm_disqualifier = _detect_immd_arm_disqualifier(uni_clean)

    added_key: int | None = None
    added_iso = ""
    if matched_entry is not None and "added_effective_date" in matched_entry:
        added_key, added_iso = parse_ymd_key(str(matched_entry["added_effective_date"]))

    matched_en = str(matched_entry["name_en"]) if matched_entry is not None else None
    matched_zh = (
        str(matched_entry["name_zh"])
        if matched_entry is not None and isinstance(matched_entry.get("name_zh"), str)
        else None
    )

    ttps_ok: bool | None
    qmas_ok: bool | None
    ttps_reason: str | None = None
    qmas_reason: str | None = None
    ttps_warning: str | None = None
    qmas_warning: str | None = None

    if arm_disqualifier == "honorary_qualification_excluded":
        ttps_ok, qmas_ok = False, False
        ttps_reason = qmas_reason = "honorary_qualification_excluded"
        ttps_warning = qmas_warning = (
            "ImmD TTPS/QMAS FAQ exclusion: honorary degrees awarded by eligible universities are not accepted."
        )
    elif arm_disqualifier == "continuing_ed_or_branch_arm_excluded":
        ttps_ok, qmas_ok = False, False
        ttps_reason = qmas_reason = "continuing_ed_or_branch_arm_excluded"
        ttps_warning = qmas_warning = (
            "ImmD TTPS/QMAS FAQ exclusion: academic qualifications obtained from continuing and professional "
            "education arms, branch schools, extension schools, or subsidiary schools established by eligible "
            "universities are not accepted."
        )
    elif matched_kind == "delisted" and matched_entry is not None:
        cutoff_key, cutoff_iso = parse_ymd_key(str(matched_entry["delisted_effective_date"]))
        if app_key >= cutoff_key:
            ttps_ok, qmas_ok = False, False
            ttps_reason = qmas_reason = f"delisted_effective_{cutoff_iso.replace('-', '_')}"
            ttps_warning = qmas_warning = (
                f"{matched_en} was removed from the ImmD Aggregate List effective {cutoff_iso} "
                f"(application_date={app_iso}); graduates are no longer eligible under TTPS Categories B/C "
                "or QMAS General Points Test Academic Qualifications."
            )
        else:
            ttps_ok = bool(matched_entry["was_ttps_bachelor_eligible"])
            qmas_ok = bool(matched_entry["was_qmas_postgrad_eligible"])
    elif matched_entry is not None and added_key is not None and app_key < added_key:
        ttps_ok, qmas_ok = False, False
        ttps_reason = qmas_reason = f"added_effective_{added_iso.replace('-', '_')}"
        ttps_warning = qmas_warning = (
            f"{matched_en} was added to the ImmD Aggregate List effective {added_iso} "
            f"(application_date={app_iso}); it was not on the previous list, so its graduates were not eligible "
            "under TTPS Categories B/C or QMAS General Points Test Academic Qualifications."
        )
    elif matched_kind == "active" and matched_entry is not None:
        ttps_ok = bool(matched_entry["ttps_bachelor_eligible"])
        qmas_ok = bool(matched_entry["qmas_postgrad_eligible"])
        if not ttps_ok:
            ttps_reason = "qmas_postgrad_only_not_on_ttps_bachelor_list"
            ttps_warning = (
                f"{matched_en} appears only on the QMAS postgraduate MBA Aggregate List and is not on "
                "the TTPS Aggregate List for Category B/C bachelor-degree applications."
            )
        if not qmas_ok:
            qmas_reason = "not_on_immd_aggregate_list"
    elif uni_clean is not None:
        ttps_ok, qmas_ok = False, False
        ttps_reason = qmas_reason = "not_on_immd_aggregate_list"
    else:
        ttps_ok, qmas_ok = None, None

    return {
        "application_date_used": app_iso,
        "matched_university_en": matched_en,
        "matched_university_zh": matched_zh,
        "ttps_bachelor_institution_eligible": ttps_ok,
        "qmas_postgrad_institution_eligible": qmas_ok,
        "ttps_exclusion_reason": ttps_reason,
        "qmas_exclusion_reason": qmas_reason,
        "ttps_warning": ttps_warning,
        "qmas_warning": qmas_warning,
    }



PR7YR_QUALIFYING_STAY_CATEGORIES: tuple[str, ...] = (
    "talent_or_employment",
    "employment",
    "ttps",
    "qmas",
    "iang",
    "gep",
    "asmtp",
    "dependant",
    "student",
    "capital_investment",
    "ordinary_residence",
)
PR7YR_EXCLUDED_S2_4_CATEGORIES: tuple[str, ...] = (
    "foreign_domestic_helper",
    "imported_worker",
    "imported_worker_sls",
    "visitor",
    "detention_or_imprisonment",
    "garrison",
    "consular",
)
PR7YR_TALENT_EXTENSION_CATEGORIES: tuple[str, ...] = (
    "ttps",
    "qmas",
    "gep",
    "asmtp",
    "iang",
)
PR7YR_ALL_STAY_CATEGORIES: tuple[str, ...] = (
    PR7YR_QUALIFYING_STAY_CATEGORIES + PR7YR_EXCLUDED_S2_4_CATEGORIES
)


def _gregorian_anniversary(start: dt.date, years: int) -> dt.date:
    target_year = start.year + years
    is_leap = target_year % 4 == 0 and (target_year % 100 != 0 or target_year % 400 == 0)
    if start.month == 2 and start.day == 29 and not is_leap:
        return dt.date(target_year, 2, 28)
    return dt.date(target_year, start.month, start.day)


def _gregorian_add_months(d: dt.date, months: int) -> dt.date:
    month0 = d.month - 1 + months
    year = d.year + month0 // 12
    month = month0 % 12 + 1
    is_leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
    month_lengths = (31, 29 if is_leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)
    return dt.date(year, month, min(d.day, month_lengths[month - 1]))


def _merge_date_spans(spans: list[tuple[dt.date, dt.date]]) -> list[tuple[dt.date, dt.date]]:
    ordered = sorted(spans, key=lambda pair: (pair[0], pair[1]))
    merged: list[tuple[dt.date, dt.date]] = []
    for s_dt, e_dt in ordered:
        if not merged:
            merged.append((s_dt, e_dt))
        else:
            prev_s, prev_e = merged[-1]
            if s_dt <= prev_e + dt.timedelta(days=1):
                merged[-1] = (prev_s, e_dt if e_dt >= prev_e else prev_e)
            else:
                merged.append((s_dt, e_dt))
    return merged


def eval_pr_7yr(
    *,
    residence_periods: list[dict[str, Any]],
    evaluation_date: str,
    absence_periods: list[dict[str, Any]] | None = None,
    current_limit_of_stay_expiry: str | None = None,
    paragraph_mode: str = "para_2d_non_chinese",
) -> dict[str, Any]:
    if paragraph_mode not in ("para_2b_chinese_citizen", "para_2d_non_chinese"):
        raise ValueError(
            "paragraph_mode must be 'para_2b_chinese_citizen' or 'para_2d_non_chinese'."
        )
    if not isinstance(residence_periods, list) or not (1 <= len(residence_periods) <= 64):
        raise ValueError("residence_periods must be a list of 1..64 period objects.")
    if absence_periods is None:
        absence_periods = []
    if not isinstance(absence_periods, list) or len(absence_periods) > 128:
        raise ValueError("absence_periods must be a list of at most 128 period objects.")

    _, eval_iso = parse_ymd_key(evaluation_date)
    eval_dt = dt.date.fromisoformat(eval_iso)

    qualifying_spans: list[tuple[dt.date, dt.date]] = []
    excluded_spans: list[tuple[dt.date, dt.date]] = []
    active_periods: list[tuple[dt.date, dt.date, str]] = []
    for idx, rec in enumerate(residence_periods):
        if not isinstance(rec, dict):
            raise ValueError(f"residence_periods[{idx}] must be an object.")
        _, s_iso = parse_ymd_key(rec.get("start_date"))
        _, e_iso = parse_ymd_key(rec.get("end_date"))
        s_dt = dt.date.fromisoformat(s_iso)
        e_dt = dt.date.fromisoformat(e_iso)
        if e_dt < s_dt:
            raise ValueError(f"residence_periods[{idx}].end_date cannot precede start_date.")
        cat = rec.get("stay_category")
        if not isinstance(cat, str) or cat not in PR7YR_ALL_STAY_CATEGORIES:
            raise ValueError(f"residence_periods[{idx}].stay_category must be one of {PR7YR_ALL_STAY_CATEGORIES}.")
        if s_dt > eval_dt:
            continue
        clamped_end = e_dt if e_dt <= eval_dt else eval_dt
        active_periods.append((s_dt, clamped_end, cat))
        if cat in PR7YR_EXCLUDED_S2_4_CATEGORIES:
            excluded_spans.append((s_dt, clamped_end))
        else:
            qualifying_spans.append((s_dt, clamped_end))

    merged_excluded = _merge_date_spans(excluded_spans)
    excluded_s2_4_days = sum((e_dt - s_dt).days + 1 for s_dt, e_dt in merged_excluded)
    merged_streaks = _merge_date_spans(qualifying_spans)
    latest_stay_category = (
        max(active_periods, key=lambda item: (item[1], item[0]))[2] if active_periods else None
    )

    if merged_streaks:
        if paragraph_mode == "para_2b_chinese_citizen":
            qualifying_matches = [
                (s_dt, e_dt)
                for s_dt, e_dt in merged_streaks
                if e_dt >= _gregorian_anniversary(s_dt, 7)
            ]
            if qualifying_matches:
                streak_start, streak_end = qualifying_matches[-1]
                has_7yr = True
            else:
                streak_start, streak_end = merged_streaks[-1]
                has_7yr = False
            anniv_7yr = _gregorian_anniversary(streak_start, 7)
        else:
            streak_start, streak_end = merged_streaks[-1]
            anniv_7yr = _gregorian_anniversary(streak_start, 7)
            has_7yr = (streak_end == eval_dt) and (streak_end >= anniv_7yr)
        elapsed_days = (streak_end - streak_start).days
        streak_start_iso: str | None = streak_start.isoformat()
        anniv_7yr_iso: str | None = anniv_7yr.isoformat()
    else:
        streak_start = None
        streak_end = None
        anniv_7yr = None
        has_7yr = False
        elapsed_days = 0
        streak_start_iso = None
        anniv_7yr_iso = None

    validated_absences: list[tuple[dt.date, dt.date]] = []
    for idx, ab in enumerate(absence_periods):
        if not isinstance(ab, dict):
            raise ValueError(f"absence_periods[{idx}] must be an object.")
        _, dep_iso = parse_ymd_key(ab.get("departure_date"))
        _, ret_iso = parse_ymd_key(ab.get("return_date"))
        dep_dt = dt.date.fromisoformat(dep_iso)
        ret_dt = dt.date.fromisoformat(ret_iso)
        if ret_dt < dep_dt:
            raise ValueError(f"absence_periods[{idx}].return_date cannot precede departure_date.")
        validated_absences.append((dep_dt, ret_dt))

    max_single_absence_days = 0
    absences_over_180d_count = 0
    if streak_start is not None and streak_end is not None:
        window_end = streak_end if streak_end <= eval_dt else eval_dt
        for dep_dt, ret_dt in validated_absences:
            if ret_dt < streak_start or dep_dt > window_end:
                continue
            clamped_dep = dep_dt if dep_dt >= streak_start else streak_start
            clamped_ret = ret_dt if ret_dt <= window_end else window_end
            ab_days = (clamped_ret - clamped_dep).days
            if ab_days > max_single_absence_days:
                max_single_absence_days = ab_days
            if ab_days > 180:
                absences_over_180d_count += 1

    ext_open_iso: str | None = None
    within_ext = False
    ext_window_rule: str | None = None
    if current_limit_of_stay_expiry is not None:
        _, exp_iso = parse_ymd_key(current_limit_of_stay_expiry)
        exp_dt = dt.date.fromisoformat(exp_iso)
        if eval_dt >= dt.date(2024, 11, 1) and latest_stay_category in PR7YR_TALENT_EXTENSION_CATEGORIES:
            open_dt = _gregorian_add_months(exp_dt, -3)
            ext_window_rule = "3_months_talent_post_2024_11_01"
        else:
            open_dt = exp_dt - dt.timedelta(days=28)
            ext_window_rule = "28_days_standard"
        ext_open_iso = open_dt.isoformat()
        within_ext = open_dt <= eval_dt <= exp_dt

    para_label = (
        "Para. 2(b) (Chinese Citizen)"
        if paragraph_mode == "para_2b_chinese_citizen"
        else "Para. 2(d) (Non-Chinese National)"
    )
    ext_label = (
        "ImmD 3-Month Talent Extension Filing Window (post-2024-11-01)"
        if ext_window_rule == "3_months_talent_post_2024_11_01"
        else "ImmD 28-Day Extension Filing Window"
    )
    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "cap115.sch1.ordinary_residence_7yr",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.ImmD.OrdinaryResidence7Yr.seven_year_anniversary_exceeds_2555_days",
            "HKRules.Rules.ImmD.OrdinaryResidence7Yr.s2_4_excluded_stays_never_contribute_or_bridge",
            "HKRules.Rules.ImmD.OrdinaryResidence7Yr.para_2d_implies_para_2b_and_requires_immediate_precedence",
            "HKRules.Rules.ImmD.OrdinaryResidence7Yr.rop145_flag_iff_clamped_absence_gt_180",
            "HKRules.Rules.ImmD.OrdinaryResidence7Yr.talent_3m_window_strictly_wider_than_28d_standard",
        ],
        "evaluation_date_used": eval_iso,
        "paragraph_mode": paragraph_mode,
        "regime_applied": (
            f"Cap. 115 Schedule 1 {para_label} 7-Year Continuous Ordinary Residence, "
            f"s.2(4) Excluded Categories & {ext_label}"
        ),
        "qualifying_streak_start_date": streak_start_iso,
        "seven_year_anniversary_date": anniv_7yr_iso,
        "has_completed_7_years": has_7yr,
        "qualifying_calendar_days_elapsed": elapsed_days,
        "excluded_s2_4_days": excluded_s2_4_days,
        "max_single_absence_days": max_single_absence_days,
        "absences_over_180d_count": absences_over_180d_count,
        "requires_absence_explanation_rop145": absences_over_180d_count > 0,
        "extension_window_open_date": ext_open_iso,
        "extension_window_rule": ext_window_rule,
        "is_within_extension_window": within_ext,
    }
    if excluded_s2_4_days > 0:
        res["stale_weight_warning"] = (
            "Cap. 115 s.2(4) excludes stay as a foreign domestic helper, imported worker, or visitor "
            "from continuous ordinary residence; prior s.2(4) periods cannot merge into the 7-year streak."
        )
    elif (
        paragraph_mode == "para_2d_non_chinese"
        and streak_end is not None
        and anniv_7yr is not None
        and streak_end < eval_dt
        and streak_end >= anniv_7yr
    ):
        res["stale_weight_warning"] = (
            "Cap. 115 Schedule 1 Para. 2(d) requires the 7-year continuous ordinary residence streak "
            "to immediately precede the evaluation date; a historical 7-year streak separated by a gap "
            "or excluded s.2(4) stay does not qualify under Para. 2(d)."
        )
    elif elapsed_days == 2555 and not has_7yr:
        res["stale_weight_warning"] = (
            "Exact Gregorian 7-year anniversary requires 2,556 or 2,557 days across leap years; "
            "2,555 days (7 * 365) falls short of 7 full calendar years."
        )
    elif absences_over_180d_count > 0:
        res["stale_weight_warning"] = (
            "Single absence exceeding 180 continuous days triggers Form ROP145 documentary explanation "
            "of habitual residence and principal home ties."
        )
    return res


def eval_visa(
    scheme: str,
    annual_income_cents: int = 0,
    has_eligible_uni: bool = False,
    graduated_within_5y: bool = False,
    work_exp_years: int = 0,
    qmas_prereqs_met: bool = True,
    qmas_flags: list[bool] | None = None,
    university_resolution: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if scheme not in ("qmas", "ttps"):
        raise ValueError(f"Unsupported visa scheme: {scheme!r}")
    if annual_income_cents < 0 or work_exp_years < 0:
        raise ValueError("annual_income_cents and work_experience_years must be non-negative.")
    if scheme == "ttps":
        if university_resolution is not None:
            ttps_inst_ok = university_resolution["ttps_bachelor_institution_eligible"]
            qmas_inst_ok = university_resolution["qmas_postgrad_institution_eligible"]
            eff_has_uni = has_eligible_uni if ttps_inst_ok is None else bool(ttps_inst_ok)
            if annual_income_cents >= 250_000_000:
                elig, cat, months = True, "Category A", 36
            elif eff_has_uni and work_exp_years >= 3:
                elig, cat, months = True, "Category B", 24
            elif eff_has_uni and graduated_within_5y:
                elig, cat, months = True, "Category C (annual quota applies)", 24
            else:
                elig, cat, months = False, "Ineligible", 0
            res_ttps: dict[str, Any] = {
                "ok": True,
                "rule_id": "immd.ttps.eligibility",
                "verification_tier": "tier3_lean4_proved",
                "regime_applied": (
                    "ImmD Top Talent Pass Scheme (Cat A HK$2.5M 36m / Cat B & C 24m "
                    "+ Aggregate List & branch-arm verification)"
                ),
                "application_date_used": university_resolution["application_date_used"],
                "eligible": elig,
                "category": cat,
                "initial_stay_months": months,
                "university_verified": bool(eff_has_uni),
                "ttps_bachelor_institution_eligible": bool(eff_has_uni),
                "qmas_postgrad_institution_eligible": bool(qmas_inst_ok) if qmas_inst_ok is not None else False,
                "matched_university_en": university_resolution["matched_university_en"],
                "matched_university_zh": university_resolution["matched_university_zh"],
                "university_exclusion_reason": university_resolution["ttps_exclusion_reason"],
                "lean_theorems": [
                    "HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree",
                    "HKRules.Rules.ImmD.EligibleUniversities.snapshot_partition_invariants",
                    "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
                    "HKRules.Rules.ImmD.EligibleUniversities.delisting_date_gate_soundness",
                    "HKRules.Rules.ImmD.EligibleUniversities.listing_date_gate_soundness",
                    "HKRules.Rules.ImmD.EligibleUniversities.qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance",
                ],
            }
            if university_resolution["ttps_warning"] is not None:
                res_ttps["stale_weight_warning"] = university_resolution["ttps_warning"]
            return res_ttps

        if annual_income_cents >= 250_000_000:
            elig, cat, months = True, "Category A", 36
        elif has_eligible_uni and work_exp_years >= 3:
            elig, cat, months = True, "Category B", 24
        elif has_eligible_uni and graduated_within_5y:
            elig, cat, months = True, "Category C (annual quota applies)", 24
        else:
            elig, cat, months = False, "Ineligible", 0
        return {
            "ok": True,
            "rule_id": "immd.ttps.eligibility",
            "verification_tier": "tier3_lean4_proved",
            "regime_applied": "ImmD Top Talent Pass Scheme (Cat A HK$2.5M 36m / Cat B & C 24m)",
            "eligible": elig,
            "category": cat,
            "initial_stay_months": months,
            "lean_theorems": ["HKRules.Rules.ImmD.TalentVisas.ttps_catA_grants_36m_without_degree"],
        }

    if university_resolution is not None:
        qmas_inst_ok = university_resolution["qmas_postgrad_institution_eligible"]
        ttps_inst_ok = university_resolution["ttps_bachelor_institution_eligible"]
        eff_flags = [bool(x) for x in (qmas_flags or [])[:12]]
        overridden = False
        if qmas_inst_ok is False:
            for c_idx in (1, 2):
                if c_idx < len(eff_flags) and eff_flags[c_idx]:
                    eff_flags[c_idx] = False
                    overridden = True
        score_u = sum(1 for f in eff_flags if f)
        elig_u = bool(qmas_prereqs_met and score_u >= 6)
        qmas_ver = bool(qmas_inst_ok) if qmas_inst_ok is not None else True
        res_qmas: dict[str, Any] = {
            "ok": True,
            "rule_id": "immd.qmas.gpt12",
            "verification_tier": "tier3_lean4_proved",
            "regime_applied": (
                "ImmD Enhanced QMAS General Points Test (6-of-12 criteria threshold "
                "+ Aggregate List & branch-arm verification)"
            ),
            "application_date_used": university_resolution["application_date_used"],
            "eligible": elig_u,
            "criteria_met": score_u,
            "criteria_required": 6,
            "university_verified": qmas_ver,
            "qmas_postgrad_institution_eligible": bool(qmas_inst_ok) if qmas_inst_ok is not None else False,
            "ttps_bachelor_institution_eligible": bool(ttps_inst_ok) if ttps_inst_ok is not None else False,
            "matched_university_en": university_resolution["matched_university_en"],
            "matched_university_zh": university_resolution["matched_university_zh"],
            "university_exclusion_reason": university_resolution["qmas_exclusion_reason"],
            "qmas_academic_criteria_overridden": overridden,
            "lean_theorems": [
                "HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded",
                "HKRules.Rules.ImmD.EligibleUniversities.snapshot_partition_invariants",
                "HKRules.Rules.ImmD.EligibleUniversities.honorary_and_branch_exclusions_override_active_match",
                "HKRules.Rules.ImmD.EligibleUniversities.delisting_date_gate_soundness",
                "HKRules.Rules.ImmD.EligibleUniversities.listing_date_gate_soundness",
                "HKRules.Rules.ImmD.EligibleUniversities.qmas_ineligible_uni_clears_c2_c3_and_ttps_catA_invariance",
            ],
        }
        qmas_warn = university_resolution["qmas_warning"]
        if qmas_warn is None and overridden:
            qmas_warn = (
                "QMAS General Points Test Academic Qualifications Criteria (2)/(3) overridden to False "
                "because the specified institution is not on the ImmD QMAS Aggregate List."
            )
        if qmas_warn is not None:
            res_qmas["stale_weight_warning"] = qmas_warn
        return res_qmas

    flags = (qmas_flags or [])[:12]
    score = sum(1 for f in flags if f)
    elig = bool(qmas_prereqs_met and score >= 6)
    return {
        "ok": True,
        "rule_id": "immd.qmas.gpt12",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": "ImmD Enhanced QMAS General Points Test (6-of-12 criteria threshold)",
        "eligible": elig,
        "criteria_met": score,
        "criteria_required": 6,
        "lean_theorems": ["HKRules.Rules.ImmD.TalentVisas.qmas_score_bounded"],
    }


DPS_ALLOWED_KINDS = (
    "savings",
    "current",
    "time_deposit",
    "structured_deposit",
    "bearer_or_offshore",
)


def eval_deposit_protection(
    accounts: list[dict[str, Any]],
    evaluation_date: str,
    is_scheme_member_bank: bool = True,
) -> dict[str, Any]:
    if not isinstance(is_scheme_member_bank, bool):
        raise ValueError("is_scheme_member_bank must be a boolean.")
    if not isinstance(accounts, list) or not (1 <= len(accounts) <= 64):
        raise ValueError("accounts must be a non-empty list of 1..64 account entries.")
    d_key, d_iso = parse_ymd_key(evaluation_date)
    if d_key < 20110101:
        raise ValueError(
            f"evaluation_date {d_iso!r} precedes the HK$500,000 Cap. 581 regime effective 2011-01-01."
        )
    is_post_20241001 = d_key >= 20241001
    is_post_20160324 = d_key >= 20160324
    statutory_limit_cents = 80_000_000 if is_post_20241001 else 50_000_000
    if is_post_20241001:
        regime = (
            "Cap. 581 Deposit Protection Scheme (Amendment) Ordinance 2024 "
            "(HK$800,000 limit effective >= 2024-10-01; post-2016-03-24 gross-payout approach: "
            "liabilities owed to bank are not set off)"
        )
    elif is_post_20160324:
        regime = (
            "Cap. 581 Deposit Protection Scheme Ordinance "
            "(pre-2024-10-01 HK$500,000 historical limit; post-2016-03-24 gross-payout approach: "
            "liabilities owed to bank are not set off)"
        )
    else:
        regime = (
            "Cap. 581 Deposit Protection Scheme Ordinance "
            "(2011-01-01..2016-03-23 HK$500,000 historical limit; pre-2016-03-24 net set-off rules not modeled)"
        )

    total_eligible_cents = 0
    excluded_deposit_cents = 0
    breakdown: list[dict[str, Any]] = []

    for idx, acc in enumerate(accounts):
        if not isinstance(acc, dict):
            raise ValueError(f"accounts[{idx}] must be an object.")
        bal = acc.get("balance_cents")
        if isinstance(bal, bool) or not isinstance(bal, int) or bal < 0:
            raise ValueError(f"accounts[{idx}].balance_cents must be a non-negative integer.")
        kind = acc.get("account_kind", "savings")
        if kind is None:
            kind = "savings"
        if not isinstance(kind, str) or kind not in DPS_ALLOWED_KINDS:
            raise ValueError(f"accounts[{idx}].account_kind must be one of {DPS_ALLOWED_KINDS}.")
        term_months = acc.get("term_months", 0)
        if term_months is None:
            term_months = 0
        if isinstance(term_months, bool) or not isinstance(term_months, int) or term_months < 0:
            raise ValueError(f"accounts[{idx}].term_months must be a non-negative integer.")
        joint_holders = acc.get("joint_holders", 1)
        if joint_holders is None:
            joint_holders = 1
        if (
            isinstance(joint_holders, bool)
            or not isinstance(joint_holders, int)
            or not (1 <= joint_holders <= 50)
        ):
            raise ValueError(f"accounts[{idx}].joint_holders must be an integer in 1..50.")

        share_cents = bal // joint_holders
        if not is_scheme_member_bank:
            is_eligible = False
            exclusion_reason: str | None = (
                "Non-Scheme-member institution (Cap. 581 s.12: only Scheme member licensed banks are covered)"
            )
        elif kind == "structured_deposit":
            is_eligible = False
            exclusion_reason = "Structured deposit excluded (Cap. 581 Schedule 1 s.1(aa) & s.2A)"
        elif kind == "bearer_or_offshore":
            is_eligible = False
            exclusion_reason = "Bearer instrument or offshore deposit excluded (Cap. 581 Schedule 1 s.1(c)-(d))"
        elif kind == "time_deposit" and term_months > 60:
            is_eligible = False
            exclusion_reason = "Time deposit with agreed maturity > 60 months / 5 years excluded (Cap. 581 Schedule 1 s.1(a))"
        else:
            is_eligible = True
            exclusion_reason = None

        elig_cents = share_cents if is_eligible else 0
        excl_cents = 0 if is_eligible else share_cents
        total_eligible_cents += elig_cents
        excluded_deposit_cents += excl_cents
        breakdown.append(
            {
                "account_index": idx,
                "account_kind": kind,
                "balance_cents": bal,
                "term_months": term_months,
                "joint_holders": joint_holders,
                "attributable_share_cents": share_cents,
                "is_eligible": is_eligible,
                "eligible_deposit_cents": elig_cents,
                "excluded_deposit_cents": excl_cents,
                "exclusion_reason": exclusion_reason,
            }
        )

    protected_payout_cents = (
        0
        if not is_scheme_member_bank
        else (
            total_eligible_cents
            if total_eligible_cents <= statutory_limit_cents
            else statutory_limit_cents
        )
    )
    uninsured_excess_cents = (
        total_eligible_cents - protected_payout_cents
        if is_scheme_member_bank
        else total_eligible_cents
    )
    cap_binding = bool(is_scheme_member_bank and total_eligible_cents > statutory_limit_cents)

    return {
        "ok": True,
        "rule_id": "cap581.dps.per_bank_compensation",
        "verification_tier": "tier3_lean4_proved",
        "regime_applied": regime,
        "evaluation_date": d_iso,
        "is_scheme_member_bank": is_scheme_member_bank,
        "statutory_limit_cents": statutory_limit_cents,
        "statutory_limit_hkd": format_hkd(statutory_limit_cents),
        "total_eligible_cents": total_eligible_cents,
        "excluded_deposit_cents": excluded_deposit_cents,
        "protected_payout_cents": protected_payout_cents,
        "protected_payout_hkd": format_hkd(protected_payout_cents),
        "uninsured_excess_cents": uninsured_excess_cents,
        "cap_binding": cap_binding,
        "account_breakdown": breakdown,
        "lean_theorems": [
            "HKRules.Rules.Cap581.DepositProtection.dps_payout_le_statutory_limit",
            "HKRules.Rules.Cap581.DepositProtection.dps_payout_le_eligible_principal",
            "HKRules.Rules.Cap581.DepositProtection.dps_joint_equal_share_conservation",
            "HKRules.Rules.Cap581.DepositProtection.dps_payout_monotone_in_eligible",
            "HKRules.Rules.Cap581.DepositProtection.dps_over_60m_time_deposit_excluded",
            "HKRules.Rules.Cap581.DepositProtection.dps_cutoff_2024_10_01_jump",
        ],
    }


def emit_boundary_grid() -> list[dict[str, Any]]:
    prices_hkd = [
        3_000_000, 4_000_000, 4_200_000, 4_323_780, 4_500_000, 4_600_000, 4_935_480,
        6_000_000, 6_642_860, 9_000_000, 10_080_000, 20_000_000, 21_739_120,
        50_000_000, 100_000_000, 105_000_000, 109_574_470, 110_000_000,
    ]
    rows = []
    for hkd_val in prices_hkd:
        c = hkd_val * 100
        s2 = eval_scale2_post2026(c)
        s3 = eval_scale3_post2026(c)
        rows.append(
            {
                "price_hkd": hkd_val,
                "scale2_2026_hkd": s2 // 100,
                "scale3_or_pre2026_hkd": s3 // 100,
                "delta_2026_hkd": (s2 - s3) // 100,
                "band": describe_scale2_post2026_band(c),
            }
        )
    return rows


# --- ClaimAudit Reconciliation & Scenario Comparison Kernels (HKRules.Kernel.ClaimAudit) ---

CLAIM_AUDIT_DRAFT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Kernel.ClaimAudit.whole_hkd_scale100_exact_iff",
    "HKRules.Kernel.ClaimAudit.unit_separated_additive_drift_sound",
    "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents",
)

CLAIM_AUDIT_COMPARE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Kernel.ClaimAudit.scenario_delta_and_ranking_sound",
    "HKRules.Kernel.ClaimAudit.batch_verification_tier_monotone_le_constituents",
)

_VERIFICATION_TIER_RANK: dict[str, int] = {
    "tier1_official_vectors": 1,
    "tier2_boundary_swept": 2,
    "tier3_lean4_proved": 3,
}

_RANK_TO_VERIFICATION_TIER: dict[int, str] = {
    1: "tier1_official_vectors",
    2: "tier2_boundary_swept",
    3: "tier3_lean4_proved",
}


def min_verification_tier(tiers: list[str]) -> str:
    valid_ranks = [_VERIFICATION_TIER_RANK[t] for t in tiers if t in _VERIFICATION_TIER_RANK]
    if not valid_ranks:
        return "tier1_official_vectors"
    return _RANK_TO_VERIFICATION_TIER[min(valid_ranks)]


def eval_scenario_compare_summary(
    scenario_tiers: list[str],
    metric_series: list[tuple[str, list[tuple[str, int]]]],
) -> dict[str, Any]:
    lowest_tier = min_verification_tier(scenario_tiers)
    comparison_summary: dict[str, dict[str, Any]] = {}
    for ckey, vals in metric_series:
        if len(vals) >= 2:
            min_lbl, min_val = vals[0]
            max_lbl, max_val = vals[0]
            for lbl, val in vals[1:]:
                if val < min_val:
                    min_lbl, min_val = lbl, val
                if val > max_val:
                    max_lbl, max_val = lbl, val
            comparison_summary[ckey] = {
                "min_cents": min_val,
                "max_cents": max_val,
                "spread_cents": max_val - min_val,
                "lowest_label": min_lbl,
                "highest_label": max_lbl,
            }
    return {
        "ok": True,
        "rule_id": "hk_rules.compare",
        "regime_applied": "hk_rules_side_by_side_comparison",
        "verification_tier": lowest_tier,
        "scenarios_compared": len(scenario_tiers),
        "comparison_summary": comparison_summary,
        "lean_theorems": list(CLAIM_AUDIT_COMPARE_LEAN_THEOREMS),
    }


def eval_claim_audit_batch(claims_specs: list[dict[str, Any]]) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    tiers_seen: list[str] = []
    passed_count = 0
    failed_count = 0
    total_abs_drift_cents = 0

    for spec in claims_specs:
        claim_id = str(spec["claim_id"])
        is_cent_field = bool(spec["is_cent_field"])
        claimed_kind = str(spec["claimed_kind"])
        claimed_val = spec["claimed_value"]
        actual_found = bool(spec["actual_found"])
        actual_val = spec.get("actual_value")
        tol = int(spec.get("tolerance_cents", 0))
        value_scale = int(spec.get("value_scale", 1))
        tier = spec.get("verification_tier")
        if isinstance(tier, str) and tier in _VERIFICATION_TIER_RANK:
            tiers_seen.append(tier)

        drift_cents: int | None = None
        drift_units: int | None = None
        if not actual_found:
            status = "field_not_found"
            passed = False
        elif claimed_kind == "bool":
            passed = isinstance(actual_val, bool) and (actual_val is claimed_val)
            status = "pass" if passed else "mismatch"
        elif claimed_kind == "int":
            if isinstance(actual_val, int) and not isinstance(actual_val, bool):
                scaled_claimed = int(claimed_val) * value_scale
                abs_diff = abs(actual_val - scaled_claimed)
                passed = abs_diff <= tol
                status = "pass" if passed else "mismatch"
                if is_cent_field:
                    drift_cents = abs_diff
                    if not passed:
                        total_abs_drift_cents += drift_cents
                else:
                    drift_units = abs_diff
            else:
                passed = False
                status = "mismatch"
        else:
            passed = isinstance(actual_val, str) and (actual_val == claimed_val)
            status = "pass" if passed else "mismatch"

        if passed:
            passed_count += 1
        else:
            failed_count += 1

        finding: dict[str, Any] = {
            "claim_id": claim_id,
            "status": status,
            "passed": passed,
            "verification_tier": tier,
        }
        if drift_cents is not None:
            finding["drift_cents"] = drift_cents
        if drift_units is not None:
            finding["drift_units"] = drift_units
        if value_scale != 1:
            finding["value_scale"] = value_scale
        findings.append(finding)

    lowest_tier = min_verification_tier(tiers_seen)
    return {
        "ok": True,
        "rule_id": "hk_rules.audit_draft",
        "regime_applied": "hk_rules_batch_draft_audit",
        "verification_tier": lowest_tier,
        "claims_checked": len(findings),
        "passed_count": passed_count,
        "failed_count": failed_count,
        "all_passed": failed_count == 0,
        "total_abs_drift_cents": total_abs_drift_cents,
        "findings": findings,
        "lean_theorems": list(CLAIM_AUDIT_DRAFT_LEAN_THEOREMS),
    }
