"""Clean-room Cap. 330 Motor Vehicle First Registration Tax (FRT) & 2026 EV Concession Evaluator."""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import (
    apply_schedule_coverage_guard,
    fact_pin_for,
    load_fact_json,
    req_bool,
    req_enum,
    req_int,
    req_iso_date,
)

PACK = "statutes"
FACT_FILE = "facts/cap330_frt_ev.json"
RULE_ID = "td.cap330.motor_vehicle_frt_and_ev_2026"
VERIFICATION_TIER = "tier3_lean4_proved"
LEAN_THEOREMS = (
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_private_car_frt_monotone",
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_ev_500k_cliff_jump",
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_post_20260401_epc_expiry",
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_disabled_vs_ofo_exclusivity",
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_other_classes_and_ev_waiver_exact",
    "HKRules.Rules.Cap330.VehicleFrtEv.cap330_taxable_value_and_disabled_cap",
)
STATUTORY_CUTOFFS = {
    "cap330_private_car_frt_brackets": "2021-02-24",
    "cap330_epc_2024_reset": "2024-04-01",
    "cap330_epc_transitional_order_cutoff": "2026-02-25",
    "cap330_epc_concession_expiry": "2026-04-01",
    "cap330_epc_transitional_app_deadline": "2027-02-24",
    "cap330_ev_commercial_waiver_horizon": "2028-03-31",
}

VEHICLE_CLASSES = (
    "private_car",
    "motorcycle_or_tricycle",
    "non_van_goods_vehicle",
    "van_lgv_le_1_9t",
    "van_lgv_gt_1_9t",
    "taxi_bus_lightbus_spv",
)
PROPULSION_TYPES = ("ice_or_hybrid", "electric")

MAX_COMPONENT_CENTS = 10**15
MAX_YEARS_BOUND = 100
MAX_OWNERSHIP_MONTHS_BOUND = 1200
MAX_LICENSED_12M = 12
MAX_LICENSED_24M = 24

_ALLOWED_KEYS = frozenset(
    {
        "application_date",
        "vehicle_class",
        "propulsion_type",
        "published_retail_price_cents",
        "optional_accessories_cents",
        "extended_warranty_cents",
        "td469_post_reg_accessories_cents",
        "order_or_shipment_date",
        "ofo_replacement_elected",
        "old_pc_hk_reg_years",
        "old_pc_continuous_ownership_months",
        "old_pc_licensed_months_in_12m",
        "old_pc_licensed_months_in_24m",
        "disabled_driver_exemption_elected",
        "disabled_driver_used_within_5_years",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_vehicle_frt_eval",
        "description": (
            "Evaluates Hong Kong Cap. 330 Motor Vehicle First Registration Tax (FRT) across "
            "private cars (46%/86%/115%/132%), motorcycles, goods vehicles, van-type LGVs, and "
            "public transport/SPVs, including EV waivers through 2028-03-31, the 2026-04-01 "
            "electric private car concession expiry and 2026-02-25 transitional order gate, "
            "the HK$500,000 hard cliff, and mutually exclusive disabled driver exemption."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "application_date": {
                    "type": "string",
                    "description": "First registration application date in YYYY-MM-DD format.",
                },
                "vehicle_class": {
                    "type": "string",
                    "enum": list(VEHICLE_CLASSES),
                    "description": "Cap. 330 Schedule vehicle class.",
                },
                "propulsion_type": {
                    "type": "string",
                    "enum": list(PROPULSION_TYPES),
                    "default": "ice_or_hybrid",
                    "description": "Propulsion type: ice_or_hybrid or electric.",
                },
                "published_retail_price_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COMPONENT_CENTS,
                    "description": "Published retail price (excl. motor insurance) in integer HK cents.",
                },
                "optional_accessories_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COMPONENT_CENTS,
                    "default": 0,
                    "description": "Optional accessories installed before first registration in integer HK cents.",
                },
                "extended_warranty_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COMPONENT_CENTS,
                    "default": 0,
                    "description": "Taxable extended warranty included in FRT base in integer HK cents.",
                },
                "td469_post_reg_accessories_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COMPONENT_CENTS,
                    "default": 0,
                    "description": "Post-registration accessories declared on Form TD469 in integer HK cents.",
                },
                "order_or_shipment_date": {
                    "type": "string",
                    "description": (
                        "Optional order or shipment-arrangement date in YYYY-MM-DD format "
                        "(must be <= 2026-02-25 to qualify for the e-PC transitional gate)."
                    ),
                },
                "ofo_replacement_elected": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the One-for-One (OfO) replacement concession is elected for an e-PC.",
                },
                "old_pc_hk_reg_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_YEARS_BOUND,
                    "default": 0,
                    "description": "Years the old private car was registered in HK (OfO requires >= 6).",
                },
                "old_pc_continuous_ownership_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_OWNERSHIP_MONTHS_BOUND,
                    "default": 0,
                    "description": "Continuous ownership months of the old private car (OfO requires >= 18).",
                },
                "old_pc_licensed_months_in_12m": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_LICENSED_12M,
                    "default": 0,
                    "description": "Months licensed in the 12 months before deregistration (OfO accepts >= 10).",
                },
                "old_pc_licensed_months_in_24m": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_LICENSED_24M,
                    "default": 0,
                    "description": "Months licensed in the 24 months before deregistration (OfO accepts >= 20).",
                },
                "disabled_driver_exemption_elected": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the disabled driver FRT exemption (first HK$300k, max HK$198k) is elected.",
                },
                "disabled_driver_used_within_5_years": {
                    "type": "boolean",
                    "default": False,
                    "description": "Whether the disabled driver exemption was already used in the past 5 years.",
                },
            },
            "required": [
                "application_date",
                "vehicle_class",
                "published_retail_price_cents",
            ],
            "additionalProperties": False,
        },
    }
]


def _check_strict_int(val: Any, field: str, *, min_val: int, max_val: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {field!r} must be an integer (no booleans or decimals).")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {field!r} out of range ({min_val}..{max_val}).")
    return val


def _private_car_gross_frt_cents(taxable_value_cents: int) -> int:
    b1 = min(taxable_value_cents, 15_000_000)
    b2 = min(max(taxable_value_cents - 15_000_000, 0), 15_000_000)
    b3 = min(max(taxable_value_cents - 30_000_000, 0), 20_000_000)
    b4 = max(taxable_value_cents - 50_000_000, 0)
    return (b1 * 46) // 100 + (b2 * 86) // 100 + (b3 * 115) // 100 + (b4 * 132) // 100


def _van_lgv_le_1_9t_gross_frt_cents(taxable_value_cents: int) -> int:
    b1 = min(taxable_value_cents, 15_000_000)
    b2 = min(max(taxable_value_cents - 15_000_000, 0), 15_000_000)
    b3 = max(taxable_value_cents - 30_000_000, 0)
    return (b1 * 35) // 100 + (b2 * 65) // 100 + (b3 * 85) // 100


def _gross_frt_cents(vehicle_class: str, taxable_value_cents: int) -> int:
    if vehicle_class == "private_car":
        return _private_car_gross_frt_cents(taxable_value_cents)
    if vehicle_class == "motorcycle_or_tricycle":
        return (taxable_value_cents * 35) // 100
    if vehicle_class == "non_van_goods_vehicle":
        return (taxable_value_cents * 15) // 100
    if vehicle_class == "van_lgv_le_1_9t":
        return _van_lgv_le_1_9t_gross_frt_cents(taxable_value_cents)
    if vehicle_class == "van_lgv_gt_1_9t":
        return (taxable_value_cents * 17) // 100
    if vehicle_class == "taxi_bus_lightbus_spv":
        return (taxable_value_cents * 37) // 1000
    raise ValueError(f"Unsupported vehicle_class: {vehicle_class!r}")


def eval_cap330_frt_ev(
    *,
    application_date: str,
    vehicle_class: str,
    published_retail_price_cents: int,
    propulsion_type: str = "ice_or_hybrid",
    optional_accessories_cents: int = 0,
    extended_warranty_cents: int = 0,
    td469_post_reg_accessories_cents: int = 0,
    order_or_shipment_date: str | None = None,
    ofo_replacement_elected: bool = False,
    old_pc_hk_reg_years: int = 0,
    old_pc_continuous_ownership_months: int = 0,
    old_pc_licensed_months_in_12m: int = 0,
    old_pc_licensed_months_in_24m: int = 0,
    disabled_driver_exemption_elected: bool = False,
    disabled_driver_used_within_5_years: bool = False,
) -> dict[str, Any]:
    """Evaluate Cap. 330 FRT, EV concessions/expiry/transitional gate, and disabled driver exemption."""
    fact_data = load_fact_json(FACT_FILE)
    eff = fact_data["effective_dates"]
    pc_brackets_start = dt.date.fromisoformat(str(eff["private_car_brackets_start"]))
    epc_2024_start = dt.date.fromisoformat(str(eff["epc_2024_concession_start"]))
    trans_order_cutoff = dt.date.fromisoformat(str(eff["epc_transitional_order_cutoff"]))
    ordinary_epc_end = dt.date.fromisoformat(str(eff["epc_ordinary_concession_end"]))
    epc_expiry = dt.date.fromisoformat(str(eff["epc_concession_expiry"]))
    trans_app_deadline = dt.date.fromisoformat(str(eff["epc_transitional_application_deadline"]))

    epc_cfg = fact_data["epc_concessions"]
    general_cap_cents = int(epc_cfg["general_cap_cents"])
    ofo_cap_cents = int(epc_cfg["one_for_one_cap_cents"])
    cliff_cents = int(epc_cfg["pre_tax_hard_cliff_cents"])
    ofo_min_reg_years = int(epc_cfg["ofo_min_old_pc_hk_reg_years"])
    ofo_min_own_months = int(epc_cfg["ofo_min_continuous_ownership_months"])
    ofo_min_lic_12m = int(epc_cfg["ofo_min_licensed_months_in_12m"])
    ofo_min_lic_24m = int(epc_cfg["ofo_min_licensed_months_in_24m"])

    dis_cfg = fact_data["disabled_driver_exemption"]
    dis_value_cap_cents = int(dis_cfg["taxable_value_cap_cents"])

    app_date = req_iso_date(application_date, "application_date")
    order_date = (
        None
        if order_or_shipment_date is None
        else req_iso_date(order_or_shipment_date, "order_or_shipment_date")
    )
    if not isinstance(vehicle_class, str) or vehicle_class not in VEHICLE_CLASSES:
        raise ValueError(f"Field 'vehicle_class' must be one of {VEHICLE_CLASSES}.")
    if not isinstance(propulsion_type, str) or propulsion_type not in PROPULSION_TYPES:
        raise ValueError(f"Field 'propulsion_type' must be one of {PROPULSION_TYPES}.")

    retail = _check_strict_int(
        published_retail_price_cents, "published_retail_price_cents", min_val=0, max_val=MAX_COMPONENT_CENTS
    )
    accessories = _check_strict_int(
        optional_accessories_cents, "optional_accessories_cents", min_val=0, max_val=MAX_COMPONENT_CENTS
    )
    warranty = _check_strict_int(
        extended_warranty_cents, "extended_warranty_cents", min_val=0, max_val=MAX_COMPONENT_CENTS
    )
    td469 = _check_strict_int(
        td469_post_reg_accessories_cents,
        "td469_post_reg_accessories_cents",
        min_val=0,
        max_val=MAX_COMPONENT_CENTS,
    )
    old_years = _check_strict_int(old_pc_hk_reg_years, "old_pc_hk_reg_years", min_val=0, max_val=MAX_YEARS_BOUND)
    old_own = _check_strict_int(
        old_pc_continuous_ownership_months,
        "old_pc_continuous_ownership_months",
        min_val=0,
        max_val=MAX_OWNERSHIP_MONTHS_BOUND,
    )
    old_lic_12 = _check_strict_int(
        old_pc_licensed_months_in_12m, "old_pc_licensed_months_in_12m", min_val=0, max_val=MAX_LICENSED_12M
    )
    old_lic_24 = _check_strict_int(
        old_pc_licensed_months_in_24m, "old_pc_licensed_months_in_24m", min_val=0, max_val=MAX_LICENSED_24M
    )
    for b_name, b_val in (
        ("ofo_replacement_elected", ofo_replacement_elected),
        ("disabled_driver_exemption_elected", disabled_driver_exemption_elected),
        ("disabled_driver_used_within_5_years", disabled_driver_used_within_5_years),
    ):
        if not isinstance(b_val, bool):
            raise ValueError(f"Field {b_name!r} must be a boolean.")

    if vehicle_class == "private_car" and app_date < pc_brackets_start:
        raise ValueError("Private car FRT brackets in this tool cover application_date on or after 2021-02-24.")
    if vehicle_class == "private_car" and propulsion_type == "electric" and app_date < epc_2024_start:
        raise ValueError("Electric private car concession caps in this tool cover application_date on or after 2024-04-01.")

    taxable_value_cents = retail + accessories + warranty + td469
    gross_frt_cents = _gross_frt_cents(vehicle_class, taxable_value_cents)

    is_epc = vehicle_class == "private_car" and propulsion_type == "electric"
    is_non_pc_ev = vehicle_class != "private_car" and propulsion_type == "electric"
    exceeds_500k_cliff = is_epc and (taxable_value_cents > cliff_cents)

    in_ordinary_epc_window = is_epc and (epc_2024_start <= app_date <= ordinary_epc_end)
    transitional_order_ok = order_date is not None and order_date <= trans_order_cutoff
    transitional_app_ok = epc_expiry <= app_date <= trans_app_deadline
    transitional_gate_qualified = is_epc and transitional_order_ok and transitional_app_ok

    ofo_old_car_eligible = (
        old_years >= ofo_min_reg_years
        and old_own >= ofo_min_own_months
        and (old_lic_12 >= ofo_min_lic_12m or old_lic_24 >= ofo_min_lic_24m)
    )
    ofo_eligible = is_epc and ofo_replacement_elected and ofo_old_car_eligible

    if is_non_pc_ev:
        ev_regime = "ev_commercial_or_mc_full_waiver"
        ev_concession_potential_cents = gross_frt_cents
    elif is_epc:
        if not (in_ordinary_epc_window or transitional_gate_qualified):
            ev_regime = (
                "epc_expired_post_transitional_2027-02-24"
                if app_date > trans_app_deadline
                else "epc_expired_post_2026-04-01"
            )
            ev_concession_potential_cents = 0
        elif exceeds_500k_cliff:
            ev_regime = (
                "epc_transitional_500k_cliff_zero"
                if transitional_gate_qualified
                else "epc_ordinary_500k_cliff_zero"
            )
            ev_concession_potential_cents = 0
        elif ofo_eligible:
            ev_regime = "epc_transitional_ofo" if transitional_gate_qualified else "epc_ordinary_ofo"
            ev_concession_potential_cents = min(gross_frt_cents, ofo_cap_cents)
        else:
            ev_regime = (
                "epc_transitional_general" if transitional_gate_qualified else "epc_ordinary_general"
            )
            ev_concession_potential_cents = min(gross_frt_cents, general_cap_cents)
    else:
        ev_regime = "not_applicable_non_ev"
        ev_concession_potential_cents = 0

    disabled_eligible = (
        vehicle_class == "private_car"
        and disabled_driver_exemption_elected
        and not disabled_driver_used_within_5_years
    )
    disabled_potential_cents = (
        _private_car_gross_frt_cents(min(taxable_value_cents, dis_value_cap_cents))
        if disabled_eligible
        else 0
    )

    mutual_exclusion_triggered = disabled_eligible and (ev_concession_potential_cents > 0)
    if disabled_eligible:
        concession_applied_kind = "disabled_driver_exemption"
        ev_applied_cents = 0
        disabled_applied_cents = disabled_potential_cents
    elif ev_concession_potential_cents > 0:
        if is_non_pc_ev:
            concession_applied_kind = "ev_commercial_full_waiver"
        elif ofo_eligible:
            concession_applied_kind = "epc_one_for_one_concession"
        else:
            concession_applied_kind = "epc_general_concession"
        ev_applied_cents = ev_concession_potential_cents
        disabled_applied_cents = 0
    else:
        concession_applied_kind = "none"
        ev_applied_cents = 0
        disabled_applied_cents = 0

    total_concession_cents = ev_applied_cents + disabled_applied_cents
    net_frt_cents = gross_frt_cents - total_concession_cents

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "regime_applied": ev_regime,
        "application_date": app_date.isoformat(),
        "order_or_shipment_date": "" if order_date is None else order_date.isoformat(),
        "vehicle_class": vehicle_class,
        "propulsion_type": propulsion_type,
        "taxable_value_cents": taxable_value_cents,
        "gross_frt_cents": gross_frt_cents,
        "exceeds_500k_cliff": exceeds_500k_cliff,
        "in_ordinary_epc_window": in_ordinary_epc_window,
        "transitional_gate_qualified": transitional_gate_qualified,
        "ofo_old_car_eligible": ofo_old_car_eligible,
        "ofo_eligible": ofo_eligible,
        "ev_concession_potential_cents": ev_concession_potential_cents,
        "disabled_driver_exemption_eligible": disabled_eligible,
        "disabled_driver_exemption_potential_cents": disabled_potential_cents,
        "mutual_exclusion_triggered": mutual_exclusion_triggered,
        "concessions_stacked": False,
        "concession_applied_kind": concession_applied_kind,
        "ev_concession_applied_cents": ev_applied_cents,
        "disabled_driver_exemption_applied_cents": disabled_applied_cents,
        "total_concession_cents": total_concession_cents,
        "net_frt_cents": net_frt_cents,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    return apply_schedule_coverage_guard(
        res,
        fact_file=FACT_FILE,
        governing_date=app_date.isoformat(),
        schedule_label="Cap. 330 FRT and EV concession schedules",
    )


def handle_hk_vehicle_frt_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    app_iso = req_iso_date(arguments.get("application_date"), "application_date").isoformat()
    vehicle_class = req_enum(arguments, "vehicle_class", VEHICLE_CLASSES)
    propulsion_type = req_enum(arguments, "propulsion_type", PROPULSION_TYPES, default="ice_or_hybrid")

    retail = req_int(arguments, "published_retail_price_cents", min_val=0, max_val=MAX_COMPONENT_CENTS)
    accessories = req_int(
        arguments, "optional_accessories_cents", default=0, min_val=0, max_val=MAX_COMPONENT_CENTS
    )
    warranty = req_int(
        arguments, "extended_warranty_cents", default=0, min_val=0, max_val=MAX_COMPONENT_CENTS
    )
    td469 = req_int(
        arguments, "td469_post_reg_accessories_cents", default=0, min_val=0, max_val=MAX_COMPONENT_CENTS
    )

    order_iso = (
        None
        if "order_or_shipment_date" not in arguments
        else req_iso_date(arguments.get("order_or_shipment_date"), "order_or_shipment_date").isoformat()
    )

    ofo_elected = req_bool(arguments, "ofo_replacement_elected", default=False)
    old_years = req_int(arguments, "old_pc_hk_reg_years", default=0, min_val=0, max_val=MAX_YEARS_BOUND)
    old_own = req_int(
        arguments,
        "old_pc_continuous_ownership_months",
        default=0,
        min_val=0,
        max_val=MAX_OWNERSHIP_MONTHS_BOUND,
    )
    old_lic_12 = req_int(
        arguments, "old_pc_licensed_months_in_12m", default=0, min_val=0, max_val=MAX_LICENSED_12M
    )
    old_lic_24 = req_int(
        arguments, "old_pc_licensed_months_in_24m", default=0, min_val=0, max_val=MAX_LICENSED_24M
    )
    dis_elected = req_bool(arguments, "disabled_driver_exemption_elected", default=False)
    dis_used = req_bool(arguments, "disabled_driver_used_within_5_years", default=False)

    return eval_cap330_frt_ev(
        application_date=app_iso,
        vehicle_class=vehicle_class,
        propulsion_type=propulsion_type,
        published_retail_price_cents=retail,
        optional_accessories_cents=accessories,
        extended_warranty_cents=warranty,
        td469_post_reg_accessories_cents=td469,
        order_or_shipment_date=order_iso,
        ofo_replacement_elected=ofo_elected,
        old_pc_hk_reg_years=old_years,
        old_pc_continuous_ownership_months=old_own,
        old_pc_licensed_months_in_12m=old_lic_12,
        old_pc_licensed_months_in_24m=old_lic_24,
        disabled_driver_exemption_elected=dis_elected,
        disabled_driver_used_within_5_years=dis_used,
    )


HANDLERS = {"hk_vehicle_frt_eval": handle_hk_vehicle_frt_eval}
