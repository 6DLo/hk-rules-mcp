"""Unit, boundary-sweep, and validation tests for Cap. 639 Mainland Matrimonial Enforcement (#381)."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap639_mainland_matrimonial_enforcement import (
    COMMENCEMENT_DATE,
    DEFAULT_SET_ASIDE_DAYS,
    MAX_AMOUNT_CENTS,
    MAX_SET_ASIDE_DAYS,
    MAX_YEAR,
    MIN_SET_ASIDE_DAYS,
    MIN_YEAR,
    ORDER_TYPES,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap639_mainland_matrimonial_enforcement.json"


def _load_vectors() -> list[dict[str, Any]]:
    return json.loads(VECTORS_PATH.read_text(encoding="utf-8"))["vectors"]


def test_cap639_all_vectors_pass() -> None:
    vectors = _load_vectors()
    assert len(vectors) >= 10
    for vec in vectors:
        assert vec["tool"] == TOOL
        res = execute_tool(TOOL, vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, (vec["id"], key, res[key], expected)


def test_cap639_commencement_cutoff_sweep() -> None:
    before = execute_tool(
        TOOL,
        {"order_type": "status_related", "effective_date": "2022-02-14", "application_date": "2022-03-01"},
    )
    on_day = execute_tool(
        TOOL,
        {"order_type": "status_related", "effective_date": "2022-02-15", "application_date": "2022-03-01"},
    )
    after = execute_tool(
        TOOL,
        {"order_type": "status_related", "effective_date": "2022-02-16", "application_date": "2022-03-01"},
    )
    assert before["regime_in_force"] is False
    assert on_day["regime_in_force"] is True
    assert after["regime_in_force"] is True
    assert before["jurisdiction_court"] == "district_court"
    assert on_day["contrast_cap645_court"] == "court_of_first_instance"


@pytest.mark.parametrize("order_type", ["care_related", "maintenance_related"])
def test_cap639_2yr_window_boundary_sweep(order_type: str) -> None:
    base = {
        "order_type": order_type,
        "effective_date": "2024-01-01",
        "has_non_compliance": True,
        "first_non_compliance_date": "2024-02-29",
    }
    minus_1 = execute_tool(TOOL, {**base, "application_date": "2026-02-27"})
    exact = execute_tool(TOOL, {**base, "application_date": "2026-02-28"})
    plus_1 = execute_tool(TOOL, {**base, "application_date": "2026-03-01"})
    assert minus_1["within_registration_window"] is True
    assert exact["within_registration_window"] is True
    assert plus_1["within_registration_window"] is False
    assert plus_1["leave_required"] is True
    assert plus_1["registration_or_recognition_eligible"] is False

    with_leave = execute_tool(TOOL, {**base, "application_date": "2026-03-01", "leave_granted": True})
    assert with_leave["within_registration_window"] is False
    assert with_leave["registration_or_recognition_eligible"] is True


def test_cap639_set_aside_window_boundary_sweep() -> None:
    base = {
        "order_type": "maintenance_related",
        "effective_date": "2025-01-01",
        "application_date": "2025-02-01",
        "has_non_compliance": True,
        "first_non_compliance_date": "2025-01-15",
        "maintenance_default_cents": 100000,
        "notice_served_date": "2025-02-01",
    }
    assert DEFAULT_SET_ASIDE_DAYS == 14
    day_13 = execute_tool(TOOL, {**base, "as_of_date": "2025-02-14"})
    day_14 = execute_tool(TOOL, {**base, "as_of_date": "2025-02-15"})
    day_15 = execute_tool(TOOL, {**base, "as_of_date": "2025-02-16"})

    assert day_13["days_remaining_to_set_aside"] == 1
    assert day_13["set_aside_window_expired"] is False
    assert day_13["enforceable_maintenance_cents"] == 0

    assert day_14["days_remaining_to_set_aside"] == 0
    assert day_14["set_aside_window_expired"] is False
    assert day_14["enforcement_or_recognition_ready"] is False
    assert day_14["enforceable_maintenance_cents"] == 0

    assert day_15["days_remaining_to_set_aside"] == 0
    assert day_15["set_aside_window_expired"] is True
    assert day_15["enforcement_or_recognition_ready"] is True
    assert day_15["enforceable_maintenance_cents"] == 100000


def test_cap639_part2_vs_part3_set_aside_and_parallel_bars() -> None:
    p2_set_aside = execute_tool(
        TOOL,
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "set_aside_granted": True,
        },
    )
    assert p2_set_aside["reapplication_barred_after_set_aside"] is False
    assert p2_set_aside["parallel_hk_proceedings_barred"] is False
    assert p2_set_aside["setting_aside_grounds_count"] == 9

    p3_set_aside = execute_tool(
        TOOL,
        {
            "order_type": "divorce_certificate",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "set_aside_granted": True,
        },
    )
    assert p3_set_aside["reapplication_barred_after_set_aside"] is True
    assert p3_set_aside["parallel_hk_proceedings_barred"] is False
    assert p3_set_aside["setting_aside_grounds_count"] == 3

    p3_pre_comm = execute_tool(
        TOOL,
        {
            "order_type": "divorce_certificate",
            "effective_date": "2022-02-14",
            "application_date": "2022-03-01",
            "set_aside_granted": True,
        },
    )
    assert p3_pre_comm["reapplication_barred_after_set_aside"] is False

    p3_ineff = execute_tool(
        TOOL,
        {
            "order_type": "divorce_certificate",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "is_effective_in_mainland": False,
            "set_aside_granted": True,
        },
    )
    assert p3_ineff["reapplication_barred_after_set_aside"] is False


def test_cap639_s28_common_law_bar_scope() -> None:
    out_of_time = execute_tool(
        TOOL,
        {
            "order_type": "maintenance_related",
            "effective_date": "2024-01-10",
            "application_date": "2026-03-01",
            "has_non_compliance": True,
            "first_non_compliance_date": "2024-02-29",
            "leave_granted": False,
            "maintenance_default_cents": 25000000,
        },
    )
    assert out_of_time["registration_or_recognition_eligible"] is False
    assert out_of_time["common_law_recovery_barred"] is True

    pre_comm = execute_tool(
        TOOL,
        {
            "order_type": "maintenance_related",
            "effective_date": "2022-02-14",
            "application_date": "2022-03-01",
            "has_non_compliance": True,
            "first_non_compliance_date": "2022-02-20",
            "maintenance_default_cents": 100000,
        },
    )
    assert pre_comm["common_law_recovery_barred"] is False

    ineff = execute_tool(
        TOOL,
        {
            "order_type": "maintenance_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "is_effective_in_mainland": False,
            "has_non_compliance": True,
            "first_non_compliance_date": "2025-01-15",
            "maintenance_default_cents": 100000,
        },
    )
    assert ineff["common_law_recovery_barred"] is False


def test_cap639_days_remaining_monotone_across_year_rollover() -> None:
    base = {
        "order_type": "status_related",
        "effective_date": "2025-11-01",
        "application_date": "2025-12-20",
        "notice_served_date": "2025-12-25",
    }
    prev = None
    for as_of in ("2025-12-25", "2025-12-31", "2026-01-01", "2026-01-08"):
        res = execute_tool(TOOL, {**base, "as_of_date": as_of})
        assert res["set_aside_deadline_date"] == "2026-01-08"
        cur = res["days_remaining_to_set_aside"]
        if prev is not None:
            assert cur < prev
        prev = cur
    assert prev == 0


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"order_type": "unknown", "effective_date": "2025-01-01", "application_date": "2025-02-01"},
        {"order_type": "status_related", "effective_date": " 2025-01-01", "application_date": "2025-02-01"},
        {"order_type": "status_related", "effective_date": "2025-01-01 ", "application_date": "2025-02-01"},
        {"order_type": "status_related", "effective_date": "2025-02-29", "application_date": "2025-03-01"},
        {"order_type": "status_related", "effective_date": "2025-03-01", "application_date": "2025-02-01"},
        {"order_type": "status_related", "effective_date": "1899-12-31", "application_date": "2025-02-01"},
        {"order_type": "care_related", "effective_date": "2025-01-01", "application_date": "2025-02-01", "has_non_compliance": True},
        {
            "order_type": "care_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "has_non_compliance": True,
            "first_non_compliance_date": "2024-12-31",
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "first_non_compliance_date": "2025-01-10",
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "maintenance_default_cents": 100,
        },
        {
            "order_type": "maintenance_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "has_non_compliance": False,
            "maintenance_default_cents": 100,
        },
        {
            "order_type": "maintenance_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "maintenance_default_cents": MAX_AMOUNT_CENTS + 1,
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "notice_served_date": "2025-01-31",
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "as_of_date": "2025-01-31",
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "set_aside_window_days": MIN_SET_ASIDE_DAYS - 1,
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "set_aside_window_days": MAX_SET_ASIDE_DAYS + 1,
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "set_aside_application_pending": True,
            "set_aside_granted": True,
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "notice_served_date": "2025-02-10",
            "as_of_date": "2025-02-01",
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "unknown_extra_field": 123,
        },
        {
            "order_type": "status_related",
            "effective_date": "2025-01-01",
            "application_date": "2025-02-01",
            "as_of_date": None,
        },
    ],
)
def test_cap639_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, (bad_payload, resp.status_code, resp.text)
        body = resp.json()
        assert body.get("ok") is False or "detail" in body
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap639_constants_match_facts_and_import_order() -> None:
    fact_path = REPO_ROOT / "facts" / "cap639_mainland_matrimonial_enforcement.json"
    facts = json.loads(fact_path.read_text(encoding="utf-8"))
    assert COMMENCEMENT_DATE == facts["commencement_date"]
    assert ORDER_TYPES == tuple(facts["order_types"].keys())
    assert DEFAULT_SET_ASIDE_DAYS == facts["setting_aside"]["default_window_days"]
    assert MIN_SET_ASIDE_DAYS == facts["setting_aside"]["min_window_days"]
    assert MAX_SET_ASIDE_DAYS == facts["setting_aside"]["max_window_days"]
    assert MIN_YEAR == facts["validation_bounds"]["min_year"]
    assert MAX_YEAR == facts["validation_bounds"]["max_year"]
    assert MAX_AMOUNT_CENTS == facts["validation_bounds"]["max_amount_cents"]

    code = (
        "from hk_rules_mcp.rules.cap639_mainland_matrimonial_enforcement import TOOL\n"
        "from hk_rules_mcp.mcp_server import KNOWN_TOOL_NAMES\n"
        "assert TOOL in KNOWN_TOOL_NAMES, f'{TOOL} missing from KNOWN_TOOL_NAMES'\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        check=False,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_cap639_fact_pin_and_zero_float_ast() -> None:
    fact_path = REPO_ROOT / "facts" / "cap639_mainland_matrimonial_enforcement.json"
    pin_path = REPO_ROOT / "facts" / "pins" / "cap639_mainland_matrimonial_enforcement.json"
    rule_path = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap639_mainland_matrimonial_enforcement.py"

    raw = fact_path.read_bytes()
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)

    tree = ast.parse(rule_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Constant) and isinstance(node.value, float))
        assert not (isinstance(node, ast.Name) and node.id == "float")
        assert not (isinstance(node, ast.Import) and any(a.name == "subprocess" for a in node.names))
        assert not (isinstance(node, ast.ImportFrom) and node.module == "subprocess")
