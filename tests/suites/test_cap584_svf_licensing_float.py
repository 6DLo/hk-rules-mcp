"""Tier 2 boundary-swept tests for Cap. 584 SVF licensing, float safeguarding & HKMA AML/CFT CDD caps."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, app, execute_tool

ROOT = Path(__file__).resolve().parents[2]
TOOL = "hk_cap584_svf_eval"
FACT_NAME = "cap584_svf_licensing_float.json"
GUIDELINE_FACT_NAME = "hkma_svf_aml_guideline.json"
EFFECTIVE_DATE = "2016-11-13"
SCH8_MAX_CENTS = 100_000_000
SCH3_MIN_CAPITAL_CENTS = 2_500_000_000
RELOADABLE_STORED_CAP_CENTS = 300_000
NON_RELOADABLE_STORED_CAP_CENTS = 800_000
TX_CAP_CENTS = 2_500_000


def _eval(**kwargs: Any) -> dict[str, Any]:
    payload = {"assessment_date": EFFECTIVE_DATE, **kwargs}
    res = execute_tool(TOOL, payload)
    assert res["ok"] is True
    assert res["verification_tier"] == "tier2_boundary_swept"
    assert res["lean_theorems"] == []
    assert "Cap. 656" in res["statutory_basis"]
    assert [p["file"] for p in res["fact_provenance"]] == [
        f"facts/{FACT_NAME}",
        f"facts/{GUIDELINE_FACT_NAME}",
    ]
    return res


def test_pins_and_worked_vectors() -> None:
    statute_raw = (ROOT / "facts" / FACT_NAME).read_bytes()
    statute_pin = json.loads((ROOT / "facts" / "pins" / FACT_NAME).read_text(encoding="utf-8"))
    assert statute_pin["sha256"] == hashlib.sha256(statute_raw).hexdigest()
    assert statute_pin["bytes"] == len(statute_raw)
    assert statute_pin["upstream_url"] == "https://www.elegislation.gov.hk/hk/cap584"
    assert statute_pin["authority_class"] == "hksar_statute"
    assert statute_pin["content_kind"] == "clean_room_parameters"
    assert statute_pin["retrieved_date"] == "2026-12-25"

    gl_raw = (ROOT / "facts" / GUIDELINE_FACT_NAME).read_bytes()
    gl_pin = json.loads((ROOT / "facts" / "pins" / GUIDELINE_FACT_NAME).read_text(encoding="utf-8"))
    assert gl_pin["sha256"] == hashlib.sha256(gl_raw).hexdigest()
    assert gl_pin["bytes"] == len(gl_raw)
    assert gl_pin["upstream_url"] == "https://www.hkma.gov.hk/"
    assert gl_pin["authority_class"] == "hk_regulator_nonstatutory"
    assert gl_pin["content_kind"] == "clean_room_parameters"
    assert gl_pin["retrieved_date"] == "2026-12-25"

    vectors = json.loads((ROOT / "vectors" / "suites" / FACT_NAME).read_text(encoding="utf-8"))["vectors"]
    assert len(vectors) >= 9
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        assert vec["tool"] == TOOL
        res = execute_tool(TOOL, vec["input"])
        for key, expected in vec["expect"].items():
            assert res[key] == expected, f"{vec['id']}: {key}={res[key]!r} != {expected!r}"


@pytest.mark.parametrize(
    ("day", "in_force", "regime"),
    [
        ("2016-11-12", False, "pre_cap584_licensing_regime"),
        ("2016-11-13", True, "cap584_svf_regime_2016"),
        ("2016-11-14", True, "cap584_svf_regime_2016"),
    ],
)
def test_effective_date_cutoff_sweep(day: str, in_force: bool, regime: str) -> None:
    res = _eval(
        assessment_date=day,
        total_float_cents=SCH8_MAX_CENTS + 1,
        safeguarded_float_cents=0,
        paid_up_capital_cents=0,
    )
    assert res["in_force"] is in_force
    assert res["regime_applied"] == regime
    assert res["license_required"] is in_force
    assert res["is_exempt"] is (not in_force)
    assert res["cdd_applicable"] is in_force
    if not in_force:
        assert res["capital_floor_cents"] == 0
        assert res["required_safeguarded_cents"] == 0
        assert res["cdd_exemption_eligible"] is None


@pytest.mark.parametrize(
    ("float_cents", "eligible_scope", "expect_exempt"),
    [
        (SCH8_MAX_CENTS - 1, True, True),
        (SCH8_MAX_CENTS, True, True),
        (SCH8_MAX_CENTS + 1, True, False),
        (SCH8_MAX_CENTS - 1, False, False),
        (SCH8_MAX_CENTS, False, False),
        (SCH8_MAX_CENTS + 1, False, False),
    ],
)
def test_sch8_limited_float_boundary_sweep(
    float_cents: int, eligible_scope: bool, expect_exempt: bool
) -> None:
    res = _eval(
        is_sch8_limited_float_eligible=eligible_scope,
        total_float_cents=float_cents,
        safeguarded_float_cents=float_cents,
        paid_up_capital_cents=SCH3_MIN_CAPITAL_CENTS,
        max_stored_value_cents=RELOADABLE_STORED_CAP_CENTS + 1,
    )
    assert res["sch8_limited_float_exempt"] is expect_exempt
    assert res["is_exempt"] is expect_exempt
    assert res["license_required"] is (not expect_exempt)
    assert res["capital_floor_cents"] == (0 if expect_exempt else SCH3_MIN_CAPITAL_CENTS)
    assert res["cdd_applicable"] is (not expect_exempt)
    if expect_exempt:
        assert res["cdd_exemption_eligible"] is None
        assert res["cdd_trigger_reasons"] == []
    else:
        assert res["cdd_exemption_eligible"] is False
        assert res["cdd_trigger_reasons"] == ["stored_value_exceeds_cap"]


@pytest.mark.parametrize(
    ("float_cents", "expect_exempt"),
    [
        (SCH8_MAX_CENTS - 1, True),
        (SCH8_MAX_CENTS, True),
        (SCH8_MAX_CENTS + 1, False),
        (200_000_000, False),
    ],
)
def test_limited_network_float_cap_boundary_sweep(float_cents: int, expect_exempt: bool) -> None:
    res = _eval(
        is_limited_network=True,
        total_float_cents=float_cents,
        safeguarded_float_cents=0,
        paid_up_capital_cents=0,
        max_stored_value_cents=RELOADABLE_STORED_CAP_CENTS + 1,
    )
    assert res["limited_network_exempt"] is expect_exempt
    assert res["is_exempt"] is expect_exempt
    assert res["license_required"] is (not expect_exempt)
    assert res["required_safeguarded_cents"] == (0 if expect_exempt else float_cents)
    assert res["cdd_applicable"] is (not expect_exempt)
    if expect_exempt:
        assert res["exemption_reasons"] == ["limited_network"]
        assert res["cdd_exemption_eligible"] is None
        assert res["cdd_required"] is False
        assert res["cdd_trigger_reasons"] == []
    else:
        assert res["exemption_reasons"] == []
        assert res["overall_compliant"] is False
        assert res["float_safeguarding_shortfall_cents"] == float_cents
        assert res["cdd_exemption_eligible"] is False
        assert res["cdd_required"] is True


def test_single_purpose_excluded_skips_cdd_and_float_cap() -> None:
    res = _eval(
        is_single_purpose=True,
        total_float_cents=500_000_000,
        safeguarded_float_cents=0,
        paid_up_capital_cents=0,
        max_stored_value_cents=RELOADABLE_STORED_CAP_CENTS + 50_000,
    )
    assert res["is_exempt"] is True
    assert res["exemption_reasons"] == ["single_purpose"]
    assert res["license_required"] is False
    assert res["required_safeguarded_cents"] == 0
    assert res["cdd_applicable"] is False
    assert res["cdd_exemption_eligible"] is None
    assert res["cdd_required"] is False
    assert res["cdd_trigger_reasons"] == []
    assert res["overall_compliant"] is True


def test_exemptions_combine_without_masking() -> None:
    res = _eval(
        is_single_purpose=True,
        is_limited_network=True,
        is_sch8_limited_float_eligible=True,
        total_float_cents=SCH8_MAX_CENTS,
    )
    assert res["is_exempt"] is True
    assert res["exemption_reasons"] == ["single_purpose", "limited_network", "sch8_limited_float"]
    assert res["license_required"] is False
    assert res["overall_compliant"] is True
    assert res["cdd_applicable"] is False


@pytest.mark.parametrize(
    ("capital_cents", "compliant", "shortfall"),
    [
        (SCH3_MIN_CAPITAL_CENTS - 1, False, 1),
        (SCH3_MIN_CAPITAL_CENTS, True, 0),
        (SCH3_MIN_CAPITAL_CENTS + 1, True, 0),
    ],
)
def test_sch3_capital_floor_boundary_sweep(
    capital_cents: int, compliant: bool, shortfall: int
) -> None:
    res = _eval(
        total_float_cents=10_000,
        safeguarded_float_cents=10_000,
        paid_up_capital_cents=capital_cents,
    )
    assert res["capital_floor_cents"] == SCH3_MIN_CAPITAL_CENTS
    assert res["capital_compliant"] is compliant
    assert res["capital_shortfall_cents"] == shortfall
    assert res["overall_compliant"] is compliant


@pytest.mark.parametrize(
    ("safeguarded_cents", "compliant", "shortfall"),
    [
        (SCH8_MAX_CENTS, False, 1),
        (SCH8_MAX_CENTS + 1, True, 0),
        (SCH8_MAX_CENTS + 2, True, 0),
    ],
)
def test_float_safeguarding_boundary_sweep(
    safeguarded_cents: int, compliant: bool, shortfall: int
) -> None:
    total = SCH8_MAX_CENTS + 1
    res = _eval(
        total_float_cents=total,
        safeguarded_float_cents=safeguarded_cents,
        paid_up_capital_cents=SCH3_MIN_CAPITAL_CENTS,
    )
    assert res["float_safeguarding_ratio_bps"] == 10_000
    assert res["required_safeguarded_cents"] == total
    assert res["float_safeguarding_compliant"] is compliant
    assert res["float_safeguarding_shortfall_cents"] == shortfall
    assert res["overall_compliant"] is compliant


def test_shortfall_monotonicity() -> None:
    cap_shortfalls = [
        _eval(paid_up_capital_cents=c)["capital_shortfall_cents"]
        for c in (0, 1_000_000, SCH3_MIN_CAPITAL_CENTS - 1, SCH3_MIN_CAPITAL_CENTS, SCH3_MIN_CAPITAL_CENTS + 500)
    ]
    assert cap_shortfalls == sorted(cap_shortfalls, reverse=True)

    float_total = 500_000_000
    float_shortfalls = [
        _eval(total_float_cents=float_total, safeguarded_float_cents=s)["float_safeguarding_shortfall_cents"]
        for s in (0, 200_000_000, float_total - 1, float_total, float_total + 100)
    ]
    assert float_shortfalls == sorted(float_shortfalls, reverse=True)


@pytest.mark.parametrize(
    ("stored_cents", "expect_exempt"),
    [
        (RELOADABLE_STORED_CAP_CENTS - 1, True),
        (RELOADABLE_STORED_CAP_CENTS, True),
        (RELOADABLE_STORED_CAP_CENTS + 1, False),
    ],
)
def test_cdd_reloadable_device_boundary_sweep(stored_cents: int, expect_exempt: bool) -> None:
    res = _eval(
        svf_type="reloadable_device",
        max_stored_value_cents=stored_cents,
        annual_tx_cents=TX_CAP_CENTS + 10_000,
        single_tx_purchase_cents=TX_CAP_CENTS + 10_000,
    )
    assert res["cdd_applicable"] is True
    assert res["cdd_exemption_eligible"] is expect_exempt
    assert res["cdd_required"] is (not expect_exempt)
    assert res["cdd_annual_tx_cap_cents"] is None
    assert res["cdd_single_tx_purchase_cap_cents"] is None


@pytest.mark.parametrize(
    ("stored_cents", "annual_cents", "expect_reasons"),
    [
        (RELOADABLE_STORED_CAP_CENTS - 1, TX_CAP_CENTS - 1, []),
        (RELOADABLE_STORED_CAP_CENTS, TX_CAP_CENTS, []),
        (RELOADABLE_STORED_CAP_CENTS + 1, TX_CAP_CENTS, ["stored_value_exceeds_cap"]),
        (RELOADABLE_STORED_CAP_CENTS, TX_CAP_CENTS + 1, ["annual_tx_exceeds_cap"]),
        (
            RELOADABLE_STORED_CAP_CENTS + 1,
            TX_CAP_CENTS + 1,
            ["stored_value_exceeds_cap", "annual_tx_exceeds_cap"],
        ),
    ],
)
def test_cdd_reloadable_network_boundary_sweep(
    stored_cents: int, annual_cents: int, expect_reasons: list[str]
) -> None:
    res = _eval(
        svf_type="reloadable_network",
        max_stored_value_cents=stored_cents,
        annual_tx_cents=annual_cents,
        single_tx_purchase_cents=TX_CAP_CENTS + 10_000,
    )
    assert res["cdd_applicable"] is True
    assert res["cdd_trigger_reasons"] == expect_reasons
    assert res["cdd_exemption_eligible"] is (len(expect_reasons) == 0)
    assert res["cdd_required"] is (len(expect_reasons) > 0)


@pytest.mark.parametrize(
    ("stored_cents", "single_tx_cents", "expect_reasons"),
    [
        (NON_RELOADABLE_STORED_CAP_CENTS - 1, TX_CAP_CENTS - 1, []),
        (NON_RELOADABLE_STORED_CAP_CENTS, TX_CAP_CENTS, []),
        (NON_RELOADABLE_STORED_CAP_CENTS + 1, TX_CAP_CENTS, ["stored_value_exceeds_cap"]),
        (NON_RELOADABLE_STORED_CAP_CENTS, TX_CAP_CENTS + 1, ["single_tx_purchase_exceeds_cap"]),
        (
            NON_RELOADABLE_STORED_CAP_CENTS + 1,
            TX_CAP_CENTS + 1,
            ["stored_value_exceeds_cap", "single_tx_purchase_exceeds_cap"],
        ),
    ],
)
def test_cdd_non_reloadable_multi_tx_boundary_sweep(
    stored_cents: int, single_tx_cents: int, expect_reasons: list[str]
) -> None:
    res = _eval(
        svf_type="non_reloadable_multi_tx",
        max_stored_value_cents=stored_cents,
        single_tx_purchase_cents=single_tx_cents,
        annual_tx_cents=TX_CAP_CENTS + 10_000,
    )
    assert res["cdd_applicable"] is True
    assert res["cdd_trigger_reasons"] == expect_reasons
    assert res["cdd_exemption_eligible"] is (len(expect_reasons) == 0)
    assert res["cdd_required"] is (len(expect_reasons) > 0)


@pytest.mark.parametrize(
    "bad_payload",
    [
        {},
        {"assessment_date": "2016/11/13"},
        {"assessment_date": "1899-12-31"},
        {"assessment_date": "2101-01-01"},
        {"assessment_date": EFFECTIVE_DATE, "total_float_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "safeguarded_float_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "paid_up_capital_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "max_stored_value_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "annual_tx_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "single_tx_purchase_cents": -1},
        {"assessment_date": EFFECTIVE_DATE, "total_float_cents": True},
        {"assessment_date": EFFECTIVE_DATE, "svf_type": "unknown_type"},
        {"assessment_date": EFFECTIVE_DATE, "is_single_purpose": "yes"},
        {"assessment_date": EFFECTIVE_DATE, "unexpected_key": 1},
        {"assessment_date": EFFECTIVE_DATE, "total_float_cents": None},
    ],
)
def test_http_422_rejects_bad_inputs(bad_payload: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        execute_tool(TOOL, bad_payload)
    try:
        RATE_LIMITER.configure(limit_rpm=None)
        with TestClient(app) as client:
            resp = client.post(f"/v1/eval/{TOOL}", json=bad_payload)
            assert resp.status_code == 422
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
