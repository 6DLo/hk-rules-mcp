#!/usr/bin/env python3
"""Lean source, auto-generated ChecksGen/HKRulesRegistry, theorem-kind fragments and axioms gate.

Static checks (no Lean toolchain needed, run by `scripts/check.sh --fast`):
  --source              Ban `sorry`, `admit`, `native_decide`, `stop`, `set_option debug.*` and
                        `axiom` declarations in `HKRules/**/*.lean` and `HKRules.lean`
                        (comments and string literals are ignored).
  --checks              Verify `>= 30` discovered public theorems, zero duplicate theorem FQNames,
                        zero duplicate CLI subcommand names across `coreCommands` and plugin
                        `cliCommands`, and that every `"HKRules.*"` theorem referenced in
                        `HKRules/**/*.lean`, `hk_rules_mcp/engine.py`, and `hk_rules_mcp/rules/*.py` exists.
  --kinds               Require `hk_rules_mcp/lean_kinds/*.json` to match the per-module theorem
                        classification derived from the Lean source (regenerate with `--write-kinds`).

Generators:
  --emit-checks [PATH]    Emit `#print axioms` audit module (default: `.lake/build/ChecksGen.lean`).
  --emit-registry [PATH]  Emit CLI plugin registry module (default: `.lake/build/gen/HKRulesRegistry.lean`).
  --emit-generated        Emit both generated Lean modules.

Kernel check (needs the compiled library, run by full `scripts/check.sh`):
  --axioms-log FILE|-   Parse the output of `lake env lean .lake/build/ChecksGen.lean` and require
                        every discovered public theorem to depend only on `propext`,
                        `Classical.choice`, and `Quot.sound`.
"""

from __future__ import annotations

import argparse
from functools import lru_cache
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HKRULES_DIR = REPO_ROOT / "HKRules"
RULES_DIR = HKRULES_DIR / "Rules"
MAIN_PATH = HKRULES_DIR / "Main.lean"
KINDS_DIR = REPO_ROOT / "hk_rules_mcp" / "lean_kinds"
CHECKS_GEN_PATH = REPO_ROOT / ".lake" / "build" / "ChecksGen.lean"
REGISTRY_GEN_PATH = REPO_ROOT / ".lake" / "build" / "gen" / "HKRulesRegistry.lean"

ALLOWED_AXIOMS: frozenset[str] = frozenset({"propext", "Classical.choice", "Quot.sound"})
GENERAL_PROPERTY = "general_property"
KERNEL_CHECKED_EXAMPLE = "kernel_checked_example"
VALID_KINDS: frozenset[str] = frozenset({GENERAL_PROPERTY, KERNEL_CHECKED_EXAMPLE})

BANNED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("sorry", re.compile(r"\bsorry\b")),
    ("admit", re.compile(r"\badmit\b")),
    ("native_decide", re.compile(r"\bnative_decide\b")),
    ("stop", re.compile(r"\bstop\b")),
    ("set_option debug.*", re.compile(r"\bset_option\s+debug\.")),
    ("axiom declaration", re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*axiom\s", re.M)),
    ("#eval", re.compile(r"(?<![A-Za-z0-9_])#eval\b")),
    ("run_cmd", re.compile(r"\brun_cmd\b")),
    ("run_tac/run_meta", re.compile(r"\b(?:run_tac|run_meta)\b")),
    ("elab", re.compile(r"\b(?:elab|elab_rules|term_elab|command_elab)\b")),
    ("macro", re.compile(r"\b(?:macro|macro_rules)\b")),
    ("syntax", re.compile(r"\b(?:syntax|declare_syntax_cat)\b")),
    ("initialize", re.compile(r"\b(?:initialize|builtin_initialize)\b")),
    ("init attribute", re.compile(r"(?:@\[|attribute\s*\[)[^\]]*\b(?:init|builtin_init)\b")),
    ("extern/implemented_by", re.compile(r"\b(?:extern|implemented_by)\b")),
    ("IO.Process/FS/getEnv", re.compile(r"\bIO\s*\.\s*(?:Process|FS|getEnv)\b")),
    ("open IO", re.compile(r"\bopen\s+[^\n;]*\bIO\b")),
    ("System.FilePath", re.compile(r"\bSystem\s*\.\s*FilePath\b")),
    ("Lean.Elab", re.compile(r"\bLean\s*\.\s*Elab\b")),
)

_THEOREM_RE = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(private\s+|protected\s+)?theorem\s+([^\s:({\[]+)", re.M)
_CLI_COMMANDS_DEF_RE = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(private\s+|protected\s+)?def\s+cliCommands\b", re.M)


def _lean_char_literal_width(text: str, i: int) -> int:
    """Return length of a Lean char literal starting at `i`, or 0 if not a char literal."""
    n = len(text)
    if i >= n or text[i] != "'":
        return 0
    # Ignore trailing primes on identifiers such as `f' 'x'`.
    if i > 0 and (text[i - 1].isalnum() or text[i - 1] in ("_", "'")):
        return 0
    if i + 2 < n and text[i + 1] not in ("\\", "'", "\n") and text[i + 2] == "'":
        return 3
    if i + 3 < n and text[i + 1] == "\\" and text[i + 2] != "\n" and text[i + 3] == "'":
        return 4
    return 0


@lru_cache(maxsize=512)
def _strip_comments_impl(text: str, strip_strings: bool) -> str:
    """Blank out Lean comments (`--`, nested `/- -/`) and optionally string/char literals."""
    out: list[str] = []
    i, n, depth = 0, len(text), 0
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if depth > 0:
            if ch == "/" and nxt == "-":
                depth += 1
                out.append("  ")
                i += 2
            elif ch == "-" and nxt == "/":
                depth -= 1
                out.append("  ")
                i += 2
            else:
                out.append("\n" if ch == "\n" else " ")
                i += 1
            continue
        if ch == "/" and nxt == "-":
            depth = 1
            out.append("  ")
            i += 2
        elif ch == "-" and nxt == "-":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == '"':
            if strip_strings:
                out.append(" ")
                i += 1
                while i < n and text[i] != '"':
                    if text[i] == "\\" and i + 1 < n:
                        out.append("  ")
                        i += 2
                        continue
                    out.append("\n" if text[i] == "\n" else " ")
                    i += 1
                out.append(" ")
                i += 1
            else:
                out.append(ch)
                i += 1
                while i < n and text[i] != '"':
                    if text[i] == "\\" and i + 1 < n:
                        out.append(text[i : i + 2])
                        i += 2
                        continue
                    out.append(text[i])
                    i += 1
                if i < n:
                    out.append(text[i])
                    i += 1
        elif (char_w := _lean_char_literal_width(text, i)) > 0:
            out.append(" " * char_w if strip_strings else text[i : i + char_w])
            i += char_w
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def strip_comments_and_strings(text: str) -> str:
    """Blank out Lean comments (`--`, nested `/- -/`) and string/char literals, keeping line structure."""
    return _strip_comments_impl(text, strip_strings=True)


def strip_comments_preserve_strings(text: str) -> str:
    """Blank out Lean comments (`--`, nested `/- -/`) while keeping string literals intact."""
    return _strip_comments_impl(text, strip_strings=False)


def lean_sources(root: Path = REPO_ROOT) -> list[Path]:
    hkrules_dir = root / "HKRules"
    files = sorted(hkrules_dir.rglob("*.lean")) if hkrules_dir.is_dir() else []
    root_lib = root / "HKRules.lean"
    if root_lib.is_file():
        files.insert(0, root_lib)
    return files


def module_name_for_path(path: Path, root: Path = REPO_ROOT) -> str:
    try:
        rel = path.resolve().relative_to(root.resolve())
        return ".".join(rel.with_suffix("").parts)
    except ValueError:
        return path.with_suffix("").name


def _camel_to_snake(segment: str) -> str:
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", segment)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return s.lower()


def module_to_fragment_name(mod_name: str) -> str:
    """Convert a Lean module name to a deterministic snake_case JSON fragment filename."""
    cleaned = mod_name.removeprefix("HKRules.")
    cleaned = cleaned.removeprefix("Rules.")
    parts = [_camel_to_snake(seg) for seg in cleaned.split(".") if seg]
    if not parts:
        raise ValueError(f"Cannot derive fragment filename from module name: {mod_name!r}")
    return "_".join(parts) + ".json"


def _display(path: Path, root: Path = REPO_ROOT) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def scan_banned(paths: list[Path]) -> list[str]:
    problems: list[str] = []
    for path in paths:
        code = strip_comments_and_strings(path.read_text(encoding="utf-8"))
        for label, pattern in BANNED_PATTERNS:
            for m in pattern.finditer(code):
                line_no = code.count("\n", 0, m.start()) + 1
                problems.append(f"{_display(path)}:{line_no}: banned `{label}`")
    return problems


def _statement_after_name(code: str, start: int) -> str:
    depth = 0
    i, n = start, len(code)
    while i < n:
        ch = code[i]
        if ch in "({[⦃":
            depth += 1
        elif ch in ")}]⦄":
            if depth > 0:
                depth -= 1
        elif depth == 0 and code[i : i + 2] == ":=":
            return code[start:i]
        i += 1
    return code[start:]


def _extract_theorems_in_file(path: Path) -> dict[str, str]:
    """Return sorted `{FQName: kind}` for all public theorems in one Lean file."""
    result: dict[str, str] = {}
    code = strip_comments_and_strings(path.read_text(encoding="utf-8"))
    stack: list[tuple[str, str]] = []
    offset = 0
    for line in code.split("\n"):
        line_start = offset
        offset += len(line) + 1
        m_ns = re.match(r"\s*namespace\s+(\S+)", line)
        if m_ns:
            for seg in m_ns.group(1).split("."):
                if seg:
                    stack.append(("namespace", seg))
            continue
        m_sec = re.match(r"\s*(?:noncomputable\s+)?section(?:\s+(\S+))?\b", line)
        if m_sec:
            sec_name = m_sec.group(1) or ""
            if sec_name:
                for seg in sec_name.split("."):
                    if seg:
                        stack.append(("section", seg))
            else:
                stack.append(("section", ""))
            continue
        if re.match(r"\s*mutual\b", line):
            stack.append(("mutual", ""))
            continue
        m_end = re.match(r"\s*end(?:\s+(\S+))?\b", line)
        if m_end:
            target = m_end.group(1)
            if target:
                segs = [s for s in target.split(".") if s]
                matched = False
                if segs and len(stack) >= len(segs):
                    tail = stack[-len(segs) :]
                    if all(kind in ("namespace", "section") and name == seg for (kind, name), seg in zip(tail, segs)):
                        del stack[-len(segs) :]
                        matched = True
                if not matched and stack:
                    stack.pop()
            elif stack:
                stack.pop()
            continue
        m_th = _THEOREM_RE.match(line)
        if not m_th or (m_th.group(1) or "").startswith("private"):
            continue
        name = m_th.group(2)
        prefix = ".".join(ns for kind, ns in stack if kind == "namespace")
        full = f"{prefix}.{name}" if prefix else name
        stmt = _statement_after_name(code, line_start + m_th.end()).lstrip()
        has_binders = stmt[:1] in ("(", "{", "[", "⦃")
        quantified = "∀" in stmt
        result[full] = GENERAL_PROPERTY if (has_binders or quantified) else KERNEL_CHECKED_EXAMPLE
    return dict(sorted(result.items()))


def public_theorems_by_module(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> dict[str, dict[str, str]]:
    """Map Lean module name -> sorted `{FQName: kind}` for modules with `>= 1` public theorem."""
    by_mod: dict[str, dict[str, str]] = {}
    for path in paths if paths is not None else lean_sources(root):
        found = _extract_theorems_in_file(path)
        if not found:
            continue
        mod = module_name_for_path(path, root)
        if mod in by_mod:
            raise ValueError(f"Duplicate Lean module name {mod!r} encountered while scanning sources")
        by_mod[mod] = found
    return dict(sorted(by_mod.items()))


def find_duplicate_theorems(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> list[str]:
    seen_in: dict[str, str] = {}
    dups: list[str] = []
    for path in paths if paths is not None else lean_sources(root):
        mod = module_name_for_path(path, root)
        for name in _extract_theorems_in_file(path):
            if name in seen_in:
                dups.append(f"duplicate public theorem `{name}` in {seen_in[name]} and {mod}")
            else:
                seen_in[name] = mod
    return sorted(dups)


def public_theorems(paths: list[Path] | None = None, root: Path = REPO_ROOT) -> dict[str, str]:
    """Map fully qualified public theorem name -> kind, derived from the Lean source."""
    result: dict[str, str] = {}
    for mod_theorems in public_theorems_by_module(paths, root).values():
        result.update(mod_theorems)
    return dict(sorted(result.items()))


def expected_kind_fragments(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> dict[str, dict[str, str]]:
    """Return `{fragment_filename: {FQName: kind}}`, rejecting filename collisions and duplicate theorems."""
    by_mod = public_theorems_by_module(paths, root)
    dups = find_duplicate_theorems(paths, root)
    if dups:
        raise ValueError("; ".join(dups))
    fragments: dict[str, dict[str, str]] = {}
    seen_mod: dict[str, str] = {}
    for mod, mapping in by_mod.items():
        frag = module_to_fragment_name(mod)
        if frag in fragments:
            raise ValueError(f"Fragment filename collision {frag!r} between {seen_mod[frag]} and {mod}")
        fragments[frag] = dict(sorted(mapping.items()))
        seen_mod[frag] = mod
    return dict(sorted(fragments.items()))


def _render_fragment_json(mapping: dict[str, str]) -> str:
    return json.dumps(dict(sorted(mapping.items())), indent=2) + "\n"


def _write_if_changed(path: Path, content: str) -> bool:
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")
    return True


def write_kind_fragments(
    kinds_dir: Path = KINDS_DIR,
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> tuple[list[str], list[str]]:
    """Generate/update `hk_rules_mcp/lean_kinds/*.json` fragments and remove stale files."""
    expected = expected_kind_fragments(paths, root)
    kinds_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    for frag_name, mapping in expected.items():
        frag_path = kinds_dir / frag_name
        if _write_if_changed(frag_path, _render_fragment_json(mapping)):
            written.append(frag_name)
    removed: list[str] = []
    for existing in sorted(kinds_dir.glob("*.json")):
        if existing.name not in expected:
            existing.unlink()
            removed.append(existing.name)
    return written, removed


def check_kind_fragments(
    kinds_dir: Path = KINDS_DIR,
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> list[str]:
    """Validate `hk_rules_mcp/lean_kinds/*.json` matches derived per-module theorem kinds exactly."""
    problems: list[str] = []
    try:
        expected = expected_kind_fragments(paths, root)
    except ValueError as exc:
        return [str(exc)]
    if not kinds_dir.is_dir():
        return ["hk_rules_mcp/lean_kinds/ is missing: run `python3 scripts/lean_audit.py --write-kinds`"]
    existing_files = {p.name: p for p in sorted(kinds_dir.glob("*.json"))}
    seen_in: dict[str, str] = {}
    for frag_name, frag_path in sorted(existing_files.items()):
        try:
            data = json.loads(frag_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"hk_rules_mcp/lean_kinds/{frag_name}: invalid JSON ({exc})")
            continue
        if not isinstance(data, dict):
            problems.append(f"hk_rules_mcp/lean_kinds/{frag_name}: expected JSON object")
            continue
        for name, kind in data.items():
            if kind not in VALID_KINDS:
                problems.append(f"hk_rules_mcp/lean_kinds/{frag_name}: invalid kind {kind!r} for {name!r}")
            if name in seen_in:
                problems.append(
                    f"duplicate theorem kind `{name}` across hk_rules_mcp/lean_kinds/{seen_in[name]} and hk_rules_mcp/lean_kinds/{frag_name}"
                )
            else:
                seen_in[name] = frag_name
        if frag_name not in expected:
            problems.append(
                f"hk_rules_mcp/lean_kinds/{frag_name}: stale fragment file (run `python3 scripts/lean_audit.py --write-kinds`)"
            )
            continue
        want_text = _render_fragment_json(expected[frag_name])
        actual_text = frag_path.read_text(encoding="utf-8")
        if actual_text != want_text:
            problems.append(
                f"hk_rules_mcp/lean_kinds/{frag_name} is out of date: run `python3 scripts/lean_audit.py --write-kinds`"
            )
    for frag_name in sorted(set(expected) - set(existing_files)):
        problems.append(
            f"hk_rules_mcp/lean_kinds/{frag_name} is missing: run `python3 scripts/lean_audit.py --write-kinds`"
        )
    return problems


_DECL_START_RE = re.compile(
    r"^(?:def|private|protected|noncomputable|partial|unsafe|theorem|lemma|abbrev|"
    r"structure|inductive|class|instance|namespace|section|end|open|variable|universe|"
    r"axiom|opaque|example|mutual|attribute|deriving|export|set_option|macro|syntax|elab)\b"
    r"|^(?:#|@\[)"
)


def _find_decl_body_end(code_no_strings: str, start_after_header: int, def_indent: int) -> int:
    """Return index of the next declaration/block starter at indent <= `def_indent`."""
    pos = code_no_strings.find("\n", start_after_header)
    if pos < 0:
        return len(code_no_strings)
    pos += 1
    n = len(code_no_strings)
    while pos < n:
        nl = code_no_strings.find("\n", pos)
        line_end = n if nl < 0 else nl
        line = code_no_strings[pos:line_end]
        stripped = line.lstrip(" \t")
        if stripped and (len(line) - len(stripped)) <= def_indent and _DECL_START_RE.match(stripped):
            return pos
        if nl < 0:
            break
        pos = nl + 1
    return n


def _extract_command_names_from_def(
    code_no_comments: str,
    def_name: str,
    *,
    allow_private: bool = False,
    code_no_strings: str | None = None,
) -> list[str]:
    """Extract top-level literal command keys from `def <def_name> : ... := [ ("cmd", ...), ... ]` (with `++`).

    Returns `[]` (failing closed) when the declaration body is missing, empty, or contains non-literal
    list segments or tuple keys that cannot be statically audited.
    """
    scan = code_no_strings if code_no_strings is not None else strip_comments_and_strings(code_no_comments)
    vis = r"(?:private[ \t]+|protected[ \t]+)?" if allow_private else r"(?:protected[ \t]+)?"
    m = re.search(rf"^[ \t]*(?:@\[[^\]]*\][ \t]+)?{vis}def[ \t]+{re.escape(def_name)}\b", scan, re.M)
    if not m:
        return []
    line_start = scan.rfind("\n", 0, m.start()) + 1
    def_line = scan[line_start : m.end()]
    def_indent = len(def_line) - len(def_line.lstrip(" \t"))
    body_end = _find_decl_body_end(scan, m.end(), def_indent)
    eq_idx = scan.find(":=", m.end(), body_end)
    if eq_idx < 0:
        return []

    body = code_no_comments[eq_idx + 2 : body_end]
    pos, n = 0, len(body)
    names: list[str] = []
    while True:
        while pos < n and body[pos].isspace():
            pos += 1
        if pos >= n or body[pos] != "[":
            return []
        i = pos + 1
        sq_depth, paren_depth = 1, 0
        while i < n and sq_depth > 0:
            ch = body[i]
            if ch == '"':
                i += 1
                while i < n and body[i] != '"':
                    if body[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    i += 1
                i += 1
                continue
            char_w = _lean_char_literal_width(body, i)
            if char_w > 0:
                i += char_w
                continue
            if ch == "[":
                sq_depth += 1
                i += 1
                continue
            if ch == "]":
                sq_depth -= 1
                i += 1
                continue
            if ch == "(":
                if sq_depth == 1 and paren_depth == 0:
                    m_cmd = re.match(r'\s*"([^"]+)"\s*,', body[i + 1 :])
                    if not m_cmd:
                        return []
                    names.append(m_cmd.group(1))
                paren_depth += 1
                i += 1
                continue
            if ch == ")":
                if paren_depth > 0:
                    paren_depth -= 1
                i += 1
                continue
            if sq_depth == 1 and paren_depth == 0 and not ch.isspace() and ch != ",":
                return []
            i += 1
        if sq_depth != 0:
            return []
        pos = i
        while pos < n and body[pos].isspace():
            pos += 1
        if pos == n:
            break
        if body[pos : pos + 2] == "++":
            pos += 2
            continue
        return []
    return names


def _find_cli_commands_symbol(code_no_strings: str) -> str | None:
    """Return qualified `cliCommands` symbol if a public `def cliCommands` exists in the file."""
    stack: list[tuple[str, str]] = []
    for line in code_no_strings.split("\n"):
        m_ns = re.match(r"\s*namespace\s+(\S+)", line)
        if m_ns:
            for seg in m_ns.group(1).split("."):
                if seg:
                    stack.append(("namespace", seg))
            continue
        m_sec = re.match(r"\s*(?:noncomputable\s+)?section(?:\s+(\S+))?\b", line)
        if m_sec:
            sec_name = m_sec.group(1) or ""
            if sec_name:
                for seg in sec_name.split("."):
                    if seg:
                        stack.append(("section", seg))
            else:
                stack.append(("section", ""))
            continue
        if re.match(r"\s*mutual\b", line):
            stack.append(("mutual", ""))
            continue
        m_end = re.match(r"\s*end(?:\s+(\S+))?\b", line)
        if m_end:
            target = m_end.group(1)
            if target:
                segs = [s for s in target.split(".") if s]
                matched = False
                if segs and len(stack) >= len(segs):
                    tail = stack[-len(segs) :]
                    if all(kind in ("namespace", "section") and name == seg for (kind, name), seg in zip(tail, segs)):
                        del stack[-len(segs) :]
                        matched = True
                if not matched and stack:
                    stack.pop()
            elif stack:
                stack.pop()
            continue
        m_def = _CLI_COMMANDS_DEF_RE.match(line)
        if m_def and not (m_def.group(1) or "").startswith("private"):
            prefix = ".".join(ns for kind, ns in stack if kind == "namespace")
            return f"{prefix}.cliCommands" if prefix else "cliCommands"
    return None


def discover_cli_plugins(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> list[tuple[str, str, list[str]]]:
    """Discover Lean rule modules exporting a public `def cliCommands`.

    Returns sorted list of `(module_name, qualified_symbol, statically_declared_command_names)`.
    """
    rules_dir = root / "HKRules" / "Rules"
    candidates = paths if paths is not None else (sorted(rules_dir.rglob("*.lean")) if rules_dir.is_dir() else [])
    plugins: list[tuple[str, str, list[str]]] = []
    for path in candidates:
        raw = path.read_text(encoding="utf-8")
        code_no_strings = strip_comments_and_strings(raw)
        sym = _find_cli_commands_symbol(code_no_strings)
        if sym is None:
            continue
        mod = module_name_for_path(path, root)
        cmd_names = _extract_command_names_from_def(
            strip_comments_preserve_strings(raw),
            "cliCommands",
            code_no_strings=code_no_strings,
        )
        plugins.append((mod, sym, cmd_names))
    return sorted(plugins, key=lambda item: item[0])


def extract_core_commands(main_path: Path = MAIN_PATH) -> list[str]:
    if not main_path.is_file():
        return []
    raw = main_path.read_text(encoding="utf-8")
    return _extract_command_names_from_def(
        strip_comments_preserve_strings(raw),
        "coreCommands",
        allow_private=True,
        code_no_strings=strip_comments_and_strings(raw),
    )


def render_checks_lean(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> str:
    """Render `.lake/build/ChecksGen.lean` importing every theorem-bearing module and auditing axioms."""
    by_mod = public_theorems_by_module(paths, root)
    all_theorems: list[str] = []
    for mod_theorems in by_mod.values():
        all_theorems.extend(mod_theorems)
    lines = ["-- Generated by scripts/lean_audit.py --emit-checks. Do not commit."]
    for mod in sorted(by_mod):
        lines.append(f"import {mod}")
    if by_mod:
        lines.append("")
    for name in sorted(all_theorems):
        lines.append(f"#print axioms {name}")
    return "\n".join(lines) + "\n"


def emit_checks(
    out_path: Path = CHECKS_GEN_PATH,
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> Path:
    _write_if_changed(out_path, render_checks_lean(paths, root))
    return out_path


def _validate_cli_commands(
    plugins: list[tuple[str, str, list[str]]],
    root: Path = REPO_ROOT,
) -> list[str]:
    """Validate non-empty, globally unique CLI commands across `coreCommands` and plugins."""
    problems: list[str] = []
    cmd_owners: dict[str, str] = {}
    main_path = root / "HKRules" / "Main.lean"
    if main_path.is_file():
        core_cmds = extract_core_commands(main_path)
        if not core_cmds:
            problems.append("coreCommands in HKRules/Main.lean yielded no statically extractable commands")
        for cmd in core_cmds:
            if cmd in cmd_owners:
                problems.append(f"duplicate CLI command `{cmd}` in {cmd_owners[cmd]} and coreCommands")
            else:
                cmd_owners[cmd] = "coreCommands"
    for mod, sym, cmds in plugins:
        if not cmds:
            problems.append(
                f"CLI plugin `{sym}` ({mod}) yielded no statically extractable commands "
                '(use literal `[("cmd", handler), ...]` entries joined with `++`)'
            )
            continue
        for cmd in cmds:
            if cmd in cmd_owners:
                problems.append(f"duplicate CLI command `{cmd}` in {cmd_owners[cmd]} and {sym} ({mod})")
            else:
                cmd_owners[cmd] = f"{sym} ({mod})"
    return problems


def render_registry_lean(
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> str:
    """Render `.lake/build/gen/HKRulesRegistry.lean` aggregating all plugin `cliCommands`."""
    plugins = discover_cli_plugins(paths, root)
    problems = _validate_cli_commands(plugins, root=root)
    if problems:
        raise ValueError(problems[0])
    lines = ["-- Generated by scripts/lean_audit.py --emit-registry. Do not commit."]
    for mod, _sym, _cmds in plugins:
        lines.append(f"import {mod}")
    lines.extend(["", "namespace HKRulesRegistry", ""])
    if not plugins:
        lines.append("def pluginCommands : List (String × (List String → IO UInt32)) := []")
    else:
        expr = " ++\n  ".join(sym for _mod, sym, _cmds in plugins)
        lines.append("def pluginCommands : List (String × (List String → IO UInt32)) :=")
        lines.append(f"  {expr}")
    lines.extend(["", "end HKRulesRegistry"])
    return "\n".join(lines) + "\n"


def emit_registry(
    out_path: Path = REGISTRY_GEN_PATH,
    paths: list[Path] | None = None,
    root: Path = REPO_ROOT,
) -> Path:
    _write_if_changed(out_path, render_registry_lean(paths, root))
    return out_path


def _referenced_theorems(root: Path = REPO_ROOT) -> set[str]:
    targets: list[Path] = []
    hk_dir = root / "HKRules"
    if hk_dir.is_dir():
        targets.extend(sorted(hk_dir.rglob("*.lean")))
    engine_path = root / "hk_rules_mcp" / "engine.py"
    if engine_path.is_file():
        targets.append(engine_path)
    rules_py_dir = root / "hk_rules_mcp" / "rules"
    if rules_py_dir.is_dir():
        targets.extend(sorted(rules_py_dir.glob("*.py")))
    refs: set[str] = set()
    for path in targets:
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".lean":
            text = strip_comments_preserve_strings(text)
        refs.update(re.findall(r'"(HKRules\.[A-Za-z0-9_.]+)"', text))
    return refs


def check_checks_coverage(root: Path = REPO_ROOT) -> list[str]:
    """Static theorem coverage, uniqueness, reference integrity, and CLI command uniqueness gate."""
    problems = find_duplicate_theorems(root=root)
    declared = set(public_theorems(root=root))
    if len(declared) < 30:
        problems.append(f"expected at least 30 discovered public theorems, found {len(declared)}")
    missing_refs = sorted(_referenced_theorems(root) - declared)
    for name in missing_refs:
        problems.append(f"referenced theorem `{name}` is not a public theorem under HKRules/")

    problems.extend(_validate_cli_commands(discover_cli_plugins(root=root), root=root))
    return problems


_DEPENDS_RE = re.compile(r"'([^']+)' depends on axioms:\s*\[([^\]]*)\]", re.S)
_NO_AXIOMS_RE = re.compile(r"'([^']+)' does not depend on any axioms")


def parse_axioms_log(text: str) -> dict[str, set[str]]:
    deps: dict[str, set[str]] = {}
    for m in _DEPENDS_RE.finditer(text):
        deps[m.group(1)] = {a.strip() for a in m.group(2).replace("\n", " ").split(",") if a.strip()}
    for m in _NO_AXIOMS_RE.finditer(text):
        deps[m.group(1)] = set()
    return deps


def check_axioms_log(text: str, expected: list[str]) -> list[str]:
    deps = parse_axioms_log(text)
    problems = [f"no `#print axioms` output for {n}" for n in expected if n not in deps]
    for name, axioms in sorted(deps.items()):
        bad = sorted(axioms - ALLOWED_AXIOMS)
        if bad:
            problems.append(f"{name} depends on non-allowlisted axioms: {', '.join(bad)}")
    if re.search(r"(?m)(?:^[^:\n]+:\d+:\d+:\s*error:|\berror:)", text):
        problems.append("Lean reported an error while elaborating generated ChecksGen.lean")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", action="store_true")
    ap.add_argument("--checks", action="store_true")
    ap.add_argument("--kinds", action="store_true")
    ap.add_argument("--write-kinds", action="store_true")
    ap.add_argument("--emit-checks", nargs="?", const=str(CHECKS_GEN_PATH), default=None, metavar="PATH")
    ap.add_argument("--emit-registry", nargs="?", const=str(REGISTRY_GEN_PATH), default=None, metavar="PATH")
    ap.add_argument("--emit-generated", action="store_true")
    ap.add_argument("--axioms-log")
    args = ap.parse_args(argv)

    problems: list[str] = []
    if args.source:
        src_problems = scan_banned(lean_sources())
        if src_problems:
            for p in src_problems:
                print(f"FAIL: {p}", file=sys.stderr)
            return 1

    if args.emit_generated or args.emit_checks is not None:
        target = Path(args.emit_checks) if args.emit_checks is not None else CHECKS_GEN_PATH
        emit_checks(target)
        print(f"WROTE: {_display(target)}")
    if args.emit_generated or args.emit_registry is not None:
        target = Path(args.emit_registry) if args.emit_registry is not None else REGISTRY_GEN_PATH
        emit_registry(target)
        print(f"WROTE: {_display(target)}")

    if args.write_kinds:
        written, removed = write_kind_fragments()
        print(f"WROTE: {len(written)} updated, {len(removed)} removed in hk_rules_mcp/lean_kinds/")

    if args.checks:
        problems += check_checks_coverage()
    if args.kinds:
        problems += check_kind_fragments()
    if args.axioms_log:
        log = sys.stdin.read() if args.axioms_log == "-" else Path(args.axioms_log).read_text(encoding="utf-8")
        problems += check_axioms_log(log, sorted(public_theorems()))

    if problems:
        for p in problems:
            print(f"FAIL: {p}", file=sys.stderr)
        return 1
    done = [k for k in ("source", "checks", "kinds") if getattr(args, k)] + (["axioms-log"] if args.axioms_log else [])
    if done:
        print(f"PASS: Lean audit ({', '.join(done)}; {len(public_theorems())} public theorems)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
