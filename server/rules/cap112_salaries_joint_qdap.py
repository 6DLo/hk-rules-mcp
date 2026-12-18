"""Cap. 112 s.10(2) / s.12B(2)(b) Married Joint vs. Separate Salaries Tax & Shared HK$60k QDAP+TVC Cap (Tier 3 Lean 4)."""

from __future__ import annotations

from typing import Any

from server.engine import format_hkd
from server.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

FACT_FILE = "facts/ird_salaries_deductions_2026.json"
YEARS_OF_ASSESSMENT: tuple[str, ...] = ("2025/26", "2026/27")
DEFAULT_YEAR_OF_ASSESSMENT = "2026/27"

LEAN_THEOREMS = [
    "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_bounded",
    "HKRules.Rules.IRD.Tax2026.qdap_tvc_shared_cap_monotone",
    "HKRules.Rules.IRD.Tax2026.married_couple_combined_qdap_tvc_le_120k",
    "HKRules.Rules.IRD.Tax2026.optimal_joint_or_separate_le_separate",
    "HKRules.Rules.IRD.Tax2026.joint_net_le_sum_separate_nets",
    "HKRules.Rules.IRD.Tax2026.single_earner_separate_married_allowance_example",
    "HKRules.Rules.IRD.Tax2026.reduced_optimal_le_reduced_separate_and_joint",
]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_salaries_joint_qdap_eval",
        "description": (
            "Proof-carrying Hong Kong Cap. 112 s.10(1)/s.10(2)/s.10(3) & s.12B(2)(b) Married Couple Joint vs. "
            "Separate Salaries Tax election and s.26O/s.26S shared HK$60,000 QDAP + TVC deduction cap evaluator "
            "(Tier 3 Lean 4.36.0 verified). Routes YA 2025/26 (HK$132k/HK$264k) vs. YA 2026/27 (HK$145k/HK$290k) "
            "personal allowances, aggregates unabsorbed spouse deductions under s.12B(2)(b), and prevents "
            "joint-assessment progressive-band / two-tier standard-rate backfire on dual-earner couples. "
            "YA 2025/26 applies the one-off 100% tax reduction capped at HK$3,000 per case (per spouse under "
            "separate assessment, once under joint assessment): *_separate_tax_cents / joint_total_tax_cents are "
            "assessed tax before it; *_payable_cents, optimal_tax_cents, election_savings_cents and the "
            "recommendation are after it."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "year_of_assessment": {
                    "type": "string",
                    "enum": list(YEARS_OF_ASSESSMENT),
                    "description": (
                        "Year of assessment: '2025/26' (HK$132,000 basic / HK$264,000 married) or "
                        "'2026/27' (HK$145,000 basic / HK$290,000 married; default '2026/27')."
                    ),
                },
                "spouse1_gross_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 annual gross employment income in exact HK cents.",
                },
                "spouse1_mpf_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 mandatory MPF contributions paid in HK cents (clamped at HK$18,000; default 0).",
                },
                "spouse1_qdap_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 Qualifying Deferred Annuity Policy premiums in HK cents (shares HK$60,000 cap with TVC; default 0).",
                },
                "spouse1_tvc_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 MPF Tax Deductible Voluntary Contributions in HK cents (shares HK$60,000 cap with QDAP; default 0).",
                },
                "spouse1_other_deductions_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 other allowable concessionary deductions in HK cents (default 0).",
                },
                "spouse1_extra_allowances_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 1 additional personal allowances beyond basic allowance in HK cents (default 0).",
                },
                "spouse2_gross_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 annual gross employment income in exact HK cents.",
                },
                "spouse2_mpf_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 mandatory MPF contributions paid in HK cents (clamped at HK$18,000; default 0).",
                },
                "spouse2_qdap_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 Qualifying Deferred Annuity Policy premiums in HK cents (shares HK$60,000 cap with TVC; default 0).",
                },
                "spouse2_tvc_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 MPF Tax Deductible Voluntary Contributions in HK cents (shares HK$60,000 cap with QDAP; default 0).",
                },
                "spouse2_other_deductions_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 other allowable concessionary deductions in HK cents (default 0).",
                },
                "spouse2_extra_allowances_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Spouse 2 additional personal allowances beyond basic allowance in HK cents (default 0).",
                },
                "spouse_separate_personal_assessment": {
                    "type": "boolean",
                    "description": (
                        "Set true if the spouse with no salaries income elects Personal Assessment separately; "
                        "the earning spouse then cannot claim the married person's allowance under separate "
                        "taxation (default false)."
                    ),
                },
            },
            "required": ["spouse1_gross_income_cents", "spouse2_gross_income_cents"],
        },
    }
]


def _prog_cents(nci: int, bands: list[int], rates: list[int]) -> int:
    tax = 0
    prev = 0
    for upper, rate in zip(bands, rates):
        if nci <= upper:
            return tax + ((nci - prev) * rate) // 100
        tax += ((upper - prev) * rate) // 100
        prev = upper
    return tax + ((nci - prev) * rates[-1]) // 100


def _std_cents(net_inc: int, tier1_ceil: int, tier1_pct: int, tier2_pct: int) -> int:
    if net_inc <= tier1_ceil:
        return (net_inc * tier1_pct) // 100
    return (tier1_ceil * tier1_pct) // 100 + ((net_inc - tier1_ceil) * tier2_pct) // 100


def _one_off_reduction_cents(tax_cents: int, maximum_per_case_cents: int) -> int:
    """100% one-off tax reduction capped per case (per tax bill)."""
    return tax_cents if tax_cents <= maximum_per_case_cents else maximum_per_case_cents


def eval_salaries_joint_qdap(
    *,
    spouse1_gross_income_cents: int,
    spouse2_gross_income_cents: int,
    year_of_assessment: str = DEFAULT_YEAR_OF_ASSESSMENT,
    spouse1_mpf_paid_cents: int = 0,
    spouse1_qdap_cents: int = 0,
    spouse1_tvc_cents: int = 0,
    spouse1_other_deductions_cents: int = 0,
    spouse1_extra_allowances_cents: int = 0,
    spouse2_mpf_paid_cents: int = 0,
    spouse2_qdap_cents: int = 0,
    spouse2_tvc_cents: int = 0,
    spouse2_other_deductions_cents: int = 0,
    spouse2_extra_allowances_cents: int = 0,
    spouse_separate_personal_assessment: bool = False,
) -> dict[str, Any]:
    if year_of_assessment not in YEARS_OF_ASSESSMENT:
        raise ValueError(f"Unsupported year_of_assessment {year_of_assessment!r}; expected one of {YEARS_OF_ASSESSMENT}.")

    vals = (
        spouse1_gross_income_cents,
        spouse1_mpf_paid_cents,
        spouse1_qdap_cents,
        spouse1_tvc_cents,
        spouse1_other_deductions_cents,
        spouse1_extra_allowances_cents,
        spouse2_gross_income_cents,
        spouse2_mpf_paid_cents,
        spouse2_qdap_cents,
        spouse2_tvc_cents,
        spouse2_other_deductions_cents,
        spouse2_extra_allowances_cents,
    )
    if any(v < 0 for v in vals):
        raise ValueError("Salaries Tax income, MPF, QDAP, TVC, deductions, and allowances must be non-negative.")

    schedule = load_fact_json(FACT_FILE)
    mpf_cap_cents = int(schedule["mpf_mandatory_annual_cap_cents"])
    qdap_tvc_shared_cap_cents = int(schedule["qdap_tvc_shared_annual_cap_cents"])
    ya_allowances = schedule["allowances_by_year_of_assessment"][year_of_assessment]
    basic_allowance_cents = int(ya_allowances["basic_allowance_cents"])
    married_allowance_cents = int(ya_allowances["married_persons_allowance_cents"])
    prog_bands = [int(b) for b in schedule["progressive_bands_cents"]]
    prog_rates = [int(r) for r in schedule["progressive_rates_pct"]]
    std_tier1_ceil = int(schedule["standard_rate_tier1_ceiling_cents"])
    std_tier1_pct = int(schedule["standard_rate_tier1_pct"])
    std_tier2_pct = int(schedule["standard_rate_tier2_pct"])
    reduction_entry = schedule.get("one_off_tax_reduction_by_year_of_assessment", {}).get(year_of_assessment)
    reduction_cap_cents = int(reduction_entry["maximum_per_case_cents"]) if reduction_entry else 0

    q1 = min(spouse1_qdap_cents + spouse1_tvc_cents, qdap_tvc_shared_cap_cents)
    q2 = min(spouse2_qdap_cents + spouse2_tvc_cents, qdap_tvc_shared_cap_cents)
    m1 = min(spouse1_mpf_paid_cents, mpf_cap_cents)
    m2 = min(spouse2_mpf_paid_cents, mpf_cap_cents)
    d1 = m1 + q1 + spouse1_other_deductions_cents
    d2 = m2 + q2 + spouse2_other_deductions_cents

    net1 = max(0, spouse1_gross_income_cents - d1)
    net2 = max(0, spouse2_gross_income_cents - d2)

    # Cap. 112 s.29(1)(b) (YA 2018/19+): under separate taxation the earning spouse may claim the married
    # person's allowance when the other spouse has no income chargeable to salaries tax and did not elect
    # personal assessment separately.
    s1_married_alone = spouse2_gross_income_cents == 0 and spouse1_gross_income_cents > 0 and not spouse_separate_personal_assessment
    s2_married_alone = spouse1_gross_income_cents == 0 and spouse2_gross_income_cents > 0 and not spouse_separate_personal_assessment
    allow1 = (married_allowance_cents if s1_married_alone else basic_allowance_cents) + spouse1_extra_allowances_cents
    allow2 = (married_allowance_cents if s2_married_alone else basic_allowance_cents) + spouse2_extra_allowances_cents
    tax1 = min(
        _prog_cents(max(0, net1 - allow1), prog_bands, prog_rates),
        _std_cents(net1, std_tier1_ceil, std_tier1_pct, std_tier2_pct),
    )
    tax2 = min(
        _prog_cents(max(0, net2 - allow2), prog_bands, prog_rates),
        _std_cents(net2, std_tier1_ceil, std_tier1_pct, std_tier2_pct),
    )
    sep_total = tax1 + tax2

    # Cap. 112 s.12B(2)(b): aggregate spouses' assessable incomes before deducting combined allowances/deductions
    joint_net = max(0, (spouse1_gross_income_cents + spouse2_gross_income_cents) - (d1 + d2))
    joint_allow = married_allowance_cents + spouse1_extra_allowances_cents + spouse2_extra_allowances_cents
    joint_prog = _prog_cents(max(0, joint_net - joint_allow), prog_bands, prog_rates)
    joint_std = _std_cents(joint_net, std_tier1_ceil, std_tier1_pct, std_tier2_pct)
    joint_total = min(joint_prog, joint_std)

    # One-off 100% tax reduction capped per case (YA 2025/26: HK$3,000): one case per spouse under
    # separate assessment, a single case for the couple under joint assessment.
    red1 = _one_off_reduction_cents(tax1, reduction_cap_cents)
    red2 = _one_off_reduction_cents(tax2, reduction_cap_cents)
    red_joint = _one_off_reduction_cents(joint_total, reduction_cap_cents)
    sep_payable = (tax1 - red1) + (tax2 - red2)
    joint_payable = joint_total - red_joint

    joint_recommended = joint_payable < sep_payable
    optimal_tax = joint_payable if joint_recommended else sep_payable
    savings = (sep_payable - joint_payable) if joint_recommended else (joint_payable - sep_payable)
    tax_reduction = red_joint if joint_recommended else red1 + red2

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.salaries_tax.joint_qdap_2026",
        "verification_tier": "tier3_lean4_proved",
        "year_of_assessment": year_of_assessment,
        "basic_allowance_cents": basic_allowance_cents,
        "married_allowance_cents": married_allowance_cents,
        "regime_applied": (
            f"Cap. 112 s.10(1)/s.10(2)/s.10(3) & s.12B(2)(b) Married Joint vs. Separate Salaries Tax Election & "
            f"s.26O/s.26S Shared HK$60,000 QDAP + TVC Cap (YA {year_of_assessment})"
        ),
        "spouse1_capped_qdap_tvc_cents": q1,
        "spouse2_capped_qdap_tvc_cents": q2,
        "spouse1_separate_allowance_cents": allow1,
        "spouse2_separate_allowance_cents": allow2,
        "spouse_separate_personal_assessment": spouse_separate_personal_assessment,
        "spouse1_separate_tax_cents": tax1,
        "spouse2_separate_tax_cents": tax2,
        "separate_total_tax_cents": sep_total,
        "separate_total_tax_hkd": format_hkd(sep_total),
        "joint_net_income_cents": joint_net,
        "joint_progressive_tax_cents": joint_prog,
        "joint_standard_tax_cents": joint_std,
        "joint_total_tax_cents": joint_total,
        "joint_total_tax_hkd": format_hkd(joint_total),
        "tax_reduction_maximum_per_case_cents": reduction_cap_cents,
        "spouse1_tax_reduction_cents": red1,
        "spouse2_tax_reduction_cents": red2,
        "joint_tax_reduction_cents": red_joint,
        "separate_total_tax_payable_cents": sep_payable,
        "joint_total_tax_payable_cents": joint_payable,
        "tax_reduction_cents": tax_reduction,
        "optimal_tax_cents": optimal_tax,
        "optimal_tax_hkd": format_hkd(optimal_tax),
        "joint_assessment_recommended": joint_recommended,
        "election_savings_cents": savings,
        "election_savings_hkd": format_hkd(savings),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
        "lean_theorems": list(LEAN_THEOREMS),
    }

    if joint_payable > sep_payable:
        res["stale_weight_warning"] = (
            "Electing joint Salaries Tax assessment under Cap. 112 s.10(2) collapses two separate "
            "2%/6%/10%/14% progressive band ladders and two HK$5,000,000 15% standard-rate tiers "
            "into a single schedule, increasing tax on dual-earner couples."
        )
    elif (spouse1_qdap_cents + spouse1_tvc_cents > qdap_tvc_shared_cap_cents) or (
        spouse2_qdap_cents + spouse2_tvc_cents > qdap_tvc_shared_cap_cents
    ):
        res["stale_weight_warning"] = (
            "Cap. 112 s.26O and s.26S impose a single shared HK$60,000 aggregate ceiling across "
            "QDAP premiums and MPF TVC contributions per taxpayer (not HK$60,000 each)."
        )
    return res


def handle_hk_salaries_joint_qdap_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    return eval_salaries_joint_qdap(
        year_of_assessment=req_enum(
            arguments,
            "year_of_assessment",
            YEARS_OF_ASSESSMENT,
            default=DEFAULT_YEAR_OF_ASSESSMENT,
        ),
        spouse1_gross_income_cents=req_int(arguments, "spouse1_gross_income_cents", min_val=0),
        spouse1_mpf_paid_cents=req_int(arguments, "spouse1_mpf_paid_cents", default=0, min_val=0),
        spouse1_qdap_cents=req_int(arguments, "spouse1_qdap_cents", default=0, min_val=0),
        spouse1_tvc_cents=req_int(arguments, "spouse1_tvc_cents", default=0, min_val=0),
        spouse1_other_deductions_cents=req_int(arguments, "spouse1_other_deductions_cents", default=0, min_val=0),
        spouse1_extra_allowances_cents=req_int(arguments, "spouse1_extra_allowances_cents", default=0, min_val=0),
        spouse2_gross_income_cents=req_int(arguments, "spouse2_gross_income_cents", min_val=0),
        spouse2_mpf_paid_cents=req_int(arguments, "spouse2_mpf_paid_cents", default=0, min_val=0),
        spouse2_qdap_cents=req_int(arguments, "spouse2_qdap_cents", default=0, min_val=0),
        spouse2_tvc_cents=req_int(arguments, "spouse2_tvc_cents", default=0, min_val=0),
        spouse2_other_deductions_cents=req_int(arguments, "spouse2_other_deductions_cents", default=0, min_val=0),
        spouse2_extra_allowances_cents=req_int(arguments, "spouse2_extra_allowances_cents", default=0, min_val=0),
        spouse_separate_personal_assessment=req_bool(arguments, "spouse_separate_personal_assessment", default=False),
    )


HANDLERS = {"hk_salaries_joint_qdap_eval": handle_hk_salaries_joint_qdap_eval}
