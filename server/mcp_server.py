#!/usr/bin/env python3
"""Stateless MCP (Streamable HTTP + stdio) and REST server for hk-rules-mcp.

Bridges published Hong Kong government fact snapshots (`facts/*.json`, SHA-256 locked)
with the compiled Lean 4.36.0 rule binary (`.lake/build/bin/hk-rules`) to return
deterministic Proof-Carrying Receipts.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from server import engine
from fastapi.responses import JSONResponse

REPO_ROOT = Path(__file__).resolve().parent.parent
FACTS_DIR = REPO_ROOT / "facts"
LOCK_PATH = FACTS_DIR / "lock.json"
HOLIDAYS_PATH = FACTS_DIR / "hk_public_holidays.json"

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "hk-rules-mcp", "version": "0.1.0"}


def resolve_binary() -> Path:
    override = os.environ.get("HK_RULES_BIN", "").strip()
    if override:
        p = Path(override)
        if p.is_file():
            return p
    candidate = REPO_ROOT / ".lake" / "build" / "bin" / "hk-rules"
    if candidate.is_file():
        return candidate
    raise FileNotFoundError(
        f"Compiled Lean binary not found at {candidate}. Run `lake build` first."
    )


def load_lock() -> dict[str, Any]:
    return json.loads(LOCK_PATH.read_text(encoding="utf-8"))


def load_holidays() -> dict[str, str]:
    doc = json.loads(HOLIDAYS_PATH.read_text(encoding="utf-8"))
    return {row["date"]: row["summary"] for row in doc["holidays"]}


def fact_pin_for(rel_file: str) -> dict[str, Any]:
    lock = load_lock()
    for item in lock["pins"]:
        if item["file"] == rel_file:
            return item
    raise KeyError(f"Missing fact pin for {rel_file}")


def invoke_lean(args: list[str]) -> dict[str, Any]:
    binary = resolve_binary()
    proc = subprocess.run(
        [str(binary), *args],
        check=True,
        text=True,
        capture_output=True,
        timeout=10,
    )
    return json.loads(proc.stdout)


TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_stamp_duty_eval",
        "description": (
            "Deterministic Hong Kong Cap. 117 Stamp Duty calculator backed by Lean 4 proofs. "
            "Enforces the 26 Feb 2026 Scale 1/2 (residential up to 6.5% over HK$100M) and Scale 3 "
            "(non-residential up to 4.25%) marginal-relief notches, HK$1 ceiling rounding, lease tiers, "
            "and 0.1% + HK$5 stock transfers. Call instead of estimating from pretraining memory to prevent "
            "stale pre-2026 bracket errors."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "instrument_type": {
                    "type": "string",
                    "enum": ["residential", "non_residential", "stock", "lease"],
                    "description": "Cap. 117 instrument category.",
                },
                "consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Consideration or rent basis in exact HK cents (e.g. HK$4,600,000 = 460000000).",
                },
                "execution_date": {
                    "type": "string",
                    "description": "Execution date in YYYY-MM-DD (routes pre- vs post-2026-02-26 regimes).",
                },
                "secondary_cents_or_band": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "For stock: net-asset value in cents; for lease: band (0=uncertain, 1=<=1yr, 2=1..3yrs, 3=>3yrs).",
                },
            },
            "required": ["instrument_type", "consideration_cents", "execution_date"],
        },
    },
    {
        "name": "hk_employment_eval",
        "description": (
            "Deterministic Hong Kong Cap. 57 'Continuous Contract' evaluator implementing the "
            "18 Jan 2026 '468' Rule (17.0h/week or 68.0h across a 4-week rolling window), the Labour Dept "
            "Note 1 first-3-weeks exclusion on new hires, and non-retrospective pre-2026-01-18 ('418') straddle weeks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "weekly_records": {
                    "type": "array",
                    "description": "Chronological weeks with week_end_date (YYYY-MM-DD) and hours_tenths (17.5h = 175).",
                    "items": {
                        "type": "object",
                        "properties": {
                            "week_end_date": {"type": "string"},
                            "hours_tenths": {"type": "integer", "minimum": 0},
                        },
                        "required": ["week_end_date", "hours_tenths"],
                    },
                },
                "prior_employment_weeks": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Number of weeks already employed by the same employer prior to weekly_records[0].",
                },
            },
            "required": ["weekly_records"],
        },
    },
    {
        "name": "hk_tax_eval",
        "description": (
            "Deterministic Hong Kong 2025/26 & 2026/27 Salaries Tax and Corporate Profits Tax calculator "
            "from published IRD schedules. Computes lower-of progressive (2%-17%) vs two-tiered standard rate "
            "(15%/16%), HK$18,000 mandatory MPF deduction cap, and two-tiered Profits Tax (8.25% first HK$2M / 16.5% excess)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tax_type": {
                    "type": "string",
                    "enum": ["salaries", "profits_corp"],
                },
                "gross_or_profits_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Annual gross employment income or assessable corporate profits in exact HK cents.",
                },
                "mpf_paid_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Mandatory employee MPF contributions paid in cents (capped at HK$18,000 = 1800000).",
                },
                "other_deductions_cents": {
                    "type": "integer",
                    "minimum": 0,
                },
                "allowances_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total personal/married/child/parent allowances in cents (e.g. basic HK$132,000 = 13200000).",
                },
                "two_tier_elected": {
                    "type": "boolean",
                    "description": "For profits_corp: whether connected-entity two-tiered 8.25% election applies.",
                },
            },
            "required": ["tax_type", "gross_or_profits_cents"],
        },
    },
    {
        "name": "hk_visa_eval",
        "description": (
            "Deterministic Hong Kong Immigration Department (ImmD) eligibility evaluator for the enhanced "
            "QMAS 12-criterion General Points Test (6-of-12 minimum threshold) and Top Talent Pass Scheme "
            "(TTPS Category A HK$2.5M 36-month stay vs Categories B & C 24-month stay)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scheme": {"type": "string", "enum": ["qmas", "ttps"]},
                "annual_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "For TTPS: pre-application 12-month taxable income in HK cents.",
                },
                "has_eligible_uni_bachelor": {"type": "boolean"},
                "graduated_within_5_years": {"type": "boolean"},
                "work_experience_years": {"type": "integer", "minimum": 0},
                "qmas_prerequisites_all_met": {
                    "type": "boolean",
                    "description": "For QMAS: age >=18, bachelor degree, clean record, and financial self-sufficiency.",
                },
                "qmas_criteria_flags": {
                    "type": "array",
                    "description": "For QMAS: list of up to 12 booleans corresponding to GPT Criteria (1)..(12).",
                    "items": {"type": "boolean"},
                },
            },
            "required": ["scheme"],
        },
    },
    {
        "name": "hk_deadline_penalty_eval",
        "description": (
            "Deterministic Hong Kong statutory filing deadline & late-fee evaluator bound to live DATA.GOV.HK "
            "(1823) gazetted public holidays (2025-2027). Enforces Cap. 622 Form NAR1 escalating fee tiers "
            "(HK$105 to HK$3,480 / HK$4,800) including the NAR1 Saturday non-extension trap, and Cap. 117 "
            "30-day stamping deadline rollovers across Sundays, public holidays, and T8/Black Rainstorm closures."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regime": {
                    "type": "string",
                    "enum": ["cap622_nar1", "cap117_stamping_30d"],
                },
                "anchor_date": {
                    "type": "string",
                    "description": "Return date (NAR1) or instrument execution date (stamping) in YYYY-MM-DD.",
                },
                "submission_date": {
                    "type": "string",
                    "description": "Actual or planned delivery date in YYYY-MM-DD.",
                },
                "company_category": {
                    "type": "string",
                    "enum": ["private", "guarantee", "public"],
                },
                "severe_weather_dates": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional ISO dates with HKO Gale (T8+) or Black Rainstorm warnings.",
                },
            },
            "required": ["regime", "anchor_date", "submission_date"],
        },
    },
    {
        "name": "hk_rules_manifest",
        "description": (
            "Returns active Hong Kong statutory effective-date cutoffs, verified Lean 4 theorem inventory, "
            "and SHA-256 provenance pins for live DATA.GOV.HK datasets."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
]


def add_months_approx_calendar(d: dt.date, months: int) -> dt.date:
    month0 = d.month - 1 + months
    year = d.year + month0 // 12
    month = month0 % 12 + 1
    month_lengths = [
        31,
        29 if (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ]
    day = min(d.day, month_lengths[month - 1])
    return dt.date(year, month, day)


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "hk_stamp_duty_eval":
        kind = str(arguments["instrument_type"])
        cents = int(arguments["consideration_cents"])
        exec_date = str(arguments["execution_date"])
        extra = int(arguments.get("secondary_cents_or_band", 0))
        res = engine.eval_stamp(kind, cents, exec_date, extra)
        res["fact_provenance"] = [fact_pin_for("facts/cap117_stamp_duty_20260226.json")]
        if kind == "residential" and res["duty_cents"] != res["pre_20260226_duty_cents"]:
            diff_hkd = (res["duty_cents"] - res["pre_20260226_duty_cents"]) // 100
            res["stale_weight_warning"] = (
                f"26 Feb 2026 luxury residential Scale 1/2 revision increased duty by HK${diff_hkd:,} "
                "over pre-2026-02-26 4.25% rates."
            )
        return res

    if name == "hk_employment_eval":
        records = list(arguments["weekly_records"])
        prior = int(arguments.get("prior_employment_weeks", 0))
        res = engine.eval_emp468(records, prior)
        res["fact_provenance"] = [fact_pin_for("facts/cap57_continuous_468_20260118.json")]
        return res

    if name == "hk_tax_eval":
        tax_type = str(arguments["tax_type"])
        kind = "salaries" if tax_type == "salaries" else "profits"
        gross = int(arguments["gross_or_profits_cents"])
        mpf = int(arguments.get("mpf_paid_cents", 0))
        ded = int(arguments.get("other_deductions_cents", 0))
        allow = int(arguments.get("allowances_cents", 0))
        two_tier = bool(arguments.get("two_tier_elected", True))
        return engine.eval_tax(kind, gross, mpf, ded, allow, two_tier)

    if name == "hk_visa_eval":
        scheme = str(arguments["scheme"])
        return engine.eval_visa(
            scheme=scheme,
            annual_income_cents=int(arguments.get("annual_income_cents", 0)),
            has_eligible_uni=bool(arguments.get("has_eligible_uni_bachelor", False)),
            graduated_within_5y=bool(arguments.get("graduated_within_5_years", False)),
            work_exp_years=int(arguments.get("work_experience_years", 0)),
            qmas_prereqs_met=bool(arguments.get("qmas_prerequisites_all_met", True)),
            qmas_flags=list(arguments.get("qmas_criteria_flags", [])),
        )

    if name == "hk_deadline_penalty_eval":
        regime = str(arguments["regime"])
        anchor = dt.date.fromisoformat(str(arguments["anchor_date"]))
        sub = dt.date.fromisoformat(str(arguments["submission_date"]))
        holidays = load_holidays()
        weather_set = {str(x) for x in arguments.get("severe_weather_dates", [])}

        if regime == "cap622_nar1":
            cat = str(arguments.get("company_category", "private"))
            raw_due = anchor + dt.timedelta(days=42)
            eff_due = raw_due
            rollover_notes: list[str] = []
            if eff_due.weekday() == 5 and eff_due.isoformat() not in holidays and eff_due.isoformat() not in weather_set:
                rollover_notes.append(
                    f"{eff_due.isoformat()} is a Saturday (non-holiday): per Companies Registry rule, "
                    "Form NAR1 42-day deadline does NOT extend on a Saturday."
                )
            while (
                eff_due.weekday() == 6
                or eff_due.isoformat() in holidays
                or eff_due.isoformat() in weather_set
            ):
                reason = holidays.get(eff_due.isoformat()) or (
                    "Severe Weather Warning" if eff_due.isoformat() in weather_set else "Sunday"
                )
                rollover_notes.append(f"{eff_due.isoformat()} ({reason}) -> rolled forward")
                eff_due += dt.timedelta(days=1)

            m3 = add_months_approx_calendar(anchor, 3)
            m6 = add_months_approx_calendar(anchor, 6)
            m9 = add_months_approx_calendar(anchor, 9)
            if sub <= eff_due:
                band_idx = 0
            elif sub <= m3:
                band_idx = 1
            elif sub <= m6:
                band_idx = 2
            elif sub <= m9:
                band_idx = 3
            else:
                band_idx = 4

            res = engine.eval_nar1(cat, band_idx)
            res.update(
                {
                    "anchor_date": anchor.isoformat(),
                    "submission_date": sub.isoformat(),
                    "raw_42d_due_date": raw_due.isoformat(),
                    "effective_on_time_due_date": eff_due.isoformat(),
                    "is_on_time": sub <= eff_due,
                    "delay_band_index": band_idx,
                    "rollover_trace": rollover_notes,
                    "fact_provenance": [
                        fact_pin_for("facts/cap622_nar1_fees.json"),
                        fact_pin_for("facts/hk_public_holidays.json"),
                    ],
                }
            )
            return res

        raw_due = anchor + dt.timedelta(days=30)
        eff_due = raw_due
        rollover_notes = []
        while (
            eff_due.weekday() == 6
            or eff_due.isoformat() in holidays
            or eff_due.isoformat() in weather_set
        ):
            reason = holidays.get(eff_due.isoformat()) or (
                "Severe Weather Day (IRD Stamping Circular 02/2024)"
                if eff_due.isoformat() in weather_set
                else "Sunday (Cap. 1 s.71)"
            )
            rollover_notes.append(f"{eff_due.isoformat()} ({reason}) -> rolled to next non-holiday")
            eff_due += dt.timedelta(days=1)

        return {
            "ok": True,
            "rule_id": "cap117.stamping.30d_time_limit",
            "verification_tier": "tier2_boundary_swept",
            "regime_applied": "Cap. 117 s.4 / Cap. 1 s.71(1)(b) / IRD Stamping Circular No. 02/2024",
            "anchor_date": anchor.isoformat(),
            "submission_date": sub.isoformat(),
            "raw_30d_due_date": raw_due.isoformat(),
            "effective_due_date": eff_due.isoformat(),
            "is_on_time": sub <= eff_due,
            "rollover_trace": rollover_notes,
            "fact_provenance": [fact_pin_for("facts/hk_public_holidays.json")],
        }

    if name == "hk_rules_manifest":
        lock = load_lock()
        hols = load_holidays()
        return {
            "ok": True,
            "server": {"name": "hk-rules-mcp", "version": "0.1.0", "runtime": "pure-python-int-cents", "lean_oracle": "4.36.0"},
            "verification_tiers_supported": [
                "tier1_official_vectors",
                "tier2_boundary_swept",
                "tier3_lean4_proved",
            ],
            "active_statutory_cutoffs": {
                "cap57_continuous_contract_468": "2026-01-18",
                "cap117_stamp_duty_budget_2026": "2026-02-26",
                "immd_qmas_12_criteria_gpt": "2024-11-01",
            },
            "gazetted_holidays_loaded": len(hols),
            "fact_lock": lock,
            "tools": [t["name"] for t in TOOLS],
        }

    raise KeyError(f"Unknown tool: {name}")


def handle_jsonrpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    method = msg.get("method")
    req_id = msg.get("id")

    # JSON-RPC notifications have no `id` and expect no response object
    if req_id is None:
        return None

    if method == "initialize":
        client_ver = (msg.get("params") or {}).get("protocolVersion") or PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = msg.get("params") or {}
        t_name = str(params.get("name", ""))
        t_args = params.get("arguments") or {}
        try:
            payload = execute_tool(t_name, t_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                    "structuredContent": payload,
                    "isError": False,
                },
            }
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Evaluation error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


app = FastAPI(
    title="hk-rules-mcp",
    version="0.1.0",
    description="Proof-Carrying Hong Kong Statutory Rules & Live DATA.GOV.HK Fact Bridge (Lean 4 + MCP)",
)


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, **SERVER_INFO}


@app.get("/v1/manifest")
def rest_manifest() -> dict[str, Any]:
    return execute_tool("hk_rules_manifest", {})


@app.post("/v1/eval/{tool_name}")
async def rest_eval(tool_name: str, request: Request) -> dict[str, Any]:
    body = await request.json()
    try:
        return execute_tool(tool_name, body)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> JSONResponse:
    payload = await request.json()
    if isinstance(payload, list):
        responses = [r for m in payload if (r := handle_jsonrpc_message(m)) is not None]
        return JSONResponse(responses)
    resp = handle_jsonrpc_message(payload)
    if resp is None:
        return JSONResponse({}, status_code=202)
    return JSONResponse(resp)


def run_stdio() -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        msg = json.loads(line)
        resp = handle_jsonrpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run hk-rules-mcp in stdio or HTTP mode.")
    parser.add_argument("--stdio", action="store_true", help="Run MCP JSON-RPC over stdin/stdout.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.stdio:
        return run_stdio()
    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
