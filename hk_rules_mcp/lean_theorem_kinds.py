"""Loader for per-module Lean 4 theorem-kind fragments under `hk_rules_mcp/lean_kinds/*.json`."""

from __future__ import annotations

import json
from pathlib import Path

GENERAL_PROPERTY = "general_property"
KERNEL_CHECKED_EXAMPLE = "kernel_checked_example"
_VALID_KINDS: frozenset[str] = frozenset({GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE})
DEFAULT_KINDS_DIR = Path(__file__).resolve().parent / "lean_kinds"


def load_lean_theorem_kinds(kinds_dir: Path | None = None) -> dict[str, str]:
    """Load and merge all theorem-kind fragments, rejecting duplicates and invalid kinds."""
    target = DEFAULT_KINDS_DIR if kinds_dir is None else kinds_dir
    if not target.is_dir():
        raise FileNotFoundError(f"Lean theorem-kind fragments directory not found: {target}")
    frags = sorted(target.glob("*.json"))
    if not frags:
        raise ValueError(f"No Lean theorem-kind fragment (*.json) files found in {target}")
    merged: dict[str, str] = {}
    seen_in: dict[str, str] = {}
    for frag in frags:
        data = json.loads(frag.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{frag.name}: expected JSON object mapping theorem name to kind")
        for name, kind in data.items():
            if not isinstance(name, str) or not name:
                raise ValueError(f"{frag.name}: theorem name must be a non-empty string, got {name!r}")
            if kind not in _VALID_KINDS:
                raise ValueError(
                    f"{frag.name}: invalid theorem kind {kind!r} for {name!r} "
                    f"(expected one of {sorted(_VALID_KINDS)})"
                )
            if name in merged:
                raise ValueError(
                    f"Duplicate theorem kind entry for {name!r} across {seen_in[name]} and {frag.name}"
                )
            merged[name] = kind
            seen_in[name] = frag.name
    if not merged:
        raise ValueError(f"Lean theorem-kind fragments in {target} contain no theorem entries")
    return dict(sorted(merged.items()))


# general_property: proved for all inputs (has binders or a universal statement).
# kernel_checked_example: a closed statement about fixed inputs, checked by the kernel (e.g. `decide`).
LEAN_THEOREM_KINDS: dict[str, str] = load_lean_theorem_kinds()
