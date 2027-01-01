"""Unit tests, boundary sweeps, clean-room checks, and HTTP 422 validation for Cap. 615 Part 5B VATP."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap615_vatp_licensing_custody import (
    MAX_AMOUNT_CENTS,
    MAX_COUNT,
    MAX_DAYS,
    MAX_MONTHS,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap615_vatp_licensing_custody.json"
FACT_PATH = REPO_ROOT / "facts" / "cap615_vatp_licensing_custody.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap615_vatp_licensing_custody.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap615_vatp_licensing_custody.py"

FORBIDDEN_MARKERS = (
    "all rights reserved",
    "reproduced with permission",
    "ifrs foundation",
    "illustrative example",
)


def _iter_json_strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        out: list[str] = []
        for val in node.values():
            out.extend(_iter_json_strings(val))
        return out
    if isinstance(node, list):
        out = []
        for item in node:
            out.extend(_iter_json_strings(item))
        return out
    return []


def _base_licensed(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "assessment_date": "2026-12-26",
        "carries_on_va_service_in_hk": True,
        "is_sfc_licensed_vatp": True,
        "paid_up_share_capital_cents": 500_000_000,
        "liquid_capital_cents": 300_000_000,
        "variable_required_liquid_capital_cents": 0,
        "monthly_operating_expenses_cents": 10_000_000,
        "hk_liquid_assets_ex_va_cents": 120_000_000,
        "cold_storage_client_va_cents": 98_000_000,
        "hot_storage_client_va_cents": 2_000_000,
        "compensation_coverage_cents": 51_000_000,
        "token_investor_class": "retail",
        "token_is_security": False,
        "token_track_record_months": 12,
        "token_acceptable_indices_count": 2,
        "token_independent_index_providers_count": 2,
    }
    payload.update(overrides)
    return payload


def test_cap615_vatp_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 10
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["tool"] == "hk_cap615_vatp_eval"
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap615_vatp_licensing_custody.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_cap615_vatp_fact_pin_and_clean_room() -> None:
    raw = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap615_vatp_licensing_custody.json"
    assert pin["authority_class"] == "hk_regulator_nonstatutory"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.sfc.hk/en/Rules-and-standards/Virtual-assets"
    assert pin["bytes"] == len(raw)
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert len(raw) <= 16_384

    fact_doc = json.loads(raw.decode("utf-8"))
    assert fact_doc["coverage_kind"] == "annual_review"
    assert fact_doc["covered_until"] == "2027-03-31"
    assert fact_doc["retrieved_date"] == "2026-12-26"
    for s in _iter_json_strings(fact_doc):
        assert len(s) <= 200
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low

    vec_doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for s in _iter_json_strings(vec_doc):
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low


def test_cap615_vatp_no_floats_or_subprocess() -> None:
    source = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            pytest.fail(f"Float literal banned: {node.value!r}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            pytest.fail("float() call banned")
        if isinstance(node, ast.Import):
            assert all(alias.name != "subprocess" for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module != "subprocess"


def test_cap615_vatp_threshold_sweeps() -> None:
    # Paid-up capital cliff at HK$5M (500_000_000 cents).
    for delta, expected_ok, expected_short in ((-1, False, 1), (0, True, 0), (1, True, 0)):
        res = execute_tool("hk_cap615_vatp_eval", _base_licensed(paid_up_share_capital_cents=500_000_000 + delta))
        assert res["paid_up_capital_compliant"] is expected_ok
        assert res["paid_up_capital_shortfall_cents"] == expected_short

    # Liquid capital floor cliff at HK$3M (300_000_000 cents).
    for delta, expected_ok, expected_short in ((-1, False, 1), (0, True, 0), (1, True, 0)):
        res = execute_tool("hk_cap615_vatp_eval", _base_licensed(liquid_capital_cents=300_000_000 + delta))
        assert res["liquid_capital_compliant"] is expected_ok
        assert res["liquid_capital_shortfall_cents"] == expected_short

    # 12m opex reserve cliff.
    for delta, expected_ok, expected_short in ((-1, False, 1), (0, True, 0), (1, True, 0)):
        res = execute_tool("hk_cap615_vatp_eval", _base_licensed(hk_liquid_assets_ex_va_cents=120_000_000 + delta))
        assert res["opex_reserve_compliant"] is expected_ok
        assert res["opex_reserve_shortfall_cents"] == expected_short

    # 98% cold / 2% hot custody cliff holding total at 100M cents.
    for cold, hot, expected_ok, expected_short in (
        (97_999_999, 2_000_001, False, 1),
        (98_000_000, 2_000_000, True, 0),
        (98_000_001, 1_999_999, True, 0),
    ):
        res = execute_tool(
            "hk_cap615_vatp_eval",
            _base_licensed(
                cold_storage_client_va_cents=cold,
                hot_storage_client_va_cents=hot,
                compensation_coverage_cents=60_000_000,
            ),
        )
        assert res["cold_storage_compliant"] is expected_ok
        assert res["hot_storage_within_cap"] is expected_ok
        assert res["cold_storage_shortfall_cents"] == expected_short

    # Fractional ceiling division on compensation: 1 cent cold requires 1 cent compensation (ceil(0.5) = 1).
    res_zero = execute_tool(
        "hk_cap615_vatp_eval",
        _base_licensed(cold_storage_client_va_cents=1, hot_storage_client_va_cents=0, compensation_coverage_cents=0),
    )
    assert res_zero["required_compensation_cents"] == 1
    assert res_zero["compensation_compliant"] is False
    res_one = execute_tool(
        "hk_cap615_vatp_eval",
        _base_licensed(cold_storage_client_va_cents=1, hot_storage_client_va_cents=0, compensation_coverage_cents=1),
    )
    assert res_one["compensation_compliant"] is True

    # Retail track record (11/12/13) and acceptable indices (1/2/3).
    for months, expected in ((11, False), (12, True), (13, True)):
        res = execute_tool("hk_cap615_vatp_eval", _base_licensed(token_track_record_months=months))
        assert res["track_record_compliant"] is expected
    for indices, expected, reason in (
        (1, False, "retail_insufficient_acceptable_indices"),
        (2, True, "retail_large_cap_eligible"),
        (3, True, "retail_large_cap_eligible"),
    ):
        res = execute_tool(
            "hk_cap615_vatp_eval",
            _base_licensed(
                token_acceptable_indices_count=indices,
                token_independent_index_providers_count=min(indices, 2),
            ),
        )
        assert res["indices_compliant"] is expected
        assert res["token_admission_reason"] == reason

    # Date cutoffs: 2023-06-01, 2024-05-31, 2024-06-01 (Sch. 3G), 2025-11-03 (PI waiver), 2027-03-31.
    assert execute_tool("hk_cap615_vatp_eval", {"assessment_date": "2023-05-31", "carries_on_va_service_in_hk": True})[
        "in_force"
    ] is False
    assert execute_tool("hk_cap615_vatp_eval", {"assessment_date": "2023-06-01", "carries_on_va_service_in_hk": True})[
        "in_force"
    ] is True
    assert execute_tool("hk_cap615_vatp_eval", {"assessment_date": "2024-05-31", "carries_on_va_service_in_hk": True})[
        "in_transitional_window"
    ] is True
    assert execute_tool("hk_cap615_vatp_eval", {"assessment_date": "2024-06-01", "carries_on_va_service_in_hk": True})[
        "in_transitional_window"
    ] is False
    assert execute_tool(
        "hk_cap615_vatp_eval",
        {
            "assessment_date": "2024-05-31",
            "carries_on_va_service_in_hk": True,
            "applied_by_2024_02_29_sch3g_pending": True,
        },
    )["sch3g_deemed_licensed_active"] is False
    sch3g_on = execute_tool(
        "hk_cap615_vatp_eval",
        _base_licensed(
            assessment_date="2024-06-01",
            is_sfc_licensed_vatp=False,
            applied_by_2024_02_29_sch3g_pending=True,
        ),
    )
    assert sch3g_on["sch3g_deemed_licensed_active"] is True
    assert sch3g_on["unlicensed_operation_offence"] is False
    assert sch3g_on["overall_compliant"] is True
    pi_pre = execute_tool(
        "hk_cap615_vatp_eval",
        _base_licensed(
            assessment_date="2025-11-02",
            token_investor_class="professional_investor",
            token_track_record_months=11,
            token_acceptable_indices_count=0,
            token_independent_index_providers_count=0,
        ),
    )
    assert pi_pre["pi_track_record_waived"] is False
    assert pi_pre["token_admission_eligible"] is False
    pi_post = execute_tool(
        "hk_cap615_vatp_eval",
        _base_licensed(
            assessment_date="2025-11-03",
            token_investor_class="professional_investor",
            token_track_record_months=0,
            token_acceptable_indices_count=0,
            token_independent_index_providers_count=0,
        ),
    )
    assert pi_post["pi_track_record_waived"] is True
    assert pi_post["token_admission_eligible"] is True
    assert execute_tool("hk_cap615_vatp_eval", _base_licensed(assessment_date="2027-03-31"))[
        "verification_tier"
    ] == "tier3_lean4_proved"
    assert execute_tool("hk_cap615_vatp_eval", _base_licensed(assessment_date="2027-04-01"))[
        "verification_tier"
    ] == "tier1_official_vectors"


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"assessment_date": " 2026-12-26", "carries_on_va_service_in_hk": True},
        {"assessment_date": "2026-12-26 ", "carries_on_va_service_in_hk": True},
        {"assessment_date": "2026-2-05", "carries_on_va_service_in_hk": True},
        {"assessment_date": "1899-12-31", "carries_on_va_service_in_hk": True},
        {"assessment_date": "2101-01-01", "carries_on_va_service_in_hk": True},
        {"assessment_date": "2026-12-26"},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": "true"},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "paid_up_share_capital_cents": -1},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "paid_up_share_capital_cents": MAX_AMOUNT_CENTS + 1},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "token_track_record_months": MAX_MONTHS + 1},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "token_acceptable_indices_count": MAX_COUNT + 1},
        {
            "assessment_date": "2026-12-26",
            "carries_on_va_service_in_hk": True,
            "token_acceptable_indices_count": 1,
            "token_independent_index_providers_count": 2,
        },
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "continuing_offence_days": MAX_DAYS + 1},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "token_investor_class": "vip"},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "unexpected": 1},
        {"assessment_date": "2026-12-26", "carries_on_va_service_in_hk": True, "liquid_capital_cents": None},
    ],
)
def test_cap615_vatp_http_422(bad_payload: dict[str, object]) -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        client = TestClient(app)
        resp = client.post("/v1/eval/hk_cap615_vatp_eval", json=bad_payload)
        assert resp.status_code == 422, (bad_payload, resp.status_code, resp.text)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
