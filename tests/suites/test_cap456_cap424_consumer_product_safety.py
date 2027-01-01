"""Unit tests, boundary sweeps, ?packs=statutes discovery & HTTP 422 checks for Cap. 456 / Cap. 424."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap456_cap424_consumer_product_safety.json"
FACTS_PATH = REPO_ROOT / "facts" / "cap456_cap424_consumer_product_safety.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap456_cap424_consumer_product_safety.json"
RULE_PATH = REPO_ROOT / "hk_rules_mcp" / "rules" / "cap456_cap424_consumer_product_safety.py"
TOOL = "hk_cap456_cap424_safety_eval"


def test_cap456_cap424_vectors_and_pin_integrity() -> None:
    raw_bytes = FACTS_PATH.read_bytes()
    pin = json.loads(PIN_PATH.read_text(encoding="utf-8"))
    assert pin["sha256"] == hashlib.sha256(raw_bytes).hexdigest()
    assert pin["bytes"] == len(raw_bytes)
    assert pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap456"

    facts = json.loads(raw_bytes.decode("utf-8"))
    assert "covered_until" not in facts
    assert "coverage_kind" not in facts

    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    seen_ids: set[str] = set()
    for vec in vectors:
        assert vec["id"] not in seen_ids
        seen_ids.add(vec["id"])
        assert vec["source_type"] == "clean_room_synthetic"
        res = execute_tool(vec["tool"], vec["input"])
        assert res["ok"] is True
        assert res["fact_provenance"][0]["file"] == "facts/cap456_cap424_consumer_product_safety.json"
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']}.{k}: got {res[k]!r}, expected {expected!r}"


def test_cap456_cap424_no_dead_fact_keys() -> None:
    facts = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    metadata_keys = {
        "dataset_id",
        "ordinance",
        "source_provider",
        "upstream_url",
        "secondary_urls",
        "retrieved_date",
    }
    source = RULE_PATH.read_text(encoding="utf-8")
    for key in facts:
        if key in metadata_keys:
            continue
        assert f'"{key}"' in source or f"'{key}'" in source, f"Dead fact key: {key!r}"


def test_cap456_cap424_statutes_pack_and_zero_floats() -> None:
    tree = ast.parse(RULE_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal banned in {RULE_PATH}: {node.value!r}")
        if isinstance(node, ast.Import):
            assert all(alias.name != "subprocess" for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module != "subprocess"

    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        stat_resp = client.post(
            "/mcp?packs=statutes",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert stat_resp.status_code == 200
        assert TOOL in {t["name"] for t in stat_resp.json()["result"]["tools"]}

        sec_resp = client.post(
            "/mcp?packs=securities",
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        assert sec_resp.status_code == 200
        assert TOOL not in {t["name"] for t in sec_resp.json()["result"]["tools"]}

        manifest = execute_tool("hk_rules_manifest", {"pack": "statutes"})
        assert TOOL in manifest["tools"]
        cutoffs = manifest["active_statutory_cutoffs"]
        assert cutoffs["cap424_commencement"] == "1993-07-01"
        assert cutoffs["cap456_commencement"] == "1995-10-20"
        assert cutoffs["cap456a_bilingual_warning_commencement"] == "1998-04-01"
        assert cutoffs["cap424b_labelling_commencement"] == "1998-04-01"
        assert cutoffs["cap424c_phthalates_labelling_commencement"] == "2014-07-01"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap456_cap424_commencement_boundary_sweeps() -> None:
    # Cap. 456: 1995-10-19 vs 1995-10-20
    pre456 = execute_tool(
        TOOL,
        {"assessment_date": "1995-10-19", "regime": "consumer_goods_cap456", "is_repeat_conviction": False, "has_safety_warning": False},
    )
    on456 = execute_tool(
        TOOL,
        {"assessment_date": "1995-10-20", "regime": "consumer_goods_cap456", "is_repeat_conviction": False, "has_safety_warning": False},
    )
    assert pre456["regime_in_force"] is False
    assert pre456["base_max_fine_cents"] == 0
    assert on456["regime_in_force"] is True
    assert on456["base_max_fine_cents"] == 10_000_000

    # Cap. 456A: 1998-03-31 vs 1998-04-01
    pre456a = execute_tool(
        TOOL,
        {
            "assessment_date": "1998-03-31",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": False,
            "warning_legible_conspicuous": True,
        },
    )
    on456a = execute_tool(
        TOOL,
        {
            "assessment_date": "1998-04-01",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": False,
            "warning_legible_conspicuous": True,
        },
    )
    assert pre456a["bilingual_regulation_in_force"] is False
    assert pre456a["overall_compliant"] is True
    assert on456a["bilingual_regulation_in_force"] is True
    assert on456a["bilingual_warning_compliant"] is False

    # Cap. 424B (1998-03-31 vs 1998-04-01): bilingual warnings & identification markings active before Cap. 424C
    pre424b = execute_tool(
        TOOL,
        {
            "assessment_date": "1998-03-31",
            "regime": "toy_cap424",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": False,
            "warning_legible_conspicuous": True,
            "has_identification_marking": False,
        },
    )
    on424b = execute_tool(
        TOOL,
        {
            "assessment_date": "1998-04-01",
            "regime": "toy_cap424",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": False,
            "warning_legible_conspicuous": True,
            "has_identification_marking": False,
        },
    )
    assert pre424b["bilingual_regulation_in_force"] is False
    assert pre424b["identification_marking_compliant"] is None
    assert pre424b["overall_compliant"] is True
    assert on424b["bilingual_regulation_in_force"] is True
    assert on424b["cap424c_in_force"] is False
    assert on424b["warning_section_cite"] == "Cap. 424B (repealed 2014-07-01)"
    assert on424b["bilingual_warning_compliant"] is False
    assert on424b["identification_section_cite"] == "Cap. 424B (repealed 2014-07-01)"
    assert on424b["identification_marking_compliant"] is False
    assert on424b["appeal_deadline_note"] is None

    # Cap. 424C: 2014-06-30 vs 2014-07-01 (phthalates + citation transition)
    pre424c = execute_tool(
        TOOL,
        {
            "assessment_date": "2014-06-30",
            "regime": "toy_cap424",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": True,
            "warning_legible_conspicuous": True,
            "has_identification_marking": True,
            "identification_has_hk_address": True,
            "plasticized_material_weight_mg": 1000,
            "class1_phthalate_weight_mg": 10,
        },
    )
    on424c = execute_tool(
        TOOL,
        {
            "assessment_date": "2014-07-01",
            "regime": "toy_cap424",
            "is_repeat_conviction": False,
            "has_safety_warning": True,
            "warning_has_english": True,
            "warning_has_chinese": True,
            "warning_legible_conspicuous": True,
            "has_identification_marking": True,
            "identification_has_hk_address": True,
            "plasticized_material_weight_mg": 1000,
            "class1_phthalate_weight_mg": 10,
        },
    )
    assert pre424c["cap424c_in_force"] is False
    assert pre424c["warning_section_cite"] == "Cap. 424B (repealed 2014-07-01)"
    assert pre424c["identification_section_cite"] == "Cap. 424B (repealed 2014-07-01)"
    assert pre424c["class1_phthalate_exceeds_cap"] is None
    assert on424c["cap424c_in_force"] is True
    assert on424c["warning_section_cite"] == "Cap. 424C s. 6"
    assert on424c["identification_section_cite"] == "Cap. 424C s. 5"
    assert on424c["class1_phthalate_exceeds_cap"] is True

    # Appeal deadline note emitted when a notice is active
    r_notice = execute_tool(
        TOOL,
        {
            "assessment_date": "2026-03-20",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": False,
            "notice_type": "prohibition_notice",
            "notice_date": "2026-03-02",
        },
    )
    assert r_notice["appeal_deadline_note"] is not None
    assert "Cap. 1 s. 71(1)(b)" in r_notice["appeal_deadline_note"]

    # Sunday rollover (2026-03-01 + 14d = 2026-03-15 Sun -> 2026-03-16 Mon)
    r_sun = execute_tool(
        TOOL,
        {
            "assessment_date": "2026-03-16",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": False,
            "notice_type": "prohibition_notice",
            "notice_date": "2026-03-01",
            "appeal_filing_date": "2026-03-16",
        },
    )
    assert r_sun["appeal_deadline"] == "2026-03-16"
    assert r_sun["appeal_timely"] is True
    assert r_sun["holiday_coverage_complete"] is True
    assert r_sun["verification_tier"] == "tier3_lean4_proved"

    # Christmas + Boxing Day + Sunday rollover (2026-12-11 + 14d = 2026-12-25 -> 2026-12-28 Mon)
    r_xmas = execute_tool(
        TOOL,
        {
            "assessment_date": "2026-12-28",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": False,
            "notice_type": "recall_notice",
            "notice_date": "2026-12-11",
            "appeal_filing_date": "2026-12-28",
        },
    )
    assert r_xmas["appeal_deadline"] == "2026-12-28"
    assert r_xmas["appeal_timely"] is True
    assert r_xmas["holiday_coverage_complete"] is True
    assert r_xmas["verification_tier"] == "tier3_lean4_proved"

    # Uncovered holiday years (2024 & 2028) step verification_tier down honestly
    for assess_d, notice_d, expected_dl in (
        ("2024-03-10", "2024-02-20", "2024-03-05"),
        ("2028-01-20", "2028-01-01", "2028-01-15"),
    ):
        r_unc = execute_tool(
            TOOL,
            {
                "assessment_date": assess_d,
                "regime": "consumer_goods_cap456",
                "is_repeat_conviction": False,
                "has_safety_warning": False,
                "notice_type": "notice_to_warn",
                "notice_date": notice_d,
            },
        )
        assert r_unc["appeal_deadline"] == expected_dl
        assert r_unc["holiday_coverage_complete"] is False
        assert r_unc["verification_tier"] == "tier1_official_vectors"


def test_cap456_cap424_phthalate_appeal_and_prohibition_cliffs() -> None:
    # 0.1% boundary: 99 / 100000 (below), 100 / 100000 (exact), 101 / 100000 (over)
    for w, exceeds in ((99, False), (100, False), (101, True)):
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-01-01",
                "regime": "toy_cap424",
                "is_repeat_conviction": False,
                "has_safety_warning": False,
                "plasticized_material_weight_mg": 100_000,
                "class1_phthalate_weight_mg": w,
            },
        )
        assert r["class1_phthalate_exceeds_cap"] is exceeds

    # 14-day appeal cliff: day 13 / 14 / 15 across year boundary
    for filing, timely in (("2026-01-08", True), ("2026-01-09", True), ("2026-01-10", False)):
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-01-15",
                "regime": "consumer_goods_cap456",
                "is_repeat_conviction": False,
                "has_safety_warning": False,
                "notice_type": "notice_to_warn",
                "notice_date": "2025-12-26",
                "appeal_filing_date": filing,
            },
        )
        assert r["appeal_deadline"] == "2026-01-09"
        assert r["appeal_timely"] is timely

    # 6-month prohibition cap cliff: 5 / 6 / 7
    for months, exceeds in ((5, False), (6, False), (7, True)):
        r = execute_tool(
            TOOL,
            {
                "assessment_date": "2026-07-01",
                "regime": "toy_cap424",
                "is_repeat_conviction": False,
                "has_safety_warning": False,
                "notice_type": "prohibition_notice",
                "notice_date": "2026-07-01",
                "prohibition_duration_months": months,
            },
        )
        assert r["prohibition_exceeds_6m_cap"] is exceeds

    # Pre-commencement notice under Cap. 456 (notice_date 1994-01-01 < 1995-10-20, assessment 1996-01-01)
    pre_notice = execute_tool(
        TOOL,
        {
            "assessment_date": "1996-01-01",
            "regime": "consumer_goods_cap456",
            "is_repeat_conviction": False,
            "has_safety_warning": False,
            "notice_type": "prohibition_notice",
            "notice_date": "1994-01-01",
            "appeal_filing_date": "1994-01-10",
            "prohibition_duration_months": 8,
        },
    )
    assert pre_notice["regime_in_force"] is True
    assert pre_notice["notice_section_cite"] is None
    assert pre_notice["appeal_section_cite"] is None
    assert pre_notice["appeal_deadline"] is None
    assert pre_notice["appeal_timely"] is None
    assert pre_notice["prohibition_exceeds_6m_cap"] is None
    assert pre_notice["breaches_detected"] == []
    assert pre_notice["overall_compliant"] is True


@pytest.mark.parametrize(
    ("bad_payload", "expected_substr"),
    [
        ({"regime": "consumer_goods_cap456", "is_repeat_conviction": False, "has_safety_warning": False}, "assessment_date"),
        ({"assessment_date": "2026-01-01", "is_repeat_conviction": False, "has_safety_warning": False}, "regime"),
        ({"assessment_date": "2026-01-01", "regime": "consumer_goods_cap456", "has_safety_warning": False}, "is_repeat_conviction"),
        ({"assessment_date": "2026-01-01", "regime": "consumer_goods_cap456", "is_repeat_conviction": False}, "has_safety_warning"),
        ({"assessment_date": "1993-06-30", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "1993-07-01"),
        ({"assessment_date": "2100-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "2099-12-31"),
        ({"assessment_date": " 2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "whitespace"),
        ({"assessment_date": "2026-01-01 ", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "whitespace"),
        ({"assessment_date": "2026-01-01\n", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "whitespace"),
        ({"assessment_date": "2026-1-1", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, "YYYY-MM-DD"),
        ({"assessment_date": "2025-02-29", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False}, ("day is out of range", "range 1..28")),
        ({"assessment_date": "2026-01-01", "regime": "bogus", "is_repeat_conviction": False, "has_safety_warning": False}, "regime"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": True}, "warning_has_english"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": True, "warning_has_english": True}, "warning_has_chinese"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": True, "warning_has_english": True, "warning_has_chinese": True}, "warning_legible_conspicuous"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "warning_has_english": True}, "has_safety_warning is false"),
        ({"assessment_date": "2026-01-01", "regime": "consumer_goods_cap456", "is_repeat_conviction": False, "has_safety_warning": False, "class1_phthalate_weight_mg": 10}, "Cap. 424C"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "has_identification_marking": True}, "identification_has_hk_address"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "has_identification_marking": False, "identification_has_hk_address": False}, "invalid when has_identification_marking is false"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "identification_has_hk_address": True}, "requires 'has_identification_marking'"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "child_under_4_designated_product": True}, "childrens_product_cap424"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "class1_phthalate_weight_mg": 10}, "plasticized_material_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "childrens_product_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 1000, "class1_phthalate_weight_mg": 1}, "child_under_4_designated_product"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 1000, "class2_phthalate_weight_mg": 1}, "can_be_mouthed"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 100, "class1_phthalate_weight_mg": 101}, "cannot exceed"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 100, "class2_phthalate_weight_mg": 101, "can_be_mouthed": True}, "cannot exceed"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "continuing_offence_days": -1}, "continuing_offence_days"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "continuing_offence_days": True}, "continuing_offence_days"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice"}, "notice_date"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_date": "2026-01-01"}, "notice_type is 'none'"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice", "notice_date": "2026-01-02"}, "cannot be after assessment_date"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice", "notice_date": "2026-01-05", "appeal_filing_date": "2026-01-04"}, "cannot precede notice_date"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice", "notice_date": "2026-01-05", "prohibition_duration_months": 3}, "prohibition_notice"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_date": None}, "cannot be null"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "extra_field": 1}, "Unknown argument"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 0}, "plasticized_material_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": -1}, "plasticized_material_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 1_000_000_001}, "plasticized_material_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 100, "class1_phthalate_weight_mg": -1}, "class1_phthalate_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 100, "class1_phthalate_weight_mg": 60, "class2_phthalate_weight_mg": 50, "can_be_mouthed": True}, "Combined class1_phthalate_weight_mg and class2_phthalate_weight_mg"),
        ({"assessment_date": "2026-01-01", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "continuing_offence_days": 36_501}, "continuing_offence_days"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "prohibition_notice", "notice_date": "2026-01-05", "prohibition_duration_months": 0}, "prohibition_duration_months"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "prohibition_notice", "notice_date": "2026-01-05", "prohibition_duration_months": 13}, "prohibition_duration_months"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice", "notice_date": "2026-01-05", "appeal_filing_date": "2026-01-11"}, "cannot be after assessment_date"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "recall_notice", "notice_date": "2025-02-29"}, ("day is out of range", "range 1..28")),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "notice_type": "bogus_notice", "notice_date": "2026-01-05"}, "notice_type"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": "yes", "has_safety_warning": False}, "is_repeat_conviction"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": 1}, "has_safety_warning"),
        ({"assessment_date": "2026-01-10", "regime": "toy_cap424", "is_repeat_conviction": False, "has_safety_warning": False, "plasticized_material_weight_mg": 1000, "class2_phthalate_weight_mg": 1, "can_be_mouthed": "true"}, "can_be_mouthed"),
    ],
)
def test_cap456_cap424_http_422_bad_inputs(bad_payload: dict[str, object], expected_substr: str | tuple[str, ...]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload!r}, got {resp.status_code}: {resp.text}"
        detail = resp.json()["detail"]
        if isinstance(expected_substr, tuple):
            assert any(s in detail for s in expected_substr), (
                f"Expected one of {expected_substr!r} in detail {detail!r}"
            )
        else:
            assert expected_substr in detail, (
                f"Expected {expected_substr!r} in detail {detail!r}"
            )
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
