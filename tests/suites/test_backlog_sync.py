"""Tests for live Tier 1/Tier 2 Lean 4 Pages links, roadmap_issues.json 31-issue overlay, Wave 3 unclaimed->open auto-promotion, and idempotent backlog issue sync."""

from __future__ import annotations

import ast
import copy
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import scripts.emit_pages as emit_pages  # noqa: E402
import scripts.check_roadmap_drift as roadmap_drift  # noqa: E402
import scripts.sync_backlog_issues as sync_backlog  # noqa: E402

EXPECTED_21_LEAN_ISSUES: dict[str, int] = {
    "mcp_progressive_router_audit": 72,
    "cap112_fund_transition_2026": 74,
    "cap310_br": 75,
    "cap622_agm": 76,
    "immd_unis": 77,
    "cap116_rates": 78,
    "immd_pr_7yr": 79,
    "cap7_tenancy": 80,
    "ha_housing": 81,
    "cap338_sct": 82,
    "cap57_severance": 83,
    "hkex_ch14_notifiable": 84,
    "cap485_mpf": 85,
    "cap622_sch3_reporting_exemption": 86,
    "cap57_leave_smw": 87,
    "demand_index": 88,
    "cap112_deductions": 89,
    "cap112_property_tax": 90,
    "cap112_depreciation": 91,
    "cap112_fihv_2026": 92,
    "cap112_ufe_2026": 93,
}

EXPECTED_10_WAVE3_PYTHON_ISSUES: dict[str, int] = {
    "hkex_ch14a_connected": 95,
    "cap571n_sfc_frr": 96,
    "cap282_ec_caps": 97,
    "cap622_consolidation_distributable": 98,
    "cap112_beps_hkmtt_2025": 99,
    "cap380_pwif_exgratia": 100,
    "hkma_mortgage_ltv_dsr": 101,
    "cap571d_pi_private_placement": 102,
    "new_cies_2026": 103,
    "cap91_legal_aid_means": 104,
}

EXPECTED_5_WAVE4_LEAN_ISSUES: dict[str, int] = {
    "cap622_deadlines": 143,
    "cap117_stock_lease": 144,
    "hkma_mortgage_ltv_dsr": 145,
    "new_cies_2026": 146,
    "cap91_legal_aid_means": 147,
}

EXPECTED_6_WAVE4_PYTHON_ISSUES: dict[str, int] = {
    "sfc_takeovers_r26": 148,
    "cap571_part_xv_doi": 149,
    "cap112_rd_patent_box": 150,
    "cap57_sickness_maternity_paternity": 151,
    "cap619_competition_sme_gates": 152,
    "cap344_bmo_procurement": 153,
}

EXPECTED_6_WAVE4_MODULE_LEAN_ISSUES: dict[str, int] = {
    "cap57_sickness_maternity_paternity": 161,
    "cap344_bmo_procurement": 162,
    "cap112_rd_patent_box": 163,
    "sfc_takeovers_r26": 180,
    "cap571_part_xv_doi": 180,
    "cap619_competition_sme_gates": 180,
}

EXPECTED_8_WAVE5_PYTHON_ISSUES: dict[str, int] = {
    "welfare_oala_wfa_cliff_2026": 170,
    "cap57_eoy_deductions_wages": 171,
    "fdh_id407_statutory_package": 172,
    "cap73_intestacy_probate_gates": 173,
    "cap163_money_lenders_caps": 174,
    "employment_tribunal_router": 175,
    "cap7_tenancy_cr109_forfeiture": 176,
    "cap123_mbis_mwis_cap572": 177,
}

EXPECTED_12_WAVE6_PYTHON_ISSUES: dict[str, int] = {
    "cap545_compulsory_sale": 182,
    "cap237_240_375_traffic_penalties": 183,
    "cap486_pdpo_compliance": 184,
    "cap192_maintenance_enforcement": 185,
    "cap330_frt_ev": 186,
    "cap109_dutiable_commodities": 187,
    "cap6_cap32_insolvency": 188,
    "cap112_special_regimes": 189,
    "cap656_stablecoin_frs": 190,
    "cap485_mpf_default_withdrawal": 191,
    "cap41_ia_levy_cobp": 192,
    "cap622_part5_share_capital": 193,
}

EXPECTED_4_WAVE7_PYTHON_ISSUES: dict[str, int] = {
    "immd_specified_scheme_fees_2025": 200,
    "hkex_public_float_2026": 201,
    "hkpc_bud_grant_sunset_gates": 204,
    "cap652_cispo_payment_security": 205,
}

EXPECTED_10_WAVE8_PYTHON_ISSUES: dict[str, int] = {
    "cap112_fsie_participation": 275,
    "cap112_provisional_surcharge": 276,
    "cap348_cap140_hat_apdt": 277,
    "cap57_notice_layoff_gates": 278,
    "cap622_redomiciliation_dereg": 279,
    "cap347_cap336_limitation_forum": 280,
    "cap621_first_hand_sales": 281,
    "cap128_land_registration": 282,
    "hkex_listing_eligibility_18c": 283,
    "cap584_svf_licensing_float": 284,
}


def _extract_card_by_title(index_html: str, title_en: str) -> str:
    escaped_title = html.escape(title_en)
    for card in re.findall(r"<article class='roadmap-card'[^>]*>.*?</article>", index_html, flags=re.DOTALL):
        if escaped_title in card:
            return card
    raise AssertionError(f"Could not find roadmap card for {title_en!r}")


def _build_full_current_and_wave3_roadmap(base_roadmap: dict[str, Any]) -> dict[str, Any]:
    wave_rm = copy.deepcopy(base_roadmap)
    wave4_ids = (
        set(EXPECTED_6_WAVE4_PYTHON_ISSUES)
        | set(EXPECTED_8_WAVE5_PYTHON_ISSUES)
        | set(EXPECTED_12_WAVE6_PYTHON_ISSUES)
        | set(EXPECTED_4_WAVE7_PYTHON_ISSUES)
        | set(EXPECTED_10_WAVE8_PYTHON_ISSUES)
        | {"cap117_stock_lease"}
    )
    wave_rm["modules"] = [m for m in wave_rm["modules"] if m["id"] not in wave4_ids]
    if not any(p["id"] == "agent_economics" for p in wave_rm["pillars"]):
        wave_rm["pillars"].append(
            {
                "id": "agent_economics",
                "name_en": "Agent Economics & Demand Index",
                "name_zh": "智能體代幣經濟與需求指數",
            }
        )
    existing_ids = {m["id"] for m in wave_rm["modules"]}
    extra_wave_modules = [
        ("cap112_ufe_2026", "tax", "Cap. 112 ss.20AM–20AY", "hk_ufe_fund_eval"),
        ("cap112_fund_transition_2026", "tax", "Cap. 112 (2026 Transition)", "hk_fund_2526_transition_eval"),
        ("mcp_progressive_router_audit", "agent_economics", "MCP Spec 2025-03-26", "hk_rules_audit_draft"),
        ("demand_index", "agent_economics", "CC BY 4.0 Demand Index", "hk_rules_demand_index"),
    ]
    for mod_id, pillar, cap, tool in extra_wave_modules:
        if mod_id not in existing_ids:
            wave_rm["modules"].append(
                {
                    "id": mod_id,
                    "pillar": pillar,
                    "cap": cap,
                    "effective": "2026-12",
                    "status": "live",
                    "tier": "Tier 2 · Boundary Swept",
                    "title_en": f"{cap} ({mod_id})",
                    "title_zh": f"{cap} ({mod_id})",
                    "summary_en": f"Deterministic evaluator for {tool}.",
                    "summary_zh": f"{tool} 評估器。",
                    "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                    "needs_roles": ["lean4"],
                    "mcp_tool": tool,
                }
            )
            existing_ids.add(mod_id)

    for mod in wave_rm["modules"]:
        if mod["id"] in EXPECTED_21_LEAN_ISSUES:
            mod["status"] = "live"
            mod["stages"] = {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"}
            mod["needs_roles"] = ["lean4"]
        elif mod["id"] in EXPECTED_10_WAVE3_PYTHON_ISSUES:
            mod["status"] = "unclaimed"
            mod["stages"] = {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"}
            mod["needs_roles"] = ["vectors", "fact_pin", "python"]
            mod.pop("mcp_tool", None)

    wave3_unclaimed_modules = [
        ("hkex_ch14a_connected", "securities", "HKEX MB Ch. 14A", "https://en-rules.hkex.com.hk/"),
        ("cap571n_sfc_frr", "securities", "Cap. 571N", "https://www.elegislation.gov.hk/hk/cap571N"),
        ("cap282_ec_caps", "employment", "Cap. 282", "https://www.elegislation.gov.hk/hk/cap282"),
        ("cap622_consolidation_distributable", "accounting", "Cap. 622 Pt. 6 & s.379", "https://www.elegislation.gov.hk/hk/cap622"),
        ("cap112_beps_hkmtt_2025", "tax", "Cap. 112 Pt. 4AA", "https://www.ird.gov.hk/eng/tax/bus_beps.htm"),
        ("cap380_pwif_exgratia", "employment", "Cap. 380", "https://www.elegislation.gov.hk/hk/cap380"),
        ("hkma_mortgage_ltv_dsr", "public_gates", "HKMA / HKMC MIP", "https://www.hkma.gov.hk/eng/"),
        ("cap571d_pi_private_placement", "securities", "Cap. 571D / Cap. 32 Sch. 17", "https://www.elegislation.gov.hk/hk/cap571D"),
        ("new_cies_2026", "immigration", "New CIES 2026", "https://www.newcies.gov.hk/en/"),
        ("cap91_legal_aid_means", "public_gates", "Cap. 91 / Cap. 91B", "https://www.lad.gov.hk/eng/las/overview.html"),
    ]
    for mod_id, pillar, cap, src in wave3_unclaimed_modules:
        if mod_id not in existing_ids:
            wave_rm["modules"].append(
                {
                    "id": mod_id,
                    "pillar": pillar,
                    "cap": cap,
                    "effective": "2026",
                    "status": "unclaimed",
                    "tier": "Tier 2 · Boundary Swept",
                    "title_en": f"{cap} ({mod_id})",
                    "title_zh": f"{cap} ({mod_id})",
                    "summary_en": f"Clean-room statutory evaluator for {mod_id}.",
                    "summary_zh": f"{mod_id} 法例評估器。",
                    "stages": {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"},
                    "needs_roles": ["vectors", "fact_pin", "python"],
                    "trap_en": f"Boundary threshold trap for {mod_id}.",
                    "trap_zh": f"{mod_id} 門檻盲點。",
                    "source_hint": src,
                }
            )
            existing_ids.add(mod_id)

    return wave_rm


def test_sync_backlog_issues_ast_zero_floats_and_stdlib_only() -> None:
    src_path = REPO_ROOT / "scripts" / "sync_backlog_issues.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal {node.value!r} found in sync_backlog_issues.py line {node.lineno}")
        if isinstance(node, ast.Name) and node.id == "float":
            raise AssertionError(f"float() reference found in sync_backlog_issues.py line {node.lineno}")


def _validate_overlay_schema_and_baselines(
    overlay_doc: dict[str, Any],
    *,
    expected_lean: dict[str, int],
    expected_py: dict[str, int],
) -> None:
    assert overlay_doc["schema_version"] == "1.0.0"
    issues_obj = overlay_doc["issues"]
    assert isinstance(issues_obj, dict)
    assert list(issues_obj.keys()) == sorted(issues_obj.keys())
    allowed_keys = {"issue", "lean_issue", "secondary_issue"}
    for mod_id, entry in issues_obj.items():
        assert isinstance(mod_id, str) and sync_backlog.MODULE_ID_RE.fullmatch(mod_id)
        assert isinstance(entry, dict) and entry
        assert set(entry.keys()) <= allowed_keys
        for key, val in entry.items():
            assert isinstance(val, int) and not isinstance(val, bool) and val > 0, (mod_id, key, val)

    actual_lean_map = {mod_id: entry["lean_issue"] for mod_id, entry in issues_obj.items() if "lean_issue" in entry}
    actual_py_map = {mod_id: entry["issue"] for mod_id, entry in issues_obj.items() if "issue" in entry}
    assert expected_lean.items() <= actual_lean_map.items()
    assert expected_py.items() <= actual_py_map.items()


def test_committed_roadmap_issues_overlay_maps_all_31_live_open_issues() -> None:
    overlay_doc = json.loads((REPO_ROOT / "roadmap_issues.json").read_text(encoding="utf-8"))
    expected_lean = {
        **EXPECTED_21_LEAN_ISSUES,
        **EXPECTED_5_WAVE4_LEAN_ISSUES,
        **EXPECTED_6_WAVE4_MODULE_LEAN_ISSUES,
    }
    expected_py = {
        **EXPECTED_10_WAVE3_PYTHON_ISSUES,
        **EXPECTED_6_WAVE4_PYTHON_ISSUES,
        **EXPECTED_8_WAVE5_PYTHON_ISSUES,
        **EXPECTED_12_WAVE6_PYTHON_ISSUES,
        **EXPECTED_4_WAVE7_PYTHON_ISSUES,
        **EXPECTED_10_WAVE8_PYTHON_ISSUES,
    }
    _validate_overlay_schema_and_baselines(
        overlay_doc,
        expected_lean=expected_lean,
        expected_py=expected_py,
    )

    # Automated sync-lean-backlog runs adding a new Wave 5/6 lean_issue must keep passing check.sh --fast
    extended_overlay = copy.deepcopy(overlay_doc)
    extended_overlay["issues"]["welfare_oala_wfa_cliff_2026"]["lean_issue"] = 999
    _validate_overlay_schema_and_baselines(
        extended_overlay,
        expected_lean=expected_lean,
        expected_py=expected_py,
    )

    base_roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    wave3_roadmap = _build_full_current_and_wave3_roadmap(base_roadmap)

    # With all 31 active open issues mapped in roadmap_issues.json, 0 specs remain unfiled across both waves
    remaining_specs = sync_backlog.collect_backlog_specs(wave3_roadmap, overlay_doc)
    assert remaining_specs == []

    # Without the overlay, collect_backlog_specs emits all 31 specs (21 lean4 + 10 python) and
    # match_existing_issues reconciles all 31 open issues (#72, #74-#93, #95-#104) with 0 to_create
    raw_wave_specs = sync_backlog.collect_backlog_specs(wave3_roadmap, {})
    assert len(raw_wave_specs) == 31
    for sp in raw_wave_specs:
        sync_backlog.validate_issue_spec_hygiene(sp)

    live_31_github_issues: list[dict[str, Any]] = [
        {
            "number": 72,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Formal Reconciliation Proofs for hk_rules_audit_draft & hk_rules_compare",
            "body": "Formalize `HKRules/Kernel/ClaimAudit.lean` for `hk_rules_audit_draft` and `hk_rules_compare`.",
        }
    ]
    for mod_id, issue_num in sorted(EXPECTED_21_LEAN_ISSUES.items(), key=lambda kv: kv[1]):
        if issue_num == 72:
            continue
        live_31_github_issues.append(
            {
                "number": issue_num,
                "state": "open",
                "author_association": "OWNER",
                "title": f"[Help Wanted] Lean 4.36.0 Formalization & Parity Proofs ({mod_id})",
                "body": f"Voluntary unpaid MIT open-source proof scope.\n\n<!-- hk-rules-backlog: {mod_id}:lean4 -->\n",
            }
        )
    for mod_id, issue_num in sorted(EXPECTED_10_WAVE3_PYTHON_ISSUES.items(), key=lambda kv: kv[1]):
        live_31_github_issues.append(
            {
                "number": issue_num,
                "state": "open",
                "author_association": "OWNER",
                "title": f"[Good First Issue] Wave 3 Pure-Python Statutory Rule ({mod_id})",
                "body": f"Voluntary unpaid MIT open-source rule scope.\n\n<!-- hk-rules-backlog: {mod_id}:python -->\n",
            }
        )

    matched, to_create = sync_backlog.match_existing_issues(raw_wave_specs, live_31_github_issues)
    assert to_create == []
    assert len(matched) == 31
    assert {mod_id: num for (mod_id, trk), num in matched.items() if trk == "lean4"} == EXPECTED_21_LEAN_ISSUES
    assert {mod_id: num for (mod_id, trk), num in matched.items() if trk == "python"} == EXPECTED_10_WAVE3_PYTHON_ISSUES


def test_emit_pages_auto_promotes_unclaimed_wave3_chapter_with_overlaid_issue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base_roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    stripped_roadmap = copy.deepcopy(base_roadmap)
    stripped_roadmap["modules"] = [m for m in stripped_roadmap["modules"] if m["id"] != "hkex_ch14a_connected"]

    stripped_file = tmp_path / "roadmap_without_ch14a.json"
    stripped_file.write_text(json.dumps(stripped_roadmap, ensure_ascii=False, indent=2), encoding="utf-8")
    monkeypatch.setattr(emit_pages, "ROADMAP_PATH", stripped_file)

    baseline_html = emit_pages.build_outputs()["index.html"]
    base_open_match = re.search(r"Open Issues \((\d+)\)", baseline_html)
    base_unclaimed_match = re.search(r"Unclaimed Atlas \((\d+)\)", baseline_html)
    assert base_open_match is not None and base_unclaimed_match is not None
    base_open_count = int(base_open_match.group(1))
    base_unclaimed_count = int(base_unclaimed_match.group(1))

    wave3_roadmap = copy.deepcopy(stripped_roadmap)
    wave3_roadmap["modules"].append(
        {
            "id": "hkex_ch14a_connected",
            "pillar": "securities",
            "cap": "HKEX MB Ch. 14A",
            "effective": "2024-06-11",
            "status": "unclaimed",
            "tier": "Tier 2 · Boundary Swept",
            "title_en": "HKEX Chapter 14A Connected Transactions De Minimis & Partial-Exemption Gates",
            "title_zh": "港交所《上市規則》第 14A 章關連交易最低豁免及部分豁免門檻",
            "summary_en": "Evaluates 0.1% / 1% / 5% connected-person & controller de minimis HK$3M/HK$10M gates.",
            "summary_zh": "評估第 14A 章關連人士與控權人 0.1% / 1% / 5% 及 HK$300 萬／HK$1,000 萬豁免門檻。",
            "stages": {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"},
            "needs_roles": ["vectors", "fact_pin", "python"],
            "trap_en": "LLMs miss the HK$3,000,000 de minimis floor and consideration-ratio exclusion.",
            "trap_zh": "大模型常忽略 HK$300 萬全免門檻及代價比率豁除規定。",
            "source_hint": "https://en-rules.hkex.com.hk/rulebook/chapter-14a-connected-transactions",
        }
    )

    rm_file = tmp_path / "roadmap.json"
    rm_file.write_text(json.dumps(wave3_roadmap, ensure_ascii=False, indent=2), encoding="utf-8")
    monkeypatch.setattr(emit_pages, "ROADMAP_PATH", rm_file)

    outputs = emit_pages.build_outputs()
    emit_pages.validate_compiled_outputs(outputs)
    rendered_html = outputs["index.html"]

    card = _extract_card_by_title(
        rendered_html,
        "HKEX Chapter 14A Connected Transactions De Minimis & Partial-Exemption Gates",
    )
    assert "data-roadmap-status='open'" in card
    assert "<span class='lang-en'>Open · #95</span><span class='lang-zh'>開放中 · #95</span>" in card
    assert "https://github.com/DUCKJAIII/hk-rules-mcp/issues/95" in card
    assert ">Issue #95 ↗</a>" in card
    assert "Claim Chapter ↗" not in card
    assert "status-unclaimed" not in card

    # Progress bar and pillar dot also reflect status == "open" rather than "unclaimed"
    assert f"Open Issues ({base_open_count + 1})" in rendered_html
    assert f"Unclaimed Atlas ({base_unclaimed_count})" in rendered_html
    assert "<span class='pillar-dot open' title='HKEX MB Ch. 14A'></span>" in rendered_html


def test_emit_pages_live_tier1_tier2_lean4_links_and_tier3_exclusion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A. Default committed roadmap + 31-issue overlay: Tier 3 rules (cap116_rates, proved for #78) drop the Lean 4 link
    default_outputs = emit_pages.build_outputs()
    emit_pages.validate_compiled_outputs(default_outputs)
    default_html = default_outputs["index.html"]

    rates_default = _extract_card_by_title(default_html, "Progressive Residential Rates (5% / 8% / 12%)")
    assert "Live · Tier 3" in rates_default
    assert "MCP · hk_property_rates_eval" in rates_default
    assert "issues/78" not in rates_default
    assert "Prove in Lean 4" not in rates_default

    ded_default = _extract_card_by_title(
        default_html,
        "IRD Shared-Cap Deductions (QDAP + TVC / VHIS / Domestic Rent)",
    )
    assert "Open Schedule ↓" in ded_default
    assert "Calculator →" in ded_default
    assert "Live · Tier 3" in ded_default
    assert "Prove in Lean 4 ↗" not in ded_default
    assert "Lean 4 #" not in ded_default

    # B. Partial overlay verifies both mapped (#72) and unmapped (Prove in Lean 4 ↗) live Tier 1/2 cards + Tier 3 exclusion
    base_roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    custom_roadmap = copy.deepcopy(base_roadmap)
    # Step cap116_rates back down so it stays the unmapped MCP-only Tier 2 example
    rates_module = next(m for m in custom_roadmap["modules"] if m["id"] == "cap116_rates")
    rates_module.update(tier="Tier 2 · Boundary Swept", needs_roles=["lean4"])
    rates_module["stages"]["lean4"] = "open"
    for m in custom_roadmap["modules"]:
        if m["id"] == "cap112_deductions":
            m["tier"] = "Tier 1 · Official Vectors"
            m["stages"]["lean4"] = "open"
            m["needs_roles"] = ["lean4"]
        elif m["id"] == "mcp_progressive_router_audit":
            m["tier"] = "Tier 2 · Boundary Swept"
            m["stages"]["lean4"] = "open"
            m["needs_roles"] = ["lean4"]
    if not any(p["id"] == "agent_economics" for p in custom_roadmap["pillars"]):
        custom_roadmap["pillars"].append(
            {
                "id": "agent_economics",
                "name_en": "Agent Economics & Demand Index",
                "name_zh": "智能體代幣經濟與需求指數",
            }
        )
    if not any(m["id"] == "mcp_progressive_router_audit" for m in custom_roadmap["modules"]):
        custom_roadmap["modules"].append(
            {
                "id": "mcp_progressive_router_audit",
                "pillar": "agent_economics",
                "cap": "MCP Spec 2025-03-26",
                "effective": "2026-12",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Progressive Compact Router (?profile=compact), Regime Comparator & Draft Auditor",
                "title_zh": "漸進式精簡路由器（?profile=compact）、跨制度比較器及閉環草稿核實器",
                "summary_en": "Collapses tool schemas behind 4 meta-tools, compares 2-8 elections, and audits draft claims.",
                "summary_zh": "摺疊工具介面為 4 項元工具並核實草稿。",
                "stages": {
                    "vectors": "done",
                    "fact_pin": "done",
                    "python": "done",
                    "lean4": "open",
                },
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_rules_audit_draft",
            }
        )

    rm_file = tmp_path / "roadmap.json"
    rm_file.write_text(json.dumps(custom_roadmap, ensure_ascii=False, indent=2), encoding="utf-8")

    overlay_file = tmp_path / "roadmap_issues.json"
    overlay_file.write_text(
        json.dumps(
            {
                "schema_version": "1.0.0",
                "issues": {
                    "mcp_progressive_router_audit": {"lean_issue": 72},
                },
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(emit_pages, "ROADMAP_PATH", rm_file)
    monkeypatch.setattr(emit_pages, "ROADMAP_ISSUES_PATH", overlay_file)

    outputs = emit_pages.build_outputs()
    emit_pages.validate_compiled_outputs(outputs)
    rendered_html = outputs["index.html"]

    # 1. Mapped live Tier 2 rule renders direct Lean 4 #72 link alongside MCP badge
    router_card = _extract_card_by_title(
        rendered_html,
        "Progressive Compact Router (?profile=compact), Regime Comparator & Draft Auditor",
    )
    assert "MCP · hk_rules_audit_draft" in router_card
    assert "https://github.com/DUCKJAIII/hk-rules-mcp/issues/72" in router_card
    assert "<span class='lang-en'>Lean 4 #72 ↗</span><span class='lang-zh'>Lean 4 #72 ↗</span>" in router_card
    assert "Prove in Lean 4 ↗" not in router_card

    # 2. Unmapped live Tier 2 rule (MCP-only) renders Prove in Lean 4 claim link with marker & template sections
    rates_card = _extract_card_by_title(rendered_html, "Progressive Residential Rates (5% / 8% / 12%)")
    assert "MCP · hk_property_rates_eval" in rates_card
    assert "<span class='lang-en'>Prove in Lean 4 ↗</span><span class='lang-zh'>認領 Lean 4 證明 ↗</span>" in rates_card
    href_match = re.search(r"href='([^']+/issues/new\?[^']+)'", rates_card)
    assert href_match is not None
    claim_url = html.unescape(href_match.group(1))
    assert "/issues/new?labels=help%20wanted&" in claim_url
    parsed_qs = parse_qs(urlparse(claim_url).query)
    assert parsed_qs["labels"] == ["help wanted"]
    assert parsed_qs["title"] == [
        "[Help Wanted] Lean 4.36.0 Formalization & Differential Parity for Cap. 116 (cap116_rates)"
    ]
    claim_body = parsed_qs["body"][0]
    assert "<!-- hk-rules-backlog: cap116_rates:lean4 -->" in claim_body
    assert "`hk_property_rates_eval`" in claim_body
    assert ".lake/build/ChecksGen.lean" in claim_body
    assert "hk_rules_mcp/lean_kinds/" in claim_body
    assert "def cliCommands" in claim_body
    assert "tests/test_lean_parity.py" in claim_body

    # 3. Unmapped live Tier 1 rule with browser calculator keeps Open Schedule + Calculator AND appends Prove in Lean 4
    ded_card = _extract_card_by_title(
        rendered_html,
        "IRD Shared-Cap Deductions (QDAP + TVC / VHIS / Domestic Rent)",
    )
    assert "Open Schedule ↓" in ded_card
    assert "Calculator →" in ded_card
    assert "Prove in Lean 4 ↗" in ded_card
    assert unquote(ded_card).count("<!-- hk-rules-backlog: cap112_deductions:lean4 -->") == 1

    # 4. Live Tier 3 (lean4 == "done") rules render NO Lean 4 claim button or Lean 4 issue link
    for tier3_title in (
        "Stamp Duty (6.5% Residential, Scale 3, Stock & Lease)",
        "Continuous Contract “468” Rule",
        "IRD Salaries & Two-Tier Profits Tax",
        "Deposit Protection (HK$800,000 Limit & Joint Accounts)",
        "Schedule 16D Pod Carried Interest & Pillar Two Delinking",
    ):
        t3_card = _extract_card_by_title(rendered_html, tier3_title)
        assert "Prove in Lean 4 ↗" not in t3_card
        assert "認領 Lean 4 證明 ↗" not in t3_card
        assert "Lean 4 #" not in t3_card

    # 5. Missing overlay file degrades gracefully to {}
    missing_overlay = tmp_path / "nonexistent_overlay.json"
    assert emit_pages.load_roadmap_issue_overlay(missing_overlay) == {}


def test_collect_backlog_specs_and_hygiene_validation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    overlay = json.loads((REPO_ROOT / "roadmap_issues.json").read_text(encoding="utf-8"))

    # All seeded unclaimed Python chapters remain mapped; only unfiled lean4 specs pending automated sync may appear.
    specs_with_overlay = sync_backlog.collect_backlog_specs(roadmap, overlay)
    assert all(sp["track"] == "lean4" for sp in specs_with_overlay)
    for sp in specs_with_overlay:
        sync_backlog.validate_issue_spec_hygiene(sp)

    # Every spec emitted from live roadmap.json (without overlay) passes strict hygiene
    for sp in sync_backlog.collect_backlog_specs(roadmap, {}):
        sync_backlog.validate_issue_spec_hygiene(sp)

    # Decoupled synthetic fixture ensures both python and lean4 track emission remain covered
    # even when live roadmap.json eventually promotes its final unclaimed chapter to live
    synthetic_roadmap: dict[str, Any] = {
        "version": "0.1.0",
        "repository": "https://github.com/DUCKJAIII/hk-rules-mcp",
        "pillars": [
            {"id": "securities", "name_en": "Securities & Market Rules", "name_zh": "證券及市場規則"},
            {"id": "tax", "name_en": "Taxation & Revenue", "name_zh": "稅務與扣稅"},
        ],
        "modules": [
            {
                "id": "synth_unclaimed_rule",
                "pillar": "securities",
                "cap": "Cap. 571",
                "effective": "2026",
                "status": "unclaimed",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Synthetic Unclaimed Securities Gate",
                "title_zh": "合成未認領證券門檻",
                "summary_en": "Clean-room synthetic evaluator fixture.",
                "summary_zh": "潔淨室合成評估器。",
                "stages": {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"},
                "needs_roles": ["vectors", "fact_pin", "python"],
                "trap_en": "Synthetic off-by-one boundary trap.",
                "trap_zh": "合成邊界陷阱。",
                "source_hint": "https://www.elegislation.gov.hk/hk/cap571",
            },
            {
                "id": "synth_live_tier2_rule_a",
                "pillar": "tax",
                "cap": "Cap. 112",
                "effective": "2026",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Synthetic Live Tax Rule A",
                "title_zh": "合成已上線稅務規則 A",
                "summary_en": "Evaluates synthetic tax bracket A.",
                "summary_zh": "計算合成稅階 A。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_tax_eval",
            },
            {
                "id": "synth_live_tier2_rule_b",
                "pillar": "tax",
                "cap": "Cap. 112",
                "effective": "2026",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Synthetic Live Tax Rule B",
                "title_zh": "合成已上線稅務規則 B",
                "summary_en": "Evaluates synthetic tax bracket B.",
                "summary_zh": "計算合成稅階 B。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_depreciation_eval",
            },
        ],
    }
    synth_rm_path = tmp_path / "synthetic_roadmap.json"
    synth_rm_path.write_text(json.dumps(synthetic_roadmap, ensure_ascii=False, indent=2), encoding="utf-8")

    specs = sync_backlog.collect_backlog_specs(synthetic_roadmap, {})
    py_specs = [s for s in specs if s["track"] == "python"]
    lean_specs = [s for s in specs if s["track"] == "lean4"]
    assert len(py_specs) == 1
    assert len(lean_specs) == 2

    for sp in specs:
        sync_backlog.validate_issue_spec_hygiene(sp)
        if sp["track"] == "python":
            assert sp["labels"] == ["good first issue"]
            assert sp["title"].startswith("[Good First Issue]")
            assert f"<!-- hk-rules-backlog: {sp['module_id']}:python -->" in sp["body"]
        else:
            assert sp["labels"] == ["help wanted"]
            assert sp["title"].startswith("[Help Wanted] Lean 4.36.0")
            assert f"<!-- hk-rules-backlog: {sp['module_id']}:lean4 -->" in sp["body"]

    # CLI --dry-run with empty overlay, --track, and --limit works cleanly on synthetic fixture
    empty_ov = tmp_path / "empty_overlay.json"
    rc = sync_backlog.main(
        [
            "--roadmap",
            str(synth_rm_path),
            "--overlay",
            str(empty_ov),
            "--track",
            "lean4",
            "--limit",
            "2",
            "--dry-run",
        ]
    )
    assert rc == 0
    cli_out = capsys.readouterr().out
    assert "DRY-RUN: 2 of 2" in cli_out

    # Reject paid-reward terms
    for bad_phrase in ("bou" + "nty", "paid reward", "cash prize"):
        bad_paid = dict(specs[0], body=specs[0]["body"] + f"\nIncludes a {bad_phrase} for completion.")
        with pytest.raises(ValueError, match="paid-reward"):
            sync_backlog.validate_issue_spec_hygiene(bad_paid)

    # Reject non-HTTPS source hints and plain http:// URLs
    bad_http_hint = dict(specs[0], source_hint="http://www.ird.gov.hk/eng/tax/")
    with pytest.raises(ValueError, match="Non-HTTPS"):
        sync_backlog.validate_issue_spec_hygiene(bad_http_hint)

    bad_http_body = dict(
        specs[0],
        source_hint="https://www.ird.gov.hk/",
        body=specs[0]["body"] + "\nReference: http://www.elegislation.gov.hk/hk/cap112",
    )
    with pytest.raises(ValueError, match="Non-HTTPS"):
        sync_backlog.validate_issue_spec_hygiene(bad_http_body)

    # Reject missing or mismatched marker
    bad_marker = dict(specs[0], body="## Body without HTML backlog marker\n")
    with pytest.raises(ValueError, match="marker"):
        sync_backlog.validate_issue_spec_hygiene(bad_marker)


def test_match_existing_issues_idempotency_issue72_pacing_and_overlay_persistence(tmp_path: Path) -> None:
    sample_roadmap: dict[str, Any] = {
        "version": "0.1.0",
        "repository": "https://github.com/DUCKJAIII/hk-rules-mcp",
        "pillars": [
            {"id": "property", "name_en": "Property & Conveyancing", "name_zh": "物業與轉易"},
            {"id": "securities", "name_en": "Securities & Market Rules", "name_zh": "證券及市場規則"},
            {"id": "accounting", "name_en": "Accounting & Financial Reporting", "name_zh": "會計及財務匯報"},
            {"id": "agent_economics", "name_en": "Agent Economics & Demand Index", "name_zh": "智能體代幣經濟與需求指數"},
        ],
        "modules": [
            {
                "id": "mcp_progressive_router_audit",
                "pillar": "agent_economics",
                "cap": "MCP Spec 2025-03-26",
                "effective": "2026-12",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Progressive Compact Router & Draft Auditor",
                "title_zh": "漸進式精簡路由器及草稿核實器",
                "summary_en": "Batch claim reconciliation and scenario comparator.",
                "summary_zh": "批量核實及方案比較。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_rules_audit_draft",
            },
            {
                "id": "cap116_rates",
                "pillar": "property",
                "cap": "Cap. 116",
                "effective": "2025-01-01",
                "status": "live",
                "tier": "Tier 2 · Boundary Swept",
                "title_en": "Progressive Residential Rates (5% / 8% / 12%)",
                "title_zh": "住宅物業累進差餉",
                "summary_en": "Computes domestic progressive rates.",
                "summary_zh": "計算住宅累進差餉。",
                "stages": {"vectors": "done", "fact_pin": "done", "python": "done", "lean4": "open"},
                "needs_roles": ["lean4"],
                "mcp_tool": "hk_property_rates_eval",
            },
            {
                "id": "hkex_ch14_notifiable",
                "pillar": "securities",
                "cap": "HKEX MB Ch. 14",
                "effective": "2026",
                "status": "unclaimed",
                "tier": "Tier 1 + Pin",
                "title_en": "HKEX Chapter 14 Five-Ratio Size Tests",
                "title_zh": "港交所第 14 章五項百分比率測試",
                "summary_en": "Computes five notifiable transaction size ratios.",
                "summary_zh": "計算五項百分比率。",
                "stages": {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"},
                "needs_roles": ["vectors", "fact_pin", "python"],
                "trap_en": "LLMs conflate 25%, 75%, and 100% thresholds.",
                "trap_zh": "混淆百分比率門檻。",
                "source_hint": "https://en-rules.hkex.com.hk/rulebook/chapter-14-notifiable-transactions",
            },
            {
                "id": "cap622_sch3_reporting_exemption",
                "pillar": "accounting",
                "cap": "Cap. 622 Sch. 3",
                "effective": "2026",
                "status": "unclaimed",
                "tier": "Tier 1 + Pin",
                "title_en": "Cap. 622 Schedule 3 Reporting Exemption",
                "title_zh": "《公司條例》附表 3 簡明報告豁免",
                "summary_en": "Evaluates 2-of-3 SME reporting exemption gates.",
                "summary_zh": "評估簡明報告豁免。",
                "stages": {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"},
                "needs_roles": ["vectors", "fact_pin", "python"],
                "trap_en": "LLMs miss the 2-consecutive-year transition rule.",
                "trap_zh": "忽略連續兩年過渡條款。",
                "source_hint": "https://www.elegislation.gov.hk/hk/cap622",
            },
        ],
    }

    rm_path = tmp_path / "roadmap.json"
    ov_path = tmp_path / "roadmap_issues.json"
    rm_path.write_text(json.dumps(sample_roadmap, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    remote_issues: list[dict[str, Any]] = [
        {
            "number": 70,
            "state": "open",
            "title": "Lean 4 & hk_rules_audit_draft PR",
            "body": "<!-- hk-rules-backlog: hkex_ch14_notifiable:python -->",
            "pull_request": {"url": "https://api.github.com/repos/DUCKJAIII/hk-rules-mcp/pulls/70"},
        },
        {
            "number": 72,
            "state": "open",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Formal Reconciliation Proofs for hk_rules_audit_draft & hk_rules_compare",
            "body": "Formalize HKRules/Kernel/ClaimAudit.lean for `hk_rules_audit_draft` and `hk_rules_compare`.",
        },
        {
            "number": 78,
            "state": "closed",
            "author_association": "OWNER",
            "title": "[Help Wanted] Lean 4.36.0 Formalization & Differential Parity for Cap. 116 (cap116_rates)",
            "body": "<!-- hk-rules-backlog: cap116_rates:lean4 -->\nCompleted in PR.",
        },
    ]

    specs = sync_backlog.collect_backlog_specs(sample_roadmap, {})
    matched, to_create = sync_backlog.match_existing_issues(specs, remote_issues)
    assert matched == {
        ("mcp_progressive_router_audit", "lean4"): 72,
        ("cap116_rates", "lean4"): 78,
    }
    assert [(s["module_id"], s["track"]) for s in to_create] == [
        ("hkex_ch14_notifiable", "python"),
        ("cap622_sch3_reporting_exemption", "python"),
    ]

    created_payloads: list[dict[str, Any]] = []
    sleep_calls: list[int] = []

    def fake_fetch(_repo: str) -> list[dict[str, Any]]:
        return list(remote_issues)

    def fake_create(_repo: str, spec: dict[str, Any]) -> int:
        created_payloads.append(spec)
        new_num = 100 + len(created_payloads)
        remote_issues.append(
            {
                "number": new_num,
                "state": "open",
                "author_association": "OWNER",
                "title": spec["title"],
                "body": spec["body"],
            }
        )
        return new_num

    # First --apply run matches #72 and #78, creates #101 and #102 with 2s pacing, and writes roadmap_issues.json
    res1 = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        apply=True,
        fetch_issues_fn=fake_fetch,
        create_issue_fn=fake_create,
        sleep_fn=sleep_calls.append,
    )
    assert res1["matched"] == {
        ("mcp_progressive_router_audit", "lean4"): 72,
        ("cap116_rates", "lean4"): 78,
    }
    assert res1["created"] == {
        ("hkex_ch14_notifiable", "python"): 101,
        ("cap622_sch3_reporting_exemption", "python"): 102,
    }
    assert len(created_payloads) == 2
    assert sleep_calls == [2]

    saved_overlay = json.loads(ov_path.read_text(encoding="utf-8"))
    assert saved_overlay == {
        "schema_version": "1.0.0",
        "issues": {
            "cap116_rates": {"lean_issue": 78},
            "cap622_sch3_reporting_exemption": {"issue": 102},
            "hkex_ch14_notifiable": {"issue": 101},
            "mcp_progressive_router_audit": {"lean_issue": 72},
        },
    }

    # Second --apply run is completely idempotent (0 specs pending, 0 creations)
    res2 = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        apply=True,
        fetch_issues_fn=fake_fetch,
        create_issue_fn=fake_create,
        sleep_fn=sleep_calls.append,
    )
    assert res2["specs_total"] == 0
    assert res2["created"] == {}
    assert len(created_payloads) == 2

    # Even if roadmap_issues.json is deleted, re-running --apply matches all 4 issues remotely and creates 0 duplicates
    ov_path.unlink()
    res3 = sync_backlog.run_sync(
        roadmap_path=rm_path,
        overlay_path=ov_path,
        apply=True,
        write_roadmap=True,
        fetch_issues_fn=fake_fetch,
        create_issue_fn=fake_create,
        sleep_fn=sleep_calls.append,
    )
    assert res3["created"] == {}
    assert res3["matched"] == {
        ("mcp_progressive_router_audit", "lean4"): 72,
        ("cap116_rates", "lean4"): 78,
        ("hkex_ch14_notifiable", "python"): 101,
        ("cap622_sch3_reporting_exemption", "python"): 102,
    }
    updated_rm = json.loads(rm_path.read_text(encoding="utf-8"))
    rm_by_id = {m["id"]: m for m in updated_rm["modules"]}
    assert rm_by_id["mcp_progressive_router_audit"]["lean_issue"] == 72
    assert rm_by_id["cap116_rates"]["lean_issue"] == 78
    assert rm_by_id["hkex_ch14_notifiable"]["issue"] == 101
    assert rm_by_id["hkex_ch14_notifiable"]["status"] == "open"
    assert rm_by_id["cap622_sch3_reporting_exemption"]["issue"] == 102
    assert rm_by_id["cap622_sch3_reporting_exemption"]["status"] == "open"



def test_live_roadmap_tier3_ch14_sch3_demand_index_and_wave3_pages_cards() -> None:
    src_path = REPO_ROOT / "scripts" / "check_roadmap_drift.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            raise AssertionError(f"Float literal {node.value!r} found in check_roadmap_drift.py line {node.lineno}")
        if isinstance(node, ast.Name) and node.id == "float":
            raise AssertionError(f"float() reference found in check_roadmap_drift.py line {node.lineno}")

    roadmap_doc = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))
    assert roadmap_drift.find_roadmap_drift(roadmap_doc) == []
    assert roadmap_drift.main(["--roadmap", str(REPO_ROOT / "roadmap.json")]) == 0

    rendered_html = emit_pages.build_outputs()["index.html"]
    for tier3_title, expected_tool in (
        ("HKEX Chapter 14 Five-Ratio Size Tests (Notifiable Transactions)", "hk_hkex_ch14_notifiable_eval"),
        ("Cap. 622 Schedule 3 Reporting Exemption (SME-FRS 2-of-3 Size Gates)", "hk_cap622_sch3_reporting_eval"),
    ):
        card = _extract_card_by_title(rendered_html, tier3_title)
        assert "Live · Tier 3" in card
        assert f"MCP · {expected_tool}" in card
        assert "Prove in Lean 4 ↗" not in card
        assert "Lean 4 #" not in card

    # Issue #143: the NAR1 42-day / rollover / band path is proved in Lean, so the card no longer links #143.
    nar1_card = _extract_card_by_title(rendered_html, "NAR1 & 1823 Holiday Rollovers")
    assert "Live · Tier 3" in nar1_card
    assert "Prove in Lean 4 ↗" not in nar1_card
    assert "Lean 4 #" not in nar1_card

    for agent_econ_title, expected_tool in (
        ("Zero-PII Hong Kong Agentic Statutory Demand Index (MIT)", "hk_rules_demand_index"),
        ("Progressive Compact Router (?profile=compact), Regime Comparator & Draft Auditor", "hk_rules_audit_draft"),
    ):
        ae_card = _extract_card_by_title(rendered_html, agent_econ_title)
        assert "Live · Tier 3" in ae_card
        assert f"MCP · {expected_tool}" in ae_card
        assert "Prove in Lean 4 ↗" not in ae_card
        assert "Lean 4 #" not in ae_card

    for tier3_wave3_title, expected_tool in (
        ("Cap. 571N SFC Financial Resources Rules (FRR) Paid-Up & Liquid-Capital Floors (Types 1, 4 & 9)", "hk_sfc_frr_capital_eval"),
        ("Cap. 282 Employees' Compensation 17 Apr 2025 Ceilings, Multipliers & s.40 Insurance Cover", "hk_employees_comp_eval"),
        ("Cap. 571D Professional Investor Portfolio Gates (HK$8M / HK$40M) & Cap. 32 Sch. 17 Private Placement Safe Harbours", "hk_pi_private_placement_eval"),
        ("HKEX Chapter 14A Connected Transactions De Minimis & Partial-Exemption Gates", "hk_hkex_ch14a_connected_eval"),
        ("Cap. 622 Part 6 Distributable Profits (s.297 vs. s.298 Listed Haircut) & s.379(3) Consolidation Gates", "hk_cap622_accounting_gates_eval"),
        ("Cap. 112 Part 4AA BEPS 2.0 Pillar Two HKMTT 15% Top-Up, CbCR Safe Harbours (16%→17%) & SBIE Ladder", "hk_hkmtt_pillar2_eval"),
        ("Cap. 380 Protection of Wages on Insolvency Fund (PWIF) 21 Mar 2025 HK$200k+50% SP Cap & 4-Head Limits", "hk_pwif_insolvency_eval"),
        ("HKMA 16 Oct 2024 Uniform 70% LTV / 50% DSR Gate & HKMC MIP 80%/90% High-LTV Notches", "hk_mortgage_ltv_dsr_eval"),
        ("New Capital Investment Entrant Scheme (New CIES) HK$30M Portfolio, Real-Estate Sub-Caps & 1 Mar 2026 FIHV Gates", "hk_new_cies_eval"),
        ("Cap. 57 Sickness Allowance (4-Day Gate & 120d Cap), 14-Week Maternity HK$80k Cap & 5-Day Paternity Pay", "hk_sickness_parental_leave_eval"),
        ("Cap. 91 & Cap. 91B Legal Aid Financial Eligibility (4 Dec 2026 HK$461,370 OLAS / HK$2,306,830 SLAS & Age-60 Disregard)", "hk_legal_aid_means_eval"),
        ("Cap. 117 Stock Transfer (0.1% Per Note + HK$5) & Lease Term-Tier Stamp Duty", "hk_stamp_duty_eval"),
        ("Cap. 112 Sch. 45 R&D Super-Deduction (300% / 200%) & Sch. 17FD 5% Patent Box Nexus Regime", "hk_rd_patent_box_eval"),
        ("Cap. 619 Competition Ordinance Conduct Rule Turnover Safe Harbours (HK$200M / HK$40M) & s.93 Penalty Cap", "hk_cap619_competition_eval"),
        ("Cap. 115A Specified Talent & Capital Scheme Two-Tier Visa Fees (26 Feb 2025 HK$600 App + HK$600 / HK$1,300 180-Day Cliff)", "hk_immd_scheme_fees_eval"),
        ("Cap. 344 Building Management (13 Jul 2025) High-Value Tender, HK$30k/Flat Works & In-Person Quorum Gates", "hk_cap344_bmo_procurement_eval"),
        ("SFC Takeovers Code Rule 26.1 Mandatory General Offer (30% Trigger & 2% 12-Month Creeper)", "hk_sfc_takeovers_r26_eval"),
        ("Cap. 571 Part XV Disclosure of Interests (5% Threshold, Whole-Pct Crossing & 1% Short Position)", "hk_cap571_doi_eval"),
        ("Cap. 330 Motor Vehicle First Registration Tax Brackets & 1 Apr 2026 Electric Private Car Concession Expiry", "hk_vehicle_frt_eval"),
        ("Stablecoins Ordinance (Cap. 656, 1 Aug 2025) HKMA FRS Capital (HK$25M), 100% Frozen-Inclusive Reserve & Retail Gates", "hk_stablecoin_frs_eval"),
        ("Cap. 652 Construction Industry Security of Payment Ordinance (28 Aug 2025 HK$5M/HK$500k Cascade, Void Pay-When-Paid & Adjudication Clocks)", "hk_cap652_cispo_eval"),
        ("HKEX 1 Jan 2026 Ongoing Public Float Gates (HK$1B + 10% Alternative Threshold, A+H 5% Limb & 18m/12m Cure Clocks)", "hk_hkex_public_float_eval"),
        ("Cap. 112 Special Corporate Regimes: QCTC 8.25%, 2024 Aircraft Leasing Reform & Dec 2026 Ship Leasing (0% / 8.25% / 15%)", "hk_corporate_concession_eval"),
        ("Cap. 622 Part 5 Court-Free Capital Reduction & Buy-Back Out of Capital (15d SR & 5–7w Window) & s.283 5% Financial Assistance", "hk_share_capital_part5_eval"),
        ("HKPC BUD Fund (14 Mar 2025 1:3 Matching, 15 Jun 2026 HK$150k Easy BUD & 1 Jul 2026 EMF Merger) & TVP Sunset Gates", "hk_sme_grant_bud_eval"),
    ):
        card = _extract_card_by_title(rendered_html, tier3_wave3_title)
        assert "Live · Tier 3" in card
        assert f"MCP · {expected_tool}" in card
        assert "Prove in Lean 4 ↗" not in card
        assert "Lean 4 #" not in card

    oala_wfa_card = _extract_card_by_title(
        rendered_html,
        "SWD Old Age Living Allowance (1 Feb 2026 HK$4,345) & WFSFAA Working Family Allowance (2026/27) "
        "Benefit-Cliff Compositor",
    )
    assert "Live · Tier 3" in oala_wfa_card
    assert "MCP · hk_oala_wfa_eval" in oala_wfa_card
    assert "Prove in Lean 4 ↗" not in oala_wfa_card and "Lean 4 #" not in oala_wfa_card
    assert "Open · #170" not in rendered_html

    money_lenders_card = _extract_card_by_title(
        rendered_html,
        "Cap. 163 Money Lenders Effective Interest Caps (30 Dec 2022 48% / 36% Reform), s.22 No-Compound Gate & 1 Aug 2026 Low-Income DSR Caps",
    )
    assert "Live · Tier 3" in money_lenders_card
    assert "MCP · hk_money_lenders_eval" in money_lenders_card
    assert "Prove in Lean 4 ↗" not in money_lenders_card and "Lean 4 #" not in money_lenders_card
    assert "Open · #174" not in rendered_html

    cr109_card = _extract_card_by_title(
        rendered_html,
        "Cap. 7 Part IV Domestic Tenancy Form CR109 (s.119L 1-Month Free vs HK$310 Late Fee & Rent-Action Bar) & s.117(3) 15-Day Forfeiture Gate",
    )
    assert "Live · Tier 3" in cr109_card
    assert "MCP · hk_tenancy_cr109_eval" in cr109_card
    assert "Prove in Lean 4 ↗" not in cr109_card and "Lean 4 #" not in cr109_card
    assert "Open · #176" not in rendered_html

    compulsory_sale_card = _extract_card_by_title(
        rendered_html, "Cap. 545 Compulsory Sale for Redevelopment (6 Dec 2024 65%–90% Thresholds & 7 Designated Areas)"
    )
    assert "Live · Tier 3" in compulsory_sale_card
    assert "MCP · hk_compulsory_sale_eval" in compulsory_sale_card
    assert "Prove in Lean 4 ↗" not in compulsory_sale_card and "Lean 4 #" not in compulsory_sale_card
    assert "Open · #182" not in rendered_html

    privacy_card = _extract_card_by_title(
        rendered_html, "Cap. 486 PDPO 40-Day Data Access Request Gate, Part 6A Direct Marketing Tiers & s.66M Doxxing Cessation"
    )
    assert "Live · Tier 3" in privacy_card
    assert "MCP · hk_pdpo_compliance_eval" in privacy_card
    assert "Open · #184" not in rendered_html

    maintenance_card = _extract_card_by_title(
        rendered_html, "Cap. 192 Maintenance Arrears Piecewise Judgment Interest (s.28AA), 100% Surcharge Cap & AIO Wage Priority"
    )
    assert "Live · Tier 3" in maintenance_card
    assert "MCP · hk_maintenance_arrears_eval" in maintenance_card
    assert "Prove in Lean 4 ↗" not in maintenance_card and "Lean 4 #" not in maintenance_card
    assert "Open · #185" not in rendered_html

    eoy_card = _extract_card_by_title(
        rendered_html,
        "Cap. 57 Part IIA End-of-Year Payment (ss.11A–11F Probation/Pro-Rata Split) & s.32 Wage-Deduction Dual/50% Ceilings",
    )
    assert "Live · Tier 3" in eoy_card
    assert "MCP · hk_cap57_eoy_deductions_eval" in eoy_card
    assert "Prove in Lean 4 ↗" not in eoy_card and "Lean 4 #" not in eoy_card
    assert "Open · #171" not in rendered_html

    safety_card = _extract_card_by_title(
        rendered_html,
        "Cap. 123 MBIS (30-Year) & MWIS (10-Year) Inspection Gates, <=3-Storey Domestic Exemption & Cap. 572 Pre-1987 Fire Safety Cutoff",
    )
    assert "Live · Tier 3" in safety_card
    assert "MCP · hk_building_safety_eval" in safety_card
    assert "Prove in Lean 4 ↗" not in safety_card and "Lean 4 #" not in safety_card
    assert "Open · #177" not in rendered_html

    forum_card = _extract_card_by_title(
        rendered_html,
        "Employment Dispute Forum Router: Cap. 453 MECAB (<=10 Claimants / <=HK$15k / 12m Bar) vs Cap. 25 Labour Tribunal "
        "(6y Limit & ss.32I/32J Bars)",
    )
    assert "Live · Tier 3" in forum_card
    assert "MCP · hk_employment_tribunal_eval" in forum_card
    assert "Prove in Lean 4 ↗" not in forum_card and "Lean 4 #" not in forum_card
    assert "Open · #175" not in rendered_html

    intestacy_card = _extract_card_by_title(
        rendered_html,
        "Cap. 73 Intestates' Estates Distribution Waterfall (HK$500k / HK$1M Spouse Legacy) & Cap. 10 Small-Estate Gates "
        "(HK$50k / HK$150k)",
    )
    assert "Live · Tier 3" in intestacy_card
    assert "MCP · hk_intestacy_probate_eval" in intestacy_card
    assert "Prove in Lean 4 ↗" not in intestacy_card and "Lean 4 #" not in intestacy_card
    assert "Open · #173" not in rendered_html

    helper_card = _extract_card_by_title(
        rendered_html,
        "Foreign Domestic Helper (FDH) ID 407 Package (3 Oct 2026 HK$5,220 MAW, HK$1,236 Food Floor, SMW/MPF Exemptions & "
        "10% Agency Cap)",
    )
    assert "Live · Tier 3" in helper_card
    assert "MCP · hk_fdh_contract_eval" in helper_card
    assert "Prove in Lean 4 ↗" not in helper_card and "Lean 4 #" not in helper_card
    assert "Open · #172" not in rendered_html

    levy_card = _extract_card_by_title(
        rendered_html,
        "Cap. 41J Insurance Levy Caps and Code of Banking Practice ss. 37 and 39 (s. 39.3 Card Loss Limit up to HK$500)",
    )
    assert "Live · Tier 3" in levy_card
    assert "MCP · hk_ia_levy_card_cap_eval" in levy_card
    assert "Prove in Lean 4 ↗" not in levy_card and "Lean 4 #" not in levy_card
    assert "Open · #192" not in rendered_html

    insolvency_card = _extract_card_by_title(
        rendered_html,
        "Cap. 6 Bankruptcy & Cap. 32 Winding-Up: HK$10k 21-Day Statutory Demand, 4y/5y/8y Discharge & Clawback Windows",
    )
    assert "Live · Tier 3" in insolvency_card
    assert "MCP · hk_insolvency_gates_eval" in insolvency_card
    assert "Prove in Lean 4 ↗" not in insolvency_card and "Lean 4 #" not in insolvency_card
    assert "Open · #188" not in rendered_html

    customs_card = _extract_card_by_title(
        rendered_html,
        "Cap. 109 Dutiable Commodities: 16 Oct 2024 Two-Tier >30% Liquor Duty (>1L Normalization), Tobacco & Passenger Gates",
    )
    assert "Live · Tier 3" in customs_card
    assert "MCP · hk_customs_duty_eval" in customs_card
    assert "Prove in Lean 4 ↗" not in customs_card and "Lean 4 #" not in customs_card
    assert "Open · #187" not in rendered_html

    traffic_card = _extract_card_by_title(
        rendered_html,
        "Cap. 237 (+25%) & Cap. 240 (+50%) 1 Jan 2026 Traffic Fixed Penalties, Cap. 375 15-Point DOP & P-Plate Gates",
    )
    assert "Live · Tier 3" in traffic_card
    assert "MCP · hk_traffic_penalty_eval" in traffic_card
    assert "Prove in Lean 4 ↗" not in traffic_card and "Lean 4 #" not in traffic_card
    assert "Open · #183" not in rendered_html

    fsie_card = _extract_card_by_title(
        rendered_html,
        "Cap. 112 FSIE Regime (2024 Expanded Disposal Gains) & Participation Exemption (5% / 12m / 15% Subject-to-Tax)",
    )
    assert "Live · Tier 2" in fsie_card
    assert "MCP · hk_cap112_fsie_eval" in fsie_card
    assert "Open · #275" not in rendered_html

    redom_card = _extract_card_by_title(
        rendered_html,
        "Cap. 622 Inward Company Re-domiciliation (23 May 2025: 12m Solvency, 75% Vote, 120d Exit) & s. 750 Deregistration Gates",
    )
    assert "Live · Tier 2" in redom_card
    assert "MCP · hk_cap622_redomiciliation_eval" in redom_card
    assert "Prove in Lean 4 ↗" in redom_card or "Lean 4 #" in redom_card
    assert "Open · #279" not in rendered_html

    svf_card = _extract_card_by_title(
        rendered_html,
        "Cap. 584 Stored Value Facilities (SVF) Licensing (HK$25M Capital, 100% Float) & HK$3k / HK$8k / HK$25k KYC Caps",
    )
    assert "Live · Tier 2" in svf_card
    assert "MCP · hk_cap584_svf_eval" in svf_card
    assert "Open · #284" not in rendered_html

    limitation_card = _extract_card_by_title(
        rendered_html,
        "Cap. 347 Statutory Limitation Clocks (2y/3y/6y/12y) & Cap. 336 District Court (HK$3M / HK$320k RV) vs. CFI Civil Forum Router",
    )
    assert "Live · Tier 3" in limitation_card
    assert "MCP · hk_limitation_civil_forum_eval" in limitation_card
    assert "Prove in Lean 4 ↗" not in limitation_card and "Lean 4 #" not in limitation_card
    assert "Open · #280" not in rendered_html

    first_hand_card = _extract_card_by_title(
        rendered_html,
        "Cap. 621 First-Hand Residential Sales: 5% Preliminary Deposit Forfeiture, 5-Working-Day ASP & 3d/7d Disclosure Clocks",
    )
    assert "Live · Tier 3" in first_hand_card
    assert "MCP · hk_first_hand_sales_eval" in first_hand_card
    assert "Prove in Lean 4 ↗" not in first_hand_card and "Lean 4 #" not in first_hand_card
    assert "Open · #281" not in rendered_html

    provisional_card = _extract_card_by_title(
        rendered_html,
        "Cap. 112 Provisional Tax Holdover (90% Test, 28d/14d Cutoffs), s. 71(5)/(5A) 5%/10% Surcharges & s. 82A 3x Ceiling",
    )
    assert "Live · Tier 3" in provisional_card
    assert "MCP · hk_provisional_tax_holdover_eval" in provisional_card
    assert "Prove in Lean 4 ↗" not in provisional_card and "Lean 4 #" not in provisional_card
    assert "Open · #276" not in rendered_html

    land_registration_card = _extract_card_by_title(
        rendered_html,
        "Cap. 128 Land Registration 1-Month Priority Relation-Back (s. 5) & Cap. 128B 2025–2027 Phased Fee Schedule (HK$750k Cliff)",
    )
    assert "Live · Tier 3" in land_registration_card
    assert "MCP · hk_land_registration_eval" in land_registration_card
    assert "Prove in Lean 4 ↗" not in land_registration_card and "Lean 4 #" not in land_registration_card
    assert "Open · #282" not in rendered_html

    hkex_18c_card = _extract_card_by_title(
        rendered_html,
        "HKEX Listing Eligibility: Main Board LR 8.05 Tests, GEM 2024 R&D Route & Ch. 18C Specialist Tech (HK$4B / HK$8B)",
    )
    assert "Live · Tier 2" in hkex_18c_card
    assert "MCP · hk_hkex_listing_eligibility_eval" in hkex_18c_card
    assert "Prove in Lean 4 ↗" in hkex_18c_card or "Lean 4 #" in hkex_18c_card
    assert "Open · #283" not in rendered_html

    hotel_departure_card = _extract_card_by_title(
        rendered_html,
        "Cap. 348 Hotel Accommodation Tax (1 Jan 2025 3% Re-Imposition) & Cap. 140 Air Passenger Departure Tax (1 Oct 2025 HK$200)",
    )
    assert "Live · Tier 3" in hotel_departure_card
    assert "MCP · hk_hat_apdt_eval" in hotel_departure_card
    assert "Open · #277" not in rendered_html

    notice_card = _extract_card_by_title(
        rendered_html,
        "Cap. 57 Termination Notice & Wages in Lieu (ss. 6–7 Probation 0d/7d/1m) & s. 31E Statutory Lay-Off Triggers",
    )
    assert "Live · Tier 3" in notice_card
    assert "MCP · hk_cap57_notice_layoff_eval" in notice_card
    assert "Prove in Lean 4 ↗" not in notice_card and "Lean 4 #" not in notice_card
    assert "Open · #278" not in rendered_html

    mpf_default_card = _extract_card_by_title(
        rendered_html,
        "Cap. 485 MPF 10th-Day Saturday/Holiday Rollover, s.18 5% Default Surcharge, Penalty Tiers & 6 Early-Withdrawal Gates",
    )
    assert "Live · Tier 3" in mpf_default_card
    assert "MCP · hk_mpf_default_eval" in mpf_default_card

    for issue_num in (95, 98, 99, 100, 101, 103, 104, 148, 149, 150, 151, 152, 153, 186, 189, 190, 191, 193, 200, 201, 204, 205):
        assert f"Open · #{issue_num}" not in rendered_html


def test_roadmap_drift_ci_guard_catches_unclaimed_live_tools_and_unmapped_plugins(tmp_path: Path) -> None:
    base_roadmap = json.loads((REPO_ROOT / "roadmap.json").read_text(encoding="utf-8"))

    # 1. Stale unclaimed chapter whose plugin/mcp_tool is already live in KNOWN_TOOL_NAMES
    stale_unclaimed = copy.deepcopy(base_roadmap)
    for mod in stale_unclaimed["modules"]:
        if mod["id"] == "hkex_ch14_notifiable":
            mod["status"] = "unclaimed"
            mod["tier"] = "Tier 1 + Pin"
            mod["stages"] = {"vectors": "open", "fact_pin": "open", "python": "open", "lean4": "open"}
            break
    errs1 = roadmap_drift.find_roadmap_drift(stale_unclaimed)
    assert any("hkex_ch14_notifiable" in e and "hk_hkex_ch14_notifiable_eval" in e for e in errs1)

    stale_file = tmp_path / "stale_roadmap.json"
    stale_file.write_text(json.dumps(stale_unclaimed), encoding="utf-8")
    assert roadmap_drift.main(["--roadmap", str(stale_file)]) == 1

    # 2. Candidate slug colliding with KNOWN_TOOL_NAMES on an unclaimed chapter
    slug_collision = copy.deepcopy(base_roadmap)
    for mod in slug_collision["modules"]:
        if mod["id"] == "hkex_ch14a_connected":
            mod["candidate_slugs"] = ["hk_stamp_duty_eval"]
            break
    errs2 = roadmap_drift.find_roadmap_drift(slug_collision)
    assert any("hkex_ch14a_connected" in e and "hk_stamp_duty_eval" in e for e in errs2)

    # 3. Live plugin missing from roadmap.json
    missing_plugin = copy.deepcopy(base_roadmap)
    missing_plugin["modules"] = [m for m in missing_plugin["modules"] if m["id"] != "demand_index"]
    errs3 = roadmap_drift.find_roadmap_drift(missing_plugin)
    assert any("demand_index.py" in e and "hk_rules_demand_index" in e for e in errs3)
