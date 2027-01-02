"""Unit, boundary-sweep, schema, cross-field, rollover, and REST HTTP 422 tests for Cap. 112 s. 50."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules import cap112_double_tax_credit_s50 as mod

REPO_ROOT = Path(__file__).resolve().parents[2]
TOOL = mod.TOOL_NAME
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap112_double_tax_credit_s50.json"
FACT_FILE = REPO_ROOT / "facts" / "cap112_double_tax_credit_s50.json"
PIN_FILE = REPO_ROOT / "facts" / "pins" / "cap112_double_tax_credit_s50.json"


def _eval(payload: dict[str, Any]) -> dict[str, Any]:
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        return execute_tool(TOOL, payload)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_all_vectors_pass_and_have_unique_ids() -> None:
    doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert "expect" in vec and "expected" not in vec
        res = _eval(vec["input"])
        assert res["ok"] is True
        assert isinstance(res["fact_provenance"], list) and len(res["fact_provenance"]) >= 1
        for k, v in vec["expect"].items():
            assert res[k] == v, f"{vec['id']} key {k}: expected {v!r}, got {res.get(k)!r}"


def test_fact_file_pin_schema_and_no_raw_int_casts() -> None:
    raw = FACT_FILE.read_bytes()
    assert b"\r\n" not in raw
    facts = json.loads(raw.decode("utf-8"))
    pin = json.loads(PIN_FILE.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap112_double_tax_credit_s50.json"
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert len(raw) <= 16384

    def _check_strings(obj: Any) -> None:
        if isinstance(obj, str):
            assert len(obj) <= 300
        elif isinstance(obj, list):
            for item in obj:
                _check_strings(item)
        elif isinstance(obj, dict):
            for val in obj.values():
                _check_strings(val)

    _check_strings(facts)

    schema = mod.TOOLS[0]["inputSchema"]
    assert schema["additionalProperties"] is False
    for prop_name, prop_def in schema["properties"].items():
        desc = prop_def.get("description")
        assert isinstance(desc, str) and len(desc.strip()) >= 10, f"Missing description on {prop_name}"

    src = Path(mod.__file__).read_text(encoding="utf-8")
    assert re.search(r"\bint\s*\(", src) is None, "Raw int() cast found in plugin"
    for section in ("cutoffs", "limits"):
        for key in facts[section]:
            assert f'"{key}"' in src, f"Dead facts key {section}.{key}"
    for key in ("fsie_2023_income_classes", "fsie_2024_added_income_classes"):
        assert f'"{key}"' in src, f"Dead facts key {key}"


def test_s8_1c_s16_2j_s16_2l_and_s50aaad_pe_guards() -> None:
    # s. 8(1C) disapplies s. 8(1A)(c) even for non-residents on CDTA employment post-2018
    r_nr = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "employment_services",
            "income_date": "2024-06-01",
            "is_hk_resident": False,
            "foreign_tax_paid_cents": 100000,
            "hk_tax_attributable_cents": 200000,
        }
    )
    assert r_nr["s8_1a_c_exemption_available"] is False
    assert "Cap. 112 s. 8(1C)" in r_nr["section_references"]

    # s. 50AAAD foreign_qdmtt_pe denied on employment_services & non-PE ip_disposal_gain
    for cls, pe in (("employment_services", True), ("ip_disposal_gain", False)):
        r_den = _eval(
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2025,
                "arrangement_type": "cdta_s50",
                "income_class": cls,
                "income_date": "2025-05-01",
                "fiscal_year_start_date": "2025-01-01",
                "is_pe_income": pe,
                "foreign_tax_paid_cents": 0,
                "foreign_top_up_tax_kind": "foreign_qdmtt_pe",
                "foreign_top_up_tax_cents": 200000,
                "hk_tax_attributable_cents": 500000,
            }
        )
        assert r_den["disallowed_top_up_cents"] == 200000
        assert r_den["eligible_top_up_cents"] == 0
        assert r_den["credit_denied_reason"] == "s50aaad_qdmtt_outside_pe_or_dividend"

    # foreign_qdmtt_investee_dividend credits only top-up/underlying when dividend + >=10%
    r_inv_low = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "dividend",
            "income_date": "2025-07-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 50000,
            "underlying_foreign_tax_cents": 0,
            "dividend_equity_holding_bps": 999,
            "foreign_top_up_tax_kind": "foreign_qdmtt_investee_dividend",
            "foreign_top_up_tax_cents": 150000,
            "hk_tax_attributable_cents": 500000,
        }
    )
    assert r_inv_low["disallowed_top_up_cents"] == 150000
    assert r_inv_low["allowed_tax_credit_cents"] == 50000  # ordinary direct WHT preserved

    # Pre-2025 FY with income_date in 2025 denies foreign_iir (no credit pre-2025)
    r_fy24 = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "business_profits",
            "income_date": "2025-02-01",
            "fiscal_year_start_date": "2024-04-01",
            "foreign_tax_paid_cents": 100000,
            "foreign_top_up_tax_kind": "foreign_iir",
            "foreign_top_up_tax_cents": 200000,
            "hk_tax_attributable_cents": 500000,
        }
    )
    assert r_fy24["s50aaad_in_force"] is False
    assert r_fy24["top_up_denied_reason"] == "pre_2025_top_up_not_creditable"
    assert r_fy24["eligible_top_up_cents"] == 0
    assert r_fy24["disallowed_top_up_cents"] == 200000
    assert r_fy24["allowed_tax_credit_cents"] == 100000

    # Pre-2025 foreign_qdmtt_pe denies credit & steps down honestly to Tier 1
    r_fy24_qdmtt = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "business_profits",
            "income_date": "2025-02-01",
            "fiscal_year_start_date": "2024-04-01",
            "foreign_tax_paid_cents": 100000,
            "foreign_top_up_tax_kind": "foreign_qdmtt_pe",
            "foreign_top_up_tax_cents": 200000,
            "hk_tax_attributable_cents": 500000,
        }
    )
    assert r_fy24_qdmtt["s50aaad_in_force"] is False
    assert r_fy24_qdmtt["top_up_denied_reason"] == "pre_2025_top_up_not_creditable"
    assert r_fy24_qdmtt["eligible_top_up_cents"] == 0
    assert r_fy24_qdmtt["verification_tier"] == "tier1_official_vectors"
    assert r_fy24_qdmtt["lean_theorems"] == []

    # s. 16(2L) blocks foreign_qdmtt_investee_dividend on interest (no leak)
    r_inv_int = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "interest",
            "income_date": "2025-07-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 0,
            "foreign_top_up_tax_kind": "foreign_qdmtt_investee_dividend",
            "foreign_top_up_tax_cents": 150000,
            "hk_tax_attributable_cents": 500000,
        }
    )
    assert r_inv_int["top_up_denied_reason"] == "s50aaad_qdmtt_outside_pe_or_dividend"
    assert r_inv_int["s16_2l_blocks_top_up_deduction"] is True
    assert r_inv_int["s16_1c_deduction_available"] is False

    # F > I clamps s. 50(5) deduction to gross_foreign_income_cents
    r_fgt_i = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2024,
            "arrangement_type": "cdta_s50",
            "income_class": "interest",
            "income_date": "2024-09-01",
            "foreign_tax_paid_cents": 120000,
            "gross_foreign_income_cents": 100000,
            "hk_effective_rate_bps": 1650,
            "hk_tax_attributable_cents": 16500,
        }
    )
    assert r_fgt_i["allowed_tax_credit_cents"] == 0
    assert r_fgt_i["uncredited_excess_foreign_tax_cents"] == 120000
    assert r_fgt_i["s50_5_excess_deductible_against_income_cents"] == 100000
    assert r_fgt_i["adjusted_hk_tax_attributable_cents"] == 0
    assert r_fgt_i["net_hk_tax_payable_cents"] == 0


def test_boundary_sweep_underlying_and_conservation() -> None:
    base = {
        "mode": "credit_cap_and_deduction",
        "ya_start_year": 2024,
        "arrangement_type": "non_cdta_fsie_s50aaa",
        "income_class": "dividend",
        "income_date": "2024-05-01",
        "is_hk_resident": True,
        "foreign_tax_paid_cents": 100000,
        "underlying_foreign_tax_cents": 500000,
        "hk_tax_attributable_cents": 1000000,
    }
    r_999 = _eval({**base, "dividend_equity_holding_bps": 999})
    r_1000 = _eval({**base, "dividend_equity_holding_bps": 1000})
    r_1001 = _eval({**base, "dividend_equity_holding_bps": 1001})
    assert r_999["eligible_underlying_cents"] == 0
    assert r_1000["eligible_underlying_cents"] == 500000
    assert r_1001["eligible_underlying_cents"] == 500000

    # Conservation with direct + underlying + top-up + minimization + gross-down
    r = _eval(
        {
            "mode": "credit_cap_and_deduction",
            "ya_start_year": 2025,
            "arrangement_type": "cdta_s50",
            "income_class": "dividend",
            "income_date": "2025-08-01",
            "fiscal_year_start_date": "2025-01-01",
            "foreign_tax_paid_cents": 30000,
            "underlying_foreign_tax_cents": 20000,
            "dividend_equity_holding_bps": 1000,
            "foreign_top_up_tax_kind": "foreign_iir",
            "foreign_top_up_tax_cents": 15000,
            "minimized_foreign_tax_cents": 40000,
            "hk_tax_attributable_cents": 16500,
            "gross_foreign_income_cents": 100000,
            "hk_effective_rate_bps": 1650,
        }
    )
    assert r["allowed_tax_credit_cents"] + r["net_hk_tax_payable_cents"] == r["adjusted_hk_tax_attributable_cents"]
    assert (
        r["allowed_tax_credit_cents"]
        + r["uncredited_excess_foreign_tax_cents"]
        + r["disallowed_non_minimized_cents"]
        + r["disallowed_underlying_tax_cents"]
        + r["disallowed_top_up_cents"]
        == r["foreign_tax_paid_cents"] + r["underlying_foreign_tax_cents"] + r["foreign_top_up_tax_cents"]
    )
    assert "Cap. 112 s. 50AA(2)" in r["section_references"]
    assert "Cap. 112 s. 50AAAB" in r["section_references"]
    assert "Cap. 112 s. 16(2L)" in r["section_references"]


def test_rest_http_422_cross_field_nulls_and_weather_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    url = f"/v1/eval/{TOOL}"
    try:
        bad_payloads: list[dict[str, Any]] = [
            # Missing required
            {"mode": "claim_window_s50_9"},
            # Float / bool
            {"mode": "claim_window_s50_9", "ya_start_year": 2024.0, "claim_date": "2026-01-01"},
            {"mode": "claim_window_s50_9", "ya_start_year": True, "claim_date": "2026-01-01"},
            # Whitespace / non-canonical / invalid date
            {"mode": "claim_window_s50_9", "ya_start_year": 2024, "claim_date": " 2026-01-01"},
            {"mode": "claim_window_s50_9", "ya_start_year": 2024, "claim_date": "2026-01-01 "},
            {"mode": "claim_window_s50_9", "ya_start_year": 2024, "claim_date": "2026-1-1"},
            {"mode": "claim_window_s50_9", "ya_start_year": 2024, "claim_date": "2025-02-29"},
            # Cross-field Mode 1: income_date outside YA without FY
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2024,
                "arrangement_type": "cdta_s50",
                "income_class": "interest",
                "income_date": "2025-04-01",
                "foreign_tax_paid_cents": 100,
                "hk_tax_attributable_cents": 200,
            },
            # Cross-field Mode 1: top_up_cents > 0 when kind='none'
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2024,
                "arrangement_type": "cdta_s50",
                "income_class": "interest",
                "income_date": "2024-06-01",
                "foreign_tax_paid_cents": 100,
                "foreign_top_up_tax_kind": "none",
                "foreign_top_up_tax_cents": 10,
                "hk_tax_attributable_cents": 200,
            },
            # Cross-field Mode 1: only one gross-down input supplied
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2024,
                "arrangement_type": "cdta_s50",
                "income_class": "interest",
                "income_date": "2024-06-01",
                "foreign_tax_paid_cents": 100,
                "hk_tax_attributable_cents": 200,
                "gross_foreign_income_cents": 1000,
            },
            # Mode 1: hk_effective_rate_bps == 10000 rejected (singular 10000 - bps)
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2024,
                "arrangement_type": "cdta_s50",
                "income_class": "interest",
                "income_date": "2024-06-01",
                "foreign_tax_paid_cents": 100,
                "hk_tax_attributable_cents": 1000,
                "gross_foreign_income_cents": 1000,
                "hk_effective_rate_bps": 10000,
            },
            # Mode 1: mismatched hk_tax_attributable_cents vs gross * bps / 10000
            {
                "mode": "credit_cap_and_deduction",
                "ya_start_year": 2024,
                "arrangement_type": "cdta_s50",
                "income_class": "interest",
                "income_date": "2024-06-01",
                "foreign_tax_paid_cents": 25000,
                "hk_tax_attributable_cents": 20000,
                "gross_foreign_income_cents": 100000,
                "hk_effective_rate_bps": 1650,
            },
            # Cross-field Mode 2: hk_assessment_notice_date before YA start
            {
                "mode": "claim_window_s50_9",
                "ya_start_year": 2024,
                "hk_assessment_notice_date": "2024-03-31",
                "claim_date": "2026-01-01",
            },
            # Cross-field Mode 2: non_cdta_fsie_s50aaa before YA 2022/23
            {
                "mode": "claim_window_s50_9",
                "ya_start_year": 2021,
                "arrangement_type": "non_cdta_fsie_s50aaa",
                "claim_date": "2022-01-01",
            },
            # Cross-field Mode 2: claim_date before YA start
            {
                "mode": "claim_window_s50_9",
                "ya_start_year": 2024,
                "claim_date": "2024-03-31",
            },
            # Cross-field Mode 2: severe_weather_dates > 62
            {
                "mode": "claim_window_s50_9",
                "ya_start_year": 2024,
                "claim_date": "2026-01-01",
                "severe_weather_dates": ["2026-01-01"] * 63,
            },
            # Cross-field Mode 3: action_date < adjustment_date
            {
                "mode": "foreign_tax_adjustment_s50_10_s50aa_5",
                "ya_start_year": 2024,
                "adjustment_direction": "credit_excessive_foreign_tax_reduced",
                "adjustment_date": "2025-02-01",
                "action_date": "2025-01-31",
            },
            # Cross-field Mode 3: excess_relief_cents > 0 when credit insufficient
            {
                "mode": "foreign_tax_adjustment_s50_10_s50aa_5",
                "ya_start_year": 2024,
                "adjustment_direction": "credit_insufficient_foreign_tax_increased",
                "adjustment_date": "2025-02-01",
                "action_date": "2025-03-01",
                "excess_relief_cents": 1,
            },
        ]
        # Explicit null rejected on every key
        for key in mod.ALL_KEYS:
            bad_payloads.append(
                {
                    "mode": "claim_window_s50_9",
                    "ya_start_year": 2024,
                    "claim_date": "2026-01-01",
                    key: None,
                }
            )
        for payload in bad_payloads:
            resp = client.post(url, json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
