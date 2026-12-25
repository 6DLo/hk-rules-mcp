"""Cap. 192 maintenance arrears: interest (s. 28AA), the surcharge ceiling (s. 28AB), leave (s. 12), attachment of income
(s. 28 and Cap. 13A) and orders for children (s. 10)."""

from __future__ import annotations

from bisect import bisect_right
from calendar import isleap
from datetime import date, timedelta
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
TOOL = "hk_maintenance_arrears_eval"
FACT_FILE = "facts/cap192_maintenance_enforcement.json"
STATUTORY_CUTOFFS = {"cap192_s28aa_interest_on_arrears": "2005-05-01"}

ARREARS_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_mono_rate",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_zero_rate",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.stepInterest_leap_lt_common",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.interestOnOneCent_zero_of_le",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.interestOnOneCent_zero_rate",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.takeParts_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.payMaintenanceRows_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.discharge_step_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.pre_cutoff_instalment_no_interest",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.surcharge_ceiling_le_maintenance_unpaid",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.later_only_ceiling_le_surcharge_ceiling",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_total_owed_decomposition",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_total_without_leave_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.arrears_schedule_coverage_step_down",
)
ATTACHMENT_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_shortfall_conservation",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_priority_wages_deductions",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_admin_charge_capped",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_pay_mono_in_attached",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_pay_antitone_in_deductions",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.attachment_comply_from_ge_14_days",
)
DEADLINE_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_days_bounds",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_court_7day_iff",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.deadline_last_date_exact_offset",
)
CHILD_ORDER_LEAN_THEOREMS: tuple[str, ...] = (
    "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_turns18_valid_and_leap_day",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_possible_iff",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_past18_iff_ground",
    "HKRules.Rules.Cap192.MaintenanceEnforcement.child_order_grounds_monotone",
)
LEAN_THEOREMS_BY_MODE: dict[str, tuple[str, ...]] = {
    "arrears": ARREARS_LEAN_THEOREMS,
    "attachment": ATTACHMENT_LEAN_THEOREMS,
    "deadline": DEADLINE_LEAN_THEOREMS,
    "child_order": CHILD_ORDER_LEAN_THEOREMS,
}

MAX_CENTS = 10**13
MAX_ROWS = 400
LAST_DATE = "2099-12-31"
MODES = ("arrears", "attachment", "deadline", "child_order")
ORDER_KINDS = ("interest", "surcharge", "costs", "arrears")
# Interest is kept as a whole number of 1/UNIT cents: rates are per million, and a year has 365 or 366 days.
UNIT = 10**6 * 365 * 366

# Event: who must act, what they must do, and the rule in Cap. 13A. The numbers of days are in the fact file.
DEADLINES = {
    "verification_order_made": ("income source", "file the signed statement of verification", "5(2)(a)"),
    "verification_order_but_not_income_source": ("person named as income source", "notify the court (Form 5)", "5(2)(b)"),
    "attachment_order_received_but_not_income_source": (
        "person named as income source", "notify the court and the specified payee (Form 5)", "7(4)"),
    "income_source_ceased": ("income source", "notify the court and the specified payee (Form 5)", "7(4)"),
    "application_served_on_payer": (
        "payer", "file a statement of means, then serve a copy on the designated payee at once", "4(1)"),
    "payer_income_increased": (
        "payer", "notify the payee in writing of the increase or the new income source, if the amount attached is less than the "
                 "maintenance ordered", "8(3)"),
    "payer_left_income_source": (
        "payer", "notify the court and the payee in writing. With a new income source, name it, and apply for a new attachment "
                 "order or say why not. Without one, state that there is no income that can be attached", "8(4) and (6)"),
    "payer_entitled_to_new_income": (
        "payer", "notify the court and the payee in writing, and apply for a new attachment order or say why not",
        "8(5) and (6)"),
}
# Events with 7 days to notify the court. Days on which the court office is closed do not count (Cap. 1 s. 71(1A)(c)).
COURT_WITHIN_7_DAYS = (
    "verification_order_but_not_income_source", "attachment_order_received_but_not_income_source", "income_source_ceased",
)

_CENTS = {"type": "integer", "minimum": 0, "maximum": MAX_CENTS}
_DAY = {"type": "string", "format": "date"}


def _rows(description: str, properties: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "array", "maxItems": MAX_ROWS, "description": description,
        "items": {
            "type": "object", "properties": properties, "required": list(properties), "additionalProperties": False,
        },
    }


_FIELDS: dict[str, dict[str, Any]] = {
    "arrears": {
        "calculation_date": {
            **_DAY, "description": "Amounts are worked out as at this date, from 2005-05-01. It earns no interest itself.",
        },
        "instalments": _rows(
            "Every payment due under the maintenance order up to calculation_date, paid or not, including lump sums. Leave out "
            "past maintenance that a later court order already fixed as a sum to pay: enter that once, in court_orders. [] if that is "
            "all of it. Not for maintenance pending suit (s. 3), which earns no interest under s. 28AA.",
            {"due_date": _DAY, "amount_cents": _CENTS},
        ),
        "payments": _rows(
            "Every payment the payer made up to calculation_date, on time or late. [] if none. Leave out payments that a sum in "
            "court_orders already took into account.",
            {"paid_date": _DAY, "amount_cents": _CENTS},
        ),
        "court_orders": _rows(
            "Sums a court ordered when enforcing the maintenance order, one row for each date they are payable. arrears means "
            "past maintenance fixed by that order: leave it, and interest fixed by the order, out of instalments.",
            {"kind": {"type": "string", "enum": list(ORDER_KINDS)}, "payable_date": _DAY, "amount_cents": _CENTS},
        ),
        "court_rate_per_million": {
            "type": "integer", "minimum": 0, "maximum": 10**6,
            "description": "Only if the court set the interest rate itself. 8% a year is 80000. 0 if it excused interest.",
        },
        "proceedings_begun_date": {
            **_DAY,
            "description": "When proceedings to enforce the arrears began. If they have not, omit this and calculation_date is "
                           "used. Arrears due more than 12 months earlier need leave of the court (s. 12).",
        },
        "leave_from_date": {
            **_DAY,
            "description": "Only if the court gave that leave: the date it specified for interest and surcharge "
                           "(ss. 28AA(5) and 28AB(13)).",
        },
    },
    "attachment": {
        "order_served_date": {**_DAY, "description": "When the attachment order was served on the income source."},
        "order_start_date": {**_DAY, "description": "Only if the order names a date to start."},
        "attached_amount_cents": {**_CENTS, "description": "Amount the order attaches from each payment of income."},
        "income_cents": {**_CENTS, "description": "The payment of income, before any deduction."},
        "income_is_wages": {"type": "boolean", "description": "The income is wages as defined in Cap. 57."},
        "section_32_deductions_cents": {
            **_CENTS,
            "description": "Only for wages, and then required. All other deductions that Cap. 57 s. 32 allows from them.",
        },
        "administrative_charge_cents": {
            **_CENTS, "maximum": 50000,
            "description": "Only if the court directed one for this payment: the income source's charge, up to HK$500.",
        },
    },
    "deadline": {
        "event": {
            "type": "string", "enum": list(DEADLINES),
            "description": "What happened in the attachment of income proceedings (Cap. 13A). payer_income_increased also covers a "
                           "new income source while the attachment order stays in force.",
        },
        "event_date": {
            **_DAY, "description": "The date it happened. For verification_order events, the date of the order, not of service.",
        },
    },
    "child_order": {
        "birth_date": {**_DAY, "description": "The child's date of birth."},
        "order_date": {**_DAY, "description": "When the order for the child was, or would be, made."},
        "education_or_training": {
            "type": "boolean",
            "description": "The child is, will be, or with the order would be at an educational establishment or in training for "
                           "a trade, profession or vocation. It need not be full-time, and the child may also work.",
        },
        "special_circumstances": {
            "type": "boolean", "description": "Other special circumstances that justify an order, such as a disability.",
        },
    },
}
_OPTIONAL = {
    "court_orders", "court_rate_per_million", "proceedings_begun_date", "leave_from_date", "order_start_date",
    "section_32_deductions_cents", "administrative_charge_cents",
}
_REQUIRED = {mode: [key for key in fields if key not in _OPTIONAL] for mode, fields in _FIELDS.items()}

TOOLS = [{
    "name": TOOL,
    "description": "Hong Kong maintenance arrears under Cap. 192: what is owed with interest at the judgment rate (arrears), "
                   "what an employer pays under an attachment of income order (attachment), Cap. 13A time limits (deadline), and "
                   "whether an order for a child can run past 18 (child_order). Amounts are in HK cents.",
    "inputSchema": {
        "type": "object",
        # No field declares a "default": clients that fill in defaults would send fields of another mode.
        "properties": {
            "mode": {
                "type": "string", "enum": list(MODES),
                "description": " ".join(f"{m} requires {', '.join(_REQUIRED[m])}." for m in MODES)
                               + " Fields of another mode are rejected.",
            },
            **{key: schema for fields in _FIELDS.values() for key, schema in fields.items()},
        },
        "required": ["mode"],
        "additionalProperties": False,
    },
}]


def _date(raw: Any, field: str) -> date:
    day = req_iso_date(raw, field)
    if day.isoformat() != raw or raw > LAST_DATE:
        raise ValueError(f"{field} must use YYYY-MM-DD and be no later than {LAST_DATE}.")
    return day


def _list(args: dict[str, Any], field: str, day_key: str, until: date) -> list[dict[str, Any]]:
    keys = set(_FIELDS["arrears"][field]["items"]["properties"])
    rows = args.get(field, [])
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError(f"{field} must be a list of at most {MAX_ROWS} rows.")
    out = []
    for row in rows:
        if not isinstance(row, dict) or row.keys() != keys:
            raise ValueError(f"Each row of {field} needs exactly {', '.join(sorted(keys))}.")
        day = _date(row[day_key], day_key)
        if day > until:
            raise ValueError(f"{day_key} in {field} is after calculation_date: {day}.")
        out.append({
            "day": day, "amount": req_int(row, "amount_cents", max_val=MAX_CENTS),
            "kind": req_enum(row, "kind", ORDER_KINDS) if "kind" in keys else None,
        })
    return out


def _interest_on_one_cent(start: date, end: date, rates: list[tuple[date, int]]) -> int:
    """From `start` to the day before `end`, in 1/UNIT cents: actual days over the days in each calendar year."""
    total = 0
    while start < end:
        index = bisect_right(rates, start, key=lambda row: row[0])
        stop = min(end, rates[index][0]) if index < len(rates) else end
        if start.year < stop.year:
            stop = date(start.year + 1, 1, 1)
        total += rates[index - 1][1] * (stop - start).days * (365 if isleap(start.year) else 366)
        start = stop
    return total


class _Ledger:
    """What is owed at the end of `until`, applying each payment in the order in s. 28AA(6)."""

    def __init__(
        self, instalments: list[dict[str, Any]], payments: list[dict[str, Any]], orders: list[dict[str, Any]],
        rates: list[tuple[date, int]], interest_from: date, until: date, leave: dict[int, date],
    ) -> None:
        self.ordered = dict.fromkeys(ORDER_KINDS, 0)
        self.credit = 0
        self.applied: list[dict[str, Any]] = []
        self.interest_part_paid = False
        # Latest due date first, which is also the order in which payments discharge them (s. 28AA(6)(d)).
        self.rows = [
            {"key": key, "due": row["day"], "left": row["amount"], "interest": 0,
             # Interest runs from the due date, or from the date the court specified. None for arrears from before the law.
             "from": max(row["day"], leave.get(key, row["day"])) if row["day"] >= interest_from else None}
            for key, row in sorted(enumerate(instalments), key=lambda item: item[1]["day"], reverse=True)
            if row["day"] <= until
        ]
        days = {row["day"] for row in (*instalments, *payments, *orders) if row["day"] < until}
        previous = None
        for day in (*sorted(days), until):
            if previous is not None:
                self._accrue(previous, day, rates)
            for order in orders:
                if order["day"] == day:
                    self.ordered[order["kind"]] += order["amount"]
            self.credit += sum(payment["amount"] for payment in payments if payment["day"] == day)
            if self.credit:
                self._discharge(day)
            previous = day

    def _accrue(self, start: date, end: date, rates: list[tuple[date, int]]) -> None:
        factors: dict[date, int] = {}
        for row in self.rows:
            if row["from"] is not None and row["left"] and row["from"] < end:
                begin = max(start, row["from"])
                if begin not in factors:
                    factors[begin] = _interest_on_one_cent(begin, end, rates)
                row["interest"] += row["left"] * factors[begin]

    def interest(self) -> int:
        """Whole cents. A part of a cent stays in the ledger until it adds up to one."""
        return self.ordered["interest"] + sum(row["interest"] for row in self.rows) // UNIT

    def _discharge(self, day: date) -> None:
        paid = {"date": day.isoformat(), "interest_cents": min(self.credit, self.interest())}
        from_order = min(paid["interest_cents"], self.ordered["interest"])
        self.ordered["interest"] -= from_order
        parts = (paid["interest_cents"] - from_order) * UNIT
        for row in self.rows:
            part = min(parts, row["interest"])
            row["interest"] -= part
            parts -= part
        self.credit -= paid["interest_cents"]
        self.interest_part_paid |= self.interest() > 0
        for kind in ("surcharge", "costs", "maintenance", "arrears"):
            before = self.credit
            if kind == "maintenance":
                for row in self.rows:
                    if row["due"] <= day:
                        part = min(self.credit, row["left"])
                        row["left"] -= part
                        self.credit -= part
            else:
                part = min(self.credit, self.ordered[kind])
                self.ordered[kind] -= part
                self.credit -= part
            paid["ordered_arrears_cents" if kind == "arrears" else f"{kind}_cents"] = before - self.credit
        if any(value for key, value in paid.items() if key != "date"):
            self.applied.append(paid)


def _arrears(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    until = _date(args["calculation_date"], "calculation_date")
    interest_from = date.fromisoformat(facts["interest_from"])
    if until < interest_from:
        raise ValueError("calculation_date must be on or after 2005-05-01, when ss. 28AA and 28AB came into operation.")
    instalments = _list(args, "instalments", "due_date", until)
    payments = _list(args, "payments", "paid_date", until)
    orders = _list(args, "court_orders", "payable_date", until)
    if not instalments and not orders:
        raise ValueError("Supply instalments. They can be empty only if court_orders covers everything that is owed.")
    begun = _date(args.get("proceedings_begun_date", args["calculation_date"]), "proceedings_begun_date")
    if begun > until:
        raise ValueError("proceedings_begun_date is after calculation_date.")
    own_rate = "court_rate_per_million" in args
    if own_rate:
        rates = [(date.min, req_int(args, "court_rate_per_million", max_val=10**6))]
    else:
        rates = [(date.fromisoformat(day), rate) for day, rate in facts["judgment_rates_per_million"]]

    def ledger(end: date, leave: dict[int, date]) -> _Ledger:
        return _Ledger(instalments, payments, orders, rates, interest_from, end, leave)

    # s. 12: what was still unpaid when proceedings began and had been due for more than 12 months.
    old = {
        row["key"]: row["due"] for row in ledger(begun, {}).rows
        if row["left"] and _add_years(row["due"], 1, leap_day=(2, 28)) < begun
    }
    notes: list[str] = []
    leave_from = None
    if "leave_from_date" in args:
        leave_from = _date(args["leave_from_date"], "leave_from_date")
        if leave_from > until:
            raise ValueError("leave_from_date is after calculation_date.")
        if not old:
            raise ValueError("leave_from_date has no effect: no unpaid instalment had been due for more than 12 months.")
        if any(min(old.values()) <= payment["day"] < leave_from for payment in payments):
            notes.append("Payments made before leave_from_date are applied as if the arrears that needed leave had earned no "
                         "interest until then. s. 28AA(5) does not say how to treat interest already paid.")
    state = ledger(until, {key: leave_from for key in old} if leave_from else {})

    unpaid = [row for row in state.rows if row["left"]]
    barred = [] if leave_from else [row for row in unpaid if row["key"] in old]
    barred_interest = sum(row["interest"] for row in state.rows if row["key"] in old) // UNIT if barred else 0
    if barred and state.interest_part_paid:
        notes.append("A payment covered only part of the interest. It is taken to have paid the interest on the latest "
                     "instalments first, which affects how much of the rest needs leave. s. 28AA(6) does not say.")
    maintenance = sum(row["left"] for row in unpaid)
    interest = state.interest()
    total = maintenance + interest + sum(state.ordered[kind] for kind in ("surcharge", "costs", "arrears"))
    needing_leave = sum(row["left"] for row in barred) + barred_interest
    # Arrears with leave count, as they do for interest under the same words in s. 28AA(5).
    counted = [row for row in unpaid if row["due"] >= interest_from and (leave_from or row["key"] not in old)]
    ceiling = sum(row["left"] for row in counted)
    later_only = sum(row["left"] for row in counted if row["key"] not in old or (leave_from and row["due"] >= leave_from))
    if later_only != ceiling:
        notes.append("The surcharge ceiling counts the arrears that the court gave leave to enforce. s. 28AB(13) says that the "
                     "surcharge is calculated from leave_from_date. If that leaves out arrears due before it, the ceiling is "
                     "surcharge_ceiling_later_arrears_only_cents. We found no judgment on this.")
    return {
        "rule_id": "cap192.maintenance_arrears",
        "section": "12, 28AA and 28AB",
        "calculation_date": until.isoformat(),
        "interest_rate_basis": "court_order" if own_rate else "judgment_rate",
        "maintenance_unpaid_cents": maintenance,
        "interest_unpaid_cents": interest,
        "surcharge_unpaid_cents": state.ordered["surcharge"],
        "costs_unpaid_cents": state.ordered["costs"],
        "ordered_arrears_unpaid_cents": state.ordered["arrears"],
        "total_owed_cents": total,
        "credit_cents": state.credit,
        "leave": "granted" if leave_from else ("needed" if barred else "not_needed"),
        "needs_leave_cents": needing_leave,
        "needs_leave_interest_cents": barred_interest,
        "total_without_leave_cents": total - needing_leave,
        "surcharge_ceiling_cents": ceiling,
        **({"surcharge_ceiling_later_arrears_only_cents": later_only} if later_only != ceiling else {}),
        "unpaid_instalments": [
            {"due_date": row["due"].isoformat(), "unpaid_cents": row["left"], "over_12_months": row["key"] in old}
            for row in reversed(unpaid)
        ],
        "payments_applied": state.applied,
        "interest_note": "Simple interest from the due date to the day before payment (DD v LKW, CACV 216/2013, para. 10, and "
                         "HYAB's worked scenario), by actual days over the days in the calendar year (HYAB FAQ 5). None on arrears "
                         "due before 1 May 2005. Part of a cent is carried forward.",
        "payment_note": "Each payment goes to interest, surcharge, costs, maintenance with the latest due date first, then "
                        "arrears fixed by a court (s. 28AA(6)). Any excess is credited to what falls due next.",
        "surcharge_note": "A ceiling, not an amount due: 100% of the maintenance still unpaid, if the surcharge were paid on "
                          "calculation_date. The court may order one, on application, for repeated default without reasonable "
                          "excuse (s. 28AB). Arrears entered in court_orders and arrears needing leave are left out.",
        "scope_note": "For a maintenance order as defined in Cap. 192 s. 2. Maintenance pending suit (s. 3) is not one (KJ v KMLM, "
                      "HCMC 4/2010, paras. 88-95), so ss. 28AA and 28AB do not apply to it. Judges have differed on whether it "
                      "earns interest under Cap. 179 s. 53A (LKW v CWH [2026] HKFC 125, para. 70). Arrears entered in "
                      "court_orders earn no interest, as in the HYAB scenario. Not covered: a reduced sum of interest "
                      "(s. 28AA(8)), arrears the court remits (s. 12(2)), and interest on a surcharge or costs.",
    }, notes, None if own_rate else until - timedelta(days=1)


def _attachment(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    comply = _date(args["order_served_date"], "order_served_date") + timedelta(days=facts["attachment_comply_days"])
    if "order_start_date" in args:
        comply = max(comply, _date(args["order_start_date"], "order_start_date"))
    attached = req_int(args, "attached_amount_cents", max_val=MAX_CENTS)
    income = req_int(args, "income_cents", max_val=MAX_CENTS)
    wages = req_bool(args, "income_is_wages", default=False)
    if wages != ("section_32_deductions_cents" in args):
        raise ValueError("Supply section_32_deductions_cents exactly if the income is wages. Use 0 if there are none.")
    others = req_int(args, "section_32_deductions_cents", default=0, max_val=MAX_CENTS)
    if others > income:
        raise ValueError("section_32_deductions_cents cannot exceed the wages.")
    charge = req_int(args, "administrative_charge_cents", default=0, max_val=facts["administrative_charge_max_cents"])
    paid = min(attached, income - others)
    charged = min(charge, income - others - paid)
    return {
        "rule_id": "cap192.attachment_of_income",
        "section": "28 and Cap. 13A r. 7",
        "comply_from_date": comply.isoformat(),
        "first_deduction": f"The next payment of income after {comply.isoformat()} (r. 7(2)(a)).",
        "pay_to_payee_cents": paid,
        "shortfall_cents": attached - paid,
        "administrative_charge_cents": charged,
        "section_32_deductions_cents": others,
        "income_left_cents": income - others - paid - charged,
        "shortfall_note": "The income source tells the payee and the payer why it paid less and how much it paid (r. 7(3)). The "
                          "payer still owes the difference (r. 8(1)).",
        "scope_note": "One attachment order. For wages, the other deductions come first (s. 28(5)). This does not check them "
                      "against the limits in Cap. 57 s. 32.",
    }, [], None


def _deadline(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    event = req_enum(args, "event", tuple(DEADLINES))
    who, action, rule = DEADLINES[event]
    days = facts["deadline_days"][event]
    day = _date(args["event_date"], "event_date")
    return {
        "rule_id": "cap13a.attachment_deadline",
        "section": f"Cap. 13A r. {rule}",
        "event": event,
        "who": who,
        "action": action,
        "days": days,
        "last_date": (day + timedelta(days=days)).isoformat(),
        "deadline_note": "The event date is not counted. This date is not moved for holidays or severe weather, which can only "
                         "make the deadline later (Cap. 1 s. 71). The court can also shorten a time limit (s. 28(6A))." + (
                             " For notice to the court, the 7 days leave out days when the court office is closed, such as "
                             "Saturdays, Sundays and public holidays, so its last day is always later than this date (Cap. 1 "
                             "s. 71(1A)(c))." + (
                                 "" if event == "verification_order_but_not_income_source" else
                                 " That does not apply to notice to the specified payee."
                             ) if event in COURT_WITHIN_7_DAYS else ""
                         ),
        **({"payee_note": "The payee means the designated payee and, if someone else, also the specified payee (r. 2)."}
           if rule.startswith("8(") else {}),
    }, [], None


def _add_years(day: date, years: int, leap_day: tuple[int, int]) -> date:
    """The same date `years` later. `leap_day` stands in for 29 February in a year without one."""
    month, number = (day.month, day.day)
    if (month, number) == (2, 29) and not isleap(day.year + years):
        month, number = leap_day
    return date(day.year + years, month, number)


def _child_order(args: dict[str, Any], facts: dict[str, Any]) -> tuple[dict[str, Any], list[str], date | None]:
    born = _date(args["birth_date"], "birth_date")
    made = _date(args["order_date"], "order_date")
    if born > made:
        raise ValueError("birth_date is after order_date.")
    grounds = [
        ground for ground, applies in (
            ("education_or_training", req_bool(args, "education_or_training", default=False)),
            ("special_circumstances", req_bool(args, "special_circumstances", default=False)),
        ) if applies
    ]
    turns = _add_years(born, facts["child_age"], leap_day=(3, 1))
    under = made < turns
    return {
        "rule_id": "cap192.child_order_term",
        "section": "10",
        "turns_18_on": turns.isoformat(),
        "under_18_on_order_date": under,
        "order_possible": under or bool(grounds),
        "can_run_past_18": bool(grounds),
        "grounds": grounds,
        "term_note": "Without a ground in s. 10(3), payments must end by the 18th birthday, and no order can be made from then "
                     "on. With one, the court may order payments past it. It does not have to.",
        "scope_note": "Orders for a child under ss. 5, 6(1)(a) and 8. An order already made ends when it says.",
    }, [], None


_EVALUATORS = {"arrears": _arrears, "attachment": _attachment, "deadline": _deadline, "child_order": _child_order}


def handle_hk_maintenance_arrears_eval(arguments: dict[str, Any]) -> dict[str, Any]:
    mode = req_enum(arguments, "mode", MODES)
    if arguments.keys() - _FIELDS[mode].keys() - {"mode"}:
        raise ValueError(f"Unknown or inapplicable fields for {mode}.")
    if any(value is None for value in arguments.values()):
        raise ValueError("Omit optional fields instead of passing null.")
    missing = [key for key in _REQUIRED[mode] if key not in arguments]
    if missing:
        raise ValueError(f"Missing for {mode}: {', '.join(missing)}.")
    result, notes, last_day_of_interest = _EVALUATORS[mode](arguments, load_fact_json(FACT_FILE))
    receipt = {
        "ok": True, "mode": mode,
        "verification_tier": "tier1_official_vectors" if notes else "tier3_lean4_proved",
        "lean_theorems": [] if notes else list(LEAN_THEOREMS_BY_MODE[mode]),
        **({"verification_scope_note": " ".join(notes)} if notes else {}),
        **result, "fact_provenance": [fact_pin_for(FACT_FILE)],
    }
    if last_day_of_interest is None:
        return receipt
    guarded = apply_schedule_coverage_guard(
        receipt, fact_file=FACT_FILE, governing_date=last_day_of_interest.isoformat(), schedule_label="judgment interest rates",
    )
    if guarded["verification_tier"] != "tier3_lean4_proved":
        guarded["lean_theorems"] = []
    return guarded


HANDLERS = {TOOL: handle_hk_maintenance_arrears_eval}
