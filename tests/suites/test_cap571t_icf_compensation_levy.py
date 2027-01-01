"""Unit, boundary-sweep, monotonicity, HTTP 422, and pin-integrity tests for Cap. 571T / 571AC / 571AB (#416)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool  # noqa: E402
from hk_rules_mcp.rules.cap571t_icf_compensation_levy import (  # noqa: E402
    FACT_FILE,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_CONTRACTS,
    RULE_ID,
    STATUTORY_CUTOFFS,
)

TOOL = "hk_cap571t_icf_eval"
PRE_2020_CAP = 15_000_000
POST_2020_CAP = 50_000_000
PRE_2020_SUSP = 140_000_000_000
PRE_2020_REIN = 100_000_000_000
POST_2020_SUSP = 300_000_000_000
POST_2020_REIN = 200_000_000_000


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "default_date": "2026-06-01",
        "product_channel": "hk_sehk_securities",
        "claimant_status": "qualifying_retail_client",
        "securities_loss_cents": 0,
        "futures_loss_cents": 0,
        "notice_published": False,
        "icf_nav_cents": 250_000_000_000,
        "exemption_notice_active": True,
        "securities_consideration_cents": 0,
        "standard_futures_contracts": 0,
        "mini_futures_contracts": 0,
        "stock_futures_contracts": 0,
    }
    payload.update(overrides)
    return payload


def test_cap571t_fact_pin_and_no_dead_keys() -> None:
    fact_path = REPO_ROOT / FACT_FILE
    pin_path = REPO_ROOT / "facts" / "pins" / "cap571t_icf_compensation_levy.json"
    raw = fact_path.read_bytes()
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    facts = json.loads(raw.decode("utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"].startswith("https://www.elegislation.gov.hk/")
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts
    assert STATUTORY_CUTOFFS["sfo_commencement"] == "2003-04-01"
    assert STATUTORY_CUTOFFS["cap571ab_levy_exemption_2005"] == "2005-12-19"
    assert STATUTORY_CUTOFFS["cap571t_ac_ab_2019_amendments"] == "2020-01-01"

    src = (REPO_ROOT / "hk_rules_mcp" / "rules" / "cap571t_icf_compensation_levy.py").read_text(encoding="utf-8")
    for top_key in ("sfo_commencement_date", "levy_exemption_2005_cutoff_date", "amendments_2019_cutoff_date"):
        assert f'"{top_key}"' in src, f"Unused fact key {top_key}"
    for group in ("compensation_limits", "claim_windows", "levy_triggers", "levy_rates"):
        for key in facts[group]:
            assert f'"{key}"' in src, f"Unused fact key {group}.{key}"


def test_cap571t_vectors_all_pass() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap571t_icf_compensation_levy.json").read_text(encoding="utf-8")
    )
    assert len(vec_doc["vectors"]) >= 12
    seen_ids: set[str] = set()
    for vec in vec_doc["vectors"]:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["rule_id"] == RULE_ID
        assert res["lean_theorems"] == list(LEAN_THEOREMS)
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)


@pytest.mark.parametrize(
    ("default_date", "cap"),
    [
        ("2019-12-31", PRE_2020_CAP),
        ("2020-01-01", POST_2020_CAP),
    ],
)
def test_compensation_cap_threshold_sweeps(default_date: str, cap: int) -> None:
    for delta, want_pay, want_excess in [(-1, cap - 1, 0), (0, cap, 0), (1, cap, 1)]:
        res = execute_tool(
            TOOL,
            _base(
                default_date=default_date,
                product_channel="hk_securities_and_futures",
                securities_loss_cents=cap + delta,
                futures_loss_cents=cap + delta,
            ),
        )
        assert res["per_asset_cap_cents"] == cap
        assert res["combined_max_cap_cents"] == cap * 2
        assert res["securities_payable_cents"] == want_pay
        assert res["futures_payable_cents"] == want_pay
        assert res["total_payable_cents"] == want_pay * 2
        assert res["securities_excess_loss_cents"] == want_excess
        assert res["futures_excess_loss_cents"] == want_excess


def test_stock_connect_northbound_cutoff_and_exclusions() -> None:
    r_pre = execute_tool(
        TOOL,
        _base(
            default_date="2019-12-31",
            product_channel="stock_connect_northbound_securities",
            securities_loss_cents=1_000_000,
        ),
    )
    assert r_pre["securities_covered"] is False
    assert r_pre["claim_eligible"] is False
    assert r_pre["total_payable_cents"] == 0

    r_post = execute_tool(
        TOOL,
        _base(
            default_date="2020-01-01",
            product_channel="stock_connect_northbound_securities",
            securities_loss_cents=1_000_000,
            futures_loss_cents=500_000,
        ),
    )
    assert r_post["securities_covered"] is True
    assert r_post["futures_covered"] is False
    assert r_post["securities_payable_cents"] == 1_000_000
    assert r_post["futures_payable_cents"] == 0

    for excl_channel in ("stock_connect_southbound_securities", "otc_non_exchange_product"):
        r_excl = execute_tool(
            TOOL,
            _base(product_channel=excl_channel, securities_loss_cents=1_000_000, futures_loss_cents=1_000_000),
        )
        assert r_excl["claim_eligible"] is False
        assert r_excl["total_payable_cents"] == 0
        assert r_excl["total_excess_loss_cents"] == 2_000_000


@pytest.mark.parametrize(
    ("default_date", "susp", "rein"),
    [
        ("2019-12-31", PRE_2020_SUSP, PRE_2020_REIN),
        ("2020-01-01", POST_2020_SUSP, POST_2020_REIN),
    ],
)
def test_levy_nav_trigger_strict_cliffs(default_date: str, susp: int, rein: int) -> None:
    cases = [
        (rein - 1, True, "reinstate_levy_s26_termination_required"),
        (rein - 1, False, "hold_current_status"),
        (rein, True, "hold_current_status"),
        (rein + 1, False, "hold_current_status"),
        (susp - 1, False, "hold_current_status"),
        (susp, False, "hold_current_status"),
        (susp + 1, False, "suspend_levy_s25_notice_allowed"),
        (susp + 1, True, "hold_current_status"),
    ]
    for nav, ex_active, want in cases:
        res = execute_tool(TOOL, _base(default_date=default_date, icf_nav_cents=nav, exemption_notice_active=ex_active))
        assert res["levy_nav_checked"] is True
        assert res["levy_suspension_threshold_cents"] == susp
        assert res["levy_reinstatement_threshold_cents"] == rein
        assert res["s25_exemption_min_lead_months"] == 1
        assert res["s26_termination_min_lead_months"] == 2
        assert res["levy_trigger_action"] == want


def test_omitted_nav_skips_levy_trigger() -> None:
    payload = _base(securities_loss_cents=10_000_000)
    payload.pop("icf_nav_cents", None)
    res = execute_tool(TOOL, payload)
    assert res["levy_nav_checked"] is False
    assert res["levy_trigger_action"] == "not_evaluated"
    assert res["s25_exemption_min_lead_months"] == 1
    assert res["s26_termination_min_lead_months"] == 2

    payload["icf_nav_cents"] = None
    res_null = execute_tool(TOOL, payload)
    assert res_null["levy_nav_checked"] is False
    assert res_null["levy_trigger_action"] == "not_evaluated"
    assert res_null["s25_exemption_min_lead_months"] == 1
    assert res_null["s26_termination_min_lead_months"] == 2


def test_levy_2005_exemption_cutoff_and_rounding_cliffs() -> None:
    # 2005-12-18 vs 2005-12-19 exemption cutoff
    r_pre = execute_tool(
        TOOL,
        _base(
            default_date="2005-12-18",
            product_channel="hk_securities_and_futures",
            exemption_notice_active=True,
            securities_consideration_cents=25_000,
            standard_futures_contracts=2,
            mini_futures_contracts=3,
            stock_futures_contracts=4,
        ),
    )
    assert r_pre["levy_exemption_2005_in_force"] is False
    assert r_pre["effective_levy_suspended"] is False
    assert r_pre["statutory_securities_levy_per_side_cents"] == 1
    assert r_pre["statutory_futures_levy_per_side_cents"] == 170
    assert r_pre["payable_total_levy_per_side_cents"] == 171

    r_on = execute_tool(
        TOOL,
        _base(
            default_date="2005-12-19",
            product_channel="hk_securities_and_futures",
            exemption_notice_active=True,
            securities_consideration_cents=25_000,
            standard_futures_contracts=2,
        ),
    )
    assert r_on["levy_exemption_2005_in_force"] is True
    assert r_on["effective_levy_suspended"] is True
    assert r_on["payable_total_levy_per_side_cents"] == 0

    # Rounding cliff: 24999 -> 0, 25000 -> 1, 74999 -> 1, 75000 -> 2
    for cons, want in [(24_999, 0), (25_000, 1), (74_999, 1), (75_000, 2)]:
        res = execute_tool(
            TOOL,
            _base(exemption_notice_active=False, securities_consideration_cents=cons),
        )
        assert res["statutory_securities_levy_per_side_cents"] == want
        assert res["payable_total_levy_per_side_cents"] == want

    # Uncovered channels and mismatched product classes carry zero statutory levy.
    for ch, d, want_sec, want_fut in [
        ("otc_non_exchange_product", "2026-06-01", 0, 0),
        ("stock_connect_southbound_securities", "2026-06-01", 0, 0),
        ("stock_connect_northbound_securities", "2019-12-31", 0, 0),
        ("stock_connect_northbound_securities", "2020-01-01", 200, 0),
        ("hk_sehk_securities", "2026-06-01", 200, 0),
        ("hk_hkfe_futures", "2026-06-01", 0, 50),
    ]:
        res = execute_tool(
            TOOL,
            _base(
                default_date=d,
                product_channel=ch,
                exemption_notice_active=False,
                securities_consideration_cents=10_000_000,
                standard_futures_contracts=1,
            ),
        )
        assert res["statutory_securities_levy_per_side_cents"] == want_sec, (ch, d, res)
        assert res["statutory_futures_levy_per_side_cents"] == want_fut, (ch, d, res)
        assert res["payable_total_levy_per_side_cents"] == want_sec + want_fut, (ch, d, res)

    # Exact SFO commencement day is accepted; split-date routes claim and levy independently.
    r_sfo = execute_tool(TOOL, _base(default_date="2003-04-01", securities_loss_cents=100))
    assert r_sfo["compensation_regime"] == "pre_2020_150k"
    assert r_sfo["levy_assessment_date"] == "2003-04-01"

    r_split = execute_tool(
        TOOL,
        _base(
            default_date="2019-12-31",
            levy_assessment_date="2020-01-01",
            product_channel="stock_connect_northbound_securities",
            securities_loss_cents=20_000_000,
            icf_nav_cents=200_000_000_000,
            exemption_notice_active=False,
            securities_consideration_cents=10_000_000,
        ),
    )
    assert r_split["claim_eligible"] is False
    assert r_split["levy_regime"] == "post_2020_3000m_2000m"
    assert r_split["levy_trigger_action"] == "hold_current_status"
    assert r_split["statutory_securities_levy_per_side_cents"] == 200

    # Omitted notice_closing_date yields None (unverified), never True; <= +3m is timely, > +3m is unchecked (never barred).
    r_omitted_close = execute_tool(
        TOOL,
        _base(default_date="2025-11-01", notice_published=True, notice_date="2025-11-30"),
    )
    assert r_omitted_close["notice_period_compliant"] is None
    assert r_omitted_close["statutory_min_deadline_date"] == "2026-02-28"
    assert r_omitted_close["effective_deadline_date"] is None

    r_omitted_on_min = execute_tool(
        TOOL,
        _base(default_date="2025-11-01", notice_published=True, notice_date="2025-11-30", claim_lodged_date="2026-02-28"),
    )
    assert r_omitted_on_min["claim_timeliness_checked"] is True
    assert r_omitted_on_min["claim_lodged_on_time"] is True
    assert r_omitted_on_min["claim_barred_absent_sfc_discretion"] is False

    r_omitted_after_min = execute_tool(
        TOOL,
        _base(default_date="2025-11-01", notice_published=True, notice_date="2025-11-30", claim_lodged_date="2026-03-01"),
    )
    assert r_omitted_after_min["effective_deadline_date"] is None
    assert r_omitted_after_min["claim_timeliness_checked"] is False
    assert r_omitted_after_min["claim_lodged_on_time"] is None
    assert r_omitted_after_min["claim_barred_absent_sfc_discretion"] is None


def test_claim_window_boundaries_and_monotonicity() -> None:
    # Notice 2025-01-31 -> +3m clamps to 2025-04-30; short closing date is flagged non-compliant with no synthetic bar date.
    for closing, want_ok, want_eff, want_checked, want_on_time, want_barred in [
        ("2025-04-29", False, None, False, None, None),
        ("2025-04-30", True, "2025-04-30", True, True, False),
        ("2025-05-01", True, "2025-05-01", True, True, False),
    ]:
        res = execute_tool(
            TOOL,
            _base(
                default_date="2025-01-15",
                notice_published=True,
                notice_date="2025-01-31",
                notice_closing_date=closing,
                claim_lodged_date="2025-04-30",
            ),
        )
        assert res["statutory_min_deadline_date"] == "2025-04-30"
        assert res["effective_deadline_date"] == want_eff
        assert res["notice_period_compliant"] is want_ok
        assert res["claim_timeliness_checked"] is want_checked
        assert res["claim_lodged_on_time"] is want_on_time
        assert res["claim_barred_absent_sfc_discretion"] is want_barred

    # Pre-notice claim lodged between default_date and notice_date is valid and timely.
    res_pre_notice = execute_tool(
        TOOL,
        _base(
            default_date="2025-01-10",
            notice_published=True,
            notice_date="2025-02-01",
            notice_closing_date="2025-05-01",
            claim_lodged_date="2025-01-20",
        ),
    )
    assert res_pre_notice["claim_timeliness_checked"] is True
    assert res_pre_notice["claim_lodged_on_time"] is True
    assert res_pre_notice["claim_barred_absent_sfc_discretion"] is False

    # Valid 3-month notice + late lodging (+1 day) IS time-barred absent SFC discretion.
    res_valid_late = execute_tool(
        TOOL,
        _base(
            default_date="2025-01-15",
            notice_published=True,
            notice_date="2025-01-31",
            notice_closing_date="2025-04-30",
            claim_lodged_date="2025-05-01",
        ),
    )
    assert res_valid_late["notice_period_compliant"] is True
    assert res_valid_late["effective_deadline_date"] == "2025-04-30"
    assert res_valid_late["claim_timeliness_checked"] is True
    assert res_valid_late["claim_lodged_on_time"] is False
    assert res_valid_late["claim_barred_absent_sfc_discretion"] is True
    assert len(res_valid_late["lean_theorem_kinds"]) == len(LEAN_THEOREMS)
    assert all(v == "general_property" for v in res_valid_late["lean_theorem_kinds"].values())

    # Short notice + late lodging does NOT fabricate a statutory bar date.
    res_late = execute_tool(
        TOOL,
        _base(
            default_date="2025-01-15",
            notice_published=True,
            notice_date="2025-01-31",
            notice_closing_date="2025-04-29",
            claim_lodged_date="2025-05-01",
        ),
    )
    assert res_late["notice_period_compliant"] is False
    assert res_late["effective_deadline_date"] is None
    assert res_late["claim_timeliness_checked"] is False
    assert res_late["claim_lodged_on_time"] is None
    assert res_late["claim_barred_absent_sfc_discretion"] is None

    # Missing awareness_date when no notice is published leaves timeliness unchecked (None).
    res_unchecked = execute_tool(
        TOOL,
        _base(default_date="2025-01-10", notice_published=False, claim_lodged_date="2025-06-01"),
    )
    assert res_unchecked["claim_timeliness_checked"] is False
    assert res_unchecked["claim_lodged_on_time"] is None
    assert res_unchecked["claim_barred_absent_sfc_discretion"] is None

    # No notice: awareness 2023-08-31 -> +6m clamps to leap-day 2024-02-29; notice_period_compliant is None.
    for lodged, want_ok in [("2024-02-28", True), ("2024-02-29", True), ("2024-03-01", False)]:
        res = execute_tool(
            TOOL,
            _base(
                default_date="2023-08-15",
                notice_published=False,
                awareness_date="2023-08-31",
                claim_lodged_date=lodged,
            ),
        )
        assert res["notice_period_compliant"] is None
        assert res["effective_deadline_date"] == "2024-02-29"
        assert res["claim_lodged_on_time"] is want_ok
        assert res["claim_barred_absent_sfc_discretion"] is (not want_ok)

    # Monotonicity in securities loss and futures loss
    prev_sec = -1
    for loss in (0, 100, 15_000_000, 50_000_000, 80_000_000):
        cur = execute_tool(TOOL, _base(securities_loss_cents=loss))["total_payable_cents"]
        assert cur >= prev_sec
        prev_sec = cur

    prev_fut = -1
    for loss in (0, 100, 15_000_000, 50_000_000, 80_000_000):
        cur = execute_tool(TOOL, _base(product_channel="hk_hkfe_futures", futures_loss_cents=loss))[
            "total_payable_cents"
        ]
        assert cur >= prev_fut
        prev_fut = cur


def test_http_422_bad_inputs() -> None:
    bad_cases: list[tuple[dict[str, Any], str]] = [
        (_base(default_date=" 2026-06-01"), "default_date"),
        (_base(default_date="2026-06-01 "), "default_date"),
        (_base(default_date="2026-6-1"), "2026-6-1"),
        (_base(default_date="1899-12-31"), "1899-12-31"),
        (_base(default_date="1900-01-01"), "2003-04-01"),
        (_base(default_date="2003-03-31"), "2003-04-01"),
        (_base(levy_assessment_date="2003-03-31"), "2003-04-01"),
        (_base(levy_assessment_date=" 2026-06-01"), "levy_assessment_date"),
        (_base(levy_assessment_date="2026-6-1"), "2026-6-1"),
        (_base(levy_assessment_date="2101-01-01"), "2101-01-01"),
        (_base(default_date="2101-01-01"), "2101-01-01"),
        (_base(default_date=None), "default_date"),
        (_base(product_channel=None), "product_channel"),
        (_base(claimant_status=None), "claimant_status"),
        (_base(securities_loss_cents=None), "securities_loss_cents"),
        (_base(futures_loss_cents=None), "futures_loss_cents"),
        (_base(notice_published=None), "notice_published"),
        (_base(exemption_notice_active=None), "exemption_notice_active"),
        (_base(securities_consideration_cents=None), "securities_consideration_cents"),
        (_base(standard_futures_contracts=None), "standard_futures_contracts"),
        (_base(mini_futures_contracts=None), "mini_futures_contracts"),
        (_base(stock_futures_contracts=None), "stock_futures_contracts"),
        (_base(product_channel="crypto_exchange"), "product_channel"),
        (_base(claimant_status="unknown"), "claimant_status"),
        (_base(securities_loss_cents=-1), "securities_loss_cents"),
        (_base(securities_loss_cents=1.5), "securities_loss_cents"),
        (_base(securities_loss_cents="100"), "securities_loss_cents"),
        (_base(securities_loss_cents=MAX_AMOUNT_CENTS + 1), "securities_loss_cents"),
        (_base(securities_loss_cents=True), "securities_loss_cents"),
        (_base(futures_loss_cents=-1), "futures_loss_cents"),
        (_base(futures_loss_cents=True), "futures_loss_cents"),
        (_base(futures_loss_cents=1.5), "futures_loss_cents"),
        (_base(futures_loss_cents=MAX_AMOUNT_CENTS + 1), "futures_loss_cents"),
        (_base(icf_nav_cents=-1), "icf_nav_cents"),
        (_base(icf_nav_cents=MAX_AMOUNT_CENTS + 1), "icf_nav_cents"),
        (_base(icf_nav_cents=True), "icf_nav_cents"),
        (_base(notice_published="true"), "notice_published"),
        (_base(exemption_notice_active=1), "exemption_notice_active"),
        (_base(securities_consideration_cents=-1), "securities_consideration_cents"),
        (_base(securities_consideration_cents=MAX_AMOUNT_CENTS + 1), "securities_consideration_cents"),
        (_base(standard_futures_contracts=-1), "standard_futures_contracts"),
        (_base(standard_futures_contracts=MAX_CONTRACTS + 1), "standard_futures_contracts"),
        (_base(mini_futures_contracts=-1), "mini_futures_contracts"),
        (_base(mini_futures_contracts=MAX_CONTRACTS + 1), "mini_futures_contracts"),
        (_base(stock_futures_contracts=-1), "stock_futures_contracts"),
        (_base(stock_futures_contracts=MAX_CONTRACTS + 1), "stock_futures_contracts"),
        (_base(notice_published=True), "notice_date"),
        (_base(notice_published=True, notice_date="2026-06-01", awareness_date="2026-06-02"), "awareness_date"),
        (_base(notice_published=False, notice_date="2026-06-01"), "notice_date"),
        (_base(notice_published=False, notice_closing_date="2026-09-01"), "notice_closing_date"),
        (_base(notice_published=True, notice_date=" 2026-06-01"), "notice_date"),
        (_base(notice_published=True, notice_date="2026-6-1"), "2026-6-1"),
        (_base(notice_published=True, notice_date="2025-02-29"), "day"),
        (_base(default_date="2026-06-01", notice_published=True, notice_date="2026-05-31"), "notice_date"),
        (_base(notice_published=True, notice_date="2026-06-01", notice_closing_date="2026-05-31"), "notice_closing_date"),
        (_base(notice_published=False, awareness_date=" 2026-06-01"), "awareness_date"),
        (_base(notice_published=False, awareness_date="2101-01-01"), "2101-01-01"),
        (_base(default_date="2026-06-01", notice_published=False, awareness_date="2026-05-31"), "awareness_date"),
        (_base(notice_published=False, claim_lodged_date=" 2026-06-01"), "claim_lodged_date"),
        (_base(notice_published=False, claim_lodged_date="2025-02-29"), "day"),
        (_base(default_date="2026-06-01", claim_lodged_date="2026-05-31"), "claim_lodged_date"),
        (
            _base(
                default_date="2026-06-01",
                notice_published=False,
                awareness_date="2026-06-15",
                claim_lodged_date="2026-06-14",
            ),
            "claim_lodged_date",
        ),
        (_base(notice_published=True, notice_date="2026-06-01", unexpected_field=1), "unexpected_field"),
    ]
    RATE_LIMITER.configure(limit_rpm=500)
    try:
        client = TestClient(app)
        for bad, expected_substr in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad)
            assert resp.status_code == 422, (bad, resp.status_code, resp.text)
            detail = str(resp.json().get("detail", ""))
            assert expected_substr in detail, (bad, expected_substr, detail)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
