"""Unit tests, boundary sweeps, clean-room checks, and HTTP 422 validation for Cap. 112 TP Docs & CbCR."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap112_transfer_pricing_docs.json"
FACT_PATH = REPO_ROOT / "facts" / "cap112_transfer_pricing_docs.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap112_transfer_pricing_docs.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap112_transfer_pricing_docs.py"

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


def test_cap112_tp_docs_vectors() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 8
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap112_transfer_pricing_docs.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"Vector {vec['id']} field {k}: got {res[k]!r}, expected {expected!r}"


def test_cap112_tp_docs_fact_pin_and_clean_room() -> None:
    raw = FACT_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["file"] == "facts/cap112_transfer_pricing_docs.json"
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap112"
    assert pin["bytes"] == len(raw)
    assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
    assert len(raw) <= 16_384

    fact_doc = json.loads(raw.decode("utf-8"))
    assert "covered_until" not in fact_doc
    assert "coverage_kind" not in fact_doc
    for s in _iter_json_strings(fact_doc):
        assert len(s) <= 300
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low

    vec_doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    for s in _iter_json_strings(vec_doc):
        low = s.lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low


def test_cap112_tp_docs_no_floats_or_subprocess() -> None:
    source = RULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal banned: {node.value!r}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            raise AssertionError("float() cast banned")
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [a.name for a in node.names]
            if isinstance(node, ast.ImportFrom) and node.module:
                names.append(node.module)
            assert "subprocess" not in names


def test_cap112_tp_docs_pack_discovery_and_cutoffs() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        acc_resp = client.post("/mcp?packs=accounting", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert acc_resp.status_code == 200
        acc_names = {t["name"] for t in acc_resp.json()["result"]["tools"]}
        assert "hk_cap112_tp_docs_eval" in acc_names

        for other_pack in ("statutes", "funds", "securities"):
            resp = client.post(f"/mcp?packs={other_pack}", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            assert resp.status_code == 200
            names = {t["name"] for t in resp.json()["result"]["tools"]}
            assert "hk_cap112_tp_docs_eval" not in names

        manifest = execute_tool("hk_rules_manifest", {"pack": "accounting"})
        assert "hk_cap112_tp_docs_eval" in manifest["tools"]
        cutoffs = manifest["active_statutory_cutoffs"]
        assert cutoffs["cap112_s58c_master_local_file_commencement"] == "2018-04-01"
        assert cutoffs["cap112_s58e_cbcr_commencement"] == "2018-01-01"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap112_tp_docs_date_cutoff_sweeps() -> None:
    base = {
        "total_revenue_cents": 60_000_000_000,
        "total_assets_cents": 50_000_000_000,
        "average_employees": 200,
        "property_transfers_cents": 25_000_000_000,
        "is_hk_upe": True,
        "prev_yr_consolidated_rev_hkd_cents": 680_000_000_000,
    }
    cases = [
        ("2017-12-31", "2018-12-30", False, False),
        ("2018-01-01", "2018-12-31", False, True),
        ("2018-03-31", "2019-03-30", False, True),
        ("2018-04-01", "2019-03-31", True, True),
    ]
    for start, end, exp_ml, exp_cbcr in cases:
        res = execute_tool(
            "hk_cap112_tp_docs_eval",
            {"period_start_date": start, "period_end_date": end, **base},
        )
        assert res["master_local_regime_in_force"] is exp_ml
        assert res["master_file_required"] is exp_ml
        assert res["cbcr_regime_in_force"] is exp_cbcr
        assert res["cbcr_in_scope"] is exp_cbcr
        assert res["arms_length_principle_still_applies"] is True


@pytest.mark.parametrize(
    ("field", "threshold", "cat_flag"),
    [
        ("property_transfers_cents", 22_000_000_000, "tx_property_exceeds"),
        ("financial_assets_cents", 11_000_000_000, "tx_financial_assets_exceeds"),
        ("intangibles_cents", 11_000_000_000, "tx_intangibles_exceeds"),
        ("other_transactions_cents", 4_400_000_000, "tx_other_exceeds"),
    ],
)
def test_cap112_tp_docs_tx_threshold_sweeps(field: str, threshold: int, cat_flag: str) -> None:
    base = {
        "period_start_date": "2025-04-01",
        "period_end_date": "2026-03-31",
        "total_revenue_cents": 50_000_000_000,
        "total_assets_cents": 40_000_000_000,
        "average_employees": 150,
    }
    for delta, expected in ((-1, False), (0, False), (1, True)):
        res = execute_tool("hk_cap112_tp_docs_eval", {**base, field: threshold + delta})
        assert res[cat_flag] is expected
        assert res["master_file_required"] is expected
        assert res["local_file_required"] is expected
        assert res["all_tx_categories_exempt"] is (not expected)


def test_cap112_tp_docs_size_threshold_sweeps() -> None:
    base = {
        "period_start_date": "2025-04-01",
        "period_end_date": "2026-03-31",
        "property_transfers_cents": 30_000_000_000,
    }
    # Revenue + Assets at boundary, employees above 100
    for rev_delta, assets_delta, emp_delta, exp_exempt in (
        (0, 0, 1, True),    # 2 met
        (1, 0, 1, False),   # 1 met
        (0, 1, 1, False),   # 1 met
        (1, 0, 0, True),    # 2 met
        (0, 1, 0, True),    # 2 met
        (-1, -1, -1, True), # 3 met
        (1, 1, 1, False),   # 0 met
    ):
        res = execute_tool(
            "hk_cap112_tp_docs_eval",
            {
                **base,
                "total_revenue_cents": 40_000_000_000 + rev_delta,
                "total_assets_cents": 30_000_000_000 + assets_delta,
                "average_employees": 100 + emp_delta,
            },
        )
        assert res["size_exemption_applied"] is exp_exempt
        assert res["master_file_required"] is (not exp_exempt)
        assert res["local_file_required"] is (not exp_exempt)


def test_cap112_tp_docs_cbcr_threshold_sweeps() -> None:
    base = {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31"}
    for delta, expected in ((-1, False), (0, True), (1, True)):
        hk = execute_tool(
            "hk_cap112_tp_docs_eval",
            {**base, "is_hk_upe": True, "prev_yr_consolidated_rev_hkd_cents": 680_000_000_000 + delta},
        )
        assert hk["cbcr_in_scope"] is expected
        assert hk["cbcr_hk_upe_filing_required"] is expected
        assert hk["cbcr_secondary_filing_check_required"] is False

        non_hk = execute_tool(
            "hk_cap112_tp_docs_eval",
            {**base, "is_hk_upe": False, "prev_yr_consolidated_rev_eur_cents": 75_000_000_000 + delta},
        )
        assert non_hk["cbcr_in_scope"] is expected
        assert non_hk["cbcr_hk_upe_filing_required"] is False
        assert non_hk["cbcr_secondary_filing_check_required"] is expected


def test_cap112_tp_docs_http_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    client = TestClient(app)
    bad_payloads = [
        {"period_start_date": "2025-04-01"},  # missing end date
        {"period_start_date": "2025-04-02", "period_end_date": "2025-04-01"},  # end < start
        {"period_start_date": "2025-02-29", "period_end_date": "2025-12-31"},  # invalid leap day
        {"period_start_date": "1899-12-31", "period_end_date": "1900-12-31"},  # year < 1900
        {"period_start_date": "2025-01-01", "period_end_date": "2101-01-01"},  # year > 2100
        {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31", "total_revenue_cents": -1},
        {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31", "average_employees": True},
        {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31", "is_hk_upe": "yes"},
        {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31", "property_transfers_cents": 1.5},
        {"period_start_date": "2025-01-01", "period_end_date": "2025-12-31", "average_employees": 10_000_001},
    ]
    try:
        for payload in bad_payloads:
            resp = client.post("/v1/eval/hk_cap112_tp_docs_eval", json=payload)
            assert resp.status_code == 422, f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
