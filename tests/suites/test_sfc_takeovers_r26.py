"""Tier 2 single-share boundary sweeps, Note 11 resets, 2001-10-19 cutoff, and HTTP 422 tests for SFC Takeovers Rule 26.1."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from fastapi.testclient import TestClient

from hk_rules_mcp.mcp_server import RATE_LIMITER, TELEMETRY, app, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]


def _iter_json_strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, dict):
        out: list[str] = []
        for k, v in node.items():
            if isinstance(k, str):
                out.append(k)
            out.extend(_iter_json_strings(v))
        return out
    if isinstance(node, list):
        out = []
        for item in node:
            out.extend(_iter_json_strings(item))
        return out
    return []


def test_sfc_takeovers_r26_zero_float_ast_pin_integrity_and_vector_suite() -> None:
    rule_py = REPO_ROOT / "hk_rules_mcp" / "rules" / "sfc_takeovers_r26.py"
    tree = ast.parse(rule_py.read_text(encoding="utf-8"), filename=str(rule_py))
    float_constants = [
        node for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, float)
    ]
    float_names = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == "float"]
    assert len(float_constants) == 0, f"Found float constants: {float_constants}"
    assert len(float_names) == 0, f"Found float identifiers: {float_names}"

    fact_path = REPO_ROOT / "facts" / "sfc_takeovers_r26.json"
    pin_path = REPO_ROOT / "facts" / "pins" / "sfc_takeovers_r26.json"
    vec_path = REPO_ROOT / "vectors" / "suites" / "sfc_takeovers_r26.json"

    fact_raw = fact_path.read_bytes()
    pin_doc = json.loads(pin_path.read_text(encoding="utf-8"))
    assert pin_doc["file"] == "facts/sfc_takeovers_r26.json"
    assert pin_doc["upstream_url"] == "https://www.sfc.hk/en/Regulatory-functions/Corporates/Takeovers-and-mergers"
    assert pin_doc["authority_class"] == "hk_regulator_nonstatutory"
    assert pin_doc["content_kind"] == "clean_room_parameters"
    assert pin_doc["retrieved_date"] == "2026-12-18"
    assert pin_doc["bytes"] == len(fact_raw)
    assert pin_doc["sha256"] == hashlib.sha256(fact_raw).hexdigest()

    forbidden_markers = (
        "all rights reserved",
        "reproduced with permission",
        "ifrs foundation",
        "illustrative example",
    )
    for json_path in (fact_path, pin_path, vec_path):
        parsed = json.loads(json_path.read_text(encoding="utf-8"))
        for s in _iter_json_strings(parsed):
            assert len(s) <= 200, f"String in {json_path.name} exceeds 200 chars ({len(s)}): {s!r}"
            low = s.lower()
            for marker in forbidden_markers:
                assert marker not in low

    vec_doc = json.loads(vec_path.read_text(encoding="utf-8"))
    vectors = vec_doc["vectors"]
    assert len(vectors) >= 5
    for vec in vectors:
        assert vec["source_type"] == "clean_room_synthetic"
        actual = execute_tool(vec["tool"], vec["input"])
        assert actual["ok"] is True
        for k, exp_val in vec["expect"].items():
            assert actual[k] == exp_val, f"Vector {vec['id']} key {k}: expected {exp_val!r}, got {actual.get(k)!r}"


def test_sfc_takeovers_r26_pack_discovery_manifest_and_2001_cutoff_routing() -> None:
    RATE_LIMITER.configure(limit_rpm=400)
    TELEMETRY.reset()
    client = TestClient(app)
    try:
        sec_resp = client.post("/mcp?packs=securities", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert sec_resp.status_code == 200
        sec_names = {t["name"] for t in sec_resp.json()["result"]["tools"]}
        assert "hk_sfc_takeovers_r26_eval" in sec_names
        assert "hk_stamp_duty_eval" not in sec_names

        manifest_sec = execute_tool("hk_rules_manifest", {"pack": "securities"})
        assert "hk_sfc_takeovers_r26_eval" in manifest_sec["tools"]
        assert (
            manifest_sec["active_statutory_cutoffs"]["sfc_takeovers_r26_30pct_2pct_creeper"]
            == "2001-10-19"
        )

        schema_doc = execute_tool("hk_rules_manifest", {"rule_id": "hk_sfc_takeovers_r26_eval"})
        assert schema_doc["rule_schema"]["tool_name"] == "hk_sfc_takeovers_r26_eval"

        # Compact meta-tool evaluation with default transaction_date ('2026-12-18')
        compact_eval = execute_tool(
            "hk_rules_evaluate",
            {
                "rule_id": "hk_sfc_takeovers_r26_eval",
                "arguments": {
                    "total_voting_shares": 1_000_000,
                    "pre_tx_acquirer_voting_shares": 290_000,
                    "acquired_voting_shares": 10_000,
                },
            },
        )
        assert compact_eval["ok"] is True
        assert compact_eval["transaction_date"] == "2026-12-18"
        assert compact_eval["schedule_regime"] == "2001-10-19_current"
        assert compact_eval["mandatory_offer_required"] is True

        # Pre-cutoff 2001-10-18 (35% trigger / 5% creeper) vs cutoff day 2001-10-19 (30% trigger / 2% creeper)
        pre_cut_32 = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "transaction_date": "2001-10-18",
                "total_voting_shares": 1_000_000,
                "pre_tx_acquirer_voting_shares": 290_000,
                "acquired_voting_shares": 30_000,
            },
        )
        assert pre_cut_32["schedule_regime"] == "pre_2001-10-19"
        assert pre_cut_32["pre_band"] == "below_trigger_threshold"
        assert pre_cut_32["mandatory_offer_required"] is False
        assert pre_cut_32["max_additional_shares_without_mgo"] == 59_999

        on_cut_32 = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "transaction_date": "2001-10-19",
                "total_voting_shares": 1_000_000,
                "pre_tx_acquirer_voting_shares": 290_000,
                "acquired_voting_shares": 30_000,
            },
        )
        assert on_cut_32["schedule_regime"] == "2001-10-19_current"
        assert on_cut_32["mandatory_offer_required"] is True
        assert on_cut_32["trigger_limb"] == "rule_26_1_ab_threshold_crossing"

        # Pre-2001-10-19 35% threshold and 5% creeper sweeps on N = 1_000_000
        for acq, exp_mgo in ((49_999, False), (50_000, True), (50_001, True)):
            r35 = execute_tool(
                "hk_sfc_takeovers_r26_eval",
                {
                    "transaction_date": "2001-10-18",
                    "total_voting_shares": 1_000_000,
                    "pre_tx_acquirer_voting_shares": 300_000,
                    "acquired_voting_shares": acq,
                },
            )
            assert r35["mandatory_offer_required"] is exp_mgo

        for acq, exp_mgo in ((49_999, False), (50_000, False), (50_001, True)):
            r5_creep = execute_tool(
                "hk_sfc_takeovers_r26_eval",
                {
                    "transaction_date": "2001-10-18",
                    "total_voting_shares": 1_000_000,
                    "pre_tx_acquirer_voting_shares": 400_000,
                    "acquired_voting_shares": acq,
                },
            )
            assert r5_creep["pre_band"] == "creeper_band_35_to_50pct"
            assert r5_creep["mandatory_offer_required"] is exp_mgo
    finally:
        TELEMETRY.reset()
        RATE_LIMITER.configure(limit_rpm=None)


def test_sfc_takeovers_r26_single_share_boundary_sweeps_exact_and_prime() -> None:
    # A. Exact divisible denominator N = 1_000_000
    n_exact = 1_000_000

    # 1) 30% threshold sweep from 200_000 pre-tx shares: 299_999 safe, 300_000 triggers, 300_001 triggers
    for acq, exp_mgo, exp_limb in (
        (99_999, False, "none_below_threshold"),
        (100_000, True, "rule_26_1_ab_threshold_crossing"),
        (100_001, True, "rule_26_1_ab_threshold_crossing"),
    ):
        res = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "total_voting_shares": n_exact,
                "pre_tx_acquirer_voting_shares": 200_000,
                "acquired_voting_shares": acq,
            },
        )
        assert res["raw_mgo_triggered"] is exp_mgo
        assert res["mandatory_offer_required"] is exp_mgo
        assert res["trigger_limb"] == exp_limb
        assert res["max_additional_shares_without_mgo"] == 99_999

    # Zero shares acquired never triggers MGO even at >= 30%
    zero_acq = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": n_exact,
            "pre_tx_acquirer_voting_shares": 300_000,
            "acquired_voting_shares": 0,
        },
    )
    assert zero_acq["pre_band"] == "creeper_band_30_to_50pct"
    assert zero_acq["raw_mgo_triggered"] is False
    assert zero_acq["mandatory_offer_required"] is False

    # 2) +2.00% creeper sweep from 300_000 (exact 30.00%): 19_999 safe, 20_000 safe, 20_001 triggers
    for acq, exp_mgo, exp_limb in (
        (19_999, False, "none_within_creeper_allowance"),
        (20_000, False, "none_within_creeper_allowance"),
        (20_001, True, "rule_26_1_cd_2pct_12m_creeper"),
    ):
        res = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "total_voting_shares": n_exact,
                "pre_tx_acquirer_voting_shares": 300_000,
                "acquired_voting_shares": acq,
            },
        )
        assert res["pre_band"] == "creeper_band_30_to_50pct"
        assert res["mandatory_offer_required"] is exp_mgo
        assert res["trigger_limb"] == exp_limb
        assert res["max_additional_shares_without_mgo"] == 20_000

    # 3) 50.00% (500_000) vs 50% + 1 share (500_001) cliff!
    # At exact 500_000 (50.00%), holder does NOT yet hold > 50%, so creeper band STILL applies!
    for pre_sh, acq_sh, exp_band, exp_mgo, exp_post_ctrl in (
        (499_999, 20_000, "creeper_band_30_to_50pct", False, True),
        (499_999, 20_001, "creeper_band_30_to_50pct", True, True),
        (500_000, 20_000, "creeper_band_30_to_50pct", False, True),
        (500_000, 20_001, "creeper_band_30_to_50pct", True, True),
        (500_001, 20_001, "over_50pct_unconditional_control", False, True),
        (500_001, 250_000, "over_50pct_unconditional_control", False, True),
    ):
        res = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "total_voting_shares": n_exact,
                "pre_tx_acquirer_voting_shares": pre_sh,
                "acquired_voting_shares": acq_sh,
            },
        )
        assert res["pre_band"] == exp_band
        assert res["mandatory_offer_required"] is exp_mgo
        assert res["post_tx_over_50pct_unconditional"] is exp_post_ctrl

    # B. Non-divisible share count N = 10_000_003
    # 30% of 10_000_003 = 3_000_000.9 shares -> 3_000_000 is < 30%, 3_000_001 is >= 30%
    # 2% of 10_000_003  = 200_000.06 shares  -> +200_000 is <= 2%, +200_001 is > 2%
    # 50% of 10_000_003 = 5_000_001.5 shares -> 5_000_001 is <= 50%, 5_000_002 is > 50%
    n_nondiv = 10_000_003

    for post_target, exp_mgo in (
        (2_999_999, False),
        (3_000_000, False),
        (3_000_001, True),
        (3_000_002, True),
    ):
        res = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "total_voting_shares": n_nondiv,
                "pre_tx_acquirer_voting_shares": 1_000_000,
                "acquired_voting_shares": post_target - 1_000_000,
            },
        )
        assert res["mandatory_offer_required"] is exp_mgo
        assert res["max_additional_shares_without_mgo"] == 2_000_000

    # Band boundary at 3_000_000 vs 3_000_001 and creeper +200_000 vs +200_001
    b_below = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": n_nondiv,
            "pre_tx_acquirer_voting_shares": 3_000_000,
            "acquired_voting_shares": 1,
        },
    )
    assert b_below["pre_band"] == "below_trigger_threshold"
    assert b_below["mandatory_offer_required"] is True
    assert b_below["trigger_limb"] == "rule_26_1_ab_threshold_crossing"

    for creep_acq, exp_mgo in ((199_999, False), (200_000, False), (200_001, True)):
        b_creep = execute_tool(
            "hk_sfc_takeovers_r26_eval",
            {
                "total_voting_shares": n_nondiv,
                "pre_tx_acquirer_voting_shares": 3_000_001,
                "acquired_voting_shares": creep_acq,
            },
        )
        assert b_creep["pre_band"] == "creeper_band_30_to_50pct"
        assert b_creep["effective_creeper_base_shares"] == 3_000_001
        assert b_creep["max_additional_shares_without_mgo"] == 200_000
        assert b_creep["mandatory_offer_required"] is exp_mgo

    # 50% boundary on 10_000_003: 5_000_001 is <= 50% (creeper), 5_000_002 is > 50% (unconditional)
    b_50_in_band = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": n_nondiv,
            "pre_tx_acquirer_voting_shares": 5_000_001,
            "acquired_voting_shares": 200_001,
        },
    )
    assert b_50_in_band["pre_band"] == "creeper_band_30_to_50pct"
    assert b_50_in_band["mandatory_offer_required"] is True

    b_50_over = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": n_nondiv,
            "pre_tx_acquirer_voting_shares": 5_000_002,
            "acquired_voting_shares": 500_000,
        },
    )
    assert b_50_over["pre_band"] == "over_50pct_unconditional_control"
    assert b_50_over["mandatory_offer_required"] is False


def test_sfc_takeovers_r26_note_11_resets_leader_diagnostic_and_50_concert_members() -> None:
    # 0) Note 11 sub-30% disposal reset: previously sold down below 30% (e.g. 24% low, rebuilt to 27%),
    # fresh 30% threshold applies (acquiring +2.9% to 29.9% does NOT trigger creeper; crossing 30.0% triggers 26.1(a)-(b))
    sub30_safe = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 270_000,
            "trailing_12m_lowest_collective_voting_shares": 240_000,
            "acquired_voting_shares": 29_999,
        },
    )
    assert sub30_safe["pre_band"] == "below_trigger_threshold"
    assert sub30_safe["note_11_disposal_reset_active"] is True
    assert sub30_safe["mandatory_offer_required"] is False

    sub30_cross = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 270_000,
            "trailing_12m_lowest_collective_voting_shares": 240_000,
            "acquired_voting_shares": 30_000,
        },
    )
    assert sub30_cross["mandatory_offer_required"] is True
    assert sub30_cross["trigger_limb"] == "rule_26_1_ab_threshold_crossing"

    # 1) When trailing_12m_lowest < 30% while pre_collective is inside [30%, 50%],
    # creeper base clamps at min_band_shares (30%), NOT 25%.
    clamped = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 310_000,
            "trailing_12m_lowest_collective_voting_shares": 250_000,
            "acquired_voting_shares": 10_000,
        },
    )
    assert clamped["pre_band"] == "creeper_band_30_to_50pct"
    assert clamped["effective_creeper_base_shares"] == 300_000
    assert clamped["note_11_disposal_reset_active"] is True
    assert clamped["creeper_increase_shares"] == 20_000
    assert clamped["mandatory_offer_required"] is False
    assert clamped["max_additional_shares_without_mgo"] == 10_000

    clamped_breach = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 310_000,
            "trailing_12m_lowest_collective_voting_shares": 250_000,
            "acquired_voting_shares": 10_001,
        },
    )
    assert clamped_breach["mandatory_offer_required"] is True

    # 2) Individual leader crossing 30% while concert group already > 50%
    leader_diag = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 280_000,
            "pre_tx_concert_parties_voting_shares": 250_000,
            "acquired_voting_shares": 30_000,
        },
    )
    assert leader_diag["pre_band"] == "over_50pct_unconditional_control"
    assert leader_diag["mandatory_offer_required"] is False
    assert leader_diag["acquirer_individually_crossed_trigger"] is True

    # 2b) Another concert-party member purchases the shares -> acquirer did not individually cross 30%
    other_member_buy = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 280_000,
            "pre_tx_concert_parties_voting_shares": 250_000,
            "acquired_voting_shares": 30_000,
            "acquirer_acquired_voting_shares": 0,
        },
    )
    assert other_member_buy["acquirer_individually_crossed_trigger"] is False

    # 2c) Pre-2001 5% creeper trigger limb reports 5pct (not hardcoded 2pct)
    pre2001_creeper = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "transaction_date": "2001-10-18",
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 350_000,
            "acquired_voting_shares": 50_001,
        },
    )
    assert pre2001_creeper["raw_mgo_triggered"] is True
    assert pre2001_creeper["trigger_limb"] == "rule_26_1_cd_5pct_12m_creeper"

    # 3) Exact 50 concert-party members combined with pre_tx_concert_parties_voting_shares
    fifty_members = execute_tool(
        "hk_sfc_takeovers_r26_eval",
        {
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 200_000,
            "pre_tx_concert_parties_voting_shares": 49_000,
            "concert_party_member_shares": [1_000] * 50,
            "acquired_voting_shares": 1_000,
        },
    )
    assert fifty_members["pre_collective_voting_shares"] == 299_000
    assert fifty_members["post_collective_voting_shares"] == 300_000
    assert fifty_members["mandatory_offer_required"] is True


def test_sfc_takeovers_r26_http_422_bad_input_validation() -> None:
    RATE_LIMITER.configure(limit_rpm=300)
    try:
        client = TestClient(app)
        base = {
            "transaction_date": "2026-12-18",
            "total_voting_shares": 1_000_000,
            "pre_tx_acquirer_voting_shares": 250_000,
            "acquired_voting_shares": 10_000,
        }
        bad_payloads = [
            {k: v for k, v in base.items() if k != "total_voting_shares"},
            {k: v for k, v in base.items() if k != "pre_tx_acquirer_voting_shares"},
            {k: v for k, v in base.items() if k != "acquired_voting_shares"},
            {**base, "transaction_date": "2026-02-30"},
            {**base, "transaction_date": 20261218},
            {**base, "total_voting_shares": 0},
            {**base, "total_voting_shares": -100},
            {**base, "total_voting_shares": 1000000.5},
            {**base, "total_voting_shares": True},
            {**base, "pre_tx_acquirer_voting_shares": -1},
            {**base, "pre_tx_acquirer_voting_shares": False},
            {**base, "pre_tx_acquirer_voting_shares": 250000.0},
            {**base, "pre_tx_concert_parties_voting_shares": -1},
            {**base, "pre_tx_concert_parties_voting_shares": True},
            {**base, "acquired_voting_shares": -1},
            {**base, "acquired_voting_shares": 10.5},
            {**base, "acquired_voting_shares": True},
            {**base, "whitewash_waiver_granted": "false"},
            {**base, "whitewash_waiver_granted": 0},
            {**base, "pre_tx_acquirer_voting_shares": 1_000_001, "acquired_voting_shares": 0},
            {**base, "pre_tx_acquirer_voting_shares": 995_000, "acquired_voting_shares": 10_000},
            {**base, "trailing_12m_lowest_collective_voting_shares": 250_001},
            {**base, "trailing_12m_lowest_collective_voting_shares": -1},
            {**base, "trailing_12m_lowest_collective_voting_shares": 100.25},
            {**base, "concert_party_member_shares": "not-a-list"},
            {**base, "concert_party_member_shares": [1000] * 51},
            {**base, "concert_party_member_shares": [1000, True]},
            {**base, "concert_party_member_shares": [1000, 12.5]},
            {**base, "concert_party_member_shares": [1000, -5]},
            {**base, "total_voting_shares": 10**15 + 1},
        ]
        for bad in bad_payloads:
            resp = client.post("/v1/eval/hk_sfc_takeovers_r26_eval", json=bad)
            assert resp.status_code == 422, f"Expected 422 for {bad}, got {resp.status_code}: {resp.text}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)
