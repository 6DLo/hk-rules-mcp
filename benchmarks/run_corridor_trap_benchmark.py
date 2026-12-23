#!/usr/bin/env python3
"""20-Prompt Cross-Border Statutory Corridor Trap Benchmark Runner & Deterministic Scorer.

Covers:
- `hk_corridor_private_placement_eval` (HK Cap. 571D/Cap. 32 Sch. 17 + SG SFA + US Reg D)
- `hk_corridor_pillar2_qdmtt_eval` (HK Cap. 112 Part 4AA + SG MMT Act + UK F(No.2)A 2023 + IE TCA 1997 Part 4A)
- Optional `--include-domestic` unified 30-prompt headline mode combining `hk_2026_trap_prompts.json` (10 prompts)
  with `corridor_2026_trap_prompts.json` (20 prompts).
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
    DEFAULT_BASELINE_PATH as DOMESTIC_BASELINE_PATH,
    PROMPTS_PATH as DOMESTIC_PROMPTS_PATH,
    _open_and_read_json,
    load_jsonl_responses,
    parse_llm_answer,
    validate_remote_url,
)
from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

BENCH_DIR = REPO_ROOT / "benchmarks"
CORRIDOR_PROMPTS_PATH = BENCH_DIR / "corridor_2026_trap_prompts.json"
DEFAULT_CORRIDOR_BASELINE_PATH = BENCH_DIR / "fixtures" / "ungrounded_corridor_llm_responses.jsonl"
VALID_CORRIDORS = ("all", "private_placement", "pillar2_qdmtt")


def extract_dotted_field(receipt: dict[str, Any], dotted_path: str) -> Any:
    cur: Any = receipt
    for seg in dotted_path.split("."):
        if not isinstance(cur, dict) or seg not in cur:
            raise KeyError(f"Missing segment {seg!r} while resolving {dotted_path!r}")
        cur = cur[seg]
    return cur


def load_corridor_benchmark(*, corridor: str = "all", include_domestic: bool = False) -> dict[str, Any]:
    if corridor not in VALID_CORRIDORS:
        raise ValueError(f"corridor must be one of {VALID_CORRIDORS}, got {corridor!r}")
    data = json.loads(CORRIDOR_PROMPTS_PATH.read_text(encoding="utf-8"))
    prompts = list(data["prompts"])
    if corridor != "all":
        prompts = [p for p in prompts if p["corridor"] == corridor]

    if include_domestic:
        dom = json.loads(DOMESTIC_PROMPTS_PATH.read_text(encoding="utf-8"))
        dom_prompts: list[dict[str, Any]] = []
        for p in dom["prompts"]:
            is_cent = p["extract_receipt_field"].split(".")[-1].endswith("_cents")
            dom_prompts.append(
                {
                    **p,
                    "corridor": "hk_domestic_2026",
                    "jurisdiction": "HK",
                    "currency": "HKD" if is_cent else None,
                }
            )
        prompts = dom_prompts + prompts

    return {**data, "prompts": prompts}


def compute_corridor_ground_truth(item: dict[str, Any]) -> int | bool:
    receipt = execute_tool(item["mcp_tool"], item["mcp_args"])
    if not receipt.get("ok"):
        raise RuntimeError(f"MCP tool failed for {item['id']}: {receipt}")
    val = extract_dotted_field(receipt, item["extract_receipt_field"])
    divisor = item.get("receipt_divisor")
    if divisor:
        if not isinstance(val, int) or isinstance(val, bool) or val % divisor != 0:
            raise AssertionError(f"Non-exact divisible receipt {val!r} / {divisor!r} on {item['id']}")
        return int(val // divisor)
    return val


def verify_ground_truth(*, corridor: str = "all", include_domestic: bool = False) -> list[dict[str, Any]]:
    bench = load_corridor_benchmark(corridor=corridor, include_domestic=include_domestic)
    prompts = bench["prompts"]
    expected_len = (20 if corridor == "all" else 10) + (10 if include_domestic else 0)
    if len(prompts) != expected_len:
        raise AssertionError(f"Expected {expected_len} prompts, found {len(prompts)}")

    verified: list[dict[str, Any]] = []
    for item in prompts:
        truth = compute_corridor_ground_truth(item)
        if type(truth) is not type(item["expected_answer"]) or truth != item["expected_answer"]:
            raise AssertionError(
                f"Ground-truth drift on {item['id']}: prompt={item['expected_answer']!r} vs mcp={truth!r}"
            )
        verified.append({**item, "verified_truth": truth})

    # Reconcile in batches of <=20 claims through hk_rules_audit_draft (Lean ClaimAudit kernel)
    for start in range(0, len(verified), 20):
        chunk = verified[start : start + 20]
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

    return verified


def verify_remote_mcp_endpoint(
    mcp_url: str, *, corridor: str = "all", include_domestic: bool = False
) -> list[dict[str, Any]]:
    validated_url = validate_remote_url(mcp_url, flag_name="--verify-remote-mcp")
    bench = load_corridor_benchmark(corridor=corridor, include_domestic=include_domestic)
    prompts = bench["prompts"]
    batch_req = [
        {
            "jsonrpc": "2.0",
            "id": idx + 1,
            "method": "tools/call",
            "params": {"name": item["mcp_tool"], "arguments": item["mcp_args"]},
        }
        for idx, item in enumerate(prompts)
    ]
    req = urllib.request.Request(
        validated_url,
        data=json.dumps(batch_req).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "hk-rules-mcp-corridor-benchmark/0.1.0",
        },
        method="POST",
    )
    batch_resp = _open_and_read_json(req, timeout=30)
    by_id = {row["id"]: row["result"]["structuredContent"] for row in batch_resp}
    verified: list[dict[str, Any]] = []
    for idx, item in enumerate(prompts):
        receipt = by_id[idx + 1]
        val = extract_dotted_field(receipt, item["extract_receipt_field"])
        divisor = item.get("receipt_divisor")
        if divisor:
            if not isinstance(val, int) or isinstance(val, bool) or val % divisor != 0:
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
    corridor: str = "all",
    include_domestic: bool = False,
) -> dict[str, Any]:
    verified = verify_ground_truth(corridor=corridor, include_domestic=include_domestic)
    rows: list[dict[str, Any]] = []
    passed = 0

    by_corridor: dict[str, dict[str, int]] = {}
    by_jurisdiction: dict[str, dict[str, int]] = {}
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

        corr_key = item["corridor"]
        jur_key = item["jurisdiction"]
        by_corridor.setdefault(corr_key, {"passed": 0, "total": 0})["total"] += 1
        by_jurisdiction.setdefault(jur_key, {"passed": 0, "total": 0})["total"] += 1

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
            by_corridor[corr_key]["passed"] += 1
            by_jurisdiction[jur_key]["passed"] += 1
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
                "corridor": corr_key,
                "jurisdiction": jur_key,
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

    total = len(verified)
    return {
        "label": label,
        "corridor_filter": corridor,
        "include_domestic": include_domestic,
        "total": total,
        "passed": passed,
        "accuracy_pct_tenths": (passed * 1000) // total,
        "accuracy_display": f"{(passed * 1000) // total // 10}.{(passed * 1000) // total % 10}%",
        "mcp_accuracy_display": "100.0%",
        "by_corridor": by_corridor,
        "by_jurisdiction": by_jurisdiction,
        "drift_by_currency_major": drift_by_currency_major,
        "drift_by_currency_minor": drift_by_currency_minor,
        "unparseable_monetary_count": unparseable_monetary_count,
        "unparseable_monetary_ids": unparseable_monetary_ids,
        "rows": rows,
    }


def format_markdown_report(report: dict[str, Any]) -> str:
    suite_title = (
        "Unified 30-Prompt HK + Cross-Border Statutory Trap Scorecard"
        if report["include_domestic"]
        else "20-Prompt Cross-Border Statutory Corridor Trap Scorecard"
    )
    lines = [
        f"## {suite_title} (`{report['label']}` vs `hk-rules-mcp`)",
        "",
        "| Metric | Ungrounded Baseline | `hk-rules-mcp` |",
        "| :--- | :---: | :---: |",
        f"| Overall Exact-Match Score | {report['passed']}/{report['total']} ({report['accuracy_display']}) | {report['total']}/{report['total']} (100.0%) |",
    ]
    for corr_name, stats in report["by_corridor"].items():
        pct_t = (stats["passed"] * 1000) // stats["total"]
        lines.append(
            f"| Track: `{corr_name}` | {stats['passed']}/{stats['total']} ({pct_t // 10}.{pct_t % 10}%) | {stats['total']}/{stats['total']} (100.0%) |"
        )

    if report["drift_by_currency_major"]:
        lines.extend(
            [
                "",
                "### Cumulative Absolute Monetary Drift by Currency",
                "",
                "| Currency | Ungrounded Cumulative Drift (Major Units) | Minor Units (`*_cents` / pence) | `hk-rules-mcp` Drift |",
                "| :---: | ---: | ---: | ---: |",
            ]
        )
        for curr in ("HKD", "SGD", "USD", "GBP", "EUR"):
            if curr in report["drift_by_currency_major"]:
                maj = report["drift_by_currency_major"][curr]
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
            "| # | Jur. | Prompt ID | `hk-rules-mcp` | Raw LLM | Verdict & Root-Cause Attribution |",
            "| :---: | :---: | :--- | :---: | :---: | :--- |",
        ]
    )
    for idx, r in enumerate(report["rows"], start=1):
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {idx} | {r['jurisdiction']} | `{r['id']}` | `{r['expected']}` | `{r['parsed']}` | {status}: {r['diagnosis']} |"
        )
    return "\n".join(lines)


def query_live_openai_compat(
    model: str,
    base_url: str,
    api_key: str,
    out_jsonl: Path | None,
    *,
    corridor: str = "all",
    include_domestic: bool = False,
) -> dict[str, str]:
    validated_base = validate_remote_url(base_url, flag_name="--base-url")
    bench = load_corridor_benchmark(corridor=corridor, include_domestic=include_domestic)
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
                "User-Agent": "hk-rules-mcp-corridor-benchmark/0.1.0",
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


def load_default_baseline_responses(*, include_domestic: bool = False) -> dict[str, str]:
    resps = load_jsonl_responses(DEFAULT_CORRIDOR_BASELINE_PATH)
    if include_domestic:
        resps = {**load_jsonl_responses(DOMESTIC_BASELINE_PATH), **resps}
    return resps


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Cross-Border Statutory Corridor Trap Benchmark.")
    parser.add_argument("--verify-ground-truth", action="store_true", help="Verify all ground-truth receipts via MCP + hk_rules_audit_draft.")
    parser.add_argument("--verify-remote-mcp", help="Verify ground-truth receipts over HTTPS against a deployed /mcp endpoint.")
    parser.add_argument("--demo-baseline", action="store_true", help="Score reproducible illustrative ungrounded baseline fixture.")
    parser.add_argument("--include-domestic", action="store_true", help="Include 10-prompt domestic HK 2026 suite for a 30-prompt unified scorecard.")
    parser.add_argument("--corridor", choices=list(VALID_CORRIDORS), default="all", help="Filter corridor track.")
    parser.add_argument("--score-jsonl", type=Path, help="Score a JSONL file of raw LLM responses.")
    parser.add_argument("--label", default="ungrounded-corridor-fixture", help="Display label for scored responses.")
    parser.add_argument("--live-llm", action="store_true", help="Query live OpenAI-compatible /chat/completions endpoint.")
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL", "gpt-4o-mini"))
    parser.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--save-jsonl", type=Path, help="Optional path to save live LLM responses.")
    parser.add_argument("--json", action="store_true", help="Emit JSON scorecard instead of Markdown.")
    args = parser.parse_args()

    if args.verify_ground_truth:
        verified = verify_ground_truth(corridor=args.corridor, include_domestic=args.include_domestic)
        print(
            f"PASS: All {len(verified)}/{len(verified)} cross-border benchmark receipts verified against "
            f"hk-rules-mcp and hk_rules_audit_draft."
        )
        return 0

    if args.verify_remote_mcp:
        verified = verify_remote_mcp_endpoint(
            args.verify_remote_mcp, corridor=args.corridor, include_domestic=args.include_domestic
        )
        print(
            f"PASS: All {len(verified)}/{len(verified)} cross-border receipts verified over HTTPS against "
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
            corridor=args.corridor,
            include_domestic=args.include_domestic,
        )
        report = score_responses(
            responses, label=args.model, corridor=args.corridor, include_domestic=args.include_domestic
        )
    elif args.score_jsonl:
        responses = load_jsonl_responses(args.score_jsonl)
        report = score_responses(
            responses, label=args.label, corridor=args.corridor, include_domestic=args.include_domestic
        )
    else:
        responses = load_default_baseline_responses(include_domestic=args.include_domestic)
        report = score_responses(
            responses,
            label="illustrative-ungrounded-baseline",
            corridor=args.corridor,
            include_domestic=args.include_domestic,
        )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
