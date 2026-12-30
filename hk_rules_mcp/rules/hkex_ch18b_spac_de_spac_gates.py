"""Clean-room HKEX Main Board Listing Rules Ch. 18B SPAC & De-SPAC Gates Evaluator (?packs=securities)."""

from __future__ import annotations

import calendar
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

PACK = "securities"
FACT_FILE = "facts/hkex_ch18b_spac_de_spac_gates.json"
RULE_ID = "hkex.ch18b_spac_de_spac_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

MODES = ("spac_ipo", "de_spac_deadlines", "de_spac_pipe")

MAX_MONEY_CENTS = 10**16
MAX_PRICE_CENTS = 10**12
MAX_SHARES = 10**15
MAX_INVESTORS = 100_000
MAX_SOPH_INVESTORS = 10_000
MAX_BPS = 10_000
MAX_EXTENSION_MONTHS = 6

_COMMON_KEYS = frozenset({"mode", "evaluation_date"})
_SPAC_IPO_REQUIRED = frozenset(
    {
        "ipo_gross_proceeds_cents",
        "share_issue_price_cents",
        "escrow_funded_cents",
        "professional_investors_count",
        "institutional_pi_count",
        "institutional_pi_holding_bps",
        "total_shares_at_listing",
        "promoter_shares_issued",
        "total_warrant_underlying_shares",
    }
)
_SPAC_IPO_OPTIONAL = frozenset(
    {
        "earn_out_shares_max",
        "promoter_warrant_issue_price_cents",
    }
)
_DEADLINES_REQUIRED = frozenset({"listing_date"})
_DEADLINES_OPTIONAL = frozenset(
    {
        "announcement_date",
        "completion_date",
        "announcement_extension_months",
        "completion_extension_months",
        "extension_shareholder_approved",
        "extension_exchange_approved",
    }
)
_PIPE_REQUIRED = frozenset(
    {
        "ipo_gross_proceeds_cents",
        "target_fair_market_value_cents",
        "target_negotiated_value_cents",
        "independent_pipe_cents",
        "sophisticated_pipe_cents",
        "sophisticated_investors_count",
    }
)

_MODE_ALLOWED: dict[str, frozenset[str]] = {
    "spac_ipo": _COMMON_KEYS | _SPAC_IPO_REQUIRED | _SPAC_IPO_OPTIONAL,
    "de_spac_deadlines": _COMMON_KEYS | _DEADLINES_REQUIRED | _DEADLINES_OPTIONAL,
    "de_spac_pipe": _COMMON_KEYS | _PIPE_REQUIRED,
}
_ALL_KNOWN_KEYS = frozenset().union(*_MODE_ALLOWED.values())

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_ipo_proceeds_monotone",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_promoter_cap_implies_combined_cap_when_no_earnout",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_warrant_dilution_cap_antitone",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.spac_open_market_pi_requires_institutional_share",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_tier_bps_antitone_in_nv",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_temp_mod_le_baseline_required",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_temp_mod_cap_exact_hk500m",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.pipe_post_window_steps_down_tier",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.despac_extension_requires_both_approvals",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.despac_return_funds_iff_suspension",
    "HKRules.Rules.HKEX.Ch18bSpacDeSpac.add_months_clamped_preserves_calendar_validity",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "hkex_ch18b_spac_regime": "2022-01-01",
    "hkex_ch18b_pipe_temp_mod_start": "2024-09-01",
    "hkex_ch18b_pipe_temp_mod_end": "2027-08-31",
}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_hkex_ch18b_spac_eval",
        "description": (
            "Evaluates HKEX Main Board Listing Rules Chapter 18B SPAC fundraising, de-SPAC deadlines, "
            "and independent PIPE gates using exact integer arithmetic (0 floats). Covers spac_ipo "
            "(MB LR 18B.05/07/08/16/23/29/30: HK$1B proceeds, HK$10 price, 100% escrow, >=75 PI / >=20 "
            "institutional holding >=75%, 20% promoter / 30% earn-out / 50% warrant dilution caps, 10% "
            "promoter warrant issue price), de_spac_deadlines (18B.69-74: 24m announcement, 36m completion, "
            "+6m extension with independent ordinary resolution + Exchange approval, suspension & 1m fund "
            "return), and de_spac_pipe (18B.39/41/42: 80% target FMV, 25%/15%/10%/7.5% PIPE tiers, "
            "2024-09-01..2027-08-31 joint SFC/HKEX HK$500M cap, >=50% from >=3 sophisticated investors)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": list(MODES),
                    "description": "Evaluation mode: 'spac_ipo', 'de_spac_deadlines', or 'de_spac_pipe'.",
                },
                "evaluation_date": {
                    "type": "string",
                    "description": "Canonical YYYY-MM-DD evaluation date (>= 2022-01-01, no whitespace).",
                },
                "ipo_gross_proceeds_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "Gross IPO proceeds raised in HKD cents (modes: spac_ipo, de_spac_pipe; >= 1 in de_spac_pipe).",
                },
                "share_issue_price_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRICE_CENTS,
                    "description": "SPAC share IPO issue price in HKD cents (mode: spac_ipo; min HK$10 = 1000).",
                },
                "escrow_funded_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "Ring-fenced HK escrow balance in HKD cents (mode: spac_ipo; MB LR 18B.16).",
                },
                "professional_investors_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_INVESTORS,
                    "description": "Total Professional Investors allocated SPAC securities (mode: spac_ipo; min 75).",
                },
                "institutional_pi_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_INVESTORS,
                    "description": "Institutional Professional Investors allocated securities (mode: spac_ipo; min 20, <= professional_investors_count).",
                },
                "institutional_pi_holding_bps": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_BPS,
                    "description": "Share of listing securities held by institutional PIs in bps (mode: spac_ipo; min 7500).",
                },
                "total_shares_at_listing": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_SHARES,
                    "description": "Total SPAC shares in issue at listing (mode: spac_ipo).",
                },
                "promoter_shares_issued": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Promoter Shares issued at listing (mode: spac_ipo; max 20% under MB LR 18B.29(1)).",
                },
                "earn_out_shares_max": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "default": 0,
                    "description": "Maximum promoter earn-out shares (mode: spac_ipo; Note 1 to 18B.29(1) combined max 30%).",
                },
                "total_warrant_underlying_shares": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SHARES,
                    "description": "Underlying shares for all SPAC + promoter warrants (mode: spac_ipo; max 50% under MB LR 18B.23).",
                },
                "promoter_warrant_issue_price_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_PRICE_CENTS,
                    "default": 0,
                    "description": "Promoter warrant issue price in HKD cents (mode: spac_ipo; min 10% of share issue price under MB LR 18B.30(1)).",
                },
                "listing_date": {
                    "type": "string",
                    "description": "SPAC initial listing date in canonical YYYY-MM-DD (mode: de_spac_deadlines).",
                },
                "announcement_date": {
                    "type": ["string", "null"],
                    "description": "De-SPAC announcement date in canonical YYYY-MM-DD or null if unannounced (mode: de_spac_deadlines).",
                },
                "completion_date": {
                    "type": ["string", "null"],
                    "description": "De-SPAC completion date in canonical YYYY-MM-DD or null if incomplete (mode: de_spac_deadlines).",
                },
                "announcement_extension_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_EXTENSION_MONTHS,
                    "default": 0,
                    "description": "Requested announcement deadline extension in months (mode: de_spac_deadlines; max 6).",
                },
                "completion_extension_months": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_EXTENSION_MONTHS,
                    "default": 0,
                    "description": "Requested completion deadline extension in months (mode: de_spac_deadlines; max 6).",
                },
                "extension_shareholder_approved": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if independent ordinary resolution approved extension (mode: de_spac_deadlines; MB LR 18B.71).",
                },
                "extension_exchange_approved": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if HKEX granted extension approval (mode: de_spac_deadlines; MB LR 18B.72).",
                },
                "target_fair_market_value_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "De-SPAC target fair market value in HKD cents (mode: de_spac_pipe; min 80% of IPO proceeds).",
                },
                "target_negotiated_value_cents": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "De-SPAC target negotiated value ('A') in HKD cents (mode: de_spac_pipe; MB LR 18B.41).",
                },
                "independent_pipe_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "Total independent third-party PIPE investment in HKD cents (mode: de_spac_pipe).",
                },
                "sophisticated_pipe_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MONEY_CENTS,
                    "description": "Portion of PIPE from sophisticated investors in HKD cents (mode: de_spac_pipe; <= independent_pipe_cents).",
                },
                "sophisticated_investors_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_SOPH_INVESTORS,
                    "description": "Count of qualifying sophisticated investors (AUM/fund >= HK$8B) (mode: de_spac_pipe; min 3).",
                },
            },
            "required": ["mode", "evaluation_date"],
            "additionalProperties": False,
        },
    }
]


def _req_canonical_iso(arguments: dict[str, Any], field: str, *, allow_none: bool = False) -> dt.date | None:
    if field not in arguments:
        if allow_none:
            return None
        raise ValueError(f"Field {field!r} is required.")
    raw = arguments[field]
    if raw is None:
        if allow_none:
            return None
        raise ValueError(f"Field {field!r} cannot be null.")
    if not isinstance(raw, str):
        raise ValueError(f"Field {field!r} must be a YYYY-MM-DD string.")
    if any(ch.isspace() for ch in raw):
        raise ValueError(f"Field {field!r} must be strict canonical YYYY-MM-DD without whitespace.")
    parsed = req_iso_date(raw, field)
    if raw != parsed.isoformat():
        raise ValueError(f"Field {field!r} must use strict canonical YYYY-MM-DD format.")
    return parsed


def _add_months_clamped(d: dt.date, months: int) -> dt.date:
    total = (d.year * 12 + (d.month - 1)) + months
    ny = total // 12
    nm = (total % 12) + 1
    nd = min(d.day, calendar.monthrange(ny, nm)[1])
    return dt.date(ny, nm, nd)


def _ceil_bps_amount(value_cents: int, bps: int, bps_scale: int) -> int:
    return (value_cents * bps + bps_scale - 1) // bps_scale


def handle_hk_hkex_ch18b_spac_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALL_KNOWN_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")

    mode = req_enum(arguments, "mode", MODES)
    allowed = _MODE_ALLOWED[mode]
    inactive = sorted(set(arguments) - allowed)
    if inactive:
        raise ValueError(f"Argument(s) not permitted for mode {mode!r}: {', '.join(inactive)}")

    params = load_fact_json(FACT_FILE)
    bps_scale = int(params["bps_scale"])
    cutoffs = params["cutoffs"]
    ch18b_eff_iso = str(cutoffs["ch18b_effective_date"])
    temp_start_iso = str(cutoffs["pipe_temp_mod_start_date"])
    temp_end_iso = str(cutoffs["pipe_temp_mod_end_date"])

    eval_date = _req_canonical_iso(arguments, "evaluation_date")
    assert eval_date is not None
    eval_iso = eval_date.isoformat()
    if eval_iso < ch18b_eff_iso:
        raise ValueError(
            f"evaluation_date must be on or after {ch18b_eff_iso} (HKEX Chapter 18B effective date)."
        )

    base_receipt: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "mode": mode,
        "evaluation_date": eval_iso,
        "module_ref": str(params["module"]),
        "rule_ref": str(params["rule_ref"]),
        "ch18b_effective_date": ch18b_eff_iso,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }

    if mode == "spac_ipo":
        for key in sorted(_SPAC_IPO_REQUIRED):
            if key not in arguments:
                raise ValueError(f"Field {key!r} is required for mode 'spac_ipo'.")
        for key in _SPAC_IPO_REQUIRED | _SPAC_IPO_OPTIONAL:
            if key in arguments and arguments[key] is None:
                raise ValueError(f"Field {key!r} cannot be null.")

        cfg = params["spac_ipo"]
        min_proceeds = int(cfg["min_gross_proceeds_cents"])
        min_price = int(cfg["min_share_issue_price_cents"])
        min_pi = int(cfg["min_professional_investors"])
        min_inst_pi = int(cfg["min_institutional_pi"])
        min_inst_bps = int(cfg["min_institutional_pi_holding_bps"])
        max_prom_bps = int(cfg["max_promoter_shares_bps"])
        max_comb_bps = int(cfg["max_promoter_combined_earnout_bps"])
        max_warr_bps = int(cfg["max_warrant_dilution_bps"])
        min_pw_price_bps = int(cfg["min_promoter_warrant_price_bps"])

        gross_proceeds = req_int(arguments, "ipo_gross_proceeds_cents", min_val=0, max_val=MAX_MONEY_CENTS)
        share_price = req_int(arguments, "share_issue_price_cents", min_val=0, max_val=MAX_PRICE_CENTS)
        escrow_funded = req_int(arguments, "escrow_funded_cents", min_val=0, max_val=MAX_MONEY_CENTS)
        pi_count = req_int(arguments, "professional_investors_count", min_val=0, max_val=MAX_INVESTORS)
        inst_pi_count = req_int(arguments, "institutional_pi_count", min_val=0, max_val=MAX_INVESTORS)
        inst_holding_bps = req_int(arguments, "institutional_pi_holding_bps", min_val=0, max_val=MAX_BPS)
        total_shares = req_int(arguments, "total_shares_at_listing", min_val=1, max_val=MAX_SHARES)
        promoter_shares = req_int(arguments, "promoter_shares_issued", min_val=0, max_val=MAX_SHARES)
        earn_out_max = req_int(arguments, "earn_out_shares_max", default=0, min_val=0, max_val=MAX_SHARES)
        warrant_shares = req_int(arguments, "total_warrant_underlying_shares", min_val=0, max_val=MAX_SHARES)
        pw_price = req_int(arguments, "promoter_warrant_issue_price_cents", default=0, min_val=0, max_val=MAX_PRICE_CENTS)

        if inst_pi_count > pi_count:
            raise ValueError("institutional_pi_count cannot exceed professional_investors_count.")
        if promoter_shares > total_shares:
            raise ValueError("promoter_shares_issued cannot exceed total_shares_at_listing.")

        meets_proceeds = gross_proceeds >= min_proceeds
        meets_price = share_price >= min_price
        meets_escrow = escrow_funded >= gross_proceeds
        meets_open_market = (
            pi_count >= min_pi
            and inst_pi_count >= min_inst_pi
            and inst_holding_bps >= min_inst_bps
        )
        within_prom_20 = promoter_shares * bps_scale <= max_prom_bps * total_shares
        within_prom_comb_30 = (promoter_shares + earn_out_max) * bps_scale <= max_comb_bps * total_shares
        within_warrant_50 = warrant_shares * bps_scale <= max_warr_bps * total_shares
        meets_pw_price = pw_price * bps_scale >= min_pw_price_bps * share_price

        mode_compliant = (
            meets_proceeds
            and meets_price
            and meets_escrow
            and meets_open_market
            and within_prom_20
            and within_prom_comb_30
            and within_warrant_50
            and meets_pw_price
        )

        base_receipt.update(
            {
                "ipo_gross_proceeds_cents": gross_proceeds,
                "share_issue_price_cents": share_price,
                "escrow_funded_cents": escrow_funded,
                "professional_investors_count": pi_count,
                "institutional_pi_count": inst_pi_count,
                "institutional_pi_holding_bps": inst_holding_bps,
                "total_shares_at_listing": total_shares,
                "promoter_shares_issued": promoter_shares,
                "earn_out_shares_max": earn_out_max,
                "total_warrant_underlying_shares": warrant_shares,
                "promoter_warrant_issue_price_cents": pw_price,
                "promoter_shares_bps_floor": (promoter_shares * bps_scale) // total_shares,
                "promoter_combined_bps_floor": ((promoter_shares + earn_out_max) * bps_scale) // total_shares,
                "warrant_dilution_bps_floor": (warrant_shares * bps_scale) // total_shares,
                "meets_min_ipo_proceeds": meets_proceeds,
                "meets_min_share_price": meets_price,
                "meets_escrow_100pct": meets_escrow,
                "meets_open_market_pi": meets_open_market,
                "within_promoter_share_cap_20pct": within_prom_20,
                "within_promoter_combined_cap_30pct": within_prom_comb_30,
                "within_warrant_dilution_cap_50pct": within_warrant_50,
                "meets_promoter_warrant_min_price_10pct": meets_pw_price,
                "mode_compliant": mode_compliant,
            }
        )
        return base_receipt

    if mode == "de_spac_deadlines":
        for key in (
            "announcement_extension_months",
            "completion_extension_months",
            "extension_shareholder_approved",
            "extension_exchange_approved",
        ):
            if key in arguments and arguments[key] is None:
                raise ValueError(f"Field {key!r} cannot be null.")

        cfg = params["de_spac_deadlines"]
        ann_months = int(cfg["announcement_months"])
        comp_months = int(cfg["completion_months"])
        max_ext_months = int(cfg["max_extension_months"])
        return_within_months = int(cfg["return_of_funds_months"])

        listing_date = _req_canonical_iso(arguments, "listing_date")
        assert listing_date is not None
        listing_iso = listing_date.isoformat()
        if listing_iso < ch18b_eff_iso:
            raise ValueError(
                f"listing_date must be on or after {ch18b_eff_iso} (HKEX Chapter 18B effective date)."
            )
        if listing_date > eval_date:
            raise ValueError("listing_date cannot be after evaluation_date.")

        ann_date = _req_canonical_iso(arguments, "announcement_date", allow_none=True)
        comp_date = _req_canonical_iso(arguments, "completion_date", allow_none=True)

        if ann_date is not None:
            if ann_date < listing_date:
                raise ValueError("announcement_date cannot be before listing_date.")
            if ann_date > eval_date:
                raise ValueError("announcement_date cannot be after evaluation_date.")
        if comp_date is not None:
            if ann_date is None:
                raise ValueError("completion_date requires announcement_date to be provided.")
            if comp_date < ann_date:
                raise ValueError("completion_date cannot be before announcement_date.")
            if comp_date > eval_date:
                raise ValueError("completion_date cannot be after evaluation_date.")

        ann_ext_req = req_int(
            arguments,
            "announcement_extension_months",
            default=0,
            min_val=0,
            max_val=max_ext_months,
        )
        comp_ext_req = req_int(
            arguments,
            "completion_extension_months",
            default=0,
            min_val=0,
            max_val=max_ext_months,
        )
        ext_sh_ok = req_bool(arguments, "extension_shareholder_approved", default=False)
        ext_ex_ok = req_bool(arguments, "extension_exchange_approved", default=False)

        ext_valid = ext_sh_ok and ext_ex_ok
        eff_ann_ext = ann_ext_req if ext_valid else 0
        eff_comp_ext = comp_ext_req if ext_valid else 0

        base_ann_dl = _add_months_clamped(listing_date, ann_months)
        eff_ann_dl = _add_months_clamped(listing_date, ann_months + eff_ann_ext)
        base_comp_dl = _add_months_clamped(listing_date, comp_months)
        eff_comp_dl = _add_months_clamped(listing_date, comp_months + eff_comp_ext)

        ann_breached = (ann_date is not None and ann_date > eff_ann_dl) or (
            ann_date is None and eval_date > eff_ann_dl
        )
        comp_breached = (comp_date is not None and comp_date > eff_comp_dl) or (
            comp_date is None and eval_date > eff_comp_dl
        )
        ann_met = ann_date is not None and ann_date <= eff_ann_dl
        comp_met = comp_date is not None and comp_date <= eff_comp_dl

        suspension_triggered = ann_breached or comp_breached
        return_required = suspension_triggered
        if suspension_triggered:
            deadline_status = "breached_liquidation_triggered"
        elif comp_date is not None:
            deadline_status = "completed_on_time"
        elif ann_date is not None:
            deadline_status = "announced_pending_completion"
        else:
            deadline_status = "pending_announcement"

        base_receipt.update(
            {
                "listing_date": listing_iso,
                "announcement_date": ann_date.isoformat() if ann_date is not None else None,
                "completion_date": comp_date.isoformat() if comp_date is not None else None,
                "announcement_extension_months": ann_ext_req,
                "completion_extension_months": comp_ext_req,
                "extension_shareholder_approved": ext_sh_ok,
                "extension_exchange_approved": ext_ex_ok,
                "extension_approved": ext_valid,
                "effective_announcement_extension_months": eff_ann_ext,
                "effective_completion_extension_months": eff_comp_ext,
                "base_announcement_deadline": base_ann_dl.isoformat(),
                "effective_announcement_deadline": eff_ann_dl.isoformat(),
                "base_completion_deadline": base_comp_dl.isoformat(),
                "effective_completion_deadline": eff_comp_dl.isoformat(),
                "announcement_met": ann_met,
                "completion_met": comp_met,
                "announcement_breached": ann_breached,
                "completion_breached": comp_breached,
                "trading_suspension_triggered": suspension_triggered,
                "return_of_funds_required": return_required,
                "return_of_funds_within_months": return_within_months if return_required else 0,
                "deadline_status": deadline_status,
                "mode_compliant": not suspension_triggered,
            }
        )
        return base_receipt

    # mode == "de_spac_pipe"
    for key in sorted(_PIPE_REQUIRED):
        if key not in arguments:
            raise ValueError(f"Field {key!r} is required for mode 'de_spac_pipe'.")
        if arguments[key] is None:
            raise ValueError(f"Field {key!r} cannot be null.")

    cfg = params["de_spac_pipe"]
    min_fmv_bps = int(cfg["min_target_fmv_bps"])
    temp_mod_cap = int(cfg["temp_mod_cap_cents"])
    soph_min_bps = int(cfg["sophisticated_min_share_bps"])
    soph_min_count = int(cfg["sophisticated_min_investors"])
    soph_min_aum = int(cfg["sophisticated_min_aum_hkd_cents"])
    tiers = cfg["tiers"]
    lt_2b_cutoff = int(tiers["lt_2b_cutoff_cents"])
    lt_2b_bps = int(tiers["lt_2b_bps"])
    lt_5b_cutoff = int(tiers["lt_5b_cutoff_cents"])
    lt_5b_bps = int(tiers["lt_5b_bps"])
    lt_7b_cutoff = int(tiers["lt_7b_cutoff_cents"])
    lt_7b_bps = int(tiers["lt_7b_bps"])
    gte_7b_bps = int(tiers["gte_7b_bps"])

    gross_proceeds = req_int(arguments, "ipo_gross_proceeds_cents", min_val=1, max_val=MAX_MONEY_CENTS)
    target_fmv = req_int(arguments, "target_fair_market_value_cents", min_val=0, max_val=MAX_MONEY_CENTS)
    target_nv = req_int(arguments, "target_negotiated_value_cents", min_val=1, max_val=MAX_MONEY_CENTS)
    ind_pipe = req_int(arguments, "independent_pipe_cents", min_val=0, max_val=MAX_MONEY_CENTS)
    soph_pipe = req_int(arguments, "sophisticated_pipe_cents", min_val=0, max_val=MAX_MONEY_CENTS)
    soph_count = req_int(arguments, "sophisticated_investors_count", min_val=0, max_val=MAX_SOPH_INVESTORS)

    if soph_pipe > ind_pipe:
        raise ValueError("sophisticated_pipe_cents cannot exceed independent_pipe_cents.")

    if target_nv < lt_2b_cutoff:
        required_bps = lt_2b_bps
        nv_tier = "lt_2b"
    elif target_nv < lt_5b_cutoff:
        required_bps = lt_5b_bps
        nv_tier = "2b_to_lt_5b"
    elif target_nv < lt_7b_cutoff:
        required_bps = lt_7b_bps
        nv_tier = "5b_to_lt_7b"
    else:
        required_bps = gte_7b_bps
        nv_tier = "gte_7b"

    pct_required_cents = _ceil_bps_amount(target_nv, required_bps, bps_scale)
    temp_mod_active = temp_start_iso <= eval_iso <= temp_end_iso
    if temp_mod_active:
        eff_required_cents = min(pct_required_cents, temp_mod_cap)
        temp_mod_cap_binding = pct_required_cents > temp_mod_cap
        pipe_regime = "ch18b_pipe_2024_temp_modification"
    else:
        eff_required_cents = pct_required_cents
        temp_mod_cap_binding = False
        pipe_regime = "ch18b_pipe_baseline_18b41"

    meets_fmv_80 = target_fmv * bps_scale >= min_fmv_bps * gross_proceeds
    meets_pipe_min = ind_pipe >= eff_required_cents
    meets_soph_50 = soph_pipe * bps_scale >= soph_min_bps * eff_required_cents
    meets_soph_count = soph_count >= soph_min_count
    mode_compliant = meets_fmv_80 and meets_pipe_min and meets_soph_50 and meets_soph_count

    base_receipt.update(
        {
            "pipe_regime": pipe_regime,
            "temp_mod_start_date": temp_start_iso,
            "temp_mod_end_date": temp_end_iso,
            "temp_mod_active": temp_mod_active,
            "temp_mod_cap_cents": temp_mod_cap,
            "temp_mod_cap_binding": temp_mod_cap_binding,
            "ipo_gross_proceeds_cents": gross_proceeds,
            "target_fair_market_value_cents": target_fmv,
            "target_negotiated_value_cents": target_nv,
            "negotiated_value_tier": nv_tier,
            "required_pipe_bps": required_bps,
            "pct_required_pipe_cents": pct_required_cents,
            "effective_required_pipe_cents": eff_required_cents,
            "independent_pipe_cents": ind_pipe,
            "sophisticated_pipe_cents": soph_pipe,
            "sophisticated_investors_count": soph_count,
            "sophisticated_min_aum_hkd_cents": soph_min_aum,
            "meets_target_fmv_80pct": meets_fmv_80,
            "meets_independent_pipe_min": meets_pipe_min,
            "meets_sophisticated_share_50pct": meets_soph_50,
            "meets_sophisticated_count_3": meets_soph_count,
            "mode_compliant": mode_compliant,
        }
    )
    return apply_schedule_coverage_guard(
        base_receipt,
        fact_file=FACT_FILE,
        governing_date=eval_iso,
        schedule_label="HKEX Chapter 18B De-SPAC PIPE temporary modification parameters",
    )


HANDLERS = {"hk_hkex_ch18b_spac_eval": handle_hk_hkex_ch18b_spac_eval}
