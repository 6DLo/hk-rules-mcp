#!/bin/bash
set -euo pipefail
unset BASH_ENV

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

FAST_ONLY=0
LEAN_ONLY=0
case "${1:-}" in
  "")
    ;;
  --fast)
    FAST_ONLY=1
    ;;
  --lean-only)
    LEAN_ONLY=1
    ;;
  *)
    echo "Usage: bash scripts/check.sh [--fast|--lean-only]" >&2
    exit 2
    ;;
esac

if command -v python3 >/dev/null 2>&1 && python3 -c "import sys" >/dev/null 2>&1; then
  PYTHON="python3"
elif command -v python >/dev/null 2>&1 && python -c "import sys" >/dev/null 2>&1; then
  PYTHON="python"
else
  echo "FAIL: Could not locate a working python3/python interpreter." >&2
  exit 1
fi

if [ -d "$REPO_DIR/.cache/lean/bin" ]; then
  export PATH="$REPO_DIR/.cache/lean/bin:$PATH"
  export LD_LIBRARY_PATH="$REPO_DIR/.cache/lean/lib/lean:$REPO_DIR/.cache/lean/lib:${LD_LIBRARY_PATH:-}"
fi

T0="$("$PYTHON" -c 'import time; print(time.monotonic())')"

PYTEST_PAR=()
if "$PYTHON" -c "import xdist" >/dev/null 2>&1; then
  PYTEST_PAR=(-n auto --dist worksteal)
fi

if [ "$FAST_ONLY" -eq 0 ]; then
  echo "[1/4] Lean 4.36.0 kernel build & axiom audit..."
  "$PYTHON" scripts/lean_audit.py --source --emit-generated
  set +e
  AXIOM_OUT="$(lake build HKRules HKRulesRegistry hk-rules 2>&1)"
  BUILD_RC=$?
  set -e
  printf '%s\n' "$AXIOM_OUT"
  if [ "$BUILD_RC" -ne 0 ]; then
    exit "$BUILD_RC"
  fi
  if echo "$AXIOM_OUT" | grep -E "sorryAx|ofReduceBool|ofReduceNat" >/dev/null; then
    echo "FAIL: Non-kernel or unproven axiom detected in build output" >&2
    exit 1
  fi
  # Re-elaborate generated ChecksGen.lean directly (a cached `lake build` may not replay its messages) and require
  # every audited theorem to depend only on propext / Classical.choice / Quot.sound.
  set +e
  CHECKS_OUT="$(lake env lean .lake/build/ChecksGen.lean 2>&1)"
  CHECKS_RC=$?
  set -e
  if [ "$CHECKS_RC" -ne 0 ]; then
    printf '%s\n' "$CHECKS_OUT" >&2
    exit "$CHECKS_RC"
  fi
  printf '%s\n' "$CHECKS_OUT" | "$PYTHON" scripts/lean_audit.py --axioms-log -
  export HK_RULES_REQUIRE_LEAN=1
else
  echo "[1/4] --fast mode: skipping Lean 4 build (running zero-Lean Python engine gates)..."
fi

if [ "$LEAN_ONLY" -eq 0 ]; then
  echo "[2/4] Static GitHub Pages, llms.txt, MCP Registry server.json & 10-Prompt Benchmark check..."
  "$PYTHON" scripts/lean_audit.py --source --checks --kinds
  "$PYTHON" scripts/check_roadmap_drift.py
  "$PYTHON" scripts/emit_pages.py --check
  "$PYTHON" scripts/stamp_registry_url.py --check
  "$PYTHON" benchmarks/run_trap_benchmark.py --verify-ground-truth

  echo "[3/4] Zero-float AST audit, SHA-256 fact lock, telemetry PII check, rate limit & MCP E2E..."
  PYTEST_TARGETS=(tests/test_mcp_e2e.py tests/test_pages_parity.py tests/test_distribution.py tests/suites)
  PYTEST_IGNORES=()
  if [ "$FAST_ONLY" -eq 0 ]; then
    PYTEST_TARGETS+=(tests/test_lean_parity.py)
  else
    PYTEST_IGNORES+=(
      --ignore=tests/suites/test_lean_parity_tool_level.py
      --ignore=tests/suites/test_lean_cli_coverage_and_fuzz.py
    )
    for parity_file in tests/suites/test_*_lean_parity.py; do
      if [ -e "$parity_file" ]; then
        PYTEST_IGNORES+=("--ignore=$parity_file")
      fi
    done
  fi
  "$PYTHON" -m pytest -q ${PYTEST_PAR[@]+"${PYTEST_PAR[@]}"} ${PYTEST_IGNORES[@]+"${PYTEST_IGNORES[@]}"} "${PYTEST_TARGETS[@]}"
  echo "[4/4] Python-vs-Lean differential parity check (folded into [3/4])."
else
  echo "[2/4] --lean-only mode: skipping static checks (covered by fast-python-gates)..."
  echo "[3/4] Running all Lean-backed suite parity tests (HK_RULES_REQUIRE_LEAN=1)..."
  "$PYTHON" -m pytest -q ${PYTEST_PAR[@]+"${PYTEST_PAR[@]}"} \
    tests/test_lean_parity.py \
    tests/suites/test_*_lean_parity.py \
    tests/suites/test_lean_parity_tool_level.py \
    tests/suites/test_lean_cli_coverage_and_fuzz.py \
    tests/suites/test_cap112_salaries_joint_qdap.py \
    tests/suites/test_cap615_amlo_cdd_gates.py \
    tests/suites/test_cap622_sch3_reporting_exemption.py \
    tests/suites/test_hkex_ch14_notifiable.py
  echo "[4/4] Python-vs-Lean differential parity check (folded into [3/4])."
fi

T1="$("$PYTHON" -c 'import time; print(time.monotonic())')"
"$PYTHON" -c "print(f'ALL GATES PASSED in {float($T1) - float($T0):.2f}s (fast_only={$FAST_ONLY}, lean_only={$LEAN_ONLY})')"
