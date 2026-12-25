"""Python-vs-Lean 4.36.0 differential parity for Cap. 486 PDPO compliance (#294)."""

from __future__ import annotations

import itertools
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.cap486_pdpo_compliance import (
    ACCESS_FEE_LEAN_THEOREMS,
    ACCESS_REQUEST_LEAN_THEOREMS,
    DIRECT_MARKETING_LEAN_THEOREMS,
    DOXXING_LEAN_THEOREMS,
    NOTICE_LEAN_THEOREMS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_pdpo_compliance_eval"
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap486_pdpo_compliance.json"

PYTHON_ONLY_KEYS = {
    "fact_provenance",
    "lean_theorem_kinds",
    "holiday_coverage_years",
    "holiday_coverage_complete",
    "stale_weight_warning",
    "time_note",
    "severe_weather_note",
    "breach_note",
    "scope_note",
    "next_step",
    "basis",
    "timing_note",
    "penalty_note",
    "agent_note",
    "tier_note",
    "defence_note",
    "who_can_appeal",
    "daily_fine_runs",
    "appeal_note",
    "late_appeal_note",
}


def _default_lean_bin() -> Path:
    name = "hk-rules.exe" if os.name == "nt" else "hk-rules"
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
    if not candidate.is_file() and name.endswith(".exe"):
        alt = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
        if alt.is_file():
            return alt
    return candidate


@pytest.fixture(scope="module")
def lean_bin() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    binary = Path(override) if override else _default_lean_bin()
    if not binary.is_file():
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            raise FileNotFoundError(
                f"Lean binary required by HK_RULES_REQUIRE_LEAN=1 but missing at {binary}"
            )
        pytest.skip("Lean binary not built (--fast mode)")
    return binary


def _b(v: bool) -> str:
    return "1" if v else "0"


def _opt_b(payload: dict[str, Any], key: str) -> str:
    return _b(payload[key]) if key in payload else "-"


def _opt_s(payload: dict[str, Any], key: str) -> str:
    return str(payload[key]) if key in payload else "-"


def _weather_csv(payload: dict[str, Any]) -> str:
    if "severe_weather_dates" not in payload:
        return "-"
    days = payload["severe_weather_dates"]
    return "empty" if not days else ",".join(days)


def _holidays_csv() -> str:
    keys = sorted(load_holidays().keys())
    return ",".join(keys) if keys else "-"


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    hol = _holidays_csv()
    if mode == "access_request":
        return [
            "cap486-pdpo",
            "access_request",
            payload["received_date"],
            _opt_s(payload, "response"),
            _opt_s(payload, "response_date"),
            _opt_s(payload, "refusal_ground"),
            _weather_csv(payload),
            hol,
        ]
    if mode == "access_fee":
        return [
            "cap486-pdpo",
            "access_fee",
            payload["fee_for"],
            str(payload["fee_cents"]),
            _opt_s(payload, "cost_cents"),
            _opt_s(payload, "lowest_fee_in_other_form_cents"),
        ]
    if mode == "direct_marketing":
        return [
            "cap486-pdpo",
            "direct_marketing",
            payload["activity"],
            _opt_b(payload, "for_gain"),
            _opt_s(payload, "exemption"),
            _opt_b(payload, "informed"),
            _opt_s(payload, "consent"),
            _opt_b(payload, "within_consent"),
            _opt_s(payload, "consent_date"),
            _opt_s(payload, "confirmation_sent_date"),
            _opt_s(payload, "use_date"),
            _opt_b(payload, "told_of_right_to_stop"),
            payload["stop_request"],
            _weather_csv(payload),
            hol,
        ]
    if mode == "doxxing":
        return [
            "cap486-pdpo",
            "doxxing",
            payload["disclosure_date"],
            _b(payload["relevant_consent"]),
            payload["state_of_mind"],
            _b(payload["harm_caused"]),
            _opt_b(payload, "taken_from_data_user_for_gain_or_loss"),
        ]
    return [
        "cap486-pdpo",
        "notice",
        payload["notice_kind"],
        payload["served_date"],
        _opt_b(payload, "urgent"),
        _opt_s(payload, "appeal_date"),
        _opt_s(payload, "offence_days"),
        _weather_csv(payload),
        hol,
    ]


def _normalize_py_receipt(res: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in res.items() if k not in PYTHON_ONLY_KEYS}
    if isinstance(out.get("refusal"), dict):
        out["refusal"] = {k: v for k, v in out["refusal"].items() if k != "condition"}
    if isinstance(out.get("breaches"), list):
        out["breaches"] = [{k: v for k, v in b.items() if k != "reason"} for b in out["breaches"]]
    return out


def _assert_parity(lean_bin: Path, payload: dict[str, Any]) -> None:
    py_res = execute_tool(TOOL, payload)
    proc = subprocess.run(
        [str(lean_bin), *_payload_to_cli_args(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Lean CLI failed for {payload}: {proc.stdout} {proc.stderr}"
    lean_res = json.loads(proc.stdout)
    assert lean_res == _normalize_py_receipt(py_res), (payload, lean_res, py_res)


def test_all_exported_theorems_are_general_property() -> None:
    all_theorems = (
        ACCESS_REQUEST_LEAN_THEOREMS
        + ACCESS_FEE_LEAN_THEOREMS
        + DIRECT_MARKETING_LEAN_THEOREMS
        + DOXXING_LEAN_THEOREMS
        + NOTICE_LEAN_THEOREMS
    )
    assert len(all_theorems) == 14
    for fqn in all_theorems:
        assert LEAN_THEOREM_KINDS.get(fqn) == GENERAL_PROPERTY, f"{fqn} not general_property"


def test_vectors_parity(lean_bin: Path) -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in doc["vectors"]:
        _assert_parity(lean_bin, vec["input"])


def test_access_request_boundaries_parity(lean_bin: Path) -> None:
    cases = [
        {"mode": "access_request", "received_date": "2026-06-01", "response": "complied", "response_date": "2026-07-10"},
        {"mode": "access_request", "received_date": "2026-06-01", "response": "complied", "response_date": "2026-07-11"},
        {"mode": "access_request", "received_date": "2026-06-01", "response": "complied", "response_date": "2026-07-12"},
        {"mode": "access_request", "received_date": "2026-05-12", "response": "told_unable", "response_date": "2026-06-22"},
        {"mode": "access_request", "received_date": "2026-06-01", "severe_weather_dates": ["2026-07-11"]},
        {"mode": "access_request", "received_date": "2026-06-01", "severe_weather_dates": []},
        {"mode": "access_request", "received_date": "2026-02-22", "response": "complied", "response_date": "2026-04-08"},
        {"mode": "access_request", "received_date": "2026-02-22", "response": "complied", "response_date": "2026-04-09"},
    ]
    for ground in (
        "identity_not_shown",
        "names_another_person",
        "prohibited_by_law",
        "not_written_in_chinese_or_english",
        "cannot_locate_data",
        "repeated_request",
        "controlled_by_another_data_user",
        "not_on_specified_form",
        "entitled_by_law",
        "exemption",
        "fee_unpaid",
    ):
        cases.append({
            "mode": "access_request",
            "received_date": "2026-06-01",
            "response": "refused",
            "response_date": "2026-07-11",
            "refusal_ground": ground,
        })
    for case in cases:
        _assert_parity(lean_bin, case)


def test_access_fee_boundaries_parity(lean_bin: Path) -> None:
    for fee in (0, 9_999, 10_000, 10_001):
        _assert_parity(lean_bin, {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": fee, "cost_cents": 10_000})
        _assert_parity(lean_bin, {"mode": "access_fee", "fee_for": "further_copy", "fee_cents": fee, "cost_cents": 10_000})
        _assert_parity(lean_bin, {
            "mode": "access_fee", "fee_for": "access_copy", "fee_cents": fee, "cost_cents": 20_000,
            "lowest_fee_in_other_form_cents": 10_000,
        })
    for kind in ("refusal", "correction_request"):
        for fee in (0, 1, 500):
            _assert_parity(lean_bin, {"mode": "access_fee", "fee_for": kind, "fee_cents": fee})


def test_direct_marketing_and_exemptions_parity(lean_bin: Path) -> None:
    cases: list[dict[str, Any]] = [
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "written",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": False, "consent": "none",
            "told_of_right_to_stop": False, "stop_request": "data_subject",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "written",
            "within_consent": False, "told_of_right_to_stop": True, "stop_request": "supplier",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-20", "use_date": "2026-06-20",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-21", "use_date": "2026-06-21",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2026-06-05", "use_date": "2026-06-05",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-20", "use_date": "2026-06-20",
            "severe_weather_dates": ["2026-06-20"],
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-20", "use_date": "2026-06-20",
            "severe_weather_dates": [],
        },
        {
            "mode": "direct_marketing", "activity": "provide_to_others", "for_gain": False, "informed": False,
            "consent": "written", "within_consent": True, "stop_request": "data_subject",
        },
        {
            "mode": "direct_marketing", "activity": "provide_to_others", "for_gain": True, "informed": True,
            "consent": "oral", "within_consent": False, "stop_request": "data_subject",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "exemption": "social_or_health_services",
            "told_of_right_to_stop": False, "stop_request": "supplier",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "exemption": "used_before_april_2013",
            "told_of_right_to_stop": False, "stop_request": "data_subject",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "exemption": "supplier_confirmed_consent",
            "told_of_right_to_stop": True, "stop_request": "none",
        },
        {
            "mode": "direct_marketing", "activity": "provide_to_others", "for_gain": True,
            "exemption": "own_agent", "stop_request": "data_subject",
        },
        {
            "mode": "direct_marketing", "activity": "provide_to_others", "for_gain": False,
            "exemption": "social_or_health_services", "stop_request": "none",
        },
    ]
    for case in cases:
        _assert_parity(lean_bin, case)


def test_doxxing_cartesian_parity(lean_bin: Path) -> None:
    for consent, mind, harm, gain in itertools.product(
        (True, False), ("intent", "reckless", "neither"), (True, False), (None, True, False)
    ):
        payload: dict[str, Any] = {
            "mode": "doxxing",
            "disclosure_date": "2021-10-08",
            "relevant_consent": consent,
            "state_of_mind": mind,
            "harm_caused": harm,
        }
        if gain is not None:
            payload["taken_from_data_user_for_gain_or_loss"] = gain
        _assert_parity(lean_bin, payload)


def test_notice_boundaries_parity(lean_bin: Path) -> None:
    for appeal in (None, "2026-06-14", "2026-06-15", "2026-06-16"):
        for days in (None, 0, 1, 30):
            base_cease: dict[str, Any] = {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01"}
            base_enf_soft: dict[str, Any] = {
                "mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2026-06-01", "urgent": False,
            }
            base_enf_urg: dict[str, Any] = {
                "mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2026-06-01", "urgent": True,
            }
            for base in (base_cease, base_enf_soft, base_enf_urg):
                if appeal is not None:
                    base["appeal_date"] = appeal
                if days is not None:
                    base["offence_days"] = days
                _assert_parity(lean_bin, base)
    # Christmas holiday cluster rollover: 2026-12-11 + 14d = 2026-12-25 -> 2026-12-28.
    _assert_parity(lean_bin, {
        "mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2026-12-11",
        "urgent": False, "appeal_date": "2026-12-28",
    })
    # Severe weather extensions and explicit empty list ("empty" on CLI).
    for weather, appeal in (
        (["2026-06-15"], "2026-06-16"),
        (["2026-06-15", "2026-06-16"], "2026-06-17"),
        ([], "2026-06-15"),
    ):
        _assert_parity(lean_bin, {
            "mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01",
            "appeal_date": appeal, "severe_weather_dates": weather,
        })
        _assert_parity(lean_bin, {
            "mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2026-06-01",
            "urgent": False, "appeal_date": appeal, "severe_weather_dates": weather,
        })


@pytest.mark.parametrize(
    "payload",
    [
        {"mode": "access_request", "received_date": "2027-11-22"},
        {"mode": "access_request", "received_date": "2024-11-21"},
        {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2028-01-03"},
        {"mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2024-06-01", "urgent": False},
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2024-06-05", "confirmation_sent_date": "2024-06-19", "use_date": "2024-06-19",
        },
        {
            "mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
            "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none",
            "consent_date": "2028-06-05", "confirmation_sent_date": "2028-06-19", "use_date": "2028-06-19",
        },
    ],
)
def test_holiday_coverage_step_down_honesty(payload: dict[str, Any]) -> None:
    res = execute_tool(TOOL, payload)
    assert res["holiday_coverage_complete"] is False
    assert res["verification_tier"] == "tier1_official_vectors"
    assert res["lean_theorems"] == []
    assert not res.get("lean_theorem_kinds")
    assert "stale_weight_warning" in res


@pytest.mark.parametrize(
    ("cli_args", "py_payload"),
    [
        (["cap486-pdpo", "bad_mode"], None),
        (["cap486-pdpo", "access_request", "2021-10-07", "-", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2021-10-07"}),
        (["cap486-pdpo", "access_request", "2100-01-01", "-", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2100-01-01"}),
        (["cap486-pdpo", "access_request", "2026-6-1", "-", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2026-6-1"}),
        (["cap486-pdpo", "access_request", "2026-02-30", "-", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2026-02-30"}),
        (["cap486-pdpo", "access_request", "2026-06-01", "complied", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2026-06-01", "response": "complied"}),
        (["cap486-pdpo", "access_request", "2026-06-01", "refused", "2026-06-10", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2026-06-01", "response": "refused", "response_date": "2026-06-10"}),
        (["cap486-pdpo", "access_request", "2026-06-01", "complied", "2026-06-10", "exemption", "-", "-"],
         {"mode": "access_request", "received_date": "2026-06-01", "response": "complied",
          "response_date": "2026-06-10", "refusal_ground": "exemption"}),
        (["cap486-pdpo", "access_request", "2026-06-01", "complied", "2026-05-31", "-", "-", "-"],
         {"mode": "access_request", "received_date": "2026-06-01", "response": "complied", "response_date": "2026-05-31"}),
        (["cap486-pdpo", "access_request", " 2026-06-01", "-", "-", "-", "-", "-"],
         {"mode": "access_request", "received_date": " 2026-06-01"}),
        (["cap486-pdpo", "access_request", "2026-06-01", "-", "-", "-", ",".join(["2026-06-20"] * 31), "-"],
         {"mode": "access_request", "received_date": "2026-06-01", "severe_weather_dates": ["2026-06-20"] * 31}),
        (["cap486-pdpo", "access_fee", "access_copy", "100", "-", "-"],
         {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": 100}),
        (["cap486-pdpo", "access_fee", "correction_request", "100", "0", "-"],
         {"mode": "access_fee", "fee_for": "correction_request", "fee_cents": 100, "cost_cents": 0}),
        (["cap486-pdpo", "access_fee", "further_copy", "100", "100", "50"],
         {"mode": "access_fee", "fee_for": "further_copy", "fee_cents": 100, "cost_cents": 100,
          "lowest_fee_in_other_form_cents": 50}),
        (["cap486-pdpo", "access_fee", "access_copy", "-1", "0", "-"],
         {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": -1, "cost_cents": 0}),
        (["cap486-pdpo", "access_fee", "access_copy", "abc", "0", "-"],
         {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": "abc", "cost_cents": 0}),
        (["cap486-pdpo", "access_fee", "access_copy", "100000000001", "0", "-"],
         {"mode": "access_fee", "fee_for": "access_copy", "fee_cents": 100000000001, "cost_cents": 0}),
        (["cap486-pdpo", "direct_marketing", "own_use", "1", "-", "1", "written", "1", "-", "-", "-", "1", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "for_gain": True, "informed": True, "consent": "written",
          "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "provide_to_others", "1", "social_or_health_services", "-", "-", "-", "-", "-", "-", "-", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "provide_to_others", "for_gain": True,
          "exemption": "social_or_health_services", "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "provide_to_others", "0", "-", "1", "written", "1", "-", "-", "-", "-", "supplier", "-", "-"],
         {"mode": "direct_marketing", "activity": "provide_to_others", "for_gain": False, "informed": True,
          "consent": "written", "within_consent": True, "stop_request": "supplier"}),
        (["cap486-pdpo", "direct_marketing", "own_use", "-", "-", "1", "oral", "1", "-", "-", "2026-06-20", "1", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
          "within_consent": True, "use_date": "2026-06-20", "told_of_right_to_stop": True, "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "own_use", "-", "-", "1", "oral", "1", "2026-06-05", "-", "-", "1", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
          "within_consent": True, "consent_date": "2026-06-05", "told_of_right_to_stop": True, "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "own_use", "-", "-", "1", "oral", "1", "2026-06-05", "2026-06-05", "2026-06-04", "1", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
          "within_consent": True, "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-05",
          "use_date": "2026-06-04", "told_of_right_to_stop": True, "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "own_use", "-", "-", "1", "oral", "1", "2026-06-05", "2026-06-04", "2026-06-05", "1", "none", "-", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "oral",
          "within_consent": True, "consent_date": "2026-06-05", "confirmation_sent_date": "2026-06-04",
          "use_date": "2026-06-05", "told_of_right_to_stop": True, "stop_request": "none"}),
        (["cap486-pdpo", "direct_marketing", "own_use", "-", "-", "1", "written", "1", "-", "-", "-", "1", "none", "empty", "-"],
         {"mode": "direct_marketing", "activity": "own_use", "informed": True, "consent": "written",
          "within_consent": True, "told_of_right_to_stop": True, "stop_request": "none", "severe_weather_dates": []}),
        (["cap486-pdpo", "doxxing", "2021-10-07", "0", "intent", "0", "-"],
         {"mode": "doxxing", "disclosure_date": "2021-10-07", "relevant_consent": False,
          "state_of_mind": "intent", "harm_caused": False}),
        (["cap486-pdpo", "doxxing", "2026-03-01", "0", "bad_mind", "0", "-"],
         {"mode": "doxxing", "disclosure_date": "2026-03-01", "relevant_consent": False,
          "state_of_mind": "bad_mind", "harm_caused": False}),
        (["cap486-pdpo", "notice", "cessation_notice", "2026-06-01", "0", "-", "-", "-", "-"],
         {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01", "urgent": False}),
        (["cap486-pdpo", "notice", "enforcement_notice", "2026-06-01", "-", "-", "-", "-", "-"],
         {"mode": "notice", "notice_kind": "enforcement_notice", "served_date": "2026-06-01"}),
        (["cap486-pdpo", "notice", "cessation_notice", "2026-06-01", "-", "2026-05-31", "-", "-", "-"],
         {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01", "appeal_date": "2026-05-31"}),
        (["cap486-pdpo", "notice", "cessation_notice", "2026-06-01", "-", "-", "36501", "-", "-"],
         {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01", "offence_days": 36501}),
        (["cap486-pdpo", "notice", "cessation_notice", "2026-06-01", "-", "-", "-", ",".join(["2026-06-15"] * 31), "-"],
         {"mode": "notice", "notice_kind": "cessation_notice", "served_date": "2026-06-01",
          "severe_weather_dates": ["2026-06-15"] * 31}),
    ],
)
def test_invalid_cli_inputs_rejected(lean_bin: Path, cli_args: list[str], py_payload: dict[str, Any] | None) -> None:
    proc = subprocess.run([str(lean_bin), *cli_args], capture_output=True, text=True, check=False)
    assert proc.returncode == 1
    err_doc = json.loads(proc.stdout)
    assert err_doc["ok"] is False
    if py_payload is not None:
        with pytest.raises(ValueError):
            execute_tool(TOOL, py_payload)
