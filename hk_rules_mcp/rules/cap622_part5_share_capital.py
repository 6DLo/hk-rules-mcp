"""Clean-room Cap. 622 Part 5 Share Capital Transactions Evaluator (?packs=accounting).

Covers:
- Court-free reduction of share capital (ss. 204-207, 215-225, s. 622; Forms NSC17, NSC19)
- Share redemption / buy-back out of capital (ss. 204-207, 257-266, 270, s. 622; Forms NSC17, NSC2)
- Financial assistance authorization tracks:
  * Track 1: Board-only 5% safe harbour (s. 283)
  * Track 2: Unanimous members' written resolution (s. 284)
  * Track 3: Ordinary resolution with 28-day court restraint window (ss. 285-289; Form NSC9)
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from hk_rules_mcp.rules import fact_pin_for, load_fact_json, req_bool, req_enum, req_int, req_iso_date

PACK = "accounting"
FACT_FILE = "facts/cap622_part5_share_capital.json"
RULE_ID = "companies.cap622.part5_share_capital"
VERIFICATION_TIER = "tier3_lean4_proved"

TRANSACTION_TYPES = (
    "capital_reduction",
    "buyback_out_of_capital",
    "fa_s283_5pct",
    "fa_s284_unanimous",
    "fa_s285_ordinary",
)

FA_TYPES = frozenset({"fa_s283_5pct", "fa_s284_unanimous", "fa_s285_ordinary"})

MAX_DIRECTORS = 10_000
MAX_AMOUNT_CENTS = 10**16
MAX_VOTES = 10**15
MAX_MEMBERS = 10**9

STATUTORY_CUTOFFS: dict[str, str] = {
    "cap622_part5_commencement": "2014-03-03",
}

LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_sr_and_5_to_7_week_window",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_opposed_s225_15day_window",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_sr_reg_and_nsc2_15day_bounds",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_part5_nsc17_before_notice",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s283_aggregate_5pct_safe_harbour",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_nsc17_all_directors_vs_s283_favour",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s285_28day_minority_gate",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_fa_12month_solvency_validity",
    "HKRules.Rules.Cap622.Part5ShareCapital.cap622_s283_notice_and_s286_nsc9_and_s289_order_bounds",
)

_ALLOWED_KEYS = frozenset(
    {
        "transaction_type",
        "solvency_statement_date",
        "total_directors",
        "signed_directors",
        "directors_voting_in_favour",
        "solvency_test_12m_cashflow_passed",
        "board_resolution_date",
        "resolution_date",
        "sr_registration_date",
        "earliest_notice_date",
        "nsc17_filing_date",
        "completion_date",
        "court_objection_filed",
        "court_order_date",
        "share_delivery_date",
        "nsc2_filing_date",
        "shareholders_funds_cents",
        "new_assistance_cents",
        "prior_unrepaid_s283_cents",
        "member_notice_date",
        "unanimous_written_approval",
        "limited_by_shares",
        "total_voting_rights",
        "dissenting_voting_rights",
        "total_members",
        "dissenting_members",
        "court_application_served_date",
        "nsc9_filing_date",
        "court_order_filing_date",
    }
)

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_share_capital_part5_eval",
        "description": (
            "Evaluates Hong Kong Companies Ordinance (Cap. 622) Part 5 share capital transaction gates "
            "using exact integer arithmetic (0 floats): court-free capital reduction (ss. 215-225; Forms "
            "NSC17 & NSC19), buy-back/redemption out of capital (ss. 257-266, 270; Forms NSC17 & NSC2), "
            "15-day special resolution window, day-36-to-49 (after 5 weeks, <=7 weeks) unopposed window, "
            "15-day SR/NSC2/s.225/s.289 filings, and financial assistance tracks: s.283 cumulative 5% "
            "shareholders'-funds safe harbour, s.284 unanimous written resolution, and s.285-289 ordinary "
            "resolution with 14-day info notice, 28-day waiting period, 5% voting/headcount court standing, "
            "and 7-day Form NSC9 notice."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "transaction_type": {
                    "type": "string",
                    "enum": list(TRANSACTION_TYPES),
                    "description": (
                        "Cap. 622 Part 5 transaction track: 'capital_reduction', 'buyback_out_of_capital', "
                        "'fa_s283_5pct', 'fa_s284_unanimous', or 'fa_s285_ordinary'."
                    ),
                },
                "solvency_statement_date": {
                    "type": "string",
                    "description": "Date solvency statement / Form NSC17 was made (YYYY-MM-DD, >= 2014-03-03).",
                },
                "total_directors": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": MAX_DIRECTORS,
                    "description": "Total number of directors holding office on the solvency statement date.",
                },
                "signed_directors": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DIRECTORS,
                    "description": (
                        "Number of directors who signed the solvency statement (must equal total_directors "
                        "for capital_reduction/buyback_out_of_capital, or directors_voting_in_favour for FA)."
                    ),
                },
                "directors_voting_in_favour": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_DIRECTORS,
                    "description": "Directors voting in favour of the FA board resolution (defaults to total_directors).",
                },
                "solvency_test_12m_cashflow_passed": {
                    "type": "boolean",
                    "default": True,
                    "description": "True if the 12-month cash-flow solvency test under ss. 204-206 is satisfied.",
                },
                "board_resolution_date": {
                    "type": "string",
                    "description": "FA board resolution date (YYYY-MM-DD; required for FA tracks and must match solvency_statement_date under ss. 283-285).",
                },
                "resolution_date": {
                    "type": "string",
                    "description": (
                        "Special resolution date (required for capital_reduction/buyback_out_of_capital) "
                        "or member written/ordinary resolution date (for fa_s284_unanimous/fa_s285_ordinary)."
                    ),
                },
                "sr_registration_date": {
                    "type": "string",
                    "description": "Date copy of special resolution was delivered to the Registrar (s. 622, <= 15 days).",
                },
                "earliest_notice_date": {
                    "type": "string",
                    "description": "Earliest date of Gazette notice, newspaper notice, or creditor written notice (ss. 218/261).",
                },
                "nsc17_filing_date": {
                    "type": "string",
                    "description": "Date Form NSC17 was delivered to the Registrar (must be <= earliest_notice_date).",
                },
                "completion_date": {
                    "type": "string",
                    "description": (
                        "Form NSC19 filing date (capital_reduction), payment-out-of-capital date "
                        "(buyback_out_of_capital), or date financial assistance is given (FA tracks)."
                    ),
                },
                "court_objection_filed": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if a creditor or non-approving member applied to court within 5 weeks (ss. 220/263).",
                },
                "court_order_date": {
                    "type": "string",
                    "description": "Court confirmation/termination order date (s. 225, s. 265, or s. 288).",
                },
                "share_delivery_date": {
                    "type": "string",
                    "description": "Date bought-back/redeemed shares were delivered to the company (buyback Form NSC2 anchor).",
                },
                "nsc2_filing_date": {
                    "type": "string",
                    "description": "Date Form NSC2 was delivered to the Registrar (s. 270, <= 15 days after delivery).",
                },
                "shareholders_funds_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Paid-up share capital plus reserves per latest audited accounts in integer HKD cents.",
                },
                "new_assistance_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "Proposed s. 283 financial assistance amount in integer HKD cents.",
                },
                "prior_unrepaid_s283_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_AMOUNT_CENTS,
                    "default": 0,
                    "description": "All prior unrepaid s. 283 financial assistance in integer HKD cents.",
                },
                "member_notice_date": {
                    "type": "string",
                    "description": (
                        "Post-assistance member notice date (s. 283(4), <= 15 days after giving assistance) "
                        "or prior member info notice date (s. 285(2), >= 14 days before ordinary resolution)."
                    ),
                },
                "unanimous_written_approval": {
                    "type": "boolean",
                    "default": False,
                    "description": "True if 100% of members approved in writing under s. 284.",
                },
                "limited_by_shares": {
                    "type": "boolean",
                    "default": True,
                    "description": (
                        "True if the company is limited by shares (s. 286(1)(a): voting-rights 5% standing only); "
                        "False for any other company (s. 286(1)(b): member-headcount 5% standing only). "
                        "Under s. 286(2), members who consented to or voted in favour are excluded."
                    ),
                },
                "total_voting_rights": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_VOTES,
                    "default": 0,
                    "description": "Total voting rights for s. 286(1)(a) minority court standing test (limited_by_shares=true).",
                },
                "dissenting_voting_rights": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_VOTES,
                    "default": 0,
                    "description": "Non-consenting dissenting members' voting rights for s. 286(1)(a) standing (>= 5%; s. 286(2) excludes approving members).",
                },
                "total_members": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MEMBERS,
                    "default": 0,
                    "description": "Total number of members for s. 286(1)(b) minority headcount standing test (limited_by_shares=false).",
                },
                "dissenting_members": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": MAX_MEMBERS,
                    "default": 0,
                    "description": "Non-consenting dissenting members for s. 286(1)(b) headcount standing (>= 5%; s. 286(2) excludes approving members).",
                },
                "court_application_served_date": {
                    "type": "string",
                    "description": "Date s. 286 court restraint application was served on the company (Form NSC9 anchor).",
                },
                "nsc9_filing_date": {
                    "type": "string",
                    "description": "Date Form NSC9 was delivered to the Registrar (s. 286(5), <= 7 days after service).",
                },
                "court_order_filing_date": {
                    "type": "string",
                    "description": "Date office copy of s. 288 court order was delivered to Registrar (s. 289, <= 15 days).",
                },
            },
            "required": [
                "transaction_type",
                "solvency_statement_date",
                "total_directors",
                "signed_directors",
                "completion_date",
            ],
            "additionalProperties": False,
        },
    }
]


def _is_leap_year(year: int) -> bool:
    return (year % 4 == 0 and year % 100 != 0) or (year % 400 == 0)


def _days_in_month(year: int, month: int) -> int:
    if month in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if month in (4, 6, 9, 11):
        return 30
    return 29 if _is_leap_year(year) else 28


def _add_calendar_months_clamped(d: dt.date, months: int) -> dt.date:
    month0 = (d.month - 1) + months
    year = d.year + (month0 // 12)
    month = (month0 % 12) + 1
    day = min(d.day, _days_in_month(year, month))
    return dt.date(year, month, day)


def _req_strict_iso(arguments: dict[str, Any], field: str, *, required: bool = False) -> dt.date | None:
    if field not in arguments:
        if required:
            raise ValueError(f"Field {field!r} is required.")
        return None
    raw = arguments[field]
    parsed = req_iso_date(raw, field)
    if raw != parsed.isoformat():
        raise ValueError(f"Field {field!r} must use strict YYYY-MM-DD format.")
    return parsed


def _iso_or_none(d: dt.date | None) -> str | None:
    return d.isoformat() if d is not None else None


def handle_hk_share_capital_part5_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a JSON object.")
    unknown = sorted(set(arguments) - _ALLOWED_KEYS)
    if unknown:
        raise ValueError(f"Unknown argument(s): {', '.join(unknown)}")
    for fname in _ALLOWED_KEYS:
        if fname in arguments and arguments[fname] is None:
            raise ValueError(f"Field {fname!r} cannot be null.")

    params = load_fact_json(FACT_FILE)
    commencement_iso = str(params["cutoffs"]["cap622_part5_commencement"])
    cr_cfg = params["court_free_capital_reduction_and_buyback"]
    fa_cfg = params["financial_assistance"]

    sr_max_days = int(cr_cfg["sr_after_solvency_max_days"])
    sr_reg_max_days = int(cr_cfg["sr_registration_max_days"])
    obj_days = int(cr_cfg["creditor_objection_period_days"])
    win_min_excl = int(cr_cfg["unopposed_window_min_day_exclusive"])
    win_max_incl = int(cr_cfg["unopposed_window_max_day_inclusive"])
    s225_max_days = int(cr_cfg["opposed_s225_nsc19_max_days"])
    nsc2_max_days = int(cr_cfg["buyback_nsc2_max_days_after_delivery"])

    fa_validity_months = int(fa_cfg["solvency_validity_months"])
    s283_denom = int(fa_cfg["s283_max_shareholders_funds_denom"])
    s283_notice_max_days = int(fa_cfg["s283_member_notice_max_days"])
    s285_info_min_days = int(fa_cfg["s285_prior_member_info_notice_min_days"])
    s285_wait_min_days = int(fa_cfg["s285_waiting_period_min_days"])
    s286_vote_denom = int(fa_cfg["s286_minority_voting_rights_denom"])
    s286_member_denom = int(fa_cfg["s286_minority_members_denom"])
    nsc9_max_days = int(fa_cfg["s286_nsc9_max_days_after_service"])
    s289_max_days = int(fa_cfg["s289_court_order_filing_max_days"])

    tx_type = req_enum(arguments, "transaction_type", TRANSACTION_TYPES)
    is_fa = tx_type in FA_TYPES

    solv_date = _req_strict_iso(arguments, "solvency_statement_date", required=True)
    assert solv_date is not None
    if solv_date.isoformat() < commencement_iso:
        raise ValueError(
            f"solvency_statement_date ({solv_date.isoformat()}) precedes Cap. 622 Part 5 commencement ({commencement_iso})."
        )

    total_directors = req_int(arguments, "total_directors", min_val=1, max_val=MAX_DIRECTORS)
    signed_directors = req_int(arguments, "signed_directors", min_val=0, max_val=MAX_DIRECTORS)
    if signed_directors > total_directors:
        raise ValueError("signed_directors cannot exceed total_directors.")
    directors_in_favour = req_int(
        arguments,
        "directors_voting_in_favour",
        default=total_directors,
        min_val=0,
        max_val=MAX_DIRECTORS,
    )
    if directors_in_favour > total_directors:
        raise ValueError("directors_voting_in_favour cannot exceed total_directors.")

    cashflow_passed = req_bool(arguments, "solvency_test_12m_cashflow_passed", default=True)
    court_objection_filed = req_bool(arguments, "court_objection_filed", default=False)
    unanimous_written_approval = req_bool(arguments, "unanimous_written_approval", default=False)
    limited_by_shares = req_bool(arguments, "limited_by_shares", default=True)

    board_res_date = _req_strict_iso(arguments, "board_resolution_date", required=is_fa)
    res_date = _req_strict_iso(arguments, "resolution_date", required=not is_fa)
    sr_reg_date = _req_strict_iso(arguments, "sr_registration_date")
    earliest_notice_date = _req_strict_iso(arguments, "earliest_notice_date")
    nsc17_filing_date = _req_strict_iso(arguments, "nsc17_filing_date")
    comp_date = _req_strict_iso(arguments, "completion_date", required=True)
    assert comp_date is not None
    court_order_date = _req_strict_iso(arguments, "court_order_date")
    share_delivery_date = _req_strict_iso(arguments, "share_delivery_date")
    nsc2_filing_date = _req_strict_iso(arguments, "nsc2_filing_date")
    member_notice_date = _req_strict_iso(arguments, "member_notice_date")
    court_app_served_date = _req_strict_iso(arguments, "court_application_served_date")
    nsc9_filing_date = _req_strict_iso(arguments, "nsc9_filing_date")
    court_order_filing_date = _req_strict_iso(arguments, "court_order_filing_date")

    shareholders_funds_cents = req_int(arguments, "shareholders_funds_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    new_assistance_cents = req_int(arguments, "new_assistance_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    prior_unrepaid_cents = req_int(arguments, "prior_unrepaid_s283_cents", default=0, min_val=0, max_val=MAX_AMOUNT_CENTS)
    total_votes = req_int(arguments, "total_voting_rights", default=0, min_val=0, max_val=MAX_VOTES)
    dissenting_votes = req_int(arguments, "dissenting_voting_rights", default=0, min_val=0, max_val=MAX_VOTES)
    if dissenting_votes > total_votes:
        raise ValueError("dissenting_voting_rights cannot exceed total_voting_rights.")
    total_members = req_int(arguments, "total_members", default=0, min_val=0, max_val=MAX_MEMBERS)
    dissenting_members = req_int(arguments, "dissenting_members", default=0, min_val=0, max_val=MAX_MEMBERS)
    if dissenting_members > total_members:
        raise ValueError("dissenting_members cannot exceed total_members.")

    if tx_type == "fa_s284_unanimous" and res_date is None:
        raise ValueError("Field 'resolution_date' is required for transaction_type='fa_s284_unanimous'.")
    if tx_type == "fa_s285_ordinary" and res_date is None:
        raise ValueError("Field 'resolution_date' is required for transaction_type='fa_s285_ordinary'.")

    warnings: list[str] = []

    same_day_board_solvency_ok: bool | None = None
    sr_deadline_date: dt.date | None = None
    sr_within_15_days: bool | None = None
    sr_reg_deadline_date: dt.date | None = None
    sr_registration_ok: bool | None = None
    nsc17_filing_ok: bool | None = None
    creditor_objection_end_date: dt.date | None = None
    comp_earliest_date: dt.date | None = None
    comp_latest_date: dt.date | None = None
    comp_days_from_res: int | None = None
    comp_window_status: str
    comp_window_ok: bool
    nsc2_deadline_date: dt.date | None = None
    nsc2_filing_ok: bool | None = None
    solv_12m_expiry_date: dt.date | None = None
    solv_within_12m: bool | None = None
    agg_s283_cents: int | None = None
    s283_cap_ok: bool | None = None
    s283_notice_ok: bool | None = None
    s284_unanimous_ok: bool | None = None
    s285_info_ok: bool | None = None
    s285_wait_ok: bool | None = None
    s286_standing: bool | None = None
    s286_nsc9_ok: bool | None = None
    s289_order_ok: bool | None = None

    if not is_fa:
        solv_form = "NSC17"
        req_return_form = "NSC19" if tx_type == "capital_reduction" else "NSC2"
        signer_rule = "all_directors"
        solv_sig_ok = (total_directors >= 1) and (signed_directors == total_directors)
        if not solv_sig_ok:
            warnings.append(
                "Cap. 622 ss. 216/259 require ALL directors to sign Form NSC17 (unlike s. 283 financial assistance, "
                "which requires only directors voting in favour)."
            )

        assert res_date is not None
        sr_deadline_date = solv_date + dt.timedelta(days=sr_max_days)
        sr_within_15_days = solv_date <= res_date <= sr_deadline_date
        if not sr_within_15_days:
            warnings.append(
                "Cap. 622 ss. 217/260 require the special resolution to be passed within 15 days after the "
                "Form NSC17 solvency statement date (not 14 days)."
            )

        sr_reg_deadline_date = res_date + dt.timedelta(days=sr_reg_max_days)
        if sr_reg_date is not None:
            sr_registration_ok = res_date <= sr_reg_date <= sr_reg_deadline_date

        if nsc17_filing_date is not None and earliest_notice_date is not None:
            nsc17_filing_ok = solv_date <= nsc17_filing_date <= earliest_notice_date

        creditor_objection_end_date = res_date + dt.timedelta(days=obj_days)
        comp_days_from_res = (comp_date - res_date).days

        if not court_objection_filed:
            comp_earliest_date = res_date + dt.timedelta(days=win_min_excl + 1)
            comp_latest_date = res_date + dt.timedelta(days=win_max_incl)
            if comp_days_from_res <= win_min_excl:
                comp_window_status = "too_early_within_5_week_objection"
                comp_window_ok = False
                warnings.append(
                    "Day 35 is the last day of the 5-week creditor objection period under Cap. 1 s. 71(1)(a); "
                    "Form NSC19 or buy-back payment out of capital must occur on day 36 to day 49."
                )
            elif comp_days_from_res > win_max_incl:
                comp_window_status = "too_late_past_7_week_deadline"
                comp_window_ok = False
                warnings.append(
                    "The 7-week (day 49) outer deadline after the special resolution has expired."
                )
            else:
                comp_window_status = "ok"
                comp_window_ok = True
        elif tx_type == "capital_reduction":
            if court_order_date is None:
                comp_window_status = "opposed_awaiting_court_order"
                comp_window_ok = False
                warnings.append(
                    "Court objection filed: supply court_order_date to verify the s. 225 15-day Form NSC19 deadline."
                )
            else:
                comp_earliest_date = court_order_date
                comp_latest_date = court_order_date + dt.timedelta(days=s225_max_days)
                if comp_date < comp_earliest_date:
                    comp_window_status = "too_early_before_court_order"
                    comp_window_ok = False
                elif comp_date > comp_latest_date:
                    comp_window_status = "too_late_past_s225_15day_deadline"
                    comp_window_ok = False
                else:
                    comp_window_status = "ok"
                    comp_window_ok = True
        else:
            comp_window_status = (
                "opposed_subject_to_court_order_terms"
                if court_order_date is not None
                else "opposed_awaiting_court_order"
            )
            comp_window_ok = False
            warnings.append(
                "Opposed buy-back out of capital (ss. 263-265): payment timing is governed by court order terms "
                "rather than the unopposed 5-to-7-week window."
            )

        if tx_type == "buyback_out_of_capital" and share_delivery_date is not None:
            nsc2_deadline_date = share_delivery_date + dt.timedelta(days=nsc2_max_days)
            if nsc2_filing_date is not None:
                nsc2_filing_ok = share_delivery_date <= nsc2_filing_date <= nsc2_deadline_date

        optional_checks = [
            x for x in (sr_registration_ok, nsc17_filing_ok, nsc2_filing_ok) if x is not None
        ]
        all_gates_passed = (
            cashflow_passed
            and solv_sig_ok
            and bool(sr_within_15_days)
            and comp_window_ok
            and all(optional_checks)
        )
        effective_upon = (
            "nsc19_registration" if tx_type == "capital_reduction" else "capital_payment_and_nsc2_return"
        )
    else:
        solv_form = "board_solvency_statement"
        req_return_form = "none"
        signer_rule = "directors_voting_in_favour"
        solv_sig_ok = (
            total_directors >= 1
            and directors_in_favour >= 1
            and directors_in_favour <= total_directors
            and signed_directors == directors_in_favour
        )
        assert board_res_date is not None
        same_day_board_solvency_ok = board_res_date == solv_date
        solv_12m_expiry_date = _add_calendar_months_clamped(solv_date, fa_validity_months)
        solv_within_12m = solv_date <= comp_date <= solv_12m_expiry_date

        if tx_type == "fa_s283_5pct":
            agg_s283_cents = new_assistance_cents + prior_unrepaid_cents
            s283_cap_ok = s283_denom * agg_s283_cents <= shareholders_funds_cents
            if (
                not s283_cap_ok
                and prior_unrepaid_cents > 0
                and s283_denom * new_assistance_cents <= shareholders_funds_cents
            ):
                warnings.append(
                    "Split-tranche trap: new_assistance_cents alone is <= 5%, but combined with "
                    "prior_unrepaid_s283_cents it exceeds 5% of shareholders' funds under s. 283."
                )
            if member_notice_date is not None:
                s283_notice_ok = comp_date <= member_notice_date <= comp_date + dt.timedelta(days=s283_notice_max_days)

            comp_earliest_date = solv_date
            comp_latest_date = solv_12m_expiry_date
            if comp_date < solv_date:
                comp_window_status = "too_early_before_solvency_statement"
                comp_window_ok = False
            elif comp_date > solv_12m_expiry_date:
                comp_window_status = "too_late_past_12month_solvency_validity"
                comp_window_ok = False
            else:
                comp_window_status = "ok"
                comp_window_ok = True

            opt_ok = s283_notice_ok if s283_notice_ok is not None else True
            all_gates_passed = (
                cashflow_passed
                and solv_sig_ok
                and same_day_board_solvency_ok
                and bool(solv_within_12m)
                and bool(s283_cap_ok)
                and comp_window_ok
                and opt_ok
            )
            effective_upon = "board_resolution_and_solvency_statement"

        elif tx_type == "fa_s284_unanimous":
            assert res_date is not None
            s284_unanimous_ok = unanimous_written_approval
            comp_earliest_date = res_date
            comp_latest_date = solv_12m_expiry_date
            comp_days_from_res = (comp_date - res_date).days
            if res_date < solv_date:
                comp_window_status = "resolution_before_solvency_statement"
                comp_window_ok = False
                warnings.append(
                    "Cap. 622 s. 284 requires the solvency statement to be made on or before the unanimous members' written resolution."
                )
            elif comp_date < solv_date:
                comp_window_status = "too_early_before_solvency_statement"
                comp_window_ok = False
            elif comp_date < res_date:
                comp_window_status = "too_early_before_resolution"
                comp_window_ok = False
            elif comp_date > solv_12m_expiry_date:
                comp_window_status = "too_late_past_12month_solvency_validity"
                comp_window_ok = False
            else:
                comp_window_status = "ok"
                comp_window_ok = True

            all_gates_passed = (
                cashflow_passed
                and solv_sig_ok
                and same_day_board_solvency_ok
                and bool(solv_within_12m)
                and bool(s284_unanimous_ok)
                and comp_window_ok
            )
            effective_upon = "unanimous_members_written_resolution"

        else:
            assert res_date is not None
            if member_notice_date is not None:
                s285_info_ok = res_date >= member_notice_date + dt.timedelta(days=s285_info_min_days)
            comp_days_from_res = (comp_date - res_date).days
            s285_wait_ok = comp_days_from_res >= s285_wait_min_days
            if limited_by_shares:
                s286_standing = (total_votes > 0) and (s286_vote_denom * dissenting_votes >= total_votes)
            else:
                s286_standing = (total_members > 0) and (s286_member_denom * dissenting_members >= total_members)
            if s286_standing:
                warnings.append(
                    "Cap. 622 s. 286(1) minority court restraint standing triggered "
                    "(>= 5% voting rights for companies limited by shares, or >= 5% of total members otherwise; "
                    "s. 286(2) excludes members who consented to or voted in favour)."
                )
            if court_app_served_date is not None and nsc9_filing_date is not None:
                s286_nsc9_ok = court_app_served_date <= nsc9_filing_date <= court_app_served_date + dt.timedelta(days=nsc9_max_days)
            if court_order_date is not None and court_order_filing_date is not None:
                s289_order_ok = court_order_date <= court_order_filing_date <= court_order_date + dt.timedelta(days=s289_max_days)

            comp_earliest_date = res_date + dt.timedelta(days=s285_wait_min_days)
            comp_latest_date = solv_12m_expiry_date
            if res_date < solv_date:
                comp_window_status = "resolution_before_solvency_statement"
                comp_window_ok = False
                warnings.append(
                    "Cap. 622 s. 285 requires the solvency statement to be made on or before the members' ordinary resolution."
                )
            elif comp_date < solv_date:
                comp_window_status = "too_early_before_solvency_statement"
                comp_window_ok = False
            elif comp_date < res_date:
                comp_window_status = "too_early_before_resolution"
                comp_window_ok = False
            elif comp_days_from_res < s285_wait_min_days:
                comp_window_status = "too_early_within_28day_restraint_window"
                comp_window_ok = False
            elif comp_date > solv_12m_expiry_date:
                comp_window_status = "too_late_past_12month_solvency_validity"
                comp_window_ok = False
            else:
                comp_window_status = "ok"
                comp_window_ok = True

            optional_fa_checks = [
                x for x in (s285_info_ok, s286_nsc9_ok, s289_order_ok) if x is not None
            ]
            all_gates_passed = (
                cashflow_passed
                and solv_sig_ok
                and same_day_board_solvency_ok
                and bool(solv_within_12m)
                and bool(s285_wait_ok)
                and comp_window_ok
                and all(optional_fa_checks)
            )
            effective_upon = "ordinary_resolution_after_28day_window"

    res: dict[str, Any] = {
        "ok": True,
        "rule_id": RULE_ID,
        "verification_tier": VERIFICATION_TIER,
        "transaction_type": tx_type,
        "solvency_statement_date": solv_date.isoformat(),
        "solvency_statement_form": solv_form,
        "required_return_form": req_return_form,
        "signer_rule": signer_rule,
        "total_directors": total_directors,
        "directors_voting_in_favour": directors_in_favour,
        "signed_directors": signed_directors,
        "solvency_test_12m_cashflow_passed": cashflow_passed,
        "solvency_signature_ok": solv_sig_ok,
        "same_day_board_solvency_ok": same_day_board_solvency_ok,
        "sr_deadline_date": _iso_or_none(sr_deadline_date),
        "sr_within_15_days": sr_within_15_days,
        "sr_registration_deadline_date": _iso_or_none(sr_reg_deadline_date),
        "sr_registration_ok": sr_registration_ok,
        "nsc17_filing_ok": nsc17_filing_ok,
        "creditor_objection_end_date": _iso_or_none(creditor_objection_end_date),
        "completion_window_earliest_date": _iso_or_none(comp_earliest_date),
        "completion_window_latest_date": _iso_or_none(comp_latest_date),
        "completion_days_from_resolution": comp_days_from_res,
        "completion_window_status": comp_window_status,
        "completion_window_ok": comp_window_ok,
        "nsc2_deadline_date": _iso_or_none(nsc2_deadline_date),
        "nsc2_filing_ok": nsc2_filing_ok,
        "solvency_12m_expiry_date": _iso_or_none(solv_12m_expiry_date),
        "solvency_within_12m": solv_within_12m,
        "aggregate_s283_assistance_cents": agg_s283_cents,
        "s283_5pct_cap_ok": s283_cap_ok,
        "s283_member_notice_ok": s283_notice_ok,
        "s284_unanimous_ok": s284_unanimous_ok,
        "s285_prior_info_notice_ok": s285_info_ok,
        "s285_waiting_28d_ok": s285_wait_ok,
        "s286_minority_restraint_standing": s286_standing,
        "s286_nsc9_filing_ok": s286_nsc9_ok,
        "s289_court_order_filing_ok": s289_order_ok,
        "all_gates_passed": all_gates_passed,
        "effective_upon": effective_upon,
        "lean_theorems": list(LEAN_THEOREMS),
        "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if warnings:
        res["stale_weight_warning"] = " | ".join(warnings)
    return res


HANDLERS = {"hk_share_capital_part5_eval": handle_hk_share_capital_part5_eval}
