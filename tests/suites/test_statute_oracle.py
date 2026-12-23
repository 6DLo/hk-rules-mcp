"""Issue #110: statute-oracle vectors whose expected values come from IRD, GovHK, Labour Department and
Legal Aid Department publications rather than from either implementation (`vectors/statute_oracle/*.json`).

- `expect` values must match `execute_tool` exactly.
- `expect_nearest_dollar` holds figures printed in whole dollars (value in HKD); the receipt's cents must
  round to them.
- `known_gaps` are published figures the tool does not reproduce yet. They run as strict expected
  failures: once the tool is fixed the test turns red until the entry moves into `expect`.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from hk_rules_mcp.mcp_server import TOOLS, execute_tool  # noqa: E402

ORACLE_DIR = REPO_ROOT / "vectors" / "statute_oracle"
OFFICIAL_URL_PREFIXES = (
    "https://www.ird.gov.hk/",
    "https://www.gov.hk/",
    "https://www.labour.gov.hk/",
    "https://www.op.labour.gov.hk/",
    "https://www.lad.gov.hk/",
)
# Same clean-room markers as tests/test_mcp_e2e.py applies to facts/ and vectors/suites/.
FORBIDDEN_MARKERS = ("all rights reserved", "reproduced with permission", "ifrs foundation", "illustrative example")


def _load_examples() -> list[dict[str, Any]]:
    examples: list[dict[str, Any]] = []
    for path in sorted(ORACLE_DIR.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        for ex in doc["examples"]:
            examples.append({**ex, "_file": path.name})
    return examples


EXAMPLES = _load_examples()
_RECEIPTS: dict[str, dict[str, Any]] = {}


def _receipt(example: dict[str, Any]) -> dict[str, Any]:
    if example["id"] not in _RECEIPTS:
        _RECEIPTS[example["id"]] = execute_tool(example["tool"], example["input"])
    return _RECEIPTS[example["id"]]


def _validate_oracle_example(ex: dict[str, Any], tool_names: set[str], seen: set[str]) -> None:
    assert ex["id"] not in seen, f"duplicate oracle id {ex['id']!r}"
    seen.add(ex["id"])
    assert ex["tool"] in tool_names, ex["id"]
    assert ex["source_url"].startswith(OFFICIAL_URL_PREFIXES), ex["id"]
    assert ex["authority"] and ex["source_locator"], ex["id"]
    dt.date.fromisoformat(ex["retrieved_date"])
    assert ex["expect"], f"{ex['id']} has no matching published value"
    nearest = ex.get("expect_nearest_dollar", {})
    for key, dollars in nearest.items():
        assert key not in ex["expect"], f"{ex['id']}: {key} is expected twice"
        assert key.endswith("_cents") and type(dollars) is int, f"{ex['id']}: {key}"
    for key, gap in ex.get("known_gaps", {}).items():
        assert key not in ex["expect"], f"{ex['id']}: {key} is both expected and a known gap"
        assert key not in nearest, f"{ex['id']}: {key} is both nearest-dollar expected and a known gap"
        assert "published" in gap and gap.get("reason"), f"{ex['id']}: known gap {key} needs published + reason"


def test_oracle_examples_are_well_formed_and_sourced() -> None:
    assert len(EXAMPLES) >= 8
    tool_names = {t["name"] for t in TOOLS}
    seen: set[str] = set()
    for ex in EXAMPLES:
        _validate_oracle_example(ex, tool_names, seen)
    authorities = {ex["authority"] for ex in EXAMPLES}
    assert any("IRD" in a for a in authorities) and "Labour Department" in authorities


def test_oracle_validation_rejects_nearest_dollar_and_known_gap_overlap() -> None:
    synthetic: dict[str, Any] = {
        "id": "synthetic_overlap",
        "tool": EXAMPLES[0]["tool"],
        "source_url": OFFICIAL_URL_PREFIXES[0],
        "authority": "IRD",
        "source_locator": "synthetic",
        "retrieved_date": "2026-01-01",
        "expect": {"other_cents": 100},
        "expect_nearest_dollar": {"shared_cents": 1},
        "known_gaps": {"shared_cents": {"published": 100, "reason": "overlap check"}},
    }
    with pytest.raises(AssertionError, match="nearest-dollar"):
        _validate_oracle_example(synthetic, {synthetic["tool"]}, set())


def test_oracle_files_are_clean_room() -> None:
    for path in sorted(ORACLE_DIR.glob("*.json")):
        low = path.read_text(encoding="utf-8").lower()
        for marker in FORBIDDEN_MARKERS:
            assert marker not in low, f"Forbidden copyright marker {marker!r} found in {path}"


@pytest.mark.parametrize("example", EXAMPLES, ids=[ex["id"] for ex in EXAMPLES])
def test_published_figures_match_execute_tool(example: dict[str, Any]) -> None:
    receipt = _receipt(example)
    assert receipt["ok"] is True
    for key, published in example["expect"].items():
        assert receipt.get(key) == published, (
            f"{example['id']} ({example['source_locator']}): {key} published={published!r} tool={receipt.get(key)!r}"
        )
    for key, dollars in example.get("expect_nearest_dollar", {}).items():
        assert (receipt[key] + 50) // 100 == dollars, (
            f"{example['id']} ({example['source_locator']}): {key} published=${dollars} tool={receipt[key]!r} cents"
        )


_GAP_PARAMS = [
    pytest.param(
        ex,
        key,
        gap["published"],
        id=f"{ex['id']}::{key}",
        marks=pytest.mark.xfail(strict=True, reason=gap["reason"]),
    )
    for ex in EXAMPLES
    for key, gap in ex.get("known_gaps", {}).items()
]


@pytest.mark.parametrize(("example", "key", "published"), _GAP_PARAMS)
def test_known_gaps_against_published_figures(example: dict[str, Any], key: str, published: Any) -> None:
    assert _receipt(example).get(key) == published
