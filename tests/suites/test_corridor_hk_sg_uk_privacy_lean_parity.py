"""Differential parity tests between Python and Lean 4.36.0 for `hk_corridor_privacy_breach_eval`."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.lean_theorem_kinds import GENERAL_PROPERTY, LEAN_THEOREM_KINDS
from hk_rules_mcp.mcp_server import execute_tool, load_holidays
from hk_rules_mcp.rules.corridor_hk_sg_uk_privacy import LEAN_THEOREMS, TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "corridor_hk_sg_uk_privacy.json"

BIN = REPO_ROOT / ".lake" / "build" / "bin" / ("hk-rules.exe" if os.name == "nt" else "hk-rules")
if not BIN.is_file() and os.name == "nt":
    ALT_BIN = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if ALT_BIN.is_file():
        BIN = ALT_BIN

REQUIRE_LEAN = os.environ.get("HK_RULES_REQUIRE_LEAN") == "1"

TOP_COMPARE_KEYS = (
    "ok",
    "rule_id",
    "verification_tier",
    "lean_theorems",
    "assessment_date",
    "regime_applied",
    "breach_occurred",
    "hk_breach_notification_mandatory",
    "hk_breach_notification_regime",
    "sg_notifiable_by_scale",
    "sg_notifiable_by_harm",
    "sg_breach_notify_pdpc_required",
    "sg_notify_individuals_required",
    "sg_assessment_max_deadline_date",
    "sg_pdpc_notify_deadline_date",
    "sg_notify_deadline_uses_max_assessment_window",
    "sg_assessment_exceeded_30d_guidance",
    "uk_breach_notify_ico_required",
    "uk_notify_individuals_required",
    "uk_ico_notify_deadline_hours",
    "uk_ico_notify_deadline_date",
    "binding_regulator_notify_required",
    "binding_regulator_notify_deadline_date",
    "binding_regulator_notify_jurisdictions",
    "sg_penalty_regime",
    "sg_max_penalty_cents",
    "uk_penalty_regime",
    "uk_max_penalty_pence",
    "dar_reconciliation_applicable",
    "hk_dar_days",
    "hk_dar_last_date",
    "sg_dar_days",
    "sg_dar_deadline_date",
    "uk_dsar_months",
    "uk_dsar_deadline_date",
    "binding_dar_deadline_date",
    "binding_dar_jurisdictions",
)


def _require_bin() -> Path:
    if BIN.is_file():
        return BIN
    if REQUIRE_LEAN:
        pytest.fail(f"HK_RULES_REQUIRE_LEAN=1 but Lean binary not found at {BIN}")
    pytest.skip(f"Lean binary not built at {BIN}")


def _b(v: bool) -> str:
    return "true" if v else "false"


def _pdpo_b(v: bool) -> str:
    return "1" if v else "0"


def _pdpo_opt_b(payload: dict[str, Any], key: str) -> str:
    return _pdpo_b(payload[key]) if key in payload else "-"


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


def _hk_cli_args(payload: dict[str, Any]) -> list[str]:
    mode = payload["mode"]
    hol = _holidays_csv()
    if mode == "access_request":
        return [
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
            "access_fee",
            payload["fee_for"],
            str(payload["fee_cents"]),
            _opt_s(payload, "cost_cents"),
            _opt_s(payload, "lowest_fee_in_other_form_cents"),
        ]
    if mode == "direct_marketing":
        return [
            "direct_marketing",
            payload["activity"],
            _pdpo_opt_b(payload, "for_gain"),
            _opt_s(payload, "exemption"),
            _pdpo_opt_b(payload, "informed"),
            _opt_s(payload, "consent"),
            _pdpo_opt_b(payload, "within_consent"),
            _opt_s(payload, "consent_date"),
            _opt_s(payload, "confirmation_sent_date"),
            _opt_s(payload, "use_date"),
            _pdpo_opt_b(payload, "told_of_right_to_stop"),
            payload["stop_request"],
            _weather_csv(payload),
            hol,
        ]
    if mode == "doxxing":
        return [
            "doxxing",
            payload["disclosure_date"],
            _pdpo_b(payload["relevant_consent"]),
            payload["state_of_mind"],
            _pdpo_b(payload["harm_caused"]),
            _pdpo_opt_b(payload, "taken_from_data_user_for_gain_or_loss"),
        ]
    return [
        "notice",
        payload["notice_kind"],
        payload["served_date"],
        _pdpo_opt_b(payload, "urgent"),
        _opt_s(payload, "appeal_date"),
        _opt_s(payload, "offence_days"),
        _weather_csv(payload),
        hol,
    ]


def _payload_to_cli_args(payload: dict[str, Any]) -> list[str]:
    breach = payload.get("breach", {})
    sg = payload.get("sg", {})
    uk = payload.get("uk", {})
    return [
        "corridor-privacy",
        payload["assessment_date"],
        _b(breach.get("occurred", False)),
        breach.get("awareness_date", "-"),
        breach.get("assessment_complete_date", "-"),
        str(breach.get("affected_individuals_count", 0)),
        _b(breach.get("sg_significant_harm_likely", False)),
        _b(breach.get("uk_risk_to_rights_and_freedoms", False)),
        _b(breach.get("uk_high_risk_to_individuals", False)),
        _b(sg.get("applicable", True)),
        str(sg.get("annual_sg_turnover_cents", 0)),
        _b(uk.get("applicable", True)),
        str(uk.get("annual_global_turnover_pence", 0)),
        uk.get("penalty_tier", "higher"),
        _b(uk.get("dsar_complex_extension", False)),
        *_hk_cli_args(payload["hk"]),
    ]


def _run_lean(binary: Path, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    proc = subprocess.run(
        [str(binary), *_payload_to_cli_args(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, json.loads(proc.stdout)


def test_corridor_privacy_theorems_all_general_properties() -> None:
    assert len(LEAN_THEOREMS) == 11
    for name in LEAN_THEOREMS:
        assert LEAN_THEOREM_KINDS.get(name) == GENERAL_PROPERTY, f"{name} kind={LEAN_THEOREM_KINDS.get(name)!r}"


def test_corridor_privacy_lean_parity_worked_vectors() -> None:
    binary = _require_bin()
    suite = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for vec in suite["vectors"]:
        payload = vec["input"]
        py_res = execute_tool(TOOL, payload)
        rc, lean_res = _run_lean(binary, payload)
        assert rc == 0, f"{vec['id']}: Lean failed with {lean_res!r}"
        for key in TOP_COMPARE_KEYS:
            if key in ("verification_tier", "lean_theorems") and py_res["verification_tier"] != "tier3_lean4_proved":
                continue
            assert lean_res[key] == py_res[key], (
                f"{vec['id']}: {key!r} Lean={lean_res[key]!r} != Python={py_res[key]!r}"
            )
        py_hk = py_res["hk_domestic_receipt"]
        lean_hk = lean_res["hk_domestic_receipt"]
        for hk_key, lean_val in lean_hk.items():
            if hk_key in ("verification_tier", "lean_theorems") and py_hk["verification_tier"] != "tier3_lean4_proved":
                continue
            py_val = py_hk[hk_key]
            if hk_key == "breaches":
                py_val = [{k: v for k, v in item.items() if k != "reason"} for item in py_val]
            elif hk_key == "refusal" and isinstance(py_val, dict):
                py_val = {k: v for k, v in py_val.items() if k != "condition"}
            assert py_val == lean_val, (
                f"{vec['id']}: hk.{hk_key!r} Lean={lean_val!r} != Python={py_val!r}"
            )


def test_corridor_privacy_lean_parity_boundary_sweeps() -> None:
    binary = _require_bin()
    cases: list[dict[str, Any]] = [
        # SG scale sweep
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {
                "occurred": True,
                "awareness_date": "2026-06-10",
                "affected_individuals_count": n,
                "sg_significant_harm_likely": harm,
            },
            "sg": {"applicable": True, "annual_sg_turnover_cents": turn},
            "uk": {"applicable": True, "annual_global_turnover_pence": uk_turn, "penalty_tier": tier},
        }
        for n in (0, 499, 500, 501)
        for harm in (False, True)
        for turn in (1_000_000_000, 1_000_000_010)
        for uk_turn, tier in ((43_500_000_050, "standard"), (43_750_000_025, "higher"))
    ]
    # Add calendar-month edge cases (leap/non-leap Jan 31, May 31, Dec 31)
    for recv, ext in (
        ("2024-01-31", False),
        ("2024-01-31", True),
        ("2025-01-31", False),
        ("2026-05-31", False),
        ("2026-12-31", False),
    ):
        cases.append(
            {
                "assessment_date": recv,
                "hk": {"mode": "access_request", "received_date": recv},
                "sg": {"applicable": True},
                "uk": {"applicable": True, "dsar_complex_extension": ext},
            }
        )
    for payload in cases:
        py_res = execute_tool(TOOL, payload)
        rc, lean_res = _run_lean(binary, payload)
        assert rc == 0, f"{payload!r}: Lean failed with {lean_res!r}"
        for key in TOP_COMPARE_KEYS:
            if key in ("verification_tier", "lean_theorems") and py_res["verification_tier"] != "tier3_lean4_proved":
                continue
            assert lean_res[key] == py_res[key], (
                f"{payload!r}: {key!r} Lean={lean_res[key]!r} != Python={py_res[key]!r}"
            )


def test_corridor_privacy_lean_rejects_whitespace_dates() -> None:
    binary = _require_bin()
    bad_cases = [
        {
            "assessment_date": " 2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
        },
        {
            "assessment_date": "2026-06-15 ",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
        },
        {
            "assessment_date": "2026-06-15",
            "hk": {"mode": "access_fee", "fee_for": "refusal", "fee_cents": 0},
            "breach": {"occurred": True, "awareness_date": " 2026-06-10"},
        },
    ]
    for payload in bad_cases:
        rc, lean_res = _run_lean(binary, payload)
        assert rc != 0 and lean_res.get("ok") is False, f"Expected Lean rejection for {payload!r}: {lean_res!r}"
