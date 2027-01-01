"""Unit, boundary-sweep, clean-room provenance, and HTTP 422 tests for Cap. 571 licensing/CPT/RO."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool
from hk_rules_mcp.rules.cap571_sfc_licensing_cpt_ro import (
    CPT_FACT_FILE,
    FACT_FILE,
    PACK,
    S194_FIXED_CEILING_CENTS,
    TOOL,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTORS_PATH = REPO_ROOT / "vectors" / "suites" / "cap571_sfc_licensing_cpt_ro.json"
PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap571_sfc_licensing_cpt_ro.json"
CPT_PIN_PATH = REPO_ROOT / "facts" / "pins" / "cap571_sfc_cpt_guidelines.json"


def _base(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "evaluation_date": "2026-06-01",
        "regulated_activity_type": 1,
        "entity_type": "licensed_corporation",
        "has_sfc_licence_or_registration": True,
        "ro_count": 2,
        "executive_director_ro_count": 1,
        "unapproved_executive_director_count": 0,
        "hk_resident_ro_count": 1,
    }
    payload.update(overrides)
    return payload


def test_pack_and_split_fact_pin_integrity() -> None:
    assert PACK == "securities"
    for rel_file, pin_path, auth_class, url_prefix in (
        (FACT_FILE, PIN_PATH, "hksar_statute", "https://www.elegislation.gov.hk/"),
        (CPT_FACT_FILE, CPT_PIN_PATH, "hk_regulator_nonstatutory", "https://www.sfc.hk/"),
    ):
        fact_path = REPO_ROOT / rel_file
        raw = fact_path.read_bytes()
        assert b"\r" not in raw
        assert len(raw) <= 16_384
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
        assert pin["file"] == rel_file
        assert pin["authority_class"] == auth_class
        assert pin["content_kind"] == "clean_room_parameters"
        assert pin["upstream_url"].startswith(url_prefix)
        assert pin["sha256"] == hashlib.sha256(raw).hexdigest()
        assert pin["bytes"] == len(raw)

    res = execute_tool(TOOL, _base())
    prov_files = [p["file"] for p in res["fact_provenance"]]
    assert prov_files == [FACT_FILE, CPT_FACT_FILE]
    assert res["fact_provenance"][0]["authority_class"] == "hksar_statute"
    assert res["fact_provenance"][1]["authority_class"] == "hk_regulator_nonstatutory"


def test_vector_suite_passes() -> None:
    doc = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
    vectors = doc["vectors"]
    assert len(vectors) >= 12
    ids = [v["id"] for v in vectors]
    assert len(ids) == len(set(ids))
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(TOOL, vec["input"])
        for k, expected in vec["expect"].items():
            assert res[k] == expected, f"{vec['id']}: {k} expected {expected!r}, got {res[k]!r}"


def test_ra_commencement_boundaries() -> None:
    for ra in range(1, 10):
        pre = execute_tool(TOOL, _base(evaluation_date="2003-03-31", regulated_activity_type=ra))
        on = execute_tool(TOOL, _base(evaluation_date="2003-04-01", regulated_activity_type=ra))
        assert pre["ra_status"] == "not_yet_commenced"
        assert pre["penalty_gate_applicable"] is False
        assert on["ra_status"] == "commenced"
        assert on["penalty_gate_applicable"] is True
    assert execute_tool(TOOL, _base(evaluation_date="2011-05-31", regulated_activity_type=10))["ra_status"] == "not_yet_commenced"
    assert execute_tool(TOOL, _base(evaluation_date="2011-06-01", regulated_activity_type=10))["ra_status"] == "commenced"
    for ra in (11, 12):
        r = execute_tool(
            TOOL,
            _base(
                evaluation_date="2050-01-01",
                regulated_activity_type=ra,
                has_sfc_licence_or_registration=False,
                proposed_penalty_cents=5_000_000_000,
            ),
        )
        assert r["ra_status"] == "not_yet_commenced"
        assert r["ra_commencement_date"] is None
        assert r["s114_unlicensed_breach"] is False
        assert r["penalty_gate_applicable"] is False
        assert r["penalty_within_statutory_cap"] is True
        assert r["penalty_excess_cents"] == 0
        assert r["overall_compliant"] is True
    assert execute_tool(TOOL, _base(evaluation_date="2024-10-01", regulated_activity_type=13))["ra_status"] == "not_yet_commenced"
    assert execute_tool(TOOL, _base(evaluation_date="2024-10-02", regulated_activity_type=13))["ra_status"] == "commenced"
    assert execute_tool(TOOL, _base(evaluation_date="2024-10-03", regulated_activity_type=13))["ra_status"] == "commenced"


def test_ro_gate_threshold_sweeps() -> None:
    for ro, ed, hk, ok in ((0, 0, 0, False), (1, 1, 1, False), (2, 1, 1, True), (3, 1, 1, True)):
        r = execute_tool(TOOL, _base(ro_count=ro, executive_director_ro_count=ed, hk_resident_ro_count=hk))
        assert r["ro_all_gates_compliant"] is ok
    assert execute_tool(TOOL, _base(ro_count=2, executive_director_ro_count=0, hk_resident_ro_count=1))["ed_ro_ok"] is False
    assert execute_tool(TOOL, _base(ro_count=2, executive_director_ro_count=1, hk_resident_ro_count=1))["ed_ro_ok"] is True
    assert execute_tool(TOOL, _base(ro_count=2, executive_director_ro_count=2, hk_resident_ro_count=1))["ed_ro_ok"] is True
    assert execute_tool(TOOL, _base(unapproved_executive_director_count=0))["unapproved_ed_ok"] is True
    assert execute_tool(TOOL, _base(unapproved_executive_director_count=1))["unapproved_ed_ok"] is False
    r0 = execute_tool(TOOL, _base(ro_count=2, executive_director_ro_count=1, hk_resident_ro_count=0))
    assert r0["ro_statutory_s125_compliant"] is True
    assert r0["hk_resident_ro_ok"] is False
    assert r0["ro_all_gates_compliant"] is False


def test_s194_ceiling_threshold_and_monotonicity() -> None:
    prev = 0
    for profit in (0, 333_333_332, 333_333_333, 333_333_334, 500_000_000, 10_000_000_000):
        r = execute_tool(TOOL, _base(profit_gained_or_loss_avoided_cents=profit))
        ceil = r["statutory_penalty_ceiling_cents"]
        assert ceil >= S194_FIXED_CEILING_CENTS
        assert ceil >= 3 * profit
        assert ceil >= prev
        prev = ceil
        if 3 * profit > S194_FIXED_CEILING_CENTS:
            assert r["penalty_binding_limb"] == "three_times_profit_or_loss_avoided"
        else:
            assert r["penalty_binding_limb"] == "fixed_hkd_10m_floor"

    for pen, within, excess in (
        (999_999_999, True, 0),
        (1_000_000_000, True, 0),
        (1_000_000_001, False, 1),
    ):
        r = execute_tool(TOOL, _base(proposed_penalty_cents=pen))
        assert r["penalty_within_statutory_cap"] is within
        assert r["penalty_excess_cents"] == excess


def test_cpt_cutoff_and_subhour_sweeps() -> None:
    # Pre-2022 explicit competence groups (e.g. RA 1+4 pooled into 1 group -> 5h)
    pooled = execute_tool(
        TOOL,
        _base(
            evaluation_date="2021-12-31",
            individual_role="licensed_representative",
            licensed_ra_count=2,
            cpt_competence_group_count=1,
            cpt_total_hours_tenths=50,
        ),
    )
    assert pooled["cpt_regime"] == "pre_2022_per_competence_group"
    assert pooled["cpt_effective_competence_groups"] == 1
    assert pooled["cpt_group_count_inferred"] is False
    assert pooled["cpt_competence_group_warning"] is None
    assert pooled["verification_tier"] == "tier3_lean4_proved"
    assert pooled["cpt_compliant"] is True

    # Pre-2022 Type 7 alone excluded
    ra7 = execute_tool(
        TOOL,
        _base(
            evaluation_date="2021-12-31",
            regulated_activity_type=7,
            individual_role="licensed_representative",
            cpt_total_hours_tenths=0,
        ),
    )
    assert ra7["cpt_regime"] == "pre_2022_type7_excluded"
    assert ra7["cpt_effective_competence_groups"] == 0
    assert ra7["cpt_required_total_tenths"] == 0
    assert ra7["cpt_group_count_inferred"] is False
    assert ra7["verification_tier"] == "tier3_lean4_proved"
    assert ra7["cpt_compliant"] is True

    # Pre-2022 Type 7 with additional RAs infers (licensed_ra_count - 1) and steps down to Tier 1
    ra7_multi = execute_tool(
        TOOL,
        _base(
            evaluation_date="2021-12-31",
            regulated_activity_type=7,
            individual_role="licensed_representative",
            licensed_ra_count=3,
            cpt_total_hours_tenths=0,
        ),
    )
    assert ra7_multi["cpt_regime"] == "pre_2022_per_competence_group"
    assert ra7_multi["cpt_effective_competence_groups"] == 2
    assert ra7_multi["cpt_required_total_tenths"] == 100
    assert ra7_multi["cpt_group_count_inferred"] is True
    assert ra7_multi["cpt_competence_group_warning"] is not None
    assert ra7_multi["verification_tier"] == "tier1_official_vectors"
    assert ra7_multi["cpt_compliant"] is False

    # Uncommenced RA skips CPT gate (matching ss. 114/125/194)
    uncomm = execute_tool(
        TOOL,
        _base(
            evaluation_date="2026-12-26",
            regulated_activity_type=11,
            individual_role="responsible_officer",
            cpt_total_hours_tenths=0,
        ),
    )
    assert uncomm["cpt_regime"] == "not_applicable"
    assert uncomm["cpt_compliant"] is True
    assert uncomm["overall_compliant"] is True

    # Pre-2022 inferred multi-RA step-down to Tier 1 with warning
    for ra_cnt in (2, 5):
        r = execute_tool(
            TOOL,
            _base(
                evaluation_date="2021-12-31",
                individual_role="licensed_representative",
                licensed_ra_count=ra_cnt,
                cpt_total_hours_tenths=50 * ra_cnt - 1,
            ),
        )
        assert r["cpt_regime"] == "pre_2022_per_competence_group"
        assert r["cpt_group_count_inferred"] is True
        assert r["cpt_competence_group_warning"] is not None
        assert r["verification_tier"] == "tier1_official_vectors"
        assert r["cpt_required_total_tenths"] == 50 * ra_cnt
        assert r["cpt_total_shortfall_tenths"] == 1
        assert r["cpt_compliant"] is False

    # Post-2022 LR boundary: 99 / 100 / 101 tenths
    for tot, ok in ((99, False), (100, True), (101, True)):
        r = execute_tool(
            TOOL,
            _base(
                evaluation_date="2022-01-01",
                individual_role="licensed_representative",
                cpt_total_hours_tenths=tot,
                cpt_directly_relevant_hours_tenths=50,
                cpt_ethics_hours_tenths=20,
            ),
        )
        assert r["verification_tier"] == "tier3_lean4_proved"
        assert r["cpt_compliant"] is ok

    # Post-2022 RO boundary: 119 / 120 / 121 tenths and reg compliance 19 / 20
    for tot, reg, ok in ((119, 20, False), (120, 19, False), (120, 20, True), (121, 20, True)):
        r = execute_tool(
            TOOL,
            _base(
                evaluation_date="2026-06-01",
                individual_role="responsible_officer",
                cpt_total_hours_tenths=tot,
                cpt_directly_relevant_hours_tenths=50,
                cpt_ethics_hours_tenths=20,
                cpt_regulatory_compliance_hours_tenths=reg,
            ),
        )
        assert r["cpt_compliant"] is ok


@pytest.mark.parametrize(
    "bad_payload",
    [
        _base(evaluation_date="2026-02-30"),
        _base(evaluation_date=" 2026-06-01"),
        _base(evaluation_date="2026-06-01 "),
        _base(evaluation_date="2026-06-01\u00a0"),
        _base(evaluation_date="1899-12-31"),
        _base(evaluation_date="2101-01-01"),
        _base(evaluation_date=None),
        _base(regulated_activity_type=0),
        _base(regulated_activity_type=14),
        _base(regulated_activity_type=True),
        _base(entity_type="bank"),
        _base(individual_role="director"),
        _base(ro_count=-1),
        _base(ro_count=501),
        _base(ro_count=1, executive_director_ro_count=2),
        _base(ro_count=1, hk_resident_ro_count=2),
        _base(profit_gained_or_loss_avoided_cents=-1),
        _base(proposed_penalty_cents=100_000_000_000_001),
        _base(licensed_ra_count=0),
        _base(licensed_ra_count=14),
        _base(cpt_competence_group_count=-1),
        _base(cpt_competence_group_count=14),
        _base(cpt_competence_group_count=True),
        _base(cpt_competence_group_count=None),
        _base(cpt_total_hours_tenths=100, cpt_directly_relevant_hours_tenths=101),
        _base(cpt_total_hours_tenths=30, cpt_ethics_hours_tenths=20, cpt_regulatory_compliance_hours_tenths=11),
        _base(has_sfc_licence_or_registration="yes"),
        _base(extra_field="boom"),
    ],
)
def test_http_422_bad_inputs(bad_payload: dict[str, Any]) -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    try:
        client = TestClient(app)
        resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
        assert resp.status_code == 422, f"Expected 422 for {bad_payload}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
