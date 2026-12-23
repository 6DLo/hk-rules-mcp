"""Clean-room Cap. 622 Part 6 Distributable Profits, s.379(3) Consolidation & s.447 Dormancy Evaluator (?packs=accounting)."""

from __future__ import annotations

from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap622_consolidation_distributable.json"
RULE_ID = "companies.cap622.distributable_and_consolidation_gates"
VERIFICATION_TIER = "tier3_lean4_proved"

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap622.ConsolidationDistributable.s298_listed_haircut_never_exceeds_s297_realized_pool",
    "HKRules.Rules.Cap622.ConsolidationDistributable.solvency_gate_blocks_all_distributions_and_excess_conservation",
    "HKRules.Rules.Cap622.ConsolidationDistributable.s298_unrealized_profit_netting_isolates_distributable_headroom",
    "HKRules.Rules.Cap622.ConsolidationDistributable.s379_3_c_2019_02_01_cutoff_and_single_objection_veto",
    "HKRules.Rules.Cap622.ConsolidationDistributable.s447_dormancy_strictly_private_shares_zero_tx_and_non_s5_7",
)

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_commencement": "2014-03-03",
    "cap622_s379_3c_unanimous_consolidation_exemption": "2019-02-01",
}

SIGNED_NET_ASSETS_BOUND = 10**16
MAX_COUNT_BOUND = 10**9

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_cap622_accounting_gates_eval",
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) Part 6 distributable profits "
            "(s.297 accumulated realized-profit pool vs. s.298 listed-company net-asset & undistributable-reserve "
            "haircut + post-distribution solvency gate), s.379(3)(a)-(c) intermediate holding-company "
            "consolidation exemptions (including the 2019-02-01 s.379(3)(c) unanimous written agreement cutoff "
            "with zero Schedule 3 SME size caps), and ss. 5 / 447 dormant-company audit dispensation using "
            "exact integer HKD cents."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "financial_year_end_date": {
                    "type": "string",
                    "description": (
                        "Financial year end date in YYYY-MM-DD format (must be >= 2014-03-03 Cap. 622 "
                        "commencement; gates s.379(3)(c) at >= 2019-02-01)."
                    ),
                },
                "is_listed_company": {
                    "type": "boolean",
                    "description": "True for a listed company (triggers s.298 net-asset test and blocks s.447 dormancy).",
                },
                "accumulated_realized_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "description": "Accumulated realized profits (not previously distributed or capitalized) in integer HKD cents.",
                },
                "accumulated_realized_losses_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "description": "Accumulated realized losses (not previously written off in reduction/reorganization) in integer HKD cents.",
                },
                "accumulated_unrealized_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "default": 0,
                    "description": "Accumulated unrealized profits in integer HKD cents (s.298(2)(c) undistributable reserve for listed issuers).",
                },
                "accumulated_unrealized_losses_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "default": 0,
                    "description": "Accumulated unrealized losses in integer HKD cents.",
                },
                "called_up_share_capital_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "description": "Called-up share capital in integer HKD cents.",
                },
                "other_statutory_undistributable_reserves_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "default": 0,
                    "description": "Other reserves prohibited from distribution by ordinance or articles in integer HKD cents.",
                },
                "net_assets_cents": {
                    "type": "integer",
                    "minimum": -SIGNED_NET_ASSETS_BOUND,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "description": "Total assets minus total liabilities in signed integer HKD cents.",
                },
                "proposed_dividend_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": SIGNED_NET_ASSETS_BOUND,
                    "default": 0,
                    "description": "Proposed dividend / distribution amount in integer HKD cents.",
                },
                "post_distribution_solvency_confirmed": {
                    "type": "boolean",
                    "default": True,
                    "description": "True when directors confirm post-distribution ability to pay debts as they fall due.",
                },
                "has_subsidiaries": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the company is a holding company with one or more subsidiaries at financial year end.",
                },
                "parent_is_body_corporate": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the company itself is a subsidiary of another body corporate (required for s.379(3)).",
                },
                "is_wholly_owned_subsidiary": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if the company is a wholly-owned subsidiary of another body corporate under s.379(3)(a).",
                },
                "written_notice_at_least_6m_before_fye": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if directors notified members in writing >= 6 months before FYE of intention not to prepare consolidated statements (s.379(3)(b)).",
                },
                "member_consolidation_requests_at_3m_before_fye": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COUNT_BOUND,
                    "default": 0,
                    "description": "Count of valid written member requests for consolidated statements remaining as at 3 months before FYE (s.379(3)(b)).",
                },
                "all_members_agreed_in_writing_on_or_before_fye": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if all members agreed in writing on or before FYE not to prepare consolidated statements for that FY (s.379(3)(c), FYE >= 2019-02-01).",
                },
                "dormant_special_resolution_delivered_to_cr": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if a s.5(2) special resolution declaring dormancy has been passed and delivered to the Registrar of Companies.",
                },
                "non_exempt_accounting_transactions_count": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_COUNT_BOUND,
                    "default": 0,
                    "description": "Count of accounting transactions other than s.5(4) statutory maintenance fee exclusions.",
                },
                "is_s5_7_excluded_institution": {
                    "type": "boolean",
                    "default": False,
                    "description": (
                        "True if the company is a financial/regulated institution excluded from s.5 dormancy under "
                        "s.5(7) (e.g. bank, insurer, SFC-licensed corp, MPF trustee), is a subsidiary of an s.5(7) "
                        "institution, or was an s.5(7) institution in the preceding 5 years."
                    ),
                },
                "is_private_company_limited_by_shares": {
                    "type": "boolean",
                    "default": True,
                    "description": (
                        "True if the company is a private company limited by shares (Cap. 622 ss.5(1)/5(7) statutory "
                        "dormancy audit dispensation applies only to qualified private companies limited by shares; "
                        "unlisted public companies and companies limited by guarantee are ineligible)."
                    ),
                },
            },
            "required": [
                "financial_year_end_date",
                "is_listed_company",
                "accumulated_realized_profits_cents",
                "accumulated_realized_losses_cents",
                "called_up_share_capital_cents",
                "net_assets_cents",
            ],
        },
    }
]


def _check_nonneg_int(val: Any, name: str, max_bound: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < 0 or val > max_bound:
        raise ValueError(f"Field {name!r} must be an integer in 0..{max_bound}.")
    return val


def _check_signed_int(val: Any, name: str, bound: int) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val < -bound or val > bound:
        raise ValueError(f"Field {name!r} must be a signed integer in {-bound}..{bound}.")
    return val


def _check_bool(val: Any, name: str) -> bool:
    if not isinstance(val, bool):
        raise ValueError(f"Field {name!r} must be a boolean.")
    return val


def eval_cap622_accounting_gates(
    *,
    financial_year_end_date: str,
    is_listed_company: bool,
    accumulated_realized_profits_cents: int,
    accumulated_realized_losses_cents: int,
    accumulated_unrealized_profits_cents: int = 0,
    accumulated_unrealized_losses_cents: int = 0,
    called_up_share_capital_cents: int,
    other_statutory_undistributable_reserves_cents: int = 0,
    net_assets_cents: int,
    proposed_dividend_cents: int = 0,
    post_distribution_solvency_confirmed: bool = True,
    has_subsidiaries: bool = False,
    parent_is_body_corporate: bool = False,
    is_wholly_owned_subsidiary: bool = False,
    written_notice_at_least_6m_before_fye: bool = False,
    member_consolidation_requests_at_3m_before_fye: int = 0,
    all_members_agreed_in_writing_on_or_before_fye: bool = False,
    dormant_special_resolution_delivered_to_cr: bool = False,
    non_exempt_accounting_transactions_count: int = 0,
    is_s5_7_excluded_institution: bool = False,
    is_private_company_limited_by_shares: bool = True,
) -> dict[str, Any]:
    params = load_fact_json(FACT_FILE)
    cutoffs = params["cutoffs"]
    commencement_cutoff = str(cutoffs["cap622_commencement_date"])
    s379_3_c_cutoff = str(cutoffs["s379_3_c_unanimous_consent_effective_date"])

    fye_iso = req_iso_date(financial_year_end_date, "financial_year_end_date").isoformat()
    if fye_iso < commencement_cutoff:
        raise ValueError(
            f"Field 'financial_year_end_date' ({fye_iso}) precedes Cap. 622 commencement ({commencement_cutoff})."
        )

    listed = _check_bool(is_listed_company, "is_listed_company")
    real_prof = _check_nonneg_int(
        accumulated_realized_profits_cents, "accumulated_realized_profits_cents", SIGNED_NET_ASSETS_BOUND
    )
    real_loss = _check_nonneg_int(
        accumulated_realized_losses_cents, "accumulated_realized_losses_cents", SIGNED_NET_ASSETS_BOUND
    )
    unreal_prof = _check_nonneg_int(
        accumulated_unrealized_profits_cents, "accumulated_unrealized_profits_cents", SIGNED_NET_ASSETS_BOUND
    )
    unreal_loss = _check_nonneg_int(
        accumulated_unrealized_losses_cents, "accumulated_unrealized_losses_cents", SIGNED_NET_ASSETS_BOUND
    )
    share_cap = _check_nonneg_int(
        called_up_share_capital_cents, "called_up_share_capital_cents", SIGNED_NET_ASSETS_BOUND
    )
    other_undist = _check_nonneg_int(
        other_statutory_undistributable_reserves_cents,
        "other_statutory_undistributable_reserves_cents",
        SIGNED_NET_ASSETS_BOUND,
    )
    net_assets = _check_signed_int(net_assets_cents, "net_assets_cents", SIGNED_NET_ASSETS_BOUND)
    prop_div = _check_nonneg_int(proposed_dividend_cents, "proposed_dividend_cents", SIGNED_NET_ASSETS_BOUND)
    solvency_ok = _check_bool(post_distribution_solvency_confirmed, "post_distribution_solvency_confirmed")

    holding = _check_bool(has_subsidiaries, "has_subsidiaries")
    corp_parent = _check_bool(parent_is_body_corporate, "parent_is_body_corporate")
    wholly_owned = _check_bool(is_wholly_owned_subsidiary, "is_wholly_owned_subsidiary")
    notice_6m = _check_bool(written_notice_at_least_6m_before_fye, "written_notice_at_least_6m_before_fye")
    req_3m = _check_nonneg_int(
        member_consolidation_requests_at_3m_before_fye,
        "member_consolidation_requests_at_3m_before_fye",
        MAX_COUNT_BOUND,
    )
    unanimous_fye = _check_bool(
        all_members_agreed_in_writing_on_or_before_fye, "all_members_agreed_in_writing_on_or_before_fye"
    )
    dormant_sr = _check_bool(
        dormant_special_resolution_delivered_to_cr, "dormant_special_resolution_delivered_to_cr"
    )
    non_exempt_tx = _check_nonneg_int(
        non_exempt_accounting_transactions_count, "non_exempt_accounting_transactions_count", MAX_COUNT_BOUND
    )
    s5_7_excl = _check_bool(is_s5_7_excluded_institution, "is_s5_7_excluded_institution")
    priv_ltd_shares = _check_bool(
        is_private_company_limited_by_shares, "is_private_company_limited_by_shares"
    )

    # Part 6 Distributable Profits (ss. 297 & 298)
    s297_realized_pool_cents = max(0, real_prof - real_loss)
    s298_applies = listed
    undistributable_reserves_cents = max(0, unreal_prof - unreal_loss) + other_undist
    s298_net_asset_headroom_cents: int | None = (
        max(0, net_assets - share_cap - undistributable_reserves_cents) if listed else None
    )

    warnings: list[str] = []
    if not solvency_ok:
        max_distributable_dividend_cents = 0
        governing_distribution_constraint = "solvency_block"
    elif listed and s298_net_asset_headroom_cents is not None and s298_net_asset_headroom_cents < s297_realized_pool_cents:
        max_distributable_dividend_cents = s298_net_asset_headroom_cents
        governing_distribution_constraint = "s298_listed_net_assets"
        warnings.append(
            "Cap. 622 s.298 listed-company net-asset ceiling restricts distributable dividend below the s.297 realized-profit pool."
        )
    else:
        max_distributable_dividend_cents = s297_realized_pool_cents
        governing_distribution_constraint = "s297_realized_profits"

    proposed_dividend_lawful = solvency_ok and (prop_div <= max_distributable_dividend_cents)
    dividend_excess_over_cap_cents = max(0, prop_div - max_distributable_dividend_cents)

    # s.379(3) Intermediate Holding Company Consolidation Gates
    s379_3_c_in_force = fye_iso >= s379_3_c_cutoff
    if not holding:
        s379_3_consolidation_exempt = False
        s379_3_exemption_basis = "not_holding_company"
        consolidation_required = False
    else:
        if corp_parent and wholly_owned:
            s379_3_consolidation_exempt = True
            s379_3_exemption_basis = "s379_3_a_wholly_owned"
        elif corp_parent and notice_6m and (req_3m == 0):
            s379_3_consolidation_exempt = True
            s379_3_exemption_basis = "s379_3_b_6m_notice_zero_objection"
        elif corp_parent and s379_3_c_in_force and unanimous_fye:
            s379_3_consolidation_exempt = True
            s379_3_exemption_basis = "s379_3_c_unanimous_written_agreement"
            warnings.append(
                "Cap. 622 s.379(3)(c) (effective 2019-02-01) exempts intermediate holding companies by 100% written member agreement with no Schedule 3 size cap."
            )
        else:
            s379_3_consolidation_exempt = False
            s379_3_exemption_basis = "none"
            if corp_parent and (not s379_3_c_in_force) and unanimous_fye:
                warnings.append(
                    "Cap. 622 s.379(3)(c) unanimous written agreement consolidation exemption commenced on 2019-02-01 and is unavailable for earlier financial year ends."
                )
        consolidation_required = not s379_3_consolidation_exempt

    # ss. 5 & 447 Dormant Company Audit Dispensation (private companies limited by shares only; Cap. 622 ss.5(1)/5(7))
    s447_dormant_audit_exempt = (
        (not listed)
        and priv_ltd_shares
        and (not s5_7_excl)
        and dormant_sr
        and (non_exempt_tx == 0)
    )

    out: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "lean_theorems": list(LEAN_THEOREMS),
        "regime_applied": "Companies Ordinance (Cap. 622) Part 6 (ss. 290-303), s.379(3) & s.447",
        "financial_year_end_date": fye_iso,
        "is_listed_company": listed,
        "s297_realized_pool_cents": s297_realized_pool_cents,
        "s298_applies": s298_applies,
        "undistributable_reserves_cents": undistributable_reserves_cents,
        "s298_net_asset_headroom_cents": s298_net_asset_headroom_cents,
        "max_distributable_dividend_cents": max_distributable_dividend_cents,
        "governing_distribution_constraint": governing_distribution_constraint,
        "proposed_dividend_cents": prop_div,
        "post_distribution_solvency_confirmed": solvency_ok,
        "proposed_dividend_lawful": proposed_dividend_lawful,
        "dividend_excess_over_cap_cents": dividend_excess_over_cap_cents,
        "has_subsidiaries": holding,
        "s379_3_c_in_force": s379_3_c_in_force,
        "s379_3_consolidation_exempt": s379_3_consolidation_exempt,
        "s379_3_exemption_basis": s379_3_exemption_basis,
        "consolidation_required": consolidation_required,
        "is_private_company_limited_by_shares": priv_ltd_shares,
        "s447_dormant_audit_exempt": s447_dormant_audit_exempt,
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if warnings:
        out["stale_weight_warning"] = " | ".join(warnings)
    return out


def handle_hk_cap622_accounting_gates_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if "financial_year_end_date" not in arguments or arguments["financial_year_end_date"] is None:
        raise ValueError("Missing required string field: financial_year_end_date")
    fye_iso = req_iso_date(arguments["financial_year_end_date"], "financial_year_end_date").isoformat()

    if "is_listed_company" not in arguments or arguments["is_listed_company"] is None:
        raise ValueError("Missing required boolean field: is_listed_company")
    is_listed_company = req_bool(arguments, "is_listed_company", default=False)

    real_prof = req_int(
        arguments, "accumulated_realized_profits_cents", min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    real_loss = req_int(
        arguments, "accumulated_realized_losses_cents", min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    unreal_prof = req_int(
        arguments, "accumulated_unrealized_profits_cents", default=0, min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    unreal_loss = req_int(
        arguments, "accumulated_unrealized_losses_cents", default=0, min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    share_cap = req_int(
        arguments, "called_up_share_capital_cents", min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    other_undist = req_int(
        arguments,
        "other_statutory_undistributable_reserves_cents",
        default=0,
        min_val=0,
        max_val=SIGNED_NET_ASSETS_BOUND,
    )
    net_assets = req_int(
        arguments, "net_assets_cents", min_val=-SIGNED_NET_ASSETS_BOUND, max_val=SIGNED_NET_ASSETS_BOUND
    )
    prop_div = req_int(
        arguments, "proposed_dividend_cents", default=0, min_val=0, max_val=SIGNED_NET_ASSETS_BOUND
    )
    solvency_ok = req_bool(arguments, "post_distribution_solvency_confirmed", default=True)

    has_subsidiaries = req_bool(arguments, "has_subsidiaries", default=False)
    parent_is_body_corporate = req_bool(arguments, "parent_is_body_corporate", default=False)
    is_wholly_owned_subsidiary = req_bool(arguments, "is_wholly_owned_subsidiary", default=False)
    written_notice_6m = req_bool(arguments, "written_notice_at_least_6m_before_fye", default=False)
    member_req_3m = req_int(
        arguments,
        "member_consolidation_requests_at_3m_before_fye",
        default=0,
        min_val=0,
        max_val=MAX_COUNT_BOUND,
    )
    all_members_agreed = req_bool(arguments, "all_members_agreed_in_writing_on_or_before_fye", default=False)

    dormant_sr = req_bool(arguments, "dormant_special_resolution_delivered_to_cr", default=False)
    non_exempt_tx = req_int(
        arguments,
        "non_exempt_accounting_transactions_count",
        default=0,
        min_val=0,
        max_val=MAX_COUNT_BOUND,
    )
    is_s5_7_excl = req_bool(arguments, "is_s5_7_excluded_institution", default=False)
    is_priv_ltd_shares = req_bool(arguments, "is_private_company_limited_by_shares", default=True)

    return eval_cap622_accounting_gates(
        financial_year_end_date=fye_iso,
        is_listed_company=is_listed_company,
        accumulated_realized_profits_cents=real_prof,
        accumulated_realized_losses_cents=real_loss,
        accumulated_unrealized_profits_cents=unreal_prof,
        accumulated_unrealized_losses_cents=unreal_loss,
        called_up_share_capital_cents=share_cap,
        other_statutory_undistributable_reserves_cents=other_undist,
        net_assets_cents=net_assets,
        proposed_dividend_cents=prop_div,
        post_distribution_solvency_confirmed=solvency_ok,
        has_subsidiaries=has_subsidiaries,
        parent_is_body_corporate=parent_is_body_corporate,
        is_wholly_owned_subsidiary=is_wholly_owned_subsidiary,
        written_notice_at_least_6m_before_fye=written_notice_6m,
        member_consolidation_requests_at_3m_before_fye=member_req_3m,
        all_members_agreed_in_writing_on_or_before_fye=all_members_agreed,
        dormant_special_resolution_delivered_to_cr=dormant_sr,
        non_exempt_accounting_transactions_count=non_exempt_tx,
        is_s5_7_excluded_institution=is_s5_7_excl,
        is_private_company_limited_by_shares=is_priv_ltd_shares,
    )


HANDLERS = {"hk_cap622_accounting_gates_eval": handle_hk_cap622_accounting_gates_eval}
