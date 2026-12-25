"""Boundary sweeps, receipt step-downs, ?packs=statutes discovery, and HTTP 422 tests for Cap. 57 leave pay."""

from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.lean_theorem_kinds import LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool
from hk_rules_mcp.rules.cap57_sickness_maternity_paternity import (
    EXPECTED_DATE_LEAN_THEOREMS,
    LEAN_THEOREMS,
    eval_sickness_parental_leave,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap57_sickness_maternity_paternity.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap57_sickness_maternity_paternity.py"
FACT_PATH = REPO_ROOT / "facts" / "cap57_sickness_maternity_paternity.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap57_sickness_maternity_paternity.json"


def test_cap57_sickness_parental_leave_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 5
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        assert len(vec["summary"]) <= 200
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap57_sickness_maternity_paternity.json"
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']} {key}: got {res[key]!r}, expected {expected!r}"


def test_cap57_statutes_pack_discovery() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert stat_resp.status_code == 200
        stat_names = {t["name"] for t in stat_resp.json()["result"]["tools"]}
        assert "hk_sickness_parental_leave_eval" in stat_names

        for other_pack in ("funds", "securities", "accounting"):
            other_resp = client.post(
                f"/mcp?packs={other_pack}",
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            )
            assert other_resp.status_code == 200
            other_names = {t["name"] for t in other_resp.json()["result"]["tools"]}
            assert "hk_sickness_parental_leave_eval" not in other_names

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert "hk_sickness_parental_leave_eval" in manifest["tools"]
        cutoffs = manifest["active_statutory_cutoffs"]
        assert cutoffs["cap57_maternity_14wk_80k_cap"] == "2020-12-11"
        assert cutoffs["cap57_paternity_5_days"] == "2019-01-18"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap57_sickness_four_day_gate_pregnancy_and_accrual_boundaries() -> None:
    base_sick = {
        "leave_type": "sickness",
        "leave_commencement_date": "2026-07-01",
        "total_wages_12m_cents": 36_500_000,
        "period_calendar_days": 365,
        "completed_continuous_months": 12,
    }
    # 1. s.33(3) 3 vs 4 consecutive sick days boundary (non-pregnancy)
    for req_days, exp_paid in ((0, 0), (1, 0), (2, 0), (3, 0), (4, 4), (5, 5)):
        res = execute_tool(
            "hk_sickness_parental_leave_eval",
            {**base_sick, "leave_days_requested": req_days, "is_pregnancy_related_sickness": False},
        )
        assert res["paid_days"] == exp_paid
        assert res["four_day_gate_satisfied"] is (req_days >= 4)
        assert res["total_statutory_pay_cents"] == exp_paid * 80_000

    # 2. s.33(3C) pregnancy-related sickness exception (>= 1 day paid, 0 days still 0)
    for req_days, exp_paid in ((0, 0), (1, 1), (2, 2), (3, 3), (4, 4)):
        res_preg = execute_tool(
            "hk_sickness_parental_leave_eval",
            {**base_sick, "leave_days_requested": req_days, "is_pregnancy_related_sickness": True},
        )
        assert res_preg["paid_days"] == exp_paid
        assert res_preg["four_day_gate_satisfied"] is (req_days >= 1)
        assert res_preg["total_statutory_pay_cents"] == exp_paid * 80_000

    # 3. Sickness accrual tiers: 12m (24d) vs 13m (28d) vs Cat1/Cat2 split (36/84) vs 120d ceiling
    accrual_probes = (
        (0, 0, 0, 0),
        (11, 22, 22, 0),
        (12, 24, 24, 0),
        (13, 28, 28, 0),
        (15, 36, 36, 0),
        (16, 40, 36, 4),
        (35, 116, 36, 80),
        (36, 120, 36, 84),
        (37, 120, 36, 84),
        (60, 120, 36, 84),
    )
    for months, exp_bal, exp_cat1, exp_cat2 in accrual_probes:
        res_acc = execute_tool(
            "hk_sickness_parental_leave_eval",
            {
                **base_sick,
                "completed_continuous_months": months,
                "leave_days_requested": 4,
            },
        )
        assert res_acc["available_sickness_balance"] == exp_bal
        assert res_acc["cat1_balance_days"] == exp_cat1
        assert res_acc["cat2_balance_days"] == exp_cat2

    # 4. Override balance clamping & contract/certificate gates
    res_override = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            **base_sick,
            "accumulated_paid_sickness_days_override": 7,
            "leave_days_requested": 10,
        },
    )
    assert res_override["available_sickness_balance"] == 7
    assert res_override["paid_days"] == 7
    assert res_override["remaining_sickness_balance_days"] == 0
    assert res_override["total_statutory_pay_cents"] == 560_000

    for gate_patch in (
        {"has_continuous_contract": False},
        {"has_medical_or_statutory_certificate": False},
        {"accumulated_paid_sickness_days_override": 0},
    ):
        res_blocked = execute_tool("hk_sickness_parental_leave_eval", {**base_sick, **gate_patch})
        assert res_blocked["paid_leave_eligible"] is False
        assert res_blocked["paid_days"] == 0
        assert res_blocked["total_statutory_pay_cents"] == 0


def test_cap57_maternity_paternity_cutoffs_service_and_80k_cliff() -> None:
    # 1. 39 vs 40 weeks continuous employment gate (maternity & paternity)
    mat_39 = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2026-04-01",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 39,
        },
    )
    assert mat_39["service_40w_satisfied"] is False
    assert mat_39["paid_leave_eligible"] is False
    assert mat_39["paid_days"] == 0
    assert mat_39["unpaid_leave_entitlement_days"] == 98
    assert mat_39["total_statutory_pay_cents"] == 0

    mat_39_no_cc = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2026-04-01",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 39,
            "has_continuous_contract": False,
        },
    )
    assert mat_39_no_cc["unpaid_leave_entitlement_days"] == 0

    mat_40 = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2026-04-01",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 40,
        },
    )
    assert mat_40["service_40w_satisfied"] is True
    assert mat_40["paid_leave_eligible"] is True
    assert mat_40["paid_days"] == 98
    assert mat_40["unpaid_leave_entitlement_days"] == 0
    assert mat_40["weeks_1_to_10_pay_cents"] == 5_600_000
    assert mat_40["weeks_11_to_14_capped_pay_cents"] == 2_240_000
    assert mat_40["total_statutory_pay_cents"] == 7_840_000
    assert mat_40["employer_net_cost_cents"] == 5_600_000
    assert mat_40["rmlp_government_reimbursement_cents"] == 2_240_000

    # 2. Maternity 2020-12-10 (10w = 70d, 0 RMLP) vs 2020-12-11 (14w = 98d, RMLP active)
    mat_pre = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2020-12-10",
            "total_wages_12m_cents": 180_000_000,
            "continuous_employment_weeks": 52,
        },
    )
    assert mat_pre["is_14_week_regime"] is False
    assert mat_pre["schedule_regime"] == "pre_2020-12-11_10_weeks"
    assert mat_pre["statutory_max_days"] == 70
    assert mat_pre["paid_days"] == 70
    assert mat_pre["weeks_1_to_10_pay_cents"] == 27_616_438
    assert mat_pre["weeks_11_to_14_capped_pay_cents"] == 0
    assert mat_pre["rmlp_government_reimbursement_cents"] == 0
    assert mat_pre["total_statutory_pay_cents"] == 27_616_438

    mat_post = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2020-12-11",
            "total_wages_12m_cents": 180_000_000,
            "continuous_employment_weeks": 52,
        },
    )
    assert mat_post["is_14_week_regime"] is True
    assert mat_post["schedule_regime"] == "post_2020-12-11_14_weeks"
    assert mat_post["statutory_max_days"] == 98
    assert mat_post["paid_days"] == 98
    assert mat_post["weeks_1_to_10_pay_cents"] == 27_616_438
    assert mat_post["weeks_11_to_14_uncapped_cents"] == 11_046_575
    assert mat_post["weeks_11_to_14_capped_pay_cents"] == 8_000_000
    assert mat_post["weeks_11_to_14_80k_cap_applied"] is True
    assert mat_post["rmlp_government_reimbursement_cents"] == 8_000_000
    assert mat_post["employer_net_cost_cents"] == 27_616_438
    assert mat_post["total_statutory_pay_cents"] == 35_616_438

    # 3. Exact HK$80,000 weeks 11-14 cap cliff: 7_999_999 vs 8_000_000 vs 8_000_001 cents
    # With period_calendar_days=365, (W * 112) // 1825 hits 7_999_999, 8_000_000, 8_000_001 exactly.
    cliff_probes = (
        (130_357_127, 7_999_999, 7_999_999, False),
        (130_357_143, 8_000_000, 8_000_000, False),
        (130_357_160, 8_000_001, 8_000_000, True),
    )
    for wages_12m, exp_uncapped, exp_capped, exp_flag in cliff_probes:
        r_cliff = execute_tool(
            "hk_sickness_parental_leave_eval",
            {
                "leave_type": "maternity",
                "leave_commencement_date": "2026-05-01",
                "total_wages_12m_cents": wages_12m,
                "period_calendar_days": 365,
                "continuous_employment_weeks": 52,
            },
        )
        exp_w1_10 = (wages_12m * 4 * 70) // (365 * 5)
        assert r_cliff["weeks_11_to_14_uncapped_cents"] == exp_uncapped
        assert r_cliff["weeks_11_to_14_capped_pay_cents"] == exp_capped
        assert r_cliff["weeks_11_to_14_80k_cap_applied"] is exp_flag
        assert r_cliff["weeks_1_to_10_pay_cents"] == exp_w1_10
        assert r_cliff["employer_net_cost_cents"] == exp_w1_10
        assert r_cliff["rmlp_government_reimbursement_cents"] == exp_capped
        assert r_cliff["total_statutory_pay_cents"] == exp_w1_10 + exp_capped

    # 4. Paternity date cutoffs: 2015-02-27..2019-01-17 (3d) vs >= 2019-01-18 (5d) & 39w vs 40w
    for pat_date, exp_max in (
        ("2015-02-27", 3),
        ("2019-01-17", 3),
        ("2019-01-18", 5),
        ("2026-12-18", 5),
    ):
        r_pat = execute_tool(
            "hk_sickness_parental_leave_eval",
            {
                "leave_type": "paternity",
                "leave_commencement_date": pat_date,
                "total_wages_12m_cents": 36_500_000,
                "continuous_employment_weeks": 40,
            },
        )
        assert r_pat["statutory_max_days"] == exp_max
        assert r_pat["paid_days"] == exp_max
        assert r_pat["total_statutory_pay_cents"] == exp_max * 80_000

    pat_39 = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "paternity",
            "leave_commencement_date": "2026-12-18",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 39,
        },
    )
    assert pat_39["paid_leave_eligible"] is False
    assert pat_39["paid_days"] == 0
    assert pat_39["unpaid_leave_entitlement_days"] == 5
    assert pat_39["total_statutory_pay_cents"] == 0

    # 5. Pre-confinement / pre-birth leave routes cutoffs on confinement_or_birth_date
    mat_pre_start = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "maternity",
            "leave_commencement_date": "2020-11-20",
            "confinement_or_birth_date": "2020-12-15",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 40,
        },
    )
    assert mat_pre_start["is_14_week_regime"] is True
    assert mat_pre_start["statutory_max_days"] == 98

    pat_pre_start = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "paternity",
            "leave_commencement_date": "2019-01-10",
            "confinement_or_birth_date": "2019-01-20",
            "total_wages_12m_cents": 36_500_000,
            "continuous_employment_weeks": 40,
        },
    )
    assert pat_pre_start["statutory_max_days"] == 5
    assert pat_pre_start["schedule_regime"] == "post_2019-01-18_5_days"

    # 6. Category 2 hospital-certificate flag triggers strictly above Category 1 balance (36 days)
    sick_36 = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "sickness",
            "leave_commencement_date": "2026-06-01",
            "total_wages_12m_cents": 36_500_000,
            "completed_continuous_months": 30,
            "leave_days_requested": 36,
        },
    )
    assert sick_36["paid_days"] == 36
    assert sick_36["cat2_hospital_certificate_required"] is False

    sick_37 = execute_tool(
        "hk_sickness_parental_leave_eval",
        {
            "leave_type": "sickness",
            "leave_commencement_date": "2026-06-01",
            "total_wages_12m_cents": 36_500_000,
            "completed_continuous_months": 30,
            "leave_days_requested": 37,
        },
    )
    assert sick_37["paid_days"] == 37
    assert sick_37["cat2_hospital_certificate_required"] is True


def test_cap57_tier3_receipt_and_honest_step_downs() -> None:
    base = {
        "leave_commencement_date": "2026-12-18",
        "total_wages_12m_cents": 36_500_000,
        "continuous_employment_weeks": 40,
    }
    clear = (
        {"leave_type": "sickness"},
        {"leave_type": "maternity"},
        {"leave_type": "maternity", "leave_commencement_date": "2027-03-31"},
        # The actual date is part of the Lean model.
        {"leave_type": "maternity", "leave_commencement_date": "2020-11-20", "confinement_or_birth_date": "2020-12-15"},
        {"leave_type": "paternity", "leave_commencement_date": "2019-01-20", "confinement_or_birth_date": "2019-01-10"},
        # Sickness allowance has no such date.
        {"leave_type": "sickness", "confinement_or_birth_date": "2020-01-01"},
    )
    for case in clear:
        res = execute_tool("hk_sickness_parental_leave_eval", {**base, **case})
        assert res["verification_tier"] == "tier3_lean4_proved", case
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        assert res["lean_theorem_kinds"] == {n: LEAN_THEOREM_KINDS[n] for n in LEAN_THEOREMS}
        assert "verification_scope_note" not in res

    served = {"leave_type": "sickness", "prior_used_paid_sickness_days": 4}
    doubtful = (
        ({"leave_type": "maternity", "leave_commencement_date": "2020-11-20"}, "tier1_official_vectors"),
        ({"leave_type": "paternity"}, "tier1_official_vectors"),
        ({"leave_type": "paternity", "confinement_or_birth_date": "2026-12-19"}, "tier1_official_vectors"),
        ({**served, "completed_continuous_months": 37}, "tier1_official_vectors"),
        ({**served, "completed_continuous_months": 16}, "tier2_boundary_swept"),
    )
    for case, tier in doubtful:
        res = execute_tool("hk_sickness_parental_leave_eval", {**base, **case})
        assert res["verification_tier"] == tier, case
        assert res["lean_theorems"] == [] and "lean_theorem_kinds" not in res
        assert "upply" in res["verification_scope_note"] or "Check that date" in res["verification_scope_note"]


def test_cap57_maternity_start_and_late_confinement_with_an_expected_date() -> None:
    # Expected on 1 June 2026: s.12AA allows a start from 4 May (4 weeks before) to 18 May (2 weeks before).
    expected = dt.date(2026, 6, 1)
    base = {"leave_type": "maternity", "total_wages_12m_cents": 36_500_000}

    def evaluate(days_before: int, confined_after: int | None = None, **extra: object) -> dict[str, object]:
        dates = {
            "leave_commencement_date": (expected - dt.timedelta(days=days_before)).isoformat(),
            "expected_date_of_confinement": expected.isoformat(),
        }
        if confined_after is not None:
            dates["confinement_or_birth_date"] = (expected + dt.timedelta(days=confined_after)).isoformat()
        return execute_tool("hk_sickness_parental_leave_eval", {**base, **dates, **extra})

    # 1. The start, with the confinement not known yet or after it.
    for days_before in (13, 14, 15, 27, 28, 29):
        for confined_after in (None, 0):
            if 14 <= days_before <= 28:
                assert evaluate(days_before, confined_after)["paid_days"] == 98
            else:
                with pytest.raises(ValueError, match="as late as 2 weeks" if days_before < 14 else "at most 4 weeks"):
                    evaluate(days_before, confined_after)

    # 2. s.12(2)(a)(ii): a confinement before the s.12AA date starts the leave, but only on that day. One in the last 2
    # weeks does not move the start.
    early = evaluate(42, -42)
    assert early["paid_days"] == 98 and early["late_confinement_extra_unpaid_days"] == 0
    for days_before, confined_after, reason in (
        (42, None, "at most 4 weeks"),
        (42, -41, "at most 4 weeks"),
        (13, -13, "A confinement after that does not move the start"),
        (0, 0, "A confinement after that does not move the start"),
    ):
        with pytest.raises(ValueError, match=reason):
            evaluate(days_before, confined_after)
    with pytest.raises(ValueError, match="no later than the confinement"):
        evaluate(28, -29)

    # 3. s.12(2)(b): one more day of leave for each day after the expected date, without pay.
    for confined_after, extra_days in ((None, None), (-28, 0), (0, 0), (1, 1), (7, 7), (30, 30)):
        res = evaluate(28, confined_after)
        assert res["late_confinement_extra_unpaid_days"] == extra_days
        assert (res["statutory_max_days"], res["paid_days"]) == (98, 98)
        assert res["total_statutory_pay_cents"] == 7_840_000
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"] == [*LEAN_THEOREMS, *EXPECTED_DATE_LEAN_THEOREMS]
    # Unpaid leave is extended too, but nothing is due without a continuous contract (s.12(1)).
    unpaid = evaluate(28, 7, continuous_employment_weeks=39)
    assert (unpaid["unpaid_leave_entitlement_days"], unpaid["late_confinement_extra_unpaid_days"]) == (98, 7)
    for confined_after in (None, 7):
        no_contract = evaluate(28, confined_after, has_continuous_contract=False)
        assert no_contract["late_confinement_extra_unpaid_days"] == 0

    # The Ordinance sets no limit. Past 6 weeks the figures stay, but the receipt asks for the dates to be checked.
    for confined_after, tier in ((42, "tier3_lean4_proved"), (43, "tier1_official_vectors")):
        res = evaluate(28, confined_after)
        assert (res["late_confinement_extra_unpaid_days"], res["paid_days"]) == (confined_after, 98)
        assert res["verification_tier"] == tier
        assert ("check both dates" in res.get("verification_scope_note", "")) is (confined_after == 43)

    # 4. s.2: before 24 weeks of pregnancy it may be a miscarriage, so the receipt steps down.
    for days_before, tier in ((112, "tier3_lean4_proved"), (113, "tier1_official_vectors")):
        res = evaluate(days_before, -days_before)
        assert res["verification_tier"] == tier
        assert ("miscarriage" in res.get("verification_scope_note", "")) is (days_before == 113)

    # 5. Without the date there is no such field.
    plain = execute_tool("hk_sickness_parental_leave_eval", {**base, "leave_commencement_date": "2026-05-04"})
    assert not {"expected_date_of_confinement", "late_confinement_extra_unpaid_days"} & plain.keys()


def test_cap57_paternity_leave_before_the_birth_with_an_expected_date() -> None:
    # Expected on 1 June 2026: s.15E(3)(a) lets paternity leave start from 4 May, 4 weeks before.
    base = {
        "leave_type": "paternity",
        "expected_date_of_confinement": "2026-06-01",
        "total_wages_12m_cents": 36_500_000,
    }

    def evaluate(starts: str, birth: str | None) -> dict[str, object]:
        dates = {"leave_commencement_date": starts} | ({"confinement_or_birth_date": birth} if birth else {})
        return execute_tool("hk_sickness_parental_leave_eval", base | dates)

    for birth, tier in (("2026-06-01", "tier3_lean4_proved"), (None, "tier1_official_vectors")):
        with pytest.raises(ValueError, match="at most 4 weeks before"):
            evaluate("2026-05-03", birth)
        for starts in ("2026-05-04", "2026-05-05", "2026-05-31"):
            res = evaluate(starts, birth)
            assert (res["paid_days"], res["total_statutory_pay_cents"]) == (5, 400_000)
            assert res["verification_tier"] == tier
            assert "late_confinement_extra_unpaid_days" not in res

    # After an early birth the words of s.15E(3)(a) still start the period on 4 May. The tool does not decide the point.
    for starts, tier in (("2026-04-20", "tier1_official_vectors"), ("2026-05-04", "tier3_lean4_proved")):
        res = evaluate(starts, "2026-04-20")
        assert (res["paid_days"], res["verification_tier"]) == (5, tier)
    with pytest.raises(ValueError, match="at most 4 weeks before"):
        evaluate("2026-04-19", "2026-04-20")


def test_cap57_zero_float_ast_and_pin_hygiene() -> None:
    src = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float constant found: {node.value}")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert len(node.value) <= 200, f"String exceeds 200 chars: {len(node.value)}"
        if isinstance(node, ast.Name) and node.id in {"float", "complex", "round"}:
            raise AssertionError(f"Banned numeric identifier: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr == "float":
            raise AssertionError("Banned .float attribute")
        if isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Div):
            raise AssertionError("True division banned")

    raw_fact = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap57_sickness_maternity_paternity.json"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap57"
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["retrieved_date"] == "2026-12-18"
    assert pin["bytes"] == len(raw_fact)
    assert pin["sha256"] == hashlib.sha256(raw_fact).hexdigest()


def test_cap57_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        valid_base = {
            "leave_type": "sickness",
            "leave_commencement_date": "2026-12-18",
            "total_wages_12m_cents": 36_500_000,
        }
        for ok_body in (
            valid_base,
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": "2027-01-01"},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": "2027-01-15"},
            {**valid_base, "leave_type": "paternity", "expected_date_of_confinement": "2027-01-15"},
        ):
            ok_resp = client.post("/v1/eval/hk_sickness_parental_leave_eval", json=ok_body)
            assert ok_resp.status_code == 200

        bad_bodies = (
            {"leave_commencement_date": "2026-12-18", "total_wages_12m_cents": 36_500_000},
            {"leave_type": "sickness", "total_wages_12m_cents": 36_500_000},
            {"leave_type": "sickness", "leave_commencement_date": "2026-12-18"},
            {**valid_base, "leave_type": "annual"},
            {**valid_base, "leave_commencement_date": "2025-02-29"},
            {**valid_base, "total_wages_12m_cents": -1},
            {**valid_base, "total_wages_12m_cents": 100.5},
            {**valid_base, "total_wages_12m_cents": True},
            {**valid_base, "excluded_wages_12m_cents": 36_500_001},
            {**valid_base, "period_calendar_days": 0},
            {**valid_base, "period_calendar_days": 367},
            {**valid_base, "period_calendar_days": 30, "excluded_days_12m": 30},
            {**valid_base, "excluded_days_12m": -1},
            {**valid_base, "has_continuous_contract": 1},
            {**valid_base, "continuous_employment_weeks": -1},
            {**valid_base, "completed_continuous_months": -1},
            {**valid_base, "accumulated_paid_sickness_days_override": 121},
            {**valid_base, "category_1_sickness_days_override": 10},
            {**valid_base, "accumulated_paid_sickness_days_override": 40, "category_1_sickness_days_override": 37},
            {**valid_base, "accumulated_paid_sickness_days_override": 10, "category_1_sickness_days_override": 11},
            {**valid_base, "accumulated_paid_sickness_days_override": 120, "category_1_sickness_days_override": 35},
            {**valid_base, "leave_days_requested": 121},
            {**valid_base, "leave_days_requested": -1},
            {**valid_base, "leave_type": "paternity", "leave_commencement_date": "2015-02-26"},
            {**valid_base, "expected_date_of_confinement": "2027-01-08"},
            {**valid_base, "leave_type": "paternity", "expected_date_of_confinement": "2027-01-16"},
            {**valid_base, "leave_type": "paternity", "expected_date_of_confinement": None},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": "2026-12-31"},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": "2027-01-16"},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": "2027-02-30"},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": None},
            {**valid_base, "leave_type": "maternity", "expected_date_of_confinement": 20270108},
            {**valid_base, "unexpected_field": 123},
        )
        for bad_body in bad_bodies:
            resp = client.post("/v1/eval/hk_sickness_parental_leave_eval", json=bad_body)
            assert resp.status_code == 422, f"Expected 422 for {bad_body}, got {resp.status_code}"

        with pytest.raises(ValueError, match="no booleans"):
            eval_sickness_parental_leave(
                leave_type="sickness",
                leave_commencement_date="2026-12-18",
                total_wages_12m_cents=True,  # type: ignore[arg-type]
            )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
