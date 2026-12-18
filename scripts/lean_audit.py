#!/usr/bin/env python3
"""Lean source, `tests/Checks.lean` coverage and `#print axioms` allowlist gate (issue #109).

Static checks (no Lean toolchain needed, run by `scripts/check.sh --fast`):
  --source   Ban `sorry`, `admit`, `native_decide`, `stop`, `set_option debug.*` and `axiom`
             declarations in `HKRules/**/*.lean`, `HKRules.lean` and `tests/Checks.lean`
             (comments and string literals are ignored).
  --checks   Require `tests/Checks.lean` to `#print axioms` exactly the public theorems
             declared under `HKRules/`.
  --kinds    Require `server/lean_theorem_kinds.py` to match the theorem classification
             derived from the Lean source (regenerate with `--write-kinds`).

Kernel check (needs the compiled library, run by full `scripts/check.sh`):
  --axioms-log FILE|-   Parse the output of `lake env lean tests/Checks.lean` and require every
                        audited theorem to depend only on `propext`, `Classical.choice` and
                        `Quot.sound`.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HKRULES_DIR = REPO_ROOT / "HKRules"
CHECKS_PATH = REPO_ROOT / "tests" / "Checks.lean"
KINDS_PATH = REPO_ROOT / "server" / "lean_theorem_kinds.py"

ALLOWED_AXIOMS: frozenset[str] = frozenset({"propext", "Classical.choice", "Quot.sound"})
GENERAL_PROPERTY = "general_property"
KERNEL_CHECKED_EXAMPLE = "kernel_checked_example"

BANNED_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("sorry", re.compile(r"\bsorry\b")),
    ("admit", re.compile(r"\badmit\b")),
    ("native_decide", re.compile(r"\bnative_decide\b")),
    ("stop", re.compile(r"\bstop\b")),
    ("set_option debug.*", re.compile(r"\bset_option\s+debug\.")),
    ("axiom declaration", re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*axiom\s", re.M)),
)

_THEOREM_RE = re.compile(r"^\s*(?:@\[[^\]]*\]\s*)?(private\s+|protected\s+)?theorem\s+([^\s:({\[]+)", re.M)


def strip_comments_and_strings(text: str) -> str:
    """Blank out Lean comments (`--`, nested `/- -/`) and string/char literals, keeping line structure."""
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
        elif ch == "'" and i + 2 < n and (text[i + 2] == "'" or (text[i + 1] == "\\" and i + 3 < n and text[i + 3] == "'")):
            width = 3 if text[i + 2] == "'" else 4
            out.append(" " * width)
            i += width
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def lean_sources() -> list[Path]:
    files = sorted(HKRULES_DIR.rglob("*.lean"))
    root_lib = REPO_ROOT / "HKRules.lean"
    if root_lib.is_file():
        files.insert(0, root_lib)
    return files


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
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


def public_theorems(paths: list[Path] | None = None) -> dict[str, str]:
    """Map fully qualified public theorem name -> kind, derived from the Lean source."""
    result: dict[str, str] = {}
    for path in paths if paths is not None else lean_sources():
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


def checks_lean_names() -> list[str]:
    code = strip_comments_and_strings(CHECKS_PATH.read_text(encoding="utf-8"))
    return re.findall(r"#print\s+axioms\s+(\S+)", code)


def check_checks_coverage() -> list[str]:
    declared = set(public_theorems())
    audited = checks_lean_names()
    problems = [f"tests/Checks.lean: duplicate `#print axioms {n}`" for n in sorted({n for n in audited if audited.count(n) > 1})]
    problems += [f"tests/Checks.lean: missing `#print axioms {n}`" for n in sorted(declared - set(audited))]
    problems += [f"tests/Checks.lean: `{n}` is not a public theorem under HKRules/" for n in sorted(set(audited) - declared)]
    return problems


def render_kinds_module(kinds: dict[str, str]) -> str:
    lines = [
        '"""Generated by `python3 scripts/lean_audit.py --write-kinds` from the Lean source. Do not edit."""',
        "",
        "from __future__ import annotations",
        "",
        f'GENERAL_PROPERTY = "{GENERAL_PROPERTY}"',
        f'KERNEL_CHECKED_EXAMPLE = "{KERNEL_CHECKED_EXAMPLE}"',
        "",
        "# general_property: proved for all inputs (has binders or a universal statement).",
        "# kernel_checked_example: a closed statement about fixed inputs, checked by the kernel (e.g. `decide`).",
        "LEAN_THEOREM_KINDS: dict[str, str] = {",
    ]
    for name, kind in kinds.items():
        const = "GENERAL_PROPERTY" if kind == GENERAL_PROPERTY else "KERNEL_CHECKED_EXAMPLE"
        lines.append(f'    "{name}": {const},')
    lines.append("}")
    return "\n".join(lines) + "\n"


def check_kinds_module() -> list[str]:
    expected = render_kinds_module(public_theorems())
    if not KINDS_PATH.is_file() or KINDS_PATH.read_text(encoding="utf-8") != expected:
        return ["server/lean_theorem_kinds.py is out of date: run `python3 scripts/lean_audit.py --write-kinds`"]
    return []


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
        problems.append("Lean reported an error while elaborating tests/Checks.lean")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", action="store_true")
    ap.add_argument("--checks", action="store_true")
    ap.add_argument("--kinds", action="store_true")
    ap.add_argument("--write-kinds", action="store_true")
    ap.add_argument("--axioms-log")
    args = ap.parse_args(argv)

    if args.write_kinds:
        KINDS_PATH.write_text(render_kinds_module(public_theorems()), encoding="utf-8")
        print(f"WROTE: {KINDS_PATH.relative_to(REPO_ROOT)}")

    problems: list[str] = []
    if args.source:
        problems += scan_banned(lean_sources() + [CHECKS_PATH])
    if args.checks:
        problems += check_checks_coverage()
    if args.kinds:
        problems += check_kinds_module()
    if args.axioms_log:
        log = sys.stdin.read() if args.axioms_log == "-" else Path(args.axioms_log).read_text(encoding="utf-8")
        problems += check_axioms_log(log, checks_lean_names())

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
