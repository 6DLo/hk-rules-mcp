#!/usr/bin/env python3
"""Sync Hong Kong gazetted public holidays from the official 1823 (DATA.GOV.HK) iCal JSON feed.

Preserves historical years via union merge by ISO date (never deletes past years when
1823's rolling 3-year window advances), recomputes coverage_years and holiday_count,
and updates the SHA-256 + byte-length pin in facts/lock.json.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
HOLIDAYS_REL = "facts/hk_public_holidays.json"
HOLIDAYS_PATH = REPO_ROOT / HOLIDAYS_REL
LOCK_PATH = REPO_ROOT / "facts" / "lock.json"
UPSTREAM_URL = "https://www.1823.gov.hk/common/ical/en.json"
MAX_UPSTREAM_BYTES = 1_048_576
MAX_HOLIDAY_EVENTS = 200
MAX_SUMMARY_LEN = 120
ALLOWED_UPSTREAM_HOST = "www.1823.gov.hk"


def _validate_upstream_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != ALLOWED_UPSTREAM_HOST
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError(f"Disallowed 1823 upstream URL: {url!r}")


class _Strict1823RedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_upstream_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def parse_1823_feed(raw_bytes: bytes) -> list[dict[str, str]]:
    """Parse 1823 iCal JSON bytes (with optional UTF-8 BOM) into sorted unique holiday rows."""
    try:
        text = raw_bytes.decode("utf-8-sig")
        doc = json.loads(text)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Malformed 1823 JSON feed: {exc}") from exc

    if not isinstance(doc, dict):
        raise ValueError("1823 feed root must be a JSON object.")
    vcal = doc.get("vcalendar")
    if not isinstance(vcal, list) or not vcal or not isinstance(vcal[0], dict):
        raise ValueError("1823 feed missing vcalendar[0] object.")
    events = vcal[0].get("vevent")
    if not isinstance(events, list):
        raise ValueError("1823 feed missing vcalendar[0].vevent list.")

    by_date: dict[str, str] = {}
    for idx, event in enumerate(events):
        if not isinstance(event, dict):
            raise ValueError(f"vevent[{idx}] must be a JSON object.")
        dtstart = event.get("dtstart")
        if not isinstance(dtstart, list) or not dtstart or not isinstance(dtstart[0], str):
            raise ValueError(f"vevent[{idx}] missing dtstart[0] YYYYMMDD string.")
        raw_ymd = dtstart[0].strip()
        if len(raw_ymd) != 8 or not raw_ymd.isdigit():
            raise ValueError(f"vevent[{idx}] invalid dtstart[0] format: {raw_ymd!r}")
        iso_date = f"{raw_ymd[:4]}-{raw_ymd[4:6]}-{raw_ymd[6:8]}"
        parsed_date = dt.date.fromisoformat(iso_date)
        if not (2020 <= parsed_date.year <= 2100):
            raise ValueError(f"vevent[{idx}] date year out of bounds (2020..2100): {iso_date}.")

        raw_summary = event.get("summary")
        if not isinstance(raw_summary, str) or not raw_summary.strip():
            raise ValueError(f"vevent[{idx}] missing non-empty summary for {iso_date}.")
        summary = raw_summary.strip()
        if len(summary) > MAX_SUMMARY_LEN:
            raise ValueError(f"vevent[{idx}] summary exceeds {MAX_SUMMARY_LEN} chars for {iso_date}.")
        if any(ord(c) < 32 or ord(c) == 127 for c in summary):
            raise ValueError(f"vevent[{idx}] summary contains control characters for {iso_date}.")
        if any(delim in summary for delim in ("/*", "*/", "<", ">")):
            raise ValueError(f"vevent[{idx}] summary contains disallowed delimiters for {iso_date}.")
        by_date[iso_date] = summary
        if len(by_date) > MAX_HOLIDAY_EVENTS:
            raise ValueError(f"1823 feed rejected: unique holiday dates exceed {MAX_HOLIDAY_EVENTS}.")

    if len(by_date) < 12:
        raise ValueError(f"1823 feed rejected: expected >= 12 unique holiday dates, got {len(by_date)}.")

    return [{"date": d, "summary": s} for d, s in sorted(by_date.items())]


def merge_holidays(
    existing_doc: dict[str, Any],
    upstream_holidays: list[dict[str, str]],
    upstream_raw_sha256: str,
    retrieved_date: str,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Union-merge upstream holidays into existing_doc without deleting historical years."""
    existing_rows = list(existing_doc.get("holidays", []))
    existing_by_date: dict[str, str] = {row["date"]: row["summary"] for row in existing_rows}

    merged_by_date = dict(existing_by_date)
    for row in upstream_holidays:
        merged_by_date[row["date"]] = row["summary"]

    merged_holidays = [{"date": d, "summary": s} for d, s in sorted(merged_by_date.items())]
    if merged_holidays == existing_rows:
        return copy.deepcopy(existing_doc), []

    added_or_updated = [
        row for row in merged_holidays if existing_by_date.get(row["date"]) != row["summary"]
    ]
    merged_doc = copy.deepcopy(existing_doc)
    merged_doc["coverage_years"] = sorted({int(row["date"][:4]) for row in merged_holidays})
    merged_doc["holiday_count"] = len(merged_holidays)
    merged_doc["upstream_raw_sha256"] = upstream_raw_sha256
    merged_doc["retrieved_date"] = retrieved_date
    merged_doc["holidays"] = merged_holidays
    return merged_doc, added_or_updated


def update_lock_pin(lock_path: Path, rel_file: str, new_bytes: bytes, retrieved_date: str) -> None:
    """Update sha256, bytes, and retrieved_date for rel_file in facts/lock.json."""
    lock_doc = json.loads(lock_path.read_text(encoding="utf-8"))
    pins = lock_doc.get("pins")
    if not isinstance(pins, list):
        raise ValueError(f"Malformed lock file {lock_path}: missing 'pins' list.")

    new_sha = hashlib.sha256(new_bytes).hexdigest()
    new_len = len(new_bytes)
    for pin in pins:
        if isinstance(pin, dict) and pin.get("file") == rel_file:
            pin["sha256"] = new_sha
            pin["bytes"] = new_len
            pin["retrieved_date"] = retrieved_date
            break
    else:
        raise KeyError(f"Pin entry {rel_file!r} not found in {lock_path}")

    serialized = json.dumps(lock_doc, indent=2, ensure_ascii=False) + "\n"
    with lock_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(serialized)


def _fetch_upstream_bytes(url: str = UPSTREAM_URL, timeout: int = 20) -> bytes:
    _validate_upstream_url(url)
    opener = urllib.request.build_opener(_Strict1823RedirectHandler())
    req = urllib.request.Request(url, headers={"User-Agent": "hk-rules-mcp/sync-1823-holidays"})
    with opener.open(req, timeout=timeout) as resp:
        status = getattr(resp, "status", None)
        if status is not None and status != 200:
            raise ValueError(f"Unexpected HTTP status from 1823 upstream: {status}")
        data = resp.read(MAX_UPSTREAM_BYTES + 1)
    if len(data) > MAX_UPSTREAM_BYTES:
        raise ValueError(f"1823 upstream payload exceeded {MAX_UPSTREAM_BYTES} bytes.")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Sync facts/hk_public_holidays.json and facts/lock.json from 1823 iCal JSON.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Dry-run check; parse and merge without modifying files on disk.",
    )
    parser.add_argument(
        "--input-file",
        type=Path,
        default=None,
        help="Read feed JSON bytes from a local file instead of fetching UPSTREAM_URL.",
    )
    args = parser.parse_args(argv)

    if args.input_file is not None:
        raw_bytes = args.input_file.read_bytes()
    else:
        raw_bytes = _fetch_upstream_bytes()

    upstream_raw_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    retrieved_date = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date().isoformat()
    upstream_holidays = parse_1823_feed(raw_bytes)

    existing_doc = json.loads(HOLIDAYS_PATH.read_text(encoding="utf-8"))
    merged_doc, changed_rows = merge_holidays(
        existing_doc=existing_doc,
        upstream_holidays=upstream_holidays,
        upstream_raw_sha256=upstream_raw_sha256,
        retrieved_date=retrieved_date,
    )

    if not changed_rows:
        print(
            f"UP-TO-DATE: {HOLIDAYS_REL} already up to date "
            f"(coverage_years={existing_doc.get('coverage_years')}, "
            f"holiday_count={len(existing_doc.get('holidays', []))})."
        )
        return 0

    if args.check:
        print(
            f"CHANGES DETECTED (dry-run): {len(changed_rows)} holiday row(s) added/updated; "
            f"new coverage_years={merged_doc['coverage_years']} "
            f"(holiday_count={merged_doc['holiday_count']})."
        )
        return 0

    serialized = json.dumps(merged_doc, indent=2, ensure_ascii=False) + "\n"
    new_bytes = serialized.encode("utf-8")
    with HOLIDAYS_PATH.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(serialized)
    update_lock_pin(LOCK_PATH, HOLIDAYS_REL, new_bytes, retrieved_date)

    print(
        f"UPDATED: {HOLIDAYS_REL} ({len(changed_rows)} row(s) added/updated, "
        f"coverage_years={merged_doc['coverage_years']}, "
        f"holiday_count={merged_doc['holiday_count']}, "
        f"sha256={hashlib.sha256(new_bytes).hexdigest()})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
