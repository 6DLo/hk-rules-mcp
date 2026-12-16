"""Zero-PII Hong Kong Agentic Statutory Demand Index (MIT) & Roadmap Demand Ranking."""

from __future__ import annotations

import copy
import json
import threading
from pathlib import Path
from typing import Any

from server.rules import req_bool, req_enum, req_int

PACK = "statutes"
PILLAR_FILTERS = (
    "all",
    "property",
    "employment",
    "tax",
    "corporate",
    "immigration",
    "public_gates",
    "securities",
    "accounting",
)

CANDIDATE_SLUGS_BY_CHAPTER: dict[str, tuple[str, ...]] = {
    "cap7_tenancy": ("hk_tenancy_eval", "hk_subdivided_unit_eval", "hk_sdu_rent_eval"),
    "cap485_mpf": ("hk_mpf_contribution_eval", "hk_mpf_offset_eval"),
    "cap57_leave_smw": ("hk_statutory_holiday_eval", "hk_annual_leave_eval", "hk_smw_eval"),
    "cap112_property_tax": ("hk_property_tax_eval", "hk_personal_assessment_eval"),
    "cap112_depreciation": ("hk_depreciation_allowance_eval", "hk_plant_machinery_eval"),
    "cap622_agm": ("hk_agm_deadline_eval", "hk_cap622_agm_eval"),
    "immd_pr_7yr": ("hk_pr_eligibility_eval", "hk_immd_pr_eval", "hk_7yr_residence_eval"),
    "hkex_ch14_notifiable": ("hk_hkex_ch14_eval", "hk_notifiable_tx_eval"),
    "cap622_sch3_reporting_exemption": ("hk_sme_frs_eval", "hk_cap622_sch3_eval"),
    "hkex_ch14a_connected": ("hk_hkex_ch14a_connected_eval", "hk_hkex_ch14a_eval", "hk_connected_tx_eval"),
    "cap571n_sfc_frr": ("hk_sfc_frr_capital_eval", "hk_cap571n_frr_eval"),
    "cap282_ec_caps": ("hk_employees_comp_eval", "hk_cap282_ec_eval"),
    "cap622_consolidation_distributable": ("hk_cap622_accounting_gates_eval", "hk_distributable_profits_eval"),
    "cap112_beps_hkmtt_2025": ("hk_hkmtt_pillar2_eval", "hk_beps_pillar2_eval"),
    "cap380_pwif_exgratia": ("hk_pwif_insolvency_eval", "hk_cap380_pwif_eval"),
    "hkma_mortgage_ltv_dsr": ("hk_mortgage_ltv_dsr_eval", "hk_hkma_ltv_eval"),
    "cap571d_pi_private_placement": ("hk_pi_private_placement_eval", "hk_professional_investor_eval"),
    "new_cies_2026": ("hk_new_cies_eval", "hk_cies_30m_eval"),
    "cap91_legal_aid_means": ("hk_legal_aid_means_eval", "hk_olas_slas_eval"),
}

_ROADMAP_CACHE_LOCK = threading.Lock()
_ROADMAP_MODULES_CACHE: tuple[Path, tuple[dict[str, Any], ...]] | None = None

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_rules_demand_index",
        "description": (
            "Zero-PII Hong Kong Agentic Statutory Demand Index (MIT). "
            "Returns aggregated process-memory tool-call shares, stale-weight trap rates in integer basis points, "
            "unmapped unknown hk_* slug counts, and roadmap.json chapters ranked by observed unfulfilled hk_* calls."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pillar": {
                    "type": "string",
                    "enum": list(PILLAR_FILTERS),
                    "default": "all",
                },
                "top_n": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 25,
                    "default": 10,
                },
                "include_live": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include already-live roadmap chapters in roadmap_demand_ranking (default false).",
                },
            },
        },
    }
]


def _resolve_roadmap_path() -> Path | None:
    from server import mcp_server

    repo_candidate = mcp_server.REPO_ROOT / "roadmap.json"
    if repo_candidate.is_file():
        return repo_candidate
    bundled_candidate = Path(__file__).resolve().parent.parent / "_data" / "roadmap.json"
    if bundled_candidate.is_file():
        return bundled_candidate
    return None


def _load_roadmap_modules() -> tuple[dict[str, Any], ...]:
    global _ROADMAP_MODULES_CACHE
    roadmap_path = _resolve_roadmap_path()
    if roadmap_path is None:
        return ()
    with _ROADMAP_CACHE_LOCK:
        if _ROADMAP_MODULES_CACHE is None or _ROADMAP_MODULES_CACHE[0] != roadmap_path:
            roadmap_doc = json.loads(roadmap_path.read_text(encoding="utf-8"))
            modules = tuple(
                dict(mod)
                for mod in roadmap_doc.get("modules", ())
                if isinstance(mod, dict) and isinstance(mod.get("id"), str)
            )
            _ROADMAP_MODULES_CACHE = (roadmap_path, modules)
        return copy.deepcopy(_ROADMAP_MODULES_CACHE[1])


def handle_demand_index(arguments: dict[str, Any]) -> dict[str, Any]:
    from server import mcp_server

    pillar_filter = req_enum(arguments, "pillar", PILLAR_FILTERS, default="all")
    top_n = req_int(arguments, "top_n", default=10, min_val=1, max_val=25)
    include_live = req_bool(arguments, "include_live", default=False)

    telem = mcp_server.TELEMETRY.summary()
    total_calls = int(telem.get("total_calls", 0))
    stale_fired = int(telem.get("stale_weight_warnings_fired", 0))
    stale_rate_bps = (stale_fired * 10_000) // total_calls if total_calls > 0 else 0

    unknown_counts = mcp_server.TELEMETRY.unknown_tool_counts_snapshot()
    unmapped_unknown_calls = int(telem.get("unmapped_unknown_calls", 0))

    ranked_chapters: list[dict[str, Any]] = []
    for mod in _load_roadmap_modules():
        cid = str(mod["id"])
        entry_pillar = str(mod.get("pillar", ""))
        status = str(mod.get("status", "unclaimed"))
        if not include_live and status == "live":
            continue
        if pillar_filter != "all" and entry_pillar != pillar_filter:
            continue
        raw_slugs = mod.get("candidate_slugs")
        source_slugs = raw_slugs if isinstance(raw_slugs, list) else CANDIDATE_SLUGS_BY_CHAPTER.get(cid, ())
        slugs = [
            s
            for s in source_slugs
            if isinstance(s, str) and s not in mcp_server.KNOWN_TOOL_NAMES
        ]
        observed_hits = sum(unknown_counts.get(s, 0) for s in slugs)
        ranked_chapters.append(
            {
                "chapter_id": cid,
                "pillar": entry_pillar,
                "cap": str(mod.get("cap", "")),
                "title_en": str(mod.get("title_en", "")),
                "status": status,
                "candidate_slugs": slugs,
                "observed_unfulfilled_calls": observed_hits,
            }
        )

    ranked_chapters.sort(key=lambda r: (-int(r["observed_unfulfilled_calls"]), str(r["chapter_id"])))

    calls_by_tool = telem.get("calls_by_tool", {})
    ranked_live_tools = [
        {
            "tool": tname,
            "calls": int(cnt),
            "share_bps": (int(cnt) * 10_000) // total_calls if total_calls > 0 else 0,
        }
        for tname, cnt in sorted(calls_by_tool.items(), key=lambda kv: (-int(kv[1]), str(kv[0])))
        if int(cnt) > 0
    ]

    return {
        "ok": True,
        "rule_id": "hk_rules.agent_economics.demand_index",
        "regime_applied": "hk_agentic_statutory_demand_index_mit",
        "verification_tier": "tier2_boundary_swept",
        "dataset_name": "Hong Kong Agentic Statutory Demand Index",
        "schema_version": "1.0.0",
        "license": "MIT",
        "pii_policy": "zero_payload_values_recorded",
        "scope_note": (
            "Zero-PII aggregate process-memory MCP/REST tool-call shares, stale-weight trap rates (bps), "
            "and unfulfilled hk_* slug counts mapped against roadmap.json."
        ),
        "live_window": {
            "window_scope": "process_memory_since_start",
            "total_calls": total_calls,
            "stale_weight_warnings_fired": stale_fired,
            "stale_trap_rate_bps": stale_rate_bps,
            "top_live_tools": ranked_live_tools[:top_n],
            "unmapped_unknown_calls": unmapped_unknown_calls,
            "unmapped_unknown_slugs": [],
        },
        "roadmap_demand_ranking": ranked_chapters[:top_n],
        "fact_provenance": [],
    }


HANDLERS = {"hk_rules_demand_index": handle_demand_index}
