#!/usr/bin/env python3
"""Stateless MCP (Streamable HTTP + stdio) and REST server for hk-rules-mcp.

Bridges published Hong Kong government fact snapshots (`facts/*.json`, SHA-256 locked)
with the pure-Python integer-cent runtime (`hk_rules_mcp/engine.py`, differential-verified in CI
against Lean 4.36.0) to return deterministic Proof-Carrying Receipts, PII-free demand
telemetry, bounded per-IP rate limiting, and Official MCP Registry discovery.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import copy
import datetime as dt
import hashlib
import ipaddress
import json
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from hk_rules_mcp import __version__, engine
from hk_rules_mcp.lean_theorem_kinds import LEAN_THEOREM_KINDS

PACKAGE_DIR = Path(__file__).resolve().parent
BUNDLED_DATA_DIR = PACKAGE_DIR / "_data"
REPO_ROOT = PACKAGE_DIR.parent
FACTS_DIR = REPO_ROOT / "facts" if (REPO_ROOT / "facts" / "lock.json").is_file() else BUNDLED_DATA_DIR / "facts"
LOCK_PATH = FACTS_DIR / "lock.json"
HOLIDAYS_PATH = FACTS_DIR / "hk_public_holidays.json"
SERVER_JSON_PATH = (
    REPO_ROOT / "server.json"
    if (REPO_ROOT / "server.json").is_file()
    else BUNDLED_DATA_DIR / "server.json"
)
ROADMAP_JSON_PATH = (
    REPO_ROOT / "roadmap.json"
    if (REPO_ROOT / "roadmap.json").is_file()
    else (
        FACTS_DIR / "roadmap.json"
        if (FACTS_DIR / "roadmap.json").is_file()
        else BUNDLED_DATA_DIR / "roadmap.json"
    )
)

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "hk-rules-mcp", "version": __version__}
VALID_PACKS: tuple[str, ...] = ("statutes", "funds", "securities", "accounting")
VALID_PROFILES: tuple[str, ...] = ("full", "compact")
MAX_COMPARE_SCENARIOS = 8
MAX_AUDIT_CLAIMS = 20
MAX_AUDIT_FIELD_DEPTH = 4
COMPACT_TOOL_NAMES: tuple[str, ...] = (
    "hk_rules_manifest",
    "hk_rules_evaluate",
    "hk_rules_compare",
    "hk_rules_audit_draft",
)
META_TOOL_NAMES: frozenset[str] = frozenset(COMPACT_TOOL_NAMES)
_READ_ONLY_ANNOTATIONS: dict[str, bool] = {
    "readOnlyHint": True,
    "destructiveHint": False,
    "idempotentHint": True,
    "openWorldHint": False,
}
SERVER_INSTRUCTIONS = (
    "Use hk-rules-mcp instead of pretraining memory for Hong Kong statutory, tax, fund, "
    "accounting, and securities calculations. Pass monetary amounts as exact integer HK cents "
    "(1 HKD = 100 cents), hours in integer tenths (17.5h = 175), and dates as YYYY-MM-DD. "
    "In ?profile=compact, call hk_rules_manifest(rule_id=...) to inspect exact inputSchema before "
    "calling hk_rules_evaluate; use hk_rules_compare for 2-8 side-by-side scenarios and "
    "hk_rules_audit_draft to batch-verify 1-20 numeric/date/boolean draft claims. Never upgrade "
    "verification_tier or omit stale_weight_warning or schedule_coverage_warning from receipts."
)
UNKNOWN_SLUG_RE = re.compile(r"^hk_[a-z0-9_]{2,40}$")
_AUDIT_FIELD_SEGMENT_RE = re.compile(r"^[A-Za-z0-9_]{1,64}$")
HOST_HEADER_RE = re.compile(r"^[A-Za-z0-9.-]+(?::\d{1,5})?$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
_TIER_RANK: dict[str, int] = {
    "tier1_official_vectors": 1,
    "tier2_boundary_swept": 2,
    "tier3_lean4_proved": 3,
}
MAX_JSONRPC_BATCH = 20
MAX_REQUEST_BODY_BYTES = 65_536
MAX_JSON_DEPTH = 32
MAX_WEEKLY_RECORDS = 260
MAX_WEATHER_DATES = 64
MAX_ROLLOVER_DAYS = 90
MAX_DPS_ACCOUNTS = 64
MAX_INT_BOUND = 10**15
_DEFAULT_PROFILE: str = "full"
_DEFAULT_PACKS: frozenset[str] | None = None
_SERVER_JSON_CACHE: dict[str, Any] | None = None
_DEFAULT_FACTS_ROOT = (REPO_ROOT / "facts").resolve()
_BUNDLED_FACTS_ROOT = (BUNDLED_DATA_DIR / "facts").resolve()
_LOCK_CACHE: dict[str, Any] | None = None
_LOCK_CACHE_KEY: tuple[str, str] | None = None
_LOCK_CACHE_OWNER_ID: int | None = None
_LOCK_PINS_BY_FILE: dict[str, dict[str, Any]] = {}
_FACT_JSON_CACHE: dict[tuple[str, str], Any] = {}
_HOLIDAYS_CACHE: dict[str, str] | None = None
_HOLIDAY_COVERAGE_YEARS_CACHE: frozenset[int] | None = None
_CACHE_LOCK = threading.Lock()


class _PayloadTooLargeError(Exception):
    pass


class _RequestTimeoutError(Exception):
    pass


class _UnknownToolError(KeyError):
    pass


def _validate_pin_rel_path(rel_file: Any) -> str:
    if not isinstance(rel_file, str) or not rel_file:
        raise ValueError(f"Fact pin 'file' must be a non-empty string (got {rel_file!r})")
    if "\\" in rel_file or rel_file.startswith("/") or rel_file.endswith("/"):
        raise ValueError(f"Fact pin 'file' must be a relative POSIX path under facts/: {rel_file!r}")
    parts = Path(rel_file).parts
    if len(parts) < 2 or parts[0] != "facts" or ".." in parts:
        raise ValueError(f"Fact pin 'file' must stay under facts/ without traversal: {rel_file!r}")
    return rel_file


def _verify_pin_bytes(pin: dict[str, Any], rel_file: str, target: Path) -> bytes:
    bytes_val = pin["bytes"]
    sha256_val = pin["sha256"]
    raw = target.read_bytes()
    if len(raw) != bytes_val:
        raise ValueError(
            f"Fact pin byte-length mismatch for {rel_file!r}: expected {bytes_val}, got {len(raw)}"
        )
    actual_sha = hashlib.sha256(raw).hexdigest()
    if actual_sha != sha256_val:
        raise ValueError(
            f"Fact pin SHA-256 mismatch for {rel_file!r}: expected {sha256_val}, got {actual_sha}"
        )
    return raw


def _validate_and_verify_pin(
    pin: dict[str, Any],
    facts_root: Path,
    *,
    require_file: bool = True,
) -> tuple[str, bytes | None]:
    rel_file = _validate_pin_rel_path(pin.get("file"))
    sha256_val = pin.get("sha256")
    if not isinstance(sha256_val, str) or not _SHA256_HEX_RE.fullmatch(sha256_val):
        raise ValueError(f"Invalid sha256 in pin for {rel_file!r}")
    bytes_val = pin.get("bytes")
    if isinstance(bytes_val, bool) or not isinstance(bytes_val, int) or bytes_val < 0:
        raise ValueError(f"Invalid bytes in pin for {rel_file!r}")
    upstream = pin.get("upstream_url")
    if not isinstance(upstream, str) or not upstream or any(ch.isspace() for ch in upstream):
        raise ValueError(f"Invalid upstream_url in pin for {rel_file!r}")
    parsed_url = urlparse(upstream)
    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username is not None
        or parsed_url.password is not None
    ):
        raise ValueError(f"Invalid upstream_url in pin for {rel_file!r}")
    rel_subpath = rel_file.split("/", 1)[1]
    target = facts_root.joinpath(rel_subpath).resolve()
    if not target.is_relative_to(facts_root):
        raise ValueError(f"Fact pin escapes facts directory: {rel_file!r}")
    if not target.is_file():
        if require_file:
            raise ValueError(f"Missing pinned fact file: {rel_file!r}")
        return rel_file, None
    return rel_file, _verify_pin_bytes(pin, rel_file, target)


def _load_lock_unlocked() -> dict[str, Any]:
    global _LOCK_CACHE, _LOCK_CACHE_KEY, _LOCK_CACHE_OWNER_ID, _HOLIDAYS_CACHE, _HOLIDAY_COVERAGE_YEARS_CACHE, _IMMD_UNIS_CACHE
    facts_root = FACTS_DIR.resolve()
    current_key = (str(facts_root), str(LOCK_PATH.resolve()))
    if (
        _LOCK_CACHE is None
        or _LOCK_CACHE_KEY != current_key
        or id(_LOCK_CACHE) != _LOCK_CACHE_OWNER_ID
    ):
        _LOCK_PINS_BY_FILE.clear()
        _FACT_JSON_CACHE.clear()
        _HOLIDAYS_CACHE = None
        _HOLIDAY_COVERAGE_YEARS_CACHE = None
        _IMMD_UNIS_CACHE = None

        facts_root_key = str(facts_root)
        is_default_facts_root = facts_root in (_DEFAULT_FACTS_ROOT, _BUNDLED_FACTS_ROOT)
        base_doc = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        pins_by_file: dict[str, dict[str, Any]] = {}
        verified_json_by_file: dict[tuple[str, str], Any] = {}

        def _register_pin(entry: dict[str, Any], source_label: str) -> None:
            rel_file, raw = _validate_and_verify_pin(
                entry,
                facts_root,
                require_file=is_default_facts_root,
            )
            if rel_file in pins_by_file:
                raise ValueError(f"Duplicate fact pin entry for {rel_file!r} in {source_label}")
            pins_by_file[rel_file] = entry
            if raw is not None:
                try:
                    verified_json_by_file[(facts_root_key, rel_file)] = json.loads(raw.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    pass

        for item in base_doc.get("pins", []):
            if not isinstance(item, dict):
                raise ValueError("Pin entry in facts/lock.json must be a JSON object")
            _register_pin(item, "facts/lock.json")

        pins_dir = FACTS_DIR / "pins"
        if pins_dir.is_dir():
            for pin_file in sorted(pins_dir.glob("*.json")):
                frag = json.loads(pin_file.read_text(encoding="utf-8"))
                if isinstance(frag, list):
                    entries = frag
                elif isinstance(frag, dict) and "pins" in frag:
                    entries = frag["pins"]
                elif isinstance(frag, dict):
                    entries = [frag]
                else:
                    raise ValueError(f"Unsupported pin fragment structure in {pin_file.name}")
                for entry in entries:
                    if not isinstance(entry, dict):
                        raise ValueError(f"Pin entry in {pin_file.name} must be a JSON object")
                    _register_pin(entry, f"facts/pins/{pin_file.name}")

        base_doc["pins"] = list(pins_by_file.values())
        _LOCK_PINS_BY_FILE.update(pins_by_file)
        _FACT_JSON_CACHE.update(verified_json_by_file)
        _LOCK_CACHE = base_doc
        _LOCK_CACHE_KEY = current_key
        _LOCK_CACHE_OWNER_ID = id(base_doc)
    return _LOCK_CACHE


def load_lock() -> dict[str, Any]:
    with _CACHE_LOCK:
        return copy.deepcopy(_load_lock_unlocked())


def _load_verified_fact_json_unlocked(rel_file: str) -> Any:
    if not isinstance(rel_file, str) or not rel_file:
        raise ValueError(f"Fact path must be a non-empty relative POSIX string (got {rel_file!r})")
    if "\\" in rel_file or rel_file.startswith("/") or Path(rel_file).is_absolute() or ".." in Path(rel_file).parts:
        raise ValueError(f"Fact path must be a relative POSIX path under facts/ without traversal: {rel_file!r}")
    prefixed = rel_file if rel_file.startswith("facts/") else f"facts/{rel_file}"
    normalized = _validate_pin_rel_path(prefixed)
    name = normalized.split("/", 1)[1]
    facts_root = FACTS_DIR.resolve()
    target = facts_root.joinpath(name).resolve()
    if not target.is_relative_to(facts_root):
        raise ValueError(f"Fact path escapes facts directory: {rel_file!r}")

    _load_lock_unlocked()
    pin = _LOCK_PINS_BY_FILE.get(normalized)
    if pin is None:
        raise ValueError(f"Fact file {normalized!r} is not pinned in facts/lock.json or facts/pins/")

    cache_key = (str(facts_root), normalized)
    if cache_key not in _FACT_JSON_CACHE:
        _, raw = _validate_and_verify_pin(pin, facts_root, require_file=True)
        assert raw is not None
        _FACT_JSON_CACHE[cache_key] = json.loads(raw.decode("utf-8"))
    return copy.deepcopy(_FACT_JSON_CACHE[cache_key])


def load_verified_fact_json(rel_file: str) -> Any:
    with _CACHE_LOCK:
        return _load_verified_fact_json_unlocked(rel_file)


def _load_verified_fact_or_module_default(rel_file: str, default_path: Path) -> Any:
    facts_root = FACTS_DIR.resolve()
    subpath = rel_file.split("/", 1)[1] if rel_file.startswith("facts/") else rel_file
    if (
        (facts_root / subpath).is_file()
        or facts_root in (_DEFAULT_FACTS_ROOT, _BUNDLED_FACTS_ROOT)
    ):
        return load_verified_fact_json(rel_file)
    with _CACHE_LOCK:
        _load_lock_unlocked()
        pin = _LOCK_PINS_BY_FILE.get(rel_file)
        if pin is None or not default_path.is_file():
            raise ValueError(f"Missing pinned fact file: {rel_file!r}")
        raw = _verify_pin_bytes(pin, rel_file, default_path.resolve())
        return json.loads(raw.decode("utf-8"))


def _populate_holidays_caches_unlocked() -> None:
    global _HOLIDAYS_CACHE, _HOLIDAY_COVERAGE_YEARS_CACHE
    facts_root = FACTS_DIR.resolve()
    rel_file = "facts/hk_public_holidays.json"
    if (
        (facts_root / "hk_public_holidays.json").is_file()
        or facts_root in (_DEFAULT_FACTS_ROOT, _BUNDLED_FACTS_ROOT)
    ):
        doc = _load_verified_fact_json_unlocked(rel_file)
    else:
        _load_lock_unlocked()
        pin = _LOCK_PINS_BY_FILE.get(rel_file)
        if pin is None or not HOLIDAYS_PATH.is_file():
            raise ValueError(f"Missing pinned fact file: {rel_file!r}")
        raw = _verify_pin_bytes(pin, rel_file, HOLIDAYS_PATH.resolve())
        doc = json.loads(raw.decode("utf-8"))
    _HOLIDAYS_CACHE = {row["date"]: row["summary"] for row in doc["holidays"]}
    raw_years = doc.get("coverage_years")
    if isinstance(raw_years, list) and raw_years:
        _HOLIDAY_COVERAGE_YEARS_CACHE = frozenset(int(y) for y in raw_years)
    else:
        _HOLIDAY_COVERAGE_YEARS_CACHE = frozenset(int(row["date"][:4]) for row in doc["holidays"])


def load_holidays() -> dict[str, str]:
    with _CACHE_LOCK:
        if _LOCK_CACHE is None or _HOLIDAYS_CACHE is None:
            _populate_holidays_caches_unlocked()
        assert _HOLIDAYS_CACHE is not None
        return dict(_HOLIDAYS_CACHE)


def load_holiday_coverage_years() -> frozenset[int]:
    with _CACHE_LOCK:
        if _LOCK_CACHE is None or _HOLIDAY_COVERAGE_YEARS_CACHE is None or _HOLIDAYS_CACHE is None:
            _populate_holidays_caches_unlocked()
        assert _HOLIDAY_COVERAGE_YEARS_CACHE is not None
        return _HOLIDAY_COVERAGE_YEARS_CACHE


def _note_unchecked_weather(res: dict[str, Any], raw_weather: Any, due_date: dt.date) -> None:
    """Say that a late result assumes no warning on the due date. A warning can only extend the deadline."""
    if raw_weather is None and not res["is_on_time"]:
        res["severe_weather_note"] = (
            f"Assumes no gale (No. 8 or above) or black rainstorm warning on {due_date.isoformat()}. A warning on any "
            "part of that day extends the deadline (Cap. 1 s.71(1)(b)); list such dates in severe_weather_dates."
        )


def _apply_holiday_coverage_guard(
    res: dict[str, Any],
    years_checked: tuple[int, ...],
    coverage_years: frozenset[int],
) -> None:
    missing = sorted({y for y in years_checked if y not in coverage_years})
    sorted_cov = sorted(coverage_years)
    res["holiday_coverage_years"] = sorted_cov
    if not missing:
        res["holiday_coverage_complete"] = True
        return

    res["holiday_coverage_complete"] = False
    if res.get("verification_tier") in ("tier3_lean4_proved", "tier2_boundary_swept"):
        res["verification_tier"] = "tier1_official_vectors"
    cov_span = f"{sorted_cov[0]}–{sorted_cov[-1]}" if sorted_cov else "none"
    missing_str = ", ".join(str(y) for y in missing)
    res["stale_weight_warning"] = (
        f"Year(s) {missing_str} fall outside pinned 1823 Gazette public-holiday coverage "
        f"({cov_span}); gazetted public holidays in those years are not yet locked and "
        "may be treated as working days."
    )


# Issue #142: dated fact files pin `covered_until` (last date the pinned figures are known to cover) and
# `coverage_kind` (why the coverage ends there — `"annual_review"` covers both regular review calendars and
# pinned annual verification horizons). Structural statutes with neither leave both unset.
# `covered_from` is the first covered date. It is only needed where the evaluator accepts earlier dates.
_FROM_FACT_FILE = object()
SCHEDULE_COVERAGE_KINDS: tuple[str, ...] = ("finite_published_table", "annual_review")


def read_schedule_coverage(fact_doc: Any, fact_file: str) -> tuple[str, str]:
    """Return the validated `(covered_until, coverage_kind)` pinned in a dated fact file (fails closed)."""
    if not isinstance(fact_doc, dict):
        raise ValueError(f"Dated fact file {fact_file!r} must be a JSON object.")
    raw_until = fact_doc.get("covered_until")
    parsed_until: dt.date | None = None
    if isinstance(raw_until, str):
        try:
            parsed_until = dt.date.fromisoformat(raw_until)
        except ValueError:
            parsed_until = None
    if parsed_until is None or parsed_until.isoformat() != raw_until:
        raise ValueError(f"Dated fact file {fact_file!r} must pin 'covered_until' as a YYYY-MM-DD string.")
    kind = fact_doc.get("coverage_kind")
    if kind not in SCHEDULE_COVERAGE_KINDS:
        raise ValueError(
            f"Dated fact file {fact_file!r} must pin 'coverage_kind' as one of {SCHEDULE_COVERAGE_KINDS}."
        )
    return raw_until, kind


def _apply_schedule_coverage_guard(
    res: dict[str, Any],
    *,
    fact_file: str,
    fact_doc: Any,
    governing_date: str,
    schedule_label: str,
    note: str | None = None,
    covered_from: Any = _FROM_FACT_FILE,
) -> dict[str, Any]:
    """Issue #142: flag receipts whose governing date is outside the pinned schedule's coverage.

    Past `covered_until`, or before `covered_from` where one is pinned, the evaluator still returns figures from
    the pinned schedule (Option A), but the receipt says so in dedicated fields and steps `verification_tier`
    down to `tier1_official_vectors`, like `_apply_holiday_coverage_guard`. `covered_from` defaults to the fact
    file's own key; pass it when one section starts later than the rest of the file. Existing domain warnings
    (`stale_weight_warning`) are never touched.
    """
    covered_until, kind = read_schedule_coverage(fact_doc, fact_file)
    if covered_from is _FROM_FACT_FILE:
        covered_from = fact_doc.get("covered_from", _FROM_FACT_FILE)
    has_start = covered_from is not _FROM_FACT_FILE
    if has_start:
        # A null or non-canonical pin must not silently remove the lower bound.
        if _req_iso_date(covered_from, "covered_from").isoformat() != covered_from or covered_from > covered_until:
            raise ValueError(f"Dated fact file {fact_file!r} must pin 'covered_from' as YYYY-MM-DD, by 'covered_until'.")
        res["schedule_covered_from"] = covered_from
    checked_iso = _req_iso_date(governing_date, "governing_date").isoformat()
    too_early = has_start and checked_iso < covered_from
    res["schedule_covered_until"] = covered_until
    if checked_iso <= covered_until and not too_early:
        res["schedule_coverage_complete"] = True
        return res

    res["schedule_coverage_complete"] = False
    if res.get("verification_tier") in ("tier3_lean4_proved", "tier2_boundary_swept"):
        res["verification_tier"] = "tier1_official_vectors"
    if too_early:
        why = (
            f"{checked_iso} is before {covered_from}, the first date covered by the pinned {schedule_label}. "
            "The earliest pinned schedule was used, but a different one may have applied on that date"
        )
    elif kind == "annual_review":
        why = (
            f"{checked_iso} is after {covered_until}, the last date the pinned {schedule_label} are taken to cover. "
            "The latest pinned schedule was used and may have been updated since"
        )
    else:
        why = (
            f"{checked_iso} is after {covered_until}, the last date in the pinned {schedule_label}. "
            "The latest pinned schedule was used, but a later one may apply"
        )
    target = "figures for that date" if too_early else "current figures"
    res["schedule_coverage_warning"] = (
        f"{why}; check the {target} with the official source ({fact_file})." + (f" {note}" if note else "")
    )
    return res


def _summarize_schedule_coverage(out: dict[str, Any], receipts: list[dict[str, Any]]) -> None:
    """Issue #142: surface nested schedule-coverage gaps on hk_rules_compare / hk_rules_audit_draft receipts."""
    checked = [r for r in receipts if isinstance(r.get("schedule_coverage_complete"), bool)]
    if not checked:
        return
    warnings: list[str] = []
    for r in checked:
        warn = r.get("schedule_coverage_warning")
        if r["schedule_coverage_complete"] is False and isinstance(warn, str) and warn and warn not in warnings:
            warnings.append(warn)
    out["schedule_coverage_complete"] = all(r["schedule_coverage_complete"] for r in checked)
    if warnings:
        out["schedule_coverage_warning"] = " | ".join(warnings)
        out["schedule_coverage_warnings"] = warnings


HA_LIMITS_PATH = FACTS_DIR / "ha_income_asset_limits.json"


def load_ha_limits() -> dict[str, Any]:
    return _load_verified_fact_or_module_default("facts/ha_income_asset_limits.json", HA_LIMITS_PATH)


def fact_pin_for(rel_file: str) -> dict[str, Any]:
    with _CACHE_LOCK:
        _load_lock_unlocked()
        pin = _LOCK_PINS_BY_FILE.get(rel_file)
        if pin is None:
            raise KeyError(f"Missing fact pin for {rel_file}")
        return copy.deepcopy(pin)


IMMD_UNIS_PATH = FACTS_DIR / "immd_eligible_universities.json"
_IMMD_UNIS_CACHE: dict[str, Any] | None = None
CAP112_PROPERTY_TAX_PATH = FACTS_DIR / "cap112_property_tax.json"


def load_cap112_property_tax_facts() -> dict[str, Any]:
    return _load_verified_fact_or_module_default("facts/cap112_property_tax.json", CAP112_PROPERTY_TAX_PATH)


def load_immd_universities() -> dict[str, Any]:
    global _IMMD_UNIS_CACHE
    with _CACHE_LOCK:
        if _LOCK_CACHE is None or _IMMD_UNIS_CACHE is None:
            doc = _load_verified_fact_json_unlocked("facts/immd_eligible_universities.json")
            engine._build_immd_lookup_tables(doc)
            _IMMD_UNIS_CACHE = doc
        return _IMMD_UNIS_CACHE


TOOLS: list[dict[str, Any]] = [
    {
        "name": "hk_housing_eval",
        "description": (
            "Deterministic Hong Kong Housing Authority (HA) household income and net-asset eligibility "
            "evaluator for Public Rental Housing (PRH 2026/27, effective >= 2026-04-01, 1 to 10+ persons, "
            "Remark 2 all-elderly 2x asset ceiling, and non-related elderly schedule), Home Ownership Scheme "
            "(HOS 2025) & White Form Secondary Market (WSM 2025) White Form limits, and HOS Green Form / "
            "Green Form Subsidised Home Ownership Scheme (GSH) income & asset exemptions. Enforces statutory "
            "5% mandatory MPF deduction (capped at HK$1,500/month per earner) and domestic property ownership disqualification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scheme": {
                    "type": "string",
                    "enum": ["prh", "hos_white_form", "wsm_white_form", "hos_green_form", "gsh_green_form"],
                    "description": "Housing Authority scheme category.",
                },
                "household_size": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 30,
                    "description": "Number of born household members listed on the application (1 to 30; 10+ uses 10-person or above ceiling).",
                },
                "monthly_gross_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total monthly gross household income in exact HK cents (provide either this or earner_monthly_gross_incomes_cents).",
                },
                "mandatory_mpf_deduction_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Optional declared statutory mandatory MPF / recognised ORSO contribution in HK cents (voluntary contributions excluded; capped at 5% and HK$1,500 per earner).",
                },
                "earner_monthly_gross_incomes_cents": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0},
                    "description": "Optional list of 1..16 individual earners' monthly gross employment incomes in HK cents (automatically deducts each earner's Cap. 485 mandatory 5% MPF: 0 below HK$7,100, capped at HK$1,500).",
                },
                "net_asset_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Total household net asset value in exact HK cents.",
                },
                "application_date": {
                    "type": "string",
                    "description": "Application date in YYYY-MM-DD (defaults to 2026-04-01 for PRH 2026/27 schedule).",
                },
                "all_elderly_60_plus": {
                    "type": "boolean",
                    "description": "For PRH ordinary families: True if ALL members are aged >= 60 (doubles PRH net-asset limit under Remark 2).",
                },
                "is_non_related_elderly": {
                    "type": "boolean",
                    "description": "For PRH: True if applying under Non-Related Elderly Households schedule (2 to 10+ unrelated elderly persons aged >= 60).",
                },
                "unborn_children_16w_plus": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 5,
                    "description": "Number of unborn children with >= 16 weeks pregnancy medical certificate (counts toward effective household size).",
                },
                "owns_hk_domestic_property": {
                    "type": "boolean",
                    "description": "True if applicant or any household member owns domestic property in Hong Kong within the statutory non-ownership window.",
                },
                "has_valid_green_form_or_prh_tenancy": {
                    "type": "boolean",
                    "description": "For hos_green_form / gsh_green_form: True if holding an eligible HA/HKHS PRH tenancy or valid Green Form Certificate.",
                },
            },
            "required": ["scheme", "household_size"],
        },
    },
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
                    "enum": ["residential", "non_residential", "scale1_part2", "stock", "lease"],
                    "description": (
                        "Cap. 117 instrument category ('scale1_part2' selects the historical First Schedule "
                        "Head 1(1)/(1A) Part 2 of Scale 1 schedule, 1.5% to 8.5%, in force 2013-02-23 to "
                        "2016-11-04 residential / 2013-02-23 to 2020-11-25 non-residential; repealed 2020-11-26)."
                    ),
                },
                "consideration_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Consideration or rent basis in exact HK cents (e.g. HK$4,600,000 = 460000000).",
                },
                "execution_date": {
                    "type": "string",
                    "description": (
                        "Execution date in YYYY-MM-DD (routes 2025-02-26..2026-02-25 vs >= 2026-02-26 regimes; "
                        "dates before 2025-02-26 are rejected except for instrument_type='scale1_part2')."
                    ),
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
            "Deterministic Hong Kong Cap. 57 Employment Ordinance & Cap. 608 Minimum Wage evaluator: "
            "(1) 'continuous_468' mode: 18 Jan 2026 '468' Continuous Contract rule (17.0h/wk or 68.0h/4-wk), "
            "Note 1 first-3-weeks exclusion, and pre-2026-01-18 ('418') straddle weeks; "
            "(2) 'leave_smw' mode: phased statutory holidays (14->15->17), 7-14d annual leave, and "
            "1 May 2026 HK$43.10/hr SMW & HK$17,600/mo hours-recording cap."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "mode": {
                    "type": "string",
                    "enum": ["continuous_468", "leave_smw"],
                    "description": "Evaluation mode (defaults to 'continuous_468' when weekly_records is supplied, or 'leave_smw' when evaluation_date is supplied).",
                },
                "evaluation_date": {"type": "string", "description": "For leave_smw: YYYY-MM-DD evaluation date (>= 2023-05-01)."},
                "completed_years_of_service": {"type": "integer", "minimum": 0, "maximum": 80},
                "duty_hours_tenths": {"type": "integer", "minimum": 0, "description": "For leave_smw: on-duty working hours in tenths (200.0h = 2000)."},
                "meal_break_hours_tenths": {"type": "integer", "minimum": 0},
                "meal_break_on_duty_or_contractual": {"type": "boolean"},
                "wages_payable_for_period_cents": {"type": "integer", "minimum": 0},
                "is_monthly_wage_period": {"type": "boolean"},
                "wage_period_days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 31,
                    "description": (
                        "For leave_smw when is_monthly_wage_period=false: number of days in the wage period "
                        "(1-31) for Cap. 57 s.49A(3A) pro-rata hours-recording exemption cap."
                    ),
                },
                "exemption_type": {
                    "type": "string",
                    "enum": ["none", "live_in_domestic_worker", "specified_student_intern"],
                },
                "weekly_records": {
                    "type": "array",
                    "description": (
                        "Chronological weeks with week_end_date (YYYY-MM-DD, a Saturday; consecutive weeks exactly "
                        "7 days apart) and hours_tenths (17.5h = 175)."
                    ),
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
                "prior_week_hours_tenths": {
                    "type": "array",
                    "items": {"type": "integer", "minimum": 0, "maximum": 1680},
                    "maxItems": 3,
                    "description": (
                        "Hours (tenths) worked in up to 3 weeks immediately before weekly_records[0], oldest first, "
                        "used for the 68-hour four-week test on the first records. Without it, a sub-17h week "
                        "needing those weeks is reported with evaluation_status='undetermined'."
                    ),
                },
            },
            "required": [],
        },
    },
    {
        "name": "hk_severance_lsp_eval",
        "description": (
            "Deterministic Hong Kong Cap. 57 Severance Payment (SP) & Long Service Payment (LSP) calculator "
            "for monthly-rated employees (2/3 of last full month's wages or 12-month average per year, pro-rated "
            "by the length of the incomplete service year, 365 or 366 days) implementing the 1 May 2025 MPF offsetting abolition "
            "two-tranche regime, or one formula for employees who never had MPF or ORSO contributions (s.31ZEA). Enforces the HK$22,500 monthly wage cap, HK$390,000 aggregate cap with excess "
            "deducted from the post-transition portion, qualifying service checks (SP >= 2y, LSP >= 5y), and "
            "strict ERMC (pre-transition only) vs ERVC/gratuity offset isolation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "payment_type": {
                    "type": "string",
                    "enum": ["sp", "lsp"],
                    "description": "Cap. 57 entitlement category: Severance Payment ('sp', requires >= 2 years continuous service) or Long Service Payment ('lsp', requires >= 5 years).",
                },
                "termination_date": {
                    "type": "string",
                    "description": "Inclusive employment termination date in YYYY-MM-DD (routes pre- vs post-2025-05-01 regimes).",
                },
                "commencement_date": {
                    "type": "string",
                    "description": "Optional inclusive commencement date in YYYY-MM-DD (derives pre/post service when explicit years/days omitted).",
                },
                "pre_transition_monthly_wage_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Monthly-rated employee's last full month's wages (or 12-month average) immediately preceding 2025-05-01 in HK cents (capped at HK$22,500 = 2250000).",
                },
                "termination_monthly_wage_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Monthly-rated employee's last full month's wages (or 12-month average) immediately preceding termination in HK cents (capped at HK$22,500 = 2250000).",
                },
                "pre_transition_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100,
                    "description": "Complete reckonable years of service before 2025-05-01 (0..100).",
                },
                "pre_transition_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 365,
                    "description": "Incomplete-year pro-rata days of service before 2025-05-01 (0..365).",
                },
                "post_transition_years": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 100,
                    "description": "Complete reckonable years of service on or after 2025-05-01 (0..100).",
                },
                "post_transition_days": {
                    "type": "integer",
                    "minimum": 0,
                    "maximum": 365,
                    "description": "Incomplete-year pro-rata days of service on or after 2025-05-01 (0..365).",
                },
                "employer_mandatory_mpf_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Accrued benefits from employer's mandatory MPF contributions (ERMC) in HK cents (offsets pre-transition portion only).",
                },
                "employer_voluntary_mpf_or_gratuity_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Accrued benefits from employer's voluntary MPF contributions (ERVC) or years-of-service gratuities in HK cents (offsets both portions).",
                },
                "scheme_contributions_payable": {
                    "type": "boolean",
                    "description": (
                        "Whether the employer had to contribute to an MPF or occupational retirement scheme at any time in this "
                        "employment (Cap. 57 s.31ZEA). Changes the amount only if service straddles 2025-05-01. true for someone who turned 65 "
                        "or 18 during it. false only if never: for example a domestic helper, or someone already 65 when it began "
                        "or still under 18 when it ended, without such a scheme. The last wages then apply to the whole service: "
                        "omit pre_transition_monthly_wage_cents and employer_mandatory_mpf_cents. If omitted, true is assumed."
                    ),
                },
            },
            "required": ["termination_date", "termination_monthly_wage_cents"],
        },
    },
    {
        "name": "hk_tax_eval",
        "description": (
            "Deterministic Hong Kong 2025/26 & 2026/27 Salaries Tax and Corporate Profits Tax calculator "
            "from published IRD schedules. Computes lower-of progressive (2%-17%) vs two-tiered standard rate "
            "(15%/16%), HK$18,000 mandatory MPF deduction cap, and two-tiered Profits Tax (8.25% first HK$2M / 16.5% excess). "
            "For year_of_assessment '2025/26', Salaries Tax, Profits Tax and Personal Assessment totals are after the "
            "one-off 100% tax reduction (maximum HK$3,000 per case; not available for Property Tax)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tax_type": {
                    "type": "string",
                    "enum": ["salaries", "profits_corp", "property"],
                },
                "gross_rental_income_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "For property: annual gross rental income in HK cents.",
                },
                "irrecoverable_rent_cents": {"type": "integer", "minimum": 0},
                "owner_paid_rates_cents": {"type": "integer", "minimum": 0},
                "rental_mortgage_interest_cents": {"type": "integer", "minimum": 0},
                "salaries_net_income_before_allowances_cents": {"type": "integer", "minimum": 0},
                "year_of_assessment": {
                    "type": "string",
                    "enum": ["2025/26", "2026/27"],
                    "description": (
                        "IRD Year of Assessment (default '2026/27'). For property it sets the default "
                        "personal_allowances_cents; for salaries it sets the default allowances_cents when that field "
                        "is omitted ('2025/26' = HK$132,000; '2026/27' = HK$145,000 basic allowance). '2025/26' also "
                        "applies the one-off tax reduction (maximum HK$3,000 per case), so pass it for any 2025/26 bill."
                    ),
                },
                "personal_allowances_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": (
                        "For property: total personal/married/child/parent allowances in cents "
                        "(defaults to HK$132,000 for 2025/26 or HK$145,000 for 2026/27 when omitted)."
                    ),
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
                    "description": (
                        "Total personal/married/child/parent allowances in cents. When omitted for salaries, defaults "
                        "to the basic allowance for year_of_assessment (2026/27: HK$145,000 = 14500000; 2025/26: "
                        "HK$132,000 = 13200000) and the receipt records default_basic_allowance_applied=true. Pass 0 "
                        "explicitly for no allowance."
                    ),
                },
                "qdap_cents": {"type": "integer", "minimum": 0},
                "tvc_cents": {"type": "integer", "minimum": 0},
                "vhis_per_person_cents": {"type": "array", "items": {"type": "integer", "minimum": 0}, "maxItems": 32},
                "self_education_cents": {"type": "integer", "minimum": 0},
                "domestic_rent_cents": {
                    "type": "integer",
                    "minimum": 0,
                    "description": (
                        "For salaries: the taxpayer's own share of the rent paid in the year, in HK cents. With co-tenants, "
                        "enter the total rent divided by the number of co-tenants, not the total."
                    ),
                },
                "domestic_rent_newborn": {"type": "boolean"},
                "domestic_rent_cotenants": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 16,
                    "default": 1,
                    "description": (
                        "For salaries: number of co-tenants sharing the domestic tenancy under Cap. 112 s.26Z(1) "
                        "(scales the HK$100,000 / HK$120,000 ceiling to floor(base_cap / N); 1..16, default 1)."
                    ),
                },
                "domestic_rent_tenancy_months": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 12,
                    "default": 12,
                    "description": (
                        "For salaries: number of months in the year of assessment covered by the qualifying domestic "
                        "tenancy under Cap. 112 s.26Z(2) / s.26ZA(3) (pro-rates the HK$100,000 / HK$120,000 ceiling by "
                        "months / 12 and co-tenant count; 1..12, default 12)."
                    ),
                },
                "two_tier_elected": {
                    "type": "boolean",
                    "description": "For profits_corp: whether connected-entity two-tiered 8.25% election applies.",
                },
            },
            "required": ["tax_type"],
        },
    },
    {
        "name": "hk_visa_eval",
        "description": (
            "Deterministic Hong Kong Immigration Department (ImmD) eligibility evaluator for the enhanced "
            "QMAS 12-criterion General Points Test (6-of-12 minimum threshold), Top Talent Pass Scheme "
            "(TTPS Category A HK$2.5M 36-month stay vs Categories B & C 24-month stay) including SHA-256 "
            "verification against the ImmD Aggregate List of Eligible Universities (2025 to 2027 lists, by application date), "
            "and FAQ exclusions, and Cap. 115 Schedule 1 Para. 2(b)/2(d) 7-year continuous ordinary "
            "residence (pr_7yr) with s.2(4) excluded categories, ROP145 180-day absence flags, and ImmD "
            "3-month talent vs 28-day extension filing windows."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scheme": {"type": "string", "enum": ["qmas", "ttps", "pr_7yr"]},
                "paragraph_mode": {
                    "type": "string",
                    "enum": ["para_2b_chinese_citizen", "para_2d_non_chinese"],
                    "description": (
                        "For pr_7yr: Cap. 115 Sch. 1 Para. 2(b) (Chinese citizen: any continuous 7-yr streak) "
                        "vs Para. 2(d) (non-Chinese: 7-yr streak must immediately precede evaluation_date; default)."
                    ),
                },
                "residence_periods": {
                    "type": "array",
                    "maxItems": 64,
                    "description": "For pr_7yr: list of {start_date, end_date, stay_category} spans.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "start_date": {"type": "string"},
                            "end_date": {"type": "string"},
                            "stay_category": {
                                "type": "string",
                                "enum": list(engine.PR7YR_ALL_STAY_CATEGORIES),
                            },
                        },
                        "required": ["start_date", "end_date", "stay_category"],
                    },
                },
                "absence_periods": {
                    "type": "array",
                    "maxItems": 128,
                    "description": "For pr_7yr: optional list of {departure_date, return_date} absences.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "departure_date": {"type": "string"},
                            "return_date": {"type": "string"},
                        },
                        "required": ["departure_date", "return_date"],
                    },
                },
                "evaluation_date": {"type": "string", "description": "For pr_7yr: YYYY-MM-DD evaluation date."},
                "current_limit_of_stay_expiry": {"type": "string", "description": "For pr_7yr: optional YYYY-MM-DD limit-of-stay expiry."},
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
                "university_name": {
                    "type": "string",
                    "description": "Optional awarding university name (English, Traditional/Simplified Chinese, or canonical alias) verified against the ImmD TTPS/QMAS Aggregate List.",
                },
                "awarding_unit_or_campus": {
                    "type": "string",
                    "description": "Optional school, continuing-education arm, extension division, branch campus, or qualification note (e.g. 'HKU SPACE', 'Harvard Extension School').",
                },
                "is_continuing_ed_or_branch_arm": {
                    "type": "boolean",
                    "description": "Explicit structured override indicating a continuing-education arm, branch school, extension school, or subsidiary school excluded under ImmD FAQ.",
                },
                "application_date": {
                    "type": "string",
                    "description": (
                        f"Optional application date in YYYY-MM-DD (default '{engine.IMMD_DEFAULT_APPLICATION_DATE}'); "
                        "selects the ImmD Aggregate List in force on that date (updated each 1 January)."
                    ),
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
            "(HK$105 to HK$3,480 / HK$4,800) including the NAR1 Saturday non-extension trap, Cap. 117 "
            "30-day stamping deadline rollovers across Sundays, public holidays, and T8/Black Rainstorm closures, "
            "and Cap. 622 s.610 AGM / s.431 financial-statement laying deadlines (cap622_agm: 9-month "
            "private/guarantee vs 6-month public / public-subsidiary window, s.610(2) first-ARP >=12m "
            "max-rule, and s.611/s.612/s.613 exemptions)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "regime": {
                    "type": "string",
                    "enum": ["cap622_nar1", "cap117_stamping_30d", "cap622_agm"],
                },
                "is_subsidiary_of_public_company": {
                    "type": "boolean",
                    "description": "For cap622_agm: True if a private company was a subsidiary of a public company during the FY (shortens s.610 AGM window from 9m to 6m).",
                },
                "accounting_reference_end_date": {
                    "type": "string",
                    "description": "For cap622_agm: accounting reference period end date in YYYY-MM-DD.",
                },
                "is_first_accounting_period": {"type": "boolean"},
                "incorporation_date": {"type": "string", "description": "Optional YYYY-MM-DD (required when is_first_accounting_period is True)."},
                "is_single_member": {"type": "boolean"},
                "has_s613_dispensation_resolution": {"type": "boolean"},
                "is_dormant": {"type": "boolean"},
                "proposed_agm_or_circulation_date": {
                    "type": "string",
                    "description": "For cap622_agm: planned AGM holding or financial-statement circulation date in YYYY-MM-DD.",
                },
                "anchor_date": {
                    "type": "string",
                    "description": "Return date (NAR1) or instrument execution date (stamping) in YYYY-MM-DD.",
                },
                "submission_date": {
                    "type": "string",
                    "description": "Actual or planned delivery date in YYYY-MM-DD. For NAR1, not before the return date.",
                },
                "company_category": {
                    "type": "string",
                    "enum": ["private", "guarantee", "public"],
                },
                "severe_weather_dates": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional ISO dates with HKO Gale (T8+) or Black Rainstorm warnings. If omitted, a late result "
                        "states that none is assumed; pass [] if you checked and there were none."
                    ),
                },
            },
            "required": ["regime"],
        },
    },
    {
        "name": "hk_deposit_protection_eval",
        "description": (
            "Deterministic Hong Kong Cap. 581 Deposit Protection Scheme (DPS) per-depositor, per-bank "
            "compensation calculator backed by Lean 4 proofs. Enforces the 1 Oct 2024 HK$800,000 limit "
            "(vs HK$500,000 prior from 2011-01-01), multi-account aggregation, Cap. 581 s.28 joint-account "
            "equal-share integer-cent attribution, and Schedule 1 exclusions (>60-month time deposits, "
            "structured deposits, bearer/offshore accounts, and non-Scheme-member institutions)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "evaluation_date": {
                    "type": "string",
                    "description": "Evaluation date in YYYY-MM-DD (>= 2011-01-01; routes pre-2024-10-01 HK$500,000 vs >= 2024-10-01 HK$800,000 limit).",
                },
                "is_scheme_member_bank": {
                    "type": "boolean",
                    "description": "Whether the institution is a HK Deposit Protection Scheme member bank (default true; restricted licence banks and DTCs are false).",
                },
                "accounts": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_DPS_ACCOUNTS,
                    "description": f"List of 1..{MAX_DPS_ACCOUNTS} deposit accounts held by the depositor at the same bank.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "balance_cents": {
                                "type": "integer",
                                "minimum": 0,
                                "description": "HKD-equivalent deposit principal + accrued interest in exact HK cents.",
                            },
                            "account_kind": {
                                "type": "string",
                                "enum": [
                                    "savings",
                                    "current",
                                    "time_deposit",
                                    "structured_deposit",
                                    "bearer_or_offshore",
                                ],
                                "description": "Account product category (default 'savings').",
                            },
                            "term_months": {
                                "type": "integer",
                                "minimum": 0,
                                "maximum": 1200,
                                "description": "Agreed original maturity in months for time_deposit (> 60 months is excluded under Cap. 581 Schedule 1 s.1(a)).",
                            },
                            "joint_holders": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 50,
                                "description": "Number of joint account holders (1..50, default 1; equal-share floor cents balance_cents // joint_holders).",
                            },
                        },
                        "required": ["balance_cents"],
                    },
                },
            },
            "required": ["evaluation_date", "accounts"],
        },
    },
    {
        "name": "hk_rules_manifest",
        "description": (
            "Returns active Hong Kong statutory effective-date cutoffs, verified Lean 4 theorem inventory, "
            "SHA-256 provenance pins for live DATA.GOV.HK datasets, authority pack catalog, and on-demand "
            "inputSchema inspection for any registered rule tool."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pack": {
                    "type": "string",
                    "enum": list(VALID_PACKS),
                    "description": "Optional domain/authority pack filter ('statutes', 'funds', 'securities', 'accounting').",
                },
                "rule_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 80,
                    "description": "Optional registered rule tool name to inspect full inputSchema and pack metadata.",
                },
            },
        },
    },
    {
        "name": "hk_rules_evaluate",
        "description": (
            "Progressive-disclosure router: dispatches a single evaluation against any registered "
            "hk_* domain rule tool by rule_id (tool name) and arguments object. Call hk_rules_manifest(rule_id=...) "
            "first when running under ?profile=compact to inspect required arguments."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "rule_id": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": 80,
                    "description": "Target registered hk_* domain tool name (e.g. 'hk_stamp_duty_eval').",
                },
                "arguments": {
                    "type": "object",
                    "description": "Exact JSON object of arguments expected by the target rule tool.",
                },
            },
            "required": ["rule_id", "arguments"],
        },
    },
    {
        "name": "hk_rules_compare",
        "description": (
            "Evaluates 2 to 8 Hong Kong rule scenarios side-by-side (e.g. Property Tax vs Personal Assessment, "
            "pre- vs post-cutoff dates, or alternative fund structures) and summarizes shared integer-cent "
            "min/max/spread outcomes with honest lowest verification_tier."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scenarios": {
                    "type": "array",
                    "minItems": 2,
                    "maxItems": MAX_COMPARE_SCENARIOS,
                    "description": f"List of 2..{MAX_COMPARE_SCENARIOS} uniquely labeled evaluation scenarios.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "label": {"type": "string", "minLength": 1, "maxLength": 80},
                            "rule_id": {"type": "string", "minLength": 1, "maxLength": 80},
                            "arguments": {"type": "object"},
                        },
                        "required": ["label", "rule_id", "arguments"],
                    },
                },
            },
            "required": ["scenarios"],
        },
    },
    {
        "name": "hk_rules_audit_draft",
        "description": (
            "Closed-loop batch auditor: verifies 1 to 20 numeric (exact HK cents), boolean, or string claims "
            "extracted from a draft memo or term sheet against deterministic hk-rules-mcp receipts, returning "
            "per-claim pass/mismatch status and total absolute cent drift."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "claims": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_AUDIT_CLAIMS,
                    "description": f"List of 1..{MAX_AUDIT_CLAIMS} structured draft claims to verify.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "claim_id": {"type": "string", "minLength": 1, "maxLength": 64},
                            "rule_id": {"type": "string", "minLength": 1, "maxLength": 80},
                            "arguments": {"type": "object"},
                            "asserted_field": {
                                "type": "string",
                                "minLength": 1,
                                "maxLength": 80,
                                "description": "Dot-separated field path in receipt (depth 1..4, e.g. 'duty_cents').",
                            },
                            "claimed_value": {
                                "description": "Claimed integer (exact HK cents/count), boolean, or string value.",
                            },
                            "tolerance_cents": {
                                "type": "integer",
                                "minimum": 0,
                                "maximum": 1_000_000_000_000,
                                "description": "Optional non-negative integer tolerance for integer claims (default 0).",
                            },
                            "value_scale": {
                                "type": "integer",
                                "enum": [1, 100],
                                "default": 1,
                                "description": "1 for exact receipt units (cents/counts); 100 for whole-HKD prose figures against *_cents fields.",
                            },
                        },
                        "required": ["claim_id", "rule_id", "arguments", "asserted_field", "claimed_value"],
                    },
                },
            },
            "required": ["claims"],
        },
    },
]

_BUILTIN_STATUTORY_CUTOFFS: dict[str, str] = {
    "cap57_mpf_offset_abolition": "2025-05-01",
    "cap57_continuous_contract_468": "2026-01-18",
    "cap117_stamp_duty_budget_2026": "2026-02-26",
    "ha_prh_income_asset_2026_27": "2026-04-01",
    "immd_qmas_12_criteria_gpt": "2024-11-01",
    "cap581_dps_800k_limit": "2024-10-01",
}

from hk_rules_mcp.rules import discover_rule_pack_metadata, discover_rule_plugins  # noqa: E402

for _builtin_tool in TOOLS:
    _builtin_tool.setdefault("annotations", dict(_READ_ONLY_ANNOTATIONS))

_BUILTIN_TOOL_NAMES: frozenset[str] = frozenset(t["name"] for t in TOOLS)
_PLUGIN_TOOLS, _PLUGIN_HANDLERS, _PLUGIN_CUTOFFS = discover_rule_plugins(
    existing_tool_names=_BUILTIN_TOOL_NAMES,
    existing_cutoffs=frozenset(_BUILTIN_STATUTORY_CUTOFFS),
)
_PLUGIN_PACK_MAP: dict[str, str] = discover_rule_pack_metadata(VALID_PACKS)
for _ptool in _PLUGIN_TOOLS:
    _ptool_copy = copy.deepcopy(_ptool)
    _ptool_copy.setdefault("annotations", dict(_READ_ONLY_ANNOTATIONS))
    TOOLS.append(_ptool_copy)

KNOWN_TOOL_NAMES: frozenset[str] = frozenset(t["name"] for t in TOOLS)
DOMAIN_TOOL_NAMES: frozenset[str] = KNOWN_TOOL_NAMES - META_TOOL_NAMES


def _load_registered_candidate_slugs(roadmap_path: Path | None = None) -> frozenset[str]:
    target_path = roadmap_path or ROADMAP_JSON_PATH
    slugs: set[str] = set()
    if target_path.is_file():
        doc = json.loads(target_path.read_text(encoding="utf-8"))
        modules = doc.get("modules", ())
        if isinstance(modules, (list, tuple)):
            for mod in modules:
                if not isinstance(mod, dict):
                    continue
                raw_candidates = mod.get("candidate_slugs", ())
                if isinstance(raw_candidates, (list, tuple)):
                    for slug in raw_candidates:
                        if isinstance(slug, str) and UNKNOWN_SLUG_RE.fullmatch(slug) and slug not in KNOWN_TOOL_NAMES:
                            slugs.add(slug)
                mcp_tool = mod.get("mcp_tool")
                if isinstance(mcp_tool, str) and UNKNOWN_SLUG_RE.fullmatch(mcp_tool) and mcp_tool not in KNOWN_TOOL_NAMES:
                    slugs.add(mcp_tool)
        return frozenset(slugs)

    from hk_rules_mcp.rules.demand_index import CANDIDATE_SLUGS_BY_CHAPTER

    for chapter_slugs in CANDIDATE_SLUGS_BY_CHAPTER.values():
        for slug in chapter_slugs:
            if isinstance(slug, str) and UNKNOWN_SLUG_RE.fullmatch(slug) and slug not in KNOWN_TOOL_NAMES:
                slugs.add(slug)
    return frozenset(slugs)


REGISTERED_CANDIDATE_SLUGS: frozenset[str] = _load_registered_candidate_slugs()
_TOOL_BY_NAME: dict[str, dict[str, Any]] = {t["name"]: t for t in TOOLS}
_TOOL_PACK_MAP: dict[str, str] = {}
for _t in TOOLS:
    _tname = _t["name"]
    if _tname in META_TOOL_NAMES:
        _TOOL_PACK_MAP[_tname] = "meta"
    elif _tname in _PLUGIN_PACK_MAP:
        _TOOL_PACK_MAP[_tname] = _PLUGIN_PACK_MAP[_tname]
    else:
        _TOOL_PACK_MAP[_tname] = "statutes"


def _parse_profile_and_packs(
    profile_raw: str | None,
    packs_raw: str | None,
) -> tuple[str, frozenset[str] | None]:
    if profile_raw is None or profile_raw == "":
        profile = "full"
    else:
        profile = profile_raw.strip()
        if profile not in VALID_PROFILES:
            raise ValueError(f"Invalid profile {profile_raw!r}; expected one of {VALID_PROFILES}.")

    if packs_raw is None or packs_raw.strip() == "":
        return profile, None

    parsed_packs: list[str] = []
    for raw_part in packs_raw.split(","):
        part = raw_part.strip()
        if not part or part not in VALID_PACKS:
            raise ValueError(f"Invalid pack {part!r} in {packs_raw!r}; expected comma-separated subset of {VALID_PACKS}.")
        parsed_packs.append(part)
    return profile, frozenset(parsed_packs)


def _select_tools_for_view(
    *,
    profile: str = "full",
    packs: frozenset[str] | None = None,
) -> list[dict[str, Any]]:
    if profile == "compact":
        return [_TOOL_BY_NAME[name] for name in COMPACT_TOOL_NAMES]
    if packs is None:
        return list(TOOLS)
    allowed_packs = packs | {"meta"}
    return [t for t in TOOLS if _TOOL_PACK_MAP.get(t["name"]) in allowed_packs]


def _normalize_client_ip(raw_ip: str) -> str:
    ip_str = raw_ip.strip()
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return ip_str
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        net = ipaddress.ip_network(f"{addr}/64", strict=False)
        return str(net.network_address)
    return str(addr)


class SlidingWindowRateLimiter:
    """Bounded per-IP sliding-window rate limiter using salted hashed keys (zero raw IPs stored)."""

    WINDOW_NS = 60_000_000_000

    def __init__(self, max_tracked_keys: int = 4096) -> None:
        self.max_tracked_keys = max_tracked_keys
        self._limit_override: int | None = None
        self._salt = secrets.token_bytes(16)
        self._lock = threading.Lock()
        self._buckets: collections.OrderedDict[str, collections.deque[int]] = collections.OrderedDict()

    def current_limit_rpm(self) -> int:
        if self._limit_override is not None:
            return max(1, self._limit_override)
        raw = os.environ.get("HK_RULES_RATE_LIMIT_RPM", "60").strip()
        try:
            parsed = int(raw)
        except ValueError:
            return 60
        return max(1, parsed)

    def configure(self, limit_rpm: int | None = None) -> None:
        with self._lock:
            self._limit_override = limit_rpm
            self._buckets.clear()

    def allow(self, client_ip: str, cost: int = 1) -> bool:
        limit = self.current_limit_rpm()
        cost = max(1, cost)
        now_ns = time.monotonic_ns()
        cutoff_ns = now_ns - self.WINDOW_NS
        norm_ip = _normalize_client_ip(client_ip)
        hashed_key = hashlib.sha256(self._salt + norm_ip.encode("utf-8")).hexdigest()[:16]

        with self._lock:
            q = self._buckets.get(hashed_key)
            if q is None:
                if len(self._buckets) >= self.max_tracked_keys:
                    self._buckets.popitem(last=False)
                q = collections.deque()
                self._buckets[hashed_key] = q
            else:
                self._buckets.move_to_end(hashed_key)
                while q and q[0] <= cutoff_ns:
                    q.popleft()

            if len(q) + cost > limit:
                return False
            q.extend([now_ns] * cost)
            return True


class TelemetryStore:
    """PII-free demand radar recording ONLY tool names, tiers, trap warnings, and bounded unknown misses."""

    MAX_UNKNOWN_SLUGS = 64
    RATE_LIMIT_LOG_INTERVAL_NS = 60_000_000_000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self.total_calls: int = 0
            self.stale_weight_warnings_fired: int = 0
            self.rate_limited_requests: int = 0
            self.unmapped_unknown_calls: int = 0
            self._last_rl_log_ns: int = 0
            self._suppressed_rl_logs: int = 0
            self.calls_by_tool: dict[str, int] = {t["name"]: 0 for t in TOOLS}
            self.unknown_tools_requested: collections.OrderedDict[str, int] = collections.OrderedDict()

    def record_rate_limited(self, transport: str) -> None:
        now_ns = time.monotonic_ns()
        emit_event: dict[str, Any] | None = None
        with self._lock:
            self.rate_limited_requests += 1
            if self._stderr_enabled(transport):
                if self._last_rl_log_ns == 0 or (now_ns - self._last_rl_log_ns) >= self.RATE_LIMIT_LOG_INTERVAL_NS:
                    emit_event = {
                        "event": "hk_rules_mcp_rate_limited",
                        "transport": transport,
                        "limit_rpm": RATE_LIMITER.current_limit_rpm(),
                        "suppressed_since_last": self._suppressed_rl_logs,
                    }
                    self._last_rl_log_ns = now_ns
                    self._suppressed_rl_logs = 0
                else:
                    self._suppressed_rl_logs += 1
        if emit_event is not None:
            sys.stderr.write(json.dumps(emit_event, separators=(",", ":")) + "\n")
            sys.stderr.flush()

    def _stderr_enabled(self, transport: str) -> bool:
        flag = os.environ.get("HK_RULES_TELEMETRY", "").strip()
        if flag == "0":
            return False
        if flag == "1":
            return True
        return transport != "stdio"

    def record_call(
        self,
        *,
        transport: str,
        requested_tool: str,
        result_payload: dict[str, Any] | None,
        ok: bool,
        latency_ms: int,
    ) -> None:
        stale_fired = bool(result_payload and "stale_weight_warning" in result_payload)
        emit_stderr = self._stderr_enabled(transport)
        with self._lock:
            self.total_calls += 1
            if requested_tool in KNOWN_TOOL_NAMES:
                tool_name = requested_tool
                unknown_slug: str | None = None
                self.calls_by_tool[tool_name] = self.calls_by_tool.get(tool_name, 0) + 1
            else:
                tool_name = "__unknown__"
                candidate = requested_tool.strip()
                if candidate in REGISTERED_CANDIDATE_SLUGS:
                    unknown_slug = candidate
                    if candidate in self.unknown_tools_requested:
                        self.unknown_tools_requested[candidate] += 1
                        self.unknown_tools_requested.move_to_end(candidate)
                    else:
                        if len(self.unknown_tools_requested) >= self.MAX_UNKNOWN_SLUGS:
                            self.unknown_tools_requested.popitem(last=False)
                        self.unknown_tools_requested[candidate] = 1
                else:
                    self.unmapped_unknown_calls += 1
                    unknown_slug = "__unmapped__"

            if stale_fired:
                self.stale_weight_warnings_fired += 1

        if emit_stderr:
            event = {
                "event": "hk_rules_mcp_call",
                "transport": transport,
                "tool_name": tool_name,
                "unknown_tool_requested": unknown_slug,
                "verification_tier": result_payload.get("verification_tier") if result_payload else None,
                "regime_applied": result_payload.get("regime_applied") if result_payload else None,
                "stale_weight_warning_fired": stale_fired,
                "ok": ok,
                "latency_ms": latency_ms,
            }
            sys.stderr.write(json.dumps(event, separators=(",", ":")) + "\n")
            sys.stderr.flush()

    def unknown_tool_counts_snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self.unknown_tools_requested)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            top_unknown = sorted(
                self.unknown_tools_requested.items(),
                key=lambda kv: (-kv[1], kv[0]),
            )[:20]
            return {
                "ok": True,
                "pii_policy": "zero_payload_values_recorded",
                "total_calls": self.total_calls,
                "stale_weight_warnings_fired": self.stale_weight_warnings_fired,
                "rate_limited_requests": self.rate_limited_requests,
                "rate_limit_rpm": RATE_LIMITER.current_limit_rpm(),
                "calls_by_tool": dict(self.calls_by_tool),
                "unmapped_unknown_calls": self.unmapped_unknown_calls,
                "unknown_tools_top": [{"tool": k, "count": v} for k, v in top_unknown],
            }


RATE_LIMITER = SlidingWindowRateLimiter()
TELEMETRY = TelemetryStore()


def _trusted_proxy_hops() -> int:
    raw = os.environ.get("HK_RULES_TRUSTED_PROXY_HOPS", "1").strip()
    try:
        hops = int(raw)
    except ValueError:
        return 1
    return hops if hops >= 1 else 1


def _parse_valid_ip(raw_token: str) -> str | None:
    token = raw_token.strip()
    if not token:
        return None
    if token.startswith("["):
        end_bracket = token.find("]")
        if end_bracket <= 1:
            return None
        ip_part = token[1:end_bracket]
        suffix = token[end_bracket + 1 :]
        if suffix:
            if not suffix.startswith(":") or not suffix[1:].isdigit():
                return None
            port = int(suffix[1:])
            if not (1 <= port <= 65535):
                return None
    else:
        try:
            return str(ipaddress.ip_address(token))
        except ValueError:
            if token.count(":") != 1:
                return None
            ip_part, port_str = token.split(":", 1)
            if not port_str.isdigit():
                return None
            port = int(port_str)
            if not (1 <= port <= 65535):
                return None
    try:
        return str(ipaddress.ip_address(ip_part))
    except ValueError:
        return None


def extract_client_ip(request: Request) -> str:
    if os.environ.get("HK_RULES_TRUST_XFF", "0").strip() == "1":
        xff = request.headers.get("x-forwarded-for", "").strip()
        if xff:
            parts = [p.strip() for p in xff.split(",") if p.strip()]
            if parts:
                hops = _trusted_proxy_hops()
                candidate_ip = parts[-hops] if len(parts) >= hops else parts[0]
                parsed = _parse_valid_ip(candidate_ip)
                if parsed is not None:
                    return parsed
    if request.client and request.client.host:
        return request.client.host
    return "local"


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


_UNSET = object()


def _req_int(
    arguments: dict[str, Any],
    key: str,
    *,
    default: Any = _UNSET,
    min_val: int = 0,
    max_val: int = MAX_INT_BOUND,
) -> int:
    if key not in arguments or arguments[key] is None:
        if default is not _UNSET:
            return int(default)
        raise ValueError(f"Missing required integer field: {key}")
    val = arguments[key]
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(f"Field {key!r} must be an integer (no booleans or floats).")
    if val < min_val or val > max_val:
        raise ValueError(f"Field {key!r} out of range ({min_val}..{max_val}).")
    return val


def _req_bool(arguments: dict[str, Any], key: str, *, default: bool) -> bool:
    if key not in arguments or arguments[key] is None:
        return default
    val = arguments[key]
    if not isinstance(val, bool):
        raise ValueError(f"Field {key!r} must be a boolean.")
    return val


def _req_enum(
    arguments: dict[str, Any],
    key: str,
    allowed: tuple[str, ...],
    *,
    default: str | None = None,
) -> str:
    if key not in arguments or arguments[key] is None:
        if default is not None:
            return default
        raise ValueError(f"Missing required field: {key}")
    val = arguments[key]
    if not isinstance(val, str) or val not in allowed:
        raise ValueError(f"Field {key!r} must be one of {allowed}.")
    return val


def _req_iso_date(raw: Any, field: str) -> dt.date:
    if not isinstance(raw, str):
        raise ValueError(f"Field {field!r} must be a YYYY-MM-DD date string.")
    _, norm_iso = engine.parse_ymd_key(raw)
    return dt.date.fromisoformat(norm_iso)


def _annotate_lean_theorem_kinds(receipt: dict[str, Any]) -> dict[str, Any]:
    """Issue #109: label each cited Lean theorem as a general property or a kernel-checked example."""
    names = receipt.get("lean_theorems") if isinstance(receipt, dict) else None
    if isinstance(names, list) and names and all(isinstance(n, str) for n in names):
        receipt["lean_theorem_kinds"] = {n: LEAN_THEOREM_KINDS.get(n, "unclassified") for n in names}
    return receipt


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return _annotate_lean_theorem_kinds(_execute_tool_impl(name, arguments))


def _execute_tool_impl(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")

    if name == "hk_housing_eval":
        scheme = _req_enum(arguments, "scheme", engine.HA_SCHEMES)
        household_size = _req_int(arguments, "household_size", min_val=1, max_val=30)
        unborn = _req_int(arguments, "unborn_children_16w_plus", default=0, min_val=0, max_val=5)
        raw_app_date = arguments.get("application_date")
        app_date = (
            _req_iso_date(raw_app_date, "application_date").isoformat()
            if raw_app_date is not None
            else "2026-04-01"
        )
        raw_earners = arguments.get("earner_monthly_gross_incomes_cents")
        earners: list[int] | None
        if raw_earners is None:
            earners = None
        elif not isinstance(raw_earners, list) or len(raw_earners) == 0 or len(raw_earners) > engine.HA_MAX_EARNERS:
            raise ValueError(
                f"earner_monthly_gross_incomes_cents must be a list of 1..{engine.HA_MAX_EARNERS} integers."
            )
        else:
            earners = []
            for idx, item in enumerate(raw_earners):
                if isinstance(item, bool) or not isinstance(item, int) or item < 0 or item > MAX_INT_BOUND:
                    raise ValueError(
                        f"earner_monthly_gross_incomes_cents[{idx}] must be a non-negative integer."
                    )
                earners.append(item)

        monthly_gross = (
            _req_int(arguments, "monthly_gross_income_cents", min_val=0)
            if arguments.get("monthly_gross_income_cents") is not None
            else None
        )
        mpf_ded = (
            _req_int(arguments, "mandatory_mpf_deduction_cents", min_val=0)
            if arguments.get("mandatory_mpf_deduction_cents") is not None
            else None
        )
        net_assets = (
            _req_int(arguments, "net_asset_cents", min_val=0)
            if arguments.get("net_asset_cents") is not None
            else None
        )
        all_elderly = _req_bool(arguments, "all_elderly_60_plus", default=False)
        non_rel_elderly = _req_bool(arguments, "is_non_related_elderly", default=False)
        owns_prop = _req_bool(arguments, "owns_hk_domestic_property", default=False)
        has_gf = _req_bool(arguments, "has_valid_green_form_or_prh_tenancy", default=False)

        ha_doc = load_ha_limits()
        res = engine.eval_housing(
            scheme=scheme,
            household_size=household_size,
            monthly_gross_income_cents=monthly_gross,
            mandatory_mpf_deduction_cents=mpf_ded,
            earner_monthly_gross_incomes_cents=earners,
            net_asset_cents=net_assets,
            application_date=app_date,
            all_elderly_60_plus=all_elderly,
            is_non_related_elderly=non_rel_elderly,
            unborn_children_16w_plus=unborn,
            owns_hk_domestic_property=owns_prop,
            has_valid_green_form_or_prh_tenancy=has_gf,
            ha_limits=ha_doc,
        )
        res["fact_provenance"] = [fact_pin_for("facts/ha_income_asset_limits.json")]
        coverage: dict[str, Any] = {
            "schedule_label": "Housing Authority income and asset limits",
            "note": "PRH limits are normally revised each 1 April.",
        }
        if scheme in ("hos_white_form", "wsm_white_form"):
            coverage = {
                "schedule_label": "HOS / WSM 2025 White Form income and asset limits",
                "note": "White Form limits are set per sale exercise, not on a fixed date.",
                "covered_from": ha_doc["hos_wsm_white_form_2025_26"]["covered_from"],
            }
        elif scheme in ("hos_green_form", "gsh_green_form"):
            coverage = {
                "schedule_label": "HOS / GSH Green Form eligibility rules",
                "note": (
                    "The bar on owning Hong Kong domestic property has applied to Green Form applicants since "
                    "applications for HOS 2023 opened on 31 July 2023."
                ),
                "covered_from": ha_doc["green_form_hos_and_gsh"]["covered_from"],
            }
        _apply_schedule_coverage_guard(
            res,
            fact_file="facts/ha_income_asset_limits.json",
            fact_doc=ha_doc,
            governing_date=res["application_date_used"],
            **coverage,
        )
        wf_inc_cap, wf_asset_cap = (
            engine.HA_WHITE_FORM_1P_LIMITS_CENTS
            if res["effective_household_size"] == 1
            else engine.HA_WHITE_FORM_2P_PLUS_LIMITS_CENTS
        )
        if res["mpf_deduction_rescued_income_gate"]:
            res["stale_weight_warning"] = (
                "Statutory 5% mandatory MPF deduction (Housing Authority Remark 1, capped at HK$1,500/earner) "
                "reduced assessable monthly income within the statutory ceiling where raw gross income would falsely fail."
            )
        elif scheme in ("hos_green_form", "gsh_green_form") and (
            res["total_monthly_gross_income_cents"] > wf_inc_cap
            or res["assessable_monthly_income_cents"] > wf_inc_cap
            or res["net_asset_cents"] > wf_asset_cap
        ):
            res["stale_weight_warning"] = (
                "Green Form (HOS / GSH) applicants holding a valid PRH tenancy or Green Form Certificate are "
                "statutorily exempt from White Form monthly income (HK$30,000 / HK$60,000) and net-asset "
                "(HK$615,000 / HK$1,230,000) caps."
            )
        return res

    if name == "hk_stamp_duty_eval":
        kind = _req_enum(arguments, "instrument_type", ("residential", "non_residential", "scale1_part2", "stock", "lease"))
        cents = _req_int(arguments, "consideration_cents")
        exec_date = _req_iso_date(arguments.get("execution_date"), "execution_date").isoformat()
        extra = _req_int(arguments, "secondary_cents_or_band", default=0)
        res = engine.eval_stamp(kind, cents, exec_date, extra)
        if kind == "scale1_part2":
            res["fact_provenance"] = [fact_pin_for("facts/cap117_scale1_part2_historical.json")]
        else:
            res["fact_provenance"] = [fact_pin_for("facts/cap117_stamp_duty_20260226.json")]
        if kind == "residential" and res["duty_cents"] != res["pre_20260226_duty_cents"]:
            diff_hkd = (res["duty_cents"] - res["pre_20260226_duty_cents"]) // 100
            res["stale_weight_warning"] = (
                f"26 Feb 2026 luxury residential Scale 1/2 revision increased duty by HK${diff_hkd:,} "
                "over pre-2026-02-26 4.25% rates."
            )
        return res

    if name == "hk_employment_eval":
        default_emp_mode = (
            "leave_smw"
            if (
                "weekly_records" not in arguments
                and any(
                    k in arguments
                    for k in (
                        "evaluation_date",
                        "duty_hours_tenths",
                        "wages_payable_for_period_cents",
                        "wage_period_days",
                        "is_monthly_wage_period",
                        "exemption_type",
                    )
                )
            )
            else "continuous_468"
        )
        emp_mode = _req_enum(arguments, "mode", ("continuous_468", "leave_smw"), default=default_emp_mode)
        if emp_mode == "leave_smw":
            eval_iso = _req_iso_date(arguments.get("evaluation_date"), "evaluation_date").isoformat()
            yrs = _req_int(arguments, "completed_years_of_service", default=0, min_val=0, max_val=80)
            duty_tenths = _req_int(arguments, "duty_hours_tenths", min_val=0, max_val=100_000)
            meal_tenths = _req_int(arguments, "meal_break_hours_tenths", default=0, min_val=0, max_val=100_000)
            meal_counted = _req_bool(arguments, "meal_break_on_duty_or_contractual", default=False)
            wages_cents = _req_int(arguments, "wages_payable_for_period_cents", min_val=0)
            is_monthly = _req_bool(arguments, "is_monthly_wage_period", default=True)
            wage_days = (
                _req_int(arguments, "wage_period_days", min_val=1, max_val=31)
                if arguments.get("wage_period_days") is not None
                else None
            )
            ex_type = _req_enum(arguments, "exemption_type", engine.LEAVE_SMW_EXEMPTIONS, default="none")
            res_smw = engine.eval_leave_smw(
                evaluation_date=eval_iso,
                completed_years_of_service=yrs,
                duty_hours_tenths=duty_tenths,
                meal_break_hours_tenths=meal_tenths,
                meal_break_on_duty_or_contractual=meal_counted,
                wages_payable_for_period_cents=wages_cents,
                is_monthly_wage_period=is_monthly,
                wage_period_days=wage_days,
                exemption_type=ex_type,
            )
            res_smw["fact_provenance"] = [fact_pin_for("facts/cap57_leave_smw.json")]
            _apply_schedule_coverage_guard(
                res_smw,
                fact_file="facts/cap57_leave_smw.json",
                fact_doc=load_verified_fact_json("facts/cap57_leave_smw.json"),
                governing_date=res_smw["evaluation_date_used"],
                schedule_label="Cap. 608 statutory minimum wage rate and s.49A hours-recording cap",
                note=(
                    "The SMW rate is reviewed every year and new rates normally start on 1 May. Statutory "
                    "holiday and annual leave counts come from Cap. 57 itself and are not affected."
                ),
            )
            if res_smw["smw_hourly_rate_cents"] == 4310 and (
                not res_smw["is_smw_compliant"]
                or (is_monthly and 1_720_000 <= wages_cents < 1_760_000)
            ):
                res_smw["stale_weight_warning"] = (
                    "Effective 1 May 2026, Cap. 608 SMW rose to HK$43.10/hr and Cap. 57 s.49A "
                    "monthly hours-recording exemption cap rose from HK$17,200 to HK$17,600/month."
                )
            return res_smw
        raw_records = arguments.get("weekly_records")
        if not isinstance(raw_records, list) or len(raw_records) > MAX_WEEKLY_RECORDS:
            raise ValueError(f"weekly_records must be a list of at most {MAX_WEEKLY_RECORDS} items.")
        records: list[dict[str, Any]] = []
        for idx, rec in enumerate(raw_records):
            if not isinstance(rec, dict):
                raise ValueError(f"weekly_records[{idx}] must be an object.")
            w_date = _req_iso_date(rec.get("week_end_date"), f"weekly_records[{idx}].week_end_date").isoformat()
            tenths = _req_int(rec, "hours_tenths", min_val=0, max_val=1680)
            records.append({"week_end_date": w_date, "hours_tenths": tenths})
        prior = _req_int(arguments, "prior_employment_weeks", default=0, min_val=0, max_val=5200)
        raw_prior_hours = arguments.get("prior_week_hours_tenths")
        prior_hours: list[int] = []
        if raw_prior_hours is not None:
            if not isinstance(raw_prior_hours, list) or len(raw_prior_hours) > 3:
                raise ValueError("prior_week_hours_tenths must be a list of at most 3 integers.")
            for idx, h in enumerate(raw_prior_hours):
                if isinstance(h, bool) or not isinstance(h, int) or not (0 <= h <= 1680):
                    raise ValueError(f"prior_week_hours_tenths[{idx}] must be an integer in 0..1680.")
                prior_hours.append(h)
        res = engine.eval_emp468(records, prior, prior_hours)
        res["fact_provenance"] = [fact_pin_for("facts/cap57_continuous_468_20260118.json")]
        return res

    if name == "hk_severance_lsp_eval":
        payment_type = _req_enum(arguments, "payment_type", ("sp", "lsp"), default="sp")
        term_date = _req_iso_date(arguments.get("termination_date"), "termination_date").isoformat()
        raw_comm = arguments.get("commencement_date")
        comm_date = (
            _req_iso_date(raw_comm, "commencement_date").isoformat()
            if raw_comm is not None
            else None
        )
        term_wage = _req_int(arguments, "termination_monthly_wage_cents", min_val=0)
        pre_wage = (
            _req_int(arguments, "pre_transition_monthly_wage_cents", min_val=0)
            if arguments.get("pre_transition_monthly_wage_cents") is not None
            else None
        )
        service_keys = (
            "pre_transition_years",
            "pre_transition_days",
            "post_transition_years",
            "post_transition_days",
        )
        has_explicit_service = any(arguments.get(k) is not None for k in service_keys)
        if has_explicit_service or comm_date is None:
            pre_years: int | None = _req_int(arguments, "pre_transition_years", default=0, min_val=0, max_val=100)
            pre_days: int | None = _req_int(arguments, "pre_transition_days", default=0, min_val=0, max_val=365)
            post_years: int | None = _req_int(arguments, "post_transition_years", default=0, min_val=0, max_val=100)
            post_days: int | None = _req_int(arguments, "post_transition_days", default=0, min_val=0, max_val=365)
        else:
            pre_years = pre_days = post_years = post_days = None
        ermc = _req_int(arguments, "employer_mandatory_mpf_cents", default=0, min_val=0)
        ervc = _req_int(arguments, "employer_voluntary_mpf_or_gratuity_cents", default=0, min_val=0)
        res = engine.eval_severance_lsp(
            termination_date=term_date,
            termination_monthly_wage_cents=term_wage,
            pre_transition_monthly_wage_cents=pre_wage,
            pre_transition_years=pre_years,
            pre_transition_days=pre_days,
            post_transition_years=post_years,
            post_transition_days=post_days,
            employer_mandatory_mpf_cents=ermc,
            employer_voluntary_mpf_or_gratuity_cents=ervc,
            commencement_date=comm_date,
            payment_type=payment_type,
            scheme_contributions_payable=(
                _req_bool(arguments, "scheme_contributions_payable", default=True)
                if arguments.get("scheme_contributions_payable") is not None
                else None
            ),
        )
        res["fact_provenance"] = [fact_pin_for("facts/cap57_sp_lsp_mpf_offset_20250501.json")]
        return res

    if name == "hk_tax_eval":
        tax_type = _req_enum(arguments, "tax_type", ("salaries", "profits_corp", "property"))
        if tax_type == "property":
            gross_rent_key = (
                "gross_or_profits_cents"
                if (
                    "gross_rental_income_cents" not in arguments
                    and arguments.get("gross_or_profits_cents") is not None
                )
                else "gross_rental_income_cents"
            )
            gross_rent = _req_int(arguments, gross_rent_key, min_val=0)
            irrec_rent = _req_int(arguments, "irrecoverable_rent_cents", default=0, min_val=0)
            owner_rates = _req_int(arguments, "owner_paid_rates_cents", default=0, min_val=0)
            mort_int = _req_int(arguments, "rental_mortgage_interest_cents", default=0, min_val=0)
            sal_net = _req_int(arguments, "salaries_net_income_before_allowances_cents", default=0, min_val=0)
            yoa = _req_enum(arguments, "year_of_assessment", engine.PROPERTY_TAX_YEARS, default="2026/27")
            pa_allow = (
                _req_int(arguments, "personal_allowances_cents", min_val=0)
                if arguments.get("personal_allowances_cents") is not None
                else None
            )
            return engine.eval_property_tax(
                gross_rental_income_cents=gross_rent,
                irrecoverable_rent_cents=irrec_rent,
                owner_paid_rates_cents=owner_rates,
                rental_mortgage_interest_cents=mort_int,
                salaries_net_income_before_allowances_cents=sal_net,
                personal_allowances_cents=pa_allow,
                year_of_assessment=yoa,
                facts=load_cap112_property_tax_facts(),
                fact_provenance=[fact_pin_for("facts/cap112_property_tax.json")],
            )
        kind = "salaries" if tax_type == "salaries" else "profits"
        gross = _req_int(arguments, "gross_or_profits_cents")
        mpf = _req_int(arguments, "mpf_paid_cents", default=0)
        ded = _req_int(arguments, "other_deductions_cents", default=0)
        year_of_assessment = _req_enum(arguments, "year_of_assessment", ("2025/26", "2026/27"), default="2026/27")
        default_allowance_ya: str | None = None
        if kind == "salaries" and arguments.get("allowances_cents") is None:
            # Issue #108: an omitted allowance defaults to the year of assessment's basic allowance
            # (explicit 0 is still honoured, e.g. for non-residents).
            from hk_rules_mcp.rules import load_fact_json

            default_allowance_ya = year_of_assessment
            allow = int(
                load_fact_json("facts/ird_salaries_deductions_2026.json")["allowances_by_year_of_assessment"][
                    default_allowance_ya
                ]["basic_allowance_cents"]
            )
        else:
            allow = _req_int(arguments, "allowances_cents", default=0)
        two_tier = _req_bool(arguments, "two_tier_elected", default=True)
        qdap = _req_int(arguments, "qdap_cents", default=0)
        tvc = _req_int(arguments, "tvc_cents", default=0)
        vhis = arguments.get("vhis_per_person_cents")
        if vhis is None:
            vhis = []
        if not isinstance(vhis, list):
            raise ValueError("vhis_per_person_cents must be a list of integers.")
        if len(vhis) > 32:
            raise ValueError("vhis_per_person_cents list length cannot exceed 32.")
        for x in vhis:
            if isinstance(x, bool) or not isinstance(x, int):
                raise ValueError("vhis_per_person_cents elements must be integers (no booleans).")
            if x < 0 or x > MAX_INT_BOUND:
                raise ValueError(f"vhis_per_person_cents elements out of range (0..{MAX_INT_BOUND}).")
        self_edu = _req_int(arguments, "self_education_cents", default=0)
        rent = _req_int(arguments, "domestic_rent_cents", default=0)
        rent_newborn = _req_bool(arguments, "domestic_rent_newborn", default=False)
        rent_cotenants = _req_int(arguments, "domestic_rent_cotenants", default=1, min_val=1, max_val=16)
        rent_tenancy_months = _req_int(arguments, "domestic_rent_tenancy_months", default=12, min_val=1, max_val=12)
        tax_res = engine.eval_tax(
            kind, gross, mpf, ded, allow, two_tier, qdap, tvc, vhis, self_edu, rent, rent_newborn, rent_cotenants,
            year_of_assessment,
            domestic_rent_tenancy_months=rent_tenancy_months,
        )
        if kind == "salaries":
            tax_res["allowances_cents"] = allow
            tax_res["default_basic_allowance_applied"] = default_allowance_ya is not None
            if default_allowance_ya is not None:
                tax_res["default_basic_allowance_year_of_assessment"] = default_allowance_ya
        return tax_res

    if name == "hk_visa_eval":
        scheme = _req_enum(arguments, "scheme", ("qmas", "ttps", "pr_7yr"))
        if scheme == "pr_7yr":
            eval_iso = _req_iso_date(arguments.get("evaluation_date"), "evaluation_date").isoformat()
            raw_res_periods = arguments.get("residence_periods")
            if not isinstance(raw_res_periods, list) or not (1 <= len(raw_res_periods) <= 64):
                raise ValueError("residence_periods must be a list of 1..64 period objects.")
            norm_res_periods: list[dict[str, Any]] = []
            for idx, item in enumerate(raw_res_periods):
                if not isinstance(item, dict):
                    raise ValueError(f"residence_periods[{idx}] must be an object.")
                norm_res_periods.append(
                    {
                        "start_date": _req_iso_date(item.get("start_date"), f"residence_periods[{idx}].start_date").isoformat(),
                        "end_date": _req_iso_date(item.get("end_date"), f"residence_periods[{idx}].end_date").isoformat(),
                        "stay_category": _req_enum(item, "stay_category", engine.PR7YR_ALL_STAY_CATEGORIES),
                    }
                )
            raw_abs = arguments.get("absence_periods")
            norm_abs: list[dict[str, Any]] = []
            if raw_abs is not None:
                if not isinstance(raw_abs, list) or len(raw_abs) > 128:
                    raise ValueError("absence_periods must be a list of at most 128 period objects.")
                for idx, ab in enumerate(raw_abs):
                    if not isinstance(ab, dict):
                        raise ValueError(f"absence_periods[{idx}] must be an object.")
                    norm_abs.append(
                        {
                            "departure_date": _req_iso_date(ab.get("departure_date"), f"absence_periods[{idx}].departure_date").isoformat(),
                            "return_date": _req_iso_date(ab.get("return_date"), f"absence_periods[{idx}].return_date").isoformat(),
                        }
                    )
            raw_exp = arguments.get("current_limit_of_stay_expiry")
            exp_iso = _req_iso_date(raw_exp, "current_limit_of_stay_expiry").isoformat() if raw_exp is not None else None
            paragraph_mode = _req_enum(
                arguments,
                "paragraph_mode",
                ("para_2b_chinese_citizen", "para_2d_non_chinese"),
                default="para_2d_non_chinese",
            )
            return engine.eval_pr_7yr(
                residence_periods=norm_res_periods,
                absence_periods=norm_abs,
                evaluation_date=eval_iso,
                current_limit_of_stay_expiry=exp_iso,
                paragraph_mode=paragraph_mode,
            )
        raw_flags = arguments.get("qmas_criteria_flags")
        if raw_flags is None:
            qmas_flags: list[bool] = []
        elif not isinstance(raw_flags, list) or len(raw_flags) > 12 or not all(isinstance(x, bool) for x in raw_flags):
            raise ValueError("qmas_criteria_flags must be a list of at most 12 booleans.")
        else:
            qmas_flags = list(raw_flags)
        raw_uni = arguments.get("university_name")
        raw_unit = arguments.get("awarding_unit_or_campus")
        is_branch_arm = _req_bool(arguments, "is_continuing_ed_or_branch_arm", default=False)
        raw_app_date = arguments.get("application_date")
        app_date = (
            _req_iso_date(raw_app_date, "application_date").isoformat()
            if raw_app_date is not None
            else engine.IMMD_DEFAULT_APPLICATION_DATE
        )
        uni_res: dict[str, Any] | None = None
        if raw_uni is not None or raw_unit is not None or is_branch_arm:
            uni_res = engine.resolve_immd_university(
                catalog=load_immd_universities(),
                university_name=raw_uni,
                awarding_unit_or_campus=raw_unit,
                is_continuing_ed_or_branch_arm=is_branch_arm,
                application_date=app_date,
            )
        res = engine.eval_visa(
            scheme=scheme,
            annual_income_cents=_req_int(arguments, "annual_income_cents", default=0),
            has_eligible_uni=_req_bool(arguments, "has_eligible_uni_bachelor", default=False),
            graduated_within_5y=_req_bool(arguments, "graduated_within_5_years", default=False),
            work_exp_years=_req_int(arguments, "work_experience_years", default=0, min_val=0, max_val=100),
            qmas_prereqs_met=_req_bool(arguments, "qmas_prerequisites_all_met", default=True),
            qmas_flags=qmas_flags,
            university_resolution=uni_res,
        )
        if uni_res is not None:
            res["fact_provenance"] = [fact_pin_for("facts/immd_eligible_universities.json")]
            _apply_schedule_coverage_guard(
                res,
                fact_file="facts/immd_eligible_universities.json",
                fact_doc=load_immd_universities(),
                governing_date=uni_res["application_date_used"],
                schedule_label="ImmD aggregate lists of eligible universities",
                note="The pinned lists took effect on 1 January 2027; they are normally updated once a year.",
            )
        return res

    if name == "hk_deadline_penalty_eval":
        regime = _req_enum(arguments, "regime", ("cap622_nar1", "cap117_stamping_30d", "cap622_agm"))
        if regime == "cap622_agm":
            cat_agm = _req_enum(arguments, "company_category", ("private", "guarantee", "public"), default="private")
            raw_arp = arguments.get("accounting_reference_end_date", arguments.get("anchor_date"))
            arp_iso = _req_iso_date(raw_arp, "accounting_reference_end_date").isoformat()
            raw_prop = arguments.get("proposed_agm_or_circulation_date", arguments.get("submission_date"))
            prop_iso = _req_iso_date(raw_prop, "proposed_agm_or_circulation_date").isoformat()
            raw_inc = arguments.get("incorporation_date")
            inc_iso = _req_iso_date(raw_inc, "incorporation_date").isoformat() if raw_inc is not None else None
            return engine.eval_cap622_agm(
                company_category=cat_agm,
                accounting_reference_end_date=arp_iso,
                proposed_agm_or_circulation_date=prop_iso,
                is_subsidiary_of_public_company=_req_bool(arguments, "is_subsidiary_of_public_company", default=False),
                is_first_accounting_period=_req_bool(arguments, "is_first_accounting_period", default=False),
                incorporation_date=inc_iso,
                is_single_member=_req_bool(arguments, "is_single_member", default=False),
                has_s613_dispensation_resolution=_req_bool(arguments, "has_s613_dispensation_resolution", default=False),
                is_dormant=_req_bool(arguments, "is_dormant", default=False),
            )
        anchor = _req_iso_date(arguments.get("anchor_date"), "anchor_date")
        sub = _req_iso_date(arguments.get("submission_date"), "submission_date")
        holidays = load_holidays()
        raw_weather = arguments.get("severe_weather_dates")
        if raw_weather is None:
            weather_set: set[str] = set()
        elif not isinstance(raw_weather, list) or len(raw_weather) > MAX_WEATHER_DATES:
            raise ValueError(f"severe_weather_dates must be a list of at most {MAX_WEATHER_DATES} dates.")
        else:
            weather_set = {_req_iso_date(x, "severe_weather_dates").isoformat() for x in raw_weather}

        if regime == "cap622_nar1":
            cat = _req_enum(arguments, "company_category", ("private", "guarantee", "public"), default="private")
            if sub < anchor:
                # The Companies Registry does not accept a return delivered before its made-up date.
                raise ValueError("Form NAR1 cannot be delivered before the return date (anchor_date).")
            raw_due = anchor + dt.timedelta(days=42)
            eff_due = raw_due
            rollover_notes: list[str] = []
            if eff_due.weekday() == 5 and eff_due.isoformat() not in holidays and eff_due.isoformat() not in weather_set:
                rollover_notes.append(
                    f"{eff_due.isoformat()} is a Saturday (non-holiday): per Companies Registry rule, "
                    "Form NAR1 42-day deadline does NOT extend on a Saturday."
                )
            steps = 0
            while (
                eff_due.weekday() == 6
                or eff_due.isoformat() in holidays
                or eff_due.isoformat() in weather_set
            ):
                if steps >= MAX_ROLLOVER_DAYS:
                    raise ValueError(f"Deadline rollover exceeded {MAX_ROLLOVER_DAYS} days.")
                reason = holidays.get(eff_due.isoformat()) or (
                    "Severe Weather Warning" if eff_due.isoformat() in weather_set else "Sunday"
                )
                rollover_notes.append(f"{eff_due.isoformat()} ({reason}) -> rolled forward")
                eff_due += dt.timedelta(days=1)
                steps += 1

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
                    # Issue #143: the 42-day due date, Saturday / holiday / weather rollover, unrolled
                    # 3/6/9-month band selection and fee are proved in HKRules/Rules/Cap622/Nar1Deadline.lean
                    # and parity-tested against `hk-rules nar1-deadline` (tests/test_lean_parity.py).
                    "verification_tier": "tier3_lean4_proved",
                    "lean_theorems": list(engine.NAR1_DEADLINE_LEAN_THEOREMS),
                }
            )
            _note_unchecked_weather(res, raw_weather, eff_due)
            _apply_holiday_coverage_guard(res, (raw_due.year, eff_due.year), load_holiday_coverage_years())
            return res

        res = engine.eval_stamping_30d(
            anchor.isoformat(),
            sub.isoformat(),
            holidays,
            weather_set,
            MAX_ROLLOVER_DAYS,
        )
        res["fact_provenance"] = [fact_pin_for("facts/hk_public_holidays.json")]
        raw_due = dt.date.fromisoformat(res["raw_30d_due_date"])
        eff_due = dt.date.fromisoformat(res["effective_due_date"])
        _note_unchecked_weather(res, raw_weather, eff_due)
        _apply_holiday_coverage_guard(res, (raw_due.year, eff_due.year), load_holiday_coverage_years())
        return res

    if name == "hk_deposit_protection_eval":
        eval_date = _req_iso_date(arguments.get("evaluation_date"), "evaluation_date").isoformat()
        is_member = _req_bool(arguments, "is_scheme_member_bank", default=True)
        raw_accounts = arguments.get("accounts")
        if not isinstance(raw_accounts, list) or not (1 <= len(raw_accounts) <= MAX_DPS_ACCOUNTS):
            raise ValueError(f"accounts must be a non-empty list of 1..{MAX_DPS_ACCOUNTS} items.")
        accounts: list[dict[str, Any]] = []
        for idx, acc in enumerate(raw_accounts):
            if not isinstance(acc, dict):
                raise ValueError(f"accounts[{idx}] must be an object.")
            bal = _req_int(acc, "balance_cents", min_val=0)
            a_kind = _req_enum(
                acc,
                "account_kind",
                ("savings", "current", "time_deposit", "structured_deposit", "bearer_or_offshore"),
                default="savings",
            )
            t_months = _req_int(acc, "term_months", default=0, min_val=0, max_val=1200)
            j_holders = _req_int(acc, "joint_holders", default=1, min_val=1, max_val=50)
            accounts.append(
                {
                    "balance_cents": bal,
                    "account_kind": a_kind,
                    "term_months": t_months,
                    "joint_holders": j_holders,
                }
            )
        res = engine.eval_deposit_protection(accounts, eval_date, is_scheme_member_bank=is_member)
        res["fact_provenance"] = [fact_pin_for("facts/cap581_dps_800k_20241001.json")]
        if eval_date >= "2024-10-01" and res["protected_payout_cents"] > 50_000_000:
            extra_hkd = engine.format_hkd(res["protected_payout_cents"] - 50_000_000)
            res["stale_weight_warning"] = (
                "1 Oct 2024 Deposit Protection Scheme (Amendment) Ordinance 2024 raised the per-depositor "
                f"per-bank limit from HK$500,000 to HK$800,000 (+{extra_hkd} protected over stale pre-Oct-2024 LLM weights)."
            )
        return res

    if name == "hk_rules_manifest":
        raw_pack = arguments.get("pack")
        filtered_pack: str | None = None
        if raw_pack is not None:
            filtered_pack = _req_enum(arguments, "pack", VALID_PACKS)
        raw_rule_id = arguments.get("rule_id")
        inspected_rule_id: str | None = None
        if raw_rule_id is not None:
            if not isinstance(raw_rule_id, str) or not (1 <= len(raw_rule_id) <= 80):
                raise ValueError("Field 'rule_id' must be a non-empty string (1..80 chars).")
            if raw_rule_id not in DOMAIN_TOOL_NAMES:
                raise ValueError(
                    f"Unknown domain rule_id {raw_rule_id!r}; expected one of {sorted(DOMAIN_TOOL_NAMES)}."
                )
            inspected_rule_id = raw_rule_id

        lock = load_lock()
        hols = load_holidays()
        pack_catalog = {
            p: sorted(n for n in DOMAIN_TOOL_NAMES if _TOOL_PACK_MAP.get(n) == p)
            for p in VALID_PACKS
        }
        visible_tools = (
            [t["name"] for t in _select_tools_for_view(profile="full", packs=frozenset({filtered_pack}))]
            if filtered_pack is not None
            else [t["name"] for t in TOOLS]
        )
        manifest_res: dict[str, Any] = {
            "ok": True,
            "server": {"name": "hk-rules-mcp", "version": __version__, "runtime": "pure-python-int-cents", "lean_oracle": "4.36.0"},
            "verification_tiers_supported": [
                "tier1_official_vectors",
                "tier2_boundary_swept",
                "tier3_lean4_proved",
            ],
            "active_statutory_cutoffs": {
                **_BUILTIN_STATUTORY_CUTOFFS,
                **_PLUGIN_CUTOFFS,
            },
            "gazetted_holidays_loaded": len(hols),
            "fact_lock": lock,
            "tools": visible_tools,
            "profiles": list(VALID_PROFILES),
            "compact_tools": list(COMPACT_TOOL_NAMES),
            "packs": pack_catalog,
        }
        if filtered_pack is not None:
            manifest_res["filtered_pack"] = filtered_pack
        if inspected_rule_id is not None:
            spec = _TOOL_BY_NAME[inspected_rule_id]
            manifest_res["rule_schema"] = {
                "tool_name": inspected_rule_id,
                "pack": _TOOL_PACK_MAP[inspected_rule_id],
                "description": spec["description"],
                "inputSchema": copy.deepcopy(spec["inputSchema"]),
                "annotations": dict(spec.get("annotations", _READ_ONLY_ANNOTATIONS)),
            }
        return manifest_res

    if name == "hk_rules_evaluate":
        target_id = arguments.get("rule_id")
        if not isinstance(target_id, str) or not (1 <= len(target_id) <= 80):
            raise ValueError("Field 'rule_id' must be a non-empty string (1..80 chars).")
        if target_id in META_TOOL_NAMES:
            raise ValueError(f"Recursive dispatch to meta-tool {target_id!r} is not permitted.")
        if target_id not in DOMAIN_TOOL_NAMES:
            raise ValueError(
                f"Unknown rule_id {target_id!r}; call hk_rules_manifest() to inspect available domain tools."
            )
        target_args = arguments.get("arguments")
        if not isinstance(target_args, dict):
            raise ValueError("Field 'arguments' must be a JSON object.")
        try:
            receipt = execute_tool(target_id, target_args)
        except ValueError as exc:
            req_fields = _TOOL_BY_NAME[target_id].get("inputSchema", {}).get("required", [])
            raise ValueError(
                f"{exc} (target rule_id={target_id!r}, required={req_fields}; "
                "call hk_rules_manifest(rule_id=...) for full schema)"
            ) from exc
        return {**receipt, "dispatched_tool": target_id}

    if name == "hk_rules_compare":
        raw_scenarios = arguments.get("scenarios")
        if not isinstance(raw_scenarios, list) or not (2 <= len(raw_scenarios) <= MAX_COMPARE_SCENARIOS):
            raise ValueError(f"scenarios must be a list of 2..{MAX_COMPARE_SCENARIOS} scenario objects.")
        seen_labels: set[str] = set()
        scenario_results: list[dict[str, Any]] = []
        tiers_seen: list[str] = []
        warnings_seen: list[str] = []
        for idx, item in enumerate(raw_scenarios):
            if not isinstance(item, dict):
                raise ValueError(f"scenarios[{idx}] must be a JSON object.")
            label = item.get("label")
            if not isinstance(label, str) or not (1 <= len(label.strip()) <= 80):
                raise ValueError(f"scenarios[{idx}].label must be a non-empty string (1..80 chars).")
            norm_label = label.strip()
            if norm_label in seen_labels:
                raise ValueError(f"Duplicate scenario label {norm_label!r}.")
            seen_labels.add(norm_label)

            target_id = item.get("rule_id")
            if not isinstance(target_id, str) or not (1 <= len(target_id) <= 80):
                raise ValueError(f"scenarios[{idx}].rule_id must be a non-empty string.")
            if target_id in META_TOOL_NAMES or target_id not in DOMAIN_TOOL_NAMES:
                raise ValueError(f"scenarios[{idx}].rule_id {target_id!r} is not a valid domain rule tool.")

            target_args = item.get("arguments")
            if not isinstance(target_args, dict):
                raise ValueError(f"scenarios[{idx}].arguments must be a JSON object.")

            receipt = execute_tool(target_id, target_args)
            tier = receipt.get("verification_tier")
            if isinstance(tier, str) and tier in _TIER_RANK:
                tiers_seen.append(tier)
            warn = receipt.get("stale_weight_warning")
            if isinstance(warn, str) and warn and warn not in warnings_seen:
                warnings_seen.append(warn)
            scenario_results.append(
                {
                    "label": norm_label,
                    "rule_id": target_id,
                    "receipt": receipt,
                }
            )

        candidate_cent_keys = sorted(
            {
                k
                for sr in scenario_results
                for k, v in sr["receipt"].items()
                if k.endswith("_cents") and isinstance(v, int) and not isinstance(v, bool)
            }
        )
        metric_series = [
            (
                ckey,
                [
                    (sr["label"], sr["receipt"][ckey])
                    for sr in scenario_results
                    if isinstance(sr["receipt"].get(ckey), int) and not isinstance(sr["receipt"].get(ckey), bool)
                ],
            )
            for ckey in candidate_cent_keys
        ]
        kernel_cmp = engine.eval_scenario_compare_summary(tiers_seen, metric_series)
        compare_res: dict[str, Any] = {
            "ok": True,
            "rule_id": kernel_cmp["rule_id"],
            "regime_applied": kernel_cmp["regime_applied"],
            "verification_tier": kernel_cmp["verification_tier"],
            "scenarios_compared": len(scenario_results),
            "scenarios": scenario_results,
            "comparison_summary": kernel_cmp["comparison_summary"],
            "lean_theorems": kernel_cmp["lean_theorems"],
        }
        if warnings_seen:
            compare_res["stale_weight_warning"] = " | ".join(warnings_seen)
            compare_res["stale_weight_warnings"] = warnings_seen
        _summarize_schedule_coverage(compare_res, [sr["receipt"] for sr in scenario_results])
        return compare_res

    if name == "hk_rules_audit_draft":
        raw_claims = arguments.get("claims")
        if not isinstance(raw_claims, list) or not (1 <= len(raw_claims) <= MAX_AUDIT_CLAIMS):
            raise ValueError(f"claims must be a list of 1..{MAX_AUDIT_CLAIMS} claim objects.")
        seen_claim_ids: set[str] = set()
        claims_specs: list[dict[str, Any]] = []
        envelopes: list[dict[str, Any]] = []
        warnings_seen: list[str] = []
        audited_receipts: list[dict[str, Any]] = []

        for idx, item in enumerate(raw_claims):
            if not isinstance(item, dict):
                raise ValueError(f"claims[{idx}] must be a JSON object.")
            claim_id = item.get("claim_id")
            if not isinstance(claim_id, str) or not (1 <= len(claim_id.strip()) <= 64):
                raise ValueError(f"claims[{idx}].claim_id must be a non-empty string (1..64 chars).")
            norm_claim_id = claim_id.strip()
            if norm_claim_id in seen_claim_ids:
                raise ValueError(f"Duplicate claim_id {norm_claim_id!r}.")
            seen_claim_ids.add(norm_claim_id)

            target_id = item.get("rule_id")
            if not isinstance(target_id, str) or not (1 <= len(target_id) <= 80):
                raise ValueError(f"claims[{idx}].rule_id must be a non-empty string.")
            if target_id in META_TOOL_NAMES or target_id not in DOMAIN_TOOL_NAMES:
                raise ValueError(f"claims[{idx}].rule_id {target_id!r} is not a valid domain rule tool.")

            target_args = item.get("arguments")
            if not isinstance(target_args, dict):
                raise ValueError(f"claims[{idx}].arguments must be a JSON object.")

            asserted_field = item.get("asserted_field")
            if not isinstance(asserted_field, str) or not (1 <= len(asserted_field) <= 80):
                raise ValueError(f"claims[{idx}].asserted_field must be a string (1..80 chars).")
            segments = asserted_field.split(".")
            if not (1 <= len(segments) <= MAX_AUDIT_FIELD_DEPTH) or not all(
                _AUDIT_FIELD_SEGMENT_RE.fullmatch(seg) for seg in segments
            ):
                raise ValueError(
                    f"claims[{idx}].asserted_field must have 1..{MAX_AUDIT_FIELD_DEPTH} alphanumeric/underscore segments."
                )

            if "claimed_value" not in item:
                raise ValueError(f"claims[{idx}].claimed_value is required.")
            claimed_val = item["claimed_value"]
            if isinstance(claimed_val, bool):
                claimed_kind = "bool"
            elif isinstance(claimed_val, int):
                if abs(claimed_val) > MAX_INT_BOUND:
                    raise ValueError(f"claims[{idx}].claimed_value integer out of bounds (-{MAX_INT_BOUND}..{MAX_INT_BOUND}).")
                claimed_kind = "int"
            elif isinstance(claimed_val, str):
                if len(claimed_val) > 256:
                    raise ValueError(f"claims[{idx}].claimed_value string exceeds 256 chars.")
                claimed_kind = "str"
            else:
                raise ValueError(
                    f"claims[{idx}].claimed_value must be an integer (no floats), boolean, or string."
                )

            raw_tol = item.get("tolerance_cents")
            if raw_tol is not None:
                if claimed_kind != "int":
                    raise ValueError(f"claims[{idx}].tolerance_cents is only valid for integer claims.")
                tol = _req_int(item, "tolerance_cents", default=0, min_val=0, max_val=1_000_000_000_000)
            else:
                tol = 0

            value_scale = _req_int(item, "value_scale", default=1, min_val=1, max_val=100)
            if value_scale not in (1, 100):
                raise ValueError(f"claims[{idx}].value_scale must be 1 or 100.")
            if value_scale == 100 and (claimed_kind != "int" or not segments[-1].endswith("_cents")):
                raise ValueError(
                    f"claims[{idx}].value_scale=100 is only valid for integer claims against '*_cents' fields."
                )

            receipt = execute_tool(target_id, target_args)
            audited_receipts.append(receipt)
            tier = receipt.get("verification_tier")
            warn = receipt.get("stale_weight_warning")
            if isinstance(warn, str) and warn and warn not in warnings_seen:
                warnings_seen.append(warn)

            cur: Any = receipt
            found = True
            for seg in segments:
                if isinstance(cur, dict) and seg in cur:
                    cur = cur[seg]
                else:
                    found = False
                    cur = None
                    break

            actual_out: Any = cur if found else None
            claims_specs.append(
                {
                    "claim_id": norm_claim_id,
                    "is_cent_field": segments[-1].endswith("_cents"),
                    "claimed_kind": claimed_kind,
                    "claimed_value": claimed_val,
                    "actual_found": found,
                    "actual_value": actual_out,
                    "tolerance_cents": tol,
                    "value_scale": value_scale,
                    "verification_tier": tier,
                }
            )
            envelopes.append(
                {
                    "rule_id": target_id,
                    "asserted_field": asserted_field,
                    "claimed_value": claimed_val,
                    "actual_value": actual_out,
                    "regime_applied": receipt.get("regime_applied"),
                }
            )

        audit_res = engine.eval_claim_audit_batch(claims_specs)
        for finding, env_meta in zip(audit_res["findings"], envelopes):
            finding.update(env_meta)
        if warnings_seen:
            audit_res["stale_weight_warning"] = " | ".join(warnings_seen)
            audit_res["stale_weight_warnings"] = warnings_seen
        _summarize_schedule_coverage(audit_res, audited_receipts)
        return audit_res

    plugin_handler = _PLUGIN_HANDLERS.get(name)
    if plugin_handler is not None:
        return plugin_handler(arguments)

    raise _UnknownToolError(f"Unknown tool: {name}")


def handle_jsonrpc_message(
    msg: Any,
    *,
    transport: str = "http_mcp",
    profile: str = "full",
    packs: frozenset[str] | None = None,
) -> dict[str, Any] | None:
    if not isinstance(msg, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request"},
        }

    method = msg.get("method")
    req_id = msg.get("id")

    # JSON-RPC notifications have no `id` and expect no response object
    if req_id is None:
        return None
    if (
        isinstance(req_id, bool)
        or not isinstance(req_id, (str, int))
        or (isinstance(req_id, str) and len(req_id) > 128)
        or (isinstance(req_id, int) and not (-(10**18) <= req_id <= 10**18))
    ):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: id must be a bounded string or integer"},
        }
    if not isinstance(method, str) or not (1 <= len(method) <= 128):
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32600, "message": "Invalid Request: method must be a non-empty string (<= 128 chars)"},
        }

    if method == "initialize":
        raw_params = msg.get("params")
        raw_ver = raw_params.get("protocolVersion") if isinstance(raw_params, dict) else None
        client_ver = raw_ver if isinstance(raw_ver, str) and 1 <= len(raw_ver) <= 32 else PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
                "instructions": SERVER_INSTRUCTIONS,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": _select_tools_for_view(profile=profile, packs=packs)},
        }

    if method == "tools/call":
        raw_params = msg.get("params")
        if not isinstance(raw_params, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: expected object"},
            }
        raw_t_name = raw_params.get("name")
        if not isinstance(raw_t_name, str) or not (1 <= len(raw_t_name) <= 128):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: name must be a non-empty string (<= 128 chars)"},
            }
        t_name = raw_t_name
        raw_args = raw_params.get("arguments")
        if raw_args is None:
            t_args: dict[str, Any] = {}
        elif not isinstance(raw_args, dict):
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: arguments must be an object"},
            }
        else:
            t_args = raw_args
        t0_ns = time.monotonic_ns()
        try:
            payload = execute_tool(t_name, t_args)
            elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
            TELEMETRY.record_call(
                transport=transport,
                requested_tool=t_name,
                result_payload=payload,
                ok=True,
                latency_ms=elapsed_ms,
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                    "structuredContent": payload,
                    "isError": False,
                },
            }
        except _UnknownToolError as exc:
            elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
            TELEMETRY.record_call(
                transport=transport,
                requested_tool=t_name,
                result_payload=None,
                ok=False,
                latency_ms=elapsed_ms,
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except ValueError as exc:
            elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
            TELEMETRY.record_call(
                transport=transport,
                requested_tool=t_name,
                result_payload=None,
                ok=False,
                latency_ms=elapsed_ms,
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Validation error: {exc}"}],
                    "isError": True,
                },
            }
        except Exception:  # noqa: BLE001
            elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
            TELEMETRY.record_call(
                transport=transport,
                requested_tool=t_name,
                result_payload=None,
                ok=False,
                latency_ms=elapsed_ms,
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": "Evaluation error: internal calculation error"}],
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
    version=__version__,
    description="Proof-Carrying Hong Kong Statutory Rules & Live DATA.GOV.HK Fact Bridge (Lean 4 + MCP)",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "Accept",
        "Authorization",
        "Mcp-Protocol-Version",
        "Mcp-Session-Id",
        "Last-Event-ID",
    ],
    expose_headers=["Mcp-Session-Id", "Mcp-Protocol-Version"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next: Any) -> Any:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = "default-src 'none'"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    return response


def _parse_valid_https_public_url() -> str | None:
    public_url = os.environ.get("HK_RULES_PUBLIC_URL", "").strip()
    if not _is_valid_public_https_url(public_url):
        return None
    return public_url


def _is_allowed_origin(origin: str) -> bool:
    if not isinstance(origin, str):
        return False
    cleaned = origin.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return False
    try:
        parsed = urlparse(cleaned)
        _ = parsed.port
    except ValueError:
        return False
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        return False
    if parsed.hostname.lower() in ("localhost", "127.0.0.1", "::1"):
        return True

    allowed_origins: set[str] = set()
    pub_url = _parse_valid_https_public_url()
    if pub_url is not None:
        pub_parsed = urlparse(pub_url)
        allowed_origins.add(f"{pub_parsed.scheme}://{pub_parsed.netloc}".lower())

    extra_raw = os.environ.get("HK_RULES_ALLOWED_ORIGINS", "")
    for entry in extra_raw.split(","):
        item = entry.strip()
        if not item:
            continue
        try:
            ep = urlparse(item)
            _ = ep.port
        except ValueError:
            continue
        if ep.scheme in ("http", "https") and ep.hostname and ep.username is None and ep.password is None:
            allowed_origins.add(f"{ep.scheme}://{ep.netloc}".lower())

    origin_norm = f"{parsed.scheme}://{parsed.netloc}".lower()
    return origin_norm in allowed_origins


def _extract_request_hostname(request: Request) -> str | None:
    raw_host = request.headers.get("host", "").strip()
    if not raw_host:
        host = request.url.hostname
        return host.lower() if host else None
    if any(ch.isspace() for ch in raw_host) or "," in raw_host or "@" in raw_host or "/" in raw_host:
        return None
    try:
        parsed = urlparse(f"http://{raw_host}")
        _ = parsed.port
    except ValueError:
        return None
    if (
        not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path != ""
        or parsed.query != ""
        or parsed.fragment != ""
    ):
        return None
    return parsed.hostname.lower()


def _is_allowed_host(request: Request) -> bool:
    hostname = _extract_request_hostname(request)
    if not hostname:
        return False
    raw_allowed = os.environ.get("HK_RULES_ALLOWED_HOSTS", "").strip()
    if raw_allowed:
        allowed_hosts: set[str] = set()
        for entry in raw_allowed.split(","):
            item = entry.strip().lower()
            if not item:
                continue
            if item.startswith("[") and item.endswith("]"):
                item = item[1:-1]
            allowed_hosts.add(item)
        return hostname in allowed_hosts
    if (
        os.environ.get("HK_RULES_TRUST_XFF", "0").strip() != "1"
        and _parse_valid_https_public_url() is None
    ):
        return hostname in ("localhost", "127.0.0.1", "::1", "testserver")
    return True


def _check_post_security(request: Request) -> JSONResponse | None:
    if not _is_allowed_host(request):
        return JSONResponse({"ok": False, "detail": "Host not allowed."}, status_code=403)
    origin = request.headers.get("origin")
    if origin is not None and not _is_allowed_origin(origin):
        return JSONResponse({"ok": False, "detail": "Origin not allowed."}, status_code=403)
    return None


def _check_json_content_type(request: Request) -> JSONResponse | None:
    raw_ct = request.headers.get("content-type", "")
    media_type = raw_ct.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        return JSONResponse(
            {"ok": False, "detail": "Content-Type must be application/json."},
            status_code=415,
        )
    return None


def _reject_json_constant(val: str) -> Any:
    raise ValueError(f"Non-standard JSON constant {val!r} is not allowed")


def _parse_bounded_json(raw_text: str, *, max_depth: int = MAX_JSON_DEPTH) -> Any:
    depth = 0
    in_string = False
    escaped = False
    for ch in raw_text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch in "{[":
                depth += 1
                if depth > max_depth:
                    raise ValueError("JSON nesting depth exceeds maximum allowed limit.")
            elif ch in "}]":
                if depth > 0:
                    depth -= 1
    try:
        return json.loads(raw_text, parse_constant=_reject_json_constant)
    except (json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise ValueError("Invalid JSON payload.") from exc


async def _read_bounded_json(request: Request) -> Any:
    cl_header = request.headers.get("content-length")
    if cl_header is not None:
        try:
            if int(cl_header) > MAX_REQUEST_BODY_BYTES:
                raise _PayloadTooLargeError()
        except ValueError:
            pass

    async def _read_stream_bytes() -> bytes:
        chunks: list[bytes] = []
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_REQUEST_BODY_BYTES:
                raise _PayloadTooLargeError()
            chunks.append(chunk)
        return b"".join(chunks)

    try:
        raw = await asyncio.wait_for(_read_stream_bytes(), timeout=10.0)
    except asyncio.TimeoutError as exc:
        raise _RequestTimeoutError() from exc
    return _parse_bounded_json(raw.decode("utf-8"))


def _rate_limit_rest_response() -> JSONResponse:
    TELEMETRY.record_rate_limited("http_rest")
    return JSONResponse(
        {"ok": False, "detail": "Rate limit exceeded. Retry after 60s."},
        status_code=429,
        headers={"Retry-After": "60"},
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, **SERVER_INFO}


def get_server_json_template() -> dict[str, Any]:
    global _SERVER_JSON_CACHE
    with _CACHE_LOCK:
        if _SERVER_JSON_CACHE is None:
            _SERVER_JSON_CACHE = json.loads(SERVER_JSON_PATH.read_text(encoding="utf-8"))
        return copy.deepcopy(_SERVER_JSON_CACHE)


def _is_valid_public_https_url(raw_url: str) -> bool:
    if not raw_url.startswith("https://"):
        return False
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in raw_url):
        return False
    if "?" in raw_url or "#" in raw_url:
        return False
    try:
        parsed = urlparse(raw_url)
        _ = parsed.port
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.username is None
        and parsed.password is None
        and parsed.query == ""
        and parsed.fragment == ""
    )


@app.get("/.well-known/mcp.json")
def well_known_mcp_manifest(request: Request) -> JSONResponse:
    if not RATE_LIMITER.allow(extract_client_ip(request)):
        return _rate_limit_rest_response()
    doc = get_server_json_template()
    public_url = os.environ.get("HK_RULES_PUBLIC_URL", "").strip()
    if _is_valid_public_https_url(public_url):
        doc["remotes"] = [{"type": "streamable-http", "url": f"{public_url.rstrip('/')}/mcp"}]
        return JSONResponse(doc)

    raw_proto = request.url.scheme.strip().lower()
    raw_host = request.headers.get("host", request.url.netloc).split(",")[0].strip()
    if raw_host and HOST_HEADER_RE.fullmatch(raw_host):
        host_only = raw_host.split(":")[0].lower()
        if host_only in ("localhost", "127.0.0.1") and raw_proto in ("http", "https"):
            doc["remotes"] = [{"type": "streamable-http", "url": f"{raw_proto}://{raw_host}/mcp"}]
            return JSONResponse(doc)
    doc.pop("remotes", None)
    return JSONResponse(doc)


@app.get("/v1/manifest")
def rest_manifest(
    request: Request,
    pack: str | None = None,
    rule_id: str | None = None,
) -> JSONResponse:
    if not RATE_LIMITER.allow(extract_client_ip(request)):
        return _rate_limit_rest_response()
    manifest_args: dict[str, Any] = {}
    if pack is not None:
        manifest_args["pack"] = pack
    if rule_id is not None:
        manifest_args["rule_id"] = rule_id
    try:
        return JSONResponse(execute_tool("hk_rules_manifest", manifest_args))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/v1/telemetry/summary")
def rest_telemetry_summary(request: Request) -> JSONResponse:
    if not RATE_LIMITER.allow(extract_client_ip(request)):
        return _rate_limit_rest_response()
    return JSONResponse(TELEMETRY.summary())


@app.post("/v1/eval/{tool_name}")
async def rest_eval(tool_name: str, request: Request) -> JSONResponse:
    sec_err = _check_post_security(request)
    if sec_err is not None:
        return sec_err
    if not RATE_LIMITER.allow(extract_client_ip(request)):
        return _rate_limit_rest_response()
    ct_err = _check_json_content_type(request)
    if ct_err is not None:
        return ct_err
    try:
        body = await _read_bounded_json(request)
    except _PayloadTooLargeError:
        return JSONResponse({"ok": False, "detail": "Request body too large."}, status_code=413)
    except _RequestTimeoutError:
        return JSONResponse({"ok": False, "detail": "Request body read timed out."}, status_code=408)
    except (ValueError, UnicodeDecodeError, RecursionError):
        return JSONResponse({"ok": False, "detail": "Invalid JSON body."}, status_code=400)
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="Request body must be a JSON object.")

    t0_ns = time.monotonic_ns()
    if tool_name not in KNOWN_TOOL_NAMES:
        elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
        TELEMETRY.record_call(
            transport="http_rest",
            requested_tool=tool_name,
            result_payload=None,
            ok=False,
            latency_ms=elapsed_ms,
        )
        raise HTTPException(status_code=404, detail=f"Unknown tool: {tool_name}")

    try:
        payload = execute_tool(tool_name, body)
        elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
        TELEMETRY.record_call(
            transport="http_rest",
            requested_tool=tool_name,
            result_payload=payload,
            ok=True,
            latency_ms=elapsed_ms,
        )
        return JSONResponse(payload)
    except (_UnknownToolError, ValueError, TypeError, OverflowError) as exc:
        elapsed_ms = int((time.monotonic_ns() - t0_ns) // 1_000_000)
        TELEMETRY.record_call(
            transport="http_rest",
            requested_tool=tool_name,
            result_payload=None,
            ok=False,
            latency_ms=elapsed_ms,
        )
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _rate_limit_mcp_response() -> JSONResponse:
    TELEMETRY.record_rate_limited("http_mcp")
    return JSONResponse(
        {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32029, "message": "Rate limit exceeded. Retry after 60 seconds."},
        },
        status_code=429,
        headers={"Retry-After": "60"},
    )


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> JSONResponse:
    sec_err = _check_post_security(request)
    if sec_err is not None:
        return sec_err
    client_ip = extract_client_ip(request)
    if not RATE_LIMITER.allow(client_ip, cost=1):
        return _rate_limit_mcp_response()
    ct_err = _check_json_content_type(request)
    if ct_err is not None:
        return ct_err

    q_profile = request.query_params.get("profile")
    q_packs = request.query_params.get("packs")
    try:
        eff_profile, parsed_q_packs = _parse_profile_and_packs(
            q_profile if q_profile is not None else _DEFAULT_PROFILE,
            q_packs,
        )
        eff_packs = parsed_q_packs if q_packs is not None else _DEFAULT_PACKS
    except ValueError as exc:
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32602, "message": str(exc)}},
            status_code=400,
        )

    try:
        payload = await _read_bounded_json(request)
    except _PayloadTooLargeError:
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Request body too large"}},
            status_code=413,
        )
    except _RequestTimeoutError:
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Request body read timed out"}},
            status_code=408,
        )
    except (ValueError, UnicodeDecodeError, RecursionError):
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
            status_code=400,
        )

    if isinstance(payload, list):
        if (
            len(payload) == 0
            or len(payload) > MAX_JSONRPC_BATCH
            or not all(isinstance(item, dict) for item in payload)
        ):
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {
                        "code": -32600,
                        "message": f"Invalid Request: batch must contain 1..{MAX_JSONRPC_BATCH} JSON-RPC objects",
                    },
                },
                status_code=400,
            )
        extra_cost = len(payload) - 1
        if extra_cost > 0 and not RATE_LIMITER.allow(client_ip, cost=extra_cost):
            return _rate_limit_mcp_response()
        responses = [
            r
            for m in payload
            if (r := handle_jsonrpc_message(m, transport="http_mcp", profile=eff_profile, packs=eff_packs)) is not None
        ]
        return JSONResponse(responses)

    if not isinstance(payload, dict):
        return JSONResponse(
            {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}},
            status_code=400,
        )

    resp = handle_jsonrpc_message(payload, transport="http_mcp", profile=eff_profile, packs=eff_packs)
    if resp is None:
        return JSONResponse({}, status_code=202)
    return JSONResponse(resp)


def _write_stdio_json(payload: Any) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def _iter_bounded_stdio_lines(
    stream: Any,
    *,
    max_bytes: int = MAX_REQUEST_BODY_BYTES,
):
    """Yield (raw_bytes_or_str, is_oversized) per line without buffering huge lines in memory."""
    buffer = getattr(stream, "buffer", None)
    if buffer is not None:
        while True:
            chunk = buffer.readline(max_bytes + 1)
            if not chunk:
                break
            if len(chunk) > max_bytes:
                if not chunk.endswith(b"\n"):
                    while True:
                        rest = buffer.readline(max_bytes)
                        if not rest or rest.endswith(b"\n"):
                            break
                yield (None, True)
                continue
            yield (chunk, False)
        return

    while True:
        chunk_str = stream.readline(max_bytes + 1)
        if not chunk_str:
            break
        if len(chunk_str) > max_bytes:
            if not chunk_str.endswith("\n"):
                while True:
                    rest_str = stream.readline(max_bytes)
                    if not rest_str or rest_str.endswith("\n"):
                        break
            yield (None, True)
            continue
        if len(chunk_str.encode("utf-8", errors="replace")) > max_bytes:
            yield (None, True)
            continue
        yield (chunk_str, False)


def run_stdio(
    *,
    profile: str = "full",
    packs: frozenset[str] | None = None,
) -> int:
    for raw_item, is_oversized in _iter_bounded_stdio_lines(sys.stdin, max_bytes=MAX_REQUEST_BODY_BYTES):
        if is_oversized:
            _write_stdio_json(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Request payload too large"}}
            )
            continue
        try:
            raw_line = raw_item.decode("utf-8") if isinstance(raw_item, (bytes, bytearray)) else raw_item
        except UnicodeDecodeError:
            _write_stdio_json(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            )
            continue
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = _parse_bounded_json(line)
        except (ValueError, RecursionError, UnicodeDecodeError):
            _write_stdio_json(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            )
            continue

        if isinstance(msg, list):
            if (
                len(msg) == 0
                or len(msg) > MAX_JSONRPC_BATCH
                or not all(isinstance(item, dict) for item in msg)
            ):
                _write_stdio_json(
                    {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {
                            "code": -32600,
                            "message": f"Invalid Request: batch must contain 1..{MAX_JSONRPC_BATCH} JSON-RPC objects",
                        },
                    }
                )
                continue
            responses = [
                r
                for m in msg
                if (r := handle_jsonrpc_message(m, transport="stdio", profile=profile, packs=packs)) is not None
            ]
            if responses:
                _write_stdio_json(responses)
            continue

        resp = handle_jsonrpc_message(msg, transport="stdio", profile=profile, packs=packs)
        if resp is not None:
            _write_stdio_json(resp)
    return 0


def main(argv: list[str] | None = None, *, default_stdio: bool = False) -> int:
    global _DEFAULT_PROFILE, _DEFAULT_PACKS
    parser = argparse.ArgumentParser(
        prog="hk-rules-mcp",
        description="Run hk-rules-mcp in MCP stdio or Streamable HTTP/REST mode.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"hk-rules-mcp {SERVER_INFO['version']}",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--stdio",
        action="store_true",
        help="Run MCP JSON-RPC over stdin/stdout (default for hk-rules-mcp CLI).",
    )
    mode_group.add_argument(
        "--http",
        action="store_true",
        help="Run FastAPI/Uvicorn Streamable HTTP & REST server.",
    )
    parser.add_argument("--host", default=None, help="HTTP bind address (default: 127.0.0.1).")
    parser.add_argument("--port", type=int, default=None, help="HTTP bind port (default: $PORT or 8080).")
    parser.add_argument(
        "--profile",
        choices=list(VALID_PROFILES),
        default="full",
        help="Tool exposure profile ('full' or 'compact'; default: full).",
    )
    parser.add_argument(
        "--packs",
        default=None,
        help="Optional comma-separated authority packs filter (e.g. 'statutes,funds').",
    )
    args = parser.parse_args(argv)

    try:
        cli_profile, cli_packs = _parse_profile_and_packs(args.profile, args.packs)
    except ValueError as exc:
        parser.error(str(exc))

    use_http = bool(args.http or args.host is not None or args.port is not None)
    if args.stdio or (default_stdio and not use_http):
        return run_stdio(profile=cli_profile, packs=cli_packs)

    _DEFAULT_PROFILE = cli_profile
    _DEFAULT_PACKS = cli_packs

    import uvicorn

    if not _is_valid_public_https_url(os.environ.get("HK_RULES_PUBLIC_URL", "").strip()):
        print(
            "[hk-rules-mcp] WARNING: HK_RULES_PUBLIC_URL is unset or invalid; "
            "/.well-known/mcp.json will omit remotes for non-loopback hosts. "
            "Set HK_RULES_PUBLIC_URL=https://<your-host> for self-hosted discovery.",
            file=sys.stderr,
        )

    port = args.port if args.port is not None else int(os.environ.get("PORT") or "8080")
    uvicorn.run(
        app,
        host=args.host or "127.0.0.1",
        port=port,
        server_header=False,
        access_log=(os.environ.get("HK_RULES_ACCESS_LOG", "0").strip() == "1"),
        proxy_headers=False,
        limit_concurrency=80,
        timeout_keep_alive=5,
    )
    return 0


def cli_main(argv: list[str] | None = None) -> int:
    """Console script entrypoint (`uvx hk-rules-mcp`), defaulting to MCP stdio transport."""
    return main(argv, default_stdio=True)


if __name__ == "__main__":
    raise SystemExit(main())
