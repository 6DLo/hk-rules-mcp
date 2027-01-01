"""Unit, boundary-sweep, HTTP 422, and import-order tests for Cap. 117 s. 45 / REIT relief (#476)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap117_s45_reit_relief_eval"

S45_BASE: dict[str, Any] = {
    "mode": "s45_intra_group",
    "execution_date": "2026-02-25",
    "stamp_duty_payable_cents": 100_000_000,
    "has_issued_share_capital": True,
    "has_separate_legal_personality": True,
    "issued_share_capital_bps": 7500,
    "beneficial_interest_bps": 7500,
    "voting_rights_bps": 0,
    "no_third_party_arrangement": True,
}

REIT_BASE: dict[str, Any] = {
    "mode": "reit_listing_waiver",
    "execution_date": "2026-11-06",
    "stamp_duty_payable_cents": 200_000_000,
    "is_prospective_sehk_listing_reit": True,
    "asset_kind": "spv_shares",
    "spv_non_residential_asset_bps": 9500,
    "listing_date": "2027-05-06",
    "remains_listed_2yr": True,
    "holds_assets_2yr": True,
}


def test_cap117_s45_reit_vectors() -> None:
    vec_path = REPO_ROOT / "vectors" / "suites" / "cap117_s45_reit_relief_2026.json"
    vectors = json.loads(vec_path.read_text(encoding="utf-8"))["vectors"]
    assert 12 <= len(vectors) <= 16
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["tool"] == TOOL
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(TOOL, vec["input"])
        for k, expected in vec["expect"].items():
            assert res[k] == expected, (vec["id"], k, res[k], expected)


def test_cap117_s45_legacy_and_bill3_threshold_sweeps() -> None:
    # Pre-2026-02-25 enacted 90% cliff: 8999 / 9000 / 9001
    for bps, want in ((8999, False), (9000, True), (9001, True)):
        res = execute_tool(
            TOOL,
            {**S45_BASE, "execution_date": "2026-02-24", "issued_share_capital_bps": bps},
        )
        assert res["s45_eligible_at_execution"] is want
        assert res["s45_association_threshold_bps"] == 9000
        assert res["legislative_status"] == "enacted"
        assert res["statutory_duty_due_cents"] == (0 if want else 100_000_000)
        assert res["projected_duty_due_cents"] == res["statutory_duty_due_cents"]
        assert res["reit_waiver_eligible_at_transfer"] is None

    # Pre-2026-02-25 legacy s. 45 requires separate legal personality even at 100% share capital
    res_no_sep = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-02-24",
            "has_separate_legal_personality": False,
            "issued_share_capital_bps": 10000,
        },
    )
    assert res_no_sep["s45_eligible_at_execution"] is False
    assert res_no_sep["statutory_duty_due_cents"] == 100_000_000
    assert res_no_sep["projected_duty_due_cents"] == 100_000_000
    assert res_no_sep["primary_disqualification_reason"] == "s45_no_separate_legal_personality"

    # Post-2026-02-25 Bill 3 75% cliff (non-share-capital LLP): 7499 / 7500 / 7501
    for bps, want in ((7499, False), (7500, True), (7501, True)):
        res = execute_tool(
            TOOL,
            {
                **S45_BASE,
                "has_issued_share_capital": False,
                "issued_share_capital_bps": 0,
                "beneficial_interest_bps": bps,
                "voting_rights_bps": 0,
            },
        )
        assert res["s45_eligible_at_execution"] is want
        assert res["s45_association_threshold_bps"] == 7500
        assert res["legislative_status"] == "bill_pending_enactment_retrospective_20260225"
        assert res["statutory_duty_due_cents"] == 100_000_000
        assert res["projected_duty_due_cents"] == (0 if want else 100_000_000)


def test_cap117_s45_sunday_rollover_and_timely_notification() -> None:
    # 2026-04-03 + 30 days = 2026-05-03 (Sunday) -> rolls to Monday 2026-05-04
    res_sun = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-04-03",
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "cessation_date": "2026-04-03",
            "notification_date": "2026-05-04",
        },
    )
    assert res_sun["s45_adjudication_deadline_date"] == "2026-05-04"
    assert res_sun["s45_notification_due_date"] == "2026-05-04"
    assert res_sun["s45_notification_on_time"] is True
    assert res_sun["s45_level2_fine_exposed"] is False
    assert res_sun["s45_failure_to_notify_max_fine_cents"] == 0

    # Notification 1 day after rolled deadline exposes Level 2 HK$5,000 max fine
    res_late = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-04-03",
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "cessation_date": "2026-04-03",
            "notification_date": "2026-05-05",
        },
    )
    assert res_late["s45_notification_on_time"] is False
    assert res_late["s45_level2_fine_exposed"] is True
    assert res_late["s45_failure_to_notify_max_fine_cents"] == 500_000


def test_cap117_s45_divergent_enacted_vs_bill3_preserves_notification_and_fine() -> None:
    # Enacted 90% satisfied (9500 bps share capital) while Bill 3 (<7500 bps ben/vote) is not.
    base = {
        **S45_BASE,
        "execution_date": "2026-02-25",
        "issued_share_capital_bps": 9500,
        "beneficial_interest_bps": 5000,
        "voting_rights_bps": 0,
    }
    res_open = execute_tool(TOOL, base)
    assert res_open["s45_enacted_eligible_at_execution"] is True
    assert res_open["s45_eligible_at_execution"] is False
    assert res_open["s45_enacted_clawback_triggered"] is False
    assert res_open["s45_clawback_triggered"] is False
    assert res_open["statutory_duty_relieved_cents"] == 100_000_000
    assert res_open["statutory_duty_due_cents"] == 0
    assert res_open["projected_duty_relieved_cents"] == 0
    assert res_open["projected_duty_due_cents"] == 100_000_000

    res_claw = execute_tool(
        TOOL,
        {
            **base,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-08-01",
        },
    )
    assert res_claw["s45_enacted_eligible_at_execution"] is True
    assert res_claw["s45_eligible_at_execution"] is False
    assert res_claw["s45_enacted_clawback_triggered"] is True
    assert res_claw["s45_clawback_triggered"] is True
    # 2026-06-01 + 30d = 2026-07-01 (HKSAR Establishment Day) -> rolls to 2026-07-02
    assert res_claw["s45_notification_due_date"] == "2026-07-02"
    assert res_claw["s45_notification_on_time"] is False
    assert res_claw["s45_level2_fine_exposed"] is True
    assert res_claw["s45_failure_to_notify_max_fine_cents"] == 500_000
    assert res_claw["s45_enacted_level2_fine_exposed"] is True
    assert res_claw["s45_enacted_failure_to_notify_max_fine_cents"] == 500_000
    assert res_claw["statutory_duty_relieved_cents"] == 0
    assert res_claw["statutory_duty_due_cents"] == 100_000_000
    assert res_claw["projected_duty_relieved_cents"] == 0
    assert res_claw["projected_duty_due_cents"] == 100_000_000
    assert res_claw["primary_disqualification_reason"] == "s45_ceased_association_within_2_years_clawback"

    # Notification on rolled day after HKSAR Establishment Day (2026-07-02) is timely
    res_hol_ok = execute_tool(
        TOOL,
        {
            **base,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-07-02",
        },
    )
    assert res_hol_ok["s45_notification_due_date"] == "2026-07-02"
    assert res_hol_ok["s45_notification_on_time"] is True
    assert res_hol_ok["s45_level2_fine_exposed"] is False
    assert res_hol_ok["s45_enacted_level2_fine_exposed"] is False
    assert res_hol_ok["s45_failure_to_notify_max_fine_cents"] == 0
    assert res_hol_ok["s45_enacted_failure_to_notify_max_fine_cents"] == 0

    # Easter multi-day holiday chain: 2026-03-04 + 30d = 2026-04-03 (Good Friday) -> 2026-04-08
    res_easter = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-03-04",
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
        },
    )
    assert res_easter["s45_adjudication_deadline_date"] == "2026-04-08"

    # Post-2026-02-25 LLP late notice: enacted fine is 0 (no enacted relief), projected fine is HK$5,000
    res_llp = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-02-25",
            "has_issued_share_capital": False,
            "issued_share_capital_bps": 0,
            "beneficial_interest_bps": 7500,
            "voting_rights_bps": 0,
            "cessation_date": "2026-06-01",
            "notification_date": "2026-08-01",
        },
    )
    assert res_llp["s45_enacted_eligible_at_execution"] is False
    assert res_llp["s45_enacted_clawback_triggered"] is False
    assert res_llp["s45_enacted_level2_fine_exposed"] is False
    assert res_llp["s45_enacted_failure_to_notify_max_fine_cents"] == 0
    assert res_llp["s45_level2_fine_exposed"] is True
    assert res_llp["s45_failure_to_notify_max_fine_cents"] == 500_000
    assert "hk_deadline_penalty_eval" in res_llp["statutory_scope_note"]
    assert "hk_stamp_duty_deadline_eval" not in res_llp["statutory_scope_note"]


def test_cap117_reit_spv_and_clawback_sweeps() -> None:
    # SPV 95% cliff: 9499 / 9500 / 9501
    for bps, want in ((9499, False), (9500, True), (9501, True)):
        res = execute_tool(TOOL, {**REIT_BASE, "spv_non_residential_asset_bps": bps})
        assert res["reit_waiver_eligible_at_transfer"] is want
        assert res["legislative_status"] == "legislative_proposal_not_yet_enacted"
        assert res["statutory_duty_relieved_cents"] == 0
        assert res["statutory_duty_due_cents"] == 200_000_000
        assert res["projected_duty_relieved_cents"] == (200_000_000 if want else 0)
        assert res["projected_duty_due_cents"] == (0 if want else 200_000_000)
        assert res["s45_eligible_at_execution"] is None

    # Pre-briefing transfer (2026-11-05 < 2026-11-06) is excluded
    res_pre = execute_tool(TOOL, {**REIT_BASE, "execution_date": "2026-11-05"})
    assert res_pre["reit_proposal_published_on_or_after"] is False
    assert res_pre["reit_waiver_eligible_at_transfer"] is False
    assert res_pre["projected_duty_relieved_cents"] == 0
    assert res_pre["projected_duty_due_cents"] == 200_000_000
    assert res_pre["primary_disqualification_reason"] == "reit_transfer_precedes_proposal_briefing_date"

    # Already HK-listed REIT excluded
    res_listed = execute_tool(TOOL, {**REIT_BASE, "is_prospective_sehk_listing_reit": False})
    assert res_listed["primary_disqualification_reason"] == "reit_not_prospective_sehk_listing"

    # Delisted / disposed within 2yr triggers clawback and clears both 2-year end dates
    res_delist = execute_tool(TOOL, {**REIT_BASE, "remains_listed_2yr": False})
    assert res_delist["reit_clawback_triggered"] is True
    assert res_delist["reit_holding_period_ends_date"] is None
    assert res_delist["reit_listing_period_ends_date"] is None
    assert res_delist["projected_duty_relieved_cents"] == 0
    assert res_delist["primary_disqualification_reason"] == "reit_delisted_within_2_years_clawback"

    res_disp = execute_tool(TOOL, {**REIT_BASE, "holds_assets_2yr": False})
    assert res_disp["reit_clawback_triggered"] is True
    assert res_disp["reit_holding_period_ends_date"] is None
    assert res_disp["reit_listing_period_ends_date"] is None
    assert res_disp["projected_duty_relieved_cents"] == 0
    assert res_disp["primary_disqualification_reason"] == "reit_asset_disposed_within_2_years_clawback"

    # Passing REIT anchors holding end to transfer date (execution_date + 2y) and listing end to listing_date + 2y
    res_ok = execute_tool(TOOL, REIT_BASE)
    assert res_ok["reit_holding_period_ends_date"] == "2028-11-06"
    assert res_ok["reit_listing_period_ends_date"] == "2029-05-06"

    # Listing date omitted -> no projected relief and no delisting clawback before listing exists
    no_list = dict(REIT_BASE)
    no_list.pop("listing_date")
    res_nolist = execute_tool(TOOL, {**no_list, "remains_listed_2yr": False})
    assert res_nolist["reit_listing_within_6m"] is None
    assert res_nolist["reit_holding_period_ends_date"] is None
    assert res_nolist["reit_listing_period_ends_date"] is None
    assert res_nolist["reit_clawback_triggered"] is False
    assert res_nolist["statutory_duty_due_cents"] == 200_000_000
    assert res_nolist["projected_duty_relieved_cents"] == 0
    assert res_nolist["projected_duty_due_cents"] == 200_000_000
    assert res_nolist["primary_disqualification_reason"] == "reit_listing_date_pending_6_month_confirmation"


def test_cap117_s45_reit_schedule_coverage_step_down() -> None:
    covered = execute_tool(TOOL, {**S45_BASE, "execution_date": "2027-06-30"})
    assert covered["schedule_coverage_complete"] is True
    assert covered["schedule_covered_until"] == "2027-06-30"
    assert covered["verification_tier"] == "tier3_lean4_proved"
    assert len(covered["lean_theorems"]) == 14

    past = execute_tool(TOOL, {**S45_BASE, "execution_date": "2027-07-01"})
    assert past["schedule_coverage_complete"] is False
    assert past["schedule_covered_until"] == "2027-06-30"
    assert past["verification_tier"] == "tier1_official_vectors"
    assert past["lean_theorems"] == []
    assert past["schedule_coverage_warning"].startswith("2027-07-01 is after 2027-06-30")


def test_cap117_s45_holiday_coverage_guard_steps_down_uncovered_years() -> None:
    # Scenario A: 2026 execution with 2028 cessation notification due (outside 2025-2027 holiday table)
    res_2028 = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-06-01",
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
            "cessation_date": "2027-12-02",
            "notification_date": "2028-01-03",
        },
    )
    assert res_2028["schedule_coverage_complete"] is True
    assert res_2028["holiday_coverage_complete"] is False
    assert res_2028["verification_tier"] == "tier1_official_vectors"
    assert res_2028["lean_theorems"] == []
    assert "2028" in res_2028["stale_weight_warning"]

    # Scenario B: 2024 execution (2024 adjudication due outside 2025-2027 holiday table)
    res_2024 = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2024-02-29",
            "issued_share_capital_bps": 9500,
            "beneficial_interest_bps": 9500,
        },
    )
    assert res_2024["holiday_coverage_complete"] is False
    assert res_2024["verification_tier"] == "tier1_official_vectors"
    assert res_2024["lean_theorems"] == []
    assert "2024" in res_2024["stale_weight_warning"]

    # In-coverage check: 2026 execution with no cessation
    res_ok = execute_tool(
        TOOL,
        {
            **S45_BASE,
            "execution_date": "2026-06-01",
            "issued_share_capital_bps": 10000,
            "beneficial_interest_bps": 10000,
        },
    )
    assert res_ok["holiday_coverage_complete"] is True
    assert res_ok["verification_tier"] == "tier3_lean4_proved"
    assert "stale_weight_warning" not in res_ok


def test_cap117_s45_reit_http_422_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    client = TestClient(app)
    bad_cases: list[tuple[dict[str, Any], tuple[str, ...]]] = [
        # Unknown key
        ({**S45_BASE, "unknown_field": 1}, ("Unknown input field",)),
        # Trailing newline in date (must reject \n even under Python regex)
        ({**S45_BASE, "execution_date": "2026-02-25\n"}, ("10-character", "YYYY-MM-DD")),
        # Invalid calendar day (accepts both Py 3.12 and Py 3.14 ValueError phrasing)
        ({**S45_BASE, "execution_date": "2026-02-30"}, ("day is out of range", "range 1..")),
        # Omitted issued_share_capital_bps when has_issued_share_capital=True
        ({k: v for k, v in S45_BASE.items() if k != "issued_share_capital_bps"}, ("issued_share_capital_bps",)),
        # Omitted both beneficial_interest_bps and voting_rights_bps in Bill 3 mode
        (
            {k: v for k, v in S45_BASE.items() if k not in ("beneficial_interest_bps", "voting_rights_bps")},
            ("beneficial_interest_bps",),
        ),
        # Contradictory share capital bps when has_issued_share_capital=False
        ({**S45_BASE, "has_issued_share_capital": False, "issued_share_capital_bps": 1000}, ("cannot be positive",)),
        # Chronological error: cessation before execution
        ({**S45_BASE, "cessation_date": "2026-02-24"}, ("on or after 'execution_date'",)),
        # Notification without cessation
        ({**S45_BASE, "notification_date": "2026-03-01"}, ("requires 'cessation_date'",)),
        # Notification before cessation
        (
            {**S45_BASE, "cessation_date": "2026-04-01", "notification_date": "2026-03-31"},
            ("on or after 'cessation_date'",),
        ),
        # Cross-mode leakage: REIT field in s45 mode
        ({**S45_BASE, "asset_kind": "spv_shares"}, ("must be omitted/null",)),
        # Cross-mode leakage: s45 field in REIT mode
        ({**REIT_BASE, "no_third_party_arrangement": True}, ("must be omitted/null",)),
        # Missing required compliance boolean in s45 mode
        ({k: v for k, v in S45_BASE.items() if k != "no_third_party_arrangement"}, ("required",)),
        # Missing spv_non_residential_asset_bps for spv_shares
        ({k: v for k, v in REIT_BASE.items() if k != "spv_non_residential_asset_bps"}, ("required",)),
        # Unexpected spv_non_residential_asset_bps for direct_non_residential_property
        (
            {**REIT_BASE, "asset_kind": "direct_non_residential_property", "spv_non_residential_asset_bps": 10000},
            ("must be omitted/null",),
        ),
        # Listing before execution
        ({**REIT_BASE, "listing_date": "2026-11-05"}, ("on or after 'execution_date'",)),
    ]
    try:
        for payload, expected_any in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=payload)
            assert resp.status_code == 422, (payload, resp.status_code, resp.text)
            body = resp.text
            assert any(tok in body for tok in expected_any), (payload, body, expected_any)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap117_s45_reit_fresh_subprocess_import_order() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import hk_rules_mcp.rules.cap117_s45_reit_relief_2026 as m; "
                "from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES; "
                f"assert {TOOL!r} in KNOWN_TOOL_NAMES; "
                f"assert {TOOL!r} in m.HANDLERS"
            ),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
