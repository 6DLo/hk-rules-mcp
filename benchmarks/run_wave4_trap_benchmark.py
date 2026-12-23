#!/usr/bin/env python3
"""12-Prompt Clean-Room Wave 4 Statutory Trap Benchmark Runner & Deterministic Scorer.

Covers 6 Wave 4 Hong Kong evaluators (2 traps each):
- `securities`: `hk_sfc_takeovers_r26_eval`, `hk_cap571_doi_eval`
- `statutes`: `hk_rd_patent_box_eval`, `hk_cap344_bmo_procurement_eval`,
  `hk_sickness_parental_leave_eval`, `hk_cap619_competition_eval`

Optional `--include-core` produces a 22-prompt rollup combining the 10-prompt core domestic
suite (`hk_2026_trap_prompts.json`) with the 12-prompt Wave 4 suite.

All arithmetic uses exact integer basis points (`accuracy_bps`) and stdlib-only imports.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from benchmarks.run_trap_benchmark import (  # noqa: E402
    DEFAULT_BASELINE_PATH as CORE_BASELINE_PATH,
    PROMPTS_PATH as CORE_PROMPTS_PATH,
    _open_and_read_json,
    load_jsonl_responses,
    parse_llm_answer,
    validate_remote_url,
)
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

BENCH_DIR = REPO_ROOT / "benchmarks"
WAVE4_PROMPTS_PATH = BENCH_DIR / "wave4_2026_trap_prompts.json"
DEFAULT_WAVE4_BASELINE_PATH = BENCH_DIR / "fixtures" / "ungrounded_wave4_llm_responses.jsonl"
VALID_PILLARS = ("all", "securities", "statutes")
MAX_AUDIT_BATCH = 20
BPS_DENOM = 10_000


def _format_bps(bps: int) -> str:
    return f"{bps // 100}.{bps % 100:02d}%"


def extract_dotted_field(receipt: dict[str, Any], dotted_path: str) -> Any:
    cur: Any = receipt
    for seg in dotted_path.split("."):
        if not isinstance(cur, dict) or seg not in cur:
            raise KeyError(f"Missing segment {seg!r} while resolving {dotted_path!r}")
        cur = cur[seg]
    return cur


def load_wave4_benchmark(*, pillar: str = "all", include_core: bool = False) -> dict[str, Any]:
    if pillar not in VALID_PILLARS:
        raise ValueError(f"pillar must be one of {VALID_PILLARS}, got {pillar!r}")
    data = json.loads(WAVE4_PROMPTS_PATH.read_text(encoding="utf-8"))
    prompts = list(data["prompts"])
    if pillar != "all":
        prompts = [p for p in prompts if p["pillar"] == pillar]

    if include_core:
        core = json.loads(CORE_PROMPTS_PATH.read_text(encoding="utf-8"))
        core_prompts: list[dict[str, Any]] = []
        for p in core["prompts"]:
            is_cent = p["extract_receipt_field"].split(".")[-1].endswith("_cents")
            core_prompts.append(
                {
                    **p,
                    "pillar": "core_2026",
                    "source_type": "clean_room_synthetic",
                    "currency": "HKD" if is_cent else None,
                }
            )
        prompts = core_prompts + prompts

    return {**data, "prompts": prompts}


def compute_wave4_ground_truth(item: dict[str, Any]) -> int | bool:
    receipt = execute_tool(item["mcp_tool"], item["mcp_args"])
    if not receipt.get("ok"):
        raise RuntimeError(f"MCP tool failed for {item['id']}: {receipt}")
    val = extract_dotted_field(receipt, item["extract_receipt_field"])
    divisor = item.get("receipt_divisor")
    if divisor:
        if isinstance(val, bool) or not isinstance(val, int) or val % divisor != 0:
            raise AssertionError(f"Non-exact divisible receipt {val!r} / {divisor!r} on {item['id']}")
        return int(val // divisor)
    return val


def reconcile_via_audit_draft(verified: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reconcile verified claims in batches of <=20 through hk_rules_audit_draft."""
    audits: list[dict[str, Any]] = []
    for start in range(0, len(verified), MAX_AUDIT_BATCH):
        chunk = verified[start : start + MAX_AUDIT_BATCH]
        claims = [
            {
                "claim_id": it["id"],
                "rule_id": it["mcp_tool"],
                "arguments": it["mcp_args"],
                "asserted_field": it["extract_receipt_field"],
                "claimed_value": it["verified_truth"],
                "value_scale": int(it.get("receipt_divisor", 1)),
            }
            for it in chunk
        ]
        audit = execute_tool("hk_rules_audit_draft", {"claims": claims})
        if not audit.get("ok") or not audit.get("all_passed") or audit.get("total_abs_drift_cents") != 0:
            raise AssertionError(f"hk_rules_audit_draft ground-truth batch failed: {audit}")
        audits.append(audit)
    return audits


def verify_ground_truth(*, pillar: str = "all", include_core: bool = False) -> list[dict[str, Any]]:
    bench = load_wave4_benchmark(pillar=pillar, include_core=include_core)
    prompts = bench["prompts"]
    expected_wave4_len = {"all": 12, "securities": 4, "statutes": 8}[pillar]
    expected_len = expected_wave4_len + (10 if include_core else 0)
    if len(prompts) != expected_len:
        raise AssertionError(f"Expected {expected_len} prompts, found {len(prompts)}")

    verified: list[dict[str, Any]] = []
    for item in prompts:
        truth = compute_wave4_ground_truth(item)
        if type(truth) is not type(item["expected_answer"]) or truth != item["expected_answer"]:
            raise AssertionError(
                f"Ground-truth drift on {item['id']}: prompt={item['expected_answer']!r} vs mcp={truth!r}"
            )
        verified.append({**item, "verified_truth": truth})

    reconcile_via_audit_draft(verified)
    return verified


def verify_remote_mcp_endpoint(
    mcp_url: str, *, pillar: str = "all", include_core: bool = False
) -> list[dict[str, Any]]:
    validated_url = validate_remote_url(mcp_url, flag_name="--verify-remote-mcp")
    bench = load_wave4_benchmark(pillar=pillar, include_core=include_core)
    prompts = bench["prompts"]
    by_id: dict[int, dict[str, Any]] = {}
    for start in range(0, len(prompts), MAX_AUDIT_BATCH):
        chunk = prompts[start : start + MAX_AUDIT_BATCH]
        batch_req = [
            {
                "jsonrpc": "2.0",
                "id": start + offset + 1,
                "method": "tools/call",
                "params": {"name": item["mcp_tool"], "arguments": item["mcp_args"]},
            }
            for offset, item in enumerate(chunk)
        ]
        req = urllib.request.Request(
            validated_url,
            data=json.dumps(batch_req).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "User-Agent": "hk-rules-mcp-wave4-benchmark/0.1.0",
            },
            method="POST",
        )
        batch_resp = _open_and_read_json(req, timeout=30)
        for row in batch_resp:
            by_id[row["id"]] = row["result"]["structuredContent"]

    verified: list[dict[str, Any]] = []
    for idx, item in enumerate(prompts):
        receipt = by_id[idx + 1]
        val = extract_dotted_field(receipt, item["extract_receipt_field"])
        divisor = item.get("receipt_divisor")
        if divisor:
            if isinstance(val, bool) or not isinstance(val, int) or val % divisor != 0:
                raise AssertionError(f"Non-exact divisible remote receipt {val!r} / {divisor!r} on {item['id']}")
            truth = int(val // divisor)
        else:
            truth = val
        if type(truth) is not type(item["expected_answer"]) or truth != item["expected_answer"]:
            raise AssertionError(f"Remote MCP drift on {item['id']}: {truth!r} != {item['expected_answer']!r}")
        verified.append({**item, "verified_truth": truth})
    return verified


def score_responses(
    responses_by_id: dict[str, str],
    label: str,
    *,
    pillar: str = "all",
    include_core: bool = False,
) -> dict[str, Any]:
    verified = verify_ground_truth(pillar=pillar, include_core=include_core)
    rows: list[dict[str, Any]] = []
    passed = 0

    by_pillar: dict[str, dict[str, int]] = {}
    drift_by_currency_minor: dict[str, int] = {}
    drift_by_currency_major: dict[str, int] = {}
    unparseable_monetary_count = 0
    unparseable_monetary_ids: list[str] = []

    for item in verified:
        pid = item["id"]
        truth = item["verified_truth"]
        raw = responses_by_id.get(pid, "")
        parsed = parse_llm_answer(raw, item["answer_type"]) if raw else None
        ok = parsed is not None and type(parsed) is type(truth) and parsed == truth

        pil_key = item["pillar"]
        by_pillar.setdefault(pil_key, {"passed": 0, "total": 0})["total"] += 1

        abs_major_drift: int | None = None
        currency = item.get("currency")
        divisor = int(item.get("receipt_divisor", 1))
        if currency and isinstance(truth, int) and not isinstance(truth, bool):
            drift_by_currency_minor.setdefault(currency, 0)
            drift_by_currency_major.setdefault(currency, 0)
            if isinstance(parsed, int) and not isinstance(parsed, bool):
                abs_major_drift = abs(parsed - truth)
                if not ok:
                    drift_by_currency_major[currency] += abs_major_drift
                    drift_by_currency_minor[currency] += abs_major_drift * divisor
            else:
                unparseable_monetary_count += 1
                unparseable_monetary_ids.append(pid)

        if ok:
            passed += 1
            by_pillar[pil_key]["passed"] += 1
            diagnosis = "PASS (exact match with hk-rules-mcp receipt)"
        elif parsed is None:
            diagnosis = "FAIL (missing or unparseable FINAL_ANSWER)"
        else:
            key = "true" if parsed is True else ("false" if parsed is False else str(parsed))
            diagnosis = item.get("known_failure_modes", {}).get(
                key,
                f"FAIL (got {parsed!r}, expected {truth!r})",
            )

        rows.append(
            {
                "id": pid,
                "pillar": pil_key,
                "category": item["category"],
                "mcp_tool": item["mcp_tool"],
                "currency": currency,
                "expected": truth,
                "parsed": parsed,
                "abs_major_drift": abs_major_drift,
                "passed": ok,
                "diagnosis": diagnosis,
            }
        )

    for stats in by_pillar.values():
        stats["accuracy_bps"] = (stats["passed"] * BPS_DENOM) // stats["total"]

    total = len(verified)
    accuracy_bps = (passed * BPS_DENOM) // total
    return {
        "label": label,
        "pillar_filter": pillar,
        "include_core": include_core,
        "total": total,
        "passed": passed,
        "accuracy_bps": accuracy_bps,
        "accuracy_display": _format_bps(accuracy_bps),
        "mcp_accuracy_bps": BPS_DENOM,
        "mcp_accuracy_display": "100.00%",
        "by_pillar": by_pillar,
        "drift_by_currency_major": drift_by_currency_major,
        "drift_by_currency_minor": drift_by_currency_minor,
        "unparseable_monetary_count": unparseable_monetary_count,
        "unparseable_monetary_ids": unparseable_monetary_ids,
        "rows": rows,
    }


def format_markdown_report(report: dict[str, Any]) -> str:
    suite_title = (
        "Unified 22-Prompt Core-10 + Wave-4-12 Statutory Trap Scorecard"
        if report["include_core"]
        else "12-Prompt Wave 4 Hong Kong Statutory Trap Scorecard"
    )
    lines = [
        f"## {suite_title} (`{report['label']}` vs `hk-rules-mcp`)",
        "",
        "| Metric | Ungrounded Baseline | `hk-rules-mcp` |",
        "| :--- | :---: | :---: |",
        (
            f"| Overall Exact-Match Score | {report['passed']}/{report['total']} "
            f"({report['accuracy_display']}, `{report['accuracy_bps']}` bps) "
            f"| {report['total']}/{report['total']} (100.00%, `10000` bps) |"
        ),
    ]
    for pil_name, stats in report["by_pillar"].items():
        bps = stats["accuracy_bps"]
        lines.append(
            f"| Pillar: `{pil_name}` | {stats['passed']}/{stats['total']} "
            f"({_format_bps(bps)}, `{bps}` bps) | {stats['total']}/{stats['total']} (100.00%) |"
        )

    if report["drift_by_currency_major"]:
        lines.extend(
            [
                "",
                "### Cumulative Absolute Monetary Drift",
                "",
                "| Currency | Ungrounded Drift (Major Units) | Minor Units (`*_cents`) | `hk-rules-mcp` Drift |",
                "| :---: | ---: | ---: | ---: |",
            ]
        )
        for curr, maj in report["drift_by_currency_major"].items():
            min_u = report["drift_by_currency_minor"][curr]
            lines.append(f"| {curr} | {maj:,} | {min_u:,} | 0 |")
        unparseable = int(report.get("unparseable_monetary_count", 0))
        if unparseable > 0:
            ids_str = ", ".join(report.get("unparseable_monetary_ids", []))
            lines.append("")
            lines.append(
                f"*Warning:* {unparseable} monetary prompt(s) had missing or unparseable answers and are "
                f"excluded from numeric drift totals ({ids_str})."
            )

    lines.extend(
        [
            "",
            "### Per-Prompt Deterministic Verification Breakdown",
            "",
            "| # | Pillar | Prompt ID | `hk-rules-mcp` | Raw LLM | Verdict & Root-Cause Attribution |",
            "| :---: | :---: | :--- | :---: | :---: | :--- |",
        ]
    )
    for idx, r in enumerate(report["rows"], start=1):
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {idx} | {r['pillar']} | `{r['id']}` | `{r['expected']}` | `{r['parsed']}` | {status}: {r['diagnosis']} |"
        )
    return "\n".join(lines)


def query_live_openai_compat(
    model: str,
    base_url: str,
    api_key: str,
    out_jsonl: Path | None,
    *,
    pillar: str = "all",
    include_core: bool = False,
) -> dict[str, str]:
    validated_base = validate_remote_url(base_url, flag_name="--base-url")
    bench = load_wave4_benchmark(pillar=pillar, include_core=include_core)
    sys_prompt = bench["system_instruction"]
    endpoint = validated_base.rstrip("/") + "/chat/completions"
    out: dict[str, str] = {}
    saved_lines: list[str] = []

    for item in bench["prompts"]:
        body = json.dumps(
            {
                "model": model,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": item["question"]},
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "hk-rules-mcp-wave4-benchmark/0.1.0",
            },
            method="POST",
        )
        payload = _open_and_read_json(req, timeout=60)
        content = payload["choices"][0]["message"]["content"]
        out[item["id"]] = content
        saved_lines.append(json.dumps({"id": item["id"], "model": model, "response": content}))

    if out_jsonl:
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        out_jsonl.write_text("\n".join(saved_lines) + "\n", encoding="utf-8")
    return out


def load_default_baseline_responses(*, include_core: bool = False) -> dict[str, str]:
    resps = load_jsonl_responses(DEFAULT_WAVE4_BASELINE_PATH)
    if include_core:
        resps = {**load_jsonl_responses(CORE_BASELINE_PATH), **resps}
    return resps


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Wave 4 Hong Kong Statutory Trap Benchmark.")
    parser.add_argument(
        "--verify-ground-truth",
        action="store_true",
        help="Verify all ground-truth receipts via MCP + hk_rules_audit_draft.",
    )
    parser.add_argument(
        "--verify-remote-mcp",
        help="Verify ground-truth receipts over HTTPS against a deployed /mcp endpoint.",
    )
    parser.add_argument(
        "--demo-baseline",
        action="store_true",
        help="Score reproducible illustrative ungrounded Wave 4 baseline fixture.",
    )
    parser.add_argument(
        "--include-core",
        action="store_true",
        help="Include 10-prompt core domestic 2026 suite for a 22-prompt rollup scorecard.",
    )
    parser.add_argument(
        "--pillar",
        choices=list(VALID_PILLARS),
        default="all",
        help="Filter Wave 4 pillar (all, securities, or statutes).",
    )
    parser.add_argument("--score-jsonl", type=Path, help="Score a JSONL file of raw LLM responses.")
    parser.add_argument("--label", default="ungrounded-wave4-fixture", help="Display label for scored responses.")
    parser.add_argument("--live-llm", action="store_true", help="Query live OpenAI-compatible /chat/completions endpoint.")
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL", "gpt-4o-mini"))
    parser.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--save-jsonl", type=Path, help="Optional path to save live LLM responses.")
    parser.add_argument("--json", action="store_true", help="Emit JSON scorecard instead of Markdown.")
    args = parser.parse_args()

    if args.verify_ground_truth:
        verified = verify_ground_truth(pillar=args.pillar, include_core=args.include_core)
        print(
            f"PASS: All {len(verified)}/{len(verified)} Wave 4 benchmark receipts verified against "
            f"hk-rules-mcp and hk_rules_audit_draft."
        )
        return 0

    if args.verify_remote_mcp:
        verified = verify_remote_mcp_endpoint(
            args.verify_remote_mcp, pillar=args.pillar, include_core=args.include_core
        )
        print(
            f"PASS: All {len(verified)}/{len(verified)} Wave 4 receipts verified over HTTPS against "
            f"{args.verify_remote_mcp}."
        )
        return 0

    if args.live_llm:
        api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            print("ERROR: Set LLM_API_KEY or OPENAI_API_KEY for --live-llm.", file=sys.stderr)
            return 2
        responses = query_live_openai_compat(
            args.model,
            args.base_url,
            api_key,
            args.save_jsonl,
            pillar=args.pillar,
            include_core=args.include_core,
        )
        report = score_responses(
            responses, label=args.model, pillar=args.pillar, include_core=args.include_core
        )
    elif args.score_jsonl:
        responses = load_jsonl_responses(args.score_jsonl)
        report = score_responses(
            responses, label=args.label, pillar=args.pillar, include_core=args.include_core
        )
    else:
        responses = load_default_baseline_responses(include_core=args.include_core)
        report = score_responses(
            responses,
            label="illustrative-ungrounded-wave4-baseline",
            pillar=args.pillar,
            include_core=args.include_core,
        )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
