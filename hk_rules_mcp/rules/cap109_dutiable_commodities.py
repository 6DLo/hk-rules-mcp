"""Duty on liquor, tobacco, hydrocarbon oil and methyl alcohol, and passengers' duty-free quantities (Cap. 109)."""

from __future__ import annotations

import functools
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
TOOL = "hk_customs_duty_eval"
FACT_FILE = "facts/cap109_dutiable_commodities.json"
STATUTORY_CUTOFFS = {
    "tobacco_duty_2023": "2023-02-22",
    "tobacco_duty_2024": "2024-02-28",
    "liquor_duty_two_tier": "2024-10-16",
    "undeclared_goods_fixed_penalty_5000": "2025-09-19",
}

LIQUOR_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
    "HKRules.Rules.Cap109.DutiableCommodities.liquor_item_zero_rated_iff_le_3000",
    "HKRules.Rules.Cap109.DutiableCommodities.liquor_item_duty_conservation",
    "HKRules.Rules.Cap109.DutiableCommodities.liquor_two_tier_le_value",
    "HKRules.Rules.Cap109.DutiableCommodities.liquor_two_tier_mono_value",
    "HKRules.Rules.Cap109.DutiableCommodities.liquor_unknown_value_step_down",
    "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down",
)
TOBACCO_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
    "HKRules.Rules.Cap109.DutiableCommodities.sticks_charged_pos_and_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.tobacco_rate_monotone_in_date",
    "HKRules.Rules.Cap109.DutiableCommodities.tobacco_duty_conservation",
    "HKRules.Rules.Cap109.DutiableCommodities.tobacco_duty_mono_cigarettes",
    "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down",
)
OIL_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
    "HKRules.Rules.Cap109.DutiableCommodities.oil_euro_v_diesel_zero",
    "HKRules.Rules.Cap109.DutiableCommodities.oil_duty_mono_volume",
    "HKRules.Rules.Cap109.DutiableCommodities.oil_rate_bounded_by_leaded_petrol",
    "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down",
)
METHYL_ALCOHOL_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
    "HKRules.Rules.Cap109.DutiableCommodities.methyl_base_rate_at_or_below_30_pct",
    "HKRules.Rules.Cap109.DutiableCommodities.methyl_duty_mono_strength",
    "HKRules.Rules.Cap109.DutiableCommodities.methyl_fractional_percent_step_down",
    "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down",
)
PASSENGER_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.nearest_exact_mul",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_refused_zero_allowances",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_24h_rule_liquor_only",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_liquor_zero_allowance_exact",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_total_duty_decomposition",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_penalty_ceiling_and_zero",
    "HKRules.Rules.Cap109.DutiableCommodities.passenger_compounding_fixed_mono",
    "HKRules.Rules.Cap109.DutiableCommodities.cap109_schedule_coverage_step_down",
)
LEAN_THEOREMS_BY_MODE: dict[str, tuple[str, ...]] = {
    "liquor": LIQUOR_LEAN_THEOREMS,
    "tobacco": TOBACCO_LEAN_THEOREMS,
    "oil": OIL_LEAN_THEOREMS,
    "methyl_alcohol": METHYL_ALCOHOL_LEAN_THEOREMS,
    "passenger": PASSENGER_LEAN_THEOREMS,
}

MODES = ("liquor", "tobacco", "oil", "methyl_alcohol", "passenger")
OILS = ("aircraft_spirit", "leaded_petrol", "unleaded_petrol", "light_diesel", "ultra_low_sulphur_diesel",
        "euro_v_diesel")
MAX_ITEMS = 50
MAX_CENTS = 10**12
MAX_QUANTITY = 10**6
MAX_ML = 10**10
MAX_MG = 10**12
MAX_CIGARETTES = 10**9

# No "default" here: clients that fill in declared defaults would send fields of another mode.
_COMMON = {
    "duty_date": {
        "type": "string", "format": "date",
        "description": "Day the duty is payable, from 2014-02-27: the day the goods leave the ship, aircraft, train or "
                       "vehicle that brought them, or leave the warehouse. For goods made in Hong Kong, the day they leave the "
                       "place where they were made or the warehouse. For a passenger, the day of arrival.",
    },
    "before_11am": {
        "type": "boolean",
        "description": "New rates started at 11 a.m. Required for tobacco on 2023-02-22 and 2024-02-28 and for liquor on "
                       "2024-10-16. No effect on other days.",
    },
}
_LIQUOR = {
    "liquor_items": {
        "type": "array", "minItems": 1, "maxItems": MAX_ITEMS,
        "description": "One entry for each kind of bottle, barrel or other container. Leave out wine made from grapes: "
                       "its duty is 0%.",
        "items": {
            "type": "object",
            "properties": {
                "volume_ml": {
                    "type": "integer", "minimum": 1, "maximum": MAX_ML,
                    "description": "Liquor in one bottle, in millilitres. If bottles above 30% are packaged together as "
                                   "a single item, count them as one bottle and give their total volume, without any "
                                   "wine or weaker drink in the pack.",
                },
                "strength_bps": {
                    "type": "integer", "minimum": 0, "maximum": 10_000,
                    "description": "Alcohol by volume at 20°C in hundredths of a percent. 40% is 4000.",
                },
                "value_cents": {
                    "type": "integer", "minimum": 0, "maximum": MAX_CENTS,
                    "description": "Value of one bottle or pack in HK cents (s. 26A), without the share of any wine or "
                                   "weaker drink in the pack: the open-market price when the goods "
                                   "left the seller for export (or the place where they were made in Hong Kong), before "
                                   "Hong Kong duty and without transport and insurance to Hong Kong. Convert foreign "
                                   "currency at the Hong Kong Association of Banks' opening selling rate for the 15th "
                                   "of the month before import, or the last working day before it if none was "
                                   "published. Omit only if the value cannot be determined.",
                },
                "quantity": {
                    "type": "integer", "minimum": 1, "maximum": MAX_QUANTITY,
                    "description": "Number of identical bottles or packs. 1 if omitted.",
                },
            },
            "required": ["volume_ml", "strength_bps"],
            "additionalProperties": False,
        },
    },
}
_TOBACCO = {
    "cigarettes": {
        "type": "integer", "minimum": 0, "maximum": MAX_CIGARETTES, "description": "Number of sticks, not packs.",
    },
    "cigarette_length_tenths_mm": {
        "type": "integer", "minimum": 1, "maximum": 10_000,
        "description": "Length of each stick in tenths of a millimetre, without the filter or mouthpiece. If omitted, "
                       "90 mm or less is assumed.",
    },
    "cigars_mg": {"type": "integer", "minimum": 0, "maximum": MAX_MG, "description": "Total weight of cigars in mg."},
    "chinese_prepared_tobacco_mg": {
        "type": "integer", "minimum": 0, "maximum": MAX_MG, "description": "Weight of Chinese prepared tobacco in mg.",
    },
    "other_tobacco_mg": {
        "type": "integer", "minimum": 0, "maximum": MAX_MG,
        "description": "Weight in mg of other manufactured tobacco, such as rolling or pipe tobacco. Leave out tobacco for "
                       "making cigarettes in a factory. Not covered: smokeless tobacco, e-cigarettes and heated tobacco. "
                       "Importing e-cigarettes or heated tobacco has been an offence since 2022-04-30, even for own use "
                       "(Cap. 60 s. 13B). Before that day heated tobacco was dutiable.",
    },
}
_OIL = {
    "oil_type": {
        "type": "string", "enum": list(OILS),
        "description": "Marked (coloured) diesel is exempt and kerosene has no duty rate, so leave them out. The two "
                       "cleaner diesels must meet the definitions in Sch. 1 Part III paras. 5 and 6.",
    },
}
_VOLUME = {
    "volume_ml": {
        "type": "integer", "minimum": 0, "maximum": MAX_ML,
        "description": "For oil and methyl_alcohol: total volume in millilitres (methyl alcohol at 20°C).",
    },
}
_METHYL = {
    "strength_bps": {
        "type": "integer", "minimum": 0, "maximum": 10_000,
        "description": "For methyl_alcohol: alcohol by volume in hundredths of a percent. 99.85% is 9985.",
    },
}
_PASSENGER = {
    "age_years": {"type": "integer", "minimum": 0, "maximum": 130, "description": "Passenger's age on arrival."},
    "holds_hkid": {"type": "boolean", "description": "The passenger holds a Hong Kong identity card."},
    "hours_outside_hong_kong": {
        "type": "integer", "minimum": 0, "maximum": 10**6,
        "description": "Complete hours spent outside Hong Kong on this trip. Required if holds_hkid is true.",
    },
    "cross_boundary_driver": {
        "type": "boolean", "description": "The person drives a vehicle into Hong Kong, including a private car.",
    },
    "not_for_own_use": {
        "type": "boolean",
        "description": "The goods are for sale, business or another person, or did not come in the passenger's own "
                       "baggage. Goods bought at a duty-free shop on arrival count as own baggage. Applies to all the goods "
                       "entered, so work out own-use goods in a separate call.",
    },
    "heaviest_cigar_mg": {
        "type": "integer", "minimum": 1, "maximum": MAX_MG,
        "description": "Weight of the heaviest cigar in mg. For a single cigar, the same as cigars_mg. Required if "
                       "cigars_mg is over 25000, unless the passenger has no allowance (under 18, a driver, or goods not "
                       "for own use).",
    },
}
_FIELDS = {
    "liquor": (_LIQUOR, ("liquor_items",)),
    "tobacco": (_TOBACCO, ()),
    "oil": ({**_OIL, **_VOLUME}, ("oil_type", "volume_ml")),
    "methyl_alcohol": ({**_VOLUME, **_METHYL}, ("volume_ml", "strength_bps")),
    "passenger": ({**_LIQUOR, **_TOBACCO, **_PASSENGER}, ("age_years", "holds_hkid")),
}
_GOODS = ("cigarettes", "cigars_mg", "chinese_prepared_tobacco_mg", "other_tobacco_mg")

TOOLS: list[dict[str, Any]] = [{
    "name": TOOL,
    "description": "Hong Kong excise duty under Cap. 109 on liquor, tobacco, hydrocarbon oil or methyl alcohol, and what an "
                   "arriving passenger, not crew, may bring in free of duty and pays on the rest (passenger). Liquor above 30% is "
                   "charged 100% of the first HK$200 and 10% of the remainder from 11 a.m. on 2024-10-16, by value per "
                   "litre for containers over 1 litre. The passenger limit is 19 cigarettes, not a pack of 20. Goods "
                   "modes give the duty before any exemption or refund, such as for exports or ships' stores. Amounts are "
                   "in HK cents.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": "All modes require duty_date. "
                               + " ".join(f"{m} also requires {', '.join(_FIELDS[m][1])}." for m in MODES if _FIELDS[m][1])
                               + " tobacco and passenger need at least one kind of goods. Omitted flags count as false, "
                                 "except before_11am. Fields of another mode are rejected.",
            },
            **_COMMON, **_LIQUOR, **_TOBACCO, **_OIL, **_VOLUME, **_METHYL, **_PASSENGER,
        },
        "required": ["mode", "duty_date"],
        "additionalProperties": False,
    },
}]


def _nearest(numerator: int, denominator: int) -> int:
    return (2 * numerator + denominator) // (2 * denominator)


def _row(rows: list[dict[str, Any]], day: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    """Latest row in force. With args, the row starts at 11 a.m. on its first day, so that day needs before_11am."""
    if args is not None and any(r["from"] == day for r in rows[1:]):
        if "before_11am" not in args:
            raise ValueError(f"before_11am is required on {day}, when new rates started at 11 a.m.")
        if req_bool(args, "before_11am", default=False):
            return [r for r in rows if r["from"] < day][-1]
    return [r for r in rows if r["from"] <= day][-1]


def _liquor_items(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> tuple[list[dict], bool]:
    """Sch. 1 Part I. Returns one row for each entry and whether the HK$160 a litre rate was used."""
    raw = args["liquor_items"]
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_ITEMS:
        raise ValueError(f"liquor_items must list 1 to {MAX_ITEMS} entries.")
    allowed = _LIQUOR["liquor_items"]["items"]["properties"].keys()
    law = facts["liquor"]
    rate = _row(law["rates"], day, args)
    rows, unknown_ml = [], 0
    for item in raw:
        if not isinstance(item, dict) or item.keys() - allowed or any(v is None for v in item.values()):
            raise ValueError(f"Each liquor_items entry may only have {', '.join(allowed)}, without nulls.")
        volume = req_int(item, "volume_ml", min_val=1, max_val=MAX_ML)
        strength = req_int(item, "strength_bps", max_val=10_000)
        quantity = req_int(item, "quantity", default=1, min_val=1, max_val=MAX_QUANTITY)
        value = req_int(item, "value_cents", max_val=MAX_CENTS) if "value_cents" in item else None
        if strength <= law["dutiable_above_strength_bps"]:
            basis, duty = "zero_rated", 0
        elif value is None:
            basis, duty = "unknown_value_160_per_litre", _nearest(volume * law["unknown_value_cents_per_litre"], 1000)
            unknown_ml += volume * quantity
        elif rate["first_tier_cents"] is None:
            basis, duty = "full_value", value
        else:
            # Paras. 1A to 1C. Over 1 litre, D x L comes to 100% of the first HK$200 x L and 10% of the remainder.
            large = volume > law["normalise_above_ml"]
            first = rate["first_tier_cents"] * (volume if large else 1000)
            tiered = min(value * 1000, first)
            duty = _nearest(tiered * 10_000 + (value * 1000 - tiered) * rate["remainder_bps"], 10_000_000)
            basis = "two_tier_by_value_per_litre" if large else "two_tier_by_bottle"
        rows.append({"basis": basis, "volume_ml": volume, "quantity": quantity, "duty_each_cents": duty,
                     "duty_cents": duty * quantity})
    if unknown_ml >= law["unknown_value_below_ml"]:
        raise ValueError("value_cents may be omitted only for less than 12 litres in total (Sch. 1 Part I para. 2).")
    if unknown_ml:
        notes.append("Without a value, Customs may charge HK$160 a litre (Sch. 1 Part I para. 2). It may also fix a "
                     "value instead (s. 26A(5)).")
    return rows, unknown_ml > 0


def _tobacco_amounts(args: dict[str, Any]) -> dict[str, int]:
    limits = dict.fromkeys(_GOODS, MAX_MG) | {"cigarettes": MAX_CIGARETTES}
    amounts = {key: req_int(args, key, default=0, max_val=limits[key]) for key in _GOODS}
    if "cigarette_length_tenths_mm" in args and not amounts["cigarettes"]:
        raise ValueError("cigarette_length_tenths_mm needs cigarettes.")
    return amounts


def _sticks_charged(args: dict[str, Any], facts: dict[str, Any]) -> int:
    """Sch. 1 Part II para. 2: each further 90 mm, or part of it, counts as another cigarette."""
    step = facts["tobacco"]["cigarette_length_step_tenths_mm"]
    return (req_int(args, "cigarette_length_tenths_mm", default=step, min_val=1, max_val=10_000) + step - 1) // step


def _tobacco_units(rate: dict[str, Any], sticks: int) -> dict[str, int]:
    """Duty in millionths of a cent for one stick or one milligram."""
    return {
        "cigarettes": rate["cigarettes_cents_per_1000"] * 1000 * sticks,
        "cigars_mg": rate["cigars_cents_per_kg"],
        "chinese_prepared_tobacco_mg": rate["chinese_prepared_cents_per_kg"],
        "other_tobacco_mg": rate["other_cents_per_kg"],
    }


def _tobacco_duty(amounts: dict[str, int], units: dict[str, int]) -> dict[str, int]:
    return {key: _nearest(amounts[key] * units[key], 10**6) for key in _GOODS if amounts[key]}


ROUNDING = "Nearest cent, half a cent up. Neither Cap. 109 nor Customs publishes a rounding rule."


def _liquor(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> dict[str, Any]:
    rows, unknown = _liquor_items(args, facts, day, notes)
    receipt = {"rule_id": "cap109.liquor_duty", "items": rows, "duty_cents": sum(r["duty_cents"] for r in rows)}
    if unknown:
        receipt["verification_tier"] = "tier1_official_vectors"
    return receipt


def _tobacco(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> dict[str, Any]:
    amounts = _tobacco_amounts(args)
    if not any(key in args for key in _GOODS):
        raise ValueError(f"tobacco mode needs at least one of {', '.join(_GOODS)}.")
    sticks = _sticks_charged(args, facts)
    duty = _tobacco_duty(amounts, _tobacco_units(_row(facts["tobacco"]["rates"], day, args), sticks))
    return {
        "rule_id": "cap109.tobacco_duty",
        "sticks_charged_per_cigarette": sticks,
        "duty_by_goods_cents": duty,
        "duty_cents": sum(duty.values()),
    }


def _oil(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> dict[str, Any]:
    rate = facts["oil_cents_per_litre"][req_enum(args, "oil_type", OILS)]
    return {
        "rule_id": "cap109.hydrocarbon_oil_duty",
        "rate_cents_per_litre": rate,
        "duty_cents": _nearest(req_int(args, "volume_ml", max_val=MAX_ML) * rate, 1000),
    }


def _methyl_alcohol(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> dict[str, Any]:
    law = facts["methyl_alcohol"]
    strength = req_int(args, "strength_bps", max_val=10_000)
    volume = req_int(args, "volume_ml", max_val=MAX_ML)
    extra = max(0, strength - law["extra_above_percent"] * 100)
    rate = law["base_cents_per_hectolitre"] + extra // 100 * law["extra_cents_per_hectolitre_per_percent"]
    receipt = {
        "rule_id": "cap109.methyl_alcohol_duty",
        "full_percent_above_30": extra // 100,
        "rate_cents_per_hectolitre": rate,
        "duty_cents": _nearest(volume * rate, 100_000),
    }
    if extra % 100:
        receipt["verification_tier"] = "tier1_official_vectors"
        notes.append("Only full percentage points above 30% are charged, because the Schedule says \"for every 1%\". It does "
                     "not say how to treat part of 1%.")
    return receipt


def _liquor_after_allowance(rows: list[dict], allowance_ml: int, dearest_first: bool) -> int:
    """Duty left when the exempt volume is taken from the bottles with the most, or the least, duty per millilitre."""
    def compare(a: dict, b: dict) -> int:
        return a["duty_each_cents"] * b["volume_ml"] - b["duty_each_cents"] * a["volume_ml"]

    left, duty = allowance_ml, 0
    for row in sorted(rows, key=functools.cmp_to_key(compare), reverse=dearest_first):
        total_ml = row["volume_ml"] * row["quantity"]
        exempt = min(left, total_ml)
        left -= exempt
        duty += _nearest(row["duty_cents"] * (total_ml - exempt), total_ml)
    return duty


def _tobacco_allowance(
    args: dict[str, Any], law: dict[str, Any], amounts: dict[str, int], units: dict[str, int], whole_cigars: bool,
) -> tuple[str | None, dict[str, int]]:
    """Cap. 109G s. 2(2): one of three quantities. Picks the one that saves the most duty.

    whole_cigars follows the Chinese text: one cigar, or several that together weigh no more than 25 g. Without each
    weight, several can always be found that weigh more than 25 g less the heaviest, so the duty is an upper limit.
    """
    cigars = amounts["cigars_mg"]
    if cigars > law["cigars_mg"] and "heaviest_cigar_mg" not in args:
        raise ValueError("heaviest_cigar_mg is required if cigars_mg is over 25000.")
    heaviest = args.get("heaviest_cigar_mg", 0)
    exempt_cigars = min(cigars, law["cigars_mg"])
    if whole_cigars and cigars > law["cigars_mg"]:
        exempt_cigars = law["cigars_mg"] - heaviest
    other = min(amounts["other_tobacco_mg"], law["other_tobacco_mg"])
    options = {
        "cigarettes": {"cigarettes": min(amounts["cigarettes"], law["cigarettes"])},
        "cigars": {"cigars_mg": max(heaviest, exempt_cigars)},
        "other_manufactured_tobacco": {
            "other_tobacco_mg": other,
            "chinese_prepared_tobacco_mg": min(amounts["chinese_prepared_tobacco_mg"], law["other_tobacco_mg"] - other),
        },
    }
    best = max(options, key=lambda name: sum(q * units[key] for key, q in options[name].items()))
    return (best, options[best]) if any(options[best].values()) else (None, {})


def _passenger(args: dict[str, Any], facts: dict[str, Any], day: str, notes: list[str]) -> dict[str, Any]:
    law = facts["passenger"]
    age = req_int(args, "age_years", max_val=130)
    hkid = req_bool(args, "holds_hkid", default=False)
    if hkid and "hours_outside_hong_kong" not in args:
        raise ValueError("hours_outside_hong_kong is required if holds_hkid is true.")
    hours = req_int(args, "hours_outside_hong_kong", default=0, max_val=10**6)
    amounts = _tobacco_amounts(args)
    if "liquor_items" not in args and not any(key in args for key in _GOODS):
        raise ValueError("passenger mode needs liquor_items or tobacco.")
    # Checked even if nothing is exempt, when the weight is not needed.
    if "heaviest_cigar_mg" in args:
        if not amounts["cigars_mg"]:
            raise ValueError("heaviest_cigar_mg needs cigars_mg.")
        if req_int(args, "heaviest_cigar_mg", min_val=1, max_val=MAX_MG) > amounts["cigars_mg"]:
            raise ValueError("heaviest_cigar_mg cannot be more than cigars_mg.")

    refused = [name for name, applies in (
        ("under_18", age < law["minimum_age_years"]),
        ("cross_boundary_driver", req_bool(args, "cross_boundary_driver", default=False)),
        ("not_for_own_use", req_bool(args, "not_for_own_use", default=False)),
    ) if applies]
    too_short = hkid and hours < law["hkid_minimum_hours_outside"]
    allowed_ml = 0 if refused or too_short else law["liquor_ml"]
    receipt: dict[str, Any] = {
        "rule_id": "cap109g.passenger_allowance",
        "no_allowance_reasons": refused,
        "liquor_refused_under_24_hours": too_short,
        "liquor_allowance_ml": allowed_ml,
        "tobacco_allowance": not refused,
    }

    low = high = excess_ml = 0
    if "liquor_items" in args:
        rows, unknown = _liquor_items(args, facts, day, notes)
        rows = [r for r in rows if r["basis"] != "zero_rated"]
        excess_ml = max(0, sum(r["volume_ml"] * r["quantity"] for r in rows) - allowed_ml)
        if excess_ml:
            low = _liquor_after_allowance(rows, allowed_ml, True)
            high = _liquor_after_allowance(rows, allowed_ml, False)
        if excess_ml and allowed_ml:
            notes.append("The first litre is exempt, but no published rule says which bottle it comes from or how a "
                         "part-exempt bottle is charged. The range assumes duty in proportion to volume. The duty could be "
                         "higher if Customs charges a part-exempt bottle in full or the rest of it as a bottle of its own.")
        if excess_ml and (allowed_ml or unknown):
            receipt["verification_tier"] = "tier1_official_vectors"
    if too_short:
        notes.append("The 24-hour rule for identity card holders covers liquor only. It does not affect the tobacco "
                     "allowance (Cap. 109G ss. 1(2) and 2(2)).")

    tobacco_low = tobacco_high = 0
    category, exempt, exempt_whole = None, {}, {}
    if any(amounts.values()):
        units = _tobacco_units(_row(facts["tobacco"]["rates"], day, args), _sticks_charged(args, facts))
        if not refused:
            category, exempt = _tobacco_allowance(args, law, amounts, units, False)
            _, exempt_whole = _tobacco_allowance(args, law, amounts, units, True)
        excess = {key: amounts[key] - exempt.get(key, 0) for key in _GOODS}
        tobacco_low = sum(_tobacco_duty(excess, units).values())
        tobacco_high = sum(_tobacco_duty({k: amounts[k] - exempt_whole.get(k, 0) for k in _GOODS}, units).values())
        receipt["tobacco_excess"] = {key: q for key, q in excess.items() if q}
        kinds = (amounts["cigarettes"] > 0, amounts["cigars_mg"] > 0,
                 amounts["chinese_prepared_tobacco_mg"] + amounts["other_tobacco_mg"] > 0)
        if category and sum(kinds) > 1:
            notes.append("Only one kind of tobacco is exempt: 19 cigarettes, or cigars, or 25 g of other tobacco. The "
                         "one that saves the most duty is used.")
        if tobacco_high != tobacco_low:
            receipt["verification_tier"] = "tier1_official_vectors"
            notes.append("The lowest duty and tobacco_excess treat 25 g of the cigars as exempt, as in the English text. "
                         "The Chinese text exempts one cigar, or several that together weigh no more than 25 g. The "
                         "highest duty is the most that could be due on that reading.")

    fixed = _row(law["compounding_fixed"], day)["amount_cents"]
    multiple = law["compounding_duty_multiple"]
    total_low, total_high = low + tobacco_low, high + tobacco_high
    limit = law["compounding_duty_value_limit_cents"]
    over = excess_ml > 0 or bool(receipt.get("tobacco_excess"))

    def penalty(duty: int) -> int | None:
        if not over:
            return 0
        return multiple * duty + fixed if duty <= limit else None

    receipt.update(
        tobacco_exempt_kind=category,
        liquor_excess_ml=excess_ml,
        must_declare=over,
        liquor_duty_lowest_cents=low,
        liquor_duty_highest_cents=high,
        tobacco_duty_lowest_cents=tobacco_low,
        tobacco_duty_highest_cents=tobacco_high,
        duty_lowest_cents=total_low,
        duty_highest_cents=total_high,
        undeclared_penalty_lowest_cents=penalty(total_low),
        undeclared_penalty_highest_cents=penalty(total_high),
    )
    if over:
        notes.append("Declare the excess in the Red Channel and pay the duty (s. 34A). If it is not declared, Customs may "
                     "prosecute.")
        if total_low <= limit:
            notes.append("Instead of prosecuting, Customs may accept the penalty shown: 5 times the duty plus a fixed sum "
                         "(s. 47A and Sch. 3). If the goods were seized, they are then released and the duty counts as "
                         "paid, so do not add the duty to the penalty. Customs may refuse, for example after earlier penalties.")
        if total_high > limit:
            notes.append("No penalty is shown where the duty is over HK$10,000, because Customs does not accept one then.")
        notes.append("The HK$10,000 limit is on the goods' duty value (Sch. 3), which the Ordinance does not define. Customs' "
                     "guidelines, quoted in the Director of Audit's Report No. 65 (2015), use the duty payable.")
    assumed = [text for key, text in (
        ("cross_boundary_driver", "did not drive a vehicle into Hong Kong"),
        ("not_for_own_use", "brought the goods for own use in own baggage"),
    ) if key not in args]
    if assumed and not refused:
        notes.append(f"Assumes the passenger {' and '.join(assumed)}. Otherwise nothing is exempt.")
    if "not_for_own_use" in refused:
        notes.append("Goods for trade also need an import declaration, a licence and a permit.")
    return receipt


def handle_hk_customs_duty_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    fields, required = _FIELDS[mode]
    if arguments.keys() - fields.keys() - _COMMON.keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode} mode.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in ("duty_date", *required) if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode} mode: {', '.join(missing)}.")
    req_bool(arguments, "before_11am", default=False)
    facts = load_fact_json(FACT_FILE)
    day = req_iso_date(arguments["duty_date"], "duty_date").isoformat()
    if day != arguments["duty_date"]:
        raise ValueError("duty_date must use YYYY-MM-DD.")
    if day < facts["supported_from"]:
        raise ValueError(f"Rates are covered from {facts['supported_from']}.")
    evaluate = {"liquor": _liquor, "tobacco": _tobacco, "oil": _oil, "methyl_alcohol": _methyl_alcohol,
                "passenger": _passenger}[mode]
    notes: list[str] = []
    receipt = {
        "ok": True, "mode": mode, "duty_date": day, "verification_tier": "tier3_lean4_proved",
        **evaluate(arguments, facts, day, notes),
        "rounding": ROUNDING, "notes": notes, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    guarded = apply_schedule_coverage_guard(
        receipt, fact_file=FACT_FILE, governing_date=day, schedule_label="Cap. 109 duty rates",
    )
    if guarded["verification_tier"] == "tier3_lean4_proved":
        guarded["lean_theorems"] = list(LEAN_THEOREMS_BY_MODE[mode])
    else:
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {TOOL: handle_hk_customs_duty_eval}
