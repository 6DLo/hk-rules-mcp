"""Tier 2 boundary sweeps, ?packs=securities discovery, and HTTP 422 tests for Cap. 571 s.103 & Cap. 32 Sch. 17."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap571_s103_offers_investments_prospectus.json"


def _auth_base(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "evaluation_mode": "s103_authorization_check",
        "assessment_date": "2026-06-01",
        "product_type": "shares_or_debentures",
        "exemption_basis": "none",
        "intended_public_in_hk": True,
        "continuing_offence_days": 0,
    }
    base.update(overrides)
    return base


def _sch17_base(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "evaluation_mode": "sch17_safe_harbour_check",
        "assessment_date": "2026-06-01",
        "offer_date": "2026-06-01",
        "product_type": "shares_or_debentures",
        "prior_12m_same_class_offerees": 0,
        "current_non_pi_offerees": 51,
        "all_offerees_are_pi": False,
        "min_denomination_cents": 49999999,
        "prior_12m_same_class_consideration_cents": 0,
        "current_offer_consideration_cents": 500000001,
        "has_eighteenth_sch_part3_warning": True,
        "continuing_offence_days": 0,
    }
    base.update(overrides)
    return base


def _penalty_base(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "evaluation_mode": "penalty_ceiling_calc",
        "assessment_date": "2026-06-01",
        "conviction_track": "indictment",
        "continuing_offence_days": 0,
    }
    base.update(overrides)
    return base


def test_cap571_s103_securities_pack_and_vectors() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        sec_resp = client.post(
            "/mcp?packs=securities",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_cap571_s103_offers_prospectus_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_cap571_s103_offers_prospectus_eval" in manifest_sec["tools"]

        suite = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        assert len(suite["vectors"]) >= 12
        ids = [v["id"] for v in suite["vectors"]]
        assert len(ids) == len(set(ids))
        for vec in suite["vectors"]:
            res = execute_tool(vec["tool"], vec["input"])
            assert res["ok"] is True, vec["id"]
            assert (
                res["fact_provenance"][0]["file"]
                == "facts/cap571_s103_offers_investments_prospectus.json"
            )
            for key, expected in vec["expect"].items():
                assert res[key] == expected, f"{vec['id']}: {key}={res[key]!r} != {expected!r}"
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_cap571_s103_exemption_matrix_and_penalty_sweeps() -> None:
    for product in (
        "shares_or_debentures",
        "collective_investment_scheme",
        "structured_product",
        "regulated_investment_agreement",
    ):
        r_auth = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _auth_base(product_type=product, exemption_basis="sfc_authorized_s105"),
        )
        assert r_auth["s103_exempt_or_authorized"] is True
        assert r_auth["offence_committed"] is False

        r_pi = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _auth_base(product_type=product, exemption_basis="pi_only_s103_3_k"),
        )
        assert r_pi["s103_exempt_or_authorized"] is True
        assert r_pi["offence_committed"] is False

        r_out = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _auth_base(product_type=product, exemption_basis="outside_hk_only_s103_3_j"),
        )
        assert r_out["s103_exempt_or_authorized"] is True
        assert r_out["offence_committed"] is False

        r_int = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _auth_base(product_type=product, exemption_basis="licensed_intermediary_s103_2_a"),
        )
        expect_int = product == "shares_or_debentures"
        assert r_int["s103_exempt_or_authorized"] is expect_int
        assert r_int["offence_committed"] is (not expect_int)

    # Monotonicity sweep on penalty days
    prev_ind = 0
    prev_sum = 0
    for days in (0, 1, 7, 30, 365):
        r_ind = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _penalty_base(conviction_track="indictment", continuing_offence_days=days),
        )
        r_sum = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _penalty_base(conviction_track="summary", continuing_offence_days=days),
        )
        assert r_ind["selected_max_fine_cents"] == 50_000_000 + days * 2_000_000
        assert r_sum["selected_max_fine_cents"] == 10_000_000 + days * 1_000_000
        assert r_ind["selected_max_fine_cents"] > r_sum["selected_max_fine_cents"]
        assert r_ind["selected_max_fine_cents"] >= prev_ind
        assert r_sum["selected_max_fine_cents"] >= prev_sum
        prev_ind = r_ind["selected_max_fine_cents"]
        prev_sum = r_sum["selected_max_fine_cents"]


def test_cap32_sch17_threshold_sweeps() -> None:
    # 50-offeree boundary (0 excluded; threshold - 1 / threshold / threshold + 1)
    for total, ok in ((0, False), (1, True), (49, True), (50, True), (51, False)):
        r = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _sch17_base(
                prior_12m_same_class_offerees=0 if total <= 1 else 20,
                current_non_pi_offerees=total if total <= 1 else total - 20,
                min_denomination_cents=0,
                current_offer_consideration_cents=0,
            ),
        )
        assert ("max_50_offerees_s2" in r["matched_sch17_harbours"]) is ok
        assert r["prospectus_exempt"] is ok
        assert "hk_pi_private_placement_eval" in r["scope_note"]

    # HK$500,000 minimum denomination boundary
    for denom, ok in ((49_999_999, False), (50_000_000, True), (50_000_001, True)):
        r = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _sch17_base(min_denomination_cents=denom),
        )
        assert ("min_500k_denomination_s4" in r["matched_sch17_harbours"]) is ok
        assert r["prospectus_exempt"] is ok

    # HK$5,000,000 total consideration boundary (0 excluded)
    for amount, ok in ((0, False), (499_999_999, True), (500_000_000, True), (500_000_001, False)):
        r = execute_tool(
            "hk_cap571_s103_offers_prospectus_eval",
            _sch17_base(
                prior_12m_same_class_consideration_cents=0,
                current_offer_consideration_cents=amount,
            ),
        )
        assert ("max_5m_consideration_s3" in r["matched_sch17_harbours"]) is ok
        assert r["prospectus_exempt"] is ok

    # 2004-12-03 statutory cutoff boundary
    r_before = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            assessment_date="2004-12-03",
            offer_date="2004-12-02",
            current_non_pi_offerees=10,
        ),
    )
    assert r_before["sch17_regime_active"] is False
    assert r_before["offence_committed"] is False
    assert r_before["indictment_max_fine_cents"] == 0
    assert "Cap. 571 s.103(2)(ga)" not in r_before["statutory_refs"]
    assert r_before["outcome_code"] == "sch17_before_2004_12_03"

    r_before_pi = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            assessment_date="2004-12-03",
            offer_date="2004-12-02",
            all_offerees_are_pi=True,
            current_non_pi_offerees=0,
        ),
    )
    assert r_before_pi["offence_committed"] is False
    assert r_before_pi["indictment_max_fine_cents"] == 0
    assert "Cap. 571 s.103(2)(ga)" not in r_before_pi["statutory_refs"]

    r_sp_on_cutoff = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _auth_base(
            assessment_date="2011-05-13",
            product_type="structured_product",
            exemption_basis="pi_only_s103_3_k",
        ),
    )
    assert r_sp_on_cutoff["s103_exempt_or_authorized"] is True
    assert r_sp_on_cutoff["offence_committed"] is False

    r_on = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            assessment_date="2004-12-03",
            offer_date="2004-12-03",
            current_non_pi_offerees=10,
        ),
    )
    assert r_on["sch17_regime_active"] is True
    assert r_on["prospectus_exempt"] is True

    # Non-PI warning omission blocks capped harbours, but PI-only s.1 bypasses warning
    r_no_warn = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(current_non_pi_offerees=10, has_eighteenth_sch_part3_warning=False),
    )
    assert r_no_warn["outcome_code"] == "sch17_warning_statement_missing"
    assert r_no_warn["offence_committed"] is True

    r_pi_no_warn = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            current_non_pi_offerees=0,
            all_offerees_are_pi=True,
            has_eighteenth_sch_part3_warning=False,
        ),
    )
    assert r_pi_no_warn["matched_sch17_harbours"] == ["pi_only_s1"]
    assert r_pi_no_warn["offence_committed"] is False

    # PI-only with warning and s.2/s.3/s.4 thresholds all met must still ONLY emit pi_only_s1
    r_pi_with_warn = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            prior_12m_same_class_offerees=10,
            current_non_pi_offerees=0,
            all_offerees_are_pi=True,
            min_denomination_cents=50_000_000,
            prior_12m_same_class_consideration_cents=0,
            current_offer_consideration_cents=100_000_000,
            has_eighteenth_sch_part3_warning=True,
        ),
    )
    assert r_pi_with_warn["matched_sch17_harbours"] == ["pi_only_s1"]
    assert "Cap. 32 Sch. 18 Pt. 3" not in r_pi_with_warn["statutory_refs"]
    assert r_pi_with_warn["offence_committed"] is False

    # Degenerate zero-current non-PI offer must not match s.2/s.3 via prior 12m counts alone
    r_zero_current = execute_tool(
        "hk_cap571_s103_offers_prospectus_eval",
        _sch17_base(
            prior_12m_same_class_offerees=10,
            current_non_pi_offerees=0,
            all_offerees_are_pi=False,
            min_denomination_cents=0,
            prior_12m_same_class_consideration_cents=100,
            current_offer_consideration_cents=0,
            has_eighteenth_sch_part3_warning=True,
        ),
    )
    assert r_zero_current["matched_sch17_harbours"] == []
    assert r_zero_current["prospectus_exempt"] is False
    assert r_zero_current["outcome_code"] == "sch17_no_harbour_matched"


def test_cap571_s103_rest_422_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=200)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        bad_cases: list[tuple[dict[str, object], str | tuple[str, ...]]] = [
            # Unknown mode
            ({"evaluation_mode": "invalid_mode", "assessment_date": "2026-06-01"}, "evaluation_mode"),
            # Additional unknown property
            (_penalty_base(extra_field=1), "Unexpected additional properties"),
            # Cross-mode foreign field rejected
            (_penalty_base(product_type="shares_or_debentures"), "not permitted in evaluation_mode"),
            (_auth_base(min_denomination_cents=50000000), "not permitted in evaluation_mode"),
            (_sch17_base(conviction_track="summary"), "not permitted in evaluation_mode"),
            # Missing required active field (zero silent defaults)
            (
                {
                    "evaluation_mode": "penalty_ceiling_calc",
                    "assessment_date": "2026-06-01",
                    "conviction_track": "summary",
                },
                "Missing required fields",
            ),
            (
                {
                    "evaluation_mode": "s103_authorization_check",
                    "assessment_date": "2026-06-01",
                    "product_type": "shares_or_debentures",
                    "exemption_basis": "none",
                    "continuing_offence_days": 0,
                },
                "Missing required fields",
            ),
            # Pre-commencement assessment_date & offer_date
            (_penalty_base(assessment_date="2003-03-31"), "predates Cap. 571 s.103"),
            (_sch17_base(offer_date="2003-03-31"), "predates Cap. 571 s.103"),
            # Pre-2011-05-13 structured_product rejected in both modes
            (
                _auth_base(assessment_date="2011-05-12", product_type="structured_product"),
                "2011-05-13",
            ),
            (
                _sch17_base(
                    assessment_date="2011-05-13",
                    offer_date="2011-05-12",
                    product_type="structured_product",
                ),
                "2011-05-13",
            ),
            # Chronological violation: offer_date > assessment_date
            (
                _sch17_base(assessment_date="2026-05-01", offer_date="2026-05-02"),
                "must not be later than assessment_date",
            ),
            # Whitespace-padded dates (ASCII and NBSP)
            (_penalty_base(assessment_date=" 2026-06-01"), "whitespace"),
            (_penalty_base(assessment_date="2026-06-01\u00a0"), "whitespace"),
            (_sch17_base(offer_date="2026-06-01\t"), "whitespace"),
            # Contradictory PI flag vs non-PI offeree count
            (
                _sch17_base(all_offerees_are_pi=True, current_non_pi_offerees=1),
                "all_offerees_are_pi=True requires current_non_pi_offerees=0",
            ),
            # Negative integer & bool-as-int
            (_penalty_base(continuing_offence_days=-1), "continuing_offence_days"),
            (_penalty_base(continuing_offence_days=True), "continuing_offence_days"),
            # Non-boolean passed to bool field
            (_auth_base(intended_public_in_hk="true"), "intended_public_in_hk"),
            # Missing required fields in sch17_safe_harbour_check
            (
                {k: v for k, v in _sch17_base().items() if k != "has_eighteenth_sch_part3_warning"},
                "Missing required fields",
            ),
            (
                {k: v for k, v in _sch17_base().items() if k != "offer_date"},
                "Missing required fields",
            ),
            (
                {k: v for k, v in _sch17_base().items() if k != "prior_12m_same_class_consideration_cents"},
                "Missing required fields",
            ),
            # JSON null passed to required fields
            (_penalty_base(assessment_date=None), "assessment_date"),
            (_penalty_base(continuing_offence_days=None), "continuing_offence_days"),
            (_auth_base(intended_public_in_hk=None), "intended_public_in_hk"),
            (_sch17_base(offer_date=None), "offer_date"),
            # Floats (1.0 / 1.5) passed to integer fields
            (_penalty_base(continuing_offence_days=1.0), "continuing_offence_days"),
            (_penalty_base(continuing_offence_days=1.5), "continuing_offence_days"),
            (_sch17_base(current_non_pi_offerees=1.0), "current_non_pi_offerees"),
            (_sch17_base(min_denomination_cents=50000000.5), "min_denomination_cents"),
            # Invalid calendar date (Python 3.12 + 3.14 compatible)
            (_penalty_base(assessment_date="2026-02-30"), ("day is out of range", "range 1..")),
            (_sch17_base(offer_date="2026-02-30"), ("day is out of range", "range 1..")),
            # Negative and bool inputs on sch17 numeric fields
            (_sch17_base(prior_12m_same_class_offerees=-1), "prior_12m_same_class_offerees"),
            (_sch17_base(current_non_pi_offerees=True), "current_non_pi_offerees"),
            (_sch17_base(min_denomination_cents=-1), "min_denomination_cents"),
            (_sch17_base(prior_12m_same_class_consideration_cents=False), "prior_12m_same_class_consideration_cents"),
            (_sch17_base(current_offer_consideration_cents=-5), "current_offer_consideration_cents"),
        ]
        for payload, expected in bad_cases:
            resp = client.post("/v1/eval/hk_cap571_s103_offers_prospectus_eval", json=payload)
            assert resp.status_code == 422, (
                f"Expected 422 for {payload!r}, got {resp.status_code}: {resp.text}"
            )
            detail = str(resp.json().get("detail", ""))
            candidates = (expected,) if isinstance(expected, str) else expected
            assert any(s in detail for s in candidates), (
                f"Expected one of {candidates!r} in 422 detail for {payload!r}, got {detail!r}"
            )
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)
