"""Cap. 112 ss.20AM-20AY & Sch. 16C (2026 UFR Reform) Hedge Fund, Fund-of-One SAVR & Co-Invest SPE Evaluator."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.engine import format_hkd
from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int

PACK = "funds"
FACT_FILE = "facts/cap112_funds_2026.json"
VEHICLE_TYPES = (
    "collective_investment_scheme",
    "ofc",
    "fund_of_one",
    "pension_or_endowment_or_sovereign",
    "perpetual_qif",
    "proprietary_trading",
)
STATUTORY_CUTOFFS = {"cap112_ufe_savr_reform_2026": "2025-04-01"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_ufe_fund_eval",
        "description": (
            "Deterministic Hong Kong Cap. 112 ss.20AM-20AY (including s.20AMB Specified Assets Value Rule) "
            "and Schedule 16C Unified Fund Exemption (UFR) evaluator under the 9 Dec 2026 Amendment "
            "Ordinance (retroactive from YoA 2025/26). Covers multi-strategy hedge funds, HK$240M SAVR "
            "funds-of-one with proportionate SPE look-through, 15% incidental physical-commodity volume cap, "
            "100% co-investment SPE exemption regardless of equity %, asset-level HK sleeve isolation, "
            "and deferred YoA 2027/28 fund-level substance."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "vehicle_type": {
                    "type": "string",
                    "enum": list(VEHICLE_TYPES),
                    "description": "Fund or trading structure classification under Cap. 112 s.20AM.",
                },
                "investors_have_day_to_day_control": {
                    "type": "boolean",
                    "description": "True if participating investors exercise day-to-day operational control (disqualifies s.20AM fund status).",
                },
                "managed_by_sfo_specified_person": {
                    "type": "boolean",
                    "description": "True if transactions are carried out or arranged in HK by/through an SFC-licensed/registered specified person.",
                },
                "year_of_assessment": {
                    "type": "string",
                    "description": "Hong Kong Year of Assessment in 'YYYY/YY' format (e.g. '2025/26', '2026/27', '2027/28').",
                },
                "direct_sch16c_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Direct Schedule 16C qualifying asset NAV held by the fund at basis-period end in HK cents (default 0).",
                },
                "spe_sch16c_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Gross Schedule 16C qualifying asset NAV held inside underlying SPE(s) in HK cents (default 0).",
                },
                "fund_spe_ownership_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "Fund's beneficial equity percentage in the SPE in basis points (0..10000; default 10000).",
                },
                "prior_2yr_max_savr_nav_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Maximum effective Schedule 16C SAVR NAV across the 2 preceding basis periods in HK cents (default 0).",
                },
                "perpetual_24m_investor_count": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "For 'perpetual_qif': investor count achieved within 24 months after first closing (default 0).",
                },
                "perpetual_24m_external_commitment_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "For 'perpetual_qif': capital commitments from non-originator external investors within 24 months in bps (default 0).",
                },
                "originator_net_proceeds_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                    "description": "For 'perpetual_qif': originator and associates' net proceeds share in bps (must be <= 3000 under Cap. 112 s.20AN(6); default 0).",
                },
                "hk_qualified_employees": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Fund-level average full-time qualified HK employees (enforced from YoA 2027/28; default 0).",
                },
                "hk_annual_opex_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Fund-level annual HK operating expenditure in HK cents (enforced from YoA 2027/28; default 0).",
                },
                "hk_managed_core_sch16c_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "HK-managed core Schedule 16C profits (equities, credit/loans, digital assets, uncapped precious metals, FX/derivatives) in HK cents.",
                },
                "physical_commodity_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "HK-managed non-precious-metal physical commodity trading profits in HK cents (default 0).",
                },
                "physical_commodity_volume_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Gross physical commodity trading volume in HK cents for the 15% incidental test (default 0).",
                },
                "total_commodity_and_deriv_volume_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total physical commodity + commodity futures/derivatives trading volume in HK cents (default 0).",
                },
                "hk_property_trading_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Excluded HK immovable property trading/development profits in HK cents (default 0).",
                },
                "overseas_managed_sleeve_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Non-HK-managed asset sleeve profits in HK cents (isolated without tainting HK sleeves; default 0).",
                },
                "spe_hk_sch16c_profit_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Gross qualifying Schedule 16C profits earned at the Special Purpose Entity (SPE) level in HK cents (default 0).",
                },
                "spe_coinvestors_have_day_to_day_control": {
                    "type": "boolean",
                    "description": "True if SPE co-investors exercise day-to-day operational control over the SPE (default False).",
                },
            },
            "required": [
                "vehicle_type",
                "investors_have_day_to_day_control",
                "managed_by_sfo_specified_person",
                "year_of_assessment",
                "hk_managed_core_sch16c_profit_cents",
            ],
        },
    }
]


def _parse_yoa_year(yoa: Any) -> tuple[int, str]:
    if not isinstance(yoa, str):
        raise ValueError("year_of_assessment must be a string in 'YYYY/YY' format.")
    cleaned = yoa.strip()
    parts = cleaned.split("/")
    if (
        len(parts) != 2
        or len(parts[0]) != 4
        or len(parts[1]) != 2
        or not (parts[0].isascii() and parts[0].isdigit())
        or not (parts[1].isascii() and parts[1].isdigit())
    ):
        raise ValueError(f"Invalid year_of_assessment {yoa!r}; expected 'YYYY/YY' (e.g. '2025/26').")
    y = int(parts[0])
    if y < 2025 or y > 2100 or int(parts[1]) != (y + 1) % 100:
        raise ValueError(f"year_of_assessment {yoa!r} must be >= '2025/26' with matching YY.")
    return y, cleaned


def eval_ufe_fund(
    *,
    vehicle_type: str,
    investors_have_day_to_day_control: bool,
    managed_by_sfo_specified_person: bool,
    year_of_assessment: str,
    hk_managed_core_sch16c_profit_cents: int,
    direct_sch16c_nav_cents: int = 0,
    spe_sch16c_nav_cents: int = 0,
    fund_spe_ownership_bps: int = 10_000,
    prior_2yr_max_savr_nav_cents: int = 0,
    perpetual_24m_investor_count: int = 0,
    perpetual_24m_external_commitment_bps: int = 0,
    originator_net_proceeds_bps: int = 0,
    hk_qualified_employees: int = 0,
    hk_annual_opex_cents: int = 0,
    physical_commodity_profit_cents: int = 0,
    physical_commodity_volume_cents: int = 0,
    total_commodity_and_deriv_volume_cents: int = 0,
    hk_property_trading_profit_cents: int = 0,
    overseas_managed_sleeve_profit_cents: int = 0,
    spe_hk_sch16c_profit_cents: int = 0,
    spe_coinvestors_have_day_to_day_control: bool = False,
) -> dict[str, Any]:
    if vehicle_type not in VEHICLE_TYPES:
        raise ValueError(f"Unsupported vehicle_type: {vehicle_type!r}")
    if (
        not (0 <= fund_spe_ownership_bps <= 10_000)
        or not (0 <= perpetual_24m_external_commitment_bps <= 10_000)
        or not (0 <= originator_net_proceeds_bps <= 10_000)
    ):
        raise ValueError("Basis-point fields must be in 0..10000.")
    if any(
        x < 0
        for x in (
            hk_managed_core_sch16c_profit_cents,
            direct_sch16c_nav_cents,
            spe_sch16c_nav_cents,
            prior_2yr_max_savr_nav_cents,
            perpetual_24m_investor_count,
            hk_qualified_employees,
            hk_annual_opex_cents,
            physical_commodity_profit_cents,
            physical_commodity_volume_cents,
            total_commodity_and_deriv_volume_cents,
            hk_property_trading_profit_cents,
            overseas_managed_sleeve_profit_cents,
            spe_hk_sch16c_profit_cents,
        )
    ):
        raise ValueError("NAV, volume, employee, OPEX, and profit inputs must be non-negative integers.")
    if physical_commodity_volume_cents > total_commodity_and_deriv_volume_cents:
        raise ValueError("physical_commodity_volume_cents cannot exceed total_commodity_and_deriv_volume_cents.")

    yoa_start, yoa_norm = _parse_yoa_year(year_of_assessment)
    schedule = load_fact_json(FACT_FILE)
    savr_min = int(schedule["savr_min_nav_cents"])
    min_emps = int(schedule["substance_min_qualified_hk_employees"])
    min_opex = int(schedule["substance_min_hk_annual_opex_cents"])
    comm_cap_bps = int(schedule["incidental_physical_commodity_volume_cap_bps"])

    savr_current_nav_cents = direct_sch16c_nav_cents + (spe_sch16c_nav_cents * fund_spe_ownership_bps) // 10_000
    savr_effective_nav_cents = max(savr_current_nav_cents, prior_2yr_max_savr_nav_cents)
    savr_passed = savr_effective_nav_cents >= savr_min

    perpetual_qif_passed = (
        perpetual_24m_investor_count >= int(schedule["perpetual_qif_24m_tier1_min_investors"])
        and perpetual_24m_external_commitment_bps > int(schedule["perpetual_qif_24m_tier1_external_commitment_gt_bps"])
        and originator_net_proceeds_bps <= int(schedule["qif_max_originator_net_proceeds_bps"])
    )

    substance_required = yoa_start >= 2027
    substance_passed = (not substance_required) or (
        hk_qualified_employees >= min_emps and hk_annual_opex_cents >= min_opex
    )

    if physical_commodity_profit_cents == 0 and physical_commodity_volume_cents == 0:
        incidental_commodity_15pct_passed = True
    else:
        incidental_commodity_15pct_passed = (
            total_commodity_and_deriv_volume_cents > 0
            and physical_commodity_volume_cents * 10_000 <= total_commodity_and_deriv_volume_cents * comm_cap_bps
        )

    disqualification_reason: str | None = None
    if vehicle_type == "proprietary_trading" or investors_have_day_to_day_control:
        is_valid_fund = False
        is_excepted_fund = False
        disqualification_reason = "not_a_fund_prop_capital_or_day_to_day_control"
    elif vehicle_type == "fund_of_one" and not savr_passed:
        is_valid_fund = False
        is_excepted_fund = False
        disqualification_reason = "fund_of_one_below_240m_savr"
    else:
        is_valid_fund = True
        is_excepted_fund = (
            (vehicle_type == "fund_of_one" and savr_passed)
            or vehicle_type == "pension_or_endowment_or_sovereign"
            or (vehicle_type == "perpetual_qif" and perpetual_qif_passed)
        )
        if not (managed_by_sfo_specified_person or is_excepted_fund):
            disqualification_reason = "neither_sfo_specified_person_nor_excepted_fund"
        elif not substance_passed:
            disqualification_reason = "fund_substance_shortfall_from_2027_28"

    ufe_eligible = disqualification_reason is None

    if ufe_eligible:
        exempt_comm_cents = physical_commodity_profit_cents if incidental_commodity_15pct_passed else 0
        non_exempt_comm_cents = 0 if incidental_commodity_15pct_passed else physical_commodity_profit_cents
        fund_exempt_profit_cents = hk_managed_core_sch16c_profit_cents + exempt_comm_cents
        spe_qualifies = fund_spe_ownership_bps > 0 and not spe_coinvestors_have_day_to_day_control
        spe_exempt_profit_cents = spe_hk_sch16c_profit_cents if spe_qualifies else 0
        non_exempt_spe_cents = 0 if spe_qualifies else spe_hk_sch16c_profit_cents
        non_exempt_profit_cents = (
            non_exempt_comm_cents
            + hk_property_trading_profit_cents
            + overseas_managed_sleeve_profit_cents
            + non_exempt_spe_cents
        )
    else:
        fund_exempt_profit_cents = 0
        spe_exempt_profit_cents = 0
        non_exempt_profit_cents = (
            hk_managed_core_sch16c_profit_cents
            + physical_commodity_profit_cents
            + hk_property_trading_profit_cents
            + overseas_managed_sleeve_profit_cents
            + spe_hk_sch16c_profit_cents
        )

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": "ird.cap112.ufe_2026",
        "verification_tier": "tier3_lean4_proved",
        "lean_theorems": [
            "HKRules.Rules.IRD.Ufe2026.ufe_profit_partition_conservation",
            "HKRules.Rules.IRD.Ufe2026.s20amb_fund_of_one_savr_spe_lookthrough_gate",
            "HKRules.Rules.IRD.Ufe2026.s20an6_perpetual_qif_originator_30pct_cap_enforced",
            "HKRules.Rules.IRD.Ufe2026.ufe_spe_100pct_exemption_without_equity_proration",
            "HKRules.Rules.IRD.Ufe2026.ufe_core_sleeve_isolated_from_commodity_property_overseas",
        ],
        "regime_applied": (
            "Cap. 112 ss.20AM-20AY (s.20AMB HK$240M SAVR) & Schedule 16C Unified Fund Exemption "
            "(9 Dec 2026 Amendment Ordinance, retroactive from YoA 2025/26; 100% SPE exemption; "
            "fund-level substance from YoA 2027/28)"
        ),
        "vehicle_type": vehicle_type,
        "year_of_assessment": yoa_norm,
        "is_valid_fund": is_valid_fund,
        "is_excepted_fund": is_excepted_fund,
        "savr_effective_nav_cents": savr_effective_nav_cents,
        "savr_passed": savr_passed,
        "substance_required": substance_required,
        "substance_passed": substance_passed,
        "incidental_commodity_15pct_passed": incidental_commodity_15pct_passed,
        "ufe_eligible": ufe_eligible,
        "fund_exempt_profit_cents": fund_exempt_profit_cents,
        "fund_exempt_profit_hkd": format_hkd(fund_exempt_profit_cents),
        "spe_exempt_profit_cents": spe_exempt_profit_cents,
        "spe_exempt_profit_hkd": format_hkd(spe_exempt_profit_cents),
        "non_exempt_profit_cents": non_exempt_profit_cents,
        "disqualification_reason": disqualification_reason,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }

    if ufe_eligible and vehicle_type == "fund_of_one":
        res["stale_weight_warning"] = (
            "Under 2026 Cap. 112 s.20AM & s.20AMB, passive single-investor funds-of-one qualify "
            "for UFR via the HK$240M Schedule 16C SAVR test (including proportionate SPE look-through) "
            "even without CIS pooling or an SFC-licensed specified person."
        )
    elif ufe_eligible and spe_exempt_profit_cents > 0 and fund_spe_ownership_bps < 10_000:
        res["stale_weight_warning"] = (
            "9 Dec 2026 Cap. 112 amendments abolished percentage-proportional SPE pro-rating: "
            "qualifying SPEs receive 100% Profits Tax exemption regardless of the fund's equity %."
        )
    elif ufe_eligible and not incidental_commodity_15pct_passed:
        res["stale_weight_warning"] = (
            "Non-precious-metal physical commodities exceeding 15% of total commodity + derivative "
            "trading volume lose Schedule 16C eligibility on the commodity slice without tainting core sleeves."
        )
    return res


def handle_hk_ufe_fund_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    v_type = req_enum(arguments, "vehicle_type", VEHICLE_TYPES)
    if arguments.get("investors_have_day_to_day_control") is None or arguments.get("managed_by_sfo_specified_person") is None:
        raise ValueError("Missing required boolean fields: 'investors_have_day_to_day_control' and 'managed_by_sfo_specified_person'.")
    inv_ctrl = req_bool(arguments, "investors_have_day_to_day_control", default=False)
    sfo_mgr = req_bool(arguments, "managed_by_sfo_specified_person", default=False)
    _, yoa_str = _parse_yoa_year(arguments.get("year_of_assessment"))
    core_prof = req_int(arguments, "hk_managed_core_sch16c_profit_cents", min_val=0)
    return eval_ufe_fund(
        vehicle_type=v_type,
        investors_have_day_to_day_control=inv_ctrl,
        managed_by_sfo_specified_person=sfo_mgr,
        year_of_assessment=yoa_str,
        hk_managed_core_sch16c_profit_cents=core_prof,
        direct_sch16c_nav_cents=req_int(arguments, "direct_sch16c_nav_cents", default=0, min_val=0),
        spe_sch16c_nav_cents=req_int(arguments, "spe_sch16c_nav_cents", default=0, min_val=0),
        fund_spe_ownership_bps=req_int(arguments, "fund_spe_ownership_bps", default=10_000, min_val=0, max_val=10_000),
        prior_2yr_max_savr_nav_cents=req_int(arguments, "prior_2yr_max_savr_nav_cents", default=0, min_val=0),
        perpetual_24m_investor_count=req_int(arguments, "perpetual_24m_investor_count", default=0, min_val=0),
        perpetual_24m_external_commitment_bps=req_int(
            arguments, "perpetual_24m_external_commitment_bps", default=0, min_val=0, max_val=10_000
        ),
        originator_net_proceeds_bps=req_int(
            arguments, "originator_net_proceeds_bps", default=0, min_val=0, max_val=10_000
        ),
        hk_qualified_employees=req_int(arguments, "hk_qualified_employees", default=0, min_val=0),
        hk_annual_opex_cents=req_int(arguments, "hk_annual_opex_cents", default=0, min_val=0),
        physical_commodity_profit_cents=req_int(arguments, "physical_commodity_profit_cents", default=0, min_val=0),
        physical_commodity_volume_cents=req_int(arguments, "physical_commodity_volume_cents", default=0, min_val=0),
        total_commodity_and_deriv_volume_cents=req_int(
            arguments, "total_commodity_and_deriv_volume_cents", default=0, min_val=0
        ),
        hk_property_trading_profit_cents=req_int(arguments, "hk_property_trading_profit_cents", default=0, min_val=0),
        overseas_managed_sleeve_profit_cents=req_int(
            arguments, "overseas_managed_sleeve_profit_cents", default=0, min_val=0
        ),
        spe_hk_sch16c_profit_cents=req_int(arguments, "spe_hk_sch16c_profit_cents", default=0, min_val=0),
        spe_coinvestors_have_day_to_day_control=req_bool(
            arguments, "spe_coinvestors_have_day_to_day_control", default=False
        ),
    )


HANDLERS = {"hk_ufe_fund_eval": handle_hk_ufe_fund_eval}
