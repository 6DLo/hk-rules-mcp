"""Unit, boundary-sweep, and HTTP 422 tests for HKEX MB LR Ch. 13 & App. C3 blackout periods."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_hkex_ch13_results_blackout_eval"
FACT_PATH = ROOT / "facts" / "hkex_ch13_results_blackout_deadlines.json"
PIN_PATH = ROOT / "facts" / "pins" / "hkex_ch13_results_blackout_deadlines.json"
VECTORS_PATH = ROOT / "vectors" / "suites" / "hkex_ch13_results_blackout_deadlines.json"
RULE_PATH = ROOT / "hk_rules_mcp" / "rules" / "hkex_ch13_results_blackout_deadlines.py"


def _iter_strings(obj: object) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, list):
        out: list[str] = []
        for item in obj:
            out.extend(_iter_strings(item))
        return out
    if isinstance(obj, dict):
        out = []
        for val in obj.values():
            out.extend(_iter_strings(val))
        return out
    return []


def test_fact_pin_and_clean_room_invariants() -> None:
    raw = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["upstream_url"].startswith("https://")
    assert pin["authority_class"] == "hk_regulator_nonstatutory"
    assert pin["content_kind"] == "clean_room_parameters"

    facts = json.loads(raw.decode("utf-8"))
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts
    for s in _iter_strings(facts):
        assert len(s) <= 200, f"String exceeds 200-char HKEX clean-room cap: {s!r}"

    tree = ast.parse(RULE_PATH.read_text(encoding="utf-8"), filename=str(RULE_PATH))
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float))
        assert not (isinstance(node, ast.Name) and node.id == "float")
        if isinstance(node, ast.Import):
            assert all(alias.name != "subprocess" for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module != "subprocess"


def test_all_suite_vectors() -> None:
    vectors = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for v in vectors:
        assert v["source_type"] == "clean_room_synthetic"
        res = execute_tool(v["tool"], v["input"])
        assert res["ok"] is True
        assert res["verification_tier"] == "tier3_lean4_proved"
        assert res["lean_theorems"]
        for key, expected in v["expect"].items():
            assert res[key] == expected, f"{v['id']}: {key} expected {expected!r}, got {res[key]!r}"


def test_reporting_deadline_boundary_sweeps() -> None:
    # End-of-month preservation: 2026-06-30 + 2m = 2026-08-31 (not 2026-08-30)
    for act, on_time, until, overdue, status, risk in (
        ("2026-08-30", True, 1, 0, "on_time", False),
        ("2026-08-31", True, 0, 0, "on_time", False),
        ("2026-09-01", False, 0, 1, "overdue", True),
    ):
        res = execute_tool(
            TOOL,
            {
                "mode": "reporting_deadline",
                "filing_kind": "interim_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-06-30",
                "action_date": act,
            },
        )
        assert res["deadline_date"] == "2026-08-31"
        assert res["is_on_time"] is on_time
        assert res["days_until_deadline"] == until
        assert res["days_overdue"] == overdue
        assert res["status"] == status
        assert res["trading_suspension_risk"] is risk
        assert "stale_weight_warning" not in res

    # Annual report domicile routing: HK -> 13.46(1), overseas/PRC -> 13.46(2)(a)
    for dom, ref in (("hong_kong", "MB LR 13.46(1)"), ("overseas_or_prc", "MB LR 13.46(2)(a)")):
        res = execute_tool(
            TOOL,
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_report",
                "issuer_domicile": dom,
                "period_end_date": "2026-12-31",
                "action_date": "2027-04-30",
            },
        )
        assert res["deadline_date"] == "2027-04-30"
        assert res["rule_ref"] == ref

    # Leap-year EOM: 2024-02-29 + 3m = 2024-05-31; 2027-11-30 + 3m = 2028-02-29
    r1 = execute_tool(
        TOOL,
        {
            "mode": "reporting_deadline",
            "filing_kind": "annual_results",
            "issuer_domicile": "hong_kong",
            "period_end_date": "2024-02-29",
            "action_date": "2024-05-31",
        },
    )
    assert r1["deadline_date"] == "2024-05-31"

    r2 = execute_tool(
        TOOL,
        {
            "mode": "reporting_deadline",
            "filing_kind": "interim_report",
            "issuer_domicile": "hong_kong",
            "period_end_date": "2027-11-30",
            "action_date": "2028-02-29",
        },
    )
    assert r2["deadline_date"] == "2028-02-29"

    # Non-EOM clamping: 2026-10-30 + 4m = 2027-02-28
    r3 = execute_tool(
        TOOL,
        {
            "mode": "reporting_deadline",
            "filing_kind": "annual_report",
            "issuer_domicile": "hong_kong",
            "period_end_date": "2026-10-30",
            "action_date": "2027-02-28",
        },
    )
    assert r3["deadline_date"] == "2027-02-28"


def test_blackout_window_boundary_and_cutoff_sweeps() -> None:
    # Full 60-day annual blackout: period_end 2026-12-31, pub 2027-03-02 -> span 61d, start 2027-01-01
    for deal, in_blk, permitted, is_pub, status in (
        ("2026-12-31", False, True, False, "outside_blackout"),
        ("2027-01-01", True, False, False, "prohibited_blackout"),
        ("2027-03-01", True, False, False, "prohibited_blackout"),
        ("2027-03-02", True, False, True, "prohibited_publication_day"),
        ("2027-03-03", False, True, False, "outside_blackout"),
    ):
        res = execute_tool(
            TOOL,
            {
                "mode": "blackout_window",
                "result_kind": "annual",
                "period_end_date": "2026-12-31",
                "publication_date": "2027-03-02",
                "dealing_date": deal,
            },
        )
        assert res["blackout_start_date"] == "2027-01-01"
        assert res["shorter_window_applied"] is False
        assert res["pre_publication_blackout_days"] == 60
        assert res["in_blackout_period"] is in_blk
        assert res["dealing_permitted"] is permitted
        assert res["is_publication_day"] is is_pub
        assert res["status"] == status
        assert res["exchange_notice_required"] is True
        assert "stale_weight_warning" not in res

    # Exact threshold 61d span (full 60d) vs 60d span (shorter 59d starting day after period_end)
    r_61 = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2027-03-02",
            "dealing_date": "2026-12-31",
        },
    )
    assert r_61["days_period_end_to_publication"] == 61
    assert r_61["shorter_window_applied"] is False
    assert r_61["blackout_start_date"] == "2027-01-01"
    assert r_61["pre_publication_blackout_days"] == 60
    assert r_61["shorter_window_inclusive_anchor"] == "day_after_period_end"
    assert r_61["in_blackout_period"] is False
    assert r_61["dealing_permitted"] is True

    r_60_fye = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2027-03-01",
            "dealing_date": "2026-12-31",
        },
    )
    assert r_60_fye["days_period_end_to_publication"] == 60
    assert r_60_fye["shorter_window_applied"] is True
    assert r_60_fye["blackout_start_date"] == "2027-01-01"
    assert r_60_fye["pre_publication_blackout_days"] == 59
    assert r_60_fye["in_blackout_period"] is False
    assert r_60_fye["dealing_permitted"] is True

    r_60_day1 = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2027-03-01",
            "dealing_date": "2027-01-01",
        },
    )
    assert r_60_day1["shorter_window_applied"] is True
    assert r_60_day1["blackout_start_date"] == "2027-01-01"
    assert r_60_day1["pre_publication_blackout_days"] == 59
    assert r_60_day1["in_blackout_period"] is True
    assert r_60_day1["dealing_permitted"] is False

    # Same-day publication clamps to publication_date; next-day starts on period_end_date + 1
    r_same_out = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2026-12-31",
            "dealing_date": "2026-12-30",
        },
    )
    assert r_same_out["shorter_window_applied"] is True
    assert r_same_out["blackout_start_date"] == "2026-12-31"
    assert r_same_out["pre_publication_blackout_days"] == 0
    assert r_same_out["in_blackout_period"] is False
    assert r_same_out["dealing_permitted"] is True

    r_same_pub = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2026-12-31",
            "dealing_date": "2026-12-31",
        },
    )
    assert r_same_pub["shorter_window_applied"] is True
    assert r_same_pub["blackout_start_date"] == "2026-12-31"
    assert r_same_pub["pre_publication_blackout_days"] == 0
    assert r_same_pub["is_publication_day"] is True
    assert r_same_pub["in_blackout_period"] is True
    assert r_same_pub["dealing_permitted"] is False
    assert r_same_pub["status"] == "prohibited_publication_day"

    r_next_day = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "annual",
            "period_end_date": "2026-12-31",
            "publication_date": "2027-01-01",
            "dealing_date": "2026-12-31",
        },
    )
    assert r_next_day["shorter_window_applied"] is True
    assert r_next_day["blackout_start_date"] == "2027-01-01"
    assert r_next_day["pre_publication_blackout_days"] == 0
    assert r_next_day["in_blackout_period"] is False
    assert r_next_day["dealing_permitted"] is True

    # Appendix 10 -> Appendix C3 cutoff on 2023-12-31
    pre = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "quarterly",
            "period_end_date": "2023-11-30",
            "publication_date": "2023-12-30",
            "dealing_date": "2023-12-15",
        },
    )
    assert pre["regime_applied"] == "hkex_app10_model_code_r_a3"
    assert pre["rule_ref"] == "App. 10 r. A.3(a)(ii)"
    assert pre["notice_ref"] == "App. 10 r. A.3(b)"

    on_cut = execute_tool(
        TOOL,
        {
            "mode": "blackout_window",
            "result_kind": "quarterly",
            "period_end_date": "2023-11-30",
            "publication_date": "2023-12-31",
            "dealing_date": "2023-12-15",
        },
    )
    assert on_cut["regime_applied"] == "hkex_app_c3_model_code_r_a3"
    assert on_cut["rule_ref"] == "App. C3 r. A.3(a)(ii)"
    assert on_cut["notice_ref"] == "App. C3 r. A.3(b)"


def test_results_calendar_pre_and_post_cutoff() -> None:
    pre = execute_tool(
        TOOL,
        {
            "mode": "results_calendar",
            "cycle_kind": "annual",
            "issuer_domicile": "overseas_or_prc",
            "period_end_date": "2022-12-31",
        },
    )
    assert pre["regime_applied"] == "hkex_mb_ch13_and_app10_calendar"
    assert pre["results_deadline_date"] == "2023-03-31"
    assert pre["report_deadline_date"] == "2023-04-30"
    assert pre["report_rule_ref"] == "MB LR 13.46(2)(a)"
    assert pre["blackout_regime_ref"] == "App. 10 r. A.3"

    post = execute_tool(
        TOOL,
        {
            "mode": "results_calendar",
            "cycle_kind": "interim",
            "issuer_domicile": "hong_kong",
            "period_end_date": "2026-06-30",
        },
    )
    assert post["regime_applied"] == "hkex_mb_ch13_and_app_c3_calendar"
    assert post["results_deadline_date"] == "2026-08-31"
    assert post["report_deadline_date"] == "2026-09-30"
    assert post["blackout_start_if_on_deadline"] == "2026-08-01"
    assert post["blackout_regime_ref"] == "App. C3 r. A.3"


def test_http_422_bad_inputs_including_whitespace_and_cross_mode() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        bad_payloads = [
            {},
            {"mode": "invalid"},
            {"mode": "reporting_deadline", "filing_kind": "annual_results"},
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-12-31",
                "action_date": "2026-12-30",
            },
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-12-31 ",
                "action_date": "2027-03-31",
            },
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": " 2026-12-31",
                "action_date": "2027-03-31",
            },
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-12-31\n",
                "action_date": "2027-03-31",
            },
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-12-31",
                "action_date": "2027-03-31",
                "result_kind": "annual",
            },
            {
                "mode": "reporting_deadline",
                "filing_kind": "annual_results",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-12-31",
                "action_date": "2027-03-31",
                "extra_key": 1,
            },
            {
                "mode": "blackout_window",
                "result_kind": "annual",
                "period_end_date": "2026-12-31",
                "publication_date": "2026-12-30",
                "dealing_date": "2026-12-30",
            },
            {
                "mode": "blackout_window",
                "result_kind": "annual",
                "period_end_date": "2026-12-31",
                "publication_date": "2027-03-25",
                "dealing_date": "2027-02-29",
            },
            {
                "mode": "blackout_window",
                "result_kind": "monthly",
                "period_end_date": "2026-12-31",
                "publication_date": "2027-03-25",
                "dealing_date": "2027-02-01",
            },
            {
                "mode": "blackout_window",
                "result_kind": "annual",
                "period_end_date": "2026-12-31",
                "publication_date": "2027-03-25",
                "dealing_date": "2027-02-01",
                "issuer_domicile": "hong_kong",
            },
            {
                "mode": "results_calendar",
                "cycle_kind": "quarterly",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2026-03-31",
            },
            {
                "mode": "results_calendar",
                "cycle_kind": "annual",
                "issuer_domicile": "hong_kong",
                "period_end_date": "1989-12-31",
            },
            {
                "mode": "results_calendar",
                "cycle_kind": "annual",
                "issuer_domicile": "hong_kong",
                "period_end_date": "2100-01-01",
            },
        ]
        for payload in bad_payloads:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
