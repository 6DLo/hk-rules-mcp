"""HK + Mainland China + Singapore DTA Withholding, Beneficial Ownership & FSIE/s.13(8) Corridor (?packs=accounting)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp import engine
from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "accounting"
FACT_FILE = "facts/corridor_dta_wht_bo.json"
RULE_ID = "corridor.hk_cn_sg.dta_wht_beneficial_ownership"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Corridor.DtaWhtBo.hk_sg_no_comprehensive_dta",
    "HKRules.Rules.Corridor.DtaWhtBo.beneficial_owner_no_dta_false",
    "HKRules.Rules.Corridor.DtaWhtBo.pn9_art4_dividend_only_and_post_commencement",
    "HKRules.Rules.Corridor.DtaWhtBo.pn9_art3_lookthrough_dividend_only",
    "HKRules.Rules.Corridor.DtaWhtBo.cn_dividend_treaty_cap_25pct_12m_cliff",
    "HKRules.Rules.Corridor.DtaWhtBo.cn_hk_aircraft_fourth_protocol_cliff",
    "HKRules.Rules.Corridor.DtaWhtBo.effective_source_wht_le_domestic",
    "HKRules.Rules.Corridor.DtaWhtBo.hk_s21a_deemed_profit_rate_exact",
    "HKRules.Rules.Corridor.DtaWhtBo.sg_s13_8_royalty_never_exempt_when_remitted",
    "HKRules.Rules.Corridor.DtaWhtBo.sg_s13_8_dividend_exempt_iff",
    "HKRules.Rules.Corridor.DtaWhtBo.hk_fsie_dividend_switchover_low_headline",
    "HKRules.Rules.Corridor.DtaWhtBo.hk_fsie_marketing_ip_no_nexus_exemption",
    "HKRules.Rules.Corridor.DtaWhtBo.hk_non_ip_leasing_hk_sourced_overrides_fsie",
    "HKRules.Rules.Corridor.DtaWhtBo.leg_total_leakage_le_gross_and_conservation",
    "HKRules.Rules.Corridor.DtaWhtBo.corridor_min_max_and_advantage_exact",
    "HKRules.Rules.Corridor.DtaWhtBo.corridor_schedule_coverage_stepdown_honesty",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cn_hk_dta_fourth_protocol_aircraft_ship_5pct": "2015-12-29",
    "cn_sat_pn9_beneficial_ownership_commencement": "2018-04-01",
    "hk_fsie_part4aa_dividend_commencement": "2023-01-01",
}

MAX_CENTS_BOUND = 10**16
JURISDICTIONS = ("CN", "HK", "SG")
INCOME_TYPES = ("dividend", "royalty")
ROYALTY_CATEGORIES = (
    "general_ip",
    "industrial_commercial_scientific_equipment",
    "aircraft_or_ship_leasing",
)
APPLICANT_TYPES = (
    "unlisted_company",
    "listed_company",
    "government_or_sovereign",
    "individual",
)

_ROUTE_ALLOWED_KEYS = frozenset(
    {
        "applicant_type",
        "has_tax_residence_certificate",
        "passes_principal_purpose_test",
        "direct_equity_holding_bps",
        "continuous_holding_months_prior",
        "has_substantive_operating_activities",
        "obligated_to_distribute_50pct_within_12m",
        "wholly_owned_by_same_jurisdiction_listed_or_gov",
        "same_jurisdiction_100pct_bo_parent",
        "qualified_same_or_lower_treaty_100pct_bo_parent",
        "remitted_or_received_in_destination",
        "is_mne_entity",
        "meets_fsie_economic_substance",
        "ip_nexus_qualified_ratio_bps",
        "is_marketing_or_trademark_ip",
        "leasing_profits_hk_sourced",
        "hk_two_tier_elected",
    }
)

_TOP_ALLOWED_KEYS = frozenset(
    {
        "payment_date",
        "source_jurisdiction",
        "income_type",
        "gross_payment_cents",
        "royalty_category",
        "hk_payer_associated_with_recipient",
        "hk_ip_previously_owned_in_hk",
        "hk_non_resident_two_tier_elected",
        "source_headline_cit_rate_bps",
        "underlying_profits_subject_to_tax",
        "hk_route",
        "sg_route",
        "cn_route",
    }
)

_ROUTE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "applicant_type": {
            "type": "string",
            "enum": list(APPLICANT_TYPES),
            "default": "unlisted_company",
        },
        "has_tax_residence_certificate": {"type": "boolean", "default": True},
        "passes_principal_purpose_test": {"type": "boolean", "default": True},
        "direct_equity_holding_bps": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10000,
            "default": 10000,
        },
        "continuous_holding_months_prior": {
            "type": "integer",
            "minimum": 0,
            "maximum": 1200,
            "default": 12,
        },
        "has_substantive_operating_activities": {"type": "boolean", "default": True},
        "obligated_to_distribute_50pct_within_12m": {"type": "boolean", "default": False},
        "wholly_owned_by_same_jurisdiction_listed_or_gov": {"type": "boolean", "default": False},
        "same_jurisdiction_100pct_bo_parent": {"type": "boolean", "default": False},
        "qualified_same_or_lower_treaty_100pct_bo_parent": {"type": "boolean", "default": False},
        "remitted_or_received_in_destination": {"type": "boolean", "default": True},
        "is_mne_entity": {"type": "boolean", "default": True},
        "meets_fsie_economic_substance": {"type": "boolean", "default": True},
        "ip_nexus_qualified_ratio_bps": {
            "type": "integer",
            "minimum": 0,
            "maximum": 10000,
            "default": 10000,
        },
        "is_marketing_or_trademark_ip": {"type": "boolean", "default": False},
        "leasing_profits_hk_sourced": {"type": "boolean", "default": False},
        "hk_two_tier_elected": {"type": "boolean", "default": False},
    },
    "additionalProperties": False,
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_corridor_dta_wht_eval",
        "description": (
            "Evaluates cross-border dividend and royalty withholding tax (WHT), SAT Public Notice "
            "[2018] No. 9 beneficial ownership (dividend-only listed safe harbour & look-through vs "
            "royalty substance), 12-month continuous >=25% equity gates, and destination inbound tax "
            "(HK Cap. 112 Part 4 Div. 3A FSIE participation exemption / <15% switch-over & OECD IP nexus vs "
            "Singapore ITA s. 13(8) foreign-dividend exemption & 17% royalty exclusion) across Hong Kong "
            "(delegating HK profits/s. 21A tax directly to Tier-3 Cap. 112 engine), Mainland China, and "
            "Singapore (enforcing the absence of any HK-Singapore Comprehensive DTA)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payment_date": {
                    "type": "string",
                    "description": "YYYY-MM-DD payment or dividend entitlement date (>= 2008-01-01).",
                },
                "source_jurisdiction": {
                    "type": "string",
                    "enum": list(JURISDICTIONS),
                    "description": "Payer source jurisdiction: 'CN', 'HK', or 'SG'.",
                },
                "income_type": {
                    "type": "string",
                    "enum": list(INCOME_TYPES),
                    "description": "'dividend' or 'royalty'.",
                },
                "gross_payment_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_CENTS_BOUND,
                    "description": "Gross dividend or royalty payment in exact integer cents.",
                },
                "royalty_category": {
                    "type": "string",
                    "enum": list(ROYALTY_CATEGORIES),
                    "default": "general_ip",
                    "description": "Royalty asset class when income_type == 'royalty'.",
                },
                "hk_payer_associated_with_recipient": {"type": "boolean", "default": False},
                "hk_ip_previously_owned_in_hk": {"type": "boolean", "default": False},
                "hk_non_resident_two_tier_elected": {"type": "boolean", "default": False},
                "source_headline_cit_rate_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 10000,
                },
                "underlying_profits_subject_to_tax": {"type": "boolean", "default": True},
                "hk_route": _ROUTE_SCHEMA,
                "sg_route": _ROUTE_SCHEMA,
                "cn_route": _ROUTE_SCHEMA,
            },
            "required": [
                "payment_date",
                "source_jurisdiction",
                "income_type",
                "gross_payment_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def _pair_key(a: str, b: str) -> str:
    lo, hi = sorted((a, b))
    return f"{lo}_{hi}"


def _evaluate_beneficial_ownership(
    *,
    source: str,
    income_type: str,
    pay_iso: str,
    route_cfg: dict[str, Any],
    comprehensive_dta: bool,
    domestic_wht_cents: int,
    params: dict[str, Any],
) -> tuple[bool, str]:
    if not comprehensive_dta:
        return False, "no_comprehensive_dta"
    if domestic_wht_cents == 0 and source in ("HK", "SG") and income_type == "dividend":
        return True, "not_required_zero_domestic_wht"

    app_type = route_cfg["applicant_type"]
    has_sub = route_cfg["has_substantive_operating_activities"]
    conduit_50 = route_cfg["obligated_to_distribute_50pct_within_12m"]
    wholly_listed_gov = route_cfg["wholly_owned_by_same_jurisdiction_listed_or_gov"]
    same_jur_bo = route_cfg["same_jurisdiction_100pct_bo_parent"]
    same_rate_bo = route_cfg["qualified_same_or_lower_treaty_100pct_bo_parent"]

    pn9_active = pay_iso >= str(params["cn_domestic"]["sat_pn9_commencement_date"])

    # SAT Public Notice [2018] No. 9 Art. 4 Safe Harbour applies strictly to dividends (never royalties)
    if income_type == "dividend" and pn9_active and source == "CN":
        if app_type in ("listed_company", "government_or_sovereign", "individual") or wholly_listed_gov:
            return True, "pn9_art4_dividend_safe_harbour"

    if has_sub and not conduit_50:
        return True, "substantive_operations"

    # SAT Public Notice [2018] No. 9 Art. 3 Look-Through applies strictly to dividends
    # (decoupled from Art. 10(2)(a) 25%/12m rate gate, which decides 5% vs 10% below).
    if income_type == "dividend" and pn9_active and source == "CN":
        if same_jur_bo:
            return True, "pn9_art3_same_jurisdiction_lookthrough"
        if same_rate_bo:
            return True, "pn9_art3_same_or_lower_treaty_lookthrough"

    return False, "failed_conduit_or_no_substance"


def _parse_route_args(raw: Any, field_name: str) -> dict[str, Any]:
    if raw is None:
        d: dict[str, Any] = {}
    elif not isinstance(raw, dict):
        raise ValueError(f"Field {field_name!r} must be a JSON object.")
    else:
        unknown = set(raw.keys()) - _ROUTE_ALLOWED_KEYS
        if unknown:
            raise ValueError(f"Unknown field(s) in {field_name}: {sorted(unknown)}")
        for k in _ROUTE_ALLOWED_KEYS:
            if k in raw and raw[k] is None:
                raise ValueError(f"Field '{field_name}.{k}' cannot be null.")
        d = raw

    return {
        "applicant_type": req_enum(d, "applicant_type", APPLICANT_TYPES, default="unlisted_company"),
        "has_tax_residence_certificate": req_bool(d, "has_tax_residence_certificate", default=True),
        "passes_principal_purpose_test": req_bool(d, "passes_principal_purpose_test", default=True),
        "direct_equity_holding_bps": req_int(d, "direct_equity_holding_bps", default=10_000, min_val=0, max_val=10_000),
        "continuous_holding_months_prior": req_int(d, "continuous_holding_months_prior", default=12, min_val=0, max_val=1_200),
        "has_substantive_operating_activities": req_bool(d, "has_substantive_operating_activities", default=True),
        "obligated_to_distribute_50pct_within_12m": req_bool(d, "obligated_to_distribute_50pct_within_12m", default=False),
        "wholly_owned_by_same_jurisdiction_listed_or_gov": req_bool(d, "wholly_owned_by_same_jurisdiction_listed_or_gov", default=False),
        "same_jurisdiction_100pct_bo_parent": req_bool(d, "same_jurisdiction_100pct_bo_parent", default=False),
        "qualified_same_or_lower_treaty_100pct_bo_parent": req_bool(d, "qualified_same_or_lower_treaty_100pct_bo_parent", default=False),
        "remitted_or_received_in_destination": req_bool(d, "remitted_or_received_in_destination", default=True),
        "is_mne_entity": req_bool(d, "is_mne_entity", default=True),
        "meets_fsie_economic_substance": req_bool(d, "meets_fsie_economic_substance", default=True),
        "ip_nexus_qualified_ratio_bps": req_int(d, "ip_nexus_qualified_ratio_bps", default=10_000, min_val=0, max_val=10_000),
        "is_marketing_or_trademark_ip": req_bool(d, "is_marketing_or_trademark_ip", default=False),
        "leasing_profits_hk_sourced": req_bool(d, "leasing_profits_hk_sourced", default=False),
        "hk_two_tier_elected": req_bool(d, "hk_two_tier_elected", default=False),
    }


def _eval_route_leg(
    *,
    source: str,
    recipient: str,
    pay_iso: str,
    income_type: str,
    gross_cents: int,
    royalty_cat: str,
    hk_assoc: bool,
    hk_prev_ip: bool,
    hk_nr_two_tier: bool,
    source_headline_bps: int,
    subject_to_tax: bool,
    route_cfg: dict[str, Any],
    params: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    bps_denom = int(params["bps_denominator"])
    pkey = _pair_key(source, recipient)
    tcfg = params["treaty_pairs"][pkey]
    comprehensive_dta = bool(tcfg["comprehensive_dta_in_force"])

    hk_engine_receipt: dict[str, Any] | None = None

    # 1. Source domestic WHT (delegating HK outbound s. 21A royalties directly to Tier-3 engine.eval_tax)
    if source == "CN":
        dom_rate_bps = int(
            params["cn_domestic"]["statutory_non_resident_dividend_wht_bps"]
            if income_type == "dividend"
            else params["cn_domestic"]["statutory_non_resident_royalty_wht_bps"]
        )
        dom_wht_cents = (gross_cents * dom_rate_bps) // bps_denom
        hk_deemed_bps = None
    elif source == "SG":
        dom_rate_bps = int(
            params["sg_domestic"]["outbound_one_tier_dividend_wht_bps"]
            if income_type == "dividend"
            else params["sg_domestic"]["outbound_final_royalty_wht_bps"]
        )
        dom_wht_cents = (gross_cents * dom_rate_bps) // bps_denom
        hk_deemed_bps = None
    else:
        # source == "HK"
        if income_type == "dividend":
            dom_rate_bps = int(params["hk_domestic"]["outbound_dividend_wht_bps"])
            dom_wht_cents = 0
            hk_deemed_bps = 0
            hk_engine_receipt = engine.eval_tax("profits", 0, two_tier=hk_nr_two_tier)
        else:
            s21a_100 = hk_assoc and hk_prev_ip
            hk_deemed_bps = int(
                params["hk_domestic"]["s21a_associated_hk_origin_ip_deemed_profit_bps"]
                if s21a_100
                else params["hk_domestic"]["s21a_standard_deemed_profit_bps"]
            )
            deemed_profits_cents = (gross_cents * hk_deemed_bps) // bps_denom
            hk_engine_receipt = engine.eval_tax("profits", deemed_profits_cents, two_tier=hk_nr_two_tier)
            dom_wht_cents = int(hk_engine_receipt["tax_payable_cents"])
            init_rate_bps = 825 if hk_nr_two_tier else 1650
            dom_rate_bps = (
                (dom_wht_cents * bps_denom) // gross_cents
                if gross_cents > 0
                else (init_rate_bps * hk_deemed_bps) // bps_denom
            )

    # 2. Beneficial ownership & treaty cap
    bo_ok, bo_basis = _evaluate_beneficial_ownership(
        source=source,
        income_type=income_type,
        pay_iso=pay_iso,
        route_cfg=route_cfg,
        comprehensive_dta=comprehensive_dta,
        domestic_wht_cents=dom_wht_cents,
        params=params,
    )
    treaty_gates_ok = (
        comprehensive_dta
        and route_cfg["has_tax_residence_certificate"]
        and route_cfg["passes_principal_purpose_test"]
        and bo_ok
    )

    treaty_cap_bps: int | None = None
    if treaty_gates_ok:
        if income_type == "dividend":
            is_corp = route_cfg["applicant_type"] != "individual"
            qualifies_25_12 = (
                is_corp
                and route_cfg["direct_equity_holding_bps"] >= int(params["cn_domestic"]["dta_reduced_dividend_min_direct_equity_bps"])
                and route_cfg["continuous_holding_months_prior"] >= int(params["cn_domestic"]["dta_reduced_dividend_min_continuous_months"])
            )
            treaty_cap_bps = int(
                tcfg["dividend_qualifying_25pct_12m_bps"]
                if qualifies_25_12
                else tcfg["dividend_portfolio_bps"]
            )
        else:
            if royalty_cat == "aircraft_or_ship_leasing":
                if pkey == "CN_HK" and pay_iso < str(tcfg["fourth_protocol_effective_date"]):
                    treaty_cap_bps = int(tcfg["royalty_general_ip_bps"])
                else:
                    treaty_cap_bps = int(tcfg["royalty_aircraft_ship_leasing_bps"])
            elif royalty_cat == "industrial_commercial_scientific_equipment":
                treaty_cap_bps = int(tcfg["royalty_ics_equipment_bps"])
            else:
                treaty_cap_bps = int(tcfg["royalty_general_ip_bps"])

    if treaty_cap_bps is not None:
        treaty_cap_cents = (gross_cents * treaty_cap_bps) // bps_denom
        eff_source_wht_cents = min(dom_wht_cents, treaty_cap_cents)
        treaty_relief_applied = eff_source_wht_cents < dom_wht_cents
    else:
        eff_source_wht_cents = dom_wht_cents
        treaty_relief_applied = False

    eff_source_wht_bps = (
        (eff_source_wht_cents * bps_denom) // gross_cents
        if gross_cents > 0
        else (treaty_cap_bps if (treaty_cap_bps is not None and treaty_cap_bps < dom_rate_bps) else dom_rate_bps)
    )

    # 3. Inbound destination tax in recipient jurisdiction
    remitted = route_cfg["remitted_or_received_in_destination"]
    hk_taxable_cents: int | None = None
    hk_credited_wht_cents: int | None = None
    if recipient == "HK":
        hk_two_tier = route_cfg["hk_two_tier_elected"]
        fsie_active = pay_iso >= str(params["hk_domestic"]["fsie_commencement_date"])
        raw_wht_credit = 0

        # Non-IP leasing royalties fall outside Part 4 Div. 3A FSIE; HK-sourced leasing profits are taxable
        # under Cap. 112 s. 14 regardless of FSIE commencement, remittance, or MNE status.
        if income_type == "royalty" and royalty_cat != "general_ip":
            if route_cfg["leasing_profits_hk_sourced"]:
                dest_exempt = False
                hk_taxable_cents = gross_cents
                if comprehensive_dta:
                    dest_basis = "hk_sourced_leasing_profits_tax_with_ftc"
                    raw_wht_credit = eff_source_wht_cents
                else:
                    dest_basis = "hk_sourced_leasing_profits_tax_no_sg_ftc"
                    raw_wht_credit = 0
            else:
                dest_exempt = True
                dest_basis = "outside_fsie_scope_source_rules"
                hk_taxable_cents = 0
        elif not fsie_active:
            dest_exempt = True
            dest_basis = "pre_2023_territorial_offshore"
            hk_taxable_cents = 0
        elif not remitted:
            dest_exempt = True
            dest_basis = "not_received_in_hk"
            hk_taxable_cents = 0
        elif not route_cfg["is_mne_entity"]:
            dest_exempt = True
            dest_basis = "non_mne_territorial_offshore"
            hk_taxable_cents = 0
        elif income_type == "dividend":
            if route_cfg["meets_fsie_economic_substance"]:
                dest_exempt = True
                dest_basis = "fsie_economic_substance"
                hk_taxable_cents = 0
            elif (
                route_cfg["direct_equity_holding_bps"] >= int(params["hk_domestic"]["fsie_participation_min_equity_bps"])
                and route_cfg["continuous_holding_months_prior"] >= int(params["hk_domestic"]["fsie_participation_min_holding_months"])
            ):
                if source_headline_bps < int(params["hk_domestic"]["fsie_switchover_min_headline_cit_bps"]):
                    dest_exempt = False
                    dest_basis = "fsie_s15o_low_headline_tax_switchover_ftc"
                    hk_taxable_cents = gross_cents
                    raw_wht_credit = eff_source_wht_cents
                elif not subject_to_tax:
                    dest_exempt = False
                    dest_basis = "fsie_s15o_subject_to_tax_failed_ftc"
                    hk_taxable_cents = gross_cents
                    raw_wht_credit = eff_source_wht_cents
                else:
                    dest_exempt = True
                    dest_basis = "fsie_s15n_participation_exemption"
                    hk_taxable_cents = 0
            else:
                dest_exempt = False
                dest_basis = "fsie_taxable_no_substance_or_participation_ftc"
                hk_taxable_cents = gross_cents
                raw_wht_credit = eff_source_wht_cents
        else:
            # Foreign general-IP royalty received in HK by an MNE entity under Part 4 Div. 3A FSIE
            exempt_ratio_bps = 0 if route_cfg["is_marketing_or_trademark_ip"] else route_cfg["ip_nexus_qualified_ratio_bps"]
            exempt_cents = (gross_cents * exempt_ratio_bps) // bps_denom
            taxable_cents = gross_cents - exempt_cents
            if taxable_cents == 0:
                dest_exempt = True
                dest_basis = "fsie_oecd_ip_nexus_100pct_exempt"
                hk_taxable_cents = 0
            else:
                dest_exempt = False
                dest_basis = (
                    "fsie_marketing_ip_excluded_from_nexus_ftc"
                    if route_cfg["is_marketing_or_trademark_ip"]
                    else "fsie_partial_or_zero_ip_nexus_ftc"
                )
                hk_taxable_cents = taxable_cents
                raw_wht_credit = (eff_source_wht_cents * taxable_cents) // gross_cents if gross_cents > 0 else 0

        hk_engine_receipt = engine.eval_tax("profits", hk_taxable_cents, two_tier=hk_two_tier)
        if hk_taxable_cents == 0:
            hk_credited_wht_cents = 0
            dest_tax_cents = 0
        else:
            hk_tax_on_taxable_cents = int(hk_engine_receipt["tax_payable_cents"])
            hk_credited_wht_cents = min(hk_tax_on_taxable_cents, raw_wht_credit)
            dest_tax_cents = hk_tax_on_taxable_cents - hk_credited_wht_cents
    elif recipient == "SG":
        sg_cit_bps = int(params["sg_domestic"]["prevailing_corporate_tax_rate_bps"])
        if not remitted:
            dest_exempt = True
            dest_basis = "unremitted_offshore_income"
            dest_tax_cents = 0
        elif income_type == "dividend":
            if (
                source_headline_bps >= int(params["sg_domestic"]["s13_8_min_foreign_headline_cit_bps"])
                and subject_to_tax
            ):
                dest_exempt = True
                dest_basis = "ita_s13_8_foreign_dividend_exemption"
                dest_tax_cents = 0
            else:
                dest_exempt = False
                dest_basis = "ita_s13_8_failed_taxable_17pct_with_ftc"
                sg_gross_tax = (gross_cents * sg_cit_bps) // bps_denom
                dest_tax_cents = max(0, sg_gross_tax - eff_source_wht_cents)
        else:
            # Foreign royalties are NOT covered by Singapore ITA s. 13(8)
            dest_exempt = False
            dest_basis = "ita_royalty_outside_s13_8_taxable_17pct_with_ftc"
            sg_gross_tax = (gross_cents * sg_cit_bps) // bps_denom
            dest_tax_cents = max(0, sg_gross_tax - eff_source_wht_cents)
    else:
        # recipient == "CN": PRC resident enterprise worldwide 25% CIT with Art. 23 direct foreign WHT credit
        cn_cit_bps = int(params["cn_domestic"]["inbound_resident_cit_rate_bps"])
        dest_exempt = False
        dest_basis = "prc_eit_art23_worldwide_25pct_direct_wht_credit"
        cn_gross_tax = (gross_cents * cn_cit_bps) // bps_denom
        dest_tax_cents = max(0, cn_gross_tax - eff_source_wht_cents)

    total_leakage = eff_source_wht_cents + dest_tax_cents
    net_after_all = gross_cents - total_leakage

    leg_receipt: dict[str, Any] = {
        "source_jurisdiction": source,
        "recipient_jurisdiction": recipient,
        "treaty_pair": pkey,
        "treaty_instrument": tcfg["instrument"],
        "verification_tier": VERIFICATION_TIER,
        "comprehensive_dta_in_force": comprehensive_dta,
        "beneficial_owner_qualified": bo_ok,
        "beneficial_owner_basis": bo_basis,
        "treaty_gates_satisfied": treaty_gates_ok,
        "treaty_relief_applied": treaty_relief_applied,
        "domestic_source_wht_floor_bps": dom_rate_bps,
        "domestic_source_wht_cents": dom_wht_cents,
        "treaty_cap_rate_bps": treaty_cap_bps,
        "effective_source_wht_floor_bps": eff_source_wht_bps,
        "effective_source_wht_cents": eff_source_wht_cents,
        "destination_inbound_exempt": dest_exempt,
        "destination_exemption_basis": dest_basis,
        "destination_residual_tax_cents": dest_tax_cents,
        "total_corridor_tax_leakage_cents": total_leakage,
        "net_after_all_tax_cents": net_after_all,
    }
    if hk_deemed_bps is not None:
        leg_receipt["hk_s21a_deemed_assessable_profit_bps"] = hk_deemed_bps
    if recipient == "HK":
        leg_receipt["taxable_cents"] = hk_taxable_cents
        leg_receipt["credited_wht_cents"] = hk_credited_wht_cents
    return leg_receipt, hk_engine_receipt


def handle_hk_corridor_dta_wht_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")
    unknown_top = set(arguments.keys()) - _TOP_ALLOWED_KEYS
    if unknown_top:
        raise ValueError(f"Unknown top-level field(s): {sorted(unknown_top)}")
    for k in _TOP_ALLOWED_KEYS:
        if k in arguments and arguments[k] is None:
            raise ValueError(f"Field {k!r} cannot be null.")

    if "payment_date" not in arguments:
        raise ValueError("Missing required string field: payment_date")
    pay_dt = req_iso_date(arguments["payment_date"], "payment_date")
    pay_iso = pay_dt.isoformat()

    params = load_fact_json(FACT_FILE)
    min_date = str(params["min_supported_payment_date"])
    if pay_iso < min_date:
        raise ValueError(
            f"payment_date {pay_iso!r} precedes supported PRC EIT / modern DTA baseline ({min_date})."
        )

    source = req_enum(arguments, "source_jurisdiction", JURISDICTIONS)
    income_type = req_enum(arguments, "income_type", INCOME_TYPES)
    gross_cents = req_int(arguments, "gross_payment_cents", min_val=0, max_val=MAX_CENTS_BOUND)
    royalty_cat = req_enum(arguments, "royalty_category", ROYALTY_CATEGORIES, default="general_ip")

    hk_assoc = req_bool(arguments, "hk_payer_associated_with_recipient", default=False)
    hk_prev_ip = req_bool(arguments, "hk_ip_previously_owned_in_hk", default=False)
    hk_nr_two_tier = req_bool(arguments, "hk_non_resident_two_tier_elected", default=False)

    default_headline = int(params["default_headline_cit_rate_bps"][source])
    source_headline_bps = req_int(
        arguments,
        "source_headline_cit_rate_bps",
        default=default_headline,
        min_val=0,
        max_val=10_000,
    )
    subject_to_tax = req_bool(arguments, "underlying_profits_subject_to_tax", default=True)

    route_cfgs = {
        "HK": _parse_route_args(arguments.get("hk_route"), "hk_route"),
        "SG": _parse_route_args(arguments.get("sg_route"), "sg_route"),
        "CN": _parse_route_args(arguments.get("cn_route"), "cn_route"),
    }

    target_recipients = [j for j in ("HK", "SG", "CN") if j != source]
    per_jurisdiction: dict[str, dict[str, Any]] = {}
    hk_domestic_tier3_receipt: dict[str, Any] | None = None

    for rec in target_recipients:
        leg_res, hk_sub = _eval_route_leg(
            source=source,
            recipient=rec,
            pay_iso=pay_iso,
            income_type=income_type,
            gross_cents=gross_cents,
            royalty_cat=royalty_cat,
            hk_assoc=hk_assoc,
            hk_prev_ip=hk_prev_ip,
            hk_nr_two_tier=hk_nr_two_tier,
            source_headline_bps=source_headline_bps,
            subject_to_tax=subject_to_tax,
            route_cfg=route_cfgs[rec],
            params=params,
        )
        per_jurisdiction[rec] = leg_res
        if hk_sub is not None:
            hk_domestic_tier3_receipt = hk_sub

    assert hk_domestic_tier3_receipt is not None
    from hk_rules_mcp.mcp_server import _annotate_lean_theorem_kinds

    per_jurisdiction["HK_DOMESTIC_PROFITS_TAX"] = _annotate_lean_theorem_kinds(hk_domestic_tier3_receipt)

    min_total_tax = min(per_jurisdiction[r]["total_corridor_tax_leakage_cents"] for r in target_recipients)
    max_total_tax = max(per_jurisdiction[r]["total_corridor_tax_leakage_cents"] for r in target_recipients)
    min_source_wht = min(per_jurisdiction[r]["effective_source_wht_cents"] for r in target_recipients)

    lowest_total_routes = [
        r for r in target_recipients if per_jurisdiction[r]["total_corridor_tax_leakage_cents"] == min_total_tax
    ]
    lowest_wht_routes = [
        r for r in target_recipients if per_jurisdiction[r]["effective_source_wht_cents"] == min_source_wht
    ]

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "regime_applied": "corridor_hk_cn_sg_dta_wht_bo_fsie_s13_8",
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "payment_date": pay_iso,
        "source_jurisdiction": source,
        "income_type": income_type,
        "royalty_category": royalty_cat if income_type == "royalty" else None,
        "gross_payment_cents": gross_cents,
        "source_headline_cit_rate_bps": source_headline_bps,
        "hk_sg_comprehensive_dta_in_force": False,
        "evaluated_recipient_routes": target_recipients,
        "lowest_source_wht_routes": lowest_wht_routes,
        "lowest_total_tax_routes": lowest_total_routes,
        "lowest_total_corridor_tax_cents": min_total_tax,
        "tax_advantage_between_routes_cents": max_total_tax - min_total_tax,
        "per_jurisdiction": per_jurisdiction,
        "fact_provenance": [
            fact_pin_for(FACT_FILE),
        ],
    }
    apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=pay_iso,
        schedule_label="HK-CN-SG DTA/FSIE/s.13(8) schedules and CIT rates",
    )
    if not res["schedule_coverage_complete"]:
        res["lean_theorems"] = []
        for r in target_recipients:
            per_jurisdiction[r]["verification_tier"] = "tier1_official_vectors"
    return res


HANDLERS = {"hk_corridor_dta_wht_eval": handle_hk_corridor_dta_wht_eval}
