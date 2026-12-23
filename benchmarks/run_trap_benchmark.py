#!/usr/bin/env python3
"""10-Prompt Hong Kong 2026 Statutory Trap Benchmark Runner & Deterministic Scorer.

Modes:
1. `--verify-ground-truth`: Verifies all 10 benchmark prompts match live `hk-rules-mcp`
   tool receipts (`10/10 = 100%`). Wired into `scripts/check.sh` and `pytest`.
2. `--verify-remote-mcp <url>`: Verifies all 10 benchmark prompts over HTTPS JSON-RPC batch
   against a deployed `/mcp` endpoint.
3. `--demo-baseline`: Scores the reproducible `stale_pre2026_llm_responses.jsonl` baseline
   against `hk-rules-mcp` ground truth and prints a side-by-side Markdown diagnosis table.
4. `--score-jsonl <path>`: Scores any JSONL file (`{"id": "...", "response": "..."}`) from
   an external LLM evaluation run.
5. `--live-llm`: Queries any OpenAI-compatible `/chat/completions` endpoint directly using
   Python stdlib `urllib.request` (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`), saves raw
   outputs, and scores them against `hk-rules-mcp`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import execute_tool  # noqa: E402

BENCH_DIR = REPO_ROOT / "benchmarks"
PROMPTS_PATH = BENCH_DIR / "hk_2026_trap_prompts.json"
DEFAULT_BASELINE_PATH = BENCH_DIR / "fixtures" / "stale_pre2026_llm_responses.jsonl"

FINAL_ANSWER_RE = re.compile(r"FINAL_ANSWER\s*:\s*([^\n\r`]+)", re.IGNORECASE)
INT_TOKEN_RE = re.compile(r"-?\d[\d,]*")
BOOL_TOKEN_RE = re.compile(r"\b(true|false|yes|no)\b", re.IGNORECASE)
MAX_RESPONSE_BYTES = 4 * 1024 * 1024  # 4 MiB


def validate_remote_url(raw_url: str, *, flag_name: str = "URL") -> str:
    """Allow https:// URLs, or http:// strictly for loopback (127.0.0.1 / localhost)."""
    url = raw_url.strip()
    if not url or any(ch.isspace() for ch in url):
        raise ValueError(f"{flag_name} must be a non-empty URL without whitespace (got {raw_url!r})")
    parsed = urllib.parse.urlparse(url)
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"{flag_name} must not embed credentials (got {raw_url!r})")
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise ValueError(f"{flag_name} must include a non-empty hostname (got {raw_url!r})")
    if parsed.scheme == "https":
        return url
    if parsed.scheme == "http" and hostname in ("127.0.0.1", "localhost"):
        return url
    raise ValueError(
        f"{flag_name} must use https:// (or http://127.0.0.1 / http://localhost only), got {raw_url!r}"
    )


class _SameOriginRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects that change scheme, host, or port or embed credentials."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        resolved = urllib.parse.urljoin(req.full_url, newurl)
        orig = urllib.parse.urlparse(req.full_url)
        dest = urllib.parse.urlparse(resolved)
        if (
            dest.scheme != orig.scheme
            or (dest.hostname or "").lower() != (orig.hostname or "").lower()
            or dest.port != orig.port
            or dest.username is not None
            or dest.password is not None
        ):
            raise urllib.error.HTTPError(
                req.full_url,
                code,
                f"Blocked cross-scheme or off-host redirect to {resolved}",
                headers,
                fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, resolved)


def _open_and_read_json(req: urllib.request.Request, *, timeout: int) -> Any:
    opener = urllib.request.build_opener(_SameOriginRedirectHandler)
    with opener.open(req, timeout=timeout) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError(f"HTTP response exceeded {MAX_RESPONSE_BYTES} byte limit")
    return json.loads(raw.decode("utf-8"))


def load_benchmark() -> dict[str, Any]:
    return json.loads(PROMPTS_PATH.read_text(encoding="utf-8"))


def compute_mcp_ground_truth(item: dict[str, Any]) -> int | bool:
    receipt = execute_tool(item["mcp_tool"], item["mcp_args"])
    if not receipt.get("ok"):
        raise RuntimeError(f"MCP tool failed for {item['id']}: {receipt}")
    val = receipt[item["extract_receipt_field"]]
    divisor = item.get("receipt_divisor")
    if divisor:
        if val % divisor != 0:
            raise AssertionError(f"Non-integer HKD receipt {val} / {divisor} on {item['id']}")
        return int(val // divisor)
    return val


def verify_ground_truth() -> list[dict[str, Any]]:
    bench = load_benchmark()
    prompts = bench["prompts"]
    if len(prompts) != 10:
        raise AssertionError(f"Expected 10 prompts, found {len(prompts)}")
    verified: list[dict[str, Any]] = []
    for item in prompts:
        truth = compute_mcp_ground_truth(item)
        if truth != item["expected_answer"]:
            raise AssertionError(
                f"Ground-truth drift on {item['id']}: prompt={item['expected_answer']!r} vs mcp={truth!r}"
            )
        verified.append({**item, "verified_truth": truth})
    return verified


def verify_remote_mcp_endpoint(mcp_url: str) -> list[dict[str, Any]]:
    validated_url = validate_remote_url(mcp_url, flag_name="--verify-remote-mcp")
    bench = load_benchmark()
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
            "User-Agent": "hk-rules-mcp-benchmark/0.1.0",
        },
        method="POST",
    )
    batch_resp = _open_and_read_json(req, timeout=20)
    by_id = {row["id"]: row["result"]["structuredContent"] for row in batch_resp}
    verified: list[dict[str, Any]] = []
    for idx, item in enumerate(prompts):
        receipt = by_id[idx + 1]
        val = receipt[item["extract_receipt_field"]]
        divisor = item.get("receipt_divisor")
        truth = int(val // divisor) if divisor else val
        if truth != item["expected_answer"]:
            raise AssertionError(f"Remote MCP drift on {item['id']}: {truth!r} != {item['expected_answer']!r}")
        verified.append({**item, "verified_truth": truth})
    return verified


def parse_llm_answer(raw_text: str, answer_type: str) -> int | bool | None:
    text = raw_text.strip()
    candidate = text
    matches = FINAL_ANSWER_RE.findall(text)
    if matches:
        candidate = matches[-1].strip()
    else:
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and "answer" in obj:
                candidate = str(obj["answer"])
        except json.JSONDecodeError:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            candidate = lines[-1] if lines else ""

    if answer_type == "int":
        nums = INT_TOKEN_RE.findall(candidate)
        if not nums:
            return None
        return int(nums[-1].replace(",", ""))

    if answer_type == "bool":
        b_matches = BOOL_TOKEN_RE.findall(candidate)
        if not b_matches:
            return None
        tok = b_matches[-1].lower()
        return tok in ("true", "yes")

    raise ValueError(f"Unsupported answer_type: {answer_type}")


def score_responses(responses_by_id: dict[str, str], label: str) -> dict[str, Any]:
    verified = verify_ground_truth()
    rows: list[dict[str, Any]] = []
    passed = 0
    for item in verified:
        pid = item["id"]
        truth = item["verified_truth"]
        raw = responses_by_id.get(pid, "")
        parsed = parse_llm_answer(raw, item["answer_type"]) if raw else None
        ok = parsed is not None and type(parsed) is type(truth) and parsed == truth
        if ok:
            passed += 1
            diagnosis = "PASS (exact match with Lean 4 / MCP receipt)"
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
                "category": item["category"],
                "expected": truth,
                "parsed": parsed,
                "passed": ok,
                "diagnosis": diagnosis,
            }
        )
    return {
        "label": label,
        "total": len(verified),
        "passed": passed,
        "accuracy_pct": round((passed * 100) / len(verified), 1),
        "mcp_accuracy_pct": 100.0,
        "rows": rows,
    }


def format_markdown_report(report: dict[str, Any]) -> str:
    lines = [
        f"## HK 2026 Statutory Trap Benchmark (`{report['label']}` vs `hk-rules-mcp`)",
        "",
        f"- **Raw LLM (`{report['label']}`):** `{report['passed']}/{report['total']}` (`{report['accuracy_pct']}%`)",
        f"- **`hk-rules-mcp` (Lean 4.36.0 + `DATA.GOV.HK` Fact Lock):** `{report['total']}/{report['total']}` (`100.0%`)",
        "",
        "| # | Statutory Trap | `hk-rules-mcp` Truth | Raw LLM | Verdict & Failure Diagnosis |",
        "| :---: | :--- | :---: | :---: | :--- |",
    ]
    for idx, r in enumerate(report["rows"], start=1):
        status = "PASS" if r["passed"] else "FAIL"
        lines.append(
            f"| {idx} | `{r['id']}` | `{r['expected']}` | `{r['parsed']}` | **{status}** — {r['diagnosis']} |"
        )
    return "\n".join(lines)


def load_jsonl_responses(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw_ln in path.read_text(encoding="utf-8").splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        row = json.loads(ln)
        out[str(row["id"])] = str(row["response"])
    return out


def query_live_openai_compat(model: str, base_url: str, api_key: str, out_jsonl: Path | None) -> dict[str, str]:
    validated_base = validate_remote_url(base_url, flag_name="--base-url")
    bench = load_benchmark()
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
                "User-Agent": "hk-rules-mcp-benchmark/0.1.0",
            },
            method="POST",
        )
        payload = _open_and_read_json(req, timeout=45)
        content = payload["choices"][0]["message"]["content"]
        out[item["id"]] = content
        saved_lines.append(json.dumps({"id": item["id"], "model": model, "response": content}))

    if out_jsonl:
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        out_jsonl.write_text("\n".join(saved_lines) + "\n", encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Run HK 2026 Statutory Trap Benchmark.")
    parser.add_argument("--verify-ground-truth", action="store_true", help="Verify all 10 ground-truth receipts via MCP.")
    parser.add_argument("--verify-remote-mcp", help="Verify all 10 ground-truth receipts over HTTPS against a live /mcp URL.")
    parser.add_argument("--demo-baseline", action="store_true", help="Score reproducible pre-2026 baseline fixture.")
    parser.add_argument("--score-jsonl", type=Path, help="Score a JSONL file of raw LLM responses.")
    parser.add_argument("--label", default="raw-llm-no-mcp", help="Display label for scored model.")
    parser.add_argument("--live-llm", action="store_true", help="Query live OpenAI-compatible /chat/completions endpoint.")
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL", "gpt-4o-mini"))
    parser.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"))
    parser.add_argument("--save-jsonl", type=Path, help="Optional path to save live LLM responses.")
    parser.add_argument("--json", action="store_true", help="Emit JSON scorecard instead of Markdown.")
    args = parser.parse_args()

    if args.verify_ground_truth:
        verified = verify_ground_truth()
        print(f"PASS: All {len(verified)}/10 benchmark ground-truth receipts verified against hk-rules-mcp.")
        return 0

    if args.verify_remote_mcp:
        verified = verify_remote_mcp_endpoint(args.verify_remote_mcp)
        print(f"PASS: All {len(verified)}/10 benchmark receipts verified live over HTTPS against {args.verify_remote_mcp}.")
        return 0

    if args.live_llm:
        api_key = os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            print("ERROR: Set LLM_API_KEY or OPENAI_API_KEY for --live-llm.", file=sys.stderr)
            return 2
        responses = query_live_openai_compat(args.model, args.base_url, api_key, args.save_jsonl)
        report = score_responses(responses, label=args.model)
    elif args.score_jsonl:
        responses = load_jsonl_responses(args.score_jsonl)
        report = score_responses(responses, label=args.label)
    else:
        responses = load_jsonl_responses(DEFAULT_BASELINE_PATH)
        report = score_responses(responses, label="stale-pre2026-llm-baseline")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_markdown_report(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
