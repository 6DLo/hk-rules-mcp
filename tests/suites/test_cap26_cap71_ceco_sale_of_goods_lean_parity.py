"""Differential parity tests between Python plugin and Lean 4.36.0 `hk-rules cap71-ceco-sogo` binary."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

from hk_rules_mcp.mcp_server import RATE_LIMITER, execute_tool

REPO_ROOT = Path(__file__).resolve().parents[2]
VECTOR_FILE = REPO_ROOT / "vectors" / "suites" / "cap26_cap71_ceco_sale_of_goods.json"


def _find_lean_binary() -> Path | None:
    for name in ("hk-rules", "hk-rules.exe"):
        candidate = REPO_ROOT / ".lake" / "build" / "bin" / name
        if candidate.is_file():
            return candidate
    return None


def _b(v: bool | None) -> str:
    if v is None:
        return ""
    return "true" if v else "false"


def _s(v: Any) -> str:
    if v is None:
        return ""
    return str(v)


def _to_cli_args(payload: dict[str, Any]) -> list[str]:
    return [
        "cap71-ceco-sogo",
        _s(payload.get("mode")),
        _s(payload.get("governing_date")),
        _s(payload.get("claim_kind")),
        _s(payload.get("mechanism")),
        _s(payload.get("contract_category")),
        _b(payload.get("buyer_is_business")),
        _b(payload.get("seller_is_business")),
        _b(payload.get("goods_ordinarily_private_use")),
        _b(payload.get("sale_by_auction_or_tender")),
        _b(payload.get("written_standard_terms")),
        _b(payload.get("claimant_is_employee")),
        _b(payload.get("international_supply_qualifies")),
        _b(payload.get("hk_law_only_by_choice")),
        _b(payload.get("foreign_choice_of_law")),
        _b(payload.get("foreign_choice_evades_ceco")),
        _b(payload.get("hk_consumer_essential_steps_in_hk")),
        _s(payload.get("claimed_loss_cents")),
        _s(payload.get("liability_cap_cents")),
        _s(payload.get("sch2_factors_met_count")),
        _b(payload.get("reasonableness_satisfied")),
        _b(payload.get("post_dispute_written_consent")),
        _b(payload.get("consumer_invoked_arbitration")),
        _s(payload.get("sogo_breach_kind")),
        _b(payload.get("defect_drawn_to_attention_pre_contract")),
        _b(payload.get("pre_contract_exam_would_reveal")),
        _b(payload.get("purpose_made_known_and_relied")),
        _b(payload.get("bulk_corresponds_with_sample")),
        _b(payload.get("latent_unmerchantable_sample_defect")),
        _b(payload.get("goods_delivered")),
        _b(payload.get("buyer_previously_examined")),
        _b(payload.get("reasonable_exam_opportunity_given")),
        _b(payload.get("express_intimation_of_acceptance")),
        _b(payload.get("act_inconsistent_with_ownership")),
        _b(payload.get("sub_sale_or_disposition_only")),
        _s(payload.get("days_retained_without_rejection")),
        _s(payload.get("reasonable_time_days")),
        _b(payload.get("is_goods_contract")),
        _b(payload.get("is_independent_tort_negligence")),
    ]


def _run_lean(binary: Path, payload: dict[str, Any]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(binary), *_to_cli_args(payload)],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )


def _require_binary() -> Path:
    binary = _find_lean_binary()
    if binary is None:
        if os.environ.get("HK_RULES_REQUIRE_LEAN") == "1":
            pytest.fail("HK_RULES_REQUIRE_LEAN=1 but hk-rules binary was not found under .lake/build/bin/")
        pytest.skip("hk-rules Lean binary not built")
    return binary


def test_lean_parity_all_vectors() -> None:
    binary = _require_binary()
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        doc = json.loads(VECTOR_FILE.read_text(encoding="utf-8"))
        for vec in doc["vectors"]:
            py_res = dict(execute_tool("hk_cap26_cap71_ceco_sogo_eval", vec["input"]))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, vec["input"])
            assert proc.returncode == 0, f"{vec['id']} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"{vec['id']} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_parity_boundary_cliffs() -> None:
    binary = _require_binary()
    cases: list[dict[str, Any]] = [
        # Sch. 1 maritime non-consumer vs consumer + employment employer claim
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "misc_goods_pass",
            "mechanism": "contract_term",
            "contract_category": "charterparty",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": True,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 5000000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "other_negligence_loss",
            "mechanism": "contract_term",
            "contract_category": "employment_contract",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": True,
            "claimant_is_employee": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 2000000,
        },
        # s. 16 notice rejected (not exempted)
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "other_negligence_loss",
            "mechanism": "notice",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": True,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000000,
            "liability_cap_cents": 1500000,
            "reasonableness_satisfied": True,
        },
        # s. 12 consumer void vs B2B reasonableness
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "misc_goods_pass",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": True,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 3000000,
        },
        # s. 11(1) notice outside s. 11(1)
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "notice",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 3000000,
        },
        # s. 15 consumer invoked arbitration vs foreign law non-HK consumer
        {
            "mode": "consumer_arbitration_gate",
            "governing_date": "1990-11-30",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": True,
            "sale_by_auction_or_tender": False,
            "foreign_choice_of_law": False,
            "post_dispute_written_consent": False,
            "consumer_invoked_arbitration": False,
        },
        {
            "mode": "consumer_arbitration_gate",
            "governing_date": "2026-06-01",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": True,
            "sale_by_auction_or_tender": False,
            "foreign_choice_of_law": True,
            "foreign_choice_evades_ceco": False,
            "hk_consumer_essential_steps_in_hk": False,
            "post_dispute_written_consent": False,
            "consumer_invoked_arbitration": False,
        },
        # Cap. 26 s. 16(2)(b) actual exam + s. 37(4) lapse without exam opp + s. 14(1) undelivered
        {
            "mode": "sogo_implied_terms_acceptance",
            "governing_date": "2026-06-01",
            "sogo_breach_kind": "s16_2_merchantable_quality",
            "seller_is_business": True,
            "defect_drawn_to_attention_pre_contract": False,
            "pre_contract_exam_would_reveal": True,
            "purpose_made_known_and_relied": False,
            "bulk_corresponds_with_sample": True,
            "latent_unmerchantable_sample_defect": False,
            "goods_delivered": True,
            "buyer_previously_examined": False,
            "reasonable_exam_opportunity_given": False,
            "express_intimation_of_acceptance": False,
            "act_inconsistent_with_ownership": False,
            "sub_sale_or_disposition_only": False,
            "days_retained_without_rejection": 11,
            "reasonable_time_days": 10,
        },
        {
            "mode": "sogo_implied_terms_acceptance",
            "governing_date": "2026-06-01",
            "sogo_breach_kind": "s14_title",
            "seller_is_business": False,
            "defect_drawn_to_attention_pre_contract": False,
            "pre_contract_exam_would_reveal": False,
            "purpose_made_known_and_relied": False,
            "bulk_corresponds_with_sample": True,
            "latent_unmerchantable_sample_defect": False,
            "goods_delivered": False,
            "buyer_previously_examined": True,
            "reasonable_exam_opportunity_given": False,
            "express_intimation_of_acceptance": True,
            "act_inconsistent_with_ownership": False,
            "sub_sale_or_disposition_only": False,
            "days_retained_without_rejection": 10,
            "reasonable_time_days": 10,
        },
        # Cap. 71 s. 8 notice & Cap. 609 exact cutoff 2011-05-31 vs 2011-06-01
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "contract_breach_term",
            "mechanism": "notice",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "is_goods_contract": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": True,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000000,
            "liability_cap_cents": 1500000,
        },
        {
            "mode": "consumer_arbitration_gate",
            "governing_date": "2011-05-31",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "is_goods_contract": False,
            "sale_by_auction_or_tender": False,
            "foreign_choice_of_law": False,
            "post_dispute_written_consent": False,
            "consumer_invoked_arbitration": False,
        },
        {
            "mode": "consumer_arbitration_gate",
            "governing_date": "2011-06-01",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "is_goods_contract": False,
            "sale_by_auction_or_tender": False,
            "foreign_choice_of_law": False,
            "post_dispute_written_consent": False,
            "consumer_invoked_arbitration": False,
        },
    ]
    RATE_LIMITER.configure(limit_rpm=None)
    try:
        for idx, payload in enumerate(cases):
            py_res = dict(execute_tool("hk_cap26_cap71_ceco_sogo_eval", payload))
            py_res.pop("fact_provenance", None)
            py_res.pop("lean_theorem_kinds", None)
            proc = _run_lean(binary, payload)
            assert proc.returncode == 0, f"case {idx} lean failed: {proc.stdout} {proc.stderr}"
            lean_res = json.loads(proc.stdout)
            assert lean_res == py_res, f"case {idx} mismatch:\nLEAN={lean_res}\nPY={py_res}"
    finally:
        RATE_LIMITER.configure(limit_rpm=None)


def test_lean_cli_rejects_bad_inputs() -> None:
    binary = _require_binary()
    bad_payloads: list[dict[str, Any]] = [
        {
            "mode": "exemption_clause_control",
            "governing_date": " 2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2025-02-29",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": True,
            "foreign_choice_of_law": True,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "employment_contract",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": "0100",
        },
        {
            "mode": "consumer_arbitration_gate",
            "governing_date": "2026-06-01",
            "buyer_is_business": False,
            "seller_is_business": True,
            "goods_ordinarily_private_use": True,
            "sale_by_auction_or_tender": False,
            "foreign_choice_of_law": False,
            "hk_law_only_by_choice": True,
            "post_dispute_written_consent": False,
            "consumer_invoked_arbitration": False,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "is_goods_contract": False,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "exemption_clause_control",
            "governing_date": "2026-06-01",
            "claim_kind": "sogo_s14_title",
            "mechanism": "contract_term",
            "contract_category": "standard_goods_or_services",
            "buyer_is_business": True,
            "seller_is_business": True,
            "goods_ordinarily_private_use": False,
            "sale_by_auction_or_tender": False,
            "written_standard_terms": False,
            "international_supply_qualifies": False,
            "is_independent_tort_negligence": True,
            "hk_law_only_by_choice": False,
            "foreign_choice_of_law": False,
            "claimed_loss_cents": 1000,
        },
        {
            "mode": "sogo_implied_terms_acceptance",
            "governing_date": "2026-06-01",
            "sogo_breach_kind": "none",
            "seller_is_business": True,
            "defect_drawn_to_attention_pre_contract": False,
            "pre_contract_exam_would_reveal": False,
            "purpose_made_known_and_relied": False,
            "bulk_corresponds_with_sample": True,
            "latent_unmerchantable_sample_defect": False,
            "goods_delivered": True,
            "buyer_previously_examined": False,
            "reasonable_exam_opportunity_given": True,
            "express_intimation_of_acceptance": False,
            "act_inconsistent_with_ownership": False,
            "sub_sale_or_disposition_only": False,
            "days_retained_without_rejection": 5,
            "reasonable_time_days": 0,
        },
    ]
    for idx, payload in enumerate(bad_payloads):
        proc = _run_lean(binary, payload)
        assert proc.returncode != 0, f"Expected non-zero exit for bad case {idx}: {proc.stdout}"
        parsed = json.loads(proc.stdout)
        assert parsed["ok"] is False

    arity_proc = subprocess.run(
        [str(binary), "cap71-ceco-sogo", "only_one"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert arity_proc.returncode != 0
