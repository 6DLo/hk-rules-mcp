"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap124-lands-resumption`."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool, load_holiday_coverage_years, load_holidays

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap124_lands_resumption_compensation_clocks.json"
TOOL_NAME = "hk_cap124_lands_resumption_eval"
HOLIDAYS_CSV = ",".join(sorted(load_holidays().keys()))
COVERAGE_YEARS_CSV = ",".join(str(y) for y in sorted(load_holiday_coverage_years()))
PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
}


def _is_runnable_binary(p: Path) -> bool:
    if not p.is_file():
        return False
    try:
        with p.open("rb") as fh:
            magic = fh.read(4)
    except OSError:
        return False
    if sys.platform == "win32":
        return magic != b"\x7fELF"
    return not magic.startswith(b"MZ") and os.access(p, os.X_OK)


def _find_lean_binary() -> Path | None:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if not _is_runnable_binary(p):
            raise FileNotFoundError(f"HK_RULES_BIN={override!r} is missing or not runnable on {sys.platform}")
        return p
    names = ("hk-rules.exe", "hk-rules") if sys.platform == "win32" else ("hk-rules",)
    for name in names:
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if _is_runnable_binary(candidate):
            return candidate
    return None


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def _opt_bool(payload: dict[str, Any], key: str) -> str:
    if key not in payload:
        return ""
    return "true" if payload[key] else "false"


def _opt_str(payload: dict[str, Any], key: str) -> str:
    if key not in payload or payload[key] is None:
        return ""
    return str(payload[key])


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = str(payload["mode"])
    weather_csv = ",".join(payload.get("severe_weather_dates", []))
    if mode == "proposal_objection_clock":
        return [
            "cap124-lands-resumption",
            mode,
            _opt_str(payload, "notice_kind"),
            _opt_str(payload, "notice_publication_date"),
            _opt_str(payload, "initial_proposal_notice_date"),
            _opt_bool(payload, "legacy_s23_specified_project"),
            _opt_str(payload, "objector_standing"),
            _opt_bool(payload, "identifies_standing_and_effect"),
            _opt_str(payload, "objection_ground_kind"),
            _opt_bool(payload, "objection_withdrawn"),
            _opt_str(payload, "objection_delivery_date"),
            _opt_str(payload, "authority_reply_date"),
            _opt_bool(payload, "reply_is_mere_unwithdrawn_notice"),
            _opt_str(payload, "objector_response_date"),
            _opt_bool(payload, "has_valid_unwithdrawn_objections"),
            _opt_bool(payload, "s5b_affects_s4_notified_or_s5_reverted_land"),
            _opt_bool(payload, "parallel_cap131_pending_approval"),
            _opt_str(payload, "secretary_extensions_granted"),
            _opt_str(payload, "ce_in_council_submission_date"),
            HOLIDAYS_CSV,
            weather_csv,
            COVERAGE_YEARS_CSV,
        ]
    if mode == "reversion_and_claim_clocks":
        return [
            "cap124-lands-resumption",
            mode,
            _opt_str(payload, "notice_affixed_date"),
            _opt_str(payload, "authorized_notice_months"),
            _opt_str(payload, "land_interest_kind"),
            _opt_bool(payload, "purchased_by_agreement_s4a"),
            _opt_str(payload, "s6_action_kind"),
            _opt_str(payload, "s6_action_date"),
            _opt_bool(payload, "s6_offer_accepted"),
            _opt_str(payload, "s6_response_or_acceptance_date"),
            _opt_str(payload, "s6_notice_stipulated_days"),
            _opt_str(payload, "s6_claim_submitted_date"),
            _opt_bool(payload, "s6_agreement_reached"),
            _opt_str(payload, "s8_claim_submitted_date"),
            _opt_str(payload, "ce_extended_s8_deadline_date"),
            _opt_str(payload, "s18a_application_date"),
            _opt_str(payload, "ce_extended_s18a_deadline_date"),
            _opt_str(payload, "s17_2_collection_notice_expiry_date"),
            _opt_str(payload, "determination_date"),
            HOLIDAYS_CSV,
            weather_csv,
            COVERAGE_YEARS_CSV,
        ]
    if mode == "valuation_and_exclusions":
        return [
            "cap124-lands-resumption",
            mode,
            _opt_str(payload, "resumption_order_date"),
            _opt_str(payload, "open_market_value_cents"),
            _opt_str(payload, "cap131_zoning_blight_addback_cents"),
            _opt_str(payload, "easement_value_cents"),
            _opt_str(payload, "severance_loss_cents"),
            _opt_str(payload, "business_removal_loss_cents"),
            _opt_str(payload, "moving_and_acquisition_expenses_cents"),
            _opt_str(payload, "professional_costs_cents"),
            _opt_str(payload, "compulsory_allowance_claimed_cents"),
            _opt_str(payload, "illegal_lease_use_uplift_cents"),
            _opt_str(payload, "illegal_rental_enhancement_cents"),
            _opt_str(payload, "discretionary_expectancy_claimed_cents"),
            _opt_bool(payload, "expectancy_enforceable_as_of_right"),
            _opt_str(payload, "post_s4_notice_improvement_cents"),
            _opt_bool(payload, "improvement_necessary_for_repair"),
            _opt_str(payload, "nuisance_or_repair_abatement_cost_cents"),
            _opt_bool(payload, "unfit_for_habitation"),
            _opt_str(payload, "site_and_materials_value_cents"),
        ]
    return [
        "cap124-lands-resumption",
        mode,
        _opt_str(payload, "resumption_order_date"),
        _opt_str(payload, "reversion_date"),
        _opt_str(payload, "accrual_end_date"),
        _opt_str(payload, "compensation_principal_cents"),
        _opt_str(payload, "professional_costs_cents"),
        _opt_str(payload, "hkab_1m_hibor_bps"),
        _opt_str(payload, "segment2_hkab_1m_hibor_bps"),
        _opt_bool(payload, "is_non_publication_day_carryforward"),
        _opt_str(payload, "legacy_note_issuing_24h_call_floor_bps"),
        _opt_str(payload, "legacy_awarded_rate_bps"),
        _opt_str(payload, "provisional_payment_date"),
        _opt_str(payload, "provisional_payment_cents"),
    ]


def _run_lean(binary: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _assert_parity(binary: Path, payload: dict[str, Any], label: str) -> None:
    py_res = dict(execute_tool(TOOL_NAME, payload))
    for k in PYTHON_ONLY_KEYS:
        py_res.pop(k, None)
    proc = _run_lean(binary, _to_cli_args(payload))
    assert proc.returncode == 0, f"{label} lean failed: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == py_res, f"{label} mismatch:\nLEAN={lean_res}\nPY={py_res}"


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            _assert_parity(binary, vec["input"], vec["id"])
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_and_leap_year_sweep() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Mode 1 cutoffs, rollovers, extensions, Part 4 s. 5F/5G
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": "2023-08-31"},
        {"mode": "proposal_objection_clock", "notice_kind": "proposal_s2a", "notice_publication_date": "2023-09-01"},
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-10-26",
            "objection_delivery_date": "2025-12-27",
            "severe_weather_dates": ["2025-12-27"],
            "secretary_extensions_granted": 2,
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "amendment_s2c",
            "initial_proposal_notice_date": "2025-05-03",
            "notice_publication_date": "2025-05-15",
            "parallel_cap131_pending_approval": True,
        },
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "boundary_adjustment_s5b",
            "notice_publication_date": "2025-05-03",
            "has_valid_unwithdrawn_objections": True,
            "secretary_extensions_granted": 3,
        },
        # Invalid/withdrawn objection suppresses 14d reply-response window in both Python & Lean
        {
            "mode": "proposal_objection_clock",
            "notice_kind": "proposal_s2a",
            "notice_publication_date": "2025-05-03",
            "objection_delivery_date": "2025-06-01",
            "objection_withdrawn": True,
            "authority_reply_date": "2025-06-15",
            "objector_response_date": "2025-06-20",
        },
        # Mode 2 leap-year month clamping (2024-01-31 + 1m = 2024-02-29), FSI vs Gov, s. 6(1)(b), s. 17(5), s. 18 & s. 18A CE ext
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2024-01-31",
            "authorized_notice_months": 1,
            "land_interest_kind": "undivided_share",
            "s6_action_kind": "claim_notice_s6_1_b",
            "s6_action_date": "2024-03-10",
            "s6_notice_stipulated_days": 21,
            "s6_claim_submitted_date": "2024-04-02",
            "s6_agreement_reached": True,
        },
        {
            "mode": "reversion_and_claim_clocks",
            "notice_affixed_date": "2025-04-01",
            "authorized_notice_months": 3,
            "s6_action_kind": "none_notified_s8_route",
            "ce_extended_s8_deadline_date": "2026-09-30",
            "s8_claim_submitted_date": "2026-09-30",
            "ce_extended_s18a_deadline_date": "2026-10-04",
            "s18a_application_date": "2026-10-05",
            "s17_2_collection_notice_expiry_date": "2025-09-01",
            "determination_date": "2027-09-01",
        },
        # Mode 3 valuation edge cases
        {
            "mode": "valuation_and_exclusions",
            "resumption_order_date": "1984-01-13",
            "open_market_value_cents": 10_000_000,
            "nuisance_or_repair_abatement_cost_cents": 50_000_000,
            "moving_and_acquisition_expenses_cents": 500_000,
            "professional_costs_cents": 750_000,
        },
        # Mode 4 leap-year span, exact equality Q == P, zero days, 1-day carryforward, 1983/1984 straddle
        {
            "mode": "statutory_interest",
            "reversion_date": "2024-01-01",
            "accrual_end_date": "2025-01-01",
            "compensation_principal_cents": 500_000_000,
            "professional_costs_cents": 10_000_000,
            "hkab_1m_hibor_bps": 450,
            "provisional_payment_date": "2024-07-01",
            "provisional_payment_cents": 500_000_000,
        },
        {
            "mode": "statutory_interest",
            "reversion_date": "2025-05-01",
            "accrual_end_date": "2025-05-01",
            "compensation_principal_cents": 0,
            "hkab_1m_hibor_bps": 375,
        },
        {
            "mode": "statutory_interest",
            "resumption_order_date": "1984-01-12",
            "reversion_date": "1984-04-12",
            "accrual_end_date": "1985-04-12",
            "compensation_principal_cents": 100_000_000,
            "professional_costs_cents": 5_000_000,
            "legacy_note_issuing_24h_call_floor_bps": 200,
        },
        {
            "mode": "statutory_interest",
            "resumption_order_date": "1984-01-13",
            "reversion_date": "1984-04-13",
            "accrual_end_date": "1985-04-13",
            "compensation_principal_cents": 100_000_000,
            "professional_costs_cents": 5_000_000,
            "legacy_note_issuing_24h_call_floor_bps": 200,
        },
    ]

    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            _assert_parity(binary, payload, f"sweep_{idx}")
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_malformed_inputs() -> None:
    binary = _require_binary()
    bad_args: list[list[str]] = [
        ["cap124-lands-resumption"],
        ["cap124-lands-resumption", "bad_mode"],
        ["cap124-lands-resumption", "proposal_objection_clock", "too_few"],
        [
            "cap124-lands-resumption",
            "proposal_objection_clock",
            "proposal_s2a",
            " 2025-05-01",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            HOLIDAYS_CSV,
            "",
            COVERAGE_YEARS_CSV,
        ],
        # Contradictory s. 5C valid objection + has_valid_unwithdrawn_objections=false
        [
            "cap124-lands-resumption",
            "proposal_objection_clock",
            "boundary_adjustment_s5b",
            "2025-05-01",
            "",
            "",
            "owner",
            "true",
            "non_compensation_merits",
            "false",
            "2025-06-01",
            "",
            "",
            "",
            "false",
            "false",
            "false",
            "0",
            "",
            HOLIDAYS_CSV,
            "",
            COVERAGE_YEARS_CSV,
        ],
        [
            "cap124-lands-resumption",
            "reversion_and_claim_clocks",
            "2025-04-01",
            "0",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            HOLIDAYS_CSV,
            "",
            COVERAGE_YEARS_CSV,
        ],
        [
            "cap124-lands-resumption",
            "valuation_and_exclusions",
            "2025-05-01",
            "1000",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
            "true",
            "",
        ],
        [
            "cap124-lands-resumption",
            "statutory_interest",
            "",
            "2025-01-01",
            "2024-12-31",
            "1000",
            "",
            "400",
            "",
            "",
            "",
            "",
            "",
            "",
        ],
        # 1983-order / 1984-reversion straddle rejects s. 16A provisional payment in Lean CLI
        [
            "cap124-lands-resumption",
            "statutory_interest",
            "1983-12-15",
            "1984-03-15",
            "1985-03-15",
            "1000",
            "",
            "",
            "",
            "",
            "50",
            "",
            "1984-09-01",
            "500",
        ],
        # Carryforward > 4 days rejected in Lean CLI
        [
            "cap124-lands-resumption",
            "statutory_interest",
            "",
            "2025-01-01",
            "2025-01-06",
            "1000",
            "",
            "400",
            "",
            "true",
            "",
            "",
            "",
            "",
        ],
    ]
    for args in bad_args:
        proc = _run_lean(binary, args)
        assert proc.returncode == 1, f"Expected exit 1 for {args}, got {proc.returncode}: {proc.stdout}"
        err = json.loads(proc.stdout)
        assert err.get("ok") is False
        assert isinstance(err.get("error"), str) and err["error"]


def test_explicit_missing_hk_rules_bin_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist-hk-rules"
    monkeypatch.setenv("HK_RULES_BIN", str(missing))
    with pytest.raises(FileNotFoundError, match="HK_RULES_BIN"):
        _find_lean_binary()
