"""Unit, boundary-sweep, monotonicity, HTTP 422, and pin-integrity tests for Cap. 155L Basel III Final capital & buffers (#423)."""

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
from hk_rules_mcp.rules.cap155l_basel_capital_buffers import (  # noqa: E402
    FACT_FILE,
    LEAN_THEOREMS,
    MAX_AMOUNT_CENTS,
    MAX_CCYB_BPS,
    MAX_CCYB_TENTH_BPS,
    RULE_ID,
    STATUTORY_CUTOFFS,
)

TOOL = "hk_cap155l_basel_capital_eval"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "assessment_date": "2026-06-01",
        "cet1_capital_cents": 10_000_000,
        "at1_capital_cents": 2_000_000,
        "tier2_capital_cents": 2_500_000,
        "actual_rwa_cents": 100_000_000,
        "use_internal_models": False,
        "standardized_rwa_cents": 0,
        "ccyb_bps": 50,
        "gsib_hla_bucket": "none",
        "dsib_hla_bucket": "none",
        "distributable_profit_cents": 1_000_000,
    }
    payload.update(overrides)
    return payload


def test_cap155l_fact_pin_and_metadata_integrity() -> None:
    fact_path = REPO_ROOT / FACT_FILE
    pin_path = REPO_ROOT / "facts" / "pins" / "cap155l_basel_capital_buffers.json"
    raw = fact_path.read_bytes()
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    facts = json.loads(raw.decode("utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert pin["bytes"] == len(raw)
    assert pin["authority_class"] == "hksar_statute"
    assert pin["content_kind"] == "clean_room_parameters"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap155L"
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts
    assert STATUTORY_CUTOFFS == {
        "cap155l_s3b_minimums_commencement": "2015-01-01",
        "cap155l_ccob_phase_in_commencement": "2016-01-01",
        "cap155l_ccob_full_commencement": "2019-01-01",
        "cap155l_output_floor_commencement": "2025-01-01",
        "cap155l_output_floor_full_commencement": "2030-01-01",
    }


def test_cap155l_vectors_all_pass() -> None:
    vec_doc = json.loads(
        (REPO_ROOT / "vectors" / "suites" / "cap155l_basel_capital_buffers.json").read_text(encoding="utf-8")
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


def test_cap155l_pillar1_cliffs() -> None:
    rwa = 100_000_000
    # CET1 cliff: 4.5% = 4_500_000
    for delta, want in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL, _base(cet1_capital_cents=4_500_000 + delta, at1_capital_cents=2_000_000, tier2_capital_cents=3_000_000, actual_rwa_cents=rwa)
        )
        assert res["cet1_min_compliant"] is want
        assert res["pillar1_compliant"] is want

    # Tier 1 cliff: 6.0% = 6_000_000 (CET1=4.5%, AT1 around 1.5%)
    for delta, want in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL, _base(cet1_capital_cents=4_500_000, at1_capital_cents=1_500_000 + delta, tier2_capital_cents=3_000_000, actual_rwa_cents=rwa)
        )
        assert res["tier1_min_compliant"] is want
        assert res["pillar1_compliant"] is want

    # Total cliff: 8.0% = 8_000_000 (CET1=4.5%, AT1=1.5%, Tier2 around 2.0%)
    for delta, want in [(-1, False), (0, True), (1, True)]:
        res = execute_tool(
            TOOL, _base(cet1_capital_cents=4_500_000, at1_capital_cents=1_500_000, tier2_capital_cents=2_000_000 + delta, actual_rwa_cents=rwa)
        )
        assert res["total_min_compliant"] is want
        assert res["pillar1_compliant"] is want


@pytest.mark.parametrize(
    ("date", "expected_ccob", "expected_pct", "expected_cap"),
    [
        ("2015-12-31", 0, 0, 0),
        ("2016-01-01", 625, 25, 625),
        ("2016-12-31", 625, 25, 625),
        ("2017-01-01", 1250, 50, 1250),
        ("2017-12-31", 1250, 50, 1250),
        ("2018-01-01", 1875, 75, 1875),
        ("2018-12-31", 1875, 75, 1875),
        ("2019-01-01", 2500, 100, 2500),
        ("2026-06-01", 2500, 100, 2500),
    ],
)
def test_cap155l_ccob_phase_in_boundaries(
    date: str, expected_ccob: int, expected_pct: int, expected_cap: int
) -> None:
    res = execute_tool(TOOL, _base(assessment_date=date, ccyb_bps=0))
    assert res["ccob_tenth_bps"] == expected_ccob
    assert res["buffer_phase_in_pct"] == expected_pct
    assert res["ccyb_cap_tenth_bps"] == expected_cap


@pytest.mark.parametrize(
    ("year", "pct", "cap_tenth"),
    [(2015, 0, 0), (2016, 25, 625), (2017, 50, 1250), (2018, 75, 1875), (2019, 100, 2500)],
)
def test_cap155l_hla_phase_in_and_ccyb_cap_sweep(year: int, pct: int, cap_tenth: int) -> None:
    bucket_bps = {
        "bucket_1": 100,
        "bucket_2": 150,
        "bucket_3": 200,
        "bucket_4": 250,
        "bucket_5": 350,
    }
    dt = f"{year}-06-15"
    for bucket, steady_bps in bucket_bps.items():
        res = execute_tool(
            TOOL,
            _base(
                assessment_date=dt,
                ccyb_bps=250,
                gsib_hla_bucket=bucket,
                dsib_hla_bucket="none",
            ),
        )
        want_hla_tenth = (steady_bps * pct) // 10
        assert res["buffer_phase_in_pct"] == pct
        assert res["effective_hla_tenth_bps"] == want_hla_tenth
        assert res["effective_hla_bps"] == want_hla_tenth // 10
        assert res["effective_ccyb_tenth_bps"] == cap_tenth
        assert res["effective_ccyb_bps"] == cap_tenth // 10
        assert res["ccyb_capped"] is (year in (2016, 2017, 2018))
        assert res["buffer_level_tenth_bps"] == res["ccob_tenth_bps"] + cap_tenth + want_hla_tenth

    # Exact transitional CCyB input via optional ccyb_tenth_bps (e.g. 0.625%, 1.25%, 1.875%).
    if cap_tenth > 0:
        exact = execute_tool(TOOL, _base(assessment_date=dt, ccyb_bps=0, ccyb_tenth_bps=cap_tenth))
        assert exact["effective_ccyb_tenth_bps"] == cap_tenth
        assert exact["ccyb_capped"] is False
        assert exact["buffer_level_tenth_bps"] == exact["ccob_tenth_bps"] + cap_tenth


@pytest.mark.parametrize(
    ("date", "expected_floor"),
    [
        ("2024-12-31", 0),
        ("2025-01-01", 5000),
        ("2025-12-31", 5000),
        ("2026-01-01", 5500),
        ("2027-01-01", 6000),
        ("2028-01-01", 6500),
        ("2029-01-01", 7000),
        ("2030-01-01", 7250),
        ("2040-05-20", 7250),
    ],
)
def test_cap155l_output_floor_phase_in_boundaries(date: str, expected_floor: int) -> None:
    res = execute_tool(
        TOOL,
        _base(assessment_date=date, use_internal_models=True, actual_rwa_cents=50_000_000, standardized_rwa_cents=100_000_000),
    )
    assert res["output_floor_bps"] == expected_floor
    if date >= "2025-01-01":
        assert res["output_floor_applied"] is True
        assert res["floored_rwa_cents"] == expected_floor * 10_000
    else:
        assert res["output_floor_applied"] is False
        assert res["effective_rwa_cents"] == 50_000_000


def test_cap155l_table_1aa_quartile_cliffs_exact() -> None:
    # Buffer = CCoB 2.5% + CCyB 0.5% + D-SIB bucket 1 (1.0%) = 4.0% = 4_000_000 on 100M RWA.
    # Quartiles of 4_000_000: Q1 <= 1_000_000, Q2 <= 2_000_000, Q3 <= 3_000_000, Q4 <= 4_000_000, above > 4_000_000.
    cases = [
        (0, "quartile_1", 0),
        (1_000_000, "quartile_1", 0),
        (1_000_001, "quartile_2", 20),
        (2_000_000, "quartile_2", 20),
        (2_000_001, "quartile_3", 40),
        (3_000_000, "quartile_3", 40),
        (3_000_001, "quartile_4", 60),
        (4_000_000, "quartile_4", 60),
        (4_000_001, "above_buffer_level", 100),
    ]
    for surplus, want_band, want_pct in cases:
        res = execute_tool(
            TOOL,
            _base(
                cet1_capital_cents=4_500_000 + surplus,
                at1_capital_cents=1_500_000,
                tier2_capital_cents=2_000_000,
                ccyb_bps=50,
                dsib_hla_bucket="bucket_1",
            ),
        )
        assert res["distribution_band"] == want_band, (surplus, res)
        assert res["max_distribution_pct"] == want_pct, (surplus, res)
        assert res["max_distributable_amount_cents"] == (1_000_000 * want_pct) // 100
        assert res["buffer_compliant"] is (want_pct == 100)


def test_cap155l_output_floor_binding_cliff() -> None:
    # In 2026 floor is 55% (5500 bps); standardized RWA 100M -> floored RWA = 55_000_000.
    for delta, want_binding, want_eff in [(-1, True, 55_000_000), (0, False, 55_000_000), (1, False, 55_000_001)]:
        res = execute_tool(
            TOOL,
            _base(
                assessment_date="2026-06-01",
                use_internal_models=True,
                actual_rwa_cents=55_000_000 + delta,
                standardized_rwa_cents=100_000_000,
            ),
        )
        assert res["floored_rwa_cents"] == 55_000_000
        assert res["output_floor_binding"] is want_binding
        assert res["effective_rwa_cents"] == want_eff


def test_cap155l_ccyb_boundaries_and_monotonicity() -> None:
    # CCyB 0 and 250 succeed; buffer_level rises by exactly 2500 tenth-bps.
    r0 = execute_tool(TOOL, _base(ccyb_bps=0))
    r250 = execute_tool(TOOL, _base(ccyb_bps=250))
    assert r0["effective_ccyb_bps"] == 0
    assert r250["effective_ccyb_bps"] == 250
    assert r250["buffer_level_tenth_bps"] - r0["buffer_level_tenth_bps"] == 2500

    # Raising CET1 weakly increases max_distribution_pct and preserves compliance.
    prev_pct = 0
    prev_ok = False
    for cet1 in [4_000_000, 4_500_000, 5_500_000, 6_500_000, 7_500_000, 8_500_000]:
        res = execute_tool(
            TOOL,
            _base(cet1_capital_cents=cet1, at1_capital_cents=1_500_000, tier2_capital_cents=2_000_000, ccyb_bps=50),
        )
        assert res["max_distribution_pct"] >= prev_pct
        if prev_ok:
            assert res["overall_compliant"] is True
        prev_pct = res["max_distribution_pct"]
        prev_ok = res["overall_compliant"]

    # Raising distributable_profit_cents weakly increases max_distributable_amount_cents.
    low_p = execute_tool(TOOL, _base(cet1_capital_cents=6_000_000, distributable_profit_cents=1_000_000))
    high_p = execute_tool(TOOL, _base(cet1_capital_cents=6_000_000, distributable_profit_cents=2_000_000))
    assert high_p["max_distributable_amount_cents"] >= low_p["max_distributable_amount_cents"]


def test_cap155l_http_422_rejects_bad_inputs() -> None:
    RATE_LIMITER.configure(limit_rpm=None)
    client = TestClient(app)
    bad_cases: list[tuple[dict[str, Any], str | tuple[str, ...]]] = [
        (_base(assessment_date="2014-12-31"), "2015-01-01"),
        (_base(assessment_date="2026-02-29"), ("day is out of range", "1..28")),
        (_base(assessment_date="2026-1-1"), "YYYY-MM-DD"),
        (_base(assessment_date=" 2026-06-01"), "assessment_date"),
        (_base(assessment_date="2026-06-01 "), "assessment_date"),
        (_base(assessment_date="1899-12-31"), "1900..2100"),
        (_base(assessment_date="2101-01-01"), "1900..2100"),
        (_base(actual_rwa_cents=0), "actual_rwa_cents"),
        (_base(actual_rwa_cents=MAX_AMOUNT_CENTS + 1), "actual_rwa_cents"),
        (_base(cet1_capital_cents=-1), "cet1_capital_cents"),
        (_base(cet1_capital_cents=MAX_AMOUNT_CENTS + 1), "cet1_capital_cents"),
        (_base(at1_capital_cents=-1), "at1_capital_cents"),
        (_base(at1_capital_cents=MAX_AMOUNT_CENTS + 1), "at1_capital_cents"),
        (_base(tier2_capital_cents=-1), "tier2_capital_cents"),
        (_base(tier2_capital_cents=MAX_AMOUNT_CENTS + 1), "tier2_capital_cents"),
        (_base(standardized_rwa_cents=-1), "standardized_rwa_cents"),
        (_base(standardized_rwa_cents=MAX_AMOUNT_CENTS + 1), "standardized_rwa_cents"),
        (_base(distributable_profit_cents=-1), "distributable_profit_cents"),
        (_base(distributable_profit_cents=MAX_AMOUNT_CENTS + 1), "distributable_profit_cents"),
        (_base(use_internal_models=True, standardized_rwa_cents=0), "standardized_rwa_cents"),
        (_base(ccyb_bps=MAX_CCYB_BPS + 1), "ccyb_bps"),
        (_base(ccyb_bps=-1), "ccyb_bps"),
        (_base(ccyb_bps=0, ccyb_tenth_bps=-1), "ccyb_tenth_bps"),
        (_base(ccyb_bps=0, ccyb_tenth_bps=MAX_CCYB_TENTH_BPS + 1), "ccyb_tenth_bps"),
        (_base(ccyb_bps=0, ccyb_tenth_bps=True), "ccyb_tenth_bps"),
        (_base(ccyb_bps=0, ccyb_tenth_bps=62.5), "ccyb_tenth_bps"),
        (_base(ccyb_bps=0, ccyb_tenth_bps=None), "null"),
        (_base(ccyb_bps=50, ccyb_tenth_bps=625), "ccyb_bps * 10"),
        (_base(cet1_capital_cents=True), "cet1_capital_cents"),
        (_base(cet1_capital_cents=1.5), "cet1_capital_cents"),
        (_base(cet1_capital_cents="100"), "cet1_capital_cents"),
        (_base(use_internal_models=1), "use_internal_models"),
        (_base(use_internal_models="true"), "use_internal_models"),
        (_base(gsib_hla_bucket="bucket_6"), "gsib_hla_bucket"),
        (_base(dsib_hla_bucket="invalid"), "dsib_hla_bucket"),
        (_base(unexpected_key=1), "Unknown argument"),
        (_base(ccyb_bps=None), "null"),
    ]
    missing_fields = [
        "assessment_date",
        "cet1_capital_cents",
        "at1_capital_cents",
        "tier2_capital_cents",
        "actual_rwa_cents",
        "use_internal_models",
        "standardized_rwa_cents",
        "ccyb_bps",
        "gsib_hla_bucket",
        "dsib_hla_bucket",
    ]
    for field in missing_fields:
        dropped = _base()
        dropped.pop(field)
        bad_cases.append((dropped, field))

    try:
        for bad_payload, needle in bad_cases:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
            assert resp.status_code == 422, (bad_payload, resp.status_code, resp.text)
            detail = str(resp.json().get("detail", ""))
            expected = (needle,) if isinstance(needle, str) else needle
            assert any(n in detail for n in expected), (bad_payload, needle, detail)
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
