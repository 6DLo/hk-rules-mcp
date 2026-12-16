#!/usr/bin/env bash
# Install a fast (< 2s) local pre-push git hook running zero-Lean integrity gates.
set -euo pipefail

FORCE=0
if [ "${1:-}" = "--force" ]; then
  FORCE=1
fi

HOOK_PATH="$(git rev-parse --git-path hooks/pre-push)"
mkdir -p "$(dirname "$HOOK_PATH")"

if ( [ -e "$HOOK_PATH" ] || [ -L "$HOOK_PATH" ] ) && [ "$FORCE" -ne 1 ]; then
  if [ -L "$HOOK_PATH" ] || ! grep -q "hk-rules-mcp pre-push" "$HOOK_PATH"; then
    echo "Refusing to overwrite existing pre-push hook at $HOOK_PATH (pass --force to replace)." >&2
    exit 1
  fi
fi

if [ -L "$HOOK_PATH" ] && [ "$FORCE" -eq 1 ]; then
  rm -f "$HOOK_PATH"
fi

cat > "$HOOK_PATH" << 'HOOK'
#!/usr/bin/env bash
set -euo pipefail
unset BASH_ENV
REPO_ROOT="$(git rev-parse --show-toplevel)"
echo "[hk-rules-mcp pre-push] Running fast zero-Lean integrity gates..."
bash "$REPO_ROOT/scripts/check.sh" --fast
HOOK

chmod +x "$HOOK_PATH"
echo "Installed pre-push hook at $HOOK_PATH"
